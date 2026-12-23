# -*- coding: utf-8 -*-
"""场景模块接入层：worker 生命周期、面板显隐与 Poco dump→匹配→执行流程。

执行逻辑流程图：

```mermaid
flowchart TD
    A[SceneAddon 挂载] --> B[构造面板与 Worker]
    B --> C[on_device_connected 设备就绪]
    C --> D[_ensure_worker 启动场景线程]
    D --> E[_on_initialized Poco 初始化完成]
    E --> F[start_dump 抓取控件树]
    F --> G[_on_dumped 得到控件树]
    G --> H[更新树视图显示]
    I[start_matching] --> J[匹配场景]
    J --> K[_on_matched 始终打印 Top5 相似度日志]
    K --> L{是否达阈值?}
    L -- 是 --> M[可选执行动作]
    L[toggle 点击场景按钮] --> M[_set_visible 显示或隐藏面板]
```
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QTimer

from . import config
from .auto_loop import AutoLoopMixin
from .panel import ScenePanel
from .state import SceneStateMixin
from .worker import SceneWorker


class SceneAddon(AutoLoopMixin, SceneStateMixin, QObject):
    """把控件树 / 场景配置 / 状态日志三个停靠面板挂到主窗口。"""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self._worker: SceneWorker | None = None
        self._loop_timer = QTimer(self)
        self._loop_timer.setSingleShot(True)
        self._loop_timer.setInterval(int(config.load()["auto_loop_interval_ms"]))
        self._loop_timer.timeout.connect(self._loop_tick)
        cfg = config.load()
        self._visible_pref = any(bool(cfg[key]) for key in config.DOCK_VISIBLE_KEYS)
        self._setting_visibility = False
        self._restoring_state = False
        self._state_timer = QTimer(self)
        self._state_timer.setSingleShot(True)
        self._state_timer.timeout.connect(self._save_state)

        self.panel = ScenePanel(window)
        self.docks: list = self.panel.docks
        self.panel.dump_requested.connect(self.start_dump)
        self.panel.match_requested.connect(self.start_matching)
        self.panel.auto_loop_toggled.connect(self._on_auto_loop_toggled)
        self.panel.loop_interval_changed.connect(self._on_loop_interval_changed)
        if self.panel.auto_loop_running:
            QTimer.singleShot(0, self._start_loop)
        for dock in self.docks:
            dock.visibilityChanged.connect(self._on_dock_visibility)
            dock.topLevelChanged.connect(self._on_dock_changed)
            dock.dockLocationChanged.connect(self._on_dock_changed)

        window.toolbar.scene_clicked.connect(self.toggle)
        window.toolbar.set_scene_active(self._visible_pref)
        self._setting_visibility = True
        try:
            for key in config.DOCK_VISIBLE_KEYS:
                self.panel.set_dock_visible(key, bool(cfg.get(key, self._visible_pref)))
        finally:
            self._setting_visibility = False
        window.installEventFilter(self)
        QTimer.singleShot(0, self._restore_state)
        QTimer.singleShot(0, self._ensure_worker)

    # -------- worker 生命周期 --------
    def _ensure_worker(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        serial = ""
        try:
            from ..core.settings import get_connection, load_settings
            serial = str(get_connection(load_settings()).get("serial") or "")
        except Exception:
            pass
        self._worker = SceneWorker(serial, getattr(self.window, "device", None), self)
        self._worker.initialized.connect(self._on_initialized)
        self._worker.dumped.connect(self._on_dumped)
        self._worker.matched.connect(self._on_matched)
        self._worker.start()
        self._worker.init_poco()

    def on_device_connected(self, device) -> None:
        """设备连接成功后由主窗口调用：注入设备并重新初始化 Poco。"""
        if self._worker is not None and self._worker.isRunning():
            self._worker.set_device(device)
            self._worker.init_poco()

    def _on_initialized(self, error: str) -> None:
        if error:
            self.panel.append_log(f"[控件树] Poco 初始化失败：{error}")
        else:
            self.panel.append_log("[控件树] Poco 已就绪")

    def eventFilter(self, obj, event) -> bool:
        if obj is self.window:
            kind = event.type()
            if kind == QEvent.Close:
                self._loop_timer.stop()
                self._save_state()
                config.save(panel_visible=self._visible_pref)
                if self._worker is not None and self._worker.isRunning():
                    self._worker.stop()
                action_worker = getattr(self.panel, "_action_worker", None)
                if action_worker is not None and action_worker.isRunning():
                    action_worker.requestInterruption()
                    action_worker.wait(2000)
            elif kind in (QEvent.Move, QEvent.Resize):
                self._state_timer.start(400)
        return super().eventFilter(obj, event)

    def toggle(self) -> None:
        self._set_visible(not self.panel.any_visible())

    def collapse(self) -> None:
        self._set_visible(False)

    def _save_dock_visibility(self, **overrides: bool) -> dict[str, bool]:
        cfg = config.load()
        values = {
            key: bool(overrides.get(key, cfg.get(key, False)))
            for key in config.DOCK_VISIBLE_KEYS
        }
        values["panel_visible"] = any(values.values())
        config.save(**values)
        self._visible_pref = values["panel_visible"]
        return values

    def set_dock_visible(self, key: str, visible: bool) -> None:
        """单独显示/隐藏一个场景子窗口。"""
        if key not in config.DOCK_VISIBLE_KEYS:
            return
        self._setting_visibility = True
        try:
            self.panel.set_dock_visible(key, visible)
        finally:
            self._setting_visibility = False
        self._save_dock_visibility(**{key: bool(visible)})
        self.window.toolbar.set_scene_active(self._visible_pref)
        self._state_timer.start(100)

    def _set_visible(self, visible: bool) -> None:
        visible = bool(visible)
        self._setting_visibility = True
        try:
            self.panel.set_visible_all(visible)
        finally:
            self._setting_visibility = False
        self._save_dock_visibility(**{key: visible for key in config.DOCK_VISIBLE_KEYS})
        self.window.toolbar.set_scene_active(self._visible_pref)
        self._state_timer.start(100)

    # -------- dump --------
    def start_dump(self) -> None:
        """由编辑对话框触发：dump 当前控件树，结果回传给对话框展示。"""
        if self._worker is None or not self._worker.isRunning():
            self.panel.tree_updated.emit(None)
            return
        self._worker.dump()

    def _on_dumped(self, tree, elapsed: float, error: str) -> None:
        if error:
            self.panel.append_log(f"[控件树] dump 失败：{error}")
            self.panel.tree_updated.emit(None)
            return
        self.panel.set_current_tree(tree)
        self.panel.append_log(f"[控件树] dump 完成（耗时 {elapsed:.3f}s）")

    # -------- 匹配 --------
    def start_matching(self) -> None:
        if self._worker is None or not self._worker.isRunning():
            return
        scenes = self.panel.scenes()
        if not scenes:
            self.panel.append_log("[提示] 没有已采集基准的场景，请先采集基准控件树")
            self._schedule_next_loop()
            return
        cfg = config.load()
        self.panel.match_button.setEnabled(False)
        self.panel.append_log("[匹配场景] 正在 dump 当前控件树并比对…")
        self._worker.match(
            scenes,
            float(cfg["similarity_threshold"]),
            bool(cfg["with_path"]),
            float(cfg["content_similarity_threshold"]),
        )

    def _on_matched(self, name: str, score: float, detail: dict, elapsed: float, error: str) -> None:
        self.panel.match_button.setEnabled(True)
        if error:
            self.panel.append_log(f"[匹配场景] 失败：{error}")
            self._schedule_next_loop()
            return
        top5 = detail.get("top5", [])
        default_threshold = float(detail.get("default_threshold", detail.get("threshold", 0.0)))
        if top5:
            lines = [
                f"[匹配场景] Top{len(top5)} 相似度（默认阈值 {default_threshold:.3f}，"
                f"耗时 {elapsed:.3f}s）："
            ]
            for rank, item in enumerate(top5, 1):
                item_score = float(item.get("score", 0.0))
                item_threshold = float(item.get("threshold", default_threshold))
                mark = " [达标]" if item_score >= item_threshold else ""
                lines.append(
                    f"  {rank}. {item.get('name', '')} · {item_score:.3f} "
                    f"· 阈值 {item_threshold:.3f}{mark}"
                )
            self.panel.append_log("\n".join(lines))
        else:
            self.panel.append_log(f"[匹配场景] 无可用场景基准（耗时 {elapsed:.3f}s）")
        if not name:
            self.panel.append_log("[匹配场景] 未达阈值，不执行动作")
            self._schedule_next_loop()
            return
        hit_threshold = float(detail.get("threshold", default_threshold))
        self.panel.append_log(
            f"[匹配场景] 命中 {name} · 相似度 {score:.3f} · 阈值 {hit_threshold:.3f} · "
            f"命中特征 {len(detail.get('matched', []))} / 基准特征 "
            f"{len(detail.get('matched', [])) + len(detail.get('only_library', []))}"
        )
        fuzzy = detail.get("fuzzy_matched") or []
        if fuzzy:
            lines = [f"[匹配场景] 内容近似 {len(fuzzy)} 处："]
            for item in fuzzy:
                lines.append(
                    f"  {item['current']} ≈ {item['library']} "
                    f"（{float(item['similarity']):.3f}）"
                )
            self.panel.append_log("\n".join(lines))
        if self.panel.match_execute_check.isChecked():
            matched = next(
                (s for s in config.load_scenes() if s.get("name") == name), None
            )
            if matched is None:
                self.panel.append_log(f"[执行动作] 未找到场景「{name}」的配置")
            else:
                self.panel.run_scene_actions(matched, notify=False)
        self._schedule_next_loop()
