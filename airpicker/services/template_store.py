# -*- coding: utf-8 -*-
"""模板图片落盘、Airtest 代码生成与剪贴板写入。

执行逻辑流程图：

```mermaid
flowchart TD
    A[copy_text 复制文本] --> B[写入剪贴板]
    C[save_template 保存模板] --> D[裁剪图片存为 PNG]
    D --> E[按 tpl 表达式生成代码]
    E --> B
    F[copy_swipe 复制滑动代码] --> G[按 swipe 表达式生成]
    G --> B
```
"""
from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from ..core.constants import PICS_DIR, SCRIPTS_DIR

logger = logging.getLogger(__name__)

try:
    import pyperclip
except ImportError:  # 剪贴板不可用时仍可在控制台手动复制
    pyperclip = None


def copy_text(text: str, tip: str) -> None:
    try:
        if pyperclip is None:
            raise RuntimeError("pyperclip 未安装")
        pyperclip.copy(text)
        logger.info(tip)
    except Exception as exc:
        logger.warning(f"剪贴板不可用（{exc}），请手动复制：{text}")

def save_template(
    crop_bgr: np.ndarray,
    resource_dir: Path | None = None,
    tpl_expr: str | None = None,
    meta: dict | None = None,
    project_dir: Path | None = None,
) -> Path:
    out_dir = resource_dir if resource_dir is not None else PICS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    file_name = f"tpl_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')[:-3]}.png"
    path = out_dir / file_name
    Image.fromarray(cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)).save(path)

    base_dir = project_dir if project_dir is not None else SCRIPTS_DIR
    rel = os.path.relpath(path, base_dir).replace("\\", "/")
    template_code = f'Template(r"{rel}")'
    full_code = f"touch({template_code})"
    expr = tpl_expr if tpl_expr is not None else template_code
    m = meta or {}
    code = (
        expr.replace("{path}", rel)
        .replace("{name}", file_name)
        .replace("{rx}", str(m.get("rx", 0.0)))
        .replace("{ry}", str(m.get("ry", 0.0)))
        .replace("{rw}", str(m.get("rw", 0)))
        .replace("{rh}", str(m.get("rh", 0)))
    )

    logger.info(f"模板已保存：{path.as_posix()}")
    logger.info(f"Template：{template_code}")
    logger.info(f"完整命令：{full_code}")
    logger.info(f"回写表达式：{expr}")
    copy_text(code, "已复制到剪贴板")
    return path


def copy_swipe(x1: int, y1: int, x2: int, y2: int, expr: str) -> str:
    """按滑动回写表达式生成并复制 swipe 代码。"""
    code = (
        expr.replace("{x1}", str(x1))
        .replace("{y1}", str(y1))
        .replace("{x2}", str(x2))
        .replace("{y2}", str(y2))
    )
    logger.info(f"[滑动] {x1}, {y1} -> {x2}, {y2}")
    logger.info(f"回写：{code}")
    copy_text(code, "swipe 代码已复制到剪贴板")
    return code
