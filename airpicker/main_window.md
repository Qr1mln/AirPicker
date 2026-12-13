# airpicker/main_window.py

> 主窗口：装配工具栏、交互 Mixin 与场景扩展，自身只保留初始化与生命周期。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[MainWindow 构造] --> B[初始化设备与交互状态字段]
    B --> C[创建 ScreenWidget 设为中央部件]
    C --> D[创建 FloatingToolbar 并绑定回调]
    D --> E[构造 SceneAddon 场景扩展]
    E --> F[初始化窗口几何定时器]
    F --> G{构造时已传入设备?}
    G -- 是 --> H[记录连接成功日志]
    G -- 否 --> I[提示未连接 可设置中连接]
    J[open_toolbar_settings] --> K[弹出设置窗并回写各项配置]
    L[closeEvent] --> M[标记关闭并保存窗口状态]
```
