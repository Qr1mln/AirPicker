# -*- coding: utf-8 -*-
"""TaskWorker 基类测试：异常转 failed 信号与结果回传。"""
import airpicker.services.workers as worker_module
from airpicker.services.workers import TaskWorker


class DoneWorker(TaskWorker):
    """直接返回结果的最小 worker。"""

    result_ready = worker_module.Signal(object, float)

    def _run_task(self):
        return 42

    def _emit_result(self, result, elapsed):
        self.result_ready.emit(result, elapsed)


class BoomWorker(TaskWorker):
    """抛异常的最小 worker。"""

    def _run_task(self):
        raise ValueError("出错了")

    def _emit_result(self, result, elapsed):
        pass


class TestTaskWorker:
    def test_success_emits_result(self):
        worker = DoneWorker()
        captured = []
        worker.result_ready.connect(lambda result, elapsed: captured.append((result, elapsed)))
        worker.run()
        assert captured and captured[0][0] == 42

    def test_exception_emits_failed(self):
        worker = BoomWorker()
        captured = []
        worker.failed.connect(lambda msg: captured.append(msg))
        worker.run()
        assert captured == ["出错了"]

    def test_blank_exception_uses_type_name(self):
        class BlankWorker(BoomWorker):
            def _run_task(self):
                raise ValueError()

        worker = BlankWorker()
        captured = []
        worker.failed.connect(lambda msg: captured.append(msg))
        worker.run()
        assert captured == ["ValueError"]
