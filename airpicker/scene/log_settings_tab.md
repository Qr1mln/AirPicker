# airpicker/scene/log_settings_tab.py

> 场景日志设置页：按字段选择状态日志中显示的内容。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[SceneLogSettingsTab 构造] --> B[读取日志字段勾选状态]
    B --> C[渲染复选框列表]
    C --> D[_on_toggle 勾选变化]
    D --> E[保存字段显示状态到配置]
    E --> F[通知日志面板刷新显示]
```
