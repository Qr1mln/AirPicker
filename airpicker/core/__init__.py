# -*- coding: utf-8 -*-
"""纯逻辑层：不依赖 PySide6，可独立测试与复用。"""
from .action_spec import Action, dispatch_command, parse_actions
from .image_math import fit_frame, to_bgr
from .poco_tree import NodeInfo, connect_poco, dump_timed, iter_tree, node_info
from .similarity import compare, extract_features, jaccard, match_scene

__all__ = [
    "to_bgr", "fit_frame",
    "NodeInfo", "connect_poco", "dump_timed", "iter_tree", "node_info",
    "extract_features", "jaccard", "compare", "match_scene",
    "Action", "parse_actions", "dispatch_command",
]
