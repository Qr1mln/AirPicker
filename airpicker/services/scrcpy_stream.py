# -*- coding: utf-8 -*-
"""scrcpy 5.0.1 视频流客户端：adb forward + H.264 解码，对外提供 snapshot()。

协议要点（scrcpy 5.0.1，forward 模式、audio=false、control=false）：
- adb push server -> /data/local/tmp/scrcpy-server-airpicker.jar
- adb forward tcp:<port> localabstract:scrcpy_<scid:08x>
- app_process 启动 Server，第一参数为版本号 "5.0.1"
- video socket 握手：1 字节 dummy(0x00) + 64 字节设备名 + 4 字节 codec_id("h264")
- 之后循环：12 字节包头 + payload；首字节 MSB=1 为 session packet（无 payload），
  其余为 frame packet（u64 pts_and_flags + u32 packet_size + Annex-B H.264）


执行逻辑流程图：

```mermaid
flowchart TD
    A[ScrcpyStream.start] --> B[_push_server 推送 server 到设备]
    B --> C[_forward 建立 adb 端口转发]
    C --> D[_launch_server 启动 app_process]
    D --> E[_connect_video 连接 video socket]
    E --> F[读 dummy 字节与设备名]
    F --> G[读 codec_id 确认为 h264]
    G --> H[启动 _decode_loop 解码线程]
    H --> I[读12字节包头 超时容错继续等]
    I --> J{首字节高位为1?}
    J -- 是 session --> K[重置解码器 读宽高]
    J -- 否 frame --> L[读 payload 送 PyAV 解码]
    L --> M[得到 BGR 帧更新 _latest]
    M --> I
    I -- 连接中断 --> U[_reconnect 重建server/forward/socket 最多3次]
    U -- 成功 --> I
    U -- 失败 --> V[线程退出 snapshot 报错 上层回退 MINICAP]
    N[snapshot] --> N0{解码线程存活?}
    N0 -- 否 --> V
    N0 -- 是 --> O{首帧已到?}
    O -- 否 --> P[等待最多2秒]
    O -- 是 --> Q[返回帧副本]
    R[close] --> S[停线程 结束server 清forward]
```
"""
from __future__ import annotations

import logging
import random
import socket
import struct
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import av
import numpy as np

from . import adb

logger = logging.getLogger(__name__)

SCRCPY_VERSION = "5.0.1"
REMOTE_SERVER = "/data/local/tmp/scrcpy-server-airpicker.jar"
CODEC_H264 = 0x68323634  # ASCII "h264"


class ScrcpyStreamError(Exception):
    """scrcpy 视频流启动、握手或解码失败。"""


