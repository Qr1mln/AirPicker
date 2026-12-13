# airpicker/ui/__init__.py

> 界面层：主窗口、实时画面、抓帧线程与窗口几何的装配。

本包集中依赖 PySide6 的模块；纯逻辑与配置见 `core/`，设备 I/O 见 `services/`。
具体类请从子模块导入，如 `from airpicker.ui.main_window import MainWindow`。
包初始化只放说明，不聚合导出，避免主窗口相对导入触发循环导入。
