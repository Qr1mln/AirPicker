# -*- coding: utf-8 -*-
"""SceneEditorDialog 冒烟测试：offscreen 实例化，覆盖构建全链路与基本交互。"""
from __future__ import annotations

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from airpicker.ai.scene_editor_dialog import SceneEditorDialog


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


class DummyHost:
    """SceneEditorDialog 所需的最小宿主桩。"""

    window = None
    recognition_frame = None

    def _load_scene_pixmap(self, value):
        return None

    def append_log(self, message):
        self.logged = message


def test_new_scene_dialog_builds(qapp):
    dialog = SceneEditorDialog(None, None, host=DummyHost())
    assert dialog.windowTitle() == "新增场景"
    assert "weight" in dialog._desc_fields
    assert dialog._weight_total() == 0.0


def test_edit_scene_dialog_builds(qapp):
    """回归：构建期即执行动作校验，属性赋值必须先于首次校验。"""
    scene = {
        "name": "结算",
        "feature": [{"text": "立即领取", "weight": 100}],
        "image": "",
        "action": 'touch((540, 1200))\nkeyevent("HOME")',
    }
    dialog = SceneEditorDialog(None, scene, host=DummyHost())
    assert dialog.windowTitle() == "编辑场景"
    assert dialog._name_edit.text() == "结算"
    assert dialog._action_edit.toPlainText() == scene["action"]
    valid, errors = dialog._validate_actions()
    assert valid and errors == []
    assert dialog._weight_total() == 100.0


def test_table_json_roundtrip(qapp):
    scene = {"name": "a", "feature": [{"text": "首页", "weight": 50}], "image": "", "action": ""}
    dialog = SceneEditorDialog(None, scene, host=DummyHost())
    dialog._sync_table_to_json()
    assert json.loads(dialog._json_edit.toPlainText()) == [{"text": "首页", "weight": 50}]


def test_missing_weight_column_gets_auto_share(qapp):
    scene = {"name": "a", "feature": [{"text": "首页"}], "image": "", "action": ""}
    dialog = SceneEditorDialog(None, scene, host=DummyHost())
    dialog._sync_table_to_json()
    assert json.loads(dialog._json_edit.toPlainText()) == [{"text": "首页", "weight": 100}]


def test_recognized_rows_can_be_deleted(qapp):
    """识别填入的描述行可以逐行删除，且剩余权重仍合计 100%。"""
    dialog = SceneEditorDialog(None, None, host=DummyHost())
    answer = (
        '[{"id":1,"text":"友博客服","type":"文字"},'
        '{"id":2,"text":"提现","type":"按钮"}]'
    )
    dialog._on_recognized(answer, 0.1)
    assert dialog._desc_table.rowCount() == 2

    dialog._desc_table.cellWidget(0, dialog._delete_column()).click()
    assert dialog._desc_table.rowCount() == 1
    dialog._sync_table_to_json()
    assert json.loads(dialog._json_edit.toPlainText()) == [{"text": "提现", "weight": 100}]
    assert dialog._weight_total() == 100.0


def test_delete_selected_rows_rebalances_weights(qapp):
    dialog = make_weight_dialog(qapp)
    dialog._desc_table.selectRow(0)
    dialog._delete_selected_rows()
    assert dialog._desc_table.rowCount() == 2
    assert weight_texts(dialog) == ["50%", "50%"]
    assert dialog._weight_total() == 100.0


def test_clear_desc_rows(qapp):
    dialog = make_weight_dialog(qapp)
    dialog._clear_desc_rows()
    assert dialog._desc_table.rowCount() == 0
    assert json.loads(dialog._json_edit.toPlainText()) == []
    assert dialog._weight_total() == 0.0


def test_build_result_requires_name(qapp, monkeypatch):
    monkeypatch.setattr(
        "airpicker.ai.scene_editor_dialog.QMessageBox.warning", lambda *a, **k: None
    )
    dialog = SceneEditorDialog(None, None, host=DummyHost())
    assert dialog.build_result() is None


def test_build_result_collects_fields(qapp, monkeypatch):
    monkeypatch.setattr(
        "airpicker.ai.scene_editor_dialog.QMessageBox.warning", lambda *a, **k: None
    )
    scene = {
        "name": "结算",
        "feature": [{"text": "立即领取", "weight": 100}],
        "image": "data:image/png;base64,AAAA",
        "action": "touch((1, 2))",
    }
    dialog = SceneEditorDialog(None, scene, host=DummyHost())
    result = dialog.build_result()
    assert result == {
        "name": "结算",
        "feature": [{"text": "立即领取", "weight": 100}],
        "image": "data:image/png;base64,AAAA",
        "action": "touch((1, 2))",
    }


def make_weight_dialog(qapp):
    """构建 40/30/30 三行权重表格的对话框。"""
    scene = {"name": "a", "feature": [
        {"text": "A", "weight": 40}, {"text": "B", "weight": 30}, {"text": "C", "weight": 30},
    ], "image": "", "action": ""}
    return SceneEditorDialog(None, scene, host=DummyHost())


def weight_texts(dialog):
    col = dialog._desc_fields.index("weight")
    return [dialog._desc_table.item(r, col).text() for r in range(dialog._desc_table.rowCount())]


