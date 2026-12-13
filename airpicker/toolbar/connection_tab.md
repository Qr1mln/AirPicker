# airpicker/toolbar/connection_tab.py

> 设置弹窗「设备连接」页：连接状态、自动连接与 Android 连接参数。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[ConnectionTab 构造] --> B[渲染连接状态区]
    B --> C[渲染自动连接开关]
    C --> D[渲染连接方式预设与参数]
    E[set_connection_status] --> F[更新状态文本与按钮]
    G[_on_preset_changed 切换预设] --> H[填充该预设的方法参数]
    I[_on_method_changed 改方法] --> J[_on_connection_changed 回写配置]
    K[_on_auto_connect_changed] --> L[保存自动连接开关]
```
