# airpicker/connection.py

> Android 连接协议：Airtest URI 的默认值、校验与构建。

格式：Android://[adbhost:adbport]/[serialno]
连接方式固定为 Airtest 默认组合（MINICAP + MINITOUCH + YOSEMITEIME +
MINICAPORI），URI 不携带方式参数；MINICAP 由 services.device 在连接前
预部署，scrcpy 视频流正常时画面走 scrcpy，启动失败回退 minicap 画面。

normalize 仅在配置读写边界（settings.py 的读取与保存）调用一次；
内部使用环节假定输入已规整，不再重复校验。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[配置读写边界] --> B[normalize 逐字段校验]
    B --> B1[host/port/serial/adb_path 校验]
    B1 --> C[返回合法配置]
    C --> D[build_uri 直接拼接]
    D --> E[生成不带参数的 Android URI]
```
