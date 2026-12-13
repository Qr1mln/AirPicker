# airpicker/settings.py

> 应用设置持久化：config/settings.json。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[load_settings 读取配置] --> B[read_settings 读 JSON]
    B --> C[_normalize 逐字段校验合并默认]
    C --> D[返回配置字典]
    E[各 get_xxx 访问器] --> F[从字典读取具体字段]
    F --> G[类型转换与兜底]
    H[各 save_xxx 修改器] --> I[_update 更新内存字典]
    I --> J[_write_settings 原子写回文件]
    K[connection 与 scrcpy 段] --> L[由 normalize_connection 单独校验]
```
