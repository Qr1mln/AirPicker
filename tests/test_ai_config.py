# -*- coding: utf-8 -*-
"""ai.config 测试：场景描述解析、图片编解码与场景文件读写。"""
import base64
import json

import airpicker.ai.config as ai_config


def patch_config_paths(monkeypatch, tmp_path):
    """把 AI 配置与场景目录指向临时目录，隔离真实用户配置。"""
    monkeypatch.setattr(ai_config, "CONFIG_PATH", tmp_path / "ai_settings.json")
    monkeypatch.setattr(ai_config, "SCENE_IMAGE_DIR", tmp_path / "scenes")


class TestParseDesc:
    def test_json_array_format(self):
        rows = ai_config.parse_desc('[{"text":"立即领取","weight":8}]')
        assert rows == [{"text": "立即领取", "weight": 8.0}]

    def test_json_code_fence_stripped(self):
        rows = ai_config.parse_desc('```json\n[{"text":"首页","weight":2}]\n```')
        assert rows == [{"text": "首页", "weight": 2.0}]

    def test_legacy_weight_syntax(self):
        rows = ai_config.parse_desc("立即领取*8\n恭喜获得")
        assert rows[0] == {"text": "立即领取", "weight": 8.0}
        assert rows[1] == {"text": "恭喜获得", "weight": 1.0}

    def test_empty_input(self):
        assert ai_config.parse_desc("") == []
        assert ai_config.parse_desc(None) == []

    def test_invalid_weight_defaults_to_one(self):
        rows = ai_config.parse_desc('[{"text":"首页","weight":"bad"}]')
        assert rows == [{"text": "首页", "weight": 1.0}]

    def test_vlm_typo_text_key_repaired(self):
        raw = '[{"id":1,"text":"余额:1.50元","type":"文字"},' \
              '{"id":2,"text:"+0.80元","type":"文字"}]'
        rows = ai_config.parse_desc(raw)
        assert [row["text"] for row in rows] == ["余额:1.50元", "+0.80元"]

    def test_vlm_element_array_keeps_every_text(self):
        raw = '[{"id":1,"text":"提现","type":"按钮"},' \
              '{"id":2,"text":"点击参与","type":"按钮"}]'
        rows = ai_config.parse_desc(raw)
        assert [row["text"] for row in rows] == ["提现", "点击参与"]


class TestFormatDesc:
    def test_filters_empty_text(self):
        text = ai_config.format_desc([
            {"text": "首页", "weight": 2},
            {"text": "  ", "weight": 1},
        ])
        data = json.loads(text)
        assert data == [{"text": "首页", "weight": 2.0}]


class TestDecodeImage:
    def test_data_url(self):
        raw = b"png-bytes"
        url = "data:image/png;base64," + base64.b64encode(raw).decode()
        assert ai_config.decode_image(url) == raw

    def test_bare_base64(self):
        raw = b"abc"
        assert ai_config.decode_image(base64.b64encode(raw).decode()) == raw

    def test_invalid_value_returns_none(self):
        assert ai_config.decode_image("") is None
        assert ai_config.decode_image("not-base64!!!") is None
        assert ai_config.decode_image(None) is None


class TestSceneFiles:
    def test_save_and_load_roundtrip(self, monkeypatch, tmp_path):
        patch_config_paths(monkeypatch, tmp_path)
        scenes = [
            {"name": "a", "feature": [{"text": "首页", "weight": 1}], "image": "", "action": ""},
            {"name": "b", "feature": [{"text": "商店", "weight": 2}], "image": "", "action": "touch((1, 2))"},
        ]
        ai_config.save_scenes(scenes)
        loaded = ai_config.load_scenes()
        assert [s["name"] for s in loaded] == ["a", "b"]
        assert loaded[1]["action"] == "touch((1, 2))"

    def test_save_removes_stale_files(self, monkeypatch, tmp_path):
        patch_config_paths(monkeypatch, tmp_path)
        ai_config.save_scenes([{"name": "a", "feature": [], "image": "", "action": ""}])
        ai_config.save_scenes([{"name": "b", "feature": [], "image": "", "action": ""}])
        files = sorted(p.name for p in (tmp_path / "scenes").glob("*.json"))
        assert files == ["001.json"]

    def test_legacy_desc_string_parsed(self, monkeypatch, tmp_path):
        patch_config_paths(monkeypatch, tmp_path)
        ai_config.save_scenes([{"name": "a", "feature": [], "image": "", "action": ""}])
        path = tmp_path / "scenes" / "001.json"
        path.write_text(json.dumps({"name": "a", "desc": "立即领取*3"}), encoding="utf-8")
        loaded = ai_config.load_scenes()
        assert loaded[0]["feature"] == [{"text": "立即领取", "weight": 3.0}]

    def test_broken_scene_file_skipped(self, monkeypatch, tmp_path):
        patch_config_paths(monkeypatch, tmp_path)
        ai_config.save_scenes([{"name": "ok", "feature": [], "image": "", "action": ""}])
        (tmp_path / "scenes" / "broken.json").write_text("{bad", encoding="utf-8")
        loaded = ai_config.load_scenes()
        assert [s["name"] for s in loaded] == ["ok"]


class TestConfigLoadSave:
    def test_missing_file_returns_defaults(self, monkeypatch, tmp_path):
        patch_config_paths(monkeypatch, tmp_path)
        data = ai_config.load()
        assert data["api_url"] == "http://127.0.0.1:1234/v1/chat/completions"
        assert data["panel_visible"] is False

    def test_invalid_interval_ignored(self, monkeypatch, tmp_path):
        patch_config_paths(monkeypatch, tmp_path)
        ai_config.save(auto_loop_interval_ms=10)
        assert ai_config.load()["auto_loop_interval_ms"] == 2000

    def test_save_updates_fields(self, monkeypatch, tmp_path):
        patch_config_paths(monkeypatch, tmp_path)
        ai_config.save(model="my-model", timeout=15)
        data = ai_config.load()
        assert data["model"] == "my-model"
        assert data["timeout"] == 15
        assert data["api_token"] == ""

    def test_enable_thinking_defaults_off_and_roundtrips(self, monkeypatch, tmp_path):
        patch_config_paths(monkeypatch, tmp_path)
        assert ai_config.load()["enable_thinking"] is False
        ai_config.save(enable_thinking=True)
        assert ai_config.load()["enable_thinking"] is True

    def test_save_does_not_duplicate_scene_images(self, monkeypatch, tmp_path):
        patch_config_paths(monkeypatch, tmp_path)
        image = "data:image/png;base64," + "A" * 1000
        ai_config.save_scenes([{"name": "a", "feature": [], "image": image, "action": ""}])
        ai_config.save(model="my-model")
        raw = (tmp_path / "ai_settings.json").read_text(encoding="utf-8")
        assert "scenes" not in json.loads(raw)
        assert "AAAA" not in raw

    def test_scene_cache_invalidated_on_file_change(self, monkeypatch, tmp_path):
        patch_config_paths(monkeypatch, tmp_path)
        ai_config.save_scenes([{"name": "a", "feature": [], "image": "", "action": ""}])
        assert [s["name"] for s in ai_config.load_scenes()] == ["a"]
        (tmp_path / "scenes" / "001.json").write_text(
            json.dumps({"name": "b", "feature": []}), encoding="utf-8"
        )
        assert [s["name"] for s in ai_config.load_scenes()] == ["b"]
