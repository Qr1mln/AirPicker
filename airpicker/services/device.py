# -*- coding: utf-8 -*-
"""Android 设备连接门面：URI 构造、connect/disconnect 与失败诊断。

执行逻辑流程图：

```mermaid
flowchart TD
    A[connect 连接设备] --> B[读取连接与 scrcpy 配置]
    B --> C{scrcpy 启用?}
    C -- 是 --> D[用 JAVACAP 构造 URI 仅用 airtest 触控]
    C -- 否 --> E[配置 MINICAP 并预部署]
    D --> F[connect_device 建立连接]
    E --> F
    F -- 失败 --> G[强制重启 adb 后重试]
    G --> H{仍失败?}
    H -- 是 --> I[抛异常由UI诊断]
    H -- 否 --> J[得到 device]
    F -- 成功 --> J
    J --> K[启动 ScrcpyStream 挂到 frame_source]
    K -- 失败 --> L[回退 airtest 截图]
    K -- 成功 --> M[scrcpy 视频流就绪]
    N[disconnect] --> O[关闭帧源并释放设备]
```
"""
from __future__ import annotations

import logging

from .. import settings as app_settings
from ..connection import build_uri as build_android_uri
from ..constants import MAX_W, MINICAP_QUALITY, SCRCPY_SERVER, SCRCPY_VERSION
from . import adb

logger = logging.getLogger(__name__)


def build_uri() -> str:
    """按 config/settings.json 中的 Android 连接配置构造 Airtest URI。"""
    return build_android_uri(app_settings.get_connection(app_settings.load_settings()))


def device_screen_wh(device) -> tuple[int, int] | None:
    try:
        info = device.adb.get_display_info()
        w, h = int(info["width"]), int(info["height"])
        if int(info.get("rotation", 0)) % 180:
            w, h = h, w
        return w, h
    except Exception:
        return None


def diagnose_failure(detail: str, connection: dict | None = None) -> list[str]:
    """根据失败原因给出针对性排查提示，避免一律误导到 MINICAP。"""
    text = str(detail).lower()
    cfg = connection or {}
    tips: list[str] = []

    port = cfg.get("adb_port")
    if port not in (None, 5037):
        tips.append(
            f"ADB server 端口当前为 {port}，通常是 5037；"
            "若目标是网络模拟器，请先把地址填在设备序列号（如 127.0.0.1:5555）"
        )

    if any(key in text for key in (
        "devices not found", "device not ready", "offline", "unauthorized", "adb",
    )):
        tips.append("运行 adb devices 确认设备状态为 device（不是 offline / unauthorized）")
        tips.append("确认模拟器已启动完成，或手机 USB 调试已授权")

    if any(key in text for key in ("minicap", "cap_method", "install", "push", "screen")):
        tips.append("MINICAP 不可用时，在设置「设备连接」页把截图方式改为 JAVACAP")

    if not tips:
        tips.append("可在设置「设备连接」页调整参数后重试")
    return tips


def connect():
    """连接设备：画面优先走 scrcpy 视频流，触控仍走 airtest；失败回退 MINICAP。"""
    from airtest.core.api import connect_device

    cur = app_settings.load_settings()
    connection = app_settings.get_connection(cur)
    scrcpy_cfg = app_settings.get_scrcpy_settings(cur)
    use_scrcpy = bool(scrcpy_cfg.get("enabled", True))

    if use_scrcpy:
        # 画面由 scrcpy 提供，airtest 只负责触控/截图兜底，无需启动 MINICAP
        uri = build_android_uri({**connection, "cap_method": "JAVACAP"})
    else:
        from airtest.core.android.cap_methods.minicap import Minicap

        quality_flag = f"-Q {MINICAP_QUALITY}"
        if quality_flag not in Minicap.CMD:
            Minicap.CMD = f"{Minicap.CMD} {quality_flag}"
        uri = build_android_uri(connection)
        adb.ensure_minicap_installed(connection)

    logger.info(f"连接 URI：{uri}")
    if connection.get("adb_port") != 5037:
        logger.warning(
            f"ADB server 端口为 {connection.get('adb_port')}，默认应为 5037；"
            "5555 通常是模拟器调试端口，应填在设备序列号中"
        )
    try:
        device = connect_device(uri)
    except Exception as first_exc:
        logger.warning(f"首次连接失败：{first_exc}")
        if "device not ready" in str(first_exc).lower():
            logger.info("[信息] 设备尚未就绪，重启 ADB 无效，请确认模拟器/设备已启动完成")
            raise
        logger.info("[信息] 正在强制结束 adb.exe 并重新连接...")
        try:
            restarted = adb.force_restart_adb(connection.get("adb_path", ""))
        except Exception as restart_exc:
            logger.warning(f"重启 adb 失败：{restart_exc}")
            raise first_exc
        if not restarted:
            raise
        try:
            device = connect_device(uri)
        except Exception:
            logger.info("[错误] 重启 adb 后仍连接失败")
            raise
        logger.info("[信息] 强制重启 adb 后连接成功")

    if use_scrcpy:
        try:
            from .scrcpy_stream import ScrcpyStream

            stream = ScrcpyStream(
                connection,
                scrcpy_cfg.get("server_path") or SCRCPY_SERVER,
                max_size=scrcpy_cfg.get("max_size") or MAX_W,
                video_bit_rate=scrcpy_cfg.get("video_bit_rate") or 4_000_000,
            )
            stream.start()
            device.frame_source = stream
            logger.info(f"设备连接成功（scrcpy {SCRCPY_VERSION} 视频流 + MINITOUCH 触控）")
        except Exception as exc:
            logger.warning(f"[警告] scrcpy 视频流启动失败，已回退 airtest 截图：{exc}")
    return device


def disconnect(device) -> None:
    """释放 scrcpy 帧源与 airtest 资源，并从全局设备列表移除。"""
    if device is None:
        return
    stream = getattr(device, "frame_source", None)
    if stream is not None:
        try:
            stream.close()
        except Exception as exc:
            logger.warning(f"释放 scrcpy 视频流失败：{exc}")
        try:
            del device.frame_source
        except Exception:
            pass
    try:
        device.disconnect()
    except Exception as exc:
        logger.warning(f"释放设备资源失败：{exc}")
    try:
        from airtest.core.helper import G

        G.DEVICE_LIST[:] = [item for item in G.DEVICE_LIST if item is not device]
        # 直接读底层属性，避免空列表时 G.DEVICE 的 getter 抛 NoDeviceError
        if G.__dict__.get("_DEVICE") is device:
            G.DEVICE = G.DEVICE_LIST[-1] if G.DEVICE_LIST else None
    except Exception as exc:
        logger.warning(f"清理设备列表失败：{exc}")
