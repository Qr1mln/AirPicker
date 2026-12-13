# -*- coding: utf-8 -*-
"""Qt 图像适配层：复用 core.image_math 的纯帧运算，提供 QPixmap 转换与坐标换算。

执行逻辑流程图：

```mermaid
flowchart TD
    A[to_bgr 输入 display 数组] --> B[包装为 QImage BGR888]
    B --> C[转 QPixmap 并设置 DPR]
    C --> D[返回 QPixmap 供 QLabel 显示]
    E[_image_geometry 计算几何映射] --> F[view_to_source 视图坐标转原图]
    E --> G[source_to_view 原图坐标转视图]
    F --> H[供框选取点与手势使用]
    G --> H
```
"""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPoint
from PySide6.QtGui import QImage, QPixmap

from ..core.image_math import fit_frame, to_bgr

__all__ = ["to_bgr", "fit_frame", "to_pixmap", "view_to_source", "source_to_view"]


def to_pixmap(display: np.ndarray, dpr: float) -> QPixmap:
    h, w = display.shape[:2]
    image = QImage(display.data, w, h, 3 * w, QImage.Format_BGR888).copy()
    pixmap = QPixmap.fromImage(image)
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


def _image_geometry(pixmap: QPixmap | None, view_w: int, view_h: int):
    """返回 (显示宽, 显示高, x 偏移, y 偏移)，均为设备无关像素。"""
    if pixmap is None:
        return 0.0, 0.0, 0.0, 0.0
    dpr = pixmap.devicePixelRatioF() or 1.0
    iw, ih = pixmap.width() / dpr, pixmap.height() / dpr
    return iw, ih, (view_w - iw) / 2, (view_h - ih) / 2


def view_to_source(
    pos: QPoint, frame: np.ndarray | None, pixmap: QPixmap | None,
    view_w: int, view_h: int,
) -> tuple[int, int]:
    """把画面上的显示坐标换算成设备原始坐标。"""
    if frame is None:
        return 0, 0
    h, w = frame.shape[:2]
    iw, ih, ox, oy = _image_geometry(pixmap, view_w, view_h)
    if iw <= 0 or ih <= 0:
        return 0, 0
    sx = int(round((pos.x() - ox) / iw * w))
    sy = int(round((pos.y() - oy) / ih * h))
    return max(0, min(w - 1, sx)), max(0, min(h - 1, sy))


def source_to_view(
    x: int, y: int, frame: np.ndarray | None, pixmap: QPixmap | None,
    view_w: int, view_h: int,
) -> QPoint:
    """把设备原图坐标换算成画面上的显示坐标。"""
    if frame is None:
        return QPoint(0, 0)
    h, w = frame.shape[:2]
    iw, ih, ox, oy = _image_geometry(pixmap, view_w, view_h)
    if iw <= 0 or ih <= 0:
        return QPoint(0, 0)
    return QPoint(int(round(ox + x / w * iw)), int(round(oy + y / h * ih)))
