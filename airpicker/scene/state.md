# airpicker/scene/state.py

> 场景面板停靠状态 Mixin：窗口状态持久化、泊位宽度同步与工具栏定位。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[_save_state 保存状态] --> B[记录停靠窗可见性]
    B --> C[记录主窗口位置与工具栏位置]
    C --> D[写入配置持久化]
    E[_restore_state 恢复状态] --> F[读取保存的状态]
    F --> G[_sync_dock_width 同步 dock 宽度]
    G --> H[_place_toolbar 还原工具栏位置]
    I[_on_dock_changed 停靠区变化] --> J[重新布局并保存]
```
