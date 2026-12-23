# -*- coding: utf-8 -*-
"""场景模块独立配置：读写 config/scene_settings.json 与 config/scenes/NNN/。

每个场景自包含在一个编号目录内：

    config/scenes/001/scene.json   名称、特征描述、独立阈值 threshold（可选）等元数据
    config/scenes/001/image.png    预览图（可选）
    config/scenes/001/dump.json    Poco 控件树基准（可选）
    config/scenes/001/action.py    动作代码（可选）

内存中的场景字典保持 {name, feature, image, tree, action, threshold, _file} 结构：
image 由 image.png 转成 data URL，tree 由 dump.json 载入，action 由 action.py 载入；
threshold 为 None 表示跟随 scene_settings.json 的默认阈值。


执行逻辑流程图：

```mermaid
flowchart TD
    A[load 读取场景设置] --> B[_normalize 校验字段]
    B --> C[load_scenes 遍历 scenes/NNN 目录]
    C --> D[读 scene.json 元数据]
    D --> E[读 image.png 转 data URL]
    E --> F[读 dump.json 载入控件树]
    F --> G[读 action.py 载入动作代码]
    H[save_scenes 写回] --> I[按编号建场景目录]
    I --> J[拆写 scene.json / image.png / dump.json / action.py]
    J --> K[清理多余旧目录与旧单文件]
```
"""
from __future__ import annotations

import base64
import json
import re
import shutil
from pathlib import Path
from typing import Any

from ..core.constants import CONFIG_DIR
from ..core.settings_store import read_settings, write_settings

CONFIG_PATH = CONFIG_DIR / "scene_settings.json"
SCENE_DIR = CONFIG_DIR / "scenes"
SCENE_IMAGE_DIR = SCENE_DIR  # 兼容旧引用；图片现位于各场景目录内
SCENE_META_NAME = "scene.json"
SCENE_IMAGE_NAME = "image.png"
SCENE_DUMP_NAME = "dump.json"
SCENE_ACTION_NAME = "action.py"

_SCENES_CACHE: list[dict] | None = None
_SCENES_SIGNATURE: tuple | None = None

LOG_FIELDS: list[tuple[str, str, str]] = [
    ("tree", "控件树", "dump 节点数、采集基准树等信息"),
    ("match", "场景匹配", "匹配到的场景名、相似度与耗时"),
    ("action", "动作执行", "设备下发 / 响应 / 执行完成等信息"),
    ("system", "状态提示", "流程进度、失败原因、自动循环等提示"),
]
LOG_FIELD_KEYS = [key for key, _label, _hint in LOG_FIELDS]

DOCK_VISIBLE_KEYS = ("scene_config_visible", "scene_log_visible")

