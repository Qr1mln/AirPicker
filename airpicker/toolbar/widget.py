# -*- coding: utf-8 -*-
"""设备实时画面上的独立悬浮工具栏窗口。

以无边框置顶的独立顶层窗口附着在主窗口上：不占用画面布局，始终位于画面上方，
可鼠标拖拽；主窗口移动/缩放时按相对锚点跟随实时画面，而不是跟整个窗口。

不使用 Qt.Tool：工具窗口在应用失活/模态弹窗时会被系统自动隐藏，且自愈不可靠。
改用有 parent 的普通置顶窗口（Windows 下默认不进任务栏）+ 不抢焦点，并配低频兜底定时器保证可见。

执行逻辑流程图：

```mermaid
flowchart TD
    A[FloatingToolbar 构造] --> B[创建各 IconButton]
    B --> C[以置顶独立窗口显示并用 Signal 暴露点击]
    C --> D[_apply_orientation 横竖排布并锚定画面右上角]
    E[宿主 Move/Resize/Show] --> F[跟随实时画面重新锚定]
    G[mouseMoveEvent] --> H[桌面坐标自由拖动并更新相对锚点]
    I[set_docked True] --> J[插入实时画面布局顶部并禁用拖拽]
    K[set_docked False] --> D
    R[_keepalive 每 2 秒] --> S[宿主可见但工具栏被藏时恢复显示]
    L[_toggle_connection] --> M[发 connection_toggled]
    N[_toggle_scene_panel] --> O[发 scene_clicked]
```
"""
from __future__ import annotations

import logging

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QBoxLayout, QFrame, QVBoxLayout, QWidget

from .icon_button import IconButton, ToolbarSeparator

logger = logging.getLogger(__name__)

_SCREEN_MARGIN = 20
_MAX_WIDGET_WIDTH = 16_777_215
# 有 parent（host）的普通顶层窗口在 Windows 上属于 owned window，默认不进任务栏。
_FLOATING_FLAGS = (
    Qt.Window
    | Qt.FramelessWindowHint
    | Qt.WindowStaysOnTopHint
    | Qt.WindowDoesNotAcceptFocus
)


