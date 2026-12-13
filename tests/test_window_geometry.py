# -*- coding: utf-8 -*-
"""窗口几何与画面缩放测试：窗口尺寸不校正，画面比例由 fit_frame 控制。"""
import numpy as np

import airpicker.ui.window_geometry as wg
from airpicker.core.image_math import fit_frame


class TestWindowGeometry:
    def test_aspect_size_initial_only(self):
        """_aspect_size 只用于首次连接的初始窗口尺寸。"""
        assert wg.WindowGeometryMixin._aspect_size(None, 1080, 2400) == (540, 1200)


class TestFrameRatioInView:
    """画面区保持比例：等比留黑边 / 取消则拉伸变形。"""

    def frame(self):
        # 设备竖屏 1080x2400
        return np.zeros((2400, 1080, 3), np.uint8)

    def test_keep_ratio_letterbox(self):
        """窗口拉成横宽 900x500：画面等比缩到 225x500，左右留黑边。"""
        out = fit_frame(self.frame(), 900, 500, 1.0, keep_ratio=True)
        assert out.shape[:2] == (500, 225)
        assert abs(out.shape[1] / out.shape[0] - 1080 / 2400) < 0.01

    def test_no_keep_ratio_stretches(self):
        """取消保持比例：画面拉伸铺满 900x500（变形）。"""
        out = fit_frame(self.frame(), 900, 500, 1.0, keep_ratio=False)
        assert out.shape[:2] == (500, 900)


class TestScreenWidgetResizeSync:
    """拖场景面板分隔条只改画面区尺寸，resizeEvent 必须同步给抓帧线程。"""

    def test_resize_syncs_view_params(self):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QResizeEvent
        from PySide6.QtCore import QSize
        from PySide6.QtWidgets import QApplication, QWidget
        from airpicker.ui.screen_widget import ScreenWidget

        QApplication.instance() or QApplication([])
        host = QWidget()
        synced = []
        host._sync_view_params = lambda: synced.append(True)
        screen = ScreenWidget(host)

        screen.resizeEvent(QResizeEvent(QSize(640, 480), QSize(200, 300)))

        assert synced, "画面区尺寸变化应触发宿主 _sync_view_params"
