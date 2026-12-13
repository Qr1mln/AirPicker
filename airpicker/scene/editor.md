# airpicker/scene/editor.py

> 场景编辑对话框与入口（Poco 模式）。

保留原版的图片预览（自适应缩放、双击看大图、选择/清除），
控件树的展示与采集也在本对话框内完成。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[SceneEditorDialog 打开编辑器] --> B[_load_pixmap 加载底图]
    B --> C[_refresh_preview 刷新预览]
    C --> D[双击图片或按钮操作]
    D --> E[_snap_screenshot 从屏幕截图]
    D --> F[_show_full_image 查看大图]
    G[_on_dump 抓取控件树] --> H[_on_tree_updated 填充树视图]
    I[_on_capture 选取控件特征] --> J[更新场景描述文本]
    K0[插入 touch/swipe/keyevent/sleep 按钮] --> K1[_insert_action 插入参数留空的骨架并定位光标]
    K[_validate 校验必填字段] --> L[build_result 生成场景数据]
    L --> M[保存并关闭对话框]
```
