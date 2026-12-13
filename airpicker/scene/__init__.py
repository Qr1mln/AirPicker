# -*- coding: utf-8 -*-
"""场景模块：以 Poco 控件树为基准的场景匹配。

通过 SceneAddon 挂载到主窗口，不侵入原有代码。


执行逻辑流程图：

```mermaid
flowchart TD
    A[导入 scene 包] --> B[导出 SceneAddon 挂载入口]
    B --> C[导出面板 编辑器 设置页]
    C --> D[导出配置 动作 识别 Worker]
    D --> E[由 SceneAddon 接入 MainWindow]
    E --> F[场景逻辑不侵入原有代码]
```
"""
from .addon import SceneAddon
from .log_settings_tab import SceneLogSettingsTab
from .settings_tab import SceneSettingsTab

__all__ = ["SceneAddon", "SceneSettingsTab", "SceneLogSettingsTab"]
