# -*- coding: utf-8 -*-
"""场景面板：场景配置 / 状态日志两个可停靠面板。

控件树的展示与采集放在「编辑场景」对话框内，主界面不再单独占用一个面板。


执行逻辑流程图：

```mermaid
flowchart TD
    A[ScenePanel 构造] --> B[_create_docks 创建场景与日志停靠窗]
    B --> C[_build_scene_pane 构建场景列表]
    B --> D[_build_log_pane 构建日志区]
    C --> E[操作场景 增删改与执行]
    D --> F[append_log 追加日志]
    F --> G[_insert_log_text 插入文本]
    G --> H[_rerender_logs 按字段重绘]
    I[_on_match_execute_toggled] --> J[切换匹配后自动执行]
    K[set_visible_all] --> L[控制面板显示隐藏]
```
"""
from __future__ import annotations

from collections import deque

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDockWidget,
    QHBoxLayout,
    QListWidget,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from . import config
from .cards import SceneCardsMixin
from .editor import SceneEditorMixin
from .log_fields import classify, is_visible, notifier

MAX_LOG_ENTRIES = 1000

_DOCK_STYLE = (
    "QDockWidget { background: #1e1e1e; color: #dddddd; border: 1px solid #3a3a3a; }"
    "QDockWidget::title { background: #2b2b2b; color: #dddddd; padding: 4px 8px; "
    "border-bottom: 1px solid #3a3a3a; }"
)
_PANE_STYLE = (
    "QWidget { background: #1e1e1e; color: #dddddd; }"
    "QLabel { color: #dddddd; }"
    "QLineEdit, QTextEdit, QPlainTextEdit, QListWidget, QTreeWidget { background: #2b2b2b; "
    "color: #dddddd; border: 1px solid #3a3a3a; border-radius: 4px; }"
    "QListWidget::item { border: none; background: transparent; }"
    "QPushButton { background: #2b2b2b; color: #dddddd; border: 1px solid #3a3a3a; "
    "border-radius: 4px; padding: 4px 10px; }"
    "QPushButton:hover:!disabled { background: #3a3a3a; }"
    "QPushButton:disabled { color: #666666; }"
    "QPushButton#sceneActionButton { background: #242424; color: #ffffff; "
    "border: 1px solid #3a3a3a; border-radius: 6px; padding: 6px 12px; }"
    "QPushButton#sceneActionButton:hover:!disabled { background: #363636; border-color: #555555; }"
    "QToolButton { background: transparent; color: #aaaaaa; border: none; padding: 2px 5px; }"
    "QToolButton:hover { color: #ffffff; background: #3a3a3a; border-radius: 3px; }"
    "QToolButton#sceneCardButton { background: #242424; color: #dddddd; "
    "border: 1px solid #3a3a3a; border-radius: 4px; padding: 2px 6px; }"
    "QToolButton#sceneCardButton:hover { background: #3a3a3a; color: #ffffff; }"
    "QFrame { background: #292929; border: 1px solid #3a3a3a; border-radius: 6px; }"
)


