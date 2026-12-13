# airpicker/toolbar/icon_button.py

> 自绘图标按钮：悬停渐亮、按下缩放，刷新按钮点击后转圈。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[IconButton 构造] --> B[设置图标类型与状态]
    B --> C[paintEvent 绘制线性图标]
    D[enterEvent 悬停] --> E[_animate 渐亮]
    F[mousePressEvent 按下] --> G[_animate 缩放]
    G --> H{刷新按钮?}
    H -- 是 --> I[图标旋转360度]
    J[mouseReleaseEvent] --> K[触发回调]
    L[ToolbarSeparator 分隔条] --> M[按横竖布局绘制分隔线]
```
