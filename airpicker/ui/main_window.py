# -*- coding: utf-8 -*-
"""主窗口：装配工具栏、交互 Mixin 与场景扩展，自身只保留初始化与生命周期。

执行逻辑流程图：

```mermaid
flowchart TD
    A[MainWindow 构造] --> B[初始化设备与交互状态字段]
    B --> C[创建 ScreenWidget 设为中央部件]
    C --> D[创建 FloatingToolbar 并绑定回调]
    D --> E[构造 SceneAddon 场景扩展]
    E --> F[初始化窗口几何定时器]
    F --> G{构造时已传入设备?}
    G -- 是 --> H[记录连接成功日志]
    G -- 否 --> I[提示未连接 可设置中连接]
    J[open_toolbar_settings] --> K[弹出设置窗并回写各项配置]
    L[关闭程序时] --> M[标记关闭并保存窗口状态]
```
"""
from __future__ import annotations

import logging

import numpy as np
from PySide6.QtCore import QPoint, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QDialog, QMainWindow, QVBoxLayout, QWidget

from ..core import settings
from ..core.constants import APP_ICON, MAX_H, MAX_W, MODE_GESTURE
from ..interactions import (
    CoordPickMixin,
    DeviceConnectionMixin,
    DeviceKeyMixin,
    GestureMixin,
    InteractionModeMixin,
    ScreenshotMixin,
    SelectionMixin,
)
from .preview import PreviewMixin
from ..scene import SceneAddon
from .screen_widget import ScreenWidget
from ..toolbar import FloatingToolbar, ToolbarSettingsDialog
from .window_geometry import WindowGeometryMixin

logger = logging.getLogger(__name__)


