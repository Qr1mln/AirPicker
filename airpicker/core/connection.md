# airpicker/core/connection.py

> Android 连接协议：Airtest URI 的默认值与构建。

格式：Android://[adbhost:adbport]/[serialno]
连接方式固定为 Airtest 默认组合（MINICAP + MINITOUCH + YOSEMITEIME +
MINICAPORI），URI 不携带方式参数；MINICAP 由 services.device 在连接前
预部署，scrcpy 视频流正常时画面走 scrcpy，启动失败回退 minicap 画面。

连接配置不做字段级校验：UI 控件（QSpinBox 范围约束、text().strip()）
是第一道防线；读写边界仅 merge_defaults 合并默认值，旧配置残留键自然
保留并被下次保存覆盖，手改的非法值由连接失败直接暴露。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[输入连接配置] --> B[merge_defaults 合并默认值]
    B --> C[build_uri 直接拼接]
    C --> D[生成不带参数的 Android URI]
```
