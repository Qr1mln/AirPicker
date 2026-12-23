# -*- coding: utf-8 -*-
"""场景后台线程：长生命周期持有 Poco 实例，队列驱动 init / dump / match。

Poco 首次初始化约 3~16 秒，且 dump 会阻塞，全部在此线程执行，UI 线程只投递命令。


执行逻辑流程图：

```mermaid
flowchart TD
    A[SceneWorker.run 后台线程] --> B[Poco 首次初始化耗时3-16秒]
    B --> C[init_poco 完成]
    C --> D{任务队列取任务}
    D -- dump --> E[_do_dump 抓取控件树]
    E --> F[发 dump 结果信号]
    D -- match --> G[_do_match 场景匹配]
    G --> G1[rank_scenes 全量排名]
    G1 --> G2[按场景各自阈值取首个达标场景]
    G2 --> H[发匹配结果信号 含 Top5 及各阈值]
    F --> D
    H --> D
    I[stop 停止] --> J[置停止标志 退出线程]
```
"""
from __future__ import annotations

import queue
import time
from typing import Any

from PySide6.QtCore import QThread, Signal

from ..core.poco_tree import connect_poco, dump_timed
from ..core.similarity import (
    DEFAULT_CONTENT_THRESHOLD, match_from_ranked, rank_scenes, scene_thresholds,
)


class SceneWorker(QThread):
    """在独立线程持有 Poco 实例；UI 通过 init_poco/dump/match 投递命令。"""

    initialized = Signal(str)                       # error
    dumped = Signal(object, float, str)             # tree, elapsed, error
    matched = Signal(str, float, object, float, str)  # name, score, detail, elapsed, error

    def __init__(self, serial: str = "", device: Any | None = None, parent=None):
        super().__init__(parent)
        self._serial = serial
        self._device = device
        self._poco: Any | None = None
        self._commands: queue.Queue[tuple[str, object]] = queue.Queue()

    # -------- UI 线程调用 --------
    def init_poco(self) -> None:
        self._commands.put(("init", None))

    def dump(self) -> None:
        self._commands.put(("dump", None))

    def match(
        self, scenes: list[dict], threshold: float, with_path: bool,
        content_threshold: float = DEFAULT_CONTENT_THRESHOLD,
    ) -> None:
        self._commands.put(("match", (scenes, threshold, with_path, content_threshold)))

    def set_device(self, device: Any | None) -> None:
        """设备连接后注入已连接设备，供初始化复用。"""
        self._device = device

    def stop(self) -> None:
        self.requestInterruption()
        self._commands.put(("stop", None))
        self.wait(3000)

    # -------- 后台线程 --------
    def run(self) -> None:
        while not self.isInterruptionRequested():
            try:
                name, payload = self._commands.get(timeout=0.2)
            except queue.Empty:
                continue
            if name == "stop":
                return
            if name == "init":
                poco, err = connect_poco(self._serial, self._device)
                self._poco = None if err else poco
                self.initialized.emit(err)
            elif name == "dump":
                self._do_dump()
            elif name == "match":
                self._do_match(payload)

    def _do_dump(self) -> None:
        if self._poco is None:
            self.dumped.emit(None, 0.0, "Poco 未初始化")
            return
        try:
            tree, elapsed = dump_timed(self._poco)
            self.dumped.emit(tree, elapsed, "")
        except Exception as exc:
            self.dumped.emit(None, 0.0, f"{type(exc).__name__}: {exc}")

    def _do_match(self, payload) -> None:
        scenes, threshold, with_path, *rest = payload
        content_threshold = rest[0] if rest else DEFAULT_CONTENT_THRESHOLD
        if self._poco is None:
            self.matched.emit("", 0.0, {}, 0.0, "Poco 未初始化")
            return
        started = time.perf_counter()
        try:
            tree, _ = dump_timed(self._poco)
            ranked = rank_scenes(
                tree, scenes, top_k=len(scenes) or 5, with_path=with_path,
                content_threshold=content_threshold,
            )
            elapsed = time.perf_counter() - started
            thresholds = scene_thresholds(scenes, threshold)
            hit = match_from_ranked(ranked, thresholds, threshold)
            detail = dict(hit[2]) if hit else {}
            detail["threshold"] = detail.get("threshold", float(threshold))
            detail["default_threshold"] = float(threshold)
            detail["top5"] = [
                {
                    "name": item[0], "score": item[1],
                    "threshold": thresholds.get(item[0], float(threshold)),
                }
                for item in ranked[:5]
            ]
            self.matched.emit(
                hit[0] if hit else "", hit[1] if hit else 0.0,
                detail, elapsed, "",
            )
        except Exception as exc:
            self.matched.emit(
                "", 0.0, {}, time.perf_counter() - started, f"{type(exc).__name__}: {exc}"
            )
