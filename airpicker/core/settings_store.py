# -*- coding: utf-8 -*-
"""JSON 设置文件通用读写：默认值深拷贝、容错解析与落盘。

执行逻辑流程图：

```mermaid
flowchart TD
    A[read_settings 读取配置] --> B{文件存在?}
    B -- 否 --> C[返回默认配置副本]
    B -- 是 --> D[json 解析文件内容]
    D -- 解析失败 --> C
    D -- 成功 --> E[与默认值合并]
    E --> F[_normalize 回调逐字段校验]
    F --> G[返回兜底后的配置]
    H[write_settings 写入配置] --> I[写入同目录临时文件]
    I --> J[os.replace 原子替换目标文件]
    J --> K[失败清理临时文件并记日志]
```
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger(__name__)

Normalizer = Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]]


def read_settings(
    path: Path,
    defaults: dict[str, Any],
    normalize: Normalizer | None = None,
) -> dict[str, Any]:
    """读取设置；文件缺失、损坏或非 dict 时回退默认值。

    normalize(raw, result) 由调用方做字段级类型校验，返回最终配置。
    """
    result = deepcopy(defaults)
    if not path.exists():
        return result
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.warning("读取设置 %s 失败，使用默认值：%s", path, exc)
        return result
    if not isinstance(raw, dict):
        return result
    return normalize(raw, result) if normalize is not None else result


def write_settings(path: Path, data: dict[str, Any]) -> None:
    """原子写回设置；失败只记日志并清理临时文件，不影响界面继续运行。"""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
            os.replace(tmp_path, path)
        finally:
            tmp_path.unlink(missing_ok=True)
    except Exception as exc:
        logger.warning("保存设置 %s 失败：%s", path, exc)
