# airpicker/toolbar/icons.py

> 悬浮工具栏图标的纯绘制逻辑。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[draw_xxx 图标绘制函数] --> B[创建 QPainter]
    B --> C[设置白色线性画笔]
    C --> D[按预设路径绘制图形]
    D --> E[返回绘制结果供按钮使用]
    F[draw_refresh 双弧箭头] --> B
    G[draw_settings 八齿齿轮] --> B
    H[draw_home 房子] --> B
```
