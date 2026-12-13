# airpicker/__main__.py

> AirPicker 入口：界面先启动，设备连接由设置或自动连接触发。

运行：
    uv run python -m airpicker

## 执行逻辑流程图

```mermaid
flowchart TD
    A[入口 main] --> B[basicConfig 配置日志级别]
    B --> C[创建 QApplication]
    C --> D[构造 MainWindow]
    D --> E[设置窗口图标 APP_ICON]
    E --> F[window.show 显示界面]
    F --> G[QTimer 单槽延迟调用 window.start]
    G --> H[start 启动预览并按配置自动连接]
    H --> I[app.exec 进入 Qt 事件循环]
```
