# airpicker/toolbar/widget.py

> 主窗口的无边框子部件：天然浮于父窗口之上、随之移动/最小化，可鼠标拖拽。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[FloatingToolbar 构造] --> B[创建各 IconButton]
    B --> C[绑定点击回调到 MainWindow]
    C --> D[_apply_orientation 横竖排布]
    E[mousePressEvent 拖拽开始] --> F[记录起点]
    G[mouseMoveEvent] --> H[移动工具栏位置]
    H --> I[_clamp_pos 约束在窗口内]
    J[mouseReleaseEvent] --> K[结束拖拽]
    L[_toggle_connection] --> M[发 connection_toggled]
    N[_toggle_scene_panel] --> O[切换场景面板显隐]
```
