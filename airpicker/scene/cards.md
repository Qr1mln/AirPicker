# airpicker/scene/cards.py

> 场景卡片列表：渲染、增删改排序与动作执行（基准树由控件树面板采集）。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[_refresh_scene_list 刷新列表] --> B[load_scenes 读取场景配置]
    B --> C[_make_scene_card 逐条生成卡片]
    C --> D[_load_scene_pixmap 加载缩略图]
    D --> E[绑定编辑 执行 删除 移动按钮]
    F[run_scene_actions 点击执行] --> G[_execute_scene 后台执行动作]
    G --> H[_on_action_finished 完成回调]
    G --> I[_on_action_failed 失败日志]
    J[_add_scene 新增] --> K[弹出编辑器保存]
    L[_delete_scene 删除] --> M[移除配置并刷新]
```
