# -*- coding: utf-8 -*-
"""后台抓帧线程：把阻塞的 device.snapshot() 移出 UI 线程。

执行逻辑流程图：

```mermaid
flowchart TD
    A[QThread.run 抓帧循环] --> B{收到中断请求?}
    B -- 是 --> Z[退出线程]
    B -- 否 --> C{_paused 暂停?}
    C -- 是 --> C1[msleep 50ms] --> B
    C -- 否 --> D[确定间隔 等待态2s / 正常33ms]
    D --> E[frame_source 或 device 取 snapshot]
    E -- 异常 --> F[_on_failure 失败计数+1]
    F --> G{失败数 >= 3?}
    G -- 是 --> H[置 _waiting 发 device_waiting]
    G -- 否 --> I[msleep 间隔] --> B
    H --> I
    E -- 成功 --> J[to_bgr 转 BGR]
    J --> K{帧为空?}
    K -- 是 --> I
    K -- 否 --> L{处于等待态?}
    L -- 是 --> M[复位计数 发 device_recovered]
    L -- 否 --> N[fit_frame 缩放]
    M --> N
    N --> O[发 frame_ready 信号] --> I
```
"""
from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from . import image_utils
from .constants import CAPTURE_MAX_FAILURES, CAPTURE_RETRY_MS, FRAME_INTERVAL_MS


class CaptureWorker(QThread):
    """持续抓帧并做 CPU 侧图像处理，结果以 ndarray 发给 UI 线程渲染。

    snapshot() 阻塞（如 minicap 重启）时只卡本线程，界面保持响应。
    """

    frame_ready = Signal(object, object, float)  # bgr, display, dpr
    capture_failed = Signal(str)
    device_waiting = Signal()
    device_recovered = Signal()

    def __init__(self, device, parent=None):
        super().__init__(parent)
        self.device = device
        self.frame_source = getattr(device, "frame_source", None)
        self._paused = False
        self._view_w = 1
        self._view_h = 1
        self._dpr = 1.0
        self._keep_ratio = True
        self._failures = 0
        self._waiting = False

    def set_view_params(self, view_w: int, view_h: int, dpr: float, keep_ratio: bool) -> None:
        """UI 线程调用：同步显示区域尺寸，供 worker 侧缩放帧。"""
        self._view_w = max(1, view_w)
        self._view_h = max(1, view_h)
        self._dpr = dpr or 1.0
        self._keep_ratio = bool(keep_ratio)

    def set_paused(self, paused: bool) -> None:
        self._paused = bool(paused)

    def run(self) -> None:
        while not self.isInterruptionRequested():
            if self._paused:
                self.msleep(50)
                continue
            interval = CAPTURE_RETRY_MS if self._waiting else FRAME_INTERVAL_MS
            try:
                source = self.frame_source or self.device
                raw = source.snapshot()
            except Exception as exc:
                self._on_failure(exc)
                self.msleep(interval)
                continue
            if self.isInterruptionRequested():
                return
            arr = image_utils.to_bgr(raw)
            if arr is None:
                self.msleep(interval)
                continue
            if self._waiting:
                self._waiting = False
                self._failures = 0
                self.device_recovered.emit()
            display = image_utils.fit_frame(
                arr, self._view_w, self._view_h, self._dpr, self._keep_ratio
            )
            self.frame_ready.emit(arr, display, self._dpr)
            self.msleep(interval)

    def _on_failure(self, exc: Exception) -> None:
        self._failures += 1
        if self._failures == 1:
            detail = str(exc).strip() or type(exc).__name__
            self.capture_failed.emit(detail)
        if self._failures >= CAPTURE_MAX_FAILURES and not self._waiting:
            self._waiting = True
            self.device_waiting.emit()
