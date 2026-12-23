# AirPicker

> 从 Android 实时屏幕框选按钮 / 图标，自动生成 Airtest 模板代码并复制到剪贴板的桌面小工具；同时支持以 Poco 控件树为基准的场景匹配与自动执行动作。
>
> **项目起点：** 在 **PyCharm + Airtest** 的开发模式下，用本工具取代 AirtestIDE 完成截图取码，形成完整的 Airtest 脚本开发闭环——不依赖 AirtestIDE，不写 PyCharm 插件，一个独立 Python 程序即可。

![AirPicker 界面](docs/UI界面参考.png)

> 界面截图为早期版本示意：标题栏样式与工具栏按钮数量以当前运行程序为准（当前工具栏共 10 个按钮，见下方[工具栏参考](#界面与工具栏)）。

---

## 目录

- [项目背景](#项目背景)
- [核心特性](#核心特性)
- [安装](#安装)
- [部署与启动](#部署与启动)
- [使用指南](#使用指南)
- [场景匹配](#场景匹配)
- [Airtest 脚本开发工作流](#airtest-脚本开发工作流)
- [配置参考](#配置参考)
- [故障排查](#故障排查)
- [项目结构](#项目结构)
- [开发](#开发)
- [许可证](#许可证)

---

## 项目背景

在 **Airtest + PyCharm** 模式下编写自动化脚本时，经常需要从 Android 实时屏幕里截取按钮、图标或文字区域，并生成 Airtest 可用的代码：

```python
touch(Template(r"../pics/tpl_login.png"))
```

传统做法是打开 AirtestIDE 截图、框选、复制代码，再切回 PyCharm 粘贴。如果希望**整个过程都留在 PyCharm 开发流里**，就需要一个独立的小工具。

AirPicker 就是为此设计的，核心闭环：

```text
运行 AirPicker
  → 连接 Android 设备并实时投屏
  → 鼠标框选目标区域
  → 保存原图分辨率的模板图片
  → 自动生成 Airtest Template / touch / swipe 代码
  → 复制到剪贴板
  → 在 PyCharm 的脚本中 Ctrl+V 粘贴
```

它解决的是「取码」这一环，让你无需在 IDE 之间来回切换。

---

## 核心特性

- **实时投屏**：默认使用 scrcpy 5.0.1 原生 H.264 视频流（内置 server + PyAV 解码）取帧，触控仍走 Airtest `MINITOUCH`。画面静止或流中断时自动重连 scrcpy，连续失败则回退 MINICAP 截图，恢复后自动切回；抓帧默认 30 FPS，窗口缩放不影响裁剪精度（按原图分辨率保存）。可在 `config/settings.json` 的 `scrcpy.enabled` 关闭视频流。
- **鼠标模拟设备操作**：默认模式下，单击 = 点击设备，拖拽 = 滑动设备，坐标按设备原图换算。
- **框选模板**：拖拽框选 → 保存 `pics/tpl_时间戳.png` → 生成 `Template(...)` 并复制到剪贴板。
- **取点 / 滑动取码**：单击获取坐标、拖拽生成 `swipe(...)`，回写表达式完全可配置。
- **设备按键**：工具栏提供返回、主页按钮，直接向设备下发按键。
- **全屏截图**：点击相机按钮按设备原图分辨率保存整屏 PNG 到独立目录，画面闪光 + 绿色提示确认。
- **悬浮工具栏**：黑色面板 + 白色线性图标，默认以独立窗口浮在画面右上角，可鼠标拖拽、可横竖切换、可设为固定到画面上方；带悬停 / 按下 / 刷新旋转动画。
- **场景匹配**：以 Poco 控件树为基准管理多个场景，软化 Jaccard 相似度匹配（结构特征精确、文本内容模糊，全程本地计算），每次匹配打印 Top5 相似度；达阈值可自动执行场景动作。
- **连接自愈**：ADB 连接失败时自动强制结束 `adb.exe` 并重启 ADB Server 重试一次。
- **设置持久化**：Android 连接参数、自动连接、工具栏方向 / 停靠、资源 / 项目目录、回写表达式、窗口大小等保存在 `config/settings.json`；场景相关设置独立保存在 `config/scene_settings.json`。

![工具栏参考](docs/工具栏参考.png)

---

## 安装

### 环境要求

| 项目 | 要求 |
| --- | --- |
| 操作系统 | Windows（剪贴板功能依赖系统） |
| Python | >= 3.10 |
| 包管理 | [uv](https://docs.astral.sh/uv/)（推荐） |
| Android 设备 | 开启 USB 调试，并已通过 `adb devices` 验证 |

依赖清单见 `pyproject.toml`：

- `airtest>=1.3`
- `opencv-python>=4.8`
- `pillow>=10`
- `pyperclip>=1.9`
- `pyside6>=6.12.0`
- `av`（PyAV，scrcpy H.264 解码）

### 1. 安装 uv

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

其他平台见 [uv 官方安装文档](https://docs.astral.sh/uv/getting-started/installation/)。

### 2. 获取源码并安装依赖

```bash
git clone https://github.com/Qr1mln/AirPicker.git AirPicker
cd AirPicker
uv sync
```

`uv sync` 会按 `uv.lock` 创建 `.venv` 并安装全部依赖。

> 不使用 uv 也可以：`python -m venv .venv` 后 `pip install -r requirements.txt`。
> 注意 `requirements.txt` 未锁定 PySide6，建议使用 uv 以获得可复现环境。

### 3. 设备端准备

1. 手机开启「开发者选项」→「USB 调试」。
2. 用 USB 连接电脑，授权调试。
3. 验证设备可见：

```bash
adb devices
```

输出中应出现设备序列号且状态为 `device`（不是 `unauthorized` / `offline`）。

多设备时，在设置弹窗「设备连接」页填写目标设备序列号（保存到 `config/settings.json` 的 `connection.serial`）。

### 4. 验证安装

```bash
uv run python -c "import airtest, cv2, PySide6, pyperclip, av; print('依赖 OK')"
```

---

## 部署与启动

AirPicker 是本地桌面工具，无需服务端部署，「部署」即完成上面的环境安装与设备连接后启动程序。

### 方式一：命令行启动

```bash
uv run python -m airpicker
```

### 方式二：PyCharm 启动（期初推荐）

这正是本项目最初的使用方式：

1. 用 PyCharm 打开项目根目录。
2. 将项目解释器设置为 `.venv/Scripts/python.exe`（`Settings → Project → Python Interpreter → Add Interpreter → Existing`）。
3. 右键项目根目录的 `main.py` → `Run 'main'`。

`main.py` 只是把项目根目录加入 `sys.path` 后调用 `airpicker.__main__.main()`，等价于命令行的 `python -m airpicker`。

启动后先显示主界面，控制台输出：

```text
[信息] AirPicker 已启动，暂不连接设备；可在设置中连接或开启自动连接
[信息] 未连接设备，可在设置中连接或开启自动连接
```

窗口中央提示「未连接设备」。点击齿轮打开设置 → 「设备连接」→「连接设备」即可连接；勾选「启动界面加载完成后自动连接设备」后，下次启动会在界面加载完成时自动尝试连接（后台执行，不阻塞界面）。连接成功后控制台输出类似：

```text
[信息] 正在连接设备：...
[scrcpy] 视频流已启动（设备）
设备连接成功（scrcpy 5.0.1 视频流 + MINITOUCH 触控）
[信息] 设备屏幕：1080 x 2400
[信息] 默认模式：单击=点击设备，拖拽=滑动设备；工具栏可切换框选 / 取点
```

若 scrcpy 视频流启动失败，会自动回退 MINICAP 截图并给出提示；连接状态显示对应方式。画面右上角为可拖拽的悬浮工具栏。

### 可选：打包为独立 exe

项目当前以源码方式运行。若需脱离 Python 环境分发，可用 PyInstaller 自行打包（需额外安装）：

```powershell
uv pip install pyinstaller
uv run pyinstaller --noconfirm --onefile --windowed main.py -n AirPicker
```

生成物在 `dist/AirPicker.exe`。首次打包建议保留 `--console` 便于查看连接日志，调试通过后再改为 `--windowed`。

---

## 使用指南

### 连接设备

程序启动时不连接设备。点击工具栏齿轮打开设置，切换到「设备连接」页；也可以直接点工具栏的连接按钮，按当前配置立即连接：

- **连接设置**：显示当前状态并提供「连接设备」/「断开」按钮；连接过程在后台线程执行，界面不会卡住。断开会停止投屏并释放 Airtest 的推流 / 触控资源，画面回到「未连接设备」提示。勾选「启动界面加载完成后自动连接设备」后，每次启动都会在界面加载完成后自动尝试连接（勾选即时保存到 `config/settings.json`）。
- **Android 连接参数**：按 Airtest 的 Android URI 协议配置，界面只展示 Android。可填设备序列号、ADB 地址 / 端口、`adb_path`；下方实时显示最终连接 URI，例如：

```text
Android://127.0.0.1:5037/emulator-5554
```

连接方式固定为 Airtest 默认组合（`MINICAP` + `MINITOUCH` + `YOSEMITEIME` + `MINICAPORI`），URI 不再携带方式参数。画面默认走 scrcpy 视频流，截图能力由 `services/device.py` 在连接前预部署 MINICAP 保障。

连接参数与自动连接开关都是**修改即保存**，改完直接点「连接设备」即使用当前参数，无需先点「确定」。

未连接时，返回 / 主页、鼠标触控 / 滑动会给出提示，不会报错退出。

### 界面与工具栏

窗口主体是 Android 实时画面，悬浮工具栏共 **10 个按钮**：

| 按钮 | 作用 |
| --- | --- |
| 强制刷新（双弧循环箭头） | 视觉反馈动画（图标旋转 360°），不执行设备操作 |
| 连接 / 断开（两端节点切换） | 单一按钮：未连接时显示连通图标，点击连接；已连接时显示断线图标，点击断开（停止投屏并释放 Airtest 资源） |
| 返回（左箭头） | 向设备下发返回键 |
| 主页（房子） | 向设备下发 Home 键 |
| 截图（相机） | 保存全屏原图到截图目录，画面闪光提示 |
| 设置（八齿齿轮） | 打开设置弹窗 |
| 取点（准星） | 进入取点模式 |
| 框选（四角框） | 进入框选模板模式 |
| 滑动（斜向箭头） | 进入滑动取码模式 |
| 场景（层级控件树） | 显示 / 隐藏右侧场景面板 |

工具栏默认以独立窗口浮在画面右上角，可用鼠标拖拽移动；在设置中可切换横 / 竖方向，或设为「固定到实时画面上方」（固定后不再自由拖动）。

### 默认模式：鼠标模拟触控

启动后即处于默认模式：

- **左键单击** → 向设备发送点击；
- **左键按住拖拽** → 向设备发送滑动。

坐标按设备原图分辨率换算，窗口缩放不影响准确性。

### 框选模板

1. 点击工具栏「四角框」进入框选模式。
2. 在画面上按住左键拖拽出目标区域。
3. 松开鼠标后自动完成：
   - 原图分辨率裁剪结果保存到资源目录（默认 `pics/tpl_时间戳.png`）；
   - 控制台打印 `Template(...)` 与 `touch(Template(...))`；
   - 代码复制到剪贴板；
   - 自动回到默认模式。
4. 框选过程中按**右键**取消。

生成内容由「模板回写表达式」决定，默认：

```python
Template(r"{path}", record_pos=({rx}, {ry}), resolution=({rw}, {rh}))
```

### 全屏截图

点击工具栏「相机」按钮即可保存当前整屏画面：

- 按设备原图分辨率保存，不裁剪、不缩放；
- 保存目录在设置的「截图目录」中单独配置，与模板「资源目录」互不影响；
- 命名规则可选 **随机**（默认）或 **序号**，两种模式各用表达式配置；设置里按当前截图类型只显示对应的一条表达式，输入框下方实时显示下一个文件名预览；
- 可用变量：`{date}`=年月日、`{time}`=时分秒、`{datetime}`=年月日_时分秒、`{ms}`=毫秒、`{random}`=三位随机数；
- 序号表达式用 `{0000}` 表示 4 位补零（0 的个数即位数），`{seq}` 表示不加零的序号，每次加 1、重启续号；
- 序号模式下设置里显示「当前计数」输入框和「重置计数」按钮：重置后从 0 开始，若生成的文件名已存在就自动 +1 直到可用，不会删除或覆盖旧截图；
- 默认随机表达式 `screen_{datetime}_{ms}`（保持原命名方式），默认序号表达式 `screen_{0000}`；
- 保存后画面会白色闪光并显示绿色「截图已保存」提示，控制台同时打印文件路径。

### 获取坐标

1. 点击「准星」进入取点模式，此时触控 / 滑动**失效**。
2. 单击画面 → 复制坐标并自动回到默认模式。
3. 右键取消。

默认格式为 `({x}, {y})`，可在设置中改为 `[{x},{y}]` 等任意组合。

### 滑动取码

1. 点击「斜向箭头」进入滑动模式，此时触控 / 滑动**失效**。
2. 从起点拖拽到终点，松开后生成 `swipe(...)` 代码并复制，自动回到默认模式。
3. 右键取消。

默认格式为 `swipe(({x1}, {y1}), ({x2}, {y2}))`。

### 设置弹窗

点击齿轮按钮打开，可配置：

| 设置项 | 说明 |
| --- | --- |
| 连接状态 / 连接设备 | 显示当前连接状态；点击按钮在后台连接设备 |
| 启动界面加载完成后自动连接设备 | 开启后每次启动自动尝试连接，默认关闭 |
| 设备序列号 | 留空自动选择唯一设备，多设备填序列号 |
| ADB 地址 / 端口 | 默认 `127.0.0.1:5037` |
| `adb_path` | 高级项，留空使用 Airtest 自带 adb |
| 连接 URI | 只读预览，按上方参数实时更新 |
| 工具栏方向 | 横 / 竖排布；另可切换独立窗口 / 固定到画面上方 |
| 资源目录 | 模板图片保存目录，默认项目 `pics/` |
| 截图目录 | 全屏截图保存目录，与资源目录独立，默认项目 `screenshots/` |
| 截图类型 | 随机（默认）或序号，决定下方显示哪条表达式 |
| 命名表达式 | 随机模式默认 `screen_{datetime}_{ms}`；序号模式默认 `screen_{0000}`（`{0000}` 补零、`{seq}` 递增）；下方实时预览文件名 |
| 当前计数 / 重置计数 | 仅序号模式显示；可直接改起始计数，点「重置计数」从 0 重新开始（旧文件保留） |
| 项目目录 | 生成模板相对路径的基准目录，默认项目 `scripts/` |
| 坐标回写表达式 | 变量 `{x}` `{y}` |
| 模板回写表达式 | 变量 `{path}` `{name}` `{rx}` `{ry}` `{rw}` `{rh}` |
| 滑动回写表达式 | 变量 `{x1}` `{y1}` `{x2}` `{y2}` |
| 锁定画面比例 | 画面在显示区内等比缩放（比例不符处留黑边）；取消则拉伸填满画面区 |
| 窗口大小 | 自动记忆，下次启动恢复 |
| 场景设置（独立页） | 相似度阈值、层级路径特征、dump 深度、两个子窗口显隐，见[场景匹配](#场景匹配) |

所有主设置保存到 `config/settings.json`，场景设置保存到 `config/scene_settings.json`；文件缺失或损坏时自动回退默认值。

---

## 场景匹配

点击工具栏「场景」按钮显示右侧「场景配置」和「状态日志」两个停靠面板。场景以 Poco 控件树为匹配基准，所有计算都在本地完成，不访问网络。

### 添加 / 编辑场景

点击「+ 添加场景」打开编辑器：

- **名称**：新增时默认填 `广告场景N`（N 自动递增，避开已有编号）；
- **图片**：点击「截图」抓取当前设备画面作为预览；
- **采集操作**（同一行）：截图 → 刷新控件树 → 采集为基准 → 清除图片，右侧显示基准控件树节点数；
- **动作**：每行一条，提供 `插入 touch` / `插入 swipe` / `插入 keyevent` / `插入 sleep` 四个按钮；前三个插入参数留空的骨架，keyevent 默认 `keyevent("BACK")`；

动作语法（每行一条，参数未填的骨架不会报格式错误）：

```text
touch((540, 1200))
swipe((540, 1500), (540, 600))
swipe((540, 1500), (540, 600), duration=0.5)
keyevent("BACK")
sleep(0.5)
```

`sleep(0.5)` 表示延迟 **0.5 秒**（支持小数），只等待不下发设备。若后面还有动作，会再叠加动作间默认 0.3 秒的间隔。

### 匹配与执行

- 点击「匹配场景」：dump 当前控件树，与各场景基准计算软化 Jaccard 相似度——结构特征（`id` / `type` / `path`）精确匹配，控件文本内容按字符相似度模糊匹配并折算计入得分，**无论是否达到阈值都会打印 Top5 相似度榜单**，达阈值的条目标注 `[达标]`，命中时额外列出内容近似明细。
- 勾选「匹配后执行动作」后，达到阈值时自动执行排名第一场景的动作。
- 「▶ 开始 / ■ 停止」可按设定间隔（默认 2000 ms）循环执行匹配。
- 相似度阈值 / 内容相似度门槛 / 层级路径特征 / dump 深度在设置弹窗「场景」页调整，修改即保存。

### 场景配置存储

每个场景自包含在 `config/scenes/NNN/` 目录：

```text
config/scenes/001/scene.json   名称与特征描述
config/scenes/001/image.png    预览图（可选）
config/scenes/001/dump.json    Poco 控件树基准（可选）
config/scenes/001/action.py     动作代码（可选）
```

---

## Airtest 脚本开发工作流

这是项目期初确立、也是推荐的开发方式：

**第 1 步：启动 AirPicker**

按上文「方式二：PyCharm 启动」运行 `main.py`，确认实时投屏正常。

**第 2 步：在设备上打开目标页面**

例如 App 的登录页，让按钮出现在投屏画面中。

**第 3 步：框选目标，自动生成代码**

点击工具栏「四角框」，框选登录按钮，松开后代码已进入剪贴板：

```python
Template(r"../pics/tpl_20250101_123456_789.png", record_pos=(0.12, -0.34), resolution=(1080, 2400))
```

**第 4 步：在 PyCharm 中粘贴**

切回 PyCharm，在你的 Airtest 测试脚本中 `Ctrl+V`（脚本可放在任意位置，例如工程根目录的 `test_case.py`）：

```python
from airtest.core.api import *

connect_device("Android:///")
touch(Template(r"../pics/tpl_20250101_123456_789.png", record_pos=(0.12, -0.34), resolution=(1080, 2400)))
assert_exists(Template(r"../pics/tpl_success.png", record_pos=(0.0, 0.2), resolution=(1080, 2400)))
```

**第 5 步：运行脚本验证**

直接在 PyCharm 中运行该脚本，Airtest 会连接设备并执行点击 / 断言。

**第 6 步：迭代**

识别失败时，回到 AirPicker 重新框选一张更清晰的模板（避免背景干扰、尽量贴近按钮边缘），粘贴替换即可。

> 若模板路径与脚本不在同一目录，先在设置里把「项目目录」指向你的 Airtest 工程根目录，生成的相对路径就会以它为基准。

---

## 配置参考

### `airpicker/core/constants.py`

适合修改后重启生效的底层参数：

| 常量 | 说明 | 默认值 |
| --- | --- | --- |
| `MINICAP_QUALITY` | MINICAP 画质（1~100） | `100` |
| `MAX_W` / `MAX_H` | 窗口最大宽高 | `1280` / `1200` |
| `DISPLAY_SHARPEN` | 显示锐化 | `True` |
| `FPS` | 投屏帧率 | `30` |
| `COPY_MODE` | `template` 生成 `Template(...)`；`touch` 生成 `touch(Template(...))` | `"template"` |
| `MIN_SELECT` | 框选最小尺寸（像素） | `4` |
| `TAP_SLOP` | 鼠标位移小于该值视为点击，否则视为滑动 | `6` |
| `SWIPE_DURATION` | 模拟滑动持续时间（秒） | `0.3` |

> 设备连接参数统一放在 `config/settings.json` 的 `connection` 段，在设置弹窗「设备连接」页配置。

### 回写表达式变量

| 表达式 | 可用变量 |
| --- | --- |
| 坐标 | `{x}` `{y}` |
| 模板 | `{path}`（相对项目目录） `{name}`（文件名） `{rx}` `{ry}`（记录位置） `{rw}` `{rh}`（分辨率） |
| 滑动 | `{x1}` `{y1}` `{x2}` `{y2}` |

---

## 故障排查

### `ADB devices not found` / 连接失败

发起连接后（手动点击或自动连接），程序会先打印首次失败原因，然后**自动强制结束所有 `adb.exe`、重启 ADB Server 并重试一次**：

```text
[警告] 首次连接失败：ADB devices not found
[信息] 正在强制结束 adb.exe 并重新连接...
[信息] 强制重启 adb 后连接成功
```

仍失败时请检查：

1. **ADB server 端口**：设置「设备连接」页的 ADB 端口默认是 `5037`。若误填成 `5555`（模拟器调试端口），就会出现 `ADB devices not found` / `device not ready`；网络模拟器应把 `127.0.0.1:5555` 填在「设备序列号」里，端口保持 5037（必要时先执行 `adb connect 127.0.0.1:5555`）。
2. USB 调试是否开启、弹窗是否点了「允许」；
3. `adb devices` 能否看到设备且状态为 `device`；
4. 模拟器是否已启动完成（设备未就绪时程序会跳过 ADB 重启，避免无效杀进程）；
5. 是否有其他工具占用 ADB（重启会结束所有 `adb.exe`，包括 AirtestIDE 的；30 秒内不会重复重启）。

程序会按失败原因给出针对性提示，不再一律建议改 MINICAP。

### scrcpy 视频流中断 / 画面卡住

画面默认走 scrcpy 视频流。流中断时解码线程会自动尝试重连，连续失败时日志提示：

```text
[画面] 实时视频流中断，已回退 MINICAP 截图：scrcpy 解码线程已停止
```

此时画面自动切到 MINICAP 继续更新，scrcpy 恢复后再自动切回。若日志出现 `[信息] 连续截图失败，已降频等待设备恢复`，说明 MINICAP 也取不到画面，需检查设备 / ADB 连接。若希望完全关闭视频流，在 `config/settings.json` 把 `scrcpy.enabled` 设为 `false`。

### 模板路径不对

生成的相对路径以「项目目录」为基准。若粘贴到 Airtest 工程后提示找不到图片，检查设置里的「项目目录」是否指向该工程根目录，以及「资源目录」中的图片是否确实存在。

### 窗口画面卡顿

把 `airpicker/core/constants.py` 的 `FPS` 降到 20；确认 `DISPLAY_SHARPEN` 是否必要；或在 `config/settings.json` 关闭 `scrcpy.enabled` 改用 MINICAP 截图对比。

### 设备断开时日志刷屏

关闭模拟器 / 断开设备后不再逐帧打印「截图异常」：首次异常提示一次，连续失败 3 次即暂停预览，之后每 2 秒静默探测设备，恢复后自动继续。

### 剪贴板失败

`pyperclip` 异常时，代码仍会打印在控制台，可手动复制。

---

## 项目结构

```text
AirPicker/
├── main.py                             PyCharm 入口
├── config/                             配置目录
│   ├── settings.json                   界面与路径设置
│   ├── settings.example.json           脱敏配置模板
│   ├── scene_settings.json             场景匹配设置
│   └── scenes/                         场景目录（每个场景自包含）
│       └── NNN/                        001/、002/ …
│           ├── scene.json              名称与特征描述
│           ├── image.png               预览图（可选）
│           ├── dump.json               Poco 控件树基准（可选）
│           └── action.py               动作代码（可选）
├── pyproject.toml / uv.lock             uv 项目元数据与锁定依赖
├── airpicker/                           Python 包
│   ├── __init__.py                     包入口
│   ├── __main__.py                     启动入口（python -m airpicker）
│   ├── core/                           纯逻辑与配置（无 Qt）：常量 / 连接 URI / 设置 / 截图命名 / 帧数学 / Poco 树 / 相似度 / 动作解析 / 设置存储
│   ├── ui/                             界面层：主窗口 / 实时画面控件 / 抓帧线程 / 预览 Mixin / 窗口几何 / Qt 图像适配
│   ├── services/                       服务层：设备连接 / ADB 自愈 / scrcpy 视频流 / 模板保存 / 后台线程基类
│   ├── interactions/                   交互 Mixin（模式 / 手势 / 框选 / 取点 / 按键 / 截图）
│   ├── toolbar/                        悬浮工具栏（图标 / 按钮 / 面板 / 设置弹窗）
│   └── scene/                          场景匹配扩展（面板 / 编辑器 / 卡片 / 自动循环 / 状态）
├── docs/                               设计文档与界面参考图
│   ├── Air_Picker_MVP.md               项目 MVP 规划（期初设计）
│   ├── UI界面参考.png                  界面参考（早期版本示意）
│   └── 工具栏参考.png                  当前工具栏按钮与图标
├── scripts/                            默认相对路径基准目录（按需生成）
├── pics/                               默认模板图片目录（按需生成）
└── logs/                               Airtest 日志（运行时生成）
```

---

## 开发

代码按职责分层：

- `airpicker/core/`：纯逻辑与配置层，不依赖 Qt，可直接单测（常量、连接 URI、设置读写、帧数学、Poco 节点解析、Jaccard 相似度、动作语法、截图命名）；
- `airpicker/ui/`：依赖 Qt 的界面层（主窗口、实时画面控件、抓帧线程、预览 Mixin、窗口几何、图像适配）；
- `airpicker/services/`：设备连接、ADB 自愈、scrcpy 视频流、模板保存与后台线程基类；
- `airpicker/interactions/`：鼠标交互 Mixin（模式 / 手势 / 框选 / 取点 / 按键 / 截图），由主窗口多重继承接入；
- `airpicker/toolbar/`：悬浮工具栏 UI 与设置弹窗；
- `airpicker/scene/`：场景匹配扩展（通过 `SceneAddon` 挂载，不侵入主窗口）；
- `tests/`：单元测试（覆盖连接参数、设置持久化、命名表达式、动作解析、控件树匹配、坐标换算、窗口几何等模块）。

新增交互能力时，建议新建一个 Mixin 放入 `interactions/`，并在 `airpicker/ui/main_window.py` 的 `MainWindow` 继承列表中接入；纯计算逻辑优先放进 `core/`，依赖 Qt 的显示逻辑放进 `ui/`。

运行测试与提交前检查：

```bash
pytest                        # 运行单元测试
ruff check airpicker tests    # 代码检查
```

贡献流程与代码约定见 [CONTRIBUTING.md](CONTRIBUTING.md)；显著变更记录于 [CHANGELOG.md](CHANGELOG.md)。

---

## 许可证

本项目以 [MIT License](LICENSE) 开源。项目依赖的 Airtest、PySide6、OpenCV 等分别遵循各自的开源许可证，使用时请遵守其条款。
