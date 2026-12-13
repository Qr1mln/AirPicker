# -*- coding: utf-8 -*-
"""实时投屏画面显示：模式化鼠标交互、框选、取点与实时坐标标签。

执行逻辑流程图：

```mermaid
flowchart TD
    A[ScreenWidget 显示画面] --> Z[拖面板分隔条 画面区尺寸变化] --> Z1[_sync_view_params 同步给抓帧线程]
    A --> B[mousePressEvent 鼠标按下]
    B --> C{interaction_mode}
    C -- pick_coord --> D[pick_coord 取点]
    C -- select --> E[begin_selection 框选]
    C -- swipe --> F[begin_swipe 滑动取码]
    C -- gesture --> G[begin_gesture 手势]
    D --> H[cancel 右键取消]
    I[mouseMoveEvent] --> J[更新光标与选区预览]
    K[flash_screenshot] --> L[播放闪光动画]
    M[paintEvent] --> N[绘制光标 选区 高亮框]
```
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import (
    Property as QtProperty,
)
from PySide6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    QRect,
    Qt,
    QTimer,
)
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QLabel

from . import image_utils
from ..core.constants import MODE_GESTURE, MODE_PICK_COORD, MODE_SELECT, MODE_SWIPE

if TYPE_CHECKING:
    from .main_window import MainWindow


class ScreenWidget(QLabel):
    """实时画面显示，按当前交互模式分发鼠标事件。

    - 默认：单击模拟设备点击，拖拽模拟设备滑动；
    - 框选模式：左键拖拽框选模板，右键取消；
    - 取点模式：单击获取设备坐标，右键取消（触控 / 滑动失效）。
    """

    def __init__(self, parent: "MainWindow"):
        super().__init__(parent)
        self.app = parent
        self.setStyleSheet("background: #1e1e1e; color: #dddddd;")
        self.setMouseTracking(True)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(200, 300)
        self._screenshot_flash = 0.0
        self._flash_anim = QPropertyAnimation(self, b"screenshotFlash", self)
        self._flash_anim.setDuration(700)
        self._flash_anim.setEasingCurve(QEasingCurve.OutQuad)
        self._highlight_point: tuple[int, int] | None = None
        self._highlight_timer = QTimer(self)
        self._highlight_timer.setSingleShot(True)
        self._highlight_timer.timeout.connect(self._clear_highlight)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        # 画面区尺寸变化（拖主窗口边框、拖场景面板分隔条）都要同步给抓帧线程，
        # 否则 worker 仍按旧尺寸缩放，画面不会跟着重新等比适配。
        if callable(getattr(self.app, "_sync_view_params", None)):
            self.app._sync_view_params()

    def show_target(self, x: int, y: int, duration_ms: int = 1500) -> None:
        """在原图坐标处画绿色高亮框，持续一段时间后自动清除。"""
        self._highlight_point = (x, y)
        self._highlight_timer.start(duration_ms)
        self.update()

    def _clear_highlight(self) -> None:
        self._highlight_point = None
        self.update()

    def _get_screenshot_flash(self) -> float:
        return self._screenshot_flash

    def _set_screenshot_flash(self, value: float) -> None:
        self._screenshot_flash = value
        self.update()

    screenshotFlash = QtProperty(float, _get_screenshot_flash, _set_screenshot_flash)

    def flash_screenshot(self) -> None:
        """截图完成后播放一次白色闪光 + 顶部绿色提示。"""
        self._flash_anim.stop()
        self._flash_anim.setStartValue(1.0)
        self._flash_anim.setEndValue(0.0)
        self._flash_anim.start()
        self.update()

    def mousePressEvent(self, event) -> None:
        toolbar = getattr(self.app, "toolbar", None)
        if toolbar is not None:
            toolbar.cancel_drag()
        mode = self.app.interaction_mode
        if mode == MODE_PICK_COORD:
            if event.button() == Qt.LeftButton:
                self.app.pick_coord(event.position().toPoint())
            elif event.button() == Qt.RightButton:
                self.app.cancel_pick_coord()
            return
        if mode == MODE_SELECT:
            if event.button() == Qt.LeftButton:
                self.app.begin_selection(event.position().toPoint())
            elif event.button() == Qt.RightButton:
                self.app.cancel_selection()
            return
        if mode == MODE_SWIPE:
            if event.button() == Qt.LeftButton:
                self.app.begin_swipe(event.position().toPoint())
            elif event.button() == Qt.RightButton:
                self.app.cancel_swipe()
            return
        if event.button() == Qt.LeftButton:
            self.app.begin_gesture(event.position().toPoint())

    def mouseMoveEvent(self, event) -> None:
        pos = event.position().toPoint()
        self.app.cursor_pos = pos
        self.update()
        mode = self.app.interaction_mode
        if mode == MODE_PICK_COORD:
            return
        if mode == MODE_SELECT:
            self.app.update_selection(pos)
        elif mode == MODE_SWIPE:
            self.app.update_swipe(pos)
        else:
            self.app.update_gesture(pos)

    def leaveEvent(self, event) -> None:
        self.app.cursor_pos = None
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.LeftButton:
            return
        pos = event.position().toPoint()
        mode = self.app.interaction_mode
        if mode == MODE_PICK_COORD:
            return
        if mode == MODE_SELECT:
            self.app.finish_selection(pos)
        elif mode == MODE_SWIPE:
            self.app.finish_swipe(pos)
        else:
            self.app.finish_gesture(pos)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if (
            self.app.interaction_mode in (MODE_GESTURE, MODE_SWIPE)
            and self.app.gesturing
            and self.app.gesture_start is not None
            and self.app.gesture_end is not None
            and self.app.gesture_start != self.app.gesture_end
        ):
            color = (
                QColor(80, 170, 255, 210)
                if self.app.interaction_mode == MODE_SWIPE
                else QColor(255, 200, 60, 190)
            )
            painter.setPen(QPen(color, 2))
            painter.drawLine(self.app.gesture_start, self.app.gesture_end)
            for pt in (self.app.gesture_start, self.app.gesture_end):
                painter.setBrush(color)
                painter.drawEllipse(pt, 3, 3)
                painter.setBrush(Qt.NoBrush)
        if self.app.dragging and self.app.drag_start and self.app.drag_end:
            rect = QRect(self.app.drag_start, self.app.drag_end).normalized()
            pen = QPen(QColor(40, 167, 69), 4)
            pen.setStyle(Qt.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.transparent)
            painter.drawRect(rect)
        if (
            self._highlight_point is not None
            and self.app.latest_bgr is not None
            and self.pixmap() is not None
        ):
            hx, hy = self._highlight_point
            center = image_utils.source_to_view(
                hx, hy, self.app.latest_bgr, self.pixmap(), self.width(), self.height()
            )
            radius = max(18, min(40, int(min(self.width(), self.height()) * 0.05)))
            target_rect = QRect(center.x() - radius, center.y() - radius, radius * 2, radius * 2)
            painter.setPen(QPen(QColor(40, 167, 69), 3))
            painter.setBrush(Qt.transparent)
            painter.drawRect(target_rect)
        pos = self.app.cursor_pos
        if pos is not None and self.app.latest_bgr is not None:
            x, y = self.app.to_device(pos)
            mode = self.app.interaction_mode
            coord_text = f"{x}, {y}"
            hint_text = ""
            if mode == MODE_PICK_COORD:
                hint_text = "坐标：单击取点"
            elif mode == MODE_SELECT:
                hint_text = "框选模板：拖拽框选"
            elif mode == MODE_SWIPE:
                hint_text = "滑动：拖拽起点→终点生成代码"

            fm = painter.fontMetrics()
            line_h = fm.height()
            lines = 1 if not hint_text else 2
            tw = max(fm.horizontalAdvance(coord_text), fm.horizontalAdvance(hint_text))
            pad_x, pad_y = 8, 6
            box_w, box_h = tw + pad_x * 2, line_h * lines + pad_y * 2
            bx, by = pos.x() + 14, pos.y() + 14
            if bx + box_w > self.width():
                bx = pos.x() - box_w - 14
            if by + box_h > self.height():
                by = pos.y() - box_h - 14
            bx, by = max(0, bx), max(0, by)

            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(20, 20, 20, 215))
            painter.drawRoundedRect(bx, by, box_w, box_h, 5, 5)
            painter.setPen(QColor(240, 240, 240))
            painter.drawText(bx + pad_x, by + pad_y + fm.ascent(), coord_text)
            if hint_text:
                painter.setPen(QColor(255, 200, 60))
                painter.drawText(bx + pad_x, by + pad_y + line_h + fm.ascent(), hint_text)
        flash = self._screenshot_flash
        if flash > 0.01:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(255, 255, 255, int(110 * flash)))
            painter.drawRect(self.rect())
            text = "截图已保存"
            met = painter.fontMetrics()
            bw, bh = met.horizontalAdvance(text) + 28, met.height() + 14
            tx, ty = (self.width() - bw) // 2, 16
            painter.setBrush(QColor(40, 167, 69, int(235 * flash)))
            painter.drawRoundedRect(tx, ty, bw, bh, 8, 8)
            painter.setPen(QColor(255, 255, 255, int(255 * flash)))
            painter.drawText(tx + 14, ty + 7 + met.ascent(), text)
        painter.end()
