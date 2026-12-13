# -*- coding: utf-8 -*-
"""主窗口尺寸工具：为首次连接按设备比例计算初始窗口尺寸。

窗口尺寸完全由用户拖拽决定，程序不校正窗口比例、不约束悬浮工具栏位置；
拖面板分隔条改变画面区尺寸时同步给抓帧线程，比例由 fit_frame 控制。

执行逻辑流程图：

```mermaid
flowchart TD
    A[拖面板分隔条 画面区尺寸变化] --> B[_sync_view_params 同步尺寸与 DPR]
    B --> C[CaptureWorker.fit_frame 按开关等比或拉伸]
    D[关闭程序时] --> E[保存窗口尺寸]
```
"""
from __future__ import annotations

from ..core.constants import MAX_H, MAX_W


class WindowGeometryMixin:
    def _aspect_size(self, w: int, h: int) -> tuple[int, int]:
        """按设备比例给出初始窗口尺寸（仅首次连接、无保存尺寸时用）。"""
        scale = min(MAX_W / w, MAX_H / h)
        return max(1, int(round(w * scale))), max(1, int(round(h * scale)))
