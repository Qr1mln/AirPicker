# airpicker/core/settings_store.py

> JSON 设置文件通用读写：默认值深拷贝、容错解析与落盘。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[read_settings 读取配置] --> B{文件存在?}
    B -- 否 --> C[返回默认配置副本]
    B -- 是 --> D[json 解析文件内容]
    D -- 解析失败 --> C
    D -- 成功 --> E[与默认值合并]
    E --> F[_normalize 回调逐字段校验]
    F --> G[返回兜底后的配置]
    H[write_settings 写入配置] --> I[写入同目录临时文件]
    I --> J[os.replace 原子替换目标文件]
    J --> K[失败清理临时文件并记日志]
```
