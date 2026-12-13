# -*- coding: utf-8 -*-
"""一次性后台任务线程基类：统一异常捕获、失败信号与耗时计量。

执行逻辑流程图：

```mermaid
flowchart TD
    A[TaskWorker.run] --> B[_before_task 准备]
    B --> C[_run_task 执行子类任务]
    C -- 异常 --> D[捕获异常]
    C -- 成功 --> E[得到结果]
    D --> F[_emit_result 发失败信号]
    E --> G[_emit_result 发成功信号]
    F --> H[UI 线程处理结果]
    G --> H
```
"""
from __future__ import annotations

import time
from typing import Any

from PySide6.QtCore import QThread, Signal


class TaskWorker(QThread):
    """执行单次任务并回传结果的线程模板基类。

    子类实现 _run_task() 执行任务、_emit_result() 发送结果信号；
    需要在任务前发准备信号（如提示词）时重写 _before_task()。
    任务异常统一转成 failed 信号文本，避免线程异常静默丢失。
    """

    failed = Signal(str)

    def run(self) -> None:
        started = time.perf_counter()
        self._before_task()
        try:
            result = self._run_task()
        except Exception as exc:
            self.failed.emit(str(exc).strip() or type(exc).__name__)
            return
        self._emit_result(result, time.perf_counter() - started)

    def _before_task(self) -> None:
        """任务执行前的钩子，默认无操作。"""

    def _run_task(self) -> Any:
        """子类实现：执行任务并返回结果；抛出异常则走 failed 信号。"""
        raise NotImplementedError

    def _emit_result(self, result: Any, elapsed: float) -> None:
        """子类实现：用各自的业务信号发出结果与耗时（秒）。"""
        raise NotImplementedError
