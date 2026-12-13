# -*- coding: utf-8 -*-
"""Android 连接协议：Airtest URI 的默认值、校验与构建。

格式：Android://[adbhost:adbport]/[serialno]
连接方式固定为 Airtest 默认组合（MINICAP + MINITOUCH + YOSEMITEIME +
MINICAPORI），URI 不携带方式参数；MINICAP 由 services.device 在连接前
预部署，scrcpy 视频流正常时画面走 scrcpy，启动失败回退 minicap 画面。

normalize 仅在配置读写边界（settings.py 的读取与保存）调用一次；
内部使用环节假定输入已规整，不再重复校验。

执行逻辑流程图：

```mermaid
flowchart TD
    A[配置读写边界] --> B[normalize 逐字段校验]
    B --> B1[host/port/serial/adb_path 校验]
    B1 --> C[返回合法配置]
    C --> D[build_uri 直接拼接]
    D --> E[生成不带参数的 Android URI]
```
"""
from __future__ import annotations

from typing import Any

DEFAULT_CONNECTION: dict[str, Any] = {
    "adb_host": "127.0.0.1",
    "adb_port": 5037,
    "serial": "",
    "adb_path": "",
}

_TEXT_FIELDS = ("serial", "adb_path")


def normalize(data: dict[str, Any] | None) -> dict[str, Any]:
    """把任意输入规整为合法的连接配置，非法字段回退默认值。"""
    result = dict(DEFAULT_CONNECTION)
    if not isinstance(data, dict):
        return result

    host = data.get("adb_host")
    if isinstance(host, str) and host.strip():
        result["adb_host"] = host.strip()

    try:
        port = int(data.get("adb_port"))
    except (TypeError, ValueError):
        port = 0
    if 1 <= port <= 65535:
        result["adb_port"] = port

    for key in _TEXT_FIELDS:
        value = data.get(key)
        if isinstance(value, str):
            result[key] = value.strip()
    return result


def build_uri(data: dict[str, Any] | None) -> str:
    """把已规整的连接配置拼接为 Airtest Android URI，不做字段校验。"""
    cfg = data or {}
    netloc = f"{cfg.get('adb_host')}:{cfg.get('adb_port')}" if cfg.get("adb_host") else ""
    return f"Android://{netloc}/{cfg.get('serial', '')}"
