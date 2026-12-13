# -*- coding: utf-8 -*-
"""框选模板：冻结画面、绘制选区、裁剪保存并生成代码。

执行逻辑流程图：

```mermaid
flowchart TD
    A[begin_selection 框选开始] --> B[冻结当前帧 frozen_bgr]
    B --> C[update_selection 更新选区矩形]
    C --> D[finish_selection 松开鼠标]
    D --> E[to_source 换算为帧坐标]
    E --> F[从冻结帧裁剪区域]
    F --> G[save_template 保存模板图片]
    H2[to_device] --> I2[帧坐标放大到设备原生坐标供触控/取点]
    G --> H[生成 Template 代码并复制]
    I[cancel_selection 右键] --> J[清空选区状态]
```
"""
from __future__ import annotations

from PySide6.QtCore import QPoint

from ..ui import image_utils
from ..core import settings
from ..services import template_store
from ..core.constants import MIN_SELECT
from ..services.device import device_screen_wh


class SelectionMixin:
    def begin_selection(self, pos: QPoint) -> None:
        if self.latest_bgr is None:
            return
        self.frozen_bgr = self.latest_bgr.copy()
        self.drag_start = pos
        self.drag_end = pos
        self.dragging = True
        self.screen.update()

    def update_selection(self, pos: QPoint) -> None:
        if not self.dragging:
            return
        self.drag_end = pos
        self.screen.update()

    def finish_selection(self, pos: QPoint) -> None:
        if not self.dragging:
            return
        self.drag_end = pos
        self.dragging = False
        self.screen.update()
        self.save_template()
        self.reset_interaction_mode()

    def cancel_selection(self) -> None:
        self.dragging = False
        self.frozen_bgr = None
        self.drag_start = self.drag_end = None
        self.screen.update()

    def to_source(self, pos: QPoint) -> tuple[int, int]:
        frame = self.frozen_bgr if self.frozen_bgr is not None else self.latest_bgr
        return image_utils.view_to_source(
            pos, frame, self.screen.pixmap(), self.screen.width(), self.screen.height()
        )

    def to_device(self, pos: QPoint) -> tuple[int, int]:
        """换算成设备原生坐标：帧尺寸或方向变化时重新读取设备分辨率。"""
        x, y = self.to_source(pos)
        frame = self.frozen_bgr if self.frozen_bgr is not None else self.latest_bgr
        if frame is None:
            return x, y
        frame_h, frame_w = frame.shape[:2]
        if frame_w <= 0 or frame_h <= 0:
            return x, y

        frame_wh = (frame_w, frame_h)
        native = getattr(self, "_screen_wh", None)
        if getattr(self, "_device_frame_wh", None) != frame_wh:
            self._device_frame_wh = frame_wh
            device = getattr(self, "device", None)
            if device is not None:
                try:
                    refreshed = device_screen_wh(device)
                except Exception:
                    refreshed = None
                if refreshed:
                    native = tuple(refreshed)
                    self._screen_wh = native

        if not native:
            return x, y
        dev_w, dev_h = int(native[0]), int(native[1])
        if (
            frame_w != frame_h
            and dev_w != dev_h
            and (dev_w > dev_h) != (frame_w > frame_h)
        ):
            dev_w, dev_h = dev_h, dev_w
        self._screen_wh = (dev_w, dev_h)
        if dev_w <= 0 or dev_h <= 0:
            return x, y
        dx = max(0, min(dev_w - 1, int(round(x / frame_w * dev_w))))
        dy = max(0, min(dev_h - 1, int(round(y / frame_h * dev_h))))
        return dx, dy

    def save_template(self) -> None:
        if self.frozen_bgr is None or self.drag_start is None or self.drag_end is None:
            return
        p1 = self.to_source(self.drag_start)
        p2 = self.to_source(self.drag_end)
        x1, x2 = sorted((p1[0], p2[0]))
        y1, y2 = sorted((p1[1], p2[1]))
        if x2 - x1 < MIN_SELECT or y2 - y1 < MIN_SELECT:
            return
        src_h, src_w = self.frozen_bgr.shape[:2]
        cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        rx = round(cx / src_w - 0.5, 3) if src_w else 0.0
        ry = round(cy / src_h - 0.5, 3) if src_h else 0.0
        meta = {"rx": rx, "ry": ry, "rw": src_w, "rh": src_h}

        cur = settings.load_settings()
        resource_dir = settings.get_resource_dir(cur)
        project_dir = settings.get_project_dir(cur)
        tpl_expr = settings.get_tpl_expr(cur)
        template_store.save_template(
            self.frozen_bgr[y1:y2, x1:x2], resource_dir, tpl_expr, meta, project_dir
        )
        self.frozen_bgr = None
