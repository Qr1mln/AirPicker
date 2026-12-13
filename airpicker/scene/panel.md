# airpicker/scene/panel.py

> 场景面板：场景配置 / 状态日志两个可停靠面板。

控件树的展示与采集放在「编辑场景」对话框内，主界面不再单独占用一个面板。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[ScenePanel 构造] --> B[_create_docks 创建场景与日志停靠窗]
    B --> C[_build_scene_pane 构建场景列表]
    B --> D[_build_log_pane 构建日志区]
    C --> E[操作场景 增删改与执行]
    D --> F[append_log 追加日志]
    F --> G[_insert_log_text 插入文本]
    G --> H[_rerender_logs 按字段重绘]
    I[_on_match_execute_toggled] --> J[切换匹配后自动执行]
    K[set_visible_all] --> L[控制面板显示隐藏]
```