class MainWindow(
    PreviewMixin,
    WindowGeometryMixin,
    InteractionModeMixin,
    GestureMixin,
    SelectionMixin,
    CoordPickMixin,
    DeviceConnectionMixin,
    DeviceKeyMixin,
    ScreenshotMixin,
    QMainWindow,
):
    connectionStateChanged = Signal(str, bool, bool)  # 状态文本、可连接、可断开

    def __init__(self, device=None, screen_wh: tuple[int, int] | None = None):
        super().__init__()
        self.device = device
        self._connecting = False
        self._connect_worker = None
        self.latest_bgr: np.ndarray | None = None
        self.frozen_bgr: np.ndarray | None = None
        self.drag_start: QPoint | None = None
        self.drag_end: QPoint | None = None
        self.dragging = False
        self.gesture_start: QPoint | None = None
        self.gesture_end: QPoint | None = None
        self.gesturing = False
        self.frame_times: list[float] = []
        self._last_title = ""
        self._preview_started = False
        self._preview_paused = False
        self._closing = False
        self._capture_worker = None
        self._toolbar_dragging = False
        self._screen_wh = tuple(screen_wh) if screen_wh else None
        self._device_frame_wh: tuple[int, int] | None = None
        self.interaction_mode = MODE_GESTURE
        self.cursor_pos: QPoint | None = None

        cur_settings = settings.load_settings()
        self._lock_ratio = settings.get_lock_ratio(cur_settings)

        self.setWindowTitle("AirPicker · 未连接设备" if device is None else "AirPicker")
        self.setWindowIcon(QIcon(str(APP_ICON)))
        self.screen = ScreenWidget(self)
        self._screen_host = QWidget(self)
        self._screen_layout = QVBoxLayout(self._screen_host)
        self._screen_layout.setContentsMargins(0, 0, 0, 0)
        self._screen_layout.setSpacing(0)
        self._screen_layout.addWidget(self.screen)
        self.setCentralWidget(self._screen_host)
        if device is None:
            self.screen.setText("未连接设备\n请在设置中点击「连接设备」")
        saved_size = settings.get_window_size(cur_settings)
        if saved_size:
            self.resize(*saved_size)
        elif self._screen_wh:
            init_w, init_h = self._aspect_size(*self._screen_wh)
            self.resize(init_w, init_h)
        else:
            self.resize(MAX_W, MAX_H)

        docked = settings.get_toolbar_docked(cur_settings)
        horizontal = True if docked else settings.get_toolbar_horizontal(cur_settings)
        self.toolbar = FloatingToolbar(self, self.screen, self._screen_layout)
        self.toolbar.set_horizontal(horizontal)
        self.toolbar.set_docked(docked)
        self.toolbar.drag_state_changed.connect(self.set_toolbar_dragging)
        self.toolbar.settings_clicked.connect(self.open_toolbar_settings)
        self.toolbar.connection_toggled.connect(self.toggle_connection)
        self.connectionStateChanged.connect(self._on_connection_state_for_toolbar)
        self.toolbar.screenshot_clicked.connect(self.capture_screenshot)
        self.toolbar.select_clicked.connect(self.start_select_mode)
        self.toolbar.coord_clicked.connect(self.start_pick_coord)
        self.toolbar.swipe_clicked.connect(self.start_swipe_mode)
        self.toolbar.back_clicked.connect(self.device_back)
        self.toolbar.home_clicked.connect(self.device_home)

        self.scene_addon = SceneAddon(self)

        if device is not None:
            method = getattr(getattr(device, "screen_proxy", None), "method_name", "MINICAP")
            logger.info(f"设备连接成功（{method}）")
            logger.info("[信息] 默认模式：单击=点击设备，拖拽=滑动设备；工具栏可切换框选 / 取点")
        else:
            logger.info("[信息] 未连接设备，可在设置中连接或开启自动连接")

    # -------- 设置弹窗 --------
    def open_toolbar_settings(self) -> None:
        cur = settings.load_settings()
        dialog = ToolbarSettingsDialog(
            self.toolbar.is_horizontal(),
            settings.get_resource_dir(cur),
            settings.get_screenshot_dir(cur),
            settings.get_screenshot_name_mode(cur),
            settings.get_screenshot_random_expr(cur),
            settings.get_screenshot_seq_expr(cur),
            settings.get_screenshot_seq_next(cur),
            settings.get_project_dir(cur),
            settings.get_coord_expr(cur),
            settings.get_tpl_expr(cur),
            settings.get_swipe_expr(cur),
            settings.get_lock_ratio(cur),
            self.connection_status,
            self.can_connect,
            self.can_disconnect,
            settings.get_auto_connect(cur),
            settings.get_connection(cur),
            docked=settings.get_toolbar_docked(cur),
            parent=self,
        )
        dialog.connect_requested.connect(self.connect_device)
        dialog.disconnect_requested.connect(self.disconnect_device)
        self.connectionStateChanged.connect(dialog.set_connection_status)
        try:
            accepted = dialog.exec() == QDialog.Accepted
        finally:
            self.connectionStateChanged.disconnect(dialog.set_connection_status)
            self.toolbar.ensure_visible()
        if accepted:
            horizontal = dialog.is_horizontal()
            docked = dialog.is_docked()
            lock_ratio = dialog.lock_ratio()
            settings.save_settings({
                "toolbar": {"horizontal": horizontal, "docked": docked},
                "auto_connect": dialog.auto_connect(),
                "connection": dialog.connection(),
                "resource_dir": dialog.resource_dir(),
                "screenshot_dir": dialog.screenshot_dir(),
                "screenshot_name_mode": dialog.screenshot_name_mode(),
                "screenshot_random_expr": dialog.screenshot_random_expr(),
                "screenshot_seq_expr": dialog.screenshot_seq_expr(),
                "screenshot_seq_next": dialog.screenshot_seq_next(),
                "project_dir": dialog.project_dir(),
                "coord_expr": dialog.coord_expr(),
                "tpl_expr": dialog.tpl_expr(),
                "swipe_expr": dialog.swipe_expr(),
                "lock_ratio": lock_ratio,
            })
            self.toolbar.set_docked(docked)
            self.toolbar.set_horizontal(horizontal)
            self._lock_ratio = lock_ratio
            self._sync_view_params()

    def closeEvent(self, event) -> None:
        self._closing = True
        self._preview_started = False
        self._stop_capture()
        worker = self._connect_worker
        if worker is not None:
            worker.requestInterruption()
            worker.wait(2000)
        if self.device is not None:
            self.disconnect_device()
        toolbar = getattr(self, "toolbar", None)
        if toolbar is not None:
            toolbar.close()
        settings.save_window_size(max(1, self.width()), max(1, self.height()))
        super().closeEvent(event)
        app = QApplication.instance()
        if app is not None:
            QTimer.singleShot(0, app.quit)
