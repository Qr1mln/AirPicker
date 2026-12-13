# airpicker/toolbar/connection_tab.py

> 设置弹窗「设备连接」页：连接状态、自动连接与 Android 连接参数。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[ConnectionTab 构造] --> B[渲染连接状态区]
    B --> C[渲染自动连接开关]
    C --> D[渲染基础连接参数与 URI 预览]
    E[set_connection_status] --> F[更新状态文本与按钮]
    G[_on_connection_changed] --> H[生成 URI 并回写配置]
    K[_on_auto_connect_changed] --> L[保存自动连接开关]
```