class FloatingToolbar(QFrame):
    """黑色面板 + 白色线性图标的可拖拽独立窗口工具栏。"""

    drag_state_changed = Signal(bool)
    settings_clicked = Signal()
    connection_toggled = Signal()
    screenshot_clicked = Signal()
    coord_clicked = Signal()
    select_clicked = Signal()
    swipe_clicked = Signal()
    back_clicked = Signal()
    home_clicked = Signal()
    scene_clicked = Signal()

    def __init__(
        self,
        host: QWidget,
        screen_widget: QWidget | None = None,
        dock_layout: QBoxLayout | None = None,
    ):
        super().__init__(host, _FLOATING_FLAGS)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._host = host
        self._screen_widget = screen_widget or getattr(self._host, "centralWidget", lambda: None)()
        self._dock_layout = dock_layout
        self._docked = False
        self._drag_pos: QPoint | None = None
        self._horizontal = False
        self._anchor_offset = QPoint(-56 - _SCREEN_MARGIN, _SCREEN_MARGIN)

        self.setStyleSheet(
            "FloatingToolbar { background: #1e1e1e; border: 1px solid #3a3a3a; }"
        )

        self._inner = QFrame(self)
        self._inner.setObjectName("toolbarPanel")
        self._inner.setStyleSheet("#toolbarPanel { background: transparent; border: none; }")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.addWidget(self._inner)

        self._inner_layout = QBoxLayout(QBoxLayout.TopToBottom, self._inner)
        self._inner_layout.setContentsMargins(0, 4, 0, 4)
        self._inner_layout.setSpacing(0)
        for kind in ("refresh", "connect", "back", "home", "screenshot", "settings"):
            btn = IconButton(kind, self._inner)
            btn.setObjectName("toolbarIcon")
            if kind == "connect":
                btn.clicked = self._toggle_connection
                self._connect_btn = btn
            elif kind == "back":
                btn.clicked = self._go_back
            elif kind == "home":
                btn.clicked = self._go_home
            elif kind == "screenshot":
                btn.clicked = self._capture_screenshot
            elif kind == "settings":
                btn.clicked = self._open_settings
            self._inner_layout.addWidget(btn)
        self._separator = ToolbarSeparator(False, self._inner)
        self._inner_layout.addWidget(self._separator)
        for kind, callback in (
            ("coord", self._pick_coord),
            ("select", self._select_template),
            ("swipe", self._start_swipe),
            ("scene", self._toggle_scene_panel),
        ):
            btn = IconButton(kind, self._inner)
            btn.setObjectName("toolbarIcon")
            btn.clicked = callback
            if kind == "scene":
                self._scene_btn = btn
            self._inner_layout.addWidget(btn)
        self._apply_orientation()
        self._host.installEventFilter(self)

        self._keepalive_timer = QTimer(self)
        self._keepalive_timer.setInterval(2000)
        self._keepalive_timer.timeout.connect(self._keepalive)
        self._keepalive_timer.start()

    def eventFilter(self, obj, event) -> bool:
        if obj is self._host:
            if event.type() in (QEvent.Move, QEvent.Resize):
                self.anchor_to_screen()
                self.ensure_visible()
            elif event.type() in (QEvent.Show, QEvent.ActivationChange):
                self.ensure_visible()
            elif event.type() == QEvent.Hide:
                # 宿主隐藏（最小化等）时跟随隐藏；普通窗口不会被系统永久藏掉，
                # 宿主 Show 事件到来时 ensure_visible 会把它带回来。
                self.hide()
        return super().eventFilter(obj, event)

    def _keepalive(self) -> None:
        """兜底自愈：宿主可见但工具栏被藏掉时恢复，消除“跑着跑着消失”。"""
        if self._docked or not self._host.isVisible() or self.isVisible():
            return
        logger.info("[工具栏] 检测到意外隐藏，兜底恢复显示")
        self.show()
        self.raise_()
        self.anchor_to_screen()

    def ensure_visible(self) -> None:
        """宿主重新激活后自愈：恢复显示并清掉可能卡住的拖拽状态。"""
        self.cancel_drag()
        if self._docked or not self._host.isVisible() or self.isVisible():
            return
        logger.info("[工具栏] 宿主状态变化，自愈恢复显示")
        self.show()
        self.raise_()

    def cancel_drag(self) -> None:
        if self._drag_pos is None:
            return
        self._drag_pos = None
        self.unsetCursor()
        self.drag_state_changed.emit(False)

    def _screen_top_right(self) -> QPoint:
        anchor = self._screen_widget or self._host
        return anchor.mapToGlobal(QPoint(anchor.width(), 0))

    def anchor_to_screen(self) -> None:
        """把工具栏锚定到实时画面右上角；保留用户拖出的相对偏移。"""
        if self._docked:
            return
        top_right = self._screen_top_right()
        target = top_right + self._anchor_offset
        screen = QGuiApplication.screenAt(top_right)
        if screen is not None:
            geo = screen.availableGeometry()
            target.setX(max(geo.left(), min(target.x(), geo.right() - self.width())))
            target.setY(max(geo.top(), min(target.y(), geo.bottom() - self.height())))
        self.move(target)

    def _sync_anchor_from_position(self) -> None:
        self._anchor_offset = self.pos() - self._screen_top_right()

    def _toggle_connection(self) -> None:
        self.connection_toggled.emit()

    def set_connected(self, connected: bool) -> None:
        """根据连接状态切换按钮图标：已连接显示断开，未连接显示连接。"""
        self._connect_btn.set_kind("disconnect" if connected else "connect")

    def _go_back(self) -> None:
        self.back_clicked.emit()

    def _go_home(self) -> None:
        self.home_clicked.emit()

    def _capture_screenshot(self) -> None:
        self.screenshot_clicked.emit()

    def _open_settings(self) -> None:
        self.settings_clicked.emit()

    def _select_template(self) -> None:
        self.select_clicked.emit()

    def _pick_coord(self) -> None:
        self.coord_clicked.emit()

    def _start_swipe(self) -> None:
        self.swipe_clicked.emit()

    def _toggle_scene_panel(self) -> None:
        self.scene_clicked.emit()

    def set_scene_active(self, active: bool) -> None:
        self._scene_btn.set_active(active)

    def is_docked(self) -> bool:
        return self._docked

    def set_docked(self, docked: bool) -> None:
        """在独立悬浮窗口与“固定到实时画面上方”之间切换。"""
        docked = bool(docked) and self._dock_layout is not None
        if self._docked == docked:
            return
        self._docked = docked
        if docked:
            self._horizontal = True
            self.setWindowFlags(Qt.Widget)
            parent = self._dock_layout.parentWidget() or self._host
            self.setParent(parent)
            self._dock_layout.insertWidget(0, self)
        else:
            if self._dock_layout.indexOf(self) >= 0:
                self._dock_layout.removeWidget(self)
            self.setParent(self._host)
            self.setWindowFlags(_FLOATING_FLAGS)
            self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._apply_orientation()
        self.show()
        self.raise_()

    def is_horizontal(self) -> bool:
        return self._horizontal

    def set_horizontal(self, horizontal: bool) -> None:
        if self._horizontal == horizontal:
            return
        self._horizontal = horizontal
        self._apply_orientation()

    def _apply_orientation(self) -> None:
        self._separator.set_horizontal(self._horizontal)
        if self._horizontal:
            self._inner_layout.setDirection(QBoxLayout.LeftToRight)
            if self._docked:
                self.setMinimumWidth(0)
                self.setMaximumWidth(_MAX_WIDGET_WIDTH)
                self.setFixedHeight(60)
            else:
                self.setFixedSize(432, 60)
        else:
            self._inner_layout.setDirection(QBoxLayout.TopToBottom)
            self.setFixedSize(56, 476)
        self._anchor_offset.setX(-self.width() - _SCREEN_MARGIN)
        self.anchor_to_screen()

    def mousePressEvent(self, event) -> None:
        if self._docked:
            return
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.pos()
            self.setCursor(Qt.ClosedHandCursor)
            self.drag_state_changed.emit(True)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event) -> None:
        if self._docked:
            return
        if event.button() == Qt.LeftButton:
            was_dragging = self._drag_pos is not None
            self.cancel_drag()
            if was_dragging:
                self._sync_anchor_from_position()
