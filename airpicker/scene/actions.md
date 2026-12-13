# airpicker/scene/actions.py

> 场景动作执行：把 core.action_spec 解析出的动作下发到已连接设备。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[execute_actions 输入动作列表] --> B[逐条解析动作]
    B --> C[dispatch_command 分发]
    C --> D[调用设备执行触控或等待]
    D --> E[汇总执行结果]
    F[ActionWorker 后台线程] --> G[_run_task 执行动作序列]
    G --> H[_emit_result 发结果信号]
    H --> I[UI 线程接收并显示日志]
```
