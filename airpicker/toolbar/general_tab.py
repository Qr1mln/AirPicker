# -*- coding: utf-8 -*-
"""设置弹窗「通用设置」页：排列、目录、截图命名与代码回写表达式。

执行逻辑流程图：

```mermaid
flowchart TD
    A[GeneralTab 构造] --> B[渲染目录 布局 表达式输入]
    B --> C[_update_previews 生成命名预览]
    D[_browse 选择目录] --> E[更新目录输入并保存]
    F[_on_name_mode_changed] --> G[_reset_seq_counter 重置序号]
    H[_preview_dir] --> I[显示目录示例]
    J[各 getter/setter] --> K[读写 settings 对应字段]
```
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core import screenshot_naming
from ..core.constants import ROOT, SCREENSHOT_DIR


class GeneralTab(QWidget):
    """通用设置页：工具栏排列、目录选择、截图命名与回写表达式。"""

    def __init__(
        self,
        horizontal: bool = False,
        resource_dir: Path | str = "",
        screenshot_dir: Path | str = "",
        screenshot_name_mode: str = "random",
        screenshot_random_expr: str = "screen_{datetime}_{ms}",
        screenshot_seq_expr: str = "screen_{0000}",
        screenshot_seq_next: int | None = None,
        project_dir: Path | str = "",
        coord_expr: str = "({x}, {y})",
        tpl_expr: str = 'Template(r"{path}", record_pos=({rx}, {ry}), resolution=({rw}, {rh}))',
        swipe_expr: str = "swipe(({x1}, {y1}), ({x2}, {y2}))",
        lock_ratio: bool = True,
        docked: bool = False,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)

        self.combo = QComboBox()
        self.combo.addItem("竖向悬浮", "vertical")
        self.combo.addItem("横向悬浮", "horizontal")
        self.combo.addItem("固定到画面上方", "docked")
        mode = "docked" if docked else ("horizontal" if horizontal else "vertical")
        self.combo.setCurrentIndex(max(0, self.combo.findData(mode)))
        form.addRow("工具栏排列", self.combo)

        self.aspect_check = QCheckBox("设备画面保持宽高比（取消则拉伸填满画面区）")
        self.aspect_check.setChecked(bool(lock_ratio))
        form.addRow("", self.aspect_check)

        project_widget = QWidget()
        project_row = QHBoxLayout(project_widget)
        project_row.setContentsMargins(0, 0, 0, 0)
        project_row.setSpacing(6)
        self.project_edit = QLineEdit(str(project_dir))
        self.project_edit.setPlaceholderText("留空则相对 airpicker/scripts 计算")
        project_browse = QPushButton("浏览...")
        project_browse.clicked.connect(lambda: self._browse(self.project_edit, "选择项目目录"))
        project_row.addWidget(self.project_edit, 1)
        project_row.addWidget(project_browse)
        form.addRow("项目目录", project_widget)

        dir_widget = QWidget()
        dir_row = QHBoxLayout(dir_widget)
        dir_row.setContentsMargins(0, 0, 0, 0)
        dir_row.setSpacing(6)
        self.dir_edit = QLineEdit(str(resource_dir))
        self.dir_edit.setPlaceholderText("留空则使用项目 pics 目录")
        browse = QPushButton("浏览...")
        browse.clicked.connect(lambda: self._browse(self.dir_edit, "选择资源目录"))
        dir_row.addWidget(self.dir_edit, 1)
        dir_row.addWidget(browse)
        form.addRow("资源目录", dir_widget)

        shot_widget = QWidget()
        shot_row = QHBoxLayout(shot_widget)
        shot_row.setContentsMargins(0, 0, 0, 0)
        shot_row.setSpacing(6)
        self.shot_edit = QLineEdit(str(screenshot_dir))
        self.shot_edit.setPlaceholderText("留空则使用项目 screenshots 目录")
        shot_browse = QPushButton("浏览...")
        shot_browse.clicked.connect(lambda: self._browse(self.shot_edit, "选择截图目录"))
        shot_row.addWidget(self.shot_edit, 1)
        shot_row.addWidget(shot_browse)
        form.addRow("截图目录", shot_widget)

        self.name_combo = QComboBox()
        self.name_combo.addItem("随机", "random")
        self.name_combo.addItem("序号", "sequence")
        index = self.name_combo.findData(screenshot_name_mode)
        self.name_combo.setCurrentIndex(max(0, index))
        form.addRow("截图命名", self.name_combo)

        self.expr_label = QLabel("随机表达式")
        self.name_stack = QStackedWidget()

        random_page = QWidget()
        random_layout = QVBoxLayout(random_page)
        random_layout.setContentsMargins(0, 0, 0, 0)
        random_layout.setSpacing(4)
        self.random_expr_edit = QLineEdit(screenshot_random_expr)
        self.random_preview = QLabel()
        self.random_preview.setStyleSheet("color: #6ab04c; font-size: 11px;")
        random_hint = QLabel(screenshot_naming.NAME_HINT)
        random_hint.setStyleSheet("color: #888; font-size: 11px;")
        random_hint.setWordWrap(True)
        random_layout.addWidget(self.random_expr_edit)
        random_layout.addWidget(self.random_preview)
        random_layout.addWidget(random_hint)

        seq_page = QWidget()
        seq_layout = QVBoxLayout(seq_page)
        seq_layout.setContentsMargins(0, 0, 0, 0)
        seq_layout.setSpacing(4)
        self.seq_expr_edit = QLineEdit(screenshot_seq_expr)
        self.seq_preview = QLabel()
        self.seq_preview.setStyleSheet("color: #6ab04c; font-size: 11px;")
        seq_hint = QLabel(screenshot_naming.SEQ_HINT)
        seq_hint.setStyleSheet("color: #888; font-size: 11px;")
        seq_hint.setWordWrap(True)

        counter_widget = QWidget()
        counter_row = QHBoxLayout(counter_widget)
        counter_row.setContentsMargins(0, 0, 0, 0)
        counter_row.setSpacing(6)
        self.seq_spin = QSpinBox()
        self.seq_spin.setRange(0, 999999)
        initial_next = (
            screenshot_seq_next if screenshot_seq_next is not None
            else screenshot_naming.next_sequence_number(self._preview_dir(), screenshot_seq_expr)
        )
        self.seq_spin.setValue(max(0, int(initial_next)))
        reset_counter = QPushButton("重置计数")
        reset_counter.clicked.connect(self._reset_seq_counter)
        counter_row.addWidget(QLabel("当前计数"))
        counter_row.addWidget(self.seq_spin, 1)
        counter_row.addWidget(reset_counter)

        seq_layout.addWidget(self.seq_expr_edit)
        seq_layout.addWidget(self.seq_preview)
        seq_layout.addWidget(counter_widget)
        seq_layout.addWidget(seq_hint)

        self.name_stack.addWidget(random_page)
        self.name_stack.addWidget(seq_page)
        form.addRow(self.expr_label, self.name_stack)

        self.random_expr_edit.textChanged.connect(self._update_previews)
        self.seq_expr_edit.textChanged.connect(self._update_previews)
        self.seq_spin.valueChanged.connect(self._update_previews)
        self.shot_edit.textChanged.connect(self._update_previews)
        self.name_combo.currentIndexChanged.connect(self._on_name_mode_changed)

        self.expr_edit = QLineEdit(coord_expr)
        form.addRow("坐标回写", self.expr_edit)
        coord_hint = QLabel("变量：{x}=X坐标，{y}=Y坐标（可任意组合，如 ({x}, {y})）")
        coord_hint.setStyleSheet("color: #888; font-size: 11px;")
        coord_hint.setWordWrap(True)
        form.addRow("", coord_hint)

        self.tpl_edit = QLineEdit(tpl_expr)
        form.addRow("模板回写", self.tpl_edit)
        tpl_hint = QLabel(
            "变量：{name}=文件名，{path}=相对路径，\n"
            "{rx}/{ry}=模板中心偏移(-0.5~0.5)，{rw}/{rh}=屏幕宽高（可任意组合）"
        )
        tpl_hint.setStyleSheet("color: #888; font-size: 11px;")
        tpl_hint.setWordWrap(True)
        form.addRow("", tpl_hint)

        self.swipe_edit = QLineEdit(swipe_expr)
        form.addRow("滑动回写", self.swipe_edit)
        swipe_hint = QLabel("变量：{x1}/{y1}=起点，{x2}/{y2}=终点（可任意组合）")
        swipe_hint.setStyleSheet("color: #888; font-size: 11px;")
        swipe_hint.setWordWrap(True)
        form.addRow("", swipe_hint)

        layout.addLayout(form)
        self._on_name_mode_changed()
        self._update_previews()

    def is_horizontal(self) -> bool:
        return self.combo.currentData() in ("horizontal", "docked")

    def is_docked(self) -> bool:
        return self.combo.currentData() == "docked"

    def _browse(self, target: QLineEdit, title: str) -> None:
        start = target.text().strip()
        chosen = QFileDialog.getExistingDirectory(self, title, start)
        if chosen:
            target.setText(chosen)

    def resource_dir(self) -> str:
        return self.dir_edit.text().strip()

    def screenshot_dir(self) -> str:
        return self.shot_edit.text().strip()

    def _reset_seq_counter(self) -> None:
        self.seq_spin.setValue(0)

    def _on_name_mode_changed(self) -> None:
        is_sequence = self.name_combo.currentData() == screenshot_naming.SCREENSHOT_NAME_SEQUENCE
        self.name_stack.setCurrentIndex(1 if is_sequence else 0)
        self.expr_label.setText("序号表达式" if is_sequence else "随机表达式")

    def _preview_dir(self) -> Path:
        raw = self.shot_edit.text().strip()
        if not raw:
            return SCREENSHOT_DIR
        path = Path(raw).expanduser()
        return path if path.is_absolute() else (ROOT / path)

    def _update_previews(self) -> None:
        out_dir = self._preview_dir()
        random_name = screenshot_naming.preview_name(
            self.random_expr_edit.text(), screenshot_naming.SCREENSHOT_NAME_RANDOM, out_dir
        )
        seq_name = screenshot_naming.preview_name(
            self.seq_expr_edit.text(), screenshot_naming.SCREENSHOT_NAME_SEQUENCE,
            out_dir, self.seq_spin.value(),
        )
        self.random_preview.setText(f"预览：{random_name}")
        self.seq_preview.setText(f"预览：{seq_name}")

    def screenshot_name_mode(self) -> str:
        return str(self.name_combo.currentData() or screenshot_naming.SCREENSHOT_NAME_RANDOM)

    def screenshot_random_expr(self) -> str:
        return self.random_expr_edit.text().strip()

    def screenshot_seq_expr(self) -> str:
        return self.seq_expr_edit.text().strip()

    def screenshot_seq_next(self) -> int:
        return int(self.seq_spin.value())

    def project_dir(self) -> str:
        return self.project_edit.text().strip()

    def coord_expr(self) -> str:
        return self.expr_edit.text().strip()

    def tpl_expr(self) -> str:
        return self.tpl_edit.text().strip()

    def swipe_expr(self) -> str:
        return self.swipe_edit.text().strip()

    def lock_ratio(self) -> bool:
        return self.aspect_check.isChecked()
