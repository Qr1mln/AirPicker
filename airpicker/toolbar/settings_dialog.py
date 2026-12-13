# -*- coding: utf-8 -*-
"""悬浮工具栏设置弹窗：组装设备连接 / 通用 / 场景 / 日志四个设置页。

各设置页的实现拆分在同目录 connection_tab / general_tab 与 scene 模块中，
本文件只负责组装 tab 与转发对外 API。


执行逻辑流程图：

```mermaid
flowchart TD
    A[ToolbarSettingsDialog 构造] --> B[创建 QTabWidget]
    B --> C[加入 ConnectionTab 设备页]
    B --> D[加入 GeneralTab 通用页]
    B --> E[加入 SceneSettingsTab 场景页]
    B --> F[加入 SceneLogSettingsTab 日志页]
    G[accept 确定] --> H[汇总各页配置]
    H --> I[发信号通知主窗口回写]
    J[connect_requested] --> K[请求主窗口连接设备]
```
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QPushButton, QTabWidget, QVBoxLayout, QWidget

from ..scene import SceneLogSettingsTab, SceneSettingsTab
from .connection_tab import ConnectionTab
from .general_tab import GeneralTab


class ToolbarSettingsDialog(QDialog):
    """悬浮工具栏设置弹窗。"""

    connect_requested = Signal()
    disconnect_requested = Signal()

    def __init__(
        self,
        horizontal: bool,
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
        connection_status: str = "未连接",
        can_connect: bool = True,
        can_disconnect: bool = False,
        auto_connect: bool = False,
        connection: dict | None = None,
        docked: bool = False,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setMinimumWidth(600)

        self._conn_tab = ConnectionTab(
            connection_status, can_connect, can_disconnect, auto_connect, connection
        )
        self._general_tab = GeneralTab(
            horizontal, resource_dir, screenshot_dir, screenshot_name_mode,
            screenshot_random_expr, screenshot_seq_expr, screenshot_seq_next,
            project_dir, coord_expr, tpl_expr, swipe_expr, lock_ratio,
            docked=docked,
        )

        self.connect_requested = self._conn_tab.connect_requested
        self.disconnect_requested = self._conn_tab.disconnect_requested

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(14)
        tabs = QTabWidget()
        tabs.addTab(self._conn_tab, "设备连接")
        tabs.addTab(self._general_tab, "通用设置")
        tabs.addTab(SceneSettingsTab(self), "场景设置")
        tabs.addTab(SceneLogSettingsTab(self), "日志显示")
        root.addWidget(tabs)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch(1)
        ok = QPushButton("确定")
        cancel = QPushButton("取消")
        ok.setFixedWidth(84)
        cancel.setFixedWidth(84)
        ok.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(ok)
        buttons.addWidget(cancel)
        root.addLayout(buttons)

    # 对外 API：转发到对应设置页，调用方（preferences）无需感知内部拆分。

    def is_horizontal(self) -> bool:
        return self._general_tab.is_horizontal()

    def is_docked(self) -> bool:
        return self._general_tab.is_docked()

    def set_connection_status(
        self, status: str, can_connect: bool, can_disconnect: bool
    ) -> None:
        self._conn_tab.set_connection_status(status, can_connect, can_disconnect)

    def auto_connect(self) -> bool:
        return self._conn_tab.auto_connect()

    def connection(self) -> dict:
        return self._conn_tab.connection()

    def resource_dir(self) -> str:
        return self._general_tab.resource_dir()

    def screenshot_dir(self) -> str:
        return self._general_tab.screenshot_dir()

    def screenshot_name_mode(self) -> str:
        return self._general_tab.screenshot_name_mode()

    def screenshot_random_expr(self) -> str:
        return self._general_tab.screenshot_random_expr()

    def screenshot_seq_expr(self) -> str:
        return self._general_tab.screenshot_seq_expr()

    def screenshot_seq_next(self) -> int:
        return self._general_tab.screenshot_seq_next()

    def project_dir(self) -> str:
        return self._general_tab.project_dir()

    def coord_expr(self) -> str:
        return self._general_tab.coord_expr()

    def tpl_expr(self) -> str:
        return self._general_tab.tpl_expr()

    def swipe_expr(self) -> str:
        return self._general_tab.swipe_expr()

    def lock_ratio(self) -> bool:
        return self._general_tab.lock_ratio()
