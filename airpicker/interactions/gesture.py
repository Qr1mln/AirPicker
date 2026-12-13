# -*- coding: utf-8 -*-
"""默认鼠标模拟触控，以及滑动取码模式。

执行逻辑流程图：

```mermaid
flowchart TD
    A[鼠标按下] --> B{当前模式}
    B -- 滑动取码 --> C[begin_swipe 记录起点]
    B -- 默认手势 --> D[begin_gesture 记录起点]
    C --> E[update_swipe 更新终点显示预览]
    E --> F[finish_swipe 生成 swipe 代码]
    D --> G[update_gesture 跟随移动]
    G --> H{移动距离超阈值?}
    H -- 否 --> I[finish_gesture 视为点击]
    I --> J[_tap_device 按设备原生坐标下发点击]
    H -- 是 --> K[_swipe_device 按设备原生坐标下发滑动]
    L[右键取消] --> M[cancel 清理状态]
```
"""
from __future__ import annotations

import logging

from PySide6.QtCore import QPoint

from ..core import settings
from ..services import template_store
from ..core.constants import SWIPE_DURATION, TAP_SLOP

logger = logging.getLogger(__name__)


class GestureMixin:
    # -------- 滑动命令 --------
    def begin_swipe(self, pos: QPoint) -> None:
        self.gesture_start = pos
        self.gesture_end = pos
        self.gesturing = True
        self.screen.update()

    def update_swipe(self, pos: QPoint) -> None:
        if not self.gesturing:
            return
        self.gesture_end = pos
        self.screen.update()

    def finish_swipe(self, pos: QPoint) -> None:
        if not self.gesturing or self.gesture_start is None:
            self.cancel_gesture()
            return
        start = self.gesture_start
        self.cancel_gesture()
        x1, y1 = self.to_device(start)
        x2, y2 = self.to_device(pos)
        expr = settings.get_swipe_expr(settings.load_settings())
        template_store.copy_swipe(x1, y1, x2, y2, expr)
        self.reset_interaction_mode()

    def cancel_swipe(self) -> None:
        self.cancel_gesture()
        self.reset_interaction_mode()

    # -------- 鼠标模拟触控 / 滑动 --------
    def begin_gesture(self, pos: QPoint) -> None:
        self.gesture_start = pos
        self.gesture_end = pos
        self.gesturing = True
        self.screen.update()

    def update_gesture(self, pos: QPoint) -> None:
        if not self.gesturing:
            return
        self.gesture_end = pos
        self.screen.update()

    def finish_gesture(self, pos: QPoint) -> None:
        if not self.gesturing or self.gesture_start is None:
            self.cancel_gesture()
            return
        start = self.gesture_start
        self.cancel_gesture()
        if (pos - start).manhattanLength() < TAP_SLOP:
            self._tap_device(self.to_device(start))
        else:
            self._swipe_device(self.to_device(start), self.to_device(pos))

    def cancel_gesture(self) -> None:
        self.gesturing = False
        self.gesture_start = self.gesture_end = None
        self.screen.update()

    def _tap_device(self, pos: tuple[int, int]) -> None:
        if not self._require_device():
            return
        try:
            self.device.touch(pos)
            logger.info(f"[手势] 点击设备 {pos}")
        except Exception as exc:
            logger.warning(f"模拟点击失败：{exc}")

    def _swipe_device(self, start: tuple[int, int], end: tuple[int, int]) -> None:
        if not self._require_device():
            return
        try:
            self.device.swipe(start, end, duration=SWIPE_DURATION)
            logger.info(f"[手势] 滑动设备 {start} -> {end}")
        except Exception as exc:
            logger.warning(f"模拟滑动失败：{exc}")
