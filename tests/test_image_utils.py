# -*- coding: utf-8 -*-
"""image_utils 测试：帧格式转换与显示缩放。"""
import numpy as np

from airpicker.ui import image_utils


class TestToBgr:
    def test_none_returns_none(self):
        assert image_utils.to_bgr(None) is None

    def test_empty_returns_none(self):
        assert image_utils.to_bgr(np.zeros((0, 0, 3))) is None

    def test_bgra_to_bgr(self):
        raw = np.zeros((4, 4, 4), dtype=np.uint8)
        raw[..., :3] = (1, 2, 3)
        arr = image_utils.to_bgr(raw)
        assert arr.shape == (4, 4, 3)
        assert arr[0, 0].tolist() == [1, 2, 3]

    def test_gray_to_bgr(self):
        raw = np.full((4, 4), 128, dtype=np.uint8)
        arr = image_utils.to_bgr(raw)
        assert arr.shape == (4, 4, 3)
        assert (arr == 128).all()

    def test_output_contiguous(self):
        raw = np.zeros((4, 4, 3), dtype=np.uint8)[::2]
        arr = image_utils.to_bgr(raw)
        assert arr.flags.c_contiguous


class TestFitFrame:
    def make_frame(self):
        return np.zeros((1000, 500, 3), dtype=np.uint8)

    def test_keep_ratio_no_upscale(self):
        out = image_utils.fit_frame(self.make_frame(), 400, 400, 1.0, keep_ratio=True)
        assert out.shape[:2] == (400, 200)

    def test_keep_ratio_large_view_fills(self):
        frame = self.make_frame()
        out = image_utils.fit_frame(frame, 2000, 2000, 1.0, keep_ratio=True)
        assert out.shape[:2] == (2000, 1000)

    def test_stretch_fills_view(self):
        out = image_utils.fit_frame(self.make_frame(), 200, 400, 1.0, keep_ratio=False)
        assert out.shape[:2] == (400, 200)
