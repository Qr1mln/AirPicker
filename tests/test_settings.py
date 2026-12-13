# -*- coding: utf-8 -*-
"""settings 模块测试：读取回退、字段校验与保存去重后的行为。"""
import json

import airpicker.core.settings as settings
from airpicker.core import settings_store


def patch_path(monkeypatch, tmp_path):
    """把设置文件指向临时目录，隔离真实用户配置。"""
    monkeypatch.setattr(settings, "SETTINGS_PATH", tmp_path / "settings.json")


class TestLoadSettings:
    def test_missing_file_returns_defaults(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        data = settings.load_settings()
        assert data == settings.DEFAULTS

    def test_corrupt_file_falls_back(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        settings.SETTINGS_PATH.write_text("{broken", encoding="utf-8")
        assert settings.load_settings() == settings.DEFAULTS

    def test_invalid_fields_ignored(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        settings.SETTINGS_PATH.write_text(json.dumps({
            "auto_connect": "yes",
            "adb_port": -1,
            "screenshot_name_mode": "bogus",
        }), encoding="utf-8")
        data = settings.load_settings()
        assert data["auto_connect"] is False
        assert data["screenshot_name_mode"] == "random"

    def test_legacy_seq_format_converted(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        settings.SETTINGS_PATH.write_text(json.dumps({
            "screenshot_seq_format": "0000",
        }), encoding="utf-8")
        data = settings.load_settings()
        assert data["screenshot_seq_expr"] == "screen_{0000}"

    def test_window_size_validated(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        settings.SETTINGS_PATH.write_text(json.dumps({
            "window_size": [800, 600],
        }), encoding="utf-8")
        assert settings.load_settings()["window_size"] == [800, 600]


class TestSaveSettings:
    def test_save_and_roundtrip(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        settings.save_auto_connect(True)
        settings.save_coord_expr("({x},{y})")
        data = settings.load_settings()
        assert data["auto_connect"] is True
        assert data["coord_expr"] == "({x},{y})"

    def test_save_preserves_other_fields(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        settings.save_auto_connect(True)
        settings.save_lock_ratio(False)
        data = settings.load_settings()
        assert data["auto_connect"] is True
        assert data["lock_ratio"] is False

    def test_empty_expr_falls_back_to_default(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        settings.save_screenshot_random_expr("   ")
        data = settings.load_settings()
        assert data["screenshot_random_expr"] == settings.DEFAULT_RANDOM_EXPR

    def test_invalid_name_mode_rejected(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        settings.save_screenshot_name_mode("bogus")
        assert settings.load_settings()["screenshot_name_mode"] == "random"

    def test_negative_seq_next_rejected(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        settings.save_screenshot_seq_next(-5)
        assert settings.load_settings()["screenshot_seq_next"] is None

    def test_toolbar_horizontal_nested(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        settings.save_toolbar_horizontal(True)
        assert settings.get_toolbar_horizontal(settings.load_settings()) is True

    def test_toolbar_docked_nested_preserved(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        settings.save_settings({"toolbar": {"horizontal": True, "docked": True}})
        data = settings.load_settings()
        assert settings.get_toolbar_horizontal(data) is True
        assert settings.get_toolbar_docked(data) is True

        settings.save_toolbar_horizontal(False)
        data = settings.load_settings()
        assert settings.get_toolbar_horizontal(data) is False
        assert settings.get_toolbar_docked(data) is True


class TestBatchSave:
    def test_save_settings_writes_once(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        writes = []
        monkeypatch.setattr(settings, "_write_settings", writes.append)

        settings.save_settings({
            "auto_connect": True,
            "coord_expr": "  ({x},{y})  ",
            "screenshot_seq_next": -1,
            "window_size": [800, 600],
        })

        assert len(writes) == 1
        saved = writes[0]
        assert saved["auto_connect"] is True
        assert saved["coord_expr"] == "({x},{y})"
        assert saved["screenshot_seq_next"] is None
        assert saved["window_size"] == [800, 600]
        assert saved["lock_ratio"] is True

    def test_save_settings_rejects_invalid_window_size(self, monkeypatch, tmp_path):
        patch_path(monkeypatch, tmp_path)
        settings.save_settings({"window_size": [0, 600]})
        assert settings.load_settings()["window_size"] is None


class TestGetters:
    def test_get_window_size(self):
        assert settings.get_window_size({"window_size": [640, 480]}) == (640, 480)
        assert settings.get_window_size({"window_size": None}) is None
        assert settings.get_window_size({}) is None

    def test_get_resource_dir_fallback(self):
        assert settings.get_resource_dir({}) == settings.PICS_DIR

    def test_relative_dir_resolved_against_root(self):
        path = settings.get_resource_dir({"resource_dir": "pics"})
        assert path == settings.ROOT / "pics"


class TestAtomicWrite:
    def test_write_replaces_target(self, tmp_path):
        path = tmp_path / "settings.json"
        settings_store.write_settings(path, {"value": 2})
        assert json.loads(path.read_text(encoding="utf-8")) == {"value": 2}
        assert not list(tmp_path.glob(".*.tmp"))

    def test_failed_replace_keeps_original_and_cleans_temp(self, monkeypatch, tmp_path):
        path = tmp_path / "settings.json"
        path.write_text('{"value": 1}', encoding="utf-8")

        def fail_replace(src, dst):
            raise OSError("replace failed")

        monkeypatch.setattr(settings_store.os, "replace", fail_replace)
        settings_store.write_settings(path, {"value": 2})

        assert path.read_text(encoding="utf-8") == '{"value": 1}'
        assert not list(tmp_path.glob(".*.tmp"))
