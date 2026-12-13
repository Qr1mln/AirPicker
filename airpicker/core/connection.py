# -*- coding: utf-8 -*-
"""Android 连接协议：Airtest URI 的默认值与构建。

格式：Android://[adbhost:adbport]/[serialno]
连接方式固定为 Airtest 默认组合（MINICAP + MINITOUCH + YOSEMITEIME +
MINICAPORI），URI 不携带方式参数；MINICAP 由 services.device 在连接前
预部署，scrcpy 视频流正常时画面走 scrcpy，启动失败回退 minicap 画面。

连接配置不做字段级校验：UI 控件（QSpinBox 范围约束、text().strip()）
是第一道防线；读写边界仅 merge_defaults 合并默认值，旧配置残留键自然
保留并被下次保存覆盖，手改的非法值由连接失败直接暴露。


执行逻辑流程图：

```mermaid
flowchart TD
    A[输入连接配置] --> B[merge_defaults 合并默认值]
    B --> C[build_uri 直接拼接]
    C --> D[生成不带参数的 Android URI]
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


def merge_defaults(data: dict[str, Any] | None) -> dict[str, Any]:
    """按默认连接配置补齐缺失字段，返回新字典，不做字段校验。"""
    return {**DEFAULT_CONNECTION, **(data or {})}


def build_uri(data: dict[str, Any] | None) -> str:
    """把已合并默认值的连接配置拼接为 Airtest Android URI。"""
    cfg = data or {}
    netloc = f"{cfg.get('adb_host')}:{cfg.get('adb_port')}" if cfg.get("adb_host") else ""
    return f"Android://{netloc}/{cfg.get('serial', '')}"
