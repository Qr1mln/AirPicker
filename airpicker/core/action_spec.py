# -*- coding: utf-8 -*-
"""场景动作语法解析（纯逻辑，无 Qt / 设备依赖）。

支持每行一条：
    touch((540, 1200))
    swipe((540, 1500), (540, 600))
    swipe((540, 1500), (540, 600), duration=0.5)
    keyevent("HOME")
    sleep(0.5)          # 延迟 0.5 秒，不调用设备


执行逻辑流程图：

```mermaid
flowchart TD
    A[输入动作脚本文本] --> B[parse_actions 逐行拆分]
    B --> C[跳过空行与注释行]
    C --> C2[跳过参数未填的插入骨架]
    C2 --> D[解析每行 Action 名称与参数]
    D --> E[生成动作列表]
    E --> F[dispatch_command 分发执行]
    F --> G{动作类型}
    G -- touch/swipe --> H[调用设备触控]
    G -- sleep --> I[等待指定时长]
    G -- 其他 --> J[对应处理分支]
    H --> K[返回执行结果]
    I --> K
    J --> K
```
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_NUM = r"-?\d+(?:\.\d+)?"
_POINT = rf"\(\s*({_NUM})\s*,\s*({_NUM})\s*\)"
_TOUCH_RE = re.compile(rf"^touch\s*\(\s*{_POINT}\s*\)\s*(?:#.*)?$")
_SWIPE_RE = re.compile(
    rf"^swipe\s*\(\s*{_POINT}\s*,\s*{_POINT}\s*"
    rf"(?:,\s*duration\s*=\s*({_NUM})\s*)?\)\s*(?:#.*)?$"
)
_KEY_RE = re.compile(
    r"^keyevent\s*\(\s*(?:([\"'])([^\"']+)\1|([A-Za-z_][A-Za-z0-9_]*|\d+))\s*\)"
    r"\s*(?:#.*)?$"
)
# 延迟命令：参数是秒数（非负，可小数），如 sleep(0.5) = 0.5 秒，不调用设备
_SLEEP_RE = re.compile(r"^sleep\s*\(\s*(\d+(?:\.\d+)?)\s*\)\s*(?:#.*)?$")
# 编辑器插入的动作骨架（参数还没填），不视为有效动作也不报错
_TEMPLATE_RE = re.compile(r"^(?:touch|swipe|keyevent|sleep)\s*\(\s*\)\s*(?:#.*)?$")

DEFAULT_DURATION = 0.3
DEFAULT_DELAY = 0.3


@dataclass(frozen=True)
class Action:
    """一条已解析的动作。"""

    kind: str
    start: tuple[int, int] = (0, 0)
    end: tuple[int, int] | None = None
    duration: float = DEFAULT_DURATION
    raw: str = ""
    line: int = 0
    key: str = ""
    seconds: float = 0.0  # sleep 延迟秒数；若后面还有动作，会再叠加 DEFAULT_DELAY 的间隔

    def summary(self) -> str:
        if self.kind == "touch":
            return f"touch{self.start}"
        if self.kind == "keyevent":
            return f'keyevent("{self.key}")'
        if self.kind == "sleep":
            return f"sleep({self.seconds:g}s)"
        return f"swipe{self.start}→{self.end}"


def parse_actions(text: str) -> tuple[list[Action], list[str]]:
    """解析动作文本，返回 (动作列表, 错误列表)。错误含行号，便于定位。"""
    actions: list[Action] = []
    errors: list[str] = []
    for lineno, raw_line in enumerate((text or "").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if _TEMPLATE_RE.match(line):
            continue
        touch = _TOUCH_RE.match(line)
        if touch:
            x, y = (int(float(touch.group(i))) for i in (1, 2))
            actions.append(Action("touch", (x, y), raw=line, line=lineno))
            continue
        swipe = _SWIPE_RE.match(line)
        if swipe:
            x1, y1, x2, y2 = (int(float(swipe.group(i))) for i in (1, 2, 3, 4))
            duration = float(swipe.group(5)) if swipe.group(5) else DEFAULT_DURATION
            actions.append(
                Action("swipe", (x1, y1), (x2, y2), duration=duration, raw=line, line=lineno)
            )
            continue
        keyevent = _KEY_RE.match(line)
        if keyevent:
            key = keyevent.group(2) or keyevent.group(3)
            actions.append(Action("keyevent", key=key, raw=line, line=lineno))
            continue
        sleep = _SLEEP_RE.match(line)
        if sleep:
            actions.append(
                Action("sleep", seconds=float(sleep.group(1)), raw=line, line=lineno)
            )
            continue
        errors.append(
            f"第 {lineno} 行无法识别：{line}"
            '（支持 touch((x, y)) / swipe((x1, y1), (x2, y2)) / keyevent("HOME") / sleep(0.5)）'
        )
    return actions, errors


def dispatch_command(action: Action) -> str:
    """动作对应的设备下发命令描述（纯本地执行）。"""
    if action.kind == "touch":
        return f"device.touch({action.start})"
    if action.kind == "swipe":
        return f"device.swipe({action.start}, {action.end}, duration={action.duration})"
    if action.kind == "sleep":
        return f"sleep({action.seconds:g}s)"
    return f"device.keyevent({action.key!r})"
