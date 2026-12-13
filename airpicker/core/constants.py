# -*- coding: utf-8 -*-
"""AirPicker 全局配置常量（连接参数见 config/settings.json 的 connection 段）。

执行逻辑流程图：

```mermaid
flowchart TD
    A[导入 constants] --> B[计算 ROOT 项目根路径]
    B --> C[设备常量 MINICAP_QUALITY]
    B --> D[显示常量 FPS 与帧间隔]
    B --> E[模板与交互模式常量]
    B --> F[目录常量 CONFIG/ASSETS/LIBRARY]
    F --> G[APP_ICON 与 SCRCPY_SERVER 路径]
    C --> H[供各模块 import 只读使用]
    D --> H
    E --> H
    G --> H
```
"""
from pathlib import Path

# -------------------------------- 设备 --------------------------------
MINICAP_QUALITY = 100

# -------------------------------- 显示 --------------------------------
MAX_W = 1280
MAX_H = 1200
DISPLAY_SHARPEN = True
FPS = 30
FRAME_INTERVAL_MS = max(1, int(1000 / max(1, FPS)))
CAPTURE_MAX_FAILURES = 3   # 连续抓帧失败达到该次数后暂停预览，避免刷屏
CAPTURE_RETRY_MS = 2000    # 暂停后自动重试设备画面的间隔

# -------------------------------- 模板 --------------------------------
COPY_MODE = "template"  # "touch" -> touch(Template(...))；"template" -> Template(...)
MIN_SELECT = 4

# -------------------------------- 交互模式 --------------------------------
MODE_GESTURE = "gesture"        # 默认：鼠标模拟设备触控 / 滑动
MODE_SELECT = "select"          # 框选模板
MODE_PICK_COORD = "pick_coord"  # 获取坐标（此时触控 / 滑动失效）
MODE_SWIPE = "swipe"            # 滑动命令：拖拽生成 swipe 代码（此时触控 / 滑动失效）

TAP_SLOP = 6          # 鼠标位移小于该像素视为点击，否则视为滑动
SWIPE_DURATION = 0.3  # 模拟滑动持续时间（秒）

ROOT = Path(__file__).resolve().parent.parent.parent  # core/ 下两层回到项目根
CONFIG_DIR = ROOT / "config"      # 配置文件目录（settings.json / scene_settings.json）
ASSETS_DIR = ROOT / "assets"      # 应用资源目录（图标等）
LIBRARY_DIR = ROOT / "library"    # 第三方二进制依赖目录（scrcpy-server 等）
APP_ICON = ASSETS_DIR / "app.ico"
SCRCPY_SERVER = LIBRARY_DIR / "scrcpy-server-v5.0.1"
SCRCPY_VERSION = "5.0.1"
PICS_DIR = ROOT / "pics"
SCRIPTS_DIR = ROOT / "scripts"
SCREENSHOT_DIR = ROOT / "screenshots"