class ScenePanel(SceneCardsMixin, SceneEditorMixin, QObject):
    """构建场景配置 / 状态日志两个可停靠面板。"""

    match_requested = Signal()
    dump_requested = Signal()          # 编辑对话框请求 dump 当前控件树
    tree_updated = Signal(object)      # dump 完成，把控件树回传给对话框
    auto_loop_toggled = Signal(bool)
    loop_interval_changed = Signal(int)

    def __init__(self, window: QWidget):
        super().__init__(window)
        self.window = window
        self.current_tree: dict | None = None
        self._log_entries: deque[tuple[str, str]] = deque(maxlen=MAX_LOG_ENTRIES)
        self._docks: list[QDockWidget] = []
        notifier.changed.connect(self._rerender_logs)
        self._create_docks()
        extra = "QMainWindow::separator, QSplitter::handle { background: #3a3a3a; }"
        self.window.setStyleSheet((self.window.styleSheet() or "") + "\n" + extra)

    def _create_docks(self) -> None:
        self.scene_dock = self._make_dock("sceneConfigDock", "场景配置")
        self.log_dock = self._make_dock("sceneLogDock", "状态日志")
        self._docks = [self.scene_dock, self.log_dock]
        self._build_scene_pane()
        self._build_log_pane()

    def _make_dock(self, object_name: str, title: str) -> QDockWidget:
        dock = QDockWidget(title, self.window)
        dock.setObjectName(object_name)
        dock.setAllowedAreas(Qt.AllDockWidgetAreas)
        dock.setFeatures(
            QDockWidget.DockWidgetClosable
            | QDockWidget.DockWidgetMovable
            | QDockWidget.DockWidgetFloatable
        )
        dock.setStyleSheet(_DOCK_STYLE)
        self.window.addDockWidget(Qt.RightDockWidgetArea, dock)
        return dock

    @staticmethod
    def _pane(dock: QDockWidget, margins=(10, 8, 10, 8)) -> QWidget:
        pane = QWidget()
        pane.setStyleSheet(_PANE_STYLE)
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(*margins)
        layout.setSpacing(8)
        dock.setWidget(pane)
        return pane

    def set_current_tree(self, tree: dict | None) -> None:
        """保存最近一次 dump 的控件树并通知正在打开的编辑对话框。"""
        self.current_tree = tree
        self.tree_updated.emit(tree)

    # -------- 场景配置面板 --------
    def _build_scene_pane(self) -> None:
        pane = self._pane(self.scene_dock)
        layout = pane.layout()

        self.scene_list = QListWidget()
        self.scene_list.setObjectName("sceneList")
        self.scene_list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.scene_list.setSpacing(4)
        self.scene_list.itemDoubleClicked.connect(self._edit_scene_item)
        layout.addWidget(self.scene_list)

        row = QHBoxLayout()
        add_button = QPushButton("+ 添加场景")
        add_button.setObjectName("sceneActionButton")
        add_button.clicked.connect(self._add_scene)
        edit_button = QPushButton("编辑选中")
        edit_button.setObjectName("sceneActionButton")
        edit_button.clicked.connect(self._edit_selected_scene)
        self.match_button = QPushButton("匹配场景")
        self.match_button.setObjectName("sceneActionButton")
        self.match_button.setToolTip("用当前控件树与场景基准树比对")
        self.match_button.clicked.connect(self.match_requested.emit)
        for button in (add_button, edit_button, self.match_button):
            row.addWidget(button)
        layout.addLayout(row)

        exec_row = QHBoxLayout()
        self.match_execute_check = QCheckBox("匹配后执行动作")
        self.match_execute_check.setToolTip("匹配到场景后自动执行该场景配置的动作")
        self.match_execute_check.setChecked(bool(config.load()["match_execute_action"]))
        self.match_execute_check.toggled.connect(self._on_match_execute_toggled)
        exec_row.addWidget(self.match_execute_check)
        exec_row.addStretch(1)
        layout.addLayout(exec_row)

        loop_row = QHBoxLayout()
        self._auto_loop_running = False
        cfg = config.load()
        self.loop_start_button = QPushButton("▶ 开始")
        self.loop_start_button.setToolTip("开启后按间隔反复执行「匹配场景」")
        self.loop_start_button.clicked.connect(lambda: self._set_auto_loop(True))
        self.loop_stop_button = QPushButton("■ 停止")
        self.loop_stop_button.setToolTip("停止自动循环（当前轮自然结束）")
        self.loop_stop_button.clicked.connect(lambda: self._set_auto_loop(False))
        self.loop_interval_spin = QSpinBox()
        self.loop_interval_spin.setRange(200, 60000)
        self.loop_interval_spin.setSingleStep(100)
        self.loop_interval_spin.setValue(int(cfg["auto_loop_interval_ms"]))
        self.loop_interval_spin.setSuffix(" ms")
        self.loop_interval_spin.valueChanged.connect(self._on_loop_interval_changed)
        loop_row.addWidget(self.loop_start_button)
        loop_row.addWidget(self.loop_stop_button)
        loop_row.addWidget(self.loop_interval_spin)
        loop_row.addStretch(1)
        layout.addLayout(loop_row)
        self._update_loop_buttons()
        self._refresh_scene_list()

    def _build_log_pane(self) -> None:
        pane = self._pane(self.log_dock, (10, 6, 10, 8))
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(MAX_LOG_ENTRIES)
        self.log_view.setPlaceholderText("控件树、匹配结果、动作执行等信息将显示在这里")
        self.log_view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.log_view.customContextMenuRequested.connect(self._show_log_menu)
        pane.layout().addWidget(self.log_view)

    # -------- 对外接口 --------
    @property
    def docks(self) -> list[QDockWidget]:
        return list(self._docks)

    def any_visible(self) -> bool:
        return any(not dock.isHidden() for dock in self._docks)

    def all_visible(self) -> bool:
        return bool(self._docks) and all(not dock.isHidden() for dock in self._docks)

    def set_visible_all(self, visible: bool) -> None:
        for dock in self._docks:
            dock.setVisible(bool(visible))

    @staticmethod
    def _dock_object_name(key: str) -> str | None:
        return {
            "scene_config_visible": "sceneConfigDock",
            "scene_log_visible": "sceneLogDock",
        }.get(key)

    def _dock_for(self, key: str) -> QDockWidget | None:
        object_name = self._dock_object_name(key)
        if object_name is None:
            return None
        return next((dock for dock in self._docks if dock.objectName() == object_name), None)

    def dock_visible(self, key: str) -> bool:
        dock = self._dock_for(key)
        return dock is not None and not dock.isHidden()

    def set_dock_visible(self, key: str, visible: bool) -> None:
        dock = self._dock_for(key)
        if dock is not None:
            dock.setVisible(bool(visible))

    def scenes(self) -> list[dict]:
        """供匹配使用的场景（名称非空且已采集基准树）。"""
        return [
            {
                "name": s.get("name", ""),
                "tree": s.get("tree"),
                "threshold": s.get("threshold"),
            }
            for s in config.load()["scenes"]
            if s.get("name") and isinstance(s.get("tree"), dict)
        ]

    def append_log(self, text: str, field: str | None = None) -> None:
        resolved = field or classify(text)
        self._log_entries.append((resolved, text))
        if is_visible(resolved):
            self._insert_log_text(text)

    def _insert_log_text(self, text: str) -> None:
        cursor = self.log_view.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.log_view.setTextCursor(cursor)
        self.log_view.insertPlainText(text + "\n")
        cursor = self.log_view.textCursor()
        cursor.movePosition(QTextCursor.End)
        self.log_view.setTextCursor(cursor)

    def _rerender_logs(self) -> None:
        self.log_view.clear()
        for field, text in self._log_entries:
            if is_visible(field):
                self._insert_log_text(text)

    def _on_match_execute_toggled(self, checked: bool) -> None:
        config.save(match_execute_action=bool(checked))

    @property
    def auto_loop_running(self) -> bool:
        return self._auto_loop_running

    def _set_auto_loop(self, enabled: bool) -> None:
        if enabled == self._auto_loop_running:
            return
        self._auto_loop_running = bool(enabled)
        config.save(auto_loop=self._auto_loop_running)
        self._update_loop_buttons()
        self.auto_loop_toggled.emit(self._auto_loop_running)

    def _update_loop_buttons(self) -> None:
        self.loop_start_button.setEnabled(not self._auto_loop_running)
        self.loop_stop_button.setEnabled(self._auto_loop_running)

    def _on_loop_interval_changed(self, value: int) -> None:
        config.save(auto_loop_interval_ms=int(value))
        self.loop_interval_changed.emit(int(value))

    def _show_log_menu(self, pos) -> None:
        menu = QMenu(self.log_view)
        copy_action = menu.addAction("复制")
        copy_action.setEnabled(self.log_view.textCursor().hasSelection())
        clear_action = menu.addAction("清除日志")
        action = menu.exec(self.log_view.mapToGlobal(pos))
        if action == copy_action:
            self.log_view.copy()
        elif action == clear_action:
            self.log_view.clear()
            self._log_entries.clear()
