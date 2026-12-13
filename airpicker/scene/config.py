# -*- coding: utf-8 -*-
"""场景模块独立配置：读写 config/scene_settings.json 与 config/scenes/*.json。

场景以 Poco 控件树作为匹配基准（字段 tree），不再使用截图 / 文本关键词特征。


执行逻辑流程图：

```mermaid
flowchart TD
    A[load 读取场景设置] --> B[_normalize 校验字段]
    B --> C[load_scenes 遍历 scenes 目录]
    C --> D[读取每个场景 JSON]
    D --> E[decode_image 还原缩略图]
    E --> F[parse_desc 解析场景描述]
    F --> G[_signature 生成特征签名]
    H[save 保存场景] --> I[save_scenes 批量写回]
    I --> J[image_to_data_url 图片转内嵌URL]
    J --> K[原子写入场景文件]
```
"""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

from ..constants import CONFIG_DIR
from ..core.settings_store import read_settings, write_settings

CONFIG_PATH = CONFIG_DIR / "scene_settings.json"
SCENE_DIR = CONFIG_DIR / "scenes"
SCENE_IMAGE_DIR = SCENE_DIR

_SCENES_CACHE: list[dict] | None = None
_SCENES_SIGNATURE: tuple | None = None

LOG_FIELDS: list[tuple[str, str, str]] = [
    ("tree", "控件树", "dump 节点数、采集基准树等信息"),
    ("match", "场景匹配", "匹配到的场景名、相似度与耗时"),
    ("action", "动作执行", "设备下发 / 响应 / 执行完成等信息"),
    ("system", "状态提示", "流程进度、失败原因、自动循环等提示"),
]
LOG_FIELD_KEYS = [key for key, _label, _hint in LOG_FIELDS]

DEFAULTS: dict[str, Any] = {
    "panel_visible": False,
    "log_fields": {"tree": True, "match": True, "action": True, "system": True},
    "match_execute_action": False,
    "auto_loop": False,
    "auto_loop_interval_ms": 2000,
    "similarity_threshold": 0.6,
    "with_path": True,
    "dump_max_depth": 40,
    "scene_columns": [140, 420],
    "splitter_sizes": [420, 260],
    "window_geometry": None,
    "window_state": "",
}


def _normalize(raw: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """校验并合并场景设置；scenes 列表由独立文件另行加载。"""
    visible = raw.get("panel_visible")
    if isinstance(visible, bool):
        config["panel_visible"] = visible
    raw_fields = raw.get("log_fields")
    if isinstance(raw_fields, dict):
        for key in LOG_FIELD_KEYS:
            if isinstance(raw_fields.get(key), bool):
                config["log_fields"][key] = raw_fields[key]
    for key in ("match_execute_action", "auto_loop", "with_path"):
        value = raw.get(key)
        if isinstance(value, bool):
            config[key] = value
    interval = raw.get("auto_loop_interval_ms")
    if isinstance(interval, int) and not isinstance(interval, bool) and 200 <= interval <= 60000:
        config["auto_loop_interval_ms"] = interval
    threshold = raw.get("similarity_threshold")
    if isinstance(threshold, (int, float)) and not isinstance(threshold, bool) and 0 < threshold <= 1:
        config["similarity_threshold"] = float(threshold)
    depth = raw.get("dump_max_depth")
    if isinstance(depth, int) and not isinstance(depth, bool) and 1 <= depth <= 200:
        config["dump_max_depth"] = depth
    raw_columns = raw.get("scene_columns")
    if (
        isinstance(raw_columns, list) and len(raw_columns) >= 2
        and all(isinstance(v, int) and not isinstance(v, bool) and v >= 40 for v in raw_columns[:2])
    ):
        config["scene_columns"] = [int(raw_columns[0]), int(raw_columns[1])]
    raw_splitter = raw.get("splitter_sizes")
    if (
        isinstance(raw_splitter, list) and len(raw_splitter) >= 2
        and all(isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in raw_splitter[:2])
    ):
        config["splitter_sizes"] = [int(raw_splitter[0]), int(raw_splitter[1])]
    geometry = raw.get("window_geometry")
    if isinstance(geometry, list) and len(geometry) == 4 and all(isinstance(v, int) for v in geometry):
        config["window_geometry"] = [int(v) for v in geometry]
    state = raw.get("window_state")
    if isinstance(state, str):
        config["window_state"] = state.strip()
    return config


def load() -> dict[str, Any]:
    config = read_settings(CONFIG_PATH, DEFAULTS, _normalize)
    config["scenes"] = load_scenes()
    return config


def image_to_data_url(path: str | Path, mime: str = "image/png") -> str:
    """把图片文件读成 data URL 文本，直接存进场景 JSON。"""
    raw = Path(path).read_bytes()
    prefix = mime.split("/")[-1].lower() or "png"
    return f"data:image/{prefix};base64,{base64.b64encode(raw).decode('ascii')}"


def decode_image(value: str) -> bytes | None:
    """从 data URL 或裸 base64 解出图片字节；非图片值返回 None。"""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.startswith("data:image/"):
        _head, _sep, payload = text.partition(",")
        if not payload:
            return None
        text = payload
    try:
        return base64.b64decode(text, validate=True)
    except Exception:
        return None


def parse_desc(desc: str) -> list[dict]:
    """兼容解析 feature：JSON 数组文本或旧「词*权重」格式。"""
    if not isinstance(desc, str) or not desc.strip():
        return []
    cleaned = desc.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned).strip()
    try:
        data = json.loads(cleaned)
    except (ValueError, TypeError):
        data = None
    if isinstance(data, list):
        rows = []
        for item in data:
            if isinstance(item, dict) and isinstance(item.get("text"), str) and item["text"].strip():
                rows.append({"text": item["text"].strip(), "weight": item.get("weight", 1)})
        if rows:
            return rows
    rows = []
    for line in cleaned.splitlines():
        part = line.strip()
        if not part:
            continue
        weight = 1.0
        m = re.search(r"\*(\d+(?:\.\d+)?)\s*$", part)
        if m:
            weight = float(m.group(1))
            part = part[:m.start()].rstrip()
        if part:
            rows.append({"text": part, "weight": weight})
    return rows


