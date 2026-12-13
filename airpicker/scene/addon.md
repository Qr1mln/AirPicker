# airpicker/scene/addon.py

> 场景模块接入层：worker 生命周期、面板显隐与 Poco dump→匹配→执行流程。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[SceneAddon 挂载] --> B[构造面板与 Worker]
    B --> C[on_device_connected 设备就绪]
    C --> D[_ensure_worker 启动场景线程]
    D --> E[_on_initialized Poco 初始化完成]
    E --> F[start_dump 抓取控件树]
    F --> G[_on_dumped 得到控件树]
    G --> H[更新树视图显示]
    I[start_matching] --> J[匹配场景]
    J --> K[_on_matched 始终打印 Top5 相似度日志]
    K --> L{是否达阈值?}
    L -- 是 --> M[可选执行动作]
    L[toggle 点击场景按钮] --> M[_set_visible 显示或隐藏面板]
```
