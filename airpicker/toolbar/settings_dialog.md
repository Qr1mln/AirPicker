# airpicker/toolbar/settings_dialog.py

> 悬浮工具栏设置弹窗：组装设备连接 / 通用 / 场景 / 日志四个设置页。

各设置页的实现拆分在同目录 connection_tab / general_tab 与 scene 模块中，
本文件只负责组装 tab 与转发对外 API。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[ToolbarSettingsDialog 构造] --> B[创建 QTabWidget]
    B --> C[加入 ConnectionTab 设备页]
    B --> D[加入 GeneralTab 通用页]
    B --> E[加入 SceneSettingsTab 场景页]
    B --> F[加入 SceneLogSettingsTab 日志页]
    G[accept 确定] --> H[汇总各页配置]
    H --> I[发信号通知主窗口回写]
    J[connect_requested] --> K[请求主窗口连接设备]
```
