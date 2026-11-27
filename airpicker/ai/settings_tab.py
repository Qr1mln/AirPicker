# -*- coding: utf-8 -*-
"""AI 设置页：由主设置弹窗挂载，读写 config/ai_settings.json。"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from . import config
from .config import DEFAULT_ANALYZE_PROMPT, DEFAULT_MATCH_PROMPT


class AISettingsTab(QWidget):
    """VLM 服务配置页，输入即保存到独立配置文件。"""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        cfg = config.load()

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        group = QGroupBox("单次截图分析（VLM）")
        form = QFormLayout(group)
        form.setLabelAlignment(Qt.AlignRight)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)

        self.api_url_edit = QLineEdit(cfg["api_url"])
        self.api_url_edit.setPlaceholderText("http://127.0.0.1:1234/api/v1/chat")
        self.api_url_edit.setToolTip(
            "以 /api/v1/chat 结尾：LM Studio 原生接口，勾选 think=on、否则 reasoning=off（可真正关闭思考）；"
            "其他地址：OpenAI 兼容 /v1/chat/completions"
        )
        form.addRow("API 地址", self.api_url_edit)

        self.token_edit = QLineEdit(cfg["api_token"])
        self.token_edit.setEchoMode(QLineEdit.Password)
        self.token_edit.setPlaceholderText("留空表示不需要认证；填写后以 Bearer 方式发送")
        form.addRow("API Token", self.token_edit)

        self.model_edit = QLineEdit(cfg["model"])
        self.model_edit.setPlaceholderText("模型名称")
        form.addRow("模型名", self.model_edit)

        self.enable_thinking_check = QCheckBox("think（允许思考）")
        self.enable_thinking_check.setChecked(bool(cfg["enable_thinking"]))
        self.enable_thinking_check.setToolTip(
            "默认关闭；勾选后请求会附带 think 参数，允许模型输出思考内容。"
            "模型不支持时可能忽略，是否生效由模型决定；思考过程会额外消耗 token，建议同时调大「最大返回 Token」"
        )
        form.addRow("", self.enable_thinking_check)

        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(1, 600)
        self.timeout_spin.setValue(int(cfg["timeout"]))
        self.timeout_spin.setSuffix(" 秒")
        form.addRow("超时", self.timeout_spin)

        self.max_tokens_spin = QSpinBox()
        self.max_tokens_spin.setRange(1, 32768)
        self.max_tokens_spin.setValue(int(cfg["max_tokens"]))
        self.max_tokens_spin.setToolTip(
            "单次请求允许模型返回的最大 token 数；开启 think 后思考过程也计入该额度，建议至少 4096"
        )
        form.addRow("最大返回 Token", self.max_tokens_spin)

        self.temperature_spin = QDoubleSpinBox()
        self.temperature_spin.setRange(0.0, 2.0)
        self.temperature_spin.setDecimals(2)
        self.temperature_spin.setSingleStep(0.05)
        self.temperature_spin.setValue(float(cfg["temperature"]))
        form.addRow("温度", self.temperature_spin)

        self.retry_temperature_spin = QDoubleSpinBox()
        self.retry_temperature_spin.setRange(0.0, 2.0)
        self.retry_temperature_spin.setDecimals(2)
        self.retry_temperature_spin.setSingleStep(0.05)
        self.retry_temperature_spin.setValue(float(cfg["retry_temperature"]))
        form.addRow("重试温度", self.retry_temperature_spin)

        hint = QLabel("配置保存在 config/ai_settings.json；识别时截图当前帧并交给模型分析，结果写入状态日志。")
        hint.setStyleSheet("color: #888; font-size: 11px;")
        hint.setWordWrap(True)
        form.addRow("", hint)

        root.addWidget(group)

        prompt_group = QGroupBox("提示词")
        prompt_form = QFormLayout(prompt_group)
        prompt_form.setLabelAlignment(Qt.AlignRight | Qt.AlignTop)
        prompt_form.setHorizontalSpacing(12)
        prompt_form.setVerticalSpacing(8)

        self.analyze_prompt_edit = QPlainTextEdit(cfg["analyze_prompt"])
        self.analyze_prompt_edit.setPlaceholderText("完整提示词文本，截图作为图片附件随提示词发送；清空并保存后恢复默认")
        self.analyze_prompt_edit.setMinimumHeight(72)
        prompt_form.addRow("识别提示词", self.analyze_prompt_edit)

        self.match_prompt_edit = QPlainTextEdit(cfg["match_prompt"])
        self.match_prompt_edit.setPlaceholderText(
            "变量 {analysis}=识别结果，{hint}=补充线索，{scenes}=候选场景列表；清空并保存后恢复默认"
        )
        self.match_prompt_edit.setMinimumHeight(120)
        prompt_form.addRow("匹配提示词", self.match_prompt_edit)

        root.addWidget(prompt_group)
        root.addStretch(1)

        self.api_url_edit.textChanged.connect(self._save)
        self.token_edit.textChanged.connect(self._save)
        self.model_edit.textChanged.connect(self._save)
        self.enable_thinking_check.toggled.connect(self._save)
        self.timeout_spin.valueChanged.connect(self._save)
        self.max_tokens_spin.valueChanged.connect(self._save)
        self.temperature_spin.valueChanged.connect(self._save)
        self.retry_temperature_spin.valueChanged.connect(self._save)
        self.analyze_prompt_edit.textChanged.connect(self._save)
        self.match_prompt_edit.textChanged.connect(self._save)

    def _save(self) -> None:
        config.save(
            api_url=self.api_url_edit.text().strip(),
            api_token=self.token_edit.text().strip(),
            model=self.model_edit.text().strip(),
            enable_thinking=self.enable_thinking_check.isChecked(),
            timeout=self.timeout_spin.value(),
            max_tokens=self.max_tokens_spin.value(),
            temperature=self.temperature_spin.value(),
            retry_temperature=self.retry_temperature_spin.value(),
            analyze_prompt=self.analyze_prompt_edit.toPlainText().strip() or DEFAULT_ANALYZE_PROMPT,
            match_prompt=self.match_prompt_edit.toPlainText().strip() or DEFAULT_MATCH_PROMPT,
        )
