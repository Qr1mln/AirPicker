# airpicker/core/image_math.py

> 纯图像数学：帧归一化与缩放锐化（无 Qt 依赖）。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[输入原始图像数据] --> B[to_bgr 统一通道序]
    B --> C{已是 BGR?}
    C -- 是 --> D[直接返回]
    C -- 否 --> E[cv2 转换通道] --> D
    D --> F[fit_frame 计算缩放]
    F --> G[按视图宽高与 DPR 求目标尺寸]
    G --> H{保持宽高比?}
    H -- 是 --> I[等比缩放并居中留边]
    H -- 否 --> J[拉伸至目标尺寸]
    I --> K[返回 display 数组]
    J --> K
```
