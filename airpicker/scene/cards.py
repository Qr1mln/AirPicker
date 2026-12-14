# -*- coding: utf-8 -*-
"""场景卡片列表：渲染、增删改排序与动作执行（基准树由控件树面板采集）。

执行逻辑流程图：

```mermaid
flowchart TD
    A[_refresh_scene_list 刷新列表] --> B[load_scenes 读取场景配置]
    B --> C[_make_scene_card 逐条生成卡片]
    C --> D[_load_scene_pixmap 加载缩略图]
    D --> E[绑定编辑 执行 删除 移动按钮]
    F[run_scene_actions 点击执行] --> G[_execute_scene 后台执行动作]
    G --> H[_on_action_finished 完成回调]
    G --> I[_on_action_failed 失败日志]
    J[_add_scene 新增] --> K[弹出编辑器保存]
    L[_delete_scene 删除] --> M[移除配置并刷新]
```
"""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidgetItem,
    QMessageBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..core.poco_tree import iter_tree
from . import config
from .actions import ActionWorker, parse_actions


def tree_node_count(tree: dict | None) -> int:
    """统计基准控件树节点数。"""
    return sum(1 for _ in iter_tree(tree)) if isinstance(tree, dict) else 0


class SceneCardsMixin:
    """场景卡片列表能力，由 ScenePanel 混入。要求宿主提供 scene_list 与 _scene_editor。"""

    def _load_scene_pixmap(self, image: str) -> QPixmap | None:
        """从场景配置加载预览图：优先 data URL/base64，兼容文件名。"""
        if not image:
            return None
        raw = config.decode_image(image)
        if raw is not None:
            pix = QPixmap()
            pix.loadFromData(QByteArray(raw))
            return None if pix.isNull() else pix
        pix = QPixmap(str(config.SCENE_IMAGE_DIR / image))
        return None if pix.isNull() else pix

    def _refresh_scene_list(self) -> None:
        self.scene_list.clear()
        for index, scene in enumerate(config.load()["scenes"]):
            item = QListWidgetItem()
            item.setSizeHint(QSize(10, 88))
            self.scene_list.addItem(item)
            self.scene_list.setItemWidget(item, self._make_scene_card(index, scene))

    def _make_scene_card(self, index: int, scene: dict) -> QWidget:
        card = QFrame()
        card.setStyleSheet(
            "QFrame { background: #292929; border: 1px solid #3a3a3a; border-radius: 6px; }"
        )
        row = QHBoxLayout(card)
        row.setContentsMargins(10, 8, 10, 8)
        row.setSpacing(10)

        preview = QLabel()
        preview.setFixedSize(60, 60)
        pix = self._load_scene_pixmap(scene.get("image", ""))
        if pix is not None:
            preview.setPixmap(pix.scaled(60, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            preview.setAlignment(Qt.AlignCenter)
            preview.setText("无图")
            preview.setStyleSheet(
                "QLabel { background: #2b2b2b; border: 1px dashed #555555; "
                "border-radius: 4px; color: #666666; font-size: 11px; }"
            )
        row.addWidget(preview)

        body = QVBoxLayout()
        body.setSpacing(5)

        top = QHBoxLayout()
        name = QLabel(scene.get("name") or "(未命名)")
        name.setStyleSheet("color: #ffffff; font-weight: bold; font-size: 13px;")
        top.addWidget(name, 1)
        for text, tip, callback in (
            ("▶", "执行该场景动作", lambda: self._execute_scene(index)),
            ("↑", "上移", lambda: self._move_scene(index, -1)),
            ("↓", "下移", lambda: self._move_scene(index, 1)),
            ("×", "删除", lambda: self._delete_scene(index)),
        ):
            button = QToolButton()
            button.setObjectName("sceneCardButton")
            button.setText(text)
            button.setFixedSize(24, 24)
            button.setStyleSheet(
                "QToolButton#sceneCardButton { font-size: 13px; background: #242424; "
                "color: #dddddd; border: 1px solid #3a3a3a; border-radius: 4px; }"
                "QToolButton#sceneCardButton:hover { background: #3a3a3a; color: #ffffff; }"
            )
            button.setToolTip(tip)
            button.clicked.connect(lambda _checked=False, cb=callback: cb())
            top.addWidget(button)
        body.addLayout(top)

        feature = scene.get("feature", [])
        summary = (
            "、".join(str(r.get("text", "")) for r in feature if isinstance(r, dict))
            if isinstance(feature, list) else str(feature)
        )[:100] or "（无特征）"
        desc = QLabel(summary)
        desc.setStyleSheet("color: #cccccc; font-size: 12px;")
        desc.setWordWrap(True)
        body.addWidget(desc)

        raw_threshold = scene.get("threshold")
        if (isinstance(raw_threshold, (int, float)) and not isinstance(raw_threshold, bool)
                and 0 < raw_threshold <= 1):
            threshold_text = f"阈值: {float(raw_threshold):.2f}（独立）"
        else:
            threshold_text = f"阈值: 默认（{float(config.load()['similarity_threshold']):.2f}）"
        threshold_label = QLabel(threshold_text)
        threshold_label.setStyleSheet("color: #cccccc; font-size: 12px;")
        body.addWidget(threshold_label)

        actions, errors = parse_actions(scene.get("action", ""))
        action_text = (
            "；".join(a.summary() for a in actions)
            if not errors else f"动作格式错误：{errors[0]}"
        ) or "（无动作）"
        action_label = QLabel(f"动作: {action_text}")
        action_label.setStyleSheet(
            f"color: {'#ff7675' if errors else '#7ede7e'}; font-size: 12px;"
        )
        action_label.setWordWrap(True)
        body.addWidget(action_label)
        row.addLayout(body, 1)
        return card

    @staticmethod
    def _plain_scenes() -> list[dict]:
        return [
            {
                "name": s.get("name", ""),
                "feature": s.get("feature", []),
                "image": s.get("image", ""),
                "tree": s.get("tree"),
                "action": s.get("action", ""),
                "threshold": s.get("threshold"),
            }
            for s in config.load_scenes()
        ]

    def run_scene_actions(self, scene: dict, *, notify: bool = True) -> bool:
        """后台执行场景动作，返回是否成功发起。"""
        name = scene.get("name", "")
        actions, errors = parse_actions(scene.get("action", ""))
        if errors:
            message = "\n".join(errors)
            self.append_log(f"[执行失败] 场景「{name}」动作格式错误：{message}")
            if notify:
                QMessageBox.warning(self.window, "动作格式错误", message)
            return False
        if not actions:
            message = f"场景「{name}」尚未配置动作"
            self.append_log(f"[执行动作] {message}")
            if notify:
                QMessageBox.information(self.window, "提示", message)
            return False
        device = getattr(self.window, "device", None)
        if device is None:
            message = "尚未连接设备，请先连接设备"
            self.append_log(f"[执行失败] {message}")
            if notify:
                QMessageBox.warning(self.window, "提示", message)
            return False
        worker = getattr(self, "_action_worker", None)
        if worker is not None and worker.isRunning():
            self.append_log("[执行失败] 上一轮动作尚未结束，本轮跳过")
            return False

        self.append_log(f"[执行动作] 场景「{name}」开始执行 {len(actions)} 条动作")
        worker = ActionWorker(actions, device, parent=self)
        self._action_worker = worker
        worker.dispatched.connect(
            lambda done, total, cmd: self.append_log(f"[下发设备] {cmd}（{done}/{total}）")
        )
        worker.stepped.connect(
            lambda done, total, text: self.append_log(
                f"[设备已响应] {name}：{text}（{done}/{total}）"
            )
        )
        worker.completed.connect(
            lambda count, elapsed: self.append_log(
                f"[执行完成] 共执行 {count} 条动作（耗时 {elapsed:.1f}s）\n{'-' * 28}"
            )
        )
        worker.failed.connect(lambda message: self._on_action_failed(message, name, notify))
        worker.finished.connect(lambda w=worker: self._on_action_finished(w))
        worker.start()
        return True

    def _on_action_failed(self, message: str, name: str, notify: bool) -> None:
        self.append_log(f"[执行失败] 场景「{name}」：{message}")
        if notify:
            QMessageBox.warning(self.window, "执行失败", message)

    def _on_action_finished(self, worker: ActionWorker) -> None:
        if getattr(self, "_action_worker", None) is worker:
            self._action_worker = None
        worker.deleteLater()

    def _execute_scene(self, index: int) -> None:
        scenes = self._plain_scenes()
        if 0 <= index < len(scenes):
            self.run_scene_actions(scenes[index])

    def _add_scene(self) -> None:
        data = self._scene_editor()
        if data is not None:
            scenes = self._plain_scenes()
            scenes.append(data)
            config.save_scenes(scenes)
            self._refresh_scene_list()

    def _edit_scene_item(self, item) -> None:
        self._edit_scene_at(self.scene_list.row(item))

    def _edit_selected_scene(self) -> None:
        self._edit_scene_at(self.scene_list.currentRow())

    def _edit_scene_at(self, index: int) -> None:
        scenes = self._plain_scenes()
        if not 0 <= index < len(scenes):
            return
        data = self._scene_editor(scenes[index])
        if data is not None:
            scenes[index] = data
            config.save_scenes(scenes)
            self._refresh_scene_list()

    def _delete_scene(self, index: int) -> None:
        scenes = self._plain_scenes()
        if 0 <= index < len(scenes):
            scenes.pop(index)
            config.save_scenes(scenes)
            self._refresh_scene_list()

    def _move_scene(self, index: int, delta: int) -> None:
        scenes = self._plain_scenes()
        target = index + delta
        if 0 <= index < len(scenes) and 0 <= target < len(scenes):
            scenes[index], scenes[target] = scenes[target], scenes[index]
            config.save_scenes(scenes)
            self._refresh_scene_list()
