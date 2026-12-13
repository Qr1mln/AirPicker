# airpicker/services/scrcpy_stream.py

> scrcpy 5.0.1 视频流客户端：adb forward + H.264 解码，对外提供 snapshot()。

协议要点（scrcpy 5.0.1，forward 模式、audio=false、control=false）：
- adb push server -> /data/local/tmp/scrcpy-server-airpicker.jar
- adb forward tcp:<port> localabstract:scrcpy_<scid:08x>
- app_process 启动 Server，第一参数为版本号 "5.0.1"
- video socket 握手：1 字节 dummy(0x00) + 64 字节设备名 + 4 字节 codec_id("h264")
- 之后循环：12 字节包头 + payload；首字节 MSB=1 为 session packet（无 payload），
  其余为 frame packet（u64 pts_and_flags + u32 packet_size + Annex-B H.264）

## 执行逻辑流程图

```mermaid
flowchart TD
    A[ScrcpyStream.start] --> B[_push_server 推送 server 到设备]
    B --> C[_forward 建立 adb 端口转发]
    C --> D[_launch_server 启动 app_process]
    D --> E[_connect_video 连接 video socket]
    E --> F[读 dummy 字节与设备名]
    F --> G[读 codec_id 确认为 h264]
    G --> H[启动 _decode_loop 解码线程]
    H --> I[读12字节包头 超时容错继续等]
    I --> J{首字节高位为1?}
    J -- 是 session --> K[重置解码器 读宽高]
    J -- 否 frame --> L[读 payload 送 PyAV 解码]
    L --> M[得到 BGR 帧更新 _latest]
    M --> I
    I -- 连接中断 --> U[_reconnect 重建server/forward/socket 最多3次]
    U -- 成功 --> I
    U -- 失败 --> V[线程退出 snapshot 报错 上层回退 MINICAP]
    N[snapshot] --> N0{解码线程存活?}
    N0 -- 否 --> V
    N0 -- 是 --> O{首帧已到?}
    O -- 否 --> P[等待最多2秒]
    O -- 是 --> Q[返回帧副本]
    R[close] --> S[停线程 结束server 清forward]
```
