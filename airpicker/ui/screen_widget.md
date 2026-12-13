# airpicker/ui/screen_widget.py

> 实时投屏画面显示：模式化鼠标交互、框选、取点与实时坐标标签。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[ScreenWidget 显示画面] --> Z[拖面板分隔条 画面区尺寸变化] --> Z1[_sync_view_params 同步给抓帧线程]
    A --> B[mousePressEvent 鼠标按下]
    B --> C{interaction_mode}
    C -- pick_coord --> D[pick_coord 取点]
    C -- select --> E[begin_selection 框选]
    C -- swipe --> F[begin_swipe 滑动取码]
    C -- gesture --> G[begin_gesture 手势]
    D --> H[cancel 右键取消]
    I[mouseMoveEvent] --> J[更新光标与选区预览]
    K[flash_screenshot] --> L[播放闪光动画]
    M[paintEvent] --> N[绘制光标 选区 高亮框]
```
