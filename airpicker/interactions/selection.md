# airpicker/interactions/selection.py

> 框选模板：冻结画面、绘制选区、裁剪保存并生成代码。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[begin_selection 框选开始] --> B[冻结当前帧 frozen_bgr]
    B --> C[update_selection 更新选区矩形]
    C --> D[finish_selection 松开鼠标]
    D --> E[to_source 换算为原图坐标]
    E --> F[从冻结帧裁剪区域]
    F --> G[save_template 保存模板图片]
    G --> H[生成 Template 代码并复制]
    I[cancel_selection 右键] --> J[清空选区状态]
```
