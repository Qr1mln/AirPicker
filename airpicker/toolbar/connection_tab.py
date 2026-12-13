# -*- coding: utf-8 -*-
"""设置弹窗「设备连接」页：连接状态、自动连接与 Android 连接参数。

执行逻辑流程图：

```mermaid
flowchart TD
    A[ConnectionTab 构造] --> B[渲染连接状态区]
    B --> C[渲染自动连接开关]
    C --> D[渲染基础连接参数与 URI 预览]
    E[set_connection_status] --> F[更新状态文本与按钮]
    G[_on_connection_changed] --> H[生成 URI 并回写配置]
    K[_on_auto_connect_changed] --> L[保存自动连接开关]
```
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .. import settings
from ..connection import DEFAULT_CONNECTION, build_uri


class ConnectionTab(QWidget):
    """设备连接设置页：状态行 + Airtest URI 参数表单。"""

    connect_requested = Signal()
    disconnect_requested = Signal()

    def __init__(
        self,
        connection_status: str = "未连接",
        can_connect: bool = True,
        can_disconnect: bool = False,
        auto_connect: bool = False,
        connection: dict | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        conn_cfg = {**DEFAULT_CONNECTION, **(connection or {})}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        conn_group = QGroupBox("连接设置")
        conn_layout = QVBoxLayout(conn_group)
        conn_layout.setContentsMargins(12, 10, 12, 10)
        conn_layout.setSpacing(8)
        conn_row = QHBoxLayout()
        conn_row.setSpacing(8)
        self.conn_status = QLabel(f"状态：{connection_status}")
        self.conn_button = QPushButton("连接设备")
        self.conn_button.setEnabled(bool(can_connect))
        self.conn_button.clicked.connect(self.connect_requested.emit)
        self.disconnect_button = QPushButton("断开")
        self.disconnect_button.setEnabled(bool(can_disconnect))
        self.disconnect_button.clicked.connect(self.disconnect_requested.emit)
        conn_row.addWidget(self.conn_status, 1)
        conn_row.addWidget(self.conn_button)
        conn_row.addWidget(self.disconnect_button)
        conn_layout.addLayout(conn_row)
        self.auto_connect_check = QCheckBox("启动界面加载完成后自动连接设备")
        self.auto_connect_check.setChecked(bool(auto_connect))
        self.auto_connect_check.stateChanged.connect(self._on_auto_connect_changed)
        conn_layout.addWidget(self.auto_connect_check)
        outer.addWidget(conn_group)

        params_group = QGroupBox("Android 连接参数（Airtest URI）")
        form = QFormLayout(params_group)
        form.setLabelAlignment(Qt.AlignRight)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)

        self.serial_edit = QLineEdit(conn_cfg["serial"])
        self.serial_edit.setPlaceholderText("留空 = 自动选择唯一设备；多设备填序列号")
        form.addRow("设备序列号", self.serial_edit)

        host_widget = QWidget()
        host_row = QHBoxLayout(host_widget)
        host_row.setContentsMargins(0, 0, 0, 0)
        host_row.setSpacing(6)
        self.host_edit = QLineEdit(conn_cfg["adb_host"])
        self.host_edit.setPlaceholderText("127.0.0.1")
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(conn_cfg["adb_port"])
        host_row.addWidget(self.host_edit, 1)
        host_row.addWidget(QLabel(":"))
        host_row.addWidget(self.port_spin)
        form.addRow("ADB 地址 / 端口", host_widget)
        port_hint = QLabel(
            "ADB server 端口默认 5037；网络模拟器地址（如 127.0.0.1:5555）请填在「设备序列号」"
        )
        port_hint.setStyleSheet("color: #888; font-size: 11px;")
        port_hint.setWordWrap(True)
        form.addRow("", port_hint)

        self.uri_preview = QLabel()
        self.uri_preview.setStyleSheet("color: #6ab04c; font-size: 11px;")
        self.uri_preview.setWordWrap(True)
        form.addRow("连接 URI", self.uri_preview)

        self.adb_path_edit = QLineEdit(conn_cfg["adb_path"])
        self.adb_path_edit.setPlaceholderText("留空使用 airtest 自带 adb")
        form.addRow("adb_path", self.adb_path_edit)

        outer.addWidget(params_group)
        outer.addStretch(1)

        for widget in (self.serial_edit, self.host_edit, self.adb_path_edit):
            widget.textChanged.connect(self._on_connection_changed)
        self.port_spin.valueChanged.connect(self._on_connection_changed)
        self._on_connection_changed()

    def set_connection_status(
        self, status: str, can_connect: bool, can_disconnect: bool
    ) -> None:
        self.conn_status.setText(f"状态：{status}")
        self.conn_button.setEnabled(bool(can_connect))
        self.disconnect_button.setEnabled(bool(can_disconnect))

    def _on_auto_connect_changed(self, state: int) -> None:
        settings.save_auto_connect(bool(state))

    def auto_connect(self) -> bool:
        return self.auto_connect_check.isChecked()

    def connection(self) -> dict:
        return {
            "adb_host": self.host_edit.text().strip(),
            "adb_port": self.port_spin.value(),
            "serial": self.serial_edit.text().strip(),
            "adb_path": self.adb_path_edit.text().strip(),
        }

    def _on_connection_changed(self) -> None:
        cfg = self.connection()
        self.uri_preview.setText(build_uri(cfg))
        settings.save_connection(cfg)
