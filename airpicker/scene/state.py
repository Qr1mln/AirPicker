# -*- coding: utf-8 -*-
"""场景面板停靠状态 Mixin：窗口状态持久化与工具栏定位。

执行逻辑流程图：

```mermaid
flowchart TD
    A[_save_state 保存状态] --> B[记录停靠窗可见性]
    B --> C[写入配置持久化]
    D[_restore_state 恢复状态] --> E[读取保存的状态]
    E --> F[_place_toolbar 还原工具栏位置]
    G[_on_dock_changed 停靠区变化] --> H[延时保存]
```
"""
from __future__ import annotations

import base64

from PySide6.QtCore import QByteArray, Qt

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
            cfg = config.load()
            raw = cfg.get("window_state", "")
            if raw:
                self.window.restoreState(QByteArray.fromBase64(raw.encode("ascii")))
            else:
                self.window.resizeDocks(self.docks, [280, 380], Qt.Horizontal)
            for key in config.DOCK_VISIBLE_KEYS:
                self.panel.set_dock_visible(key, bool(cfg.get(key, self._visible_pref)))
        finally:
            self._restoring_state = False
        self._place_toolbar()

    def _place_toolbar(self) -> None:
        self.window.toolbar.anchor_to_screen()

    def _on_dock_visibility(self, _visible: bool) -> None:
        if self._setting_visibility or self._restoring_state:
            return
        values = {key: self.panel.dock_visible(key) for key in config.DOCK_VISIBLE_KEYS}
        values["panel_visible"] = any(values.values())
        self._visible_pref = values["panel_visible"]
        self.window.toolbar.set_scene_active(self._visible_pref)
        config.save(**values)
        self._state_timer.start(400)

    def _on_dock_changed(self, *_args) -> None:
        if self._restoring_state:
            return
        self._state_timer.start(400)
