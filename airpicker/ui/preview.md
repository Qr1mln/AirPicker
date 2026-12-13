# airpicker/ui/preview.py

> 主窗口预览能力 Mixin：抓帧线程生命周期、帧渲染与标题栏 FPS。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[start 界面就绪] --> B[_maybe_start_preview 检查条件]
    B --> C{预览已启动 设备已连接 未暂停?}
    C -- 否 --> Z[不启动]
    C -- 是 --> D[创建 CaptureWorker 并连接信号]
    D --> E[同步视图宽高与 DPR]
    E --> F[worker.start 开始抓帧]
    F --> G[_on_frame_ready 收到帧]
    G --> H[更新 latest_bgr 与 QPixmap]
    H --> I[更新标题FPS]
    J[设备拖拽或工具栏拖拽] --> K[set_preview_paused 暂停/恢复抓帧]
    L[disconnect_device] --> M[_stop_capture 停止线程]
    N[帧源失败/恢复信号] --> O[记录画面源切换日志]
```
