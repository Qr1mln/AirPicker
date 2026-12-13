# airpicker/services/device.py

> Android 设备连接门面：URI 构造、connect/disconnect 与失败诊断。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[connect 连接设备] --> B[读取连接与 scrcpy 配置]
    B --> B1[预部署 MINICAP 并生成默认 URI]
    B1 --> F[connect_device 建立连接]
    F -- 失败 --> G[强制重启 adb 后重试]
    G --> H{仍失败?}
    H -- 是 --> I[抛异常由UI诊断]
    H -- 否 --> J[得到 device]
    F -- 成功 --> J
    J --> K{scrcpy 启用?}
    K -- 是 --> L[启动 ScrcpyStream 挂到 frame_source]
    L -- 失败 --> M[回退 MINICAP 截图]
    L -- 成功 --> N[scrcpy 视频流就绪]
    K -- 否 --> N
    D2[disconnect] --> O[关闭帧源并释放设备]
```
