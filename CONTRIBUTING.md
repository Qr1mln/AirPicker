# 贡献指南

感谢关注 AirPicker！欢迎通过 Issue 反馈问题、通过 Pull Request 提交改进。

## 开发环境

```bash
git clone <仓库地址>
cd AirPicker

# 创建虚拟环境（任选其一）
python -m venv .venv
uv venv

# 安装（可编辑模式，含开发依赖）
pip install -e .
```

## 运行与测试

```bash
# 启动应用（或 pip 安装后直接运行 airpicker）
python -m airpicker

# 运行单元测试
pytest

# 代码检查
ruff check airpicker
```

## 目录结构

```
airpicker/              主包
├── __main__.py         启动入口（python -m airpicker）
├── main_window.py      主窗口（由 interactions/ 下的 Mixin 组合交互能力）
├── toolbar/            悬浮工具栏（widget、图标、设置对话框）
├── interactions/       交互能力 Mixin（连接/手势/截图/框选/设置…）
└── scene/              场景匹配扩展（Poco 控件树基准 + Jaccard，通过 SceneAddon 挂载）
config/                 运行时配置（*.example.json 为脱敏模板，随包分发）
tests/                  单元测试（优先覆盖纯逻辑模块，不依赖 GUI 与真机）
docs/                   设计文档
```

## 代码约定

- **Python ≥ 3.10**，全项目统一 `from __future__ import annotations`，公共函数必须带类型注解。
- **中文 docstring**：模块级、类级、关键函数均使用中文文档字符串，风格与现有代码一致。
- **注释语言**：简体中文注释 + 英文命名（变量、函数、类名用英文）。
- **禁止 print**：运行日志统一使用 `logging`（模块级 `logger = logging.getLogger(__name__)`）。
- **跨模块只引用公开 API**：不导入其他模块的下划线私有成员。
- **配置写入一律走 `config/`**：运行时生成的配置/图片/脚本目录常量统一在 `airpicker/config.py` 定义，禁止散落绝对路径。

## 新增交互 Mixin 的约定

主窗口交互能力通过 Mixin 组合（见 README「开发」章节）。新增 Mixin 时：

1. 在 `airpicker/interactions/` 下新建文件，类名以 `Mixin` 结尾；
2. 在 `main_window.py` 的继承列表中按既有顺序接入；
3. 工具栏按钮回调只调用 Mixin 方法，不在按钮里写业务逻辑。

## 提交规范

- 使用简洁祈使句标题（如 `修复识别线程退出时的空引用`）。
- 涉及设计取舍的改动请在提交正文中说明动机与回退路径。
- 提交前确保 `pytest` 与 `ruff check` 通过。

## 行为准则

请保持友善与建设性。若遇到不当言论，可通过 Issue 联系维护者处理。
