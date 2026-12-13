# airpicker/interactions/device_connection.py

> 设备连接的异步执行与主窗口连接状态管理。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[toggle_connection 点击连接] --> B{当前已连接?}
    B -- 是 --> C[disconnect_device 断开]
    B -- 否 --> D[connect_device 发起连接]
    D --> E[DeviceConnectWorker.run 后台执行]
    E --> F[connect 建立设备与 scrcpy 帧源]
    F --> G{成功?}
    G -- 否 --> H[发 failed 信号 诊断提示]
    G -- 是 --> I[发 connected 信号]
    I --> J[_on_device_connected 更新UI]
    J --> K[启动预览并通知场景扩展]
    C --> L[停止抓帧 释放设备与帧源]
    L --> M[清空画面与状态]
```
