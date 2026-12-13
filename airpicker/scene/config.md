# airpicker/scene/config.py

> 场景模块独立配置：读写 config/scene_settings.json 与 config/scenes/*.json。

场景以 Poco 控件树作为匹配基准（字段 tree），不再使用截图 / 文本关键词特征。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[load 读取场景设置] --> B[_normalize 校验字段]
    B --> C[load_scenes 遍历 scenes 目录]
    C --> D[读取每个场景 JSON]
    D --> E[decode_image 还原缩略图]
    E --> F[parse_desc 解析场景描述]
    F --> G[_signature 生成特征签名]
    H[save 保存场景] --> I[save_scenes 批量写回]
    I --> J[image_to_data_url 图片转内嵌URL]
    J --> K[原子写入场景文件]
```
