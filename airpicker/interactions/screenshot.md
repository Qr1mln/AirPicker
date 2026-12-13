# airpicker/interactions/screenshot.py

> 全屏截图：按设备原图分辨率保存到独立目录，并触发画面高亮反馈。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[capture_screenshot 点击截图] --> B[_screenshot_frame 获取帧]
    B --> C{设备已连接?}
    C -- 是 --> D[从 frame_source 实时抓帧]
    D -- 失败 --> E[回退最近一帧 latest_bgr]
    C -- 否 --> E
    E --> F{帧为空?}
    F -- 是 --> G[提示暂无画面]
    F -- 否 --> H[_screenshot_name 按表达式生成文件名]
    H --> I[序号模式计算下一个序号]
    I --> J[保存 PNG 到截图目录]
    J --> K[触发画面闪光反馈]
```
