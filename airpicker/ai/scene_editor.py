# -*- coding: utf-8 -*-
"""场景编辑对话框能力，由 AIPanel 混入；对话框实现见 scene_editor_dialog。"""
from __future__ import annotations

from PySide6.QtWidgets import QDialog

from .scene_editor_dialog import SceneEditorDialog


class SceneEditorMixin:
    """场景编辑入口，由 AIPanel 混入。要求宿主提供 window / recognition_frame / append_log。"""

    def _scene_editor(self, scene: dict[str, str] | None = None) -> dict[str, str] | None:
        """打开新增 / 编辑场景对话框，返回编辑结果；取消或名称为空时返回 None。"""
        dialog = SceneEditorDialog(self.window, scene, host=self)
        if dialog.exec() != QDialog.Accepted:
            return None
        return dialog.build_result()
