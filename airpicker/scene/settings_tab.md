# airpicker/scene/settings_tab.py

> Poco 场景设置页：两个子窗口独立显示开关、相似度阈值、内容相似度门槛、树路径、dump 深度。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[SceneSettingsTab 构造] --> B[读取 Poco 超时等配置]
    B --> C[渲染输入框]
    C --> D[用户修改参数]
    D --> E[_save 校验并写回 scene_settings.json]
    E --> F[场景 Worker 下次使用新配置]
    L[两个子窗口独立开关] --> M[保存并单独控制面板显隐]
```
