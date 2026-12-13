# -*- coding: utf-8 -*-
"""场景自动循环 Mixin：定时触发 dump→匹配→执行。

执行逻辑流程图：

```mermaid
flowchart TD
    A[_on_auto_loop_toggled 开启自动循环] --> B[_start_loop 启动循环]
    B --> C[_loop_tick 单次循环]
    C --> D[触发 dump 抓取控件树]
    D --> E[触发场景匹配]
    E --> F[命中则执行场景动作]
    F --> G[_schedule_loop 定时安排下一轮]
    G --> C
    H[关闭自动循环] --> I[取消定时器 停止循环]
```
"""
from __future__ import annotations


class AutoLoopMixin:
    """依赖宿主提供 panel / _loop_timer，并调用 start_matching()。"""

    def _on_auto_loop_toggled(self, enabled: bool) -> None:
        if enabled:
            self._start_loop()
        else:
            self._loop_timer.stop()
            self.panel.append_log("[自动循环] 已停止（当前轮自然结束）\n" + "-" * 28)

    def _on_loop_interval_changed(self, value: int) -> None:
        self._loop_timer.setInterval(int(value))
        if self._loop_timer.isActive():
            self._loop_timer.start()

    def _start_loop(self) -> None:
        if not self.panel.auto_loop_running:
            return
        self.panel.append_log(
            f"[自动循环] 已开启，间隔 {self._loop_timer.interval()} ms\n" + "-" * 28
        )
        self._loop_tick()

    def _loop_tick(self) -> None:
        if self.panel.auto_loop_running:
            self.start_matching()

    def _schedule_next_loop(self) -> None:
        if self.panel.auto_loop_running:
            self._loop_timer.start()
