# airpicker/services/workers.py

> 一次性后台任务线程基类：统一异常捕获、失败信号与耗时计量。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[TaskWorker.run] --> B[_before_task 准备]
    B --> C[_run_task 执行子类任务]
    C -- 异常 --> D[捕获异常]
    C -- 成功 --> E[得到结果]
    D --> F[_emit_result 发失败信号]
    E --> G[_emit_result 发成功信号]
    F --> H[UI 线程处理结果]
    G --> H
```
