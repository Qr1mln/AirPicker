# -*- coding: utf-8 -*-
"""取点模式：单击画面复制设备原图坐标。

执行逻辑流程图：

```mermaid
flowchart TD
    A[start_pick_coord 进入取点模式] --> B[设置 interaction_mode 为 pick_coord]
    B --> C[等待鼠标点击]
    C --> D[pick_coord 接收视图坐标]
    D --> E[to_source 换算为设备原图坐标]
    E --> F[按坐标表达式生成文本]
    F --> G[写入剪贴板并退出取点模式]
    H[cancel_pick_coord 右键] --> I[恢复默认模式]
```
"""
from __future__ import annotations

import logging

from PySide6.QtCore import QPoint

from ..core import settings
from ..services import template_store
from ..core.constants import MODE_PICK_COORD

logger = logging.getLogger(__name__)


class CoordPickMixin:
    def start_pick_coord(self) -> None:
        if self.latest_bgr is None:
            logger.info("[提示] 画面尚未就绪，暂时无法取点")
            return
        self.set_interaction_mode(MODE_PICK_COORD)

    def cancel_pick_coord(self) -> None:
        self.reset_interaction_mode()

    def pick_coord(self, pos: QPoint) -> None:
        x, y = self.to_device(pos)
        expr = settings.get_coord_expr(settings.load_settings())
        text = expr.replace("{x}", str(x)).replace("{y}", str(y))
        logger.info(f"[坐标] {text}")
        template_store.copy_text(text, "坐标已复制到剪贴板")
        self.cancel_pick_coord()
