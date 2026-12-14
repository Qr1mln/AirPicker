# airpicker/scene/config.py

> 场景模块独立配置：读写 `config/scene_settings.json` 与 `config/scenes/NNN/`。

每个场景自包含在一个编号目录内：

```text
config/scenes/001/scene.json   名称、特征描述、独立阈值 threshold（可选）等元数据
config/scenes/001/image.png    预览图（可选）
config/scenes/001/dump.json    Poco 控件树基准（可选）
config/scenes/001/action.py    动作代码（可选）
```

内存中的场景字典仍为 `{name, feature, image, tree, action, threshold, _file}`：
`image` 由 `image.png` 转成 data URL，`tree` 由 `dump.json` 载入，`action` 由 `action.py` 载入；`threshold` 为 None 表示跟随 scene_settings.json 的默认阈值。旧版单文件 `config/scenes/NNN.json` 仍可读取，下次保存时自动迁移为目录结构。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[load 读取场景设置] --> B[_normalize 校验字段]
    B --> C[load_scenes 遍历 scenes/NNN 目录]
    C --> D[读 scene.json 元数据]
    D --> E[读 image.png 转 data URL]
    E --> F[读 dump.json 载入控件树]
    F --> G[读 action.py 载入动作代码]
    H[save_scenes 写回] --> I[按编号建场景目录]
    I --> J[拆写 scene.json / image.png / dump.json / action.py]
    J --> K[清理多余旧目录与旧单文件]
```
