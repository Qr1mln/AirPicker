# airpicker/toolbar/widget.py

> 设备实时画面上的独立悬浮工具栏窗口：Qt.Tool 顶层窗口，按画面锚点跟随主窗口，可拖拽。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[FloatingToolbar 构造] --> B[创建各 IconButton]
    B --> C[以 Qt.Tool 独立窗口显示并用 Signal 暴露点击]
    C --> D[_apply_orientation 横竖排布并锚定画面右上角]
    E[宿主 Move/Resize/Show] --> F[跟随实时画面重新锚定]
    G[mouseMoveEvent] --> H[桌面坐标自由拖动并更新相对锚点]
    I[set_docked True] --> J[插入实时画面布局顶部并禁用拖拽]
    K[set_docked False] --> D
    L[_toggle_connection] --> M[发 connection_toggled]
    N[_toggle_scene_panel] --> O[发 scene_clicked]
```
