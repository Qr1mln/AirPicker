# -*- coding: utf-8 -*-
"""AirPicker 入口：界面先启动，设备连接由设置或自动连接触发。

运行：
    uv run python -m airpicker
"""
import logging
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from airpicker.constants import APP_ICON
from airpicker.main_window import MainWindow


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger(__name__).info(
        "AirPicker 已启动，暂不连接设备；可在设置中连接或开启自动连接"
    )
    app = QApplication([])
    app.setWindowIcon(QIcon(str(APP_ICON)))
    window = MainWindow()
    window.show()
    window.toolbar.move(20, 60)
    window.toolbar.constrain_to_window()
    QTimer.singleShot(0, window.start)
    app.exec()


if __name__ == "__main__":
    main()
