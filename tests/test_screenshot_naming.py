# -*- coding: utf-8 -*-
"""screenshot_naming 模块测试：命名表达式渲染、序号扫描与预览。"""
from datetime import datetime
from pathlib import Path

from airpicker.core import screenshot_naming as sn


class TestRenderName:
    NOW = datetime(2026, 1, 2, 3, 4, 5, 678000)

    def test_random_default_expr(self):
        name = sn.render_name("screen_{datetime}_{ms}", now=self.NOW)
        assert name == "screen_20260102_030405_678.png"

    def test_zero_padded_sequence(self):
        assert sn.render_name("screen_{0000}", 42) == "screen_0042.png"

    def test_seq_without_padding(self):
        assert sn.render_name("s{seq}", 7) == "s7.png"

    def test_invalid_chars_replaced(self):
        name = sn.render_name("a/b\\c:d*e", now=self.NOW)
        assert "/" not in name and "\\" not in name and ":" not in name

    def test_random_mode_ignores_number(self):
        name = sn.render_name("screen_{date}", None, now=self.NOW)
        assert name == "screen_20260102.png"

    def test_sequence_mode_appends_missing_number(self):
        name = sn.render_name("screen", 5)
        assert name == "screen_5.png"

    def test_empty_expr_falls_back(self):
        name = sn.render_name("", now=self.NOW)
        assert name == "screen_20260102_030405_678.png"

    def test_unknown_token_kept(self):
        name = sn.render_name("x_{nope}", now=self.NOW)
        assert name == "x_{nope}.png"


class TestSequencePattern:
    def test_matches_rendered_name(self):
        expr = "screen_{0000}"
        pattern = sn.sequence_pattern(expr)
        match = pattern.match("screen_0012.png")
        assert match and match.group(1) == "0012"

    def test_rejects_unrelated_names(self):
        assert sn.sequence_pattern("screen_{0000}").match("other.png") is None


class TestSequenceScan:
    def test_empty_dir_returns_zero(self, tmp_path: Path):
        assert sn.next_sequence_number(tmp_path, "screen_{0000}") == 0

    def test_missing_dir_returns_zero(self, tmp_path: Path):
        assert sn.next_sequence_number(tmp_path / "nope", "screen_{0000}") == 0

    def test_returns_next_after_highest(self, tmp_path: Path):
        for name in ("screen_0003.png", "screen_0007.png", "unrelated.png"):
            (tmp_path / name).write_bytes(b"")
        assert sn.next_sequence_number(tmp_path, "screen_{0000}") == 8

    def test_resolve_skips_existing(self, tmp_path: Path):
        (tmp_path / "screen_0000.png").write_bytes(b"")
        number = sn.resolve_sequence_number(tmp_path, "screen_{0000}", start=0)
        assert number == 1


class TestPreviewName:
    def test_random_mode_renders_current_time(self):
        name = sn.preview_name("screen_{date}", sn.SCREENSHOT_NAME_RANDOM, Path("."))
        assert name.startswith("screen_")

    def test_sequence_mode_uses_given_number(self, tmp_path: Path):
        name = sn.preview_name(
            "screen_{0000}", sn.SCREENSHOT_NAME_SEQUENCE, tmp_path, next_number=3
        )
        assert name == "screen_0003.png"
