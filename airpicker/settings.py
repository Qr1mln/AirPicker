# -*- coding: utf-8 -*-
"""应用设置持久化：config/settings.json。

执行逻辑流程图：

```mermaid
flowchart TD
    A[load_settings 读取配置] --> B[read_settings 读 JSON]
    B --> C[_normalize 按统一清洗表逐字段校验]
    C --> D[返回配置字典]
    E[各 get_xxx 访问器] --> F[复用同一清洗表取值]
    H[save_xxx / save_settings] --> I[save_settings 一次读取并合并]
    I --> J[_write_settings 写回文件]
    K[connection 与 scrcpy 段] --> L[connection 合并默认值，scrcpy 逐字段校验]
```
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from .connection import DEFAULT_CONNECTION, merge_defaults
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
        "docked": False,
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


def _clean_str(value: Any, default: str = "") -> str:
    return value.strip() if isinstance(value, str) else default


def _clean_expr(value: Any, default: str) -> str:
    return _clean_str(value) or default


def _clean_bool(value: Any, default: bool) -> bool:
    return value if isinstance(value, bool) else default


def _clean_int(value: Any, default: int, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        return default
    return value


def _clean_seq_next(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _clean_name_mode(value: Any) -> str:
    return value if value in (SCREENSHOT_NAME_RANDOM, SCREENSHOT_NAME_SEQUENCE) else SCREENSHOT_NAME_RANDOM


def _clean_window_size(value: Any) -> list[int] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    width = _clean_int(value[0], 0, minimum=1)
    height = _clean_int(value[1], 0, minimum=1)
    return [width, height] if width and height else None


def _clean_toolbar(value: Any) -> dict[str, Any]:
    data = value if isinstance(value, dict) else {}
    return {
        "horizontal": _clean_bool(data.get("horizontal"), False),
        "docked": _clean_bool(data.get("docked"), False),
    }


def _clean_scrcpy(value: Any) -> dict[str, Any]:
    result = dict(DEFAULT_SCRCPY)
    if not isinstance(value, dict):
        return result
    result["enabled"] = _clean_bool(value.get("enabled"), DEFAULT_SCRCPY["enabled"])
    result["server_path"] = _clean_str(value.get("server_path"))
    result["max_size"] = _clean_int(value.get("max_size"), DEFAULT_SCRCPY["max_size"], minimum=1)
    result["video_bit_rate"] = _clean_int(
        value.get("video_bit_rate"), DEFAULT_SCRCPY["video_bit_rate"], minimum=1
    )
    return result


_CLEANERS: dict[str, Callable[[Any], Any]] = {
    "toolbar": _clean_toolbar,
    "auto_connect": lambda value: _clean_bool(value, False),
    "connection": merge_defaults,
    "scrcpy": _clean_scrcpy,
    "resource_dir": _clean_str,
    "screenshot_dir": _clean_str,
    "screenshot_name_mode": _clean_name_mode,
    "screenshot_random_expr": lambda value: _clean_expr(value, DEFAULT_RANDOM_EXPR),
    "screenshot_seq_expr": lambda value: _clean_expr(value, DEFAULT_SEQUENCE_EXPR),
    "screenshot_seq_next": _clean_seq_next,
    "project_dir": _clean_str,
    "coord_expr": lambda value: _clean_expr(value, DEFAULT_COORD_EXPR),
    "tpl_expr": lambda value: _clean_expr(value, DEFAULT_TPL_EXPR),
    "swipe_expr": lambda value: _clean_expr(value, DEFAULT_SWIPE_EXPR),
    "lock_ratio": lambda value: _clean_bool(value, True),
    "window_size": _clean_window_size,
}


def _normalize(raw: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
    """逐字段校验并合并已保存值，忽略类型错误的项。"""
    for key, clean in _CLEANERS.items():
        if key in raw:
            settings[key] = clean(raw[key])

    # 兼容旧版 screenshot_seq_format：仅在未配置新的序号表达式时生效。
    seq_expr = raw.get("screenshot_seq_expr")
    legacy = raw.get("screenshot_seq_format")
    if (
        not (isinstance(seq_expr, str) and seq_expr.strip())
        and isinstance(legacy, str)
        and legacy.strip()
        and set(legacy.strip()) == {"0"}
    ):
        settings["screenshot_seq_expr"] = f"screen_{{{legacy.strip()}}}"
    return settings


def load_settings() -> dict[str, Any]:
    """读取设置；文件缺失、损坏或字段缺失时回退默认值。"""
    return read_settings(SETTINGS_PATH, DEFAULTS, _normalize)


def get_toolbar_horizontal(settings: dict[str, Any]) -> bool:
    return _clean_toolbar(settings.get("toolbar"))["horizontal"]


def get_toolbar_docked(settings: dict[str, Any]) -> bool:
    """工具栏是否固定在设备实时画面上方。"""
    return _clean_toolbar(settings.get("toolbar"))["docked"]


def get_auto_connect(settings: dict[str, Any]) -> bool:
    """启动界面加载完成后是否自动尝试连接设备。"""
    return _clean_bool(settings.get("auto_connect"), False)


def get_connection(settings: dict[str, Any]) -> dict[str, Any]:
    """返回 Android 连接配置（已合并默认值，不含字段校验）。"""
    raw = settings.get("connection")
    return merge_defaults(raw if isinstance(raw, dict) else None)


def get_scrcpy_settings(settings: dict[str, Any]) -> dict[str, Any]:
    """返回校验后的 scrcpy 帧源配置。"""
    return _clean_scrcpy(settings.get("scrcpy"))


def get_lock_ratio(settings: dict[str, Any]) -> bool:
    return _clean_bool(settings.get("lock_ratio"), True)


def get_window_size(settings: dict[str, Any]) -> tuple[int, int] | None:
    size = _clean_window_size(settings.get("window_size"))
    return (size[0], size[1]) if size else None


def _resolve_dir(raw: Any, fallback: Path) -> Path:
    value = _clean_str(raw)
    if not value:
        return fallback
    path = Path(value).expanduser()
    return path if path.is_absolute() else ROOT / path


def get_resource_dir(settings: dict[str, Any]) -> Path:
    """模板图片的保存目录：未设置时用项目 pics，相对路径基于 ROOT 解析。"""
    return _resolve_dir(settings.get("resource_dir"), PICS_DIR)


def get_screenshot_dir(settings: dict[str, Any]) -> Path:
    """全屏截图保存目录：未设置时回退到项目 screenshots 目录。"""
    return _resolve_dir(settings.get("screenshot_dir"), SCREENSHOT_DIR)


def get_screenshot_name_mode(settings: dict[str, Any]) -> str:
    """截图命名模式：random=时间戳，sequence=序号递增。"""
    return _clean_name_mode(settings.get("screenshot_name_mode"))


def get_screenshot_random_expr(settings: dict[str, Any]) -> str:
    """随机命名表达式，留空回退默认值。"""
    return _clean_expr(settings.get("screenshot_random_expr"), DEFAULT_RANDOM_EXPR)


def get_screenshot_seq_expr(settings: dict[str, Any]) -> str:
    """序号命名表达式，留空回退默认值。"""
    return _clean_expr(settings.get("screenshot_seq_expr"), DEFAULT_SEQUENCE_EXPR)


def get_screenshot_seq_next(settings: dict[str, Any]) -> int | None:
    """下一个序号；None 表示尚未设置，按截图目录推断。"""
    return _clean_seq_next(settings.get("screenshot_seq_next"))


def get_project_dir(settings: dict[str, Any]) -> Path:
    """模板相对路径的基准目录：未设置时回退到 AirPicker 自带的 scripts 目录。"""
    return _resolve_dir(settings.get("project_dir"), SCRIPTS_DIR)


def get_coord_expr(settings: dict[str, Any]) -> str:
    """坐标回写表达式：{x} {y} 为变量占位符，留空回退默认值。"""
    return _clean_expr(settings.get("coord_expr"), DEFAULT_COORD_EXPR)


def get_tpl_expr(settings: dict[str, Any]) -> str:
    """模板回写表达式：{path} 相对路径、{name} 文件名，{rx}/{ry} record_pos，{rw}/{rh} 分辨率。"""
    return _clean_expr(settings.get("tpl_expr"), DEFAULT_TPL_EXPR)


def get_swipe_expr(settings: dict[str, Any]) -> str:
    """滑动回写表达式：{x1}/{y1} 起点、{x2}/{y2} 终点。"""
    return _clean_expr(settings.get("swipe_expr"), DEFAULT_SWIPE_EXPR)


def _write_settings(settings: dict[str, Any]) -> None:
    write_settings(SETTINGS_PATH, settings)


def save_settings(mapping: dict[str, Any]) -> None:
    """批量校验并保存设置：一次读取、一次写盘。"""
    settings = load_settings()
    for key, value in mapping.items():
        clean = _CLEANERS.get(key)
        if key == "toolbar" and isinstance(value, dict):
            current = settings.get("toolbar")
            value = {**(current if isinstance(current, dict) else {}), **value}
        settings[key] = clean(value) if clean is not None else value
    _write_settings(settings)


def _update(mapping: dict[str, Any]) -> None:
    """兼容旧调用：合并更新项并落盘。"""
    save_settings(mapping)


def save_toolbar_horizontal(horizontal: bool) -> None:
    save_settings({"toolbar": {"horizontal": horizontal}})


def save_toolbar_docked(docked: bool) -> None:
    save_settings({"toolbar": {"docked": docked}})


def save_auto_connect(enabled: bool) -> None:
    save_settings({"auto_connect": enabled})


def save_connection(data: dict[str, Any]) -> None:
    save_settings({"connection": data})


def save_resource_dir(path: str) -> None:
    save_settings({"resource_dir": path})


def save_screenshot_dir(path: str) -> None:
    save_settings({"screenshot_dir": path})


def save_screenshot_name_mode(mode: str) -> None:
    save_settings({"screenshot_name_mode": mode})


def save_screenshot_random_expr(expr: str) -> None:
    save_settings({"screenshot_random_expr": expr})


def save_screenshot_seq_expr(expr: str) -> None:
    save_settings({"screenshot_seq_expr": expr})


def save_screenshot_seq_next(value: int | None) -> None:
    save_settings({"screenshot_seq_next": value})


def save_project_dir(path: str) -> None:
    save_settings({"project_dir": path})


def save_coord_expr(expr: str) -> None:
    save_settings({"coord_expr": expr})


def save_tpl_expr(expr: str) -> None:
    save_settings({"tpl_expr": expr})


def save_swipe_expr(expr: str) -> None:
    save_settings({"swipe_expr": expr})


def save_lock_ratio(keep: bool) -> None:
    save_settings({"lock_ratio": keep})


def save_window_size(width: int, height: int) -> None:
    save_settings({"window_size": [width, height]})