def set_weight(dialog, row, text):
    dialog._desc_table.item(row, dialog._desc_fields.index("weight")).setText(text)


class TestWeightDelegate:
    def make_dialog(self, qapp):
        scene = {"name": "a", "feature": [
            {"text": "A", "weight": 40}, {"text": "B", "weight": 30}, {"text": "C", "weight": 30},
        ], "image": "", "action": ""}
        return SceneEditorDialog(None, scene, host=DummyHost())

    def test_editor_data_strips_percent(self, qapp):
        dialog = self.make_dialog(qapp)
        index = dialog._desc_table.model().index(0, dialog._desc_fields.index("weight"))
        editor = dialog._weight_delegate.createEditor(dialog._desc_table, None, index)
        dialog._weight_delegate.setEditorData(editor, index)
        assert editor.text() == "40"

    def test_model_data_appends_percent_and_triggers_rebalance(self, qapp):
        """提交「50」自动补 % 并真实触发重分配信号链。"""
        dialog = self.make_dialog(qapp)
        col = dialog._desc_fields.index("weight")
        index = dialog._desc_table.model().index(1, col)
        editor = dialog._weight_delegate.createEditor(dialog._desc_table, None, index)
        editor.setText("50")
        dialog._weight_delegate.setModelData(editor, dialog._desc_table.model(), index)
        texts = weight_texts(dialog)
        assert texts == ["28.57%", "50%", "21.43%"]
        assert dialog._weight_total() == 100.0

    def test_model_data_accepts_trailing_percent(self, qapp):
        dialog = self.make_dialog(qapp)
        col = dialog._desc_fields.index("weight")
        index = dialog._desc_table.model().index(1, col)
        editor = dialog._weight_delegate.createEditor(dialog._desc_table, None, index)
        editor.setText("50%")
        dialog._weight_delegate.setModelData(editor, dialog._desc_table.model(), index)
        assert weight_texts(dialog)[1] == "50%"

    def test_model_data_rejects_invalid_input(self, qapp):
        dialog = self.make_dialog(qapp)
        col = dialog._desc_fields.index("weight")
        index = dialog._desc_table.model().index(1, col)
        editor = dialog._weight_delegate.createEditor(dialog._desc_table, None, index)
        editor.setText("abc")
        dialog._weight_delegate.setModelData(editor, dialog._desc_table.model(), index)
        assert weight_texts(dialog) == ["40%", "30%", "30%"]

    def test_model_data_rejects_empty_input(self, qapp):
        dialog = self.make_dialog(qapp)
        col = dialog._desc_fields.index("weight")
        index = dialog._desc_table.model().index(1, col)
        editor = dialog._weight_delegate.createEditor(dialog._desc_table, None, index)
        editor.setText("")
        dialog._weight_delegate.setModelData(editor, dialog._desc_table.model(), index)
        assert weight_texts(dialog) == ["40%", "30%", "30%"]


class TestLockedWeights:
    def test_locked_row_kept_others_rescaled(self, qapp):
        dialog = make_weight_dialog(qapp)
        dialog._desc_table.item(0, dialog._lock_column()).setCheckState(Qt.Checked)
        set_weight(dialog, 1, "50%")
        assert weight_texts(dialog) == ["40%", "50%", "10%"]
        assert dialog._weight_total() == 100.0

    def test_edited_row_keeps_input(self, qapp):
        """编辑行的输入值不被重分配覆盖，其余未锁定行缩放补足合计 100。"""
        dialog = make_weight_dialog(qapp)
        set_weight(dialog, 1, "50%")
        assert weight_texts(dialog)[1] == "50%"
        assert dialog._weight_total() == 100.0

    def test_free_rows_scale_proportionally(self, qapp):
        dialog = make_weight_dialog(qapp)
        set_weight(dialog, 1, "40%")
        assert weight_texts(dialog) == ["34.29%", "40%", "25.71%"]
        assert dialog._weight_total() == 100.0

    def test_locked_survives_table_json_roundtrip(self, qapp):
        dialog = make_weight_dialog(qapp)
        dialog._desc_table.item(0, dialog._lock_column()).setCheckState(Qt.Checked)
        dialog._sync_table_to_json()
        dialog._sync_from_json()
        assert dialog._row_locked(0)
        assert not dialog._row_locked(1)
        assert dialog._weight_total() == 100.0

    def test_all_locked_cannot_rebalance(self, qapp):
        dialog = make_weight_dialog(qapp)
        for row in range(dialog._desc_table.rowCount()):
            dialog._desc_table.item(row, dialog._lock_column()).setCheckState(Qt.Checked)
        set_weight(dialog, 0, "50%")
        assert weight_texts(dialog) == ["50%", "30%", "30%"]
        assert dialog._weight_total() == 110.0

    def test_free_rows_split_when_all_zero(self, qapp):
        scene = {"name": "a", "feature": [
            {"text": "A", "weight": 100}, {"text": "B", "weight": 0}, {"text": "C", "weight": 0},
        ], "image": "", "action": ""}
        dialog = SceneEditorDialog(None, scene, host=DummyHost())
        set_weight(dialog, 0, "0%")
        assert weight_texts(dialog) == ["0%", "50%", "50%"]
        assert dialog._weight_total() == 100.0
