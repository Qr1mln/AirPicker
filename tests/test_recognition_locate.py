# -*- coding: utf-8 -*-
"""ai.recognition / ai.locate 纯函数测试：结果规整与坐标解析。"""
import airpicker.ai.recognition as recognition
from airpicker.ai.locate import parse_point


class TestNormalizeAnalysis:
    def test_empty_array_marked_blank(self):
        result = recognition.normalize_analysis("[]")
        assert "空白屏幕" in result

    def test_code_fence_empty_array_marked_blank(self):
        result = recognition.normalize_analysis("```json\n[]\n```")
        assert "空白屏幕" in result

    def test_normal_array_kept(self):
        text = '[{"id":0,"text":"首页","type":"按钮"}]'
        assert recognition.normalize_analysis(text) == text

    def test_plain_text_kept(self):
        assert recognition.normalize_analysis("普通描述") == "普通描述"


class TestParsePoint:
    def test_json_dict(self):
        assert parse_point('{"x": 120, "y": 340}', (1080, 1920)) == (120, 340)

    def test_json_list(self):
        assert parse_point("[15, 25]", (100, 200)) == (15, 25)

    def test_code_fence_json(self):
        assert parse_point('```\n{"x": 5, "y": 6}\n```', (100, 200)) == (5, 6)

    def test_regex_fallback(self):
        text = '目标位于 {"x": 12, "y": 34} 附近'
        assert parse_point(text, (100, 200)) == (12, 34)

    def test_bare_numbers_fallback(self):
        assert parse_point("坐标大约是 50, 60 的位置", (100, 200)) == (50, 60)

    def test_clamped_to_frame(self):
        assert parse_point('{"x": 9999, "y": -5}', (100, 200)) == (99, 0)

    def test_rounded(self):
        assert parse_point('{"x": 10.6, "y": 20.4}', (100, 200)) == (11, 20)
