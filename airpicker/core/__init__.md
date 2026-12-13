# airpicker/core/__init__.py

> 纯逻辑层：不依赖 PySide6，可独立测试与复用。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[导入 core 包] --> B[暴露纯逻辑子模块]
    B --> C[image_math 图像算法]
    B --> D[action_spec 动作解析]
    B --> E[poco_tree 控件树]
    B --> F[similarity 相似度]
    B --> G[settings_store 设置读写]
    C --> H[无 Qt 依赖 可独立测试复用]
    D --> H
    E --> H
    F --> H
    G --> H
```
