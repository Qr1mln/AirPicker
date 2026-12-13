# airpicker/connection.py

> Android 连接协议：Airtest URI 的选项、默认值、校验与构建。

格式：Android://[adbhost:adbport]/[serialno]?param=value&...
参数与 airtest.core.android.Android.__init__ 一致，界面只展示 Android。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[输入连接配置] --> B[normalize 逐字段校验]
    B --> B1[host/port/serial 校验]
    B --> B2[四类方法枚举校验]
    B --> B3[文本字段去空白]
    B1 --> C[返回合法配置]
    B2 --> C
    B3 --> C
    C --> D{match_preset 比对四个预设}
    D -- 完全一致 --> E[返回预设名]
    D -- 不一致 --> F[返回 custom]
    C --> G[build_uri 拼 netloc 与 serial]
    G --> H[拼接非空参数为用户名串]
    H --> I[生成 Android URI]
```
