# -*- coding: utf-8 -*-
"""Poco 场景设置页：相似度阈值、树路径、dump 深度。

执行逻辑流程图：

```mermaid
flowchart TD
    A[SceneSettingsTab 构造] --> B[读取 Poco 超时等配置]
    B --> C[渲染输入框]
    C --> D[用户修改参数]
    D --> E[_save 校验并写回 scene_settings.json]
    E --> F[场景 Worker 下次使用新配置]
```
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from . import config


class SceneSettingsTab(QWidget):
    """Poco 场景匹配参数，输入即保存。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        cfg = config.load()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        group = QGroupBox("控件树匹配")
        form = QFormLayout(group)
        form.setLabelAlignment(Qt.AlignRight)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)

        self.threshold_spin = QDoubleSpinBox()
        self.threshold_spin.setRange(0.05, 1.0)
        self.threshold_spin.setDecimals(2)
        self.threshold_spin.setSingleStep(0.05)
        self.threshold_spin.setValue(float(cfg["similarity_threshold"]))
        self.threshold_spin.setToolTip(
            "Jaccard 相似度达到该值才算匹配成功；越高越严格，建议 0.5~0.7"
        )
        form.addRow("相似度阈值", self.threshold_spin)

        self.with_path_check = QCheckBox("使用层级路径特征")
        self.with_path_check.setChecked(bool(cfg["with_path"]))
        self.with_path_check.setToolTip(
            "勾选后特征包含根→控件的路径签名，保留层级信息；界面结构变化时更敏感"
        )
        form.addRow("", self.with_path_check)

        self.dump_depth_spin = QSpinBox()
        self.dump_depth_spin.setRange(1, 200)
        self.dump_depth_spin.setValue(int(cfg["dump_max_depth"]))
        self.dump_depth_spin.setSuffix(" 层")
        self.dump_depth_spin.setToolTip("dump 与展示的最大树深度")
        form.addRow("dump 深度", self.dump_depth_spin)

        hint = QLabel(
            "场景基准由「控件树」面板采集；匹配使用 Jaccard 相似度，全程本地计算，不访问网络。"
        )
        hint.setStyleSheet("color: #888; font-size: 11px;")
        hint.setWordWrap(True)
        form.addRow("", hint)
        root.addWidget(group)
        root.addStretch(1)

        self.threshold_spin.valueChanged.connect(self._save)
        self.with_path_check.toggled.connect(self._save)
        self.dump_depth_spin.valueChanged.connect(self._save)

    def _save(self) -> None:
        config.save(
            similarity_threshold=self.threshold_spin.value(),
            with_path=self.with_path_check.isChecked(),
            dump_max_depth=self.dump_depth_spin.value(),
        )