def _signature() -> tuple:
    return (
        str(SCENE_DIR),
        tuple((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in _scene_files()),
    )


def _scene_files() -> list[Path]:
    if not SCENE_DIR.exists():
        return []
    return sorted(p for p in SCENE_DIR.glob("*.json") if p.is_file())


def load_scenes() -> list[dict]:
    """读取场景列表：{name, feature, image, tree, action, _file}。

    feature / image 仅为列表展示用（关键词描述 + 预览图）；
    tree 为 Poco dump 控件树基准（dict），未采集时为 None。
    """
    global _SCENES_CACHE, _SCENES_SIGNATURE
    sig = _signature()
    if _SCENES_CACHE is not None and _SCENES_SIGNATURE == sig:
        return _SCENES_CACHE
    scenes: list[dict] = []
    for path in _scene_files():
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        if not isinstance(name, str):
            continue
        feature = item.get("feature", [])
        if isinstance(feature, str):
            feature = parse_desc(feature)
        if not isinstance(feature, list):
            feature = []
        tree = item.get("tree")
        action = item.get("action", "")
        image = item.get("image", "")
        scenes.append({
            "name": name,
            "feature": feature,
            "image": image if isinstance(image, str) else "",
            "tree": tree if isinstance(tree, dict) else None,
            "action": action if isinstance(action, str) else "",
            "_file": path.name,
        })
    _SCENES_CACHE = scenes
    _SCENES_SIGNATURE = sig
    return scenes


def save_scenes(scenes: list[dict]) -> None:
    """按 001.json... 编号写入场景，删除多余旧文件。"""
    global _SCENES_CACHE, _SCENES_SIGNATURE
    SCENE_DIR.mkdir(parents=True, exist_ok=True)
    old_files = {p.name for p in _scene_files()}
    new_files: set[str] = set()
    for index, scene in enumerate(scenes, 1):
        filename = f"{index:03d}.json"
        new_files.add(filename)
        payload = {
            "name": scene.get("name", ""),
            "feature": scene.get("feature", []),
            "image": scene.get("image", ""),
            "tree": scene.get("tree"),
            "action": scene.get("action", ""),
        }
        (SCENE_DIR / filename).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    for filename in old_files - new_files:
        (SCENE_DIR / filename).unlink(missing_ok=True)
    _SCENES_CACHE = None
    _SCENES_SIGNATURE = None


def save(**updates: Any) -> None:
    cfg = load()
    cfg.update(updates)
    cfg.pop("scenes", None)
    write_settings(CONFIG_PATH, cfg)
