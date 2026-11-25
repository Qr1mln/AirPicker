# -*- coding: utf-8 -*-
"""RecognitionWorker 后台取帧测试：snapshot 不再阻塞 UI 线程的回归防线。"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from airpicker.ai.recognition import RecognitionWorker, recognize_screen


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def make_worker(qapp, provider):
    """构造取帧 provider 驱动的 worker，ask 打桩避免真实网络请求。"""

    worker = RecognitionWorker(
        provider, "http://127.0.0.1:1234", "test-model", 5.0,
    )
    worker._run_task.__globals__["ask"] = lambda frame, *a, **k: '[{"text":"首页"}]'
    captured: dict[str, list] = {"frames": [], "results": [], "failed": []}
    worker.frame_ready.connect(lambda f: captured["frames"].append(f))
    worker.result_ready.connect(lambda r, e: captured["results"].append(r))
    worker.failed.connect(lambda m: captured["failed"].append(m))
    worker.run()
    return worker, captured


FRAME = np.zeros((4, 4, 3), dtype=np.uint8)


class TestRecognitionWorker:
    def test_frame_provider_called_and_emitted(self, qapp):
        calls = []
        worker, captured = make_worker(qapp, lambda: calls.append(1) or FRAME)
        assert calls == [1]
        assert captured["frames"] == [FRAME]
        assert captured["results"] and "首页" in captured["results"][0]
        assert captured["failed"] == []

    def test_no_frame_fails_with_message(self, qapp):
        worker, captured = make_worker(qapp, lambda: None)
        assert captured["failed"] == ["暂无画面，无法识别界面"]
        assert captured["frames"] == []
        assert captured["results"] == []

    def test_provider_exception_fails(self, qapp):
        def boom():
            raise ValueError("adb 崩了")

        worker, captured = make_worker(qapp, boom)
        assert captured["failed"] == ["adb 崩了"]


class TestRecognizeScreenBridge:
    def test_bridge_passes_frame_and_result(self, qapp, monkeypatch):
        monkeypatch.setattr(
            "airpicker.ai.recognition.ask", lambda frame, *a, **k: '[{"text":"首页"}]'
        )
        monkeypatch.setattr(
            "airpicker.ai.recognition.RecognitionWorker.start", lambda self: None
        )

        class StubWindow:
            def __init__(self):
                self.calls = 0

            def _screenshot_frame(self):
                self.calls += 1
                return FRAME

        captured: dict[str, list] = {"frames": [], "results": [], "failed": []}
        window = StubWindow()
        worker = recognize_screen(
            window,
            on_frame=captured["frames"].append,
            on_ready=lambda r, e: captured["results"].append(r),
            on_failed=captured["failed"].append,
        )
        worker.run()
        qapp.processEvents()
        assert window.calls == 1
        assert captured["frames"] == [FRAME]
        assert captured["failed"] == []
        assert captured["results"] and "首页" in captured["results"][0]

    def test_bridge_reports_no_frame_via_failed(self, qapp, monkeypatch):
        monkeypatch.setattr(
            "airpicker.ai.recognition.RecognitionWorker.start", lambda self: None
        )

        class StubWindow:
            def _screenshot_frame(self):
                return None

        captured: dict[str, list] = {"failed": []}
        worker = recognize_screen(StubWindow(), on_failed=captured["failed"].append)
        worker.run()
        qapp.processEvents()
        assert captured["failed"] == ["暂无画面，无法识别界面"]
