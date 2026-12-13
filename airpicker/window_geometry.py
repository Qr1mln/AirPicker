# -*- coding: utf-8 -*-
"""主窗口尺寸/比例 Mixin：按设备比例校正窗口并持久化尺寸。"""
from __future__ import annotations

from PySide6.QtCore import QTimer

from . import settings
from .constants import MAX_H, MAX_W


class WindowGeometryMixin:
    """依赖宿主提供 _screen_wh / _lock_ratio / _aspect_timer / _move_resume_timer。"""

    def _init_window_timers(self) -> None:
        self._move_resume_timer = QTimer(self)
        self._move_resume_timer.setSingleShot(True)
        self._move_resume_timer.timeout.connect(self._on_move_resume)
        self._aspect_timer = QTimer(self)
        self._aspect_timer.setSingleShot(True)
        self._aspect_timer.timeout.connect(self._apply_aspect_ratio)

    def moveEvent(self, event) -> None:
        if self._preview_started:
            self._window_moving = True
            self.set_preview_paused(True)
            self._move_resume_timer.start(200)
        super().moveEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "toolbar"):
            self.toolbar.constrain_to_window()
        self._sync_view_params()
        if self._resizing_aspect:
            return
        self._aspect_timer.start(120)

    def _apply_aspect_ratio(self) -> None:
        """拖拽停止后按比例校正一次并保存尺寸，避免在 resizeEvent 内同步 resize 造成抖动。"""
        cw, ch = self.width(), self.height()
        if cw <= 0 or ch <= 0:
            return

        if self._lock_ratio and self._screen_wh:
            src_w, src_h = self._screen_wh
            if src_w > 0 and src_h > 0:
                w_by_h = max(1, round(ch * src_w / src_h))
                h_by_w = max(1, round(cw * src_h / src_w))
                if abs(w_by_h - cw) <= abs(h_by_w - ch):
                    target = (w_by_h, ch)
                else:
                    target = (cw, h_by_w)
                if target != (cw, ch):
                    self._resizing_aspect = True
                    try:
                        self.resize(*target)
                    finally:
                        self._resizing_aspect = False
                    cw, ch = target

        settings.save_window_size(cw, ch)

    def _aspect_size(self, w: int, h: int) -> tuple[int, int]:
        scale = min(MAX_W / w, MAX_H / h)
        return max(1, int(round(w * scale))), max(1, int(round(h * scale)))

    def _sync_window_aspect(self, w: int, h: int) -> None:
        if self._screen_wh == (w, h):
            return
        self._screen_wh = (w, h)
        # 设备分辨率变化（首次连接/切换设备）时，锁定比例模式下重新校正窗口，
        # 使画面区与设备同比例，画面才能等比铺满而不留黑边。
        if self._lock_ratio:
            timer = getattr(self, "_aspect_timer", None)
            if timer is not None:
                timer.start(0)

    def _on_move_resume(self) -> None:
        self._window_moving = False
        self._maybe_resume_preview()
