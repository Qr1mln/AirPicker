# -*- coding: utf-8 -*-
"""控件树 QTreeWidget 的构建与填充工具（供场景编辑对话框使用）。

执行逻辑流程图：

```mermaid
flowchart TD
    A[make_tree_widget 创建树控件] --> B[配置列宽与表头]
    B --> C[返回 QTreeWidget]
    D[fill_tree_widget 填充节点] --> E[递归遍历 NodeInfo]
    E --> F[生成树节点并挂载属性]
    F --> G[展开到指定层级]
```
"""
from __future__ import annotations

from PySide6.QtWidgets import QAbstractItemView, QTreeWidget, QTreeWidgetItem

from ..core.poco_tree import iter_tree, node_info


def make_tree_widget() -> QTreeWidget:
    view = QTreeWidget()
    view.setHeaderLabels(["控件", "文本", "id", "touch"])
    view.setAlternatingRowColors(True)
    view.setSelectionMode(QAbstractItemView.SingleSelection)
    for index, width in enumerate((150, 180, 150, 50)):
        view.setColumnWidth(index, width)
    return view


def fill_tree_widget(view: QTreeWidget, tree: dict | None, max_depth: int = 40) -> int:
    """把控件树填充到 QTreeWidget，返回节点数。"""
    view.clear()
    if not isinstance(tree, dict):
        return 0
    count = 0
    items: list[QTreeWidgetItem | None] = []
    for node, depth in iter_tree(tree, max_depth=max_depth):
        count += 1
        info = node_info(node)
        item = QTreeWidgetItem([
            info.name.split("/")[-1] or info.type.split(".")[-1],
            info.text,
            info.rid.split("/")[-1],
            "√" if info.touchable else "",
        ])
        del items[depth:]
        if depth == 0:
            view.addTopLevelItem(item)
        else:
            parent = items[depth - 1] if depth - 1 < len(items) else None
            if parent is not None:
                parent.addChild(item)
            else:
                view.addTopLevelItem(item)
        items.append(item)
    view.expandToDepth(1)
    return count
