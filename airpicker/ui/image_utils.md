# airpicker/ui/image_utils.py

> Qt 图像适配层：复用 core.image_math 的纯帧运算，提供 QPixmap 转换与坐标换算。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[to_bgr 输入 display 数组] --> B[包装为 QImage BGR888]
    B --> C[转 QPixmap 并设置 DPR]
    C --> D[返回 QPixmap 供 QLabel 显示]
    E[_image_geometry 计算几何映射] --> F[view_to_source 视图坐标转原图]
    E --> G[source_to_view 原图坐标转视图]
    F --> H[供框选取点与手势使用]
    G --> H
```
