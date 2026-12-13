# airpicker/core/settings.py

> 应用设置持久化：config/settings.json。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[load_settings 读取配置] --> B[read_settings 读 JSON]
    B --> C[_normalize 按统一清洗表逐字段校验]
    C --> D[返回配置字典]
    E[各 get_xxx 访问器] --> F[复用同一清洗表取值]
    H[save_xxx / save_settings] --> I[save_settings 一次读取并合并]
    I --> J[_write_settings 写回文件]
    K[connection 与 scrcpy 段] --> L[connection 合并默认值，scrcpy 逐字段校验]
```
