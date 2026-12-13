# airpicker/core/action_spec.py

> 场景动作语法解析（纯逻辑，无 Qt / 设备依赖）。

支持每行一条：
    touch((540, 1200))
    swipe((540, 1500), (540, 600))
    swipe((540, 1500), (540, 600), duration=0.5)
    keyevent("HOME")
    sleep(0.5)          # 延迟 0.5 秒，不调用设备

## 执行逻辑流程图

```mermaid
flowchart TD
    A[输入动作脚本文本] --> B[parse_actions 逐行拆分]
    B --> C[跳过空行与注释行]
    C --> C2[跳过参数未填的插入骨架]
    C2 --> D[解析每行 Action 名称与参数]
    D --> E[生成动作列表]
    E --> F[dispatch_command 分发执行]
    F --> G{动作类型}
    G -- touch/swipe --> H[调用设备触控]
    G -- sleep --> I[等待指定时长]
    G -- 其他 --> J[对应处理分支]
    H --> K[返回执行结果]
    I --> K
    J --> K
```
