# airpicker/core/similarity.py

> 控件树相似度（Jaccard）：从控件树提取特征并评分。

特征来源兼容两种格式：
- Poco dump()：节点含 name / payload / children，真实属性在 payload 里。
- UIDump JSON：节点含 class / id / text / children。

噪声过滤：
- 只取 touchable=true 或有 id / text 的节点（丢弃空容器）。
- 文本数字归一化（\d+ → #），消除倒计时 / 计数抖动。
- 忽略 pos / size（动画会变）。

阈值：场景可自带 threshold 覆盖默认阈值，未配置或非法时回退到默认值；
match_from_ranked 按分数降序取第一个达到自身阈值的场景。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[加载场景库 load_library] --> B[遍历场景 JSON]
    B --> C[_signature 生成特征签名]
    C --> D[提取控件特征 extract_features]
    D --> E[normalize_text 归一化文本]
    E --> F[目标控件树与场景逐一 compare]
    F --> G[jaccard 计算集合相似度]
    G --> H[按关键 UI 特征加权得分]
    H --> I[rank_scenes 按分数降序排名]
    I --> I2[match_scene 取最高分并判断阈值]
    I2 -- 达标 --> K[命中场景]
    I2 -- 未达标 --> L[仍保留 Top5 供日志展示]
```
