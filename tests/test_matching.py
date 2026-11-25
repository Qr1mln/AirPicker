# -*- coding: utf-8 -*-
"""ai.matching 测试：识别结果解析、权重打分与匹配仲裁。"""
import airpicker.ai.matching as matching


class TestParseElements:
    def test_json_list(self):
        text = '[{"id":0,"text":" 首页 "},{"id":1,"text":"购物车"}]'
        assert matching._parse_elements(text) == ["首页", "购物车"]

    def test_code_fence_json(self):
        text = '```json\n[{"text":"首页"}]\n```'
        assert matching._parse_elements(text) == ["首页"]

    def test_non_json_fallback(self):
        assert matching._parse_elements("普通 文本") == ["普通文本"]

    def test_empty_json_falls_back(self):
        assert matching._parse_elements("[]") == ["[]"]


class TestSceneWeightScore:
    def test_weighted_hit(self):
        feature = [{"text": "立即领取", "weight": 8}]
        assert matching._scene_weight_score(["恭喜获得 立即领取"], feature) == 8.0

    def test_short_text_never_matches(self):
        feature = [{"text": "首", "weight": 5}]
        assert matching._scene_weight_score(["首页"], feature) == 0.0

    def test_legacy_string_feature(self):
        assert matching._scene_weight_score(["首页"], "首页*2") == 2.0

    def test_miss(self):
        assert matching._scene_weight_score(["商店"], [{"text": "首页", "weight": 1}]) == 0.0


SCENES = [
    {"name": "reward", "feature": [{"text": "立即领取", "weight": 8}]},
    {"name": "shop", "feature": [{"text": "购物车", "weight": 1}]},
]


def patch_chat(monkeypatch, answer: str):
    monkeypatch.setattr(matching, "chat", lambda *args, **kwargs: answer)


class TestMatchScene:
    def test_exact_model_choice_wins(self, monkeypatch):
        patch_chat(monkeypatch, "reward")
        elements = matching._parse_elements('[{"text":"立即领取"}]')
        monkeypatch.setattr(
            matching, "_parse_elements", lambda _a: elements
        )
        assert matching.match_scene("x", SCENES, "u", "m") == "reward"

    def test_model_choice_without_evidence_overridden(self, monkeypatch):
        patch_chat(monkeypatch, "shop")
        elements = matching._parse_elements('[{"text":"立即领取"}]')
        monkeypatch.setattr(matching, "_parse_elements", lambda _a: elements)
        assert matching.match_scene("x", SCENES, "u", "m") == "reward"

    def test_higher_weight_overrides_model_choice(self, monkeypatch):
        patch_chat(monkeypatch, "shop")
        elements = matching._parse_elements('[{"text":"立即领取"},{"text":"购物车"}]')
        monkeypatch.setattr(matching, "_parse_elements", lambda _a: elements)
        assert matching.match_scene("x", SCENES, "u", "m") == "reward"

    def test_none_answer_no_hit(self, monkeypatch):
        patch_chat(monkeypatch, "none")
        monkeypatch.setattr(matching, "_parse_elements", lambda _a: ["空白屏幕"])
        assert matching.match_scene("x", SCENES, "u", "m") == ""

    def test_case_insensitive_name_match(self, monkeypatch):
        scenes = [{"name": "Reward", "feature": [{"text": "立即领取", "weight": 1}]}]
        patch_chat(monkeypatch, "reward")
        elements = matching._parse_elements('[{"text":"立即领取"}]')
        monkeypatch.setattr(matching, "_parse_elements", lambda _a: elements)
        assert matching.match_scene("x", scenes, "u", "m") == "Reward"
