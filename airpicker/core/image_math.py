# -*- coding: utf-8 -*-
"""纯图像数学：帧归一化与缩放锐化（无 Qt 依赖）。

执行逻辑流程图：

```mermaid
flowchart TD
    A[输入原始图像数据] --> B[to_bgr 统一通道序]
    B --> C{已是 BGR?}
    C -- 是 --> D[直接返回]
    C -- 否 --> E[cv2 转换通道] --> D
    D --> F[fit_frame 计算缩放]
    F --> G[按视图宽高与 DPR 求目标尺寸]
    G --> H{保持宽高比?}
    H -- 是 --> I[等比缩放并居中留边]
    H -- 否 --> J[拉伸至目标尺寸]
    I --> K[返回 display 数组]
    J --> K
```
"""
from __future__ import annotations

import cv2
import numpy as np

from ..constants import DISPLAY_SHARPEN


def to_bgr(raw) -> np.ndarray | None:
    """把设备截图转成连续的 BGR ndarray。"""
    if raw is None or np.asarray(raw).size == 0:
        return None
    arr = np.asarray(raw)
    if arr.ndim == 2:
        arr = cv2.cvtColor(arr, cv2.COLOR_GRAY2BGR)
    elif arr.shape[2] == 4:
        arr = cv2.cvtColor(arr, cv2.COLOR_BGRA2BGR)
    if not arr.flags.c_contiguous:
        arr = np.ascontiguousarray(arr)
    return arr


def fit_frame(
    arr: np.ndarray, view_w: int, view_h: int, dpr: float, keep_ratio: bool = True
) -> np.ndarray:
    """按显示区域缩放并可选锐化，始终填满画面区。

    keep_ratio=True 时等比放大或缩小到画面区可容纳的最大尺寸（配合窗口按比例
    校正即可铺满，不留黑边）；keep_ratio=False 时直接拉伸铺满。
    """
    h, w = arr.shape[:2]
    if keep_ratio:
        scale = min((view_w * dpr) / w, (view_h * dpr) / h)
        dw, dh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
        interpolation = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR
        display = cv2.resize(arr, (dw, dh), interpolation=interpolation)
    else:
        dw, dh = max(1, int(view_w * dpr)), max(1, int(view_h * dpr))
        interpolation = cv2.INTER_AREA if dw < w or dh < h else cv2.INTER_LINEAR
        display = cv2.resize(arr, (dw, dh), interpolation=interpolation)
    if DISPLAY_SHARPEN:
        blurred = cv2.GaussianBlur(display, (0, 0), 1.0)
        display = cv2.addWeighted(display, 1.25, blurred, -0.25, 0)
    return display
