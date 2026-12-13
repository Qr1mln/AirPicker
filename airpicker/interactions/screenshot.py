# -*- coding: utf-8 -*-
"""全屏截图：按设备原图分辨率保存到独立目录，并触发画面高亮反馈。

执行逻辑流程图：

```mermaid
flowchart TD
    A[capture_screenshot 点击截图] --> B[_screenshot_frame 获取帧]
    B --> C{设备已连接?}
    C -- 是 --> D[从 frame_source 实时抓帧]
    D -- 失败 --> E[回退最近一帧 latest_bgr]
    C -- 否 --> E
    E --> F{帧为空?}
    F -- 是 --> G[提示暂无画面]
    F -- 否 --> H[_screenshot_name 按表达式生成文件名]
    H --> I[序号模式计算下一个序号]
    I --> J[保存 PNG 到截图目录]
    J --> K[触发画面闪光反馈]
```
"""
from __future__ import annotations

import logging
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from ..ui import image_utils
from ..core import screenshot_naming, settings

logger = logging.getLogger(__name__)


class ScreenshotMixin:
    def capture_screenshot(self) -> None:
        frame = self._screenshot_frame()
        if frame is None:
            logger.info("[警告] 暂无画面，截图失败")
            return
        cur = settings.load_settings()
        out_dir = settings.get_screenshot_dir(cur)
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            name, next_number = self._screenshot_name(cur, out_dir)
            path = out_dir / name
            Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).save(path)
            if next_number is not None:
                settings.save_screenshot_seq_next(next_number)
        except Exception as exc:
            logger.warning(f"截图保存失败：{exc}")
            return
        self.screen.flash_screenshot()
        logger.info(f"[截图] 全屏截图已保存：{path.as_posix()}")

    @staticmethod
    def _screenshot_name(cur: dict, out_dir: Path) -> tuple[str, int | None]:
        """返回文件名与下一个序号计数；随机模式不返回计数。"""
        is_sequence = (
            settings.get_screenshot_name_mode(cur) == screenshot_naming.SCREENSHOT_NAME_SEQUENCE
        )
        if is_sequence:
            expr = settings.get_screenshot_seq_expr(cur)
            number = screenshot_naming.resolve_sequence_number(
                out_dir, expr, settings.get_screenshot_seq_next(cur)
            )
            return screenshot_naming.render_name(expr, number), number + 1

        expr = settings.get_screenshot_random_expr(cur)
        name = screenshot_naming.render_name(expr)
        suffix = 0
        while (out_dir / name).exists():
            suffix += 1
            stem, ext = (name[:-4], ".png") if name.lower().endswith(".png") else (name, ".png")
            name = f"{stem}_{suffix}{ext}"
        return name, None

    def _screenshot_frame(self) -> np.ndarray | None:
        """优先实时抓取完整画面，失败时回退到最近一帧。"""
        if self.device is None:
            return self.latest_bgr
        try:
            source = getattr(self.device, "frame_source", None) or self.device
            frame = image_utils.to_bgr(source.snapshot())
            if frame is not None:
                return frame
        except Exception as exc:
            logger.warning(f"实时抓帧失败，改用最近一帧：{exc}")
        return self.latest_bgr
