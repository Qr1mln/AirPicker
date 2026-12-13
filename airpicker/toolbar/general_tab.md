# airpicker/toolbar/general_tab.py

> 设置弹窗「通用设置」页：排列、目录、截图命名与代码回写表达式。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[GeneralTab 构造] --> B[渲染目录 布局 表达式输入]
    B --> C[_update_previews 生成命名预览]
    D[_browse 选择目录] --> E[更新目录输入并保存]
    F[_on_name_mode_changed] --> G[_reset_seq_counter 重置序号]
    H[_preview_dir] --> I[显示目录示例]
    J[各 getter/setter] --> K[读写 settings 对应字段]
```
