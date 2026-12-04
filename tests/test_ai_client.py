# -*- coding: utf-8 -*-
"""ai.client 测试：思考模型响应兼容与 think 请求参数。"""
import json
import urllib.error
from io import BytesIO

import numpy as np
import pytest

from airpicker.ai import client
from airpicker.ai.client import _extract_answer


def _response(content="", reasoning="", finish_reason="stop", reasoning_tokens=0):
    message = {"role": "assistant", "content": content}
    if reasoning:
        message["reasoning_content"] = reasoning
    return {
        "choices": [{"index": 0, "message": message, "finish_reason": finish_reason}],
        "usage": {
            "completion_tokens_details": {"reasoning_tokens": reasoning_tokens},
        },
    }


class TestExtractAnswer:
    def test_content_preferred(self):
        raw = _response(content='[{"id":1}]', reasoning="让我想想…")
        assert _extract_answer(raw) == '[{"id":1}]'

    def test_reasoning_fallback_when_content_empty(self):
        raw = _response(reasoning="思考后的完整回答")
        assert _extract_answer(raw) == "思考后的完整回答"

    def test_content_as_text_parts(self):
        raw = _response(content=[{"type": "text", "text": "第一行"}, {"type": "text", "text": "第二行"}])
        assert _extract_answer(raw) == "第一行\n第二行"

    def test_length_truncated_while_thinking(self):
        raw = _response(
            reasoning="Here's a thinking process...",
            finish_reason="length",
            reasoning_tokens=547,
        )
        with pytest.raises(RuntimeError, match="max_tokens.*547"):
            _extract_answer(raw)

    def test_both_empty(self):
        with pytest.raises(RuntimeError, match="内容为空"):
            _extract_answer(_response())

    def test_malformed_response(self):
        with pytest.raises(RuntimeError, match="响应格式异常"):
            _extract_answer({"choices": []})


class _FakeResponse:
    def __init__(self, body):
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self._body).encode("utf-8")


def _request_payload(monkeypatch, enable_thinking):
    captured = {}

    def fake_urlopen(request, timeout=None):
        captured["request"] = request
        return _FakeResponse(_response(content="ok"))

    monkeypatch.setattr(client.urllib.request, "urlopen", fake_urlopen)
    assert client.chat("p", None, "http://x", "m", 5, "", 100, enable_thinking=enable_thinking) == "ok"
    return json.loads(captured["request"].data.decode("utf-8"))


class TestThinkParam:
    def test_enabled_adds_think_params(self, monkeypatch):
        payload = _request_payload(monkeypatch, True)
        assert payload["think"] is True
        assert payload["enable_thinking"] is True
        assert payload["chat_template_kwargs"] == {"enable_thinking": True}

    def test_disabled_sends_no_think_params(self, monkeypatch):
        payload = _request_payload(monkeypatch, False)
        for key in ("think", "enable_thinking", "chat_template_kwargs"):
            assert key not in payload


def _native_payload(monkeypatch, enable_thinking, frame=None):
    captured = {}

    def fake_urlopen(request, timeout=None):
        captured["request"] = request
        return _FakeResponse({"output": [{"type": "message", "content": "ok"}]})

    monkeypatch.setattr(client.urllib.request, "urlopen", fake_urlopen)
    assert client.chat(
        "p", frame, "http://x/api/v1/chat", "m", 5, "", 100,
        enable_thinking=enable_thinking,
    ) == "ok"
    return json.loads(captured["request"].data.decode("utf-8"))


class TestNativeChat:
    def test_url_detection(self):
        assert client._is_native_chat("http://x:1234/api/v1/chat")
        assert client._is_native_chat("http://x:1234/api/v1/chat/")
        assert not client._is_native_chat("http://x:1234/v1/chat/completions")

    def test_reasoning_off_by_default(self, monkeypatch):
        payload = _native_payload(monkeypatch, False)
        assert payload["reasoning"] == "off"
        assert payload["max_output_tokens"] == 100
        assert payload["input"] == [{"type": "text", "content": "p"}]
        for key in ("messages", "think", "max_tokens", "enable_thinking"):
            assert key not in payload

    def test_reasoning_on_when_enabled(self, monkeypatch):
        assert _native_payload(monkeypatch, True)["reasoning"] == "on"

    def test_image_uses_data_url(self, monkeypatch):
        frame = np.zeros((2, 2, 3), dtype=np.uint8)
        payload = _native_payload(monkeypatch, False, frame=frame)
        assert payload["input"][1]["type"] == "image"
        assert payload["input"][1]["data_url"].startswith("data:image/png;base64,")

    def test_message_output_extracted(self):
        raw = {"output": [
            {"type": "reasoning", "content": "思考中"},
            {"type": "message", "content": '[{"id":0}]'},
        ]}
        assert client._extract_native_answer(raw, 100) == '[{"id":0}]'

    def test_reasoning_only_reports_error(self):
        raw = {
            "output": [{"type": "reasoning", "content": "思考中"}],
            "stats": {"reasoning_output_tokens": 547, "total_output_tokens": 550},
        }
        with pytest.raises(RuntimeError, match="思考 547 token"):
            client._extract_native_answer(raw, 550)


class TestNativeReasoningFallback:
    def test_retries_without_reasoning_when_model_rejects_it(self, monkeypatch):
        payloads = []

        def fake_urlopen(request, timeout=None):
            payloads.append(json.loads(request.data.decode("utf-8")))
            if len(payloads) == 1:
                body = json.dumps({"error": {
                    "message": "Model 'qwen2.5-vl-3b-instruct' does not expose reasoning configuration.",
                    "code": "invalid_value",
                }}).encode("utf-8")
                raise urllib.error.HTTPError(
                    request.full_url, 400, "Bad Request", {}, BytesIO(body)
                )
            return _FakeResponse({"output": [{"type": "message", "content": "ok"}]})

        monkeypatch.setattr(client.urllib.request, "urlopen", fake_urlopen)
        assert client.chat(
            "p", None, "http://x/api/v1/chat", "m", 5, "", 100,
            enable_thinking=False,
        ) == "ok"
        assert len(payloads) == 2
        assert payloads[0]["reasoning"] == "off"
        assert "reasoning" not in payloads[1]

    def test_unrelated_400_is_not_retried(self, monkeypatch):
        def fake_urlopen(request, timeout=None):
            body = json.dumps({"error": {"message": "bad model", "code": "invalid_value"}}).encode()
            raise urllib.error.HTTPError(
                request.full_url, 400, "Bad Request", {}, BytesIO(body)
            )

        monkeypatch.setattr(client.urllib.request, "urlopen", fake_urlopen)
        with pytest.raises(RuntimeError, match="API HTTP 400.*bad model"):
            client.chat("p", None, "http://x/api/v1/chat", "m", 5, "", 100)
