# airpicker/interactions/device_keys.py

> 工具栏设备按键：向设备发送 BACK / HOME。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[点击返回或主页按钮] --> B[device_back 或 device_home]
    B --> C[_send_key 组装按键码]
    C --> D{已连接设备?}
    D -- 否 --> E[提示未连接]
    D -- 是 --> F[调用 device.keyevent 下发]
    F --> G[设备执行 BACK 或 HOME]
```
