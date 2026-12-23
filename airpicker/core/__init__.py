# -*- coding: utf-8 -*-
"""纯逻辑层：不依赖 PySide6，可独立测试与复用。

执行逻辑流程图：

```mermaid
flowchart TD
    A[导入 core 包] --> B[暴露纯逻辑子模块]
    B --> C[image_math 图像算法]
    B --> D[action_spec 动作解析]
    B --> E[poco_tree 控件树]
    B --> F[similarity 相似度]
    B --> G[settings_store 设置读写]
    C --> H[无 Qt 依赖 可独立测试复用]
    D --> H
    E --> H
    F --> H
    G --> H
```
"""
from .action_spec import Action, dispatch_command, parse_actions
from .image_math import fit_frame, to_bgr
from .poco_tree import NodeInfo, connect_poco, dump_timed, iter_tree, node_info
from .similarity import (
    DEFAULT_CONTENT_THRESHOLD, compare, effective_threshold, extract_features,
    jaccard, match_from_ranked, match_scene, rank_scenes, scene_thresholds,
    text_similarity,
)

__all__ = [
    "to_bgr", "fit_frame",
    "NodeInfo", "connect_poco", "dump_timed", "iter_tree", "node_info",
    "DEFAULT_CONTENT_THRESHOLD", "extract_features", "jaccard", "compare",
    "text_similarity", "match_scene",
    "effective_threshold", "scene_thresholds", "match_from_ranked",
    "Action", "parse_actions", "dispatch_command",
]
