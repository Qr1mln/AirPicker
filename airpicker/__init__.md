# airpicker/__init__.py

> AirPicker：Android 投屏取码工具。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[导入 airpicker 包] --> B[从 constants 读取 ROOT]
    B --> C[设置 __version__]
    C --> D[导出 ROOT 与 __version__]
```
