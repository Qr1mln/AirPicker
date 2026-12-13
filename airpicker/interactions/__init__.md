# airpicker/interactions/__init__.py

> 主窗口交互能力 Mixin 包。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[导入 interactions 包] --> B[聚合所有交互 Mixin]
    B --> C[DeviceConnectionMixin 连接]
    B --> D[GestureMixin 手势]
    B --> E[SelectionMixin 框选]
    B --> F[CoordPickMixin 取点]
    B --> G[ScreenshotMixin 截图]
    B --> H[InteractionModeMixin 模式]
    B --> I[DeviceKeyMixin 按键]
    C --> J[由 MainWindow 多重继承装配]
    D --> J
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
```
