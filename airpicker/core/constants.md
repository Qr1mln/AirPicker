# airpicker/core/constants.py

> AirPicker 全局配置常量（连接参数见 config/settings.json 的 connection 段）。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[导入 constants] --> B[计算 ROOT 项目根路径]
    B --> C[设备常量 MINICAP_QUALITY]
    B --> D[显示常量 FPS 与帧间隔]
    B --> E[模板与交互模式常量]
    B --> F[目录常量 CONFIG/ASSETS/LIBRARY]
    F --> G[APP_ICON 与 SCRCPY_SERVER 路径]
    C --> H[供各模块 import 只读使用]
    D --> H
    E --> H
    G --> H
```
