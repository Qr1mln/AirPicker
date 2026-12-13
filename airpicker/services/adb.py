# -*- coding: utf-8 -*-
"""ADB 命令封装与自愈：静默执行、minicap 预部署、server 强制重启。

执行逻辑流程图：

```mermaid
flowchart TD
    A[base_cmd 构造命令前缀] --> B[读取 adb_path 与 host/port]
    B --> C[附加 -s 设备序列号]
    D[run_quietly 静默执行] --> E[CREATE_NO_WINDOW 隐藏控制台]
    F[output 执行命令取输出] --> G[解码合并输出]
    H[ensure_minicap_installed] --> I{cap_method 为 MINICAP?}
    I -- 否 --> Z[跳过]
    I -- 是 --> J[检查设备端版本]
    J --> K{版本达标?}
    K -- 是 --> Z
    K -- 否 --> L[push minicap 与 so 并 chmod]
    M[force_restart_adb] --> N{处于冷却期?}
    N -- 是 --> O[跳过重启]
    N -- 否 --> P[taskkill adb 后 start-server]
```
"""
from __future__ import annotations

import logging
import os
import re
import subprocess
import time

logger = logging.getLogger(__name__)

ADB_RESTART_COOLDOWN = 30.0
_last_adb_restart = 0.0


def run_quietly(cmd: list[str], timeout: float = 10.0) -> subprocess.CompletedProcess:
    """静默执行命令，避免 GUI 程序弹出控制台窗口。"""
    return subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        timeout=timeout,
        check=False,
    )


def base_cmd(connection: dict) -> list[str]:
    """按连接配置构造 adb 命令前缀（含 server 地址与设备序列号）。"""
    from airtest.core.android.adb import ADB

    cmd = [connection.get("adb_path") or ADB.get_adb_path()]
    host = connection.get("adb_host") or "127.0.0.1"
    try:
        port = int(connection.get("adb_port") or 5037)
    except (TypeError, ValueError):
        port = 5037
    if host not in ("localhost", "127.0.0.1"):
        cmd += ["-H", str(host)]
    if port != 5037:
        cmd += ["-P", str(port)]
    serial = connection.get("serial")
    if serial:
        cmd += ["-s", str(serial)]
    return cmd


def output(cmd: list[str], timeout: float = 10.0) -> str:
    """静默执行 adb 命令并返回合并输出，避免 GUI 程序弹出控制台窗口。"""
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            timeout=timeout,
            check=False,
        )
    except Exception:
        return ""
    return proc.stdout.decode("utf-8", errors="replace") if proc.stdout else ""


def ensure_minicap_installed(connection: dict) -> None:
    """预部署 minicap 二进制，绕过 airtest 1.4.x 的 push 兼容问题。

    airtest 的 ADB.push() 用 os.path.splitext(remote) 判断目标是否为文件，
    "/data/local/tmp/minicap" 无扩展名会被误判为目录，push 后 mv 源与目标
    相同而报 Invalid argument，导致 MINICAP 降级为 JAVACAP。这里改用原生
    adb push 正确部署，airtest 检测到文件存在且版本达标便会跳过自身安装。
    """
    if str(connection.get("cap_method", "")).upper() != "MINICAP":
        return
    try:
        from airtest.core.android.cap_methods.minicap import Minicap
        from airtest.core.android.constant import STFLIB

        base = base_cmd(connection)
        expected_version = Minicap.VERSION
    except Exception as exc:
        logger.warning(f"[警告] 无法预部署 MINICAP：{exc}")
        return

    version_text = output(
        base + ["shell", "LD_LIBRARY_PATH=/data/local/tmp /data/local/tmp/minicap -v 2>&1"]
    )
    match = re.search(r"version:(\d+)", version_text)
    if match and int(match.group(1)) >= expected_version:
        return

    abi = output(base + ["shell", "getprop ro.product.cpu.abi"]).strip()
    sdk_text = output(base + ["shell", "getprop ro.build.version.sdk"]).strip()
    pre_text = output(base + ["shell", "getprop ro.build.version.preview_sdk"]).strip()
    try:
        sdk = int(sdk_text or 0)
    except ValueError:
        sdk = 0
    if pre_text.isdigit() and int(pre_text) > 0:
        sdk += 1

    binfile = "minicap" if sdk >= 16 else "minicap-nopie"
    local_bin = os.path.join(STFLIB, abi, binfile)
    pattern = os.path.join(STFLIB, "minicap-shared", "aosp", "libs", "android-%s", abi, "minicap.so")
    local_so = pattern % sdk
    if not os.path.isfile(local_so):
        release = output(base + ["shell", "getprop ro.build.version.release"]).strip()
        local_so = pattern % release

    if not os.path.isfile(local_bin) or not os.path.isfile(local_so):
        logger.warning(
            f"[警告] 未找到匹配设备的 minicap 二进制（abi={abi}, sdk={sdk}），交给 airtest 处理"
        )
        return

    output(base + ["shell", "rm -rf /data/local/tmp/minicap /data/local/tmp/minicap.so"])
    for local, remote in (
        (local_bin, "/data/local/tmp/minicap"),
        (local_so, "/data/local/tmp/minicap.so"),
    ):
        detail = output(base + ["push", local, remote]).strip()
        logger.debug(f"[调试] 部署 {remote}：{detail}")
    output(base + ["shell", "chmod 755 /data/local/tmp/minicap /data/local/tmp/minicap.so"])
    logger.info("[信息] 已预部署 MINICAP 二进制（绕过 airtest push 兼容问题）")


def force_restart_adb(adb_path: str = "") -> bool:
    """强制重启 adb server；带冷却时间，避免反复点击时反复杀掉 adb.exe。"""
    global _last_adb_restart
    now = time.monotonic()
    if now - _last_adb_restart < ADB_RESTART_COOLDOWN:
        logger.info("[信息] ADB 重启处于冷却期，跳过（避免反复结束 adb.exe）")
        return False
    _last_adb_restart = now

    from airtest.core.android.adb import ADB

    # 找不到 adb.exe 时 taskkill 返回非零，属正常情况，忽略
    run_quietly(["taskkill", "/F", "/IM", "adb.exe"])
    time.sleep(0.5)
    run_quietly([adb_path or ADB.get_adb_path(), "start-server"])
    return True
