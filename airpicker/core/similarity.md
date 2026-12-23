# airpicker/core/similarity.py

> 控件树相似度（软化 Jaccard）：从控件树提取特征并评分。

特征来源兼容两种格式：
- Poco dump()：节点含 name / payload / children，真实属性在 payload 里。
- UIDump JSON：节点含 class / id / text / children。

噪声过滤：
- 只取 touchable=true 或有 id / text 的节点（丢弃空容器）。
- 文本数字归一化（\d+ → #），消除倒计时 / 计数抖动。
- 忽略 pos / size（动画会变）。

内容相似度匹配：
- id / type / path 结构特征仍精确相等才算命中；
- text: 文本特征改用字符相似度（SequenceMatcher）模糊匹配，相似度达到
  content_threshold 时按相似度系数折算计入交集，避免文案微调导致漏判；
- 文本特征一对一贪心配对，compare 返回 fuzzy_matched 明细供日志展示。

阈值：场景可自带 threshold 覆盖默认阈值，未配置或非法时回退到默认值；
match_from_ranked 按分数降序取第一个达到自身阈值的场景。

## 执行逻辑流程图

```mermaid
flowchart TD
    A[加载场景库 load_library] --> B[遍历场景 JSON]
    B --> C[提取控件特征 extract_features]
    C --> D[normalize_text 归一化文本]
    D --> E[目标控件树与场景逐一 compare]
    E --> F[精确交集 exact = A∩B]
    E --> G[text: 剩余特征两两 text_similarity]
    G --> H{相似度 >= content_threshold?}
    H -- 是 --> I[一对一贪心配对 fuzzy_matched]
    H -- 否 --> J[计入 only_current / only_library]
    F --> K[score = (|exact| + Σ相似度) / |A∪B|]
    I --> K
    K --> L[rank_scenes 按分数降序排名]
    L --> L2[match_from_ranked 取首个达到自身阈值]
    L2 -- 达标 --> M[命中场景]
    L2 -- 未达标 --> N[仍保留 Top5 供日志展示]
```
