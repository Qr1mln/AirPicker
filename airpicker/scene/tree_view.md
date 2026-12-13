# airpicker/scene/tree_view.py

> 控件树 QTreeWidget 的构建与填充工具（供场景编辑对话框使用）。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[make_tree_widget 创建树控件] --> B[配置列宽与表头]
    B --> C[返回 QTreeWidget]
    D[fill_tree_widget 填充节点] --> E[递归遍历 NodeInfo]
    E --> F[生成树节点并挂载属性]
    F --> G[展开到指定层级]
```
