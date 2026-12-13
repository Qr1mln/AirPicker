# airpicker/services/device.py

> Android 设备连接门面：URI 构造、connect/disconnect 与失败诊断。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[connect 连接设备] --> B[读取连接与 scrcpy 配置]
    B --> C{scrcpy 启用?}
    C -- 是 --> D[用 JAVACAP 构造 URI 仅用 airtest 触控]
    C -- 否 --> E[配置 MINICAP 并预部署]
    D --> F[connect_device 建立连接]
    E --> F
    F -- 失败 --> G[强制重启 adb 后重试]
    G --> H{仍失败?}
    H -- 是 --> I[抛异常由UI诊断]
    H -- 否 --> J[得到 device]
    F -- 成功 --> J
    J --> K[启动 ScrcpyStream 挂到 frame_source]
    K -- 失败 --> L[回退 airtest 截图]
    K -- 成功 --> M[scrcpy 视频流就绪]
    N[disconnect] --> O[关闭帧源并释放设备]
```
