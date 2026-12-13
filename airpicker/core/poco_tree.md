# airpicker/core/poco_tree.py

> Poco 控件树统一工具层：连接初始化、节点字段解析、树遍历、dump 计时。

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

## 执行逻辑流程图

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
