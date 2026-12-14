# -*- coding: utf-8 -*-
"""场景独立阈值：默认值回退与按排名命中判定。"""
from airpicker.core.similarity import effective_threshold, match_from_ranked, scene_thresholds
from airpicker.scene import config


def test_effective_threshold_falls_back_to_default():
    assert effective_threshold({"name": "A"}, 0.6) == 0.6
    assert effective_threshold({"name": "A", "threshold": None}, 0.6) == 0.6
    assert effective_threshold({"name": "A", "threshold": "0.9"}, 0.6) == 0.6
    assert effective_threshold({"name": "A", "threshold": 1.2}, 0.6) == 0.6
    assert effective_threshold({"name": "A", "threshold": True}, 0.6) == 0.6


def test_effective_threshold_uses_scene_value():
    assert effective_threshold({"name": "A", "threshold": 0.9}, 0.6) == 0.9
    assert effective_threshold({"name": "A", "threshold": 1}, 0.6) == 1.0


def test_scene_thresholds_map():
    scenes = [
        {"name": "A", "threshold": 0.9},
        {"name": "B", "threshold": None},
    ]
    assert scene_thresholds(scenes, 0.7) == {"A": 0.9, "B": 0.7}


def test_match_skips_scene_failing_its_own_threshold():
    ranked = [
        ("A", 0.85, {"score": 0.85}),
        ("B", 0.80, {"score": 0.80}),
    ]
    thresholds = scene_thresholds(
        [{"name": "A", "threshold": 0.9}, {"name": "B"}], 0.6
    )
    hit = match_from_ranked(ranked, thresholds, 0.6)
    assert hit is not None
    assert hit[0] == "B"
    assert hit[2]["threshold"] == 0.6


def test_match_returns_none_when_all_below_own_threshold():
    ranked = [("A", 0.85, {"score": 0.85})]
    thresholds = scene_thresholds([{"name": "A", "threshold": 0.9}], 0.6)
    assert match_from_ranked(ranked, thresholds, 0.6) is None


def test_match_honours_stricter_scene_threshold():
    ranked = [
        ("A", 0.85, {"score": 0.85}),
        ("B", 0.80, {"score": 0.80}),
    ]
    thresholds = scene_thresholds(
        [{"name": "A", "threshold": 0.9}, {"name": "B", "threshold": 0.75}], 0.6
    )
    hit = match_from_ranked(ranked, thresholds, 0.6)
    assert hit is not None
    assert hit[0] == "B"
    assert hit[2]["threshold"] == 0.75


def test_scene_meta_roundtrip_threshold():
    scene = config._scene_from_dict({"name": "A", "threshold": 0.92}, "001")
    assert scene["threshold"] == 0.92
    scene = config._scene_from_dict({"name": "A", "threshold": 2.0}, "001")
    assert scene["threshold"] is None
