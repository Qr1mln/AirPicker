# airpicker/scene/auto_loop.py

> 场景自动循环 Mixin：定时触发 dump→匹配→执行。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[_on_auto_loop_toggled 开启自动循环] --> B[_start_loop 启动循环]
    B --> C[_loop_tick 单次循环]
    C --> D[触发 dump 抓取控件树]
    D --> E[触发场景匹配]
    E --> F[命中则执行场景动作]
    F --> G[_schedule_loop 定时安排下一轮]
    G --> C
    H[关闭自动循环] --> I[取消定时器 停止循环]
```
