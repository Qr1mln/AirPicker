# -*- coding: utf-8 -*-
"""场景编辑对话框的自适应图片预览控件。

执行逻辑流程图：

```mermaid
flowchart TD
    A[ImagePreview 构造] --> B[set_source 设置图片]
    B --> C[_rescale 按控件尺寸缩放]
    C --> D[保持宽高比显示]
    E[resizeEvent 控件尺寸变化] --> C
    F[mouseDoubleClickEvent 双击] --> G[打开查看大图回调]
```
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy


class ImagePreview(QLabel):
    """撑满左列的自适应图片预览：控件尺寸变化时按原图等比缩放显示。"""

    double_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._source: QPixmap | None = None
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(220, 160)
        self.setStyleSheet(
            "QLabel { background: #242424; border: 1px dashed #555555; "
            "border-radius: 4px; color: #666666; }"
        )

    def set_source(self, pixmap: QPixmap | None) -> None:
        self._source = pixmap
        self._rescale()

    def _rescale(self) -> None:
        if self._source is None or self._source.isNull():
            self.setText("未设置图片")
            return
        self.setPixmap(
            self._source.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._rescale()

    def mouseDoubleClickEvent(self, event) -> None:
        if self._source is not None and not self._source.isNull():
            self.double_clicked.emit()
        super().mouseDoubleClickEvent(event)
