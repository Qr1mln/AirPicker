# airpicker/interactions/coords.py

> 取点模式：单击画面复制设备原图坐标。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[start_pick_coord 进入取点模式] --> B[设置 interaction_mode 为 pick_coord]
    B --> C[等待鼠标点击]
    C --> D[pick_coord 接收视图坐标]
    D --> E[to_source 换算为设备原图坐标]
    E --> F[按坐标表达式生成文本]
    F --> G[写入剪贴板并退出取点模式]
    H[cancel_pick_coord 右键] --> I[恢复默认模式]
```
