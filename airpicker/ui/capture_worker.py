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
    D --> E0[_capture_raw 优先 scrcpy 帧源]
    E0 -- 成功 --> J[to_bgr 转 BGR]
    E0 -- 异常 --> E1[回退 MINICAP 发 frame_source_failed]
    E1 --> E2{距上次失败 >= 3s?}
    E2 -- 是 --> E0
    E2 -- 否 --> E3[继续用 device.snapshot]
    E3 -- 异常 --> F[_on_failure 失败计数+1]
    F --> G{失败数 >= 3?}
    G -- 是 --> H[置 _waiting 发 device_waiting]
    G -- 否 --> I[msleep 间隔] --> B
    H --> I
    E3 -- 成功 --> J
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

import time

from PySide6.QtCore import QThread, Signal

from . import image_utils
from ..core.constants import CAPTURE_MAX_FAILURES, CAPTURE_RETRY_MS, FRAME_INTERVAL_MS

FRAME_SOURCE_RETRY_SEC = 3.0  # 回退 MINICAP 后每隔多久重试一次 scrcpy 帧源


class CaptureWorker(QThread):
    """持续抓帧并做 CPU 侧图像处理，结果以 ndarray 发给 UI 线程渲染。

    snapshot() 阻塞（如 minicap 重启）时只卡本线程，界面保持响应。
    """

    frame_ready = Signal(object, object, float)  # bgr, display, dpr
    capture_failed = Signal(str)
    device_waiting = Signal()
    device_recovered = Signal()
    frame_source_failed = Signal(str)      # scrcpy 帧源不可用，已回退 MINICAP
    frame_source_recovered = Signal()      # scrcpy 帧源恢复，切回视频流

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
        self._frame_source_fallback = False
        self._frame_source_retry_at = 0.0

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
            raw = self._capture_raw()
            if self.isInterruptionRequested():
                return
            if raw is None:
                self.msleep(interval)
                continue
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

    def _capture_raw(self):
        """优先 scrcpy 帧源；失败回退 MINICAP 并定期重试，保证画面不中断。"""
        source = self.frame_source
        if source is not None:
            now = time.monotonic()
            if not self._frame_source_fallback or now >= self._frame_source_retry_at:
                try:
                    raw = source.snapshot()
                except Exception as exc:
                    if not self._frame_source_fallback:
                        self._frame_source_fallback = True
                        self.frame_source_failed.emit(str(exc).strip() or type(exc).__name__)
                    self._frame_source_retry_at = now + FRAME_SOURCE_RETRY_SEC
                else:
                    if self._frame_source_fallback:
                        self._frame_source_fallback = False
                        self.frame_source_recovered.emit()
                    return raw
        try:
            return self.device.snapshot()
        except Exception as exc:
            self._on_failure(exc)
            return None

    def _on_failure(self, exc: Exception) -> None:
        self._failures += 1
        if self._failures == 1:
            detail = str(exc).strip() or type(exc).__name__
            self.capture_failed.emit(detail)
        if self._failures >= CAPTURE_MAX_FAILURES and not self._waiting:
            self._waiting = True
            self.device_waiting.emit()