class ScrcpyStream:
    """持续解码 scrcpy 视频流，snapshot() 返回最新一帧 BGR ndarray。

    与 airtest 的 device.snapshot() 同签名，可无缝替换 CaptureWorker 的帧源。
    触控仍走 airtest，因此只开 video socket，不启用 control 通道。
    """

    def __init__(
        self,
        connection: dict,
        server_path: Path | str,
        max_size: int = 1280,
        video_bit_rate: int = 4_000_000,
    ) -> None:
        self._connection = connection
        self._server_path = Path(server_path)
        self._max_size = max(1, int(max_size))
        self._bit_rate = max(1, int(video_bit_rate))
        # server 用 Integer.parseInt(value, 16) 解析 scid，socket 名 = scrcpy_<传入的十六进制字符串>
        self._scid = f"{random.getrandbits(31):08x}"
        # 用系统临时端口，避免固定端口落入 TIME_WAIT 导致 adb forward 绑定失败
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind(("127.0.0.1", 0))
            self._port = probe.getsockname()[1]
        self._base = adb.base_cmd(connection)

        self._sock: socket.socket | None = None
        self._proc: subprocess.Popen | None = None
        self._log_path = Path(tempfile.gettempdir()) / f"scrcpy-airpicker-{self._scid}.log"
        self._log_file = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._latest: np.ndarray | None = None
        self._lock = threading.Lock()
        self._device_name = ""

    @property
    def device_name(self) -> str:
        return self._device_name

    def start(self) -> None:
        """同步启动：部署 server、建转发、握手成功后返回，解码在后台线程进行。"""
        if not self._server_path.is_file():
            raise ScrcpyStreamError(f"scrcpy-server 不存在：{self._server_path}")
        self._push_server()
        self._forward()
        self._launch_server()
        self._connect_video()
        self._thread = threading.Thread(
            target=self._decode_loop, daemon=True, name="scrcpy-decode"
        )
        self._thread.start()
        logger.info(f"[scrcpy] 视频流已启动（{self._device_name or '设备'}）")

    def snapshot(self) -> np.ndarray:
        """返回最新一帧的副本；首帧未到时短暂等待，避免启动瞬间误报截图异常。

        解码线程已退出时直接报错，让上层回退到 MINICAP，而不是一直返回旧帧
        导致画面静默冻结（看到的是旧界面，点击坐标对不上当前界面）。
        """
        if self._thread is not None and not self._thread.is_alive():
            raise ScrcpyStreamError("scrcpy 解码线程已停止")
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline and not self._stop.is_set():
            with self._lock:
                frame = self._latest
            if frame is not None:
                return frame.copy()
            time.sleep(0.02)
        raise ScrcpyStreamError("scrcpy 尚未收到视频帧")

    def close(self) -> None:
        """停止解码线程、结束设备端 server 并清理 adb forward。"""
        self._stop.set()
        self._close_connection()
        if self._thread is not None:
            self._thread.join(timeout=2)
        adb.run_quietly(self._base + ["shell", f"rm -f {REMOTE_SERVER}"])
        logger.info("[scrcpy] 视频流已停止")

    def _close_connection(self) -> None:
        """关闭当前 socket / server 进程 / 日志句柄 / forward，供重连复用。"""
        sock = self._sock
        self._sock = None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass
        proc = self._proc
        self._proc = None
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
        if self._log_file is not None:
            try:
                self._log_file.close()
            except OSError:
                pass
            self._log_file = None
        adb.run_quietly(self._base + ["forward", "--remove", f"tcp:{self._port}"])

    # ---------- 启动阶段 ----------

    def _push_server(self) -> None:
        detail = adb.output(
            self._base + ["push", str(self._server_path), REMOTE_SERVER], timeout=30
        )
        lowered = detail.lower()
        if "error" in lowered or "failed" in lowered:
            raise ScrcpyStreamError(f"推送 scrcpy-server 失败：{detail.strip()}")

    def _forward(self) -> None:
        local = f"localabstract:scrcpy_{self._scid}"
        adb.run_quietly(self._base + ["forward", "--remove", f"tcp:{self._port}"])
        detail = adb.output(self._base + ["forward", f"tcp:{self._port}", local])
        if "error" in detail.lower() or "failed" in detail.lower():
            raise ScrcpyStreamError(f"adb forward 失败：{detail.strip()}")

    def _launch_server(self) -> None:
        cmd = self._base + [
            "shell",
            f"CLASSPATH={REMOTE_SERVER}",
            "app_process",
            "/",
            "com.genymobile.scrcpy.Server",
            SCRCPY_VERSION,
            f"scid={self._scid}",
            "log_level=warn",
            "video=true",
            "audio=false",
            "tunnel_forward=true",
            "control=false",
            "cleanup=false",
            "clipboard_autosync=false",
            f"max_size={self._max_size}",
            f"video_bit_rate={self._bit_rate}",
        ]
        self._log_file = open(self._log_path, "wb")
        self._proc = subprocess.Popen(
            cmd,
            stdout=self._log_file,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def _connect_video(self) -> None:
        deadline = time.monotonic() + 10.0
        last_exc: Exception | None = None
        while time.monotonic() < deadline and not self._stop.is_set():
            sock = None
            try:
                sock = socket.create_connection(("127.0.0.1", self._port), timeout=2)
                sock.settimeout(5.0)
                dummy = self._recv_exact(sock, 1)
                if dummy != b"\x00":
                    sock.close()
                    raise ScrcpyStreamError(f"scrcpy 握手失败，首字节为 {dummy!r}")
                name_bytes = self._recv_exact(sock, 64)
                codec_id = struct.unpack(">I", self._recv_exact(sock, 4))[0]
                if codec_id != CODEC_H264:
                    sock.close()
                    raise ScrcpyStreamError(f"scrcpy 编码不受支持：{codec_id:#010x}")
                self._device_name = name_bytes.split(b"\x00", 1)[0].decode(
                    "utf-8", errors="replace"
                )
                self._sock = sock
                return
            except (OSError, socket.timeout, ScrcpyStreamError) as exc:
                last_exc = exc
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass
                time.sleep(0.15)
        detail = ""
        try:
            detail = self._log_path.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            pass
        suffix = f"\nserver 日志：{detail}" if detail else ""
        raise ScrcpyStreamError(f"连接 scrcpy video socket 失败：{last_exc}{suffix}")

    @staticmethod
    def _recv_exact(sock: socket.socket, size: int, tolerate_timeout: bool = False) -> bytes:
        buf = bytearray()
        while len(buf) < size:
            try:
                chunk = sock.recv(size - len(buf))
            except socket.timeout:
                if tolerate_timeout:
                    # 画面静止时 scrcpy 可能长时间不发帧，继续等待而不是中断解码
                    continue
                raise
            if not chunk:
                raise ScrcpyStreamError("scrcpy 视频连接已关闭")
            buf.extend(chunk)
        return bytes(buf)

    # ---------- 解码阶段 ----------

    def _decode_loop(self) -> None:
        codec = av.CodecContext.create("h264", "r")
        sock = self._sock
        if sock is None:
            return
        try:
            while not self._stop.is_set():
                try:
                    header = self._recv_exact(sock, 12, tolerate_timeout=True)
                    if header[0] & 0x80:
                        # session packet：u32 flags + u32 width + u32 height，无 payload
                        width, height = struct.unpack(">II", header[4:12])
                        logger.info(f"[scrcpy] 新视频会话：{width} x {height}")
                        codec = av.CodecContext.create("h264", "r")
                        continue
                    payload_size = struct.unpack(">I", header[8:12])[0]
                    if payload_size <= 0:
                        continue
                    payload = self._recv_exact(sock, payload_size, tolerate_timeout=True)
                    try:
                        packets = codec.parse(payload)
                        for packet in packets:
                            for frame in codec.decode(packet):
                                arr = frame.to_ndarray(format="bgr24")
                                with self._lock:
                                    self._latest = arr
                    except av.AVError as exc:
                        logger.debug(f"[scrcpy] 解码帧异常：{exc}")
                except (ScrcpyStreamError, OSError) as exc:
                    if self._stop.is_set():
                        return
                    logger.warning(f"[scrcpy] 视频流中断：{exc}，尝试重连")
                    if not self._reconnect():
                        return
                    sock = self._sock
        finally:
            logger.debug("[scrcpy] 解码线程结束")

    def _reconnect(self) -> bool:
        """重建 server / forward / socket；返回是否成功，失败交由上层回退 MINICAP。"""
        for attempt in range(1, 4):
            if self._stop.is_set():
                return False
            try:
                self._close_connection()
                self._forward()
                self._launch_server()
                self._connect_video()
                logger.info(f"[scrcpy] 视频流已自动重连（第 {attempt} 次尝试）")
                return True
            except Exception as exc:
                logger.warning(f"[scrcpy] 第 {attempt}/3 次重连失败：{exc}")
                time.sleep(attempt)
        return False
