# -*- coding: utf-8 -*-
"""场景动作执行：把 core.action_spec 解析出的动作下发到已连接设备。"""
from __future__ import annotations

import time

from PySide6.QtCore import Signal

from ..core.action_spec import (
    DEFAULT_DELAY,
    DEFAULT_DURATION,
    Action,
    dispatch_command,
    parse_actions,
)
from ..services.workers import TaskWorker

__all__ = [
    "Action", "parse_actions", "dispatch_command",
    "DEFAULT_DELAY", "DEFAULT_DURATION", "execute_actions", "ActionWorker",
]


def execute_actions(
    actions: list[Action],
    device,
    *,
    delay: float = DEFAULT_DELAY,
    on_dispatch=None,
    on_step=None,
) -> int:
    """顺序执行动作，返回已执行条数。device 须为已连接的 airtest 设备。

    on_dispatch 在调用设备 API 前触发，on_step 在 API 无异常返回后触发，
    两者配合可区分「未下发」与「已下发但设备无反应」。
    """
    executed = 0
    for index, action in enumerate(actions):
        if on_dispatch is not None:
            on_dispatch(index + 1, len(actions), action)
        if action.kind == "touch":
            device.touch(action.start)
        elif action.kind == "swipe":
            device.swipe(action.start, action.end, duration=action.duration)
        else:
            device.keyevent(action.key)
        executed += 1
        if on_step is not None:
            on_step(index + 1, len(actions), action)
        if delay > 0 and index < len(actions) - 1:
            time.sleep(delay)
    return executed


class ActionWorker(TaskWorker):
    """后台执行场景动作：设备 API 与间隔等待都不阻塞 UI 线程。"""

    dispatched = Signal(int, int, str)
    stepped = Signal(int, int, str)
    completed = Signal(int, float)

    def __init__(
        self,
        actions: list[Action],
        device,
        delay: float = DEFAULT_DELAY,
        parent=None,
    ):
        super().__init__(parent)
        self._actions = actions
        self._device = device
        self._delay = delay

    def _run_task(self) -> int:
        return execute_actions(
            self._actions,
            self._device,
            delay=self._delay,
            on_dispatch=lambda done, total, action: self.dispatched.emit(
                done, total, dispatch_command(action)
            ),
            on_step=lambda done, total, action: self.stepped.emit(
                done, total, action.summary()
            ),
        )

    def _emit_result(self, result: int, elapsed: float) -> None:
        self.completed.emit(int(result), elapsed)
