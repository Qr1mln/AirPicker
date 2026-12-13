# airpicker/window_geometry.py

> 主窗口尺寸/比例 Mixin：按设备比例校正窗口并持久化尺寸。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[_init_window_timers 初始化定时器] --> B[移动恢复定时器]
    A --> C[宽高比定时器]
    D[moveEvent 窗口移动] --> E[置 _window_moving 暂停预览]
    E --> F[启动移动恢复定时器]
    G[resizeEvent 尺寸变化] --> C
    C --> H[_apply_aspect_ratio 按设备比例校正]
    H --> I[_aspect_size 计算目标尺寸]
    J[_sync_window_aspect 帧尺寸变化] --> H
    K[_on_move_resume 定时器触发] --> L[恢复预览]
```
