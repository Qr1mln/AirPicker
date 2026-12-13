# airpicker/services/template_store.py

> 模板图片落盘、Airtest 代码生成与剪贴板写入。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[copy_text 复制文本] --> B[写入剪贴板]
    C[save_template 保存模板] --> D[裁剪图片存为 PNG]
    D --> E[按 tpl 表达式生成代码]
    E --> B
    F[copy_swipe 复制滑动代码] --> G[按 swipe 表达式生成]
    G --> B
```
