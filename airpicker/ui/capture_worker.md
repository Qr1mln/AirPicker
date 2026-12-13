# airpicker/ui/capture_worker.py

> 后台抓帧线程：把阻塞的 device.snapshot() 移出 UI 线程。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[QThread.run 抓帧循环] --> B{收到中断请求?}
    B -- 是 --> Z[退出线程]
    B -- 否 --> C{_paused 暂停?}
    C -- 是 --> C1[msleep 50ms] --> B
    C -- 否 --> D[确定间隔 等待态2s / 正常33ms]
    D --> E0[_capture_raw 优先 scrcpy 帧源]
    E0 -- 成功 --> J[to_bgr 转 BGR]
    E0 -- 异常 --> E1[回退 MINICAP 发 frame_source_failed]
    E1 --> E2{距上次失败 >= 3s?}
    E2 -- 是 --> E0
    E2 -- 否 --> E3[继续用 device.snapshot]
    E3 -- 异常 --> F[_on_failure 失败计数+1]
    F --> G{失败数 >= 3?}
    G -- 是 --> H[置 _waiting 发 device_waiting]
    G -- 否 --> I[msleep 间隔] --> B
    H --> I
    E3 -- 成功 --> J
    J --> K{帧为空?}
    K -- 是 --> I
    K -- 否 --> L{处于等待态?}
    L -- 是 --> M[复位计数 发 device_recovered]
    L -- 否 --> N[fit_frame 缩放]
    M --> N
    N --> O[发 frame_ready 信号] --> I
```
