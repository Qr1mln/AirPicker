# -*- coding: utf-8 -*-
"""控件树相似度（Jaccard）：从控件树提取特征并评分。

特征来源兼容两种格式：
- Poco dump()：节点含 name / payload / children，真实属性在 payload 里。
- UIDump JSON：节点含 class / id / text / children。

噪声过滤：
- 只取 touchable=true 或有 id / text 的节点（丢弃空容器）。
- 文本数字归一化（\\d+ → #），消除倒计时 / 计数抖动。
- 忽略 pos / size（动画会变）。

阈值：场景可自带 threshold 覆盖默认阈值，未配置或非法时回退到默认值；
match_from_ranked 按分数降序取第一个达到自身阈值的场景。


执行逻辑流程图：

```mermaid
flowchart TD
    A[加载场景库 load_library] --> B[遍历场景 JSON]
    B --> C[_signature 生成特征签名]
    C --> D[提取控件特征 extract_features]
    D --> E[normalize_text 归一化文本]
    E --> F[目标控件树与场景逐一 compare]
    F --> G[jaccard 计算集合相似度]
    G --> H[按关键 UI 特征加权得分]
    H --> I[rank_scenes 按分数降序排名]
    I --> I2[match_scene 取最高分并判断阈值]
    I2 -- 达标 --> K[命中场景]
    I2 -- 未达标 --> L[仍保留 Top5 供日志展示]
```
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable

from .poco_tree import node_info as _parse_node

_NUM_RE = re.compile(r"\d+")


def normalize_text(text: str) -> str:
    """文本归一化：去空白、数字泛化为 #。"""
    return _NUM_RE.sub("#", re.sub(r"\s+", "", str(text or "")))


def _node_info(node: dict[str, Any]) -> tuple[str, str, str, str, bool, list]:
    """把 Poco / UIDump 节点统一成 (name, type, text, id, touchable, children)。"""
    info = _parse_node(node)
    return info.name, info.type, info.text, info.rid, info.touchable, info.children


def extract_features(tree: dict[str, Any] | None, with_path: bool = True) -> set[str]:
    """从一棵 dump 树提取特征集合。

    with_path=True 时额外生成「根→自身」的路径签名，保留层级信息。
    """
    features: set[str] = set()
    if not isinstance(tree, dict):
        return features

    def walk(node: dict[str, Any], path: str) -> None:
        name, typ, text, rid, touchable, children = _node_info(node)
        children = children if isinstance(children, list) else []

        is_root = name == "<Root>"
        if not is_root and (touchable or rid or text):
            seg = (rid.split("/")[-1] if rid else
                   (name.split("/")[-1] if name else typ.split(".")[-1]))
            new_path = f"{path}/{seg}" if path else seg
            if rid:
                features.add(f"id:{rid}")
            if typ:
                features.add(f"type:{typ}")
            if text:
                features.add(f"text:{normalize_text(text)}")
            if with_path and seg:
                features.add(f"path:{new_path}")
        else:
            new_path = path
        for child in children:
            if isinstance(child, dict):
                walk(child, new_path)

    walk(tree, "")
    return features


def jaccard(a: Iterable[str] | set[str], b: Iterable[str] | set[str]) -> float:
    """Jaccard 相似度 = |A∩B| / |A∪B|，范围 0~1。"""
    sa = set(a)
    sb = set(b)
    if not sa and not sb:
        return 1.0
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def compare(
    current: Iterable[str] | set[str],
    library: Iterable[str] | set[str],
) -> dict[str, Any]:
    """返回分数与差异特征，便于高亮"变了什么"。"""
    ca, lb = set(current), set(library)
    union = ca | lb
    return {
        "score": len(ca & lb) / len(union) if union else 1.0,
        "matched": sorted(ca & lb),
        "only_current": sorted(ca - lb),
        "only_library": sorted(lb - ca),
    }


def effective_threshold(scene: dict[str, Any], default_threshold: float) -> float:
    """场景独立阈值；未配置或非法时回退到默认阈值。"""
    value = scene.get("threshold") if isinstance(scene, dict) else None
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 < value <= 1:
        return float(value)
    return float(default_threshold)


