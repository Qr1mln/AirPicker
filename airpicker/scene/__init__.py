# -*- coding: utf-8 -*-
"""场景模块：以 Poco 控件树为基准的场景匹配。

通过 SceneAddon 挂载到主窗口，不侵入原有代码。
"""
from .addon import SceneAddon
from .log_settings_tab import SceneLogSettingsTab
from .settings_tab import SceneSettingsTab

__all__ = ["SceneAddon", "SceneSettingsTab", "SceneLogSettingsTab"]
