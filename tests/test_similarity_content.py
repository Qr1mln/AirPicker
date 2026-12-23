# -*- coding: utf-8 -*-
"""文本内容相似度匹配：text 特征软化计入，结构特征仍精确匹配。"""
from airpicker.core.similarity import (
    DEFAULT_CONTENT_THRESHOLD, compare, extract_features, rank_scenes, text_similarity,
)


def _tree(text: str) -> dict:
    return {
        "name": "<Root>",
        "children": [{
            "name": "btn",
            "payload": {
                "name": "btn",
                "type": "android.widget.Button",
                "resourceId": "com.demo:id/btn",
                "text": text,
                "touchable": True,
            },
            "children": [],
        }],
    }


def test_text_similarity_normalizes_numbers_and_whitespace():
    assert text_similarity("立即领取", "立即领取") == 1.0
    assert text_similarity("领取 12 个奖励", "领取 34 个奖励") == 1.0
    assert text_similarity("立即领取", "关闭广告") < 0.3


def test_extract_features_uses_text_prefix():
    feats = extract_features(_tree("立即领取 12 个"))
    assert "text:立即领取#个" in feats


def test_compare_fuzzy_text_boosts_score():
    lib = {"id:btn", "type:Button", "text:立即领取奖励"}
    similar = {"id:btn", "type:Button", "text:立即领取奖赏"}
    different = {"id:btn", "type:Button", "text:关闭广告"}
    detail = compare(similar, lib)
    assert detail["score"] > compare(different, lib)["score"]
    assert 0 < detail["score"] < 1
    assert len(detail["fuzzy_matched"]) == 1
    assert detail["fuzzy_matched"][0]["similarity"] >= DEFAULT_CONTENT_THRESHOLD
    assert "text:立即领取奖赏" not in detail["only_current"]
    assert "text:立即领取奖励" not in detail["only_library"]


def test_compare_respects_content_threshold():
    lib = {"id:btn", "text:立即领取奖励"}
    cur = {"id:btn", "text:立即领取奖赏"}
    assert compare(cur, lib, content_threshold=0.9)["fuzzy_matched"] == []
    assert compare(cur, lib, content_threshold=0.9)["score"] == 1 / 3
    assert compare(cur, lib, content_threshold=0.75)["score"] > 0.5


def test_structural_features_stay_exact():
    detail = compare({"id:btn_ok"}, {"id:btn_cancel"})
    assert detail["score"] == 0.0
    assert detail["fuzzy_matched"] == []


def test_fuzzy_text_pairs_are_one_to_one():
    lib = {"text:立即领取奖励"}
    cur = {"text:立即领取奖赏", "text:立即领取奖厉"}
    detail = compare(cur, lib)
    assert len(detail["fuzzy_matched"]) == 1
    assert detail["score"] < 1.0


def test_rank_scenes_passes_content_threshold():
    scenes = [{"name": "奖励弹窗", "features": {"id:btn", "text:立即领取奖励"}}]
    cur = {"id:btn", "text:立即领取奖赏"}
    strict = rank_scenes(cur, scenes, content_threshold=0.95)[0][1]
    loose = rank_scenes(cur, scenes, content_threshold=0.75)[0][1]
    assert loose > strict
