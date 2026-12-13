# airpicker/scene/image_preview.py

> 场景编辑对话框的自适应图片预览控件。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[ImagePreview 构造] --> B[set_source 设置图片]
    B --> C[_rescale 按控件尺寸缩放]
    C --> D[保持宽高比显示]
    E[resizeEvent 控件尺寸变化] --> C
    F[mouseDoubleClickEvent 双击] --> G[打开查看大图回调]
```