def scene_thresholds(
    scenes: list[dict[str, Any]], default_threshold: float,
) -> dict[str, float]:
    """构建「场景名 → 有效阈值」映射，供排名与日志共用。"""
    return {
        str(scene.get("name") or ""): effective_threshold(scene, default_threshold)
        for scene in scenes
        if isinstance(scene, dict)
    }


def match_from_ranked(
    ranked: list[tuple[str, float, dict[str, Any]]],
    thresholds: dict[str, float],
    default_threshold: float,
) -> tuple[str, float, dict[str, Any]] | None:
    """按分数降序取第一个达到自身阈值的场景（未配置则用默认阈值）。"""
    for name, score, detail in ranked:
        threshold = thresholds.get(name, float(default_threshold))
        if score >= threshold:
            result = dict(detail)
            result["threshold"] = threshold
            return name, score, result
    return None


def match_scene(
    current: dict[str, Any] | Iterable[str] | set[str],
    scenes: list[dict[str, Any]],
    threshold: float = 0.6,
    with_path: bool = True,
) -> tuple[str, float, dict[str, Any]] | None:
    """用当前控件树与场景基准树比对，返回最佳 (name, score, detail)。

    scenes 每项：{"name": 名称, "tree": 基准控件树} 或 {"name": 名称, "features": 特征集合}。
    全部低于 threshold 时返回 None。
    """
    if isinstance(current, dict):
        cur_feats = extract_features(current, with_path=with_path)
    else:
        cur_feats = set(current)
    best: tuple[str, float, dict[str, Any]] | None = None
    for item in scenes:
        feats = item.get("features")
        if feats is None:
            feats = extract_features(item.get("tree"), with_path=with_path)
        if not feats:
            continue
        detail = compare(cur_feats, feats)
        score = detail["score"]
        if best is None or score > best[1]:
            best = (str(item.get("name") or ""), score, detail)
    if best is None or best[1] < threshold:
        return None
    return best


def rank_scenes(
    current: dict[str, Any] | Iterable[str] | set[str],
    scenes: list[dict[str, Any]],
    top_k: int = 5,
    with_path: bool = True,
) -> list[tuple[str, float, dict[str, Any]]]:
    """按相似度降序返回前 top_k 个场景（忽略无特征的场景）。

    与阈值无关：无论是否达到匹配度都返回排名，供日志展示 Top5。
    """
    if isinstance(current, dict):
        cur_feats = extract_features(current, with_path=with_path)
    else:
        cur_feats = set(current)
    results: list[tuple[str, float, dict[str, Any]]] = []
    for item in scenes:
        feats = item.get("features")
        if feats is None:
            feats = extract_features(item.get("tree") or item.get("dump"), with_path=with_path)
        if not feats:
            continue
        detail = compare(cur_feats, feats)
        name = str(item.get("name") or item.get("id") or "")
        results.append((name, detail["score"], detail))
    results.sort(key=lambda x: x[1], reverse=True)
    return results[:top_k]


def find_most_similar(
    current: dict[str, Any] | Iterable[str] | set[str],
    library: list[dict[str, Any]],
    top_k: int = 5,
    with_path: bool = True,
) -> list[tuple[str, float, dict[str, Any]]]:
    """在大库中找与当前树最相似的若干份，按分数降序。"""
    return rank_scenes(current, library, top_k=top_k, with_path=with_path)


def load_library(path: str | Path) -> list[dict[str, Any]]:
    """加载 dump 库：目录里每个 *.json 是一份 dump。"""
    p = Path(path)
    items: list[dict[str, Any]] = []
    if p.is_dir():
        for f in sorted(p.glob("*.json")):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            items.append({"name": f.stem, "tree": data})
    elif p.is_file():
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, list):
            for i, entry in enumerate(data):
                if isinstance(entry, dict) and ("tree" in entry or "features" in entry):
                    items.append(entry)
                else:
                    items.append({"name": f"#{i}", "tree": entry})
        else:
            items.append({"name": p.stem, "tree": data})
    return items
