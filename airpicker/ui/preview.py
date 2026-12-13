# -*- coding: utf-8 -*-
"""主窗口预览能力 Mixin：抓帧线程生命周期、帧渲染与标题栏 FPS。

执行逻辑流程图：

```mermaid
flowchart TD
    A[start 界面就绪] --> B[_maybe_start_preview 检查条件]
    B --> C{预览已启动 设备已连接 未暂停?}
    C -- 否 --> Z[不启动]
    C -- 是 --> D[创建 CaptureWorker 并连接信号]
    D --> E[同步视图宽高与 DPR]
    E --> F[worker.start 开始抓帧]
    F --> G[_on_frame_ready 收到帧]
    G --> H[更新 latest_bgr 与 QPixmap]
    H --> I[更新标题FPS]
    J[设备拖拽或工具栏拖拽] --> K[set_preview_paused 暂停/恢复抓帧]
    L[disconnect_device] --> M[_stop_capture 停止线程]
    N[帧源失败/恢复信号] --> O[记录画面源切换日志]
```
"""
from __future__ import annotations

import logging
import time

from PySide6.QtCore import QTimer

from . import image_utils
from ..core import settings
from .capture_worker import CaptureWorker
from ..core.constants import MODE_GESTURE

logger = logging.getLogger(__name__)


class PreviewMixin:
    """依赖宿主提供 device / screen / toolbar / _lock_ratio / _closing 等属性。"""

    def start(self) -> None:
        """界面加载完成后调用：按需启动预览并尝试自动连接。"""
        self._preview_started = True
        self._maybe_start_preview()
        if settings.get_auto_connect(settings.load_settings()):
            QTimer.singleShot(0, self.connect_device)

    def _sync_view_params(self) -> None:
        if self._capture_worker is not None:
            self._capture_worker.set_view_params(
                self.screen.width(), self.screen.height(),
                self.screen.devicePixelRatioF() or 1.0, self._lock_ratio,
            )

    def _maybe_start_preview(self) -> None:
        if (
            self._preview_started
            and self.device is not None
            and not self._preview_paused
            and not self._closing
            and self._capture_worker is None
        ):
            worker = CaptureWorker(self.device, self)
            worker.frame_ready.connect(self._on_frame_ready)
            worker.capture_failed.connect(self._on_capture_failed)
            worker.device_waiting.connect(self._on_device_waiting)
            worker.device_recovered.connect(self._on_device_recovered)
            worker.frame_source_failed.connect(self._on_frame_source_failed)
            worker.frame_source_recovered.connect(self._on_frame_source_recovered)
            self._capture_worker = worker
            self._sync_view_params()
            worker.start()

    def _stop_capture(self) -> None:
        worker = self._capture_worker
        self._capture_worker = None
        if worker is not None:
            worker.requestInterruption()
            # snapshot 可能正阻塞在 minicap recv，超时后由 worker 自行退出
            worker.wait(3000)

    def set_preview_paused(self, paused: bool) -> None:
        if not paused and self._closing:
            return
        self._preview_paused = paused
        if self._capture_worker is not None:
            self._capture_worker.set_paused(paused)

    def set_toolbar_dragging(self, dragging: bool) -> None:
        self._toolbar_dragging = dragging
        if dragging:
            self.set_preview_paused(True)
        else:
            self._maybe_resume_preview()

    def _maybe_resume_preview(self) -> None:
        if not self._toolbar_dragging:
            self.set_preview_paused(False)

    def _on_frame_ready(self, bgr, display, dpr: float) -> None:
        """worker 已完成 snapshot 与缩放，UI 线程只做 QPixmap 渲染。"""
        if self._closing or self._preview_paused:
            return
        self.latest_bgr = bgr
        self.screen.setPixmap(image_utils.to_pixmap(display, dpr))

        self.frame_times.append(time.perf_counter())
        self.frame_times = self.frame_times[-20:]
        self._update_title()

    def _on_capture_failed(self, detail: str) -> None:
        logger.warning(f"截图异常：{detail}")

    def _on_device_waiting(self) -> None:
        logger.info("[信息] 连续截图失败，已降频等待设备恢复")

    def _on_device_recovered(self) -> None:
        logger.info("[信息] 设备画面已恢复，继续预览")

    def _on_frame_source_failed(self, detail: str) -> None:
        logger.warning(f"[画面] 实时视频流中断，已回退 MINICAP 截图：{detail}")

    def _on_frame_source_recovered(self) -> None:
        logger.info("[画面] 实时视频流已恢复，切回视频流取帧")

    def _fps(self) -> int:
        if len(self.frame_times) < 2:
            return 0
        span = self.frame_times[-1] - self.frame_times[0]
        return int((len(self.frame_times) - 1) / span) if span > 0 else 0

    def _update_title(self) -> None:
        if self.latest_bgr is None or self.interaction_mode != MODE_GESTURE:
            return
        h, w = self.latest_bgr.shape[:2]
        pm = self.screen.pixmap()
        if pm:
            dpr = pm.devicePixelRatioF() or 1.0
            dw, dh = pm.width() / dpr, pm.height() / dpr
        else:
            dw, dh = w, h
        title = (
            f"AirPicker · 原图 {w} x {h} · "
            f"显示 {int(round(dw))} x {int(round(dh))} · {self._fps()} FPS"
        )
        if title != self._last_title:
            self.setWindowTitle(title)
            self._last_title = title
