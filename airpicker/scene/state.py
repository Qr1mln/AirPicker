# -*- coding: utf-8 -*-
"""场景面板停靠状态 Mixin：窗口状态持久化、泊位宽度同步与工具栏定位。

执行逻辑流程图：

```mermaid
flowchart TD
    A[_save_state 保存状态] --> B[记录停靠窗可见性]
    B --> C[记录主窗口位置与工具栏位置]
    C --> D[写入配置持久化]
    E[_restore_state 恢复状态] --> F[读取保存的状态]
    F --> G[_sync_dock_width 同步 dock 宽度]
    G --> H[_place_toolbar 还原工具栏位置]
    I[_on_dock_changed 停靠区变化] --> J[重新布局并保存]
```
"""
from __future__ import annotations

import base64

from PySide6.QtCore import QByteArray, QPoint, Qt

from . import config


class SceneStateMixin:
    """依赖宿主提供 window / panel / docks / toolbar 与状态标志位。"""

    def _save_state(self) -> None:
        if self._restoring_state:
            return
        state = bytes(self.window.saveState())
        config.save(window_state=base64.b64encode(state).decode("ascii"))

    def _restore_state(self) -> None:
        self._restoring_state = True
        try:
            raw = config.load().get("window_state", "")
            if raw:
                self.window.restoreState(QByteArray.fromBase64(raw.encode("ascii")))
            else:
                self.panel.set_visible_all(self._visible_pref)
                self.window.resizeDocks(self.docks, [280, 380], Qt.Horizontal)
            if not self._visible_pref:
                self.panel.set_visible_all(False)
        finally:
            self._restoring_state = False
        self._sync_dock_width()
        self._place_toolbar()

    def _sync_dock_width(self) -> None:
        width = 0
        for dock in self.docks:
            if (
                not dock.isHidden()
                and not dock.isFloating()
                and self.window.dockWidgetArea(dock) == Qt.RightDockWidgetArea
            ):
                width += dock.width()
        self.window._right_dock_width = width

    def _place_toolbar(self) -> None:
        anchor = getattr(self.window, "screen", None) or self.window.centralWidget()
        if anchor is None:
            return
        origin = anchor.mapToGlobal(QPoint(0, 0))
        toolbar = self.window.toolbar
        target = self.window.mapFromGlobal(QPoint(origin.x() + 20, origin.y() + 60))
        toolbar.move(target)
        toolbar.constrain_to_window()

    def _on_dock_visibility(self, _visible: bool) -> None:
        if self._setting_visibility or self._restoring_state:
            return
        self._visible_pref = self.panel.any_visible()
        self.window.toolbar.set_scene_active(self._visible_pref)
        config.save(panel_visible=self._visible_pref)
        self._sync_dock_width()
        self._state_timer.start(400)

    def _on_dock_changed(self, *_args) -> None:
        if self._restoring_state:
            return
        self._sync_dock_width()
        self._state_timer.start(400)
