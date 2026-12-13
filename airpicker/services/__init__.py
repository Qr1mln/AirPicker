# -*- coding: utf-8 -*-
"""服务层：设备 I/O、ADB 自愈与后台线程基类。

执行逻辑流程图：

```mermaid
flowchart TD
    A[导入 services 包] --> B[暴露 device 连接门面]
    B --> C[暴露 adb 命令封装]
    B --> D[暴露 workers 后台基类]
    C --> E[scrcpy 帧源按需惰性导入]
    D --> F[避免 PyAV 成为硬依赖]
```
"""
from .device import build_uri, connect, device_screen_wh, diagnose_failure, disconnect
from .workers import TaskWorker

__all__ = [
    "TaskWorker",
    "build_uri", "connect", "disconnect", "device_screen_wh", "diagnose_failure",
]