DEFAULTS: dict[str, Any] = {
    "panel_visible": False,
    "scene_config_visible": False,
    "scene_log_visible": False,
    "log_fields": {"tree": True, "match": True, "action": True, "system": True},
    "match_execute_action": False,
    "auto_loop": False,
    "auto_loop_interval_ms": 2000,
    "similarity_threshold": 0.6,
    "content_similarity_threshold": 0.75,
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
    for key in DOCK_VISIBLE_KEYS:
        value = raw.get(key)
        if isinstance(value, bool):
            config[key] = value
        elif isinstance(visible, bool):
            config[key] = visible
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
    content_threshold = raw.get("content_similarity_threshold")
    if (
        isinstance(content_threshold, (int, float)) and not isinstance(content_threshold, bool)
        and 0 < content_threshold <= 1
    ):
        config["content_similarity_threshold"] = float(content_threshold)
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


def _bytes_to_data_url(raw: bytes, mime: str = "image/png") -> str:
    prefix = mime.split("/")[-1].lower() or "png"
    return f"data:image/{prefix};base64,{base64.b64encode(raw).decode('ascii')}"


def image_to_data_url(path: str | Path, mime: str = "image/png") -> str:
    """把图片文件读成 data URL 文本。"""
    return _bytes_to_data_url(Path(path).read_bytes(), mime)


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


def _image_bytes(value: str) -> bytes | None:
    """把内存 image 字段还原为字节：优先 data URL，兼容文件路径。"""
    raw = decode_image(value)
    if raw is not None:
        return raw
    if not isinstance(value, str) or not value.strip():
        return None
    candidate = Path(value.strip())
    for path in (candidate, SCENE_DIR / candidate):
        try:
            if path.is_file():
                return path.read_bytes()
        except OSError:
            continue
    return None


def _scene_dirs() -> list[Path]:
    """返回包含 scene.json 的场景目录，按目录名排序。"""
    if not SCENE_DIR.exists():
        return []
    return sorted(
        (p for p in SCENE_DIR.iterdir() if p.is_dir() and (p / SCENE_META_NAME).is_file()),
        key=lambda p: p.name,
    )


def _legacy_scene_files() -> list[Path]:
    """旧版单文件场景（config/scenes/NNN.json），只在读取时兼容。"""
    if not SCENE_DIR.exists():
        return []
    return sorted(p for p in SCENE_DIR.glob("*.json") if p.is_file())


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
    parts: list[tuple] = []
    for directory in _scene_dirs():
        parts.append((directory.name, directory.stat().st_mtime_ns, -1))
        for path in sorted(directory.iterdir()):
            if path.is_file():
                st = path.stat()
                parts.append((path.name, st.st_mtime_ns, st.st_size))
    for path in _legacy_scene_files():
        st = path.stat()
        parts.append((path.name, st.st_mtime_ns, st.st_size))
    return (str(SCENE_DIR), tuple(parts))


def _load_tree(directory: Path) -> dict | None:
    path = directory / SCENE_DUMP_NAME
    if not path.is_file():
        return None
    try:
        tree = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return tree if isinstance(tree, dict) else None


def _load_action(directory: Path) -> str:
    path = directory / SCENE_ACTION_NAME
    if not path.is_file():
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return ""


def _load_image(directory: Path) -> str:
    path = directory / SCENE_IMAGE_NAME
    if not path.is_file():
        return ""
    try:
        return _bytes_to_data_url(path.read_bytes())
    except Exception:
        return ""


def _scene_from_dict(item: dict, file_id: str) -> dict | None:
    """把一份场景数据规整成内存结构，供新目录与旧单文件共用。"""
    name = item.get("name")
    if not isinstance(name, str):
        return None
    feature = item.get("feature", [])
    if isinstance(feature, str):
        feature = parse_desc(feature)
    if not isinstance(feature, list):
        feature = []
    tree = item.get("tree")
    action = item.get("action", "")
    image = item.get("image", "")
    raw_threshold = item.get("threshold")
    threshold = (
        float(raw_threshold)
        if isinstance(raw_threshold, (int, float)) and not isinstance(raw_threshold, bool)
        and 0 < raw_threshold <= 1
        else None
    )
    return {
        "name": name,
        "feature": feature,
        "image": image if isinstance(image, str) else "",
        "tree": tree if isinstance(tree, dict) else None,
        "action": action if isinstance(action, str) else "",
        "threshold": threshold,
        "_file": file_id,
    }


def next_scene_name() -> str:
    """生成新增场景的默认名称：广告场景N（N 递增，避开已存在的编号）。"""
    pattern = re.compile(r"^广告场景(\d+)$")
    numbers = []
    for scene in load_scenes():
        match = pattern.match(scene.get("name", ""))
        if match:
            numbers.append(int(match.group(1)))
    return f"广告场景{max(numbers, default=0) + 1}"


def load_scenes() -> list[dict]:
    """读取场景列表：{name, feature, image, tree, action, _file}。

    image 来自 image.png（data URL），tree 来自 dump.json，action 来自 action.py。
    旧版单文件场景仍可读取，下次保存时自动迁移为目录结构。
    """
    global _SCENES_CACHE, _SCENES_SIGNATURE
    sig = _signature()
    if _SCENES_CACHE is not None and _SCENES_SIGNATURE == sig:
        return _SCENES_CACHE
    scenes: list[dict] = []
    for directory in _scene_dirs():
        try:
            item = json.loads((directory / SCENE_META_NAME).read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(item, dict):
            continue
        data = _scene_from_dict(item, directory.name)
        if data is None:
            continue
        data["image"] = _load_image(directory)
        data["tree"] = _load_tree(directory)
        data["action"] = _load_action(directory)
        scenes.append(data)
    for path in _legacy_scene_files():
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(item, dict):
            continue
        data = _scene_from_dict(item, path.name)
        if data is not None:
            scenes.append(data)
    _SCENES_CACHE = scenes
    _SCENES_SIGNATURE = sig
    return scenes


def _sync_file(path: Path, content: str | bytes | None) -> None:
    """按内容同步单个文件：有内容写入，无内容删除。"""
    if content is None or content == "" or content == b"":
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        if not path.is_file() or path.read_bytes() != content:
            path.write_bytes(content)
    else:
        if not path.is_file() or path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")


def save_scenes(scenes: list[dict]) -> None:
    """按 001/ 002/ ... 编号写入场景目录，清理多余旧目录与旧单文件。"""
    global _SCENES_CACHE, _SCENES_SIGNATURE
    SCENE_DIR.mkdir(parents=True, exist_ok=True)
    old_dirs = {p.name for p in _scene_dirs()}
    old_files = {p.name for p in _legacy_scene_files()}
    new_dirs: set[str] = set()
    for index, scene in enumerate(scenes, 1):
        dirname = f"{index:03d}"
        new_dirs.add(dirname)
        directory = SCENE_DIR / dirname
        directory.mkdir(parents=True, exist_ok=True)
        meta = {
            "name": scene.get("name", ""),
            "feature": scene.get("feature", []),
        }
        raw_threshold = scene.get("threshold")
        if isinstance(raw_threshold, (int, float)) and not isinstance(raw_threshold, bool) \
                and 0 < raw_threshold <= 1:
            meta["threshold"] = float(raw_threshold)
        _sync_file(
            directory / SCENE_META_NAME,
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        )
        _sync_file(directory / SCENE_IMAGE_NAME, _image_bytes(scene.get("image", "")))
        tree = scene.get("tree")
        _sync_file(
            directory / SCENE_DUMP_NAME,
            json.dumps(tree, ensure_ascii=False, indent=2) + "\n" if isinstance(tree, dict) else None,
        )
        action = scene.get("action", "")
        _sync_file(directory / SCENE_ACTION_NAME, action if isinstance(action, str) else "")
    for dirname in old_dirs - new_dirs:
        shutil.rmtree(SCENE_DIR / dirname, ignore_errors=True)
    for filename in old_files:
        (SCENE_DIR / filename).unlink(missing_ok=True)
    _SCENES_CACHE = None
    _SCENES_SIGNATURE = None


def save(**updates: Any) -> None:
    cfg = load()
    cfg.update(updates)
    cfg.pop("scenes", None)
    write_settings(CONFIG_PATH, cfg)
