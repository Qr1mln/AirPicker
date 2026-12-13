# airpicker/core/screenshot_naming.py

> 截图文件名表达式：随机 / 序号两种模式共用同一套占位符。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[render_name 渲染文件名] --> B[识别占位符表达式]
    B --> C{占位符类型}
    C -- 时间戳 --> D[格式化当前时间]
    C -- 序号 --> E[resolve_sequence_number 计算序号]
    C -- 随机 --> F[生成随机串]
    D --> G[替换占位符]
    E --> G
    F --> G
    G --> H[输出最终文件名]
    I[preview_name] --> J[用示例值预览效果]
```
