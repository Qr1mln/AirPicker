# -*- coding: utf-8 -*-
"""日志字段：字段判定与显示配置变更通知。

执行逻辑流程图：

```mermaid
flowchart TD
    A[日志字段开关变化] --> B[LogFieldsNotifier 广播通知]
    B --> C[is_visible 判断字段是否显示]
    C --> D[classify 对日志分类]
    D --> E[按类别过滤显示内容]
    E --> F[场景日志面板更新]
```
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from . import config


class LogFieldsNotifier(QObject):
    """日志字段显示配置变化时通知面板重新渲染。"""

    changed = Signal()


notifier = LogFieldsNotifier()


def is_visible(field: str) -> bool:
    """按当前配置判断某字段是否显示；未知字段默认显示。"""
    return bool(config.load()["log_fields"].get(field, True))


def classify(text: str) -> str:
    """根据日志文本前缀推断字段分类。"""
    head = text.strip()
    if head.startswith("["):
        head = head[1:].split("]", 1)[0]
    if head in ("下发设备", "设备已响应", "执行动作", "执行完成", "执行失败"):
        return "action"
    if head == "匹配场景":
        return "match"
    if head in ("控件树", "采集基准", "dump"):
        return "tree"
    return "system"
