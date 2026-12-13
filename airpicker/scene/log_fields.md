# airpicker/scene/log_fields.py

> 日志字段：字段判定与显示配置变更通知。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[日志字段开关变化] --> B[LogFieldsNotifier 广播通知]
    B --> C[is_visible 判断字段是否显示]
    C --> D[classify 对日志分类]
    D --> E[按类别过滤显示内容]
    E --> F[场景日志面板更新]
```
