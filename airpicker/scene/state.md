# airpicker/scene/state.py

> 场景面板停靠状态 Mixin：窗口状态持久化与工具栏定位。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[_save_state 保存状态] --> B[记录停靠窗可见性]
    B --> C[写入配置持久化]
    D[_restore_state 恢复状态] --> E[读取保存的状态]
    E --> F[_place_toolbar 还原工具栏位置]
    G[_on_dock_changed 停靠区变化] --> H[延时保存]
```
