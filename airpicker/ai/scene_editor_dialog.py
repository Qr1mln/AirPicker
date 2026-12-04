# -*- coding: utf-8 -*-
"""场景编辑对话框：图片选择 / 识别截图 / 关键词与权重表格录入。"""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path

import cv2
from PySide6.QtCore import QEvent, QRegularExpression, Qt, Signal
from PySide6.QtGui import QPixmap, QRegularExpressionValidator
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import config
from .actions import parse_actions
from .recognition import RecognitionWorker, recognize_screen


class _ImagePreview(QLabel):
    """撑满左列的自适应图片预览：控件尺寸变化时按原图等比缩放显示。"""

    double_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._source: QPixmap | None = None
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(220, 160)
        self.setStyleSheet(
            "QLabel { background: #242424; border: 1px dashed #555555; "
            "border-radius: 4px; color: #666666; }"
        )

    def set_source(self, pixmap: QPixmap | None) -> None:
        self._source = pixmap
        self._rescale()

    def _rescale(self) -> None:
        if self._source is None or self._source.isNull():
            self.setText("未设置图片")
            return
        self.setPixmap(
            self._source.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._rescale()

    def mouseDoubleClickEvent(self, event) -> None:
        if self._source is not None and not self._source.isNull():
            self.double_clicked.emit()
        super().mouseDoubleClickEvent(event)


class _WeightDelegate(QStyledItemDelegate):
    """权重列编辑器：编辑态只显示纯数字（免去手动删除 %），提交时自动补 %。

    非法输入（无法解析为数字）提交时被忽略，等效取消编辑。
    """

    NUM_PATTERN = QRegularExpression(r"\d*\.?\d*")

    def createEditor(self, parent, option, index):
        editor = QLineEdit(parent)
        editor.setValidator(QRegularExpressionValidator(self.NUM_PATTERN, editor))
        return editor

    def setEditorData(self, editor: QLineEdit, index) -> None:
        editor.setText(str(index.data(Qt.EditRole) or "").rstrip("%").strip())

    def setModelData(self, editor: QLineEdit, model, index) -> None:
        try:
            value = float(editor.text().strip().rstrip("%").strip())
        except ValueError:
            return
        model.setData(index, f"{value:g}%")


class SceneEditorDialog(QDialog):
    """新增 / 编辑单个场景：名称、描述（表格+JSON 双页）、动作与图片。

    宿主要求（host）：
    - ``window``：主窗口，用于识别截屏；
    - ``recognition_frame``：最近一次识别保存的画面帧；
    - ``_load_scene_pixmap``：按 data URL / 文件名加载预览图；
    - ``append_log``：识别完成后向日志面板追加记录。
    """

    def __init__(self, window, scene: dict[str, str] | None = None, host=None):
        super().__init__(window)
        self._window = window
        self._host = host if host is not None else window
        self._scene = scene
        self._desc_fields: list[str] = []
        self._updating_table = False
        self._current_image = scene.get("image", "") if scene else ""
        self._picked_data = ""
        self._cleared = False
        self._worker: RecognitionWorker | None = None
        self._closed = False
        self._build_ui()
        self.finished.connect(self._on_dialog_finished)
        self.resize(760, 520)

    # ------------------------------------------------------------------ UI 构建

    def _build_ui(self) -> None:
        self.setWindowTitle("编辑场景" if self._scene else "新增场景")
        self.setStyleSheet(
            "QDialog, QLineEdit { background: #2b2b2b; color: #dddddd; }"
            "QDialog::title { background: #2b2b2b; color: #dddddd; }"
            "QLabel { color: #dddddd; }"
            "QPushButton { background: #3a3a3a; color: #dddddd; padding: 4px 10px; }"
            "QTableWidget { background: #242424; color: #dddddd; border: 1px solid #3a3a3a; "
            "border-radius: 4px; gridline-color: #3a3a3a; }"
            "QHeaderView::section { background: #2b2b2b; color: #aaaaaa; border: none; padding: 4px; }"
            "QDoubleSpinBox { background: #2b2b2b; color: #dddddd; border: 1px solid #3a3a3a; "
            "border-radius: 3px; padding: 2px; }"
            "QToolButton { color: #aaaaaa; border: none; }"
            "QToolButton:hover { color: #ffffff; }"
        )
        root = QHBoxLayout(self)
        image_column = QVBoxLayout()
        image_column.setContentsMargins(0, 0, 8, 0)
        root.addLayout(image_column, 0)

        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.DontWrapRows)
        form.setLabelAlignment(Qt.AlignRight)
        root.addLayout(form, 1)

        name_edit = QLineEdit(self._scene.get("name", "") if self._scene else "")
        form.addRow("场景名", name_edit)
        self._name_edit = name_edit

        self._build_desc_section(form)
        self._build_action_section(form)
        self._build_image_section(form, image_column)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self._on_accept)
        form.addRow(buttons)
        self._sync_from_json()

    def _build_desc_section(self, form: QFormLayout) -> None:
        """描述区：表格页与 JSON 页双向同步，字段完全跟随 JSON。"""
        desc_tabs = QTabWidget()
        desc_tabs.setStyleSheet(
            "QTabWidget::pane { background: #242424; border: 1px solid #3a3a3a; border-radius: 4px; }"
            "QTabBar::tab { background: #2b2b2b; color: #aaaaaa; padding: 5px 16px; "
            "border: 1px solid #3a3a3a; border-bottom: none; }"
            "QTabBar::tab:selected { background: #3a3a3a; color: #ffffff; }"
        )
        table_page = QWidget()
        table_layout = QVBoxLayout(table_page)
        table_layout.setContentsMargins(4, 4, 4, 4)

        desc_table = QTableWidget(0, 0)
        desc_table.verticalHeader().setVisible(False)
        desc_table.setSelectionBehavior(QTableWidget.SelectRows)
        desc_table.setSelectionMode(QTableWidget.ExtendedSelection)
        desc_table.installEventFilter(self)
        table_layout.addWidget(desc_table, 1)
        self._weight_delegate = _WeightDelegate(desc_table)
        self._weight_label = QLabel("权重合计：0%")
        self._weight_label.setStyleSheet("color: #888888; font-size: 11px;")
        table_layout.addWidget(self._weight_label)
        desc_tabs.addTab(table_page, "表格")

        json_page = QWidget()
        json_layout = QVBoxLayout(json_page)
        json_layout.setContentsMargins(4, 4, 4, 4)
        json_edit = QPlainTextEdit()
        json_edit.setPlaceholderText('[{"text":"立即领取","weight":8}, ...]')
        json_edit.setStyleSheet(
            "QPlainTextEdit { background: #242424; color: #dddddd; border: 1px solid #3a3a3a; "
            "border-radius: 4px; font-family: Consolas, monospace; }"
        )
        initial_feature = self._scene.get("feature", []) if self._scene else []
        json_edit.setPlainText(json.dumps(initial_feature, ensure_ascii=False, indent=2))
        json_layout.addWidget(json_edit)
        desc_tabs.addTab(json_page, "JSON")
        form.addRow("描述", desc_tabs)

        add_row_button = QPushButton("+ 添加一行")
        add_row_button.clicked.connect(lambda: self._add_desc_row())
        delete_rows_button = QPushButton("删除选中行")
        delete_rows_button.setToolTip("删除表格中选中的行（可按住 Ctrl/Shift 多选，或按 Delete 键）")
        delete_rows_button.clicked.connect(self._delete_selected_rows)
        clear_rows_button = QPushButton("清空描述")
        clear_rows_button.setToolTip("清空全部描述行，便于重新识别后录入")
        clear_rows_button.clicked.connect(self._clear_desc_rows)
        desc_actions = QHBoxLayout()
        desc_actions.addWidget(add_row_button)
        desc_actions.addWidget(delete_rows_button)
        desc_actions.addWidget(clear_rows_button)
        desc_actions.addStretch(1)
        hint = QLabel("表格列随 JSON 字段生成；锁定行后修改其他权重会按比例自动调整，保持合计 100%；两页双向同步")
        hint.setStyleSheet("color: #888888; font-size: 11px;")
        desc_actions.addWidget(hint)
        table_layout.addLayout(desc_actions)

        desc_table.itemChanged.connect(self._on_item_changed)
        desc_tabs.currentChanged.connect(self._on_desc_tab_changed)
        self._desc_tabs = desc_tabs
        self._table_page = table_page
        self._json_page = json_page
        self._desc_table = desc_table
        self._json_edit = json_edit
        self._add_row_button = add_row_button

    def _build_action_section(self, form: QFormLayout) -> None:
        """动作区：多行 airtest 动作文本 + 实时校验状态。"""
        action_edit = QPlainTextEdit()
        action_edit.setPlaceholderText(
            "每行一条 airtest 动作，# 后为注释。例如：\n"
            "touch((540, 1200))              # 点击坐标\n"
            "swipe((540, 1500), (540, 600))  # 滑动\n"
            "keyevent(\"HOME\")               # 按键（如 BACK / HOME）"
        )
        action_edit.setStyleSheet(
            "QPlainTextEdit { background: #242424; color: #dddddd; border: 1px solid #3a3a3a; "
            "border-radius: 4px; font-family: Consolas, monospace; }"
        )
        action_edit.setFixedHeight(96)
        action_edit.setPlainText(self._scene.get("action", "") if self._scene else "")
        action_edit.textChanged.connect(lambda: self._validate_actions())
        form.addRow("动作", action_edit)
        action_status = QLabel()
        action_status.setStyleSheet("font-size: 11px;")
        form.addRow("", action_status)
        self._action_edit = action_edit
        self._action_status = action_status
        self._validate_actions()

    def _build_image_section(self, form: QFormLayout, image_column: QVBoxLayout) -> None:
        """图片区：左列预览 + 操作按钮（识别界面 / 选择 / 插入识别帧 / 清除）。"""
        image_label = QLabel("图片")
        image_label.setStyleSheet("color: #dddddd;")
        image_label.setAlignment(Qt.AlignCenter)
        image_column.addWidget(image_label)

        image_preview = _ImagePreview()
        image_preview.setToolTip("双击查看大图")
        image_column.addWidget(image_preview, 1)
        image_preview.double_clicked.connect(self._show_full_image)
        self._image_preview = image_preview

        recognize_button = QPushButton("识别界面")
        recognize_button.setToolTip("截取当前画面识别：截图作为图片，返回结果填入描述表")
        pick_button = QPushButton("选择图片…")
        snap_button = QPushButton("插入识别图片")
        clear_button = QPushButton("清除图片")
        for button in (recognize_button, pick_button, snap_button, clear_button):
            button.clicked.connect({
                recognize_button: self._recognize_scene,
                pick_button: self._pick_image,
                snap_button: self._snap_image,
                clear_button: self._clear_image,
            }[button])
        image_row = QHBoxLayout()
        for button in (recognize_button, pick_button, snap_button, clear_button):
            image_row.addWidget(button)
        image_row.addStretch(1)
        form.addRow("图片操作", image_row)
        self._recognize_button = recognize_button
        self._pick_button = pick_button
        self._snap_button = snap_button
        self._clear_button = clear_button
        self._refresh_preview()

    # ------------------------------------------------------------------ 动作校验

    def _validate_actions(self) -> tuple[bool, list[str]]:
        actions, errors = parse_actions(self._action_edit.toPlainText())
        if errors:
            self._action_status.setText(f"✗ {errors[0]}")
            self._action_status.setStyleSheet("color: #f44336; font-size: 11px;")
        elif actions:
            summary = "；".join(a.summary() for a in actions)
            self._action_status.setText(f"✓ {len(actions)} 条动作：{summary}")
            self._action_status.setStyleSheet("color: #4caf50; font-size: 11px;")
        else:
            self._action_status.setText("未配置动作（可执行时跳过）")
            self._action_status.setStyleSheet("color: #888888; font-size: 11px;")
        return not errors, errors

    # ------------------------------------------------------------------ 描述表格 <-> JSON

    def _remove_desc_row(self, button: QToolButton) -> None:
        table = self._desc_table
        for row in range(table.rowCount()):
            if table.cellWidget(row, table.columnCount() - 1) is button:
                table.removeRow(row)
                self._rebalance_after_delete()
                self._refresh_weight_label()
                break

    def _delete_selected_rows(self) -> None:
        """删除表格中全部选中行，剩余行按比例补足 100% 权重。"""
        table = self._desc_table
        rows = sorted({index.row() for index in table.selectedIndexes()}, reverse=True)
        if not rows:
            return
        for row in rows:
            table.removeRow(row)
        self._rebalance_after_delete()
        self._refresh_weight_label()

    def _clear_desc_rows(self) -> None:
        """清空全部描述行，便于识别后重新录入。"""
        self._desc_table.setRowCount(0)
        self._json_edit.setPlainText("[]")
        self._refresh_weight_label()

    def eventFilter(self, obj, event) -> bool:
        if (
            obj is getattr(self, "_desc_table", None)
            and event.type() == QEvent.KeyPress
            and event.key() in (Qt.Key_Delete, Qt.Key_Backspace)
        ):
            self._delete_selected_rows()
            return True
        return super().eventFilter(obj, event)

    def _add_desc_row(self, obj: dict | None = None) -> None:
        self._updating_table = True
        table = self._desc_table
        row = table.rowCount()
        table.insertRow(row)
        for col, field in enumerate(self._desc_fields):
            value = obj.get(field, "") if obj else ""
            if field == "weight":
                try:
                    num = float(value) if value not in ("", None) else 0.0
                except (ValueError, TypeError):
                    num = 0.0
                table.setItem(row, col, QTableWidgetItem(f"{num:g}%"))
            else:
                table.setItem(row, col, QTableWidgetItem(str(value)))
        lock_item = QTableWidgetItem()
        lock_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        lock_item.setCheckState(Qt.Unchecked)
        lock_item.setToolTip("锁定后修改其他权重时保持该行不变")
        table.setItem(row, self._lock_column(), lock_item)
        delete_button = QToolButton()
        delete_button.setText("×")
        delete_button.setToolTip("删除该行")
        delete_button.clicked.connect(
            lambda _checked=False, b=delete_button: self._remove_desc_row(b)
        )
        table.setCellWidget(row, self._delete_column(), delete_button)
        self._updating_table = False
        self._refresh_weight_label()

    def _weight_total(self) -> float:
        if "weight" not in self._desc_fields:
            return 0.0
        total = 0.0
        for row in range(self._desc_table.rowCount()):
            total += self._weight_at(row)
        return total

    def _lock_column(self) -> int:
        """锁定开关列：紧跟字段列之后。"""
        return len(self._desc_fields)

    def _delete_column(self) -> int:
        return len(self._desc_fields) + 1

    def _row_locked(self, row: int) -> bool:
        item = self._desc_table.item(row, self._lock_column())
        return item is not None and item.checkState() == Qt.Checked

    def _weight_at(self, row: int) -> float:
        item = self._desc_table.item(row, self._desc_fields.index("weight"))
        if item is None:
            return 0.0
        try:
            return float(item.text().rstrip("%").strip())
        except ValueError:
            return 0.0

    def _set_weight(self, row: int, value: float) -> None:
        self._updating_table = True
        item = self._desc_table.item(row, self._desc_fields.index("weight"))
        if item is not None:
            item.setText(f"{value:g}%")
        self._updating_table = False

    def _redistribute_weights(self, edited_row: int) -> None:
        """编辑权重后的自动重分配。

        当前编辑行与锁定行保持输入值；其余未锁定行按原有比例缩放，
        吸收差额使权重总和恒为 100%（无法满足时靠合计标签红字提示）。
        """
        if "weight" not in self._desc_fields:
            return
        fixed = 0.0
        free_rows: list[int] = []
        for row in range(self._desc_table.rowCount()):
            if row == edited_row or self._row_locked(row):
                fixed += self._weight_at(row)
            else:
                free_rows.append(row)
        remainder = round(100.0 - fixed, 2)
        self._scale_free_rows(free_rows, remainder)

    def _rebalance_after_delete(self) -> None:
        """删除行后按剩余非锁定行的原比例补足权重，保持合计 100%。"""
        if "weight" not in self._desc_fields:
            return
        fixed = 0.0
        free_rows: list[int] = []
        for row in range(self._desc_table.rowCount()):
            if self._row_locked(row):
                fixed += self._weight_at(row)
            else:
                free_rows.append(row)
        self._scale_free_rows(free_rows, round(100.0 - fixed, 2))

    def _scale_free_rows(self, free_rows: list[int], remainder: float) -> None:
        """把 remainder 按原权重比例分配给可调整行，末行吸收四舍五入差额。"""
        if not free_rows:
            return
        old_sum = sum(self._weight_at(row) for row in free_rows)
        if old_sum > 0:
            scaled = {
                row: max(0.0, self._weight_at(row) * remainder / old_sum)
                for row in free_rows
            }
        else:
            share = max(0.0, remainder) / len(free_rows)
            scaled = {row: share for row in free_rows}
        total = 0.0
        for row in free_rows[:-1]:
            value = round(scaled[row], 2)
            self._set_weight(row, value)
            total += value
        self._set_weight(free_rows[-1], max(0.0, round(remainder - total, 2)))

    def _refresh_weight_label(self) -> None:
        total = self._weight_total()
        ok = abs(total - 100.0) < 0.01
        self._weight_label.setText(f"权重合计：{total:g}%" + ("" if ok else "（需等于 100%）"))
        self._weight_label.setStyleSheet(
            f"color: {'#4caf50' if ok else '#f44336'}; font-size: 11px;"
        )

    def _on_item_changed(self, item) -> None:
        if self._updating_table:
            return
        if item.column() == self._lock_column():
            self._refresh_weight_label()
            return
        if "weight" in self._desc_fields and item.column() == self._desc_fields.index("weight"):
            self._redistribute_weights(item.row())
        self._refresh_weight_label()

    def _read_json_data(self) -> list | None:
        raw = self._json_edit.toPlainText().strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw).strip()
        try:
            data = json.loads(raw)
        except (ValueError, TypeError):
            return None
        return data if isinstance(data, list) else None

    def _sync_from_json(self) -> None:
        """按 JSON 字段重建表格列与行，字段完全跟随 JSON。"""
        data = self._read_json_data() or []
        fields: list[str] = []
        for obj in data:
            if isinstance(obj, dict):
                for key in obj:
                    if key not in fields:
                        fields.append(key)
        has_weight = any(isinstance(obj, dict) and "weight" in obj for obj in data)
        if "weight" not in fields:
            fields.append("weight")
        self._desc_fields = fields
        if not has_weight and data:
            share = round(100 / len(data), 2)
            for index, obj in enumerate(data):
                if isinstance(obj, dict):
                    obj["weight"] = (
                        share if index < len(data) - 1 else round(100 - share * (len(data) - 1), 2)
                    )
        table = self._desc_table
        lock_states = [
            self._row_locked(row) for row in range(table.rowCount())
        ]
        table.clear()
        table.setRowCount(0)
        table.setColumnCount(len(fields) + 2)
        table.setHorizontalHeaderLabels(
            ["权重%" if f == "weight" else f for f in fields] + ["锁", ""]
        )
        header = table.horizontalHeader()
        for col in range(len(fields)):
            header.setSectionResizeMode(col, QHeaderView.Stretch)
        if "weight" in fields:
            table.setItemDelegateForColumn(fields.index("weight"), self._weight_delegate)
        header.setSectionResizeMode(self._lock_column(), QHeaderView.Fixed)
        table.setColumnWidth(self._lock_column(), 32)
        header.setSectionResizeMode(self._delete_column(), QHeaderView.Fixed)
        table.setColumnWidth(self._delete_column(), 36)
        for obj in data:
            self._add_desc_row(obj if isinstance(obj, dict) else None)
        for row, locked in enumerate(lock_states[:table.rowCount()]):
            if locked:
                self._updating_table = True
                table.item(row, self._lock_column()).setCheckState(Qt.Checked)
                self._updating_table = False

    def _sync_table_to_json(self) -> None:
        """把表格按当前字段重建为 JSON 数组，切回 JSON 页时同步。"""
        original = self._read_json_data() or []
        data: list[dict] = []
        for row in range(self._desc_table.rowCount()):
            obj: dict = {}
            for col, field in enumerate(self._desc_fields):
                item = self._desc_table.item(row, col)
                text = item.text().strip() if item else ""
                source = (
                    original[row].get(field)
                    if row < len(original) and isinstance(original[row], dict) else ""
                )
                if field == "weight":
                    cleaned = text.rstrip("%").strip()
                    try:
                        obj[field] = float(cleaned) if "." in cleaned else int(cleaned)
                    except ValueError:
                        obj[field] = 0
                elif isinstance(source, (int, float)) and not isinstance(source, bool):
                    try:
                        obj[field] = float(text) if "." in text else int(text)
                    except ValueError:
                        obj[field] = text
                else:
                    obj[field] = text
            data.append(obj)
        self._json_edit.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))

    def _on_desc_tab_changed(self, index: int) -> None:
        if index == self._desc_tabs.indexOf(self._table_page):
            self._sync_from_json()
        elif index == self._desc_tabs.indexOf(self._json_page):
            self._sync_table_to_json()

    # ------------------------------------------------------------------ 图片区

    def _show_full_image(self) -> None:
        source = self._image_preview._source
        if source is None or source.isNull():
            return
        viewer = QDialog(self)
        viewer.setWindowTitle("图片预览")
        viewer.setStyleSheet("QDialog { background: #1e1e1e; }")
        layout = QVBoxLayout(viewer)
        label = QLabel()
        label.setAlignment(Qt.AlignCenter)
        screen = viewer.screen().availableGeometry() if viewer.screen() else None
        max_size = screen.size() if screen else source.size()
        label.setPixmap(
            source.scaled(max_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )
        layout.addWidget(label)
        viewer.resize(label.sizeHint())
        viewer.exec()

    def _refresh_preview(self) -> None:
        pix: QPixmap | None = None
        if self._picked_data:
            pix = self._host._load_scene_pixmap(self._picked_data)
        elif not self._cleared:
            pix = self._host._load_scene_pixmap(self._current_image)
        self._image_preview.set_source(pix)
        self._clear_button.setEnabled(
            bool(self._picked_data or (not self._cleared and self._current_image))
        )

    def _pick_image(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择场景图片", "",
            "图片 (*.png *.jpg *.jpeg *.bmp *.webp)",
        )
        if not file_path:
            return
        try:
            mime = "image/" + (Path(file_path).suffix.lower().lstrip(".") or "png")
            self._picked_data = config.image_to_data_url(file_path, mime)
        except Exception as exc:
            QMessageBox.warning(self, "提示", f"读取图片失败：{exc}")
            return
        self._cleared = False
        self._refresh_preview()

    def _save_frame(self, frame) -> None:
        ok, buf = cv2.imencode(".png", frame)
        if not ok:
            QMessageBox.warning(self, "提示", "画面编码失败")
            return
        self._picked_data = (
            "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("ascii")
        )
        self._cleared = False
        self._host.recognition_frame = frame
        self._refresh_preview()

    def _snap_image(self) -> None:
        """插入最近一次界面识别使用的画面帧（识别时已保存），不是现截。"""
        frame = getattr(self._host, "recognition_frame", None)
        if frame is None:
            QMessageBox.warning(self, "提示", "尚未进行界面识别，请先点击「识别界面」")
            return
        self._save_frame(frame)

    def _clear_image(self) -> None:
        self._picked_data = ""
        self._cleared = True
        self._refresh_preview()

    # ------------------------------------------------------------------ 识别

    def _set_busy(self, busy: bool) -> None:
        self._recognize_button.setText("识别中…" if busy else "识别界面")
        for control in (
            self._recognize_button, self._pick_button, self._snap_button,
            self._clear_button, self._add_row_button, self._action_edit,
        ):
            control.setEnabled(not busy)

    def _collect_desc(self) -> str:
        return self._json_edit.toPlainText().strip()

    def _on_recognized(self, answer: str, elapsed: float) -> None:
        if self._closed:
            return
        rows = config.parse_desc(answer)
        count = len(rows)
        share = round(100 / count, 2) if count else 0
        for index, row in enumerate(rows):
            row["weight"] = share if index < count - 1 else round(100 - share * (count - 1), 2)
        self._json_edit.setPlainText(config.format_desc(rows))
        self._sync_from_json()
        self._host.append_log(
            f"[场景编辑识别]（耗时 {elapsed:.1f}s）：\n{answer}\n{'-' * 28}"
        )

    def _on_recognize_failed(self, message: str) -> None:
        if self._closed:
            return
        QMessageBox.warning(self, "识别失败", message)

    def _on_worker_finished(self) -> None:
        self._worker = None
        if not self._closed:
            self._set_busy(False)

    def _recognize_scene(self) -> None:
        if self._worker is not None:
            return
        worker = recognize_screen(
            self._window,
            parent=self,
            on_frame=self._save_frame,
            on_ready=self._on_recognized,
            on_failed=self._on_recognize_failed,
            on_finished=self._on_worker_finished,
        )
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        self._set_busy(True)

    def _on_dialog_finished(self, _result: int) -> None:
        self._closed = True
        worker = self._worker
        if worker is None:
            return
        for signal, slot in (
            (worker.result_ready, self._on_recognized),
            (worker.failed, self._on_recognize_failed),
            (worker.finished, self._on_worker_finished),
        ):
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass

    # ------------------------------------------------------------------ 提交

    def _on_accept(self) -> None:
        if self._desc_tabs.currentWidget() is self._json_page:
            self._sync_from_json()
        else:
            self._sync_table_to_json()
        total = self._weight_total()
        if abs(total - 100.0) >= 0.01:
            QMessageBox.warning(
                self, "提示", f"权重合计必须等于 100%（当前 {total:g}%）"
            )
            return
        valid, action_errors = self._validate_actions()
        if not valid:
            QMessageBox.warning(self, "动作格式错误", "\n".join(action_errors))
            return
        self.accept()

    def build_result(self) -> dict[str, str] | None:
        """对话框 Accepted 后收集结果；场景名为空时提示并返回 None。"""
        name = self._name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "场景名不能为空")
            return None
        image = self._current_image if not self._cleared else ""
        if self._picked_data:
            image = self._picked_data
        try:
            feature_data = json.loads(self._collect_desc())
            if not isinstance(feature_data, list):
                feature_data = []
        except (ValueError, TypeError):
            feature_data = []
        return {
            "name": name,
            "feature": feature_data,
            "image": image,
            "action": self._action_edit.toPlainText().strip(),
        }
