# airpicker/ui/window_geometry.py

> 主窗口尺寸持久化 Mixin。窗口尺寸完全由用户拖拽决定，程序不校正窗口比例；拖面板分隔条改变画面区尺寸时同步给抓帧线程。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[拖面板分隔条 画面区尺寸变化] --> B[_sync_view_params 同步尺寸与 DPR]
    B --> C[CaptureWorker.fit_frame 按开关等比或拉伸]
    D[关闭程序时] --> E[保存窗口尺寸]
```
