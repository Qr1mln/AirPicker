# airpicker/interactions/modes.py

> 交互模式切换：统一清理上一模式状态并设置光标/标题提示。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[start_select_mode 框选模式] --> B[set_interaction_mode 切换模式]
    A2[start_swipe_mode 滑动取码] --> B
    A3[start_pick_coord 取点模式] --> B
    B --> C[重置框选与手势临时状态]
    C --> D[更新工具栏按钮高亮]
    E[reset_interaction_mode] --> F[回到默认手势模式]
    G[picking_coord 判断当前是否取点] --> H[影响 ScreenWidget 事件分发]
```
