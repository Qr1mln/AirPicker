# -*- coding: utf-8 -*-
"""设备连接的异步执行与主窗口连接状态管理。

执行逻辑流程图：

```mermaid
flowchart TD
    A[toggle_connection 点击连接] --> B{当前已连接?}
    B -- 是 --> C[disconnect_device 断开]
    B -- 否 --> D[connect_device 发起连接]
    D --> E[DeviceConnectWorker.run 后台执行]
    E --> F[connect 建立设备与 scrcpy 帧源]
    F --> G{成功?}
    G -- 否 --> H[发 failed 信号 诊断提示]
    G -- 是 --> I[发 connected 信号]
    I --> J[_on_device_connected 更新UI]
    J --> K[启动预览并通知场景扩展]
    C --> L[停止抓帧 释放设备与帧源]
    L --> M[清空画面与状态]
```
"""
from __future__ import annotations

import logging

from PySide6.QtCore import QThread, Signal

from ..core import settings as app_settings
from ..services.device import (
    connect,
    device_screen_wh,
    diagnose_failure,
)
from ..services.device import (
    disconnect as release_device,
)

logger = logging.getLogger(__name__)


class DeviceConnectWorker(QThread):
    """后台连接设备，避免 ADB 自愈等待阻塞界面。"""

    connected = Signal(object, object)  # device, screen_wh
    failed = Signal(str)

    def run(self) -> None:
        try:
            device = connect()
            screen_wh = device_screen_wh(device)
        except Exception as exc:
            self.failed.emit(str(exc).strip() or type(exc).__name__)
            return
        if self.isInterruptionRequested():
            return
        self.connected.emit(device, screen_wh)


class DeviceConnectionMixin:
    @property
    def connection_status(self) -> str:
        if self._connecting:
            return "正在连接..."
        if self.device is None:
            return "未连接"
        method = getattr(getattr(self.device, "screen_proxy", None), "method_name", "MINICAP")
        return f"已连接（{method}）"

    @property
    def can_connect(self) -> bool:
        return not self._connecting and self.device is None

    @property
    def can_disconnect(self) -> bool:
        return not self._connecting and self.device is not None

    def toggle_connection(self) -> None:
        """工具栏单一按钮：未连接则连接，已连接则断开。"""
        if self._connecting:
            logger.info("[信息] 正在连接设备，请稍候")
            return
        if self.device is None:
            self.connect_device()
        else:
            self.disconnect_device()

    def _on_connection_state_for_toolbar(self, status: str, can_connect: bool, can_disconnect: bool) -> None:
        """连接状态变化时，工具栏按钮图标切到对应动作。"""
        self.toolbar.set_connected(self.device is not None)

    def disconnect_device(self) -> None:
        """断开当前设备：停止预览、释放 airtest 资源并清空画面。"""
        if self._connecting:
            logger.info("[信息] 正在连接设备，请稍候")
            return
        if self.device is None:
            logger.info("[信息] 当前未连接设备")
            return
        device = self.device
        self.device = None
        self._stop_capture()
        self.latest_bgr = None
        self.frozen_bgr = None
        self._device_frame_wh = None
        self.screen.setText("未连接设备\n请在设置中点击「连接设备」")
        self.setWindowTitle("AirPicker · 未连接设备")
        release_device(device)
        logger.info("[信息] 设备已断开")
        self._emit_connection_state()

    def connect_device(self) -> None:
        """发起一次异步连接；连接中或已连接时忽略重复点击。"""
        if not self.can_connect:
            return
        self._connecting = True
        self.screen.setText("正在连接设备...")
        self._emit_connection_state()
        logger.info("[信息] 正在连接设备：...")
        worker = DeviceConnectWorker(self)
        worker.connected.connect(self._on_device_connected)
        worker.failed.connect(self._on_device_connect_failed)
        worker.finished.connect(self._on_connect_finished)
        self._connect_worker = worker
        worker.start()

    def _emit_connection_state(self) -> None:
        self.connectionStateChanged.emit(
            self.connection_status, self.can_connect, self.can_disconnect
        )

    def _on_device_connected(self, device, screen_wh) -> None:
        if self._closing:
            return
        self.device = device
        self.setWindowTitle("AirPicker")
        if screen_wh:
            self._screen_wh = tuple(screen_wh)
        method = getattr(getattr(device, "screen_proxy", None), "method_name", "MINICAP")
        logger.info(f"设备连接成功（{method}）")
        if screen_wh:
            logger.info(f"设备屏幕：{screen_wh[0]} x {screen_wh[1]}")
        logger.info("[信息] 默认模式：单击=点击设备，拖拽=滑动设备；工具栏可切换框选 / 取点")
        self._connecting = False
        self._emit_connection_state()
        self._maybe_start_preview()
        scene_addon = getattr(self, "scene_addon", None)
        if scene_addon is not None:
            scene_addon.on_device_connected(device)

    def _on_device_connect_failed(self, detail: str) -> None:
        if self._closing:
            return
        self._connecting = False
        self.screen.setText("设备连接失败\n可在设置中重试")
        self._emit_connection_state()
        logger.error(f"设备连接失败：{detail}")
        cfg = app_settings.get_connection(app_settings.load_settings())
        for tip in diagnose_failure(detail, cfg):
            logger.info(f"{tip}")

    def _on_connect_finished(self) -> None:
        worker = self._connect_worker
        self._connect_worker = None
        if worker is not None:
            worker.deleteLater()

    def _require_device(self) -> bool:
        if self.device is None:
            logger.info("[警告] 尚未连接设备，请在设置中点击「连接设备」")
            return False
        return True
