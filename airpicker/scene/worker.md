# airpicker/scene/worker.py

> 场景后台线程：长生命周期持有 Poco 实例，队列驱动 init / dump / match。

Poco 首次初始化约 3~16 秒，且 dump 会阻塞，全部在此线程执行，UI 线程只投递命令。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[SceneWorker.run 后台线程] --> B[Poco 首次初始化耗时3-16秒]
    B --> C[init_poco 完成]
    C --> D{任务队列取任务}
    D -- dump --> E[_do_dump 抓取控件树]
    E --> F[发 dump 结果信号]
    D -- match --> G[_do_match 场景匹配]
    G --> G1[rank_scenes 全量排名]
    G1 --> G2[按场景各自阈值取首个达标场景]
    G2 --> H[发匹配结果信号 含 Top5 及各阈值]
    F --> D
    H --> D
    I[stop 停止] --> J[置停止标志 退出线程]
```
