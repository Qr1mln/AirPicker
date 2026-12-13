# airpicker/interactions/gesture.py

> 默认鼠标模拟触控，以及滑动取码模式。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[鼠标按下] --> B{当前模式}
    B -- 滑动取码 --> C[begin_swipe 记录起点]
    B -- 默认手势 --> D[begin_gesture 记录起点]
    C --> E[update_swipe 更新终点显示预览]
    E --> F[finish_swipe 生成 swipe 代码]
    D --> G[update_gesture 跟随移动]
    G --> H{移动距离超阈值?}
    H -- 否 --> I[finish_gesture 视为点击]
    I --> J[_tap_device 下发点击]
    H -- 是 --> K[_swipe_device 下发滑动]
    L[右键取消] --> M[cancel 清理状态]
```
