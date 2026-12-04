# -*- coding: utf-8 -*-
"""VLM 调用底层：图片编码、请求发送、重试与错误压缩。"""
from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.request
from collections import Counter
from urllib.parse import urlparse
from typing import Any

import cv2
import numpy as np

IMAGE_WIDTH = 720
RETRY_IMAGE_WIDTH = 540


class ApiHttpError(RuntimeError):
    """带状态码的 HTTP 错误，便于按错误类型决定是否重试。"""

    def __init__(self, code: int, detail: str):
        super().__init__(f"API HTTP {code}：{detail}")
        self.code = code
        self.detail = detail


def _post_json(
    api_url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout: float,
) -> dict[str, Any]:
    request = urllib.request.Request(
        api_url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        detail = _compact_error(exc.read().decode("utf-8", errors="replace"))
        raise ApiHttpError(exc.code, detail) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"API 连接失败：{exc.reason}") from exc
    except (TimeoutError, OSError) as exc:
        raise RuntimeError(f"API 请求超时或失败：{exc}") from exc


def _is_degenerate(text: str) -> bool:
    """识别模型卡住后大量重复同一字符的输出。"""
    if len(text) < 200:
        return False
    _char, count = Counter(text).most_common(1)[0]
    return count / len(text) > 0.5


def _compact_error(raw: str) -> str:
    """从 API 错误响应中提取简短信息，避免整段 JSON 灌进日志。"""
    text = " ".join(raw.split())
    try:
        data = json.loads(text)
        err = data.get("error", data) if isinstance(data, dict) else data
        if isinstance(err, dict):
            message = err.get("message") or err.get("code") or ""
            code = err.get("code", "")
            text = " ".join(str(message).split())
            for marker in (" Learn more at:", " Learn more:"):
                if marker in text:
                    text = text.split(marker, 1)[0]
            if code and code not in text:
                text = f"{text} [{code}]"
        elif isinstance(err, str):
            text = err
    except (ValueError, TypeError):
        pass
    return text[:300] + ("…" if len(text) > 300 else "")


def _message_text(value: Any) -> str:
    """把 content / reasoning_content 统一成文本。"""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        fragments = [
            str(item.get("text", ""))
            for item in value
            if isinstance(item, dict) and item.get("type") == "text"
        ]
        return "\n".join(part for part in fragments if part).strip()
    return "" if value is None else str(value).strip()


