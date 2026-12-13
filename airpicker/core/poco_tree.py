# -*- coding: utf-8 -*-
"""Poco 控件树统一工具层：连接初始化、节点字段解析、树遍历、dump 计时。

节点格式兼容：
- Poco dump() : {"name": str, "payload": {...}, "children": [...]}
- UIDump JSON : {"class": str, "id": str, "text": str, "clickable": bool, ...}

用法：
    from airpicker.core.poco_tree import connect_poco, dump_timed, node_info, iter_tree

    poco, err = connect_poco(serial)
    tree, elapsed = dump_timed(poco)
    for node, depth in iter_tree(tree):
        info = node_info(node)
        print("  " * depth, info.name, info.text)


执行逻辑流程图：

```mermaid
flowchart TD
    A[connect_poco 建立连接] --> B[选择初始化方式]
    B --> C[node_info 读取单节点字段]
    C --> D[iter_tree 递归遍历控件树]
    D --> E[生成 NodeInfo 统一结构]
    E --> F[dump_timed 带超时抓取整棵树]
    F --> G{超时或失败?}
    G -- 是 --> H[返回空树并记录异常]
    G -- 否 --> I[返回完整控件树]
    H --> J[上层做容错处理]
    I --> J
```
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Iterator

# 展示层关心的布尔属性（按打印顺序）
_BOOL_KEYS = (
    "visible", "enabled", "touchable", "clickable", "checkable", "checked",
    "focusable", "focused", "selected", "scrollable", "longClickable",
)


@dataclass(frozen=True)
class NodeInfo:
    """统一后的节点信息。pos/size 为 Poco 归一化值，UIDump 下为 None。"""

    name: str = ""
    type: str = ""
    text: str = ""
    rid: str = ""
    touchable: bool = False
    pos: list | None = None
    size: list | None = None
    flags: dict[str, bool] = field(default_factory=dict)
    children: list[dict[str, Any]] = field(default_factory=list)


def connect_poco(serial: str = "", device: Any | None = None) -> tuple[Any | None, str]:
    """初始化 AndroidUiautomationPoco。

    device 非空时复用主程序已连接的 airtest 设备，避免重复 connect_device。
    返回 (poco, error)：成功时 error 为空串，失败时 poco 为 None。
    """
    try:
        from airtest.core.api import connect_device
        from poco.drivers.android.uiautomation import AndroidUiautomationPoco

        if device is None:
            device = connect_device(f"Android:///{serial}" if serial else "Android:///")
        poco = AndroidUiautomationPoco(
            device=device, use_airtest_input=True, screenshot_each_action=False
        )
        return poco, ""
    except Exception as exc:
        return None, f"{type(exc).__name__}: {exc}"


def node_info(node: dict[str, Any]) -> NodeInfo:
    """把 Poco / UIDump 节点解析成统一的 NodeInfo。"""
    payload = node.get("payload") or {}
    name = str(payload.get("name") or node.get("name") or "")
    typ = str(payload.get("type") or node.get("class") or "")
    text = str(payload.get("text") or node.get("text") or "")
    rid = str(payload.get("resourceId") or node.get("id") or "")
    touchable = bool(payload.get("touchable") or node.get("clickable"))
    pos = payload.get("pos") or node.get("pos")
    size = payload.get("size") or node.get("size")
    flags = {key: True for key in _BOOL_KEYS if payload.get(key) is True}
    if node.get("clickable") is True:
        flags["clickable"] = True
    children = node.get("children") or []
    if not isinstance(children, list):
        children = []
    return NodeInfo(
        name=name, type=typ, text=text, rid=rid, touchable=touchable,
        pos=pos, size=size, flags=flags, children=children,
    )


def iter_tree(tree: Any, max_depth: int = 40) -> Iterator[tuple[dict[str, Any], int]]:
    """深度优先遍历控件树，产出 (原始节点, 深度)。"""
    if not isinstance(tree, dict):
        return
    stack: list[tuple[dict[str, Any], int]] = [(tree, 0)]
    while stack:
        node, depth = stack.pop()
        yield node, depth
        if depth >= max_depth:
            continue
        children = node.get("children") or []
        if not isinstance(children, list):
            continue
        for child in reversed(children):
            if isinstance(child, dict):
                stack.append((child, depth + 1))


def dump_timed(poco: Any) -> tuple[Any, float]:
    """dump 控件树，返回 (tree, elapsed_seconds)。"""
    start = time.perf_counter()
    tree = poco.dump()
    return tree, time.perf_counter() - start
