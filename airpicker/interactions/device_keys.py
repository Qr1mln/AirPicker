# -*- coding: utf-8 -*-
"""工具栏设备按键：向设备发送 BACK / HOME。

执行逻辑流程图：

```mermaid
flowchart TD
    A[点击返回或主页按钮] --> B[device_back 或 device_home]
    B --> C[_send_key 组装按键码]
    C --> D{已连接设备?}
    D -- 否 --> E[提示未连接]
    D -- 是 --> F[调用 device.keyevent 下发]
    F --> G[设备执行 BACK 或 HOME]
```
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class DeviceKeyMixin:
    def device_back(self) -> None:
        self._send_key("BACK", "返回")

    def device_home(self) -> None:
        self._send_key("HOME", "主页")

    def _send_key(self, key: str, label: str) -> None:
        if not self._require_device():
            return
        try:
            self.device.keyevent(key)
            logger.info(f"[按键] {label}")
        except Exception as exc:
            logger.warning(f"{label}失败：{exc}")
