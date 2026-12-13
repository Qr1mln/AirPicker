# -*- coding: utf-8 -*-
"""应用设置持久化：config/settings.json。

执行逻辑流程图：

```mermaid
flowchart TD
    A[load_settings 读取配置] --> B[read_settings 读 JSON]
    B --> C[_normalize 逐字段校验合并默认]
    C --> D[返回配置字典]
    E[各 get_xxx 访问器] --> F[从字典读取具体字段]
    F --> G[类型转换与兜底]
    H[各 save_xxx 修改器] --> I[_update 更新内存字典]
    I --> J[_write_settings 原子写回文件]
    K[connection 与 scrcpy 段] --> L[由 normalize_connection 单独校验]
```
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .connection import DEFAULT_CONNECTION
from .connection import normalize as normalize_connection
from .constants import CONFIG_DIR, PICS_DIR, ROOT, SCREENSHOT_DIR, SCRIPTS_DIR
from .core.settings_store import read_settings, write_settings
from .screenshot_naming import (
    DEFAULT_RANDOM_EXPR,
    DEFAULT_SEQUENCE_EXPR,
    SCREENSHOT_NAME_RANDOM,
    SCREENSHOT_NAME_SEQUENCE,
)

SETTINGS_PATH = CONFIG_DIR / "settings.json"

DEFAULT_SCRCPY: dict[str, Any] = {
    "enabled": True,
    "server_path": "",
    "max_size": 1280,
    "video_bit_rate": 4_000_000,
}

DEFAULT_COORD_EXPR = "({x}, {y})"
DEFAULT_TPL_EXPR = 'Template(r"{path}", record_pos=({rx}, {ry}), resolution=({rw}, {rh}))'
DEFAULT_SWIPE_EXPR = "swipe(({x1}, {y1}), ({x2}, {y2}))"

DEFAULTS: dict[str, Any] = {
    "toolbar": {
        "horizontal": False,
    },
    "auto_connect": False,
    "connection": dict(DEFAULT_CONNECTION),
    "scrcpy": dict(DEFAULT_SCRCPY),
    "resource_dir": "",
    "screenshot_dir": "",
    "screenshot_name_mode": SCREENSHOT_NAME_RANDOM,
    "screenshot_random_expr": DEFAULT_RANDOM_EXPR,
    "screenshot_seq_expr": DEFAULT_SEQUENCE_EXPR,
    "screenshot_seq_next": None,
    "project_dir": "",
    "coord_expr": DEFAULT_COORD_EXPR,
    "tpl_expr": DEFAULT_TPL_EXPR,
    "swipe_expr": DEFAULT_SWIPE_EXPR,
    "lock_ratio": True,
    "window_size": None,
}


def _normalize(raw: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
    """逐字段校验并合并已保存值，忽略类型错误的项。"""
    saved = raw.get("toolbar")
    if isinstance(saved, dict) and isinstance(saved.get("horizontal"), bool):
        settings["toolbar"]["horizontal"] = saved["horizontal"]
    auto_connect = raw.get("auto_connect")
    if isinstance(auto_connect, bool):
        settings["auto_connect"] = auto_connect
    settings["connection"] = normalize_connection(raw.get("connection"))
    resource_dir = raw.get("resource_dir")
    if isinstance(resource_dir, str):
        settings["resource_dir"] = resource_dir.strip()
    screenshot_dir = raw.get("screenshot_dir")
    if isinstance(screenshot_dir, str):
        settings["screenshot_dir"] = screenshot_dir.strip()
    name_mode = raw.get("screenshot_name_mode")
    if name_mode in (SCREENSHOT_NAME_RANDOM, SCREENSHOT_NAME_SEQUENCE):
        settings["screenshot_name_mode"] = name_mode
    random_expr = raw.get("screenshot_random_expr")
    if isinstance(random_expr, str) and random_expr.strip():
        settings["screenshot_random_expr"] = random_expr.strip()
    seq_expr = raw.get("screenshot_seq_expr")
    if isinstance(seq_expr, str) and seq_expr.strip():
        settings["screenshot_seq_expr"] = seq_expr.strip()
    else:
        legacy = raw.get("screenshot_seq_format")
        if isinstance(legacy, str) and legacy.strip() and set(legacy.strip()) == {"0"}:
            settings["screenshot_seq_expr"] = f"screen_{{{legacy.strip()}}}"
    seq_next = raw.get("screenshot_seq_next")
    if isinstance(seq_next, int) and not isinstance(seq_next, bool) and seq_next >= 0:
        settings["screenshot_seq_next"] = seq_next
    project_dir = raw.get("project_dir")
    if isinstance(project_dir, str):
        settings["project_dir"] = project_dir.strip()
    coord_expr = raw.get("coord_expr")
    if isinstance(coord_expr, str):
        settings["coord_expr"] = coord_expr.strip()
    tpl_expr = raw.get("tpl_expr")
    if isinstance(tpl_expr, str):
        settings["tpl_expr"] = tpl_expr.strip()
    swipe_expr = raw.get("swipe_expr")
    if isinstance(swipe_expr, str):
        settings["swipe_expr"] = swipe_expr.strip()
    lock_ratio = raw.get("lock_ratio")
    if isinstance(lock_ratio, bool):
        settings["lock_ratio"] = lock_ratio
    window_size = raw.get("window_size")
    if (
        isinstance(window_size, list)
        and len(window_size) == 2
        and all(isinstance(v, int) and v > 0 for v in window_size)
    ):
        settings["window_size"] = window_size

    raw_scrcpy = raw.get("scrcpy")
    if isinstance(raw_scrcpy, dict):
        enabled = raw_scrcpy.get("enabled")
        if isinstance(enabled, bool):
            settings["scrcpy"]["enabled"] = enabled
        server_path = raw_scrcpy.get("server_path")
        if isinstance(server_path, str):
            settings["scrcpy"]["server_path"] = server_path.strip()
        for key in ("max_size", "video_bit_rate"):
            value = raw_scrcpy.get(key)
            if isinstance(value, int) and not isinstance(value, bool) and value > 0:
                settings["scrcpy"][key] = value
    return settings


def load_settings() -> dict[str, Any]:
    """读取设置；文件缺失、损坏或字段缺失时回退默认值。"""
    return read_settings(SETTINGS_PATH, DEFAULTS, _normalize)


def get_toolbar_horizontal(settings: dict[str, Any]) -> bool:
    return bool(settings.get("toolbar", {}).get("horizontal", False))


def get_auto_connect(settings: dict[str, Any]) -> bool:
    """启动界面加载完成后是否自动尝试连接设备。"""
    return bool(settings.get("auto_connect", False))


def get_connection(settings: dict[str, Any]) -> dict[str, Any]:
    """返回 Android 连接配置；合法性由配置读写边界（normalize）保证。"""
    cfg = settings.get("connection")
    return dict(cfg) if isinstance(cfg, dict) else dict(DEFAULT_CONNECTION)


def get_scrcpy_settings(settings: dict[str, Any]) -> dict[str, Any]:
    """返回校验后的 scrcpy 帧源配置。"""
    raw = settings.get("scrcpy")
    if not isinstance(raw, dict):
        return dict(DEFAULT_SCRCPY)
    return {
        "enabled": bool(raw.get("enabled", DEFAULT_SCRCPY["enabled"])),
        "server_path": str(raw.get("server_path") or ""),
        "max_size": int(raw.get("max_size") or DEFAULT_SCRCPY["max_size"]),
        "video_bit_rate": int(raw.get("video_bit_rate") or DEFAULT_SCRCPY["video_bit_rate"]),
    }


def get_lock_ratio(settings: dict[str, Any]) -> bool:
    return bool(settings.get("lock_ratio", True))


def get_window_size(settings: dict[str, Any]) -> tuple[int, int] | None:
    size = settings.get("window_size")
    if isinstance(size, list) and len(size) == 2:
        return (int(size[0]), int(size[1]))
    return None


def get_resource_dir(settings: dict[str, Any]) -> Path:
    """模板图片的保存目录：未设置时用项目 pics，相对路径基于 ROOT 解析。"""
    raw = settings.get("resource_dir", "")
    if isinstance(raw, str) and raw.strip():
        path = Path(raw.strip()).expanduser()
        return path if path.is_absolute() else (ROOT / path)
    return PICS_DIR


def get_screenshot_dir(settings: dict[str, Any]) -> Path:
    """全屏截图保存目录：未设置时回退到项目 screenshots 目录。"""
    raw = settings.get("screenshot_dir", "")
    if isinstance(raw, str) and raw.strip():
        path = Path(raw.strip()).expanduser()
        return path if path.is_absolute() else (ROOT / path)
    return SCREENSHOT_DIR


def get_screenshot_name_mode(settings: dict[str, Any]) -> str:
    """截图命名模式：random=时间戳，sequence=序号递增。"""
    mode = settings.get("screenshot_name_mode", SCREENSHOT_NAME_RANDOM)
    return mode if mode in (SCREENSHOT_NAME_RANDOM, SCREENSHOT_NAME_SEQUENCE) else SCREENSHOT_NAME_RANDOM


def get_screenshot_random_expr(settings: dict[str, Any]) -> str:
    """随机命名表达式，留空回退默认值。"""
    raw = settings.get("screenshot_random_expr", "")
    return raw if isinstance(raw, str) and raw.strip() else DEFAULT_RANDOM_EXPR


def get_screenshot_seq_expr(settings: dict[str, Any]) -> str:
    """序号命名表达式，留空回退默认值。"""
    raw = settings.get("screenshot_seq_expr", "")
    return raw if isinstance(raw, str) and raw.strip() else DEFAULT_SEQUENCE_EXPR


def get_screenshot_seq_next(settings: dict[str, Any]) -> int | None:
    """下一个序号；None 表示尚未设置，按截图目录推断。"""
    value = settings.get("screenshot_seq_next")
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


def get_project_dir(settings: dict[str, Any]) -> Path:
    """模板相对路径的基准目录：未设置时回退到 AirPicker 自带的 scripts 目录。"""
    raw = settings.get("project_dir", "")
    if isinstance(raw, str) and raw.strip():
        path = Path(raw.strip()).expanduser()
        return path if path.is_absolute() else (ROOT / path)
    return SCRIPTS_DIR


def get_coord_expr(settings: dict[str, Any]) -> str:
    """坐标回写表达式：{x} {y} 为变量占位符，留空回退默认值。"""
    raw = settings.get("coord_expr", "")
    return raw if isinstance(raw, str) and raw.strip() else DEFAULT_COORD_EXPR


def get_tpl_expr(settings: dict[str, Any]) -> str:
    """模板回写表达式：{path} 相对路径、{name} 文件名，{rx}/{ry} record_pos，{rw}/{rh} 分辨率。"""
    raw = settings.get("tpl_expr", "")
    return raw if isinstance(raw, str) and raw.strip() else DEFAULT_TPL_EXPR


def get_swipe_expr(settings: dict[str, Any]) -> str:
    """滑动回写表达式：{x1}/{y1} 起点、{x2}/{y2} 终点。"""
    raw = settings.get("swipe_expr", "")
    return raw if isinstance(raw, str) and raw.strip() else DEFAULT_SWIPE_EXPR


def _write_settings(settings: dict[str, Any]) -> None:
    write_settings(SETTINGS_PATH, settings)


def _update(mapping: dict[str, Any]) -> None:
    """读取最新设置、合并更新项并落盘，供 save_xxx 系列函数复用。"""
    settings = load_settings()
    settings.update(mapping)
    _write_settings(settings)


def save_toolbar_horizontal(horizontal: bool) -> None:
    toolbar = load_settings().get("toolbar", {})
    _update({"toolbar": {**toolbar, "horizontal": bool(horizontal)}})


def save_auto_connect(enabled: bool) -> None:
    _update({"auto_connect": bool(enabled)})


def save_connection(data: dict[str, Any]) -> None:
    _update({"connection": normalize_connection(data)})


def save_resource_dir(path: str) -> None:
    _update({"resource_dir": (path or "").strip()})


def save_screenshot_dir(path: str) -> None:
    _update({"screenshot_dir": (path or "").strip()})


def save_screenshot_name_mode(mode: str) -> None:
    _update({"screenshot_name_mode": (
        mode if mode in (SCREENSHOT_NAME_RANDOM, SCREENSHOT_NAME_SEQUENCE)
        else SCREENSHOT_NAME_RANDOM
    )})


def save_screenshot_random_expr(expr: str) -> None:
    _update({"screenshot_random_expr": (expr or "").strip() or DEFAULT_RANDOM_EXPR})


def save_screenshot_seq_expr(expr: str) -> None:
    _update({"screenshot_seq_expr": (expr or "").strip() or DEFAULT_SEQUENCE_EXPR})


def save_screenshot_seq_next(value: int | None) -> None:
    _update({"screenshot_seq_next": (
        int(value) if isinstance(value, int) and not isinstance(value, bool) and value >= 0
        else None
    )})


def save_project_dir(path: str) -> None:
    _update({"project_dir": (path or "").strip()})


def save_coord_expr(expr: str) -> None:
    _update({"coord_expr": (expr or "").strip() or DEFAULT_COORD_EXPR})


def save_tpl_expr(expr: str) -> None:
    _update({"tpl_expr": (expr or "").strip() or DEFAULT_TPL_EXPR})


def save_swipe_expr(expr: str) -> None:
    _update({"swipe_expr": (expr or "").strip() or DEFAULT_SWIPE_EXPR})


def save_lock_ratio(keep: bool) -> None:
    _update({"lock_ratio": bool(keep)})


def save_window_size(width: int, height: int) -> None:
    _update({"window_size": [int(width), int(height)]})
