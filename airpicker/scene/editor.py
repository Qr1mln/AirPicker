# -*- coding: utf-8 -*-
"""场景编辑对话框与入口（Poco 模式）。

保留原版的图片预览（自适应缩放、双击看大图、选择/清除），
控件树的展示与采集也在本对话框内完成。


执行逻辑流程图：

```mermaid
flowchart TD
    A[SceneEditorDialog 打开编辑器] --> B[_load_pixmap 加载底图]
    B --> C[_refresh_preview 刷新预览]
    C --> D[双击图片或按钮操作]
    D --> E[_snap_screenshot 从屏幕截图]
    D --> F[_show_full_image 查看大图]
    G[_on_dump 抓取控件树] --> H[_on_tree_updated 填充树视图]
    I[_on_capture 选取控件特征] --> J[更新场景描述文本]
    K0[插入 touch/swipe/keyevent/sleep 按钮] --> K1[_insert_action 插入参数留空的骨架并定位光标]
    K[_validate 校验必填字段] --> L[build_result 生成场景数据]
    L --> M[保存并关闭对话框]
```
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from . import config
from .actions import parse_actions
from .cards import tree_node_count
from .image_preview import ImagePreview
from .tree_view import fill_tree_widget, make_tree_widget


class SceneEditorDialog(QDialog):
    """新增 / 编辑场景：图片预览 + 名称/描述/动作 + 控件树基准。"""

    def __init__(self, parent=None, scene: dict | None = None, host=None):
        super().__init__(parent)
        self.setWindowTitle("编辑场景")
        self.setMinimumWidth(760)
        self._host = host
        is_new = scene is None
        scene = scene or {}
        self._tree = scene.get("tree")
        self._shown_tree: dict | None = None
        self._current_image = scene.get("image", "") if scene else ""
        self._picked_data = ""
        self._cleared = False

        root = QHBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        # 左列：图片预览（双击看大图）
        image_column = QVBoxLayout()
        image_column.setContentsMargins(0, 0, 8, 0)
        image_label = QLabel("图片")
        image_label.setStyleSheet("color: #dddddd;")
        image_label.setAlignment(Qt.AlignCenter)
        image_column.addWidget(image_label)
        self._image_preview = ImagePreview()
        self._image_preview.setToolTip("双击查看大图")
        self._image_preview.double_clicked.connect(self._show_full_image)
        image_column.addWidget(self._image_preview, 1)
        root.addLayout(image_column, 0)

        # 右列：表单
        right = QVBoxLayout()
        right.setSpacing(8)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        initial_name = config.next_scene_name() if is_new else scene.get("name", "")
        self.name_edit = QLineEdit(initial_name)
        self.name_edit.setPlaceholderText("场景名称")
        form.addRow("名称", self.name_edit)

        feature = scene.get("feature", [])
        summary = (
            "、".join(str(r.get("text", "")) for r in feature if isinstance(r, dict))
            if isinstance(feature, list) else str(feature)
        )[:100] or "（无描述）"
        self.desc_label = QLabel(summary)
        self.desc_label.setStyleSheet("color: #aaaaaa; font-size: 11px;")
        self.desc_label.setWordWrap(True)
        form.addRow("描述", self.desc_label)

        raw_threshold = scene.get("threshold")
        custom_threshold = (
            isinstance(raw_threshold, (int, float)) and not isinstance(raw_threshold, bool)
            and 0 < raw_threshold <= 1
        )
        self.threshold_check = QCheckBox("独立阈值（不勾则跟随默认值）")
        self.threshold_check.setChecked(custom_threshold)
        self.threshold_spin = QDoubleSpinBox()
        self.threshold_spin.setRange(0.05, 1.0)
        self.threshold_spin.setDecimals(2)
        self.threshold_spin.setSingleStep(0.05)
        self.threshold_spin.setValue(
            float(raw_threshold) if custom_threshold
            else float(config.load()["similarity_threshold"])
        )
        self.threshold_spin.setEnabled(custom_threshold)
        self.threshold_spin.setToolTip("仅该场景使用的匹配阈值；未勾选时使用设置页的默认阈值")
        self.threshold_check.toggled.connect(self.threshold_spin.setEnabled)
        threshold_row = QHBoxLayout()
        threshold_row.addWidget(self.threshold_check)
        threshold_row.addWidget(self.threshold_spin)
        threshold_row.addStretch(1)
        form.addRow("匹配阈值", threshold_row)

        image_row = QHBoxLayout()
        snap_button = QPushButton("截图")
        snap_button.setToolTip("抓取当前设备画面作为场景图片")
        snap_button.clicked.connect(self._snap_screenshot)
        self.dump_button = QPushButton("刷新控件树")
        self.dump_button.setToolTip("dump 当前界面控件树（需已连接设备）")
        self.dump_button.clicked.connect(self._on_dump)
        self.capture_button = QPushButton("采集为基准")
        self.capture_button.setToolTip("把当前展示的控件树设为该场景的匹配基准")
        self.capture_button.clicked.connect(self._on_capture)
        clear_button = QPushButton("清除图片")
        clear_button.clicked.connect(self._clear_image)
        self._clear_button = clear_button
        for button in (snap_button, self.dump_button, self.capture_button, clear_button):
            image_row.addWidget(button)
        image_row.addStretch(1)
        self.baseline_label = QLabel(self._baseline_text())
        self.baseline_label.setStyleSheet(
            f"color: {'#6ab04c' if self._tree else '#f44336'}; font-size: 11px;"
        )
        image_row.addWidget(self.baseline_label)
        form.addRow("采集操作", image_row)
        right.addLayout(form)

        self.tree_view = make_tree_widget()
        self.tree_view.setMinimumHeight(180)
        right.addWidget(self.tree_view, 1)
        self.tree_status = QLabel("")
        self.tree_status.setStyleSheet("color: #888888; font-size: 11px;")
        right.addWidget(self.tree_status)

        action_header = QHBoxLayout()
        action_header.addWidget(QLabel("动作（每行一条）："))
        for label, template, caret in (
            ("touch", "touch()", 6),
            ("swipe", "swipe()", 6),
            ("keyevent", 'keyevent("BACK")', 16),
            ("sleep", "sleep()", 6),
        ):
            button = QPushButton(f"插入 {label}")
            if label == "sleep":
                tip = "插入延迟骨架，参数为秒数，如 sleep(0.5)"
            elif label == "keyevent":
                tip = '插入默认返回键动作 keyevent("BACK")'
            else:
                tip = f"插入一条 {label} 动作骨架，参数留空待填"
            button.setToolTip(tip)
            button.clicked.connect(
                lambda _checked=False, t=template, c=caret: self._insert_action(t, c)
            )
            action_header.addWidget(button)
        action_header.addStretch(1)
        right.addLayout(action_header)
        self.action_edit = QPlainTextEdit(scene.get("action", ""))
        self.action_edit.setPlaceholderText(
            'touch((540, 1200))\nswipe((540, 1500), (540, 600))\nkeyevent("BACK")\nsleep(0.5)'
        )
        self.action_edit.setMinimumHeight(120)
        right.addWidget(self.action_edit)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #f44336; font-size: 11px;")
        self.error_label.setWordWrap(True)
        right.addWidget(self.error_label)
        self.action_edit.textChanged.connect(self._validate)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        ok = QPushButton("确定")
        cancel = QPushButton("取消")
        ok.setFixedWidth(80)
        cancel.setFixedWidth(80)
        ok.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(ok)
        buttons.addWidget(cancel)
        right.addLayout(buttons)
        root.addLayout(right, 1)

        self._validate()
        self._refresh_preview()
        if self._host is not None:
            self._host.tree_updated.connect(self._on_tree_updated)
        if isinstance(self._tree, dict):
            self._shown_tree = self._tree
            count = fill_tree_widget(self.tree_view, self._tree)
            self.tree_status.setText(f"已显示场景基准（{count} 节点）")

    # ---------------- 图片 ----------------
    def _load_pixmap(self, value: str) -> QPixmap | None:
        if not value:
            return None
        raw = config.decode_image(value)
        if raw is not None:
            from PySide6.QtCore import QByteArray
            pix = QPixmap()
            pix.loadFromData(QByteArray(raw))
            if not pix.isNull():
                return pix
        pix = QPixmap(str(config.SCENE_IMAGE_DIR / value))
        return None if pix.isNull() else pix

    def _refresh_preview(self) -> None:
        pix = None
        if self._picked_data:
            pix = self._load_pixmap(self._picked_data)
        elif not self._cleared:
            pix = self._load_pixmap(self._current_image)
        self._image_preview.set_source(pix)
        self._clear_button.setEnabled(
            bool(self._picked_data or (not self._cleared and self._current_image))
        )

    def _show_full_image(self) -> None:
        source = self._image_preview._source
        if source is None or source.isNull():
            return
        viewer = QDialog(self)
        viewer.setWindowTitle("图片预览")
        viewer.setStyleSheet("QDialog { background: #1e1e1e; }")
        layout = QVBoxLayout(viewer)
        label = QLabel()
        screen = viewer.screen().availableGeometry() if viewer.screen() else None
        max_size = screen.size() if screen else source.size()
        label.setPixmap(
            source.scaled(max_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )
        layout.addWidget(label)
        viewer.exec()

    def _snap_screenshot(self) -> None:
        """点击截图：抓取当前设备画面作为场景图片（BGR 帧 → PNG data URL）。"""
        import base64

        import cv2

        window = self._host.window if self._host is not None else None
        get_frame = getattr(window, "_screenshot_frame", None) if window is not None else None
        frame = get_frame() if callable(get_frame) else None
        if frame is None:
            QMessageBox.warning(self, "提示", "暂无设备画面，无法截图")
            return
        try:
            ok, buffer = cv2.imencode(".png", frame)
            if not ok:
                raise ValueError("PNG 编码失败")
            self._picked_data = (
                "data:image/png;base64," + base64.b64encode(buffer.tobytes()).decode("ascii")
            )
        except Exception as exc:
            QMessageBox.warning(self, "提示", f"截图失败：{exc}")
            return
        self._cleared = False
        self._refresh_preview()

    def _clear_image(self) -> None:
        self._picked_data = ""
        self._cleared = True
        self._refresh_preview()

    # ---------------- 控件树 ----------------
    def _baseline_text(self) -> str:
        count = tree_node_count(self._tree)
        return f"基准控件树：{count} 节点" if count else "基准控件树：未采集"

    def _on_dump(self) -> None:
        self.dump_button.setEnabled(False)
        self.dump_button.setText("dump 中…")
        self.tree_status.setText("正在 dump 当前界面…")
        if self._host is not None:
            self._host.dump_requested.emit()
        else:
            self._on_tree_updated(None)

    def _on_tree_updated(self, tree) -> None:
        self.dump_button.setEnabled(True)
        self.dump_button.setText("刷新控件树")
        if not isinstance(tree, dict):
            self._shown_tree = None
            self.tree_status.setText("dump 失败或未连接设备")
            return
        self._shown_tree = tree
        count = fill_tree_widget(self.tree_view, tree)
        self.tree_status.setText(f"当前界面控件树（{count} 节点）")

    def _on_capture(self) -> None:
        tree = getattr(self, "_shown_tree", None)
        if not isinstance(tree, dict):
            self.baseline_label.setText("采集失败：请先刷新控件树")
            self.baseline_label.setStyleSheet("color: #f44336; font-size: 11px;")
            return
        self._tree = tree
        self.baseline_label.setText(self._baseline_text())
        self.baseline_label.setStyleSheet("color: #6ab04c; font-size: 11px;")

    def _insert_action(self, template: str, caret: int) -> None:
        """在当前光标处插入动作骨架，并把光标定位到第一个参数空位。"""
        cursor = self.action_edit.textCursor()
        cursor.clearSelection()
        if cursor.block().text().strip():
            cursor.movePosition(QTextCursor.EndOfBlock)
            cursor.insertText("\n")
        start = cursor.position()
        cursor.insertText(template)
        cursor.setPosition(start + caret)
        self.action_edit.setTextCursor(cursor)
        self.action_edit.setFocus()

    def _validate(self) -> None:
        _actions, errors = parse_actions(self.action_edit.toPlainText())
        self.error_label.setText("\n".join(errors))

    def closeEvent(self, event) -> None:
        if self._host is not None:
            try:
                self._host.tree_updated.disconnect(self._on_tree_updated)
            except (TypeError, RuntimeError):
                pass
        super().closeEvent(event)

    def build_result(self) -> dict:
        image = self._current_image if not self._cleared else ""
        if self._picked_data:
            image = self._picked_data
        return {
            "name": self.name_edit.text().strip(),
            "tree": self._tree,
            "action": self.action_edit.toPlainText().strip(),
            "image": image,
            "threshold": (
                float(self.threshold_spin.value()) if self.threshold_check.isChecked() else None
            ),
        }


class SceneEditorMixin:
    """场景编辑入口，由 ScenePanel 混入。host 提供 current_tree 供采集基准。"""

    def _scene_editor(self, scene: dict | None = None) -> dict | None:
        dialog = SceneEditorDialog(self.window, scene, host=self)
        if dialog.exec() != QDialog.Accepted:
            return None
        data = dialog.build_result()
        if not data["name"]:
            return None
        data["feature"] = (scene or {}).get("feature", [])
        return data