def _extract_answer(raw: dict[str, Any]) -> str:
    """读取模型回答；兼容把内容放在 reasoning_content 的接口。"""
    try:
        choice = raw["choices"][0]
        message = choice["message"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(
            f"API 响应格式异常：{json.dumps(raw, ensure_ascii=False)[:300]}"
        ) from exc
    content = _message_text(message.get("content"))
    if content:
        return content
    reasoning = _message_text(message.get("reasoning_content") or message.get("reasoning"))
    finish_reason = choice.get("finish_reason")
    if finish_reason == "length":
        usage = raw.get("usage") if isinstance(raw.get("usage"), dict) else {}
        details = usage.get("completion_tokens_details") if isinstance(usage, dict) else {}
        reasoning_tokens = details.get("reasoning_tokens") if isinstance(details, dict) else None
        hint = f"；其中思考 {reasoning_tokens} token" if reasoning_tokens else ""
        raise RuntimeError(
            f"模型输出在思考阶段被 max_tokens 截断（finish_reason=length{hint}），"
            "请在 AI 设置里调大「最大返回 Token」后重试"
        )
    if reasoning:
        return reasoning
    raise RuntimeError(
        f"API 返回内容为空（finish_reason={finish_reason or '未知'}）；"
        "若开启了 think，请调大「最大返回 Token」"
    )


def _is_native_chat(api_url: str) -> bool:
    """LM Studio 原生 /api/v1/chat 支持逐请求关闭思考。"""
    return urlparse(api_url).path.rstrip("/").endswith("/api/v1/chat")


def _extract_native_answer(raw: dict[str, Any], max_tokens: int) -> str:
    """解析 LM Studio 原生响应：output[] 中 type=message 为最终回答。"""
    outputs = raw.get("output")
    if not isinstance(outputs, list):
        raise RuntimeError(
            f"API 响应格式异常：{json.dumps(raw, ensure_ascii=False)[:300]}"
        )
    messages = [
        _message_text(item.get("content"))
        for item in outputs
        if isinstance(item, dict) and item.get("type") == "message"
    ]
    text = "\n".join(part for part in messages if part).strip()
    if text:
        return text
    reasoning = "\n".join(
        _message_text(item.get("content"))
        for item in outputs
        if isinstance(item, dict) and item.get("type") == "reasoning"
    ).strip()
    stats = raw.get("stats") if isinstance(raw.get("stats"), dict) else {}
    reasoning_tokens = stats.get("reasoning_output_tokens")
    total_tokens = stats.get("total_output_tokens")
    hint = ""
    if isinstance(reasoning_tokens, int):
        hint = f"（思考 {reasoning_tokens} token"
        if isinstance(total_tokens, int):
            hint += f"，总输出 {total_tokens}/{max_tokens}"
        hint += "）"
    if reasoning:
        raise RuntimeError(
            f"模型只输出了思考内容，没有最终回答{hint}；"
            "请调大「最大返回 Token」，或确认服务端已按 reasoning:off 关闭思考"
        )
    raise RuntimeError("API 返回内容为空（output 中没有 message 内容）")


def _encode_png(frame: np.ndarray) -> str:
    ok, buffer = cv2.imencode(".png", frame)
    if not ok:
        raise ValueError("截图编码 PNG 失败")
    return base64.b64encode(buffer.tobytes()).decode("ascii")


def chat(
    prompt: str,
    frame: np.ndarray | None,
    api_url: str,
    model: str,
    timeout: float,
    token: str,
    max_tokens: int,
    temperature: float = 0.2,
    retry_temperature: float = 0.6,
    enable_thinking: bool = False,
) -> str:
    attempts: list[tuple[int | None, float]] = (
        [(None, temperature)]
        if frame is None
        else [(IMAGE_WIDTH, temperature), (RETRY_IMAGE_WIDTH, retry_temperature)]
    )
    last_error: RuntimeError | None = None
    for index, (width, temperature) in enumerate(attempts):
        current = frame
        if current is not None and width is not None and current.shape[1] > width:
            scale = width / current.shape[1]
            current = cv2.resize(
                current, (width, max(1, int(current.shape[0] * scale))),
                interpolation=cv2.INTER_AREA,
            )
        image_url = f"data:image/png;base64,{_encode_png(current)}" if current is not None else ""
        native = _is_native_chat(api_url)
        if native:
            native_input: list[dict[str, Any]] = [{"type": "text", "content": prompt}]
            if image_url:
                native_input.append({"type": "image", "data_url": image_url})
            payload: dict[str, Any] = {
                "model": model,
                "input": native_input,
                "temperature": temperature,
                "max_output_tokens": max_tokens,
                "repeat_penalty": 1.1,
                "reasoning": "on" if enable_thinking else "off",
                "store": False,
            }
        else:
            parts: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
            if image_url:
                parts.append({"type": "image_url", "image_url": {"url": image_url}})
            payload = {
                "model": model,
                "messages": [{"role": "user", "content": parts}],
                "temperature": temperature,
                "max_tokens": max_tokens,
                "cache_prompt": False,
                "repeat_penalty": 1.1,
            }
            if enable_thinking:
                payload["think"] = True
                payload["enable_thinking"] = True
                payload["chat_template_kwargs"] = {"enable_thinking": True}
            if index:
                payload["seed"] = int(time.time())
        headers = {"Content-Type": "application/json"}
        if token.strip():
            headers["Authorization"] = f"Bearer {token.strip()}"
        try:
            raw = _post_json(api_url, payload, headers, timeout)
        except ApiHttpError as exc:
            # 部分模型不暴露 reasoning 配置，去掉该字段再试一次；
            # 支持思考的模型仍保留 reasoning: on/off 的逐请求控制。
            if (
                native
                and exc.code == 400
                and "reasoning" in exc.detail.lower()
                and "reasoning" in payload
            ):
                payload.pop("reasoning")
                raw = _post_json(api_url, payload, headers, timeout)
            else:
                raise

        if raw.get("error"):
            raise RuntimeError(
                f"API 返回错误：{_compact_error(json.dumps(raw['error'], ensure_ascii=False))}"
            )
        text = _extract_native_answer(raw, max_tokens) if native else _extract_answer(raw)
        if not _is_degenerate(text):
            return text
        last_error = RuntimeError("模型输出异常（大量重复字符），请重试")
    raise last_error or RuntimeError("模型输出异常，请重试")
