# AndroidUiautomationPoco 语法速查与实战

> 基于 `pocoui 1.0.94` 本地源码核对，适用于 **Android 原生界面**（第三方 App / 系统界面均可），**无需目标 App 集成 SDK**。
> 对比：`Poco()` / `StdPoco()` 是 SDK/WebSocket 模式，必须目标 App 集成 Poco SDK 才能用。

---

## 1. 两种模式怎么选

| 模式 | 初始化 | 前提 | 速度 | 适用 |
|---|---|---|---|---|
| **AndroidUiautomationPoco** | `AndroidUiautomationPoco()` | 无，自动装 `pocoservice` 到设备 | dump ~0.03~0.5s（首次初始化 3~16s） | 任意原生 App / 系统界面 |
| Poco SDK（WebSocket） | `Poco(agent)` / `StdPoco()` | 目标 App 集成 Poco SDK 并监听 5004 | 毫秒级 | 自己的游戏 / App |

结论：**控制不了目标 App 源码时，只能用 `AndroidUiautomationPoco`。**

---

## 2. 初始化

```python
from airtest.core.api import connect_device
from poco.drivers.android.uiautomation import AndroidUiautomationPoco

# 连设备（serial 来自 settings.json 或命令行）
dev = connect_device("Android:///192.168.3.5:5556")

# 常用初始化：关掉每步截图，避免污染 airtest 报告、拖慢速度
poco = AndroidUiautomationPoco(
    device=dev,
    use_airtest_input=True,       # 用 airtest 的 touch/swipe，兼容性更好；False 则用 pocoservice 的 inputer
    screenshot_each_action=False, # 关键：每步操作默认会 snapshot，关掉
)
```

### 构造参数

| 参数 | 默认 | 说明 |
|---|---|---|
| `device` | `None` | airtest Device 实例；留空用当前默认设备 |
| `using_proxy` | `True` | 用 `adb forward` 连设备（推荐）；`False` 用设备 IP 直连 |
| `force_restart` | `False` | 是否强制重启设备上的 pocoservice |
| `use_airtest_input` | `False` | `True` 用 airtest 输入（minitouch 等），中文输入/兼容性更好 |
| `screenshot_each_action` | `True` | 每步操作后截图（写 airtest 报告用）；demo 里建议 `False` |

### 释放资源（脚本结束时）

```python
poco.stop_running()   # 停止 pocoservice、移除 adb forward
```

---

## 3. 选择器语法（核心）

### 3.1 基本选择：`poco(name, **attrs)`

```python
poco("android:id/button1")                       # 按 name（Android 上通常是 resourceId 或类名）
poco(text="登录")                                # 按 text 精确匹配
poco(type="android.widget.Button")               # 按控件类型
poco("com.example:id/btn", type="android.widget.Button")  # 多条件 AND
```

- `name` 位置参数和关键字参数可混用，等价于多个条件 **AND**。
- 选择器是**惰性**的：调用 `poco(...)` 不查控件树，真正取属性 / 点击时才查。
- **不要空条件** `poco()`——会全量匹配，性能差且有警告。

### 3.2 正则匹配：`xxxMatches`

任意属性都可用 `xxMatches` 做正则匹配：

```python
poco(textMatches="^浏览.*秒.*领奖$")             # text 匹配正则
poco(nameMatches=".*:id/btn_.*")                # name 匹配正则
poco(typeMatches=".*Button")                    # 类型匹配
```

> 同一属性不能同时用 `xx` 和 `xxMatches`。

### 3.3 Android 节点可用属性（来自 `payload`）

`poco.dump()` 返回的每个节点，`payload` 里是真实属性：

| 属性 | 含义 |
|---|---|
| `name` | 控件名（Android 上常是 resourceId，无 id 时为类名） |
| `type` | 控件类名，如 `android.widget.Button` |
| `text` | 文本内容 |
| `resourceId` | 资源 ID，如 `com.uncube.launcher3:id/searchContainer` |
| `package` | 包名 |
| `visible` / `enabled` | 可见 / 可用 |
| `touchable` | 可触摸（**能否点击的关键**，很多容器 `touchable=false`） |
| `clickable` | 可点击 |
| `checkable` / `checked` | 可选中 / 已选中 |
| `focusable` / `focused` / `selected` | 焦点 / 选中 |
| `scrollable` / `longClickable` | 可滚动 / 可长按 |
| `pos` / `size` / `anchorPoint` | 归一化坐标（0~1）中心点 / 尺寸 / 锚点 |
| `boundsInParent` | 父容器内边界（比例） |
| `zOrders` / `scale` | 层级 / 缩放 |
| `editalbe` | 可编辑（Poco 拼写错误，本意 editable） |

---

## 4. 节点关系

```python
node = poco("com.example:id/list")

node.children()                    # 所有直接子节点
node.child("android:id/title")     # 匹配的子节点（直接子级）
node.offspring("android:id/title") # 所有后代节点（递归）
node.sibling("android:id/btn")     # 兄弟节点
node.parent()                      # 父节点

# 多结果时按"从左到右、从上到下"排序，用下标取第 n 个
buttons = poco(type="android.widget.Button")
buttons[0].click()
len(buttons)                       # 匹配数量
for btn in buttons:                # 遍历
    print(btn.get_text())
```

---

## 5. 点击 / 输入 / 滑动

### 5.1 UI 对象操作（推荐，自动定位中心点）

```python
poco("android:id/button1").click()                    # 点击
poco("android:id/button1").double_click()             # 双击
poco("android:id/button1").long_click(duration=2.0)   # 长按
poco(text="搜索").click(focus=[0.5, 0.5])             # 指定点击焦点（相对控件自身）
```

### 5.2 坐标操作（Poco 实例级）

```python
poco.click([0.5, 0.5])                         # 归一化坐标点击（屏幕中心）
poco.rclick([0.5, 0.5])                        # 右键
poco.double_click([0.3, 0.7])
poco.long_click([0.5, 0.5], duration=2.0)
poco.swipe([0.8, 0.5], [0.2, 0.5], duration=0.5)     # 从右向左滑
poco.swipe([0.5, 0.8], direction="up", duration=0.5)  # 方向滑动
```

### 5.3 输入文本

```python
poco("com.example:id/et_search").set_text("搜索内容")  # 直接 set_text
print(poco("com.example:id/et_search").get_text())     # 读取文本
```

> `AndroidUiautomationPoco(use_airtest_input=True)` 时，`set_text` 走 airtest 的 YosemiteIME，中文输入更可靠。

### 5.4 拖拽 / 滚动 / 缩放

```python
poco("drag_source").drag_to(poco("drag_target"), duration=2.0)  # 拖到目标控件
poco("list").scroll(direction="vertical", percent=0.6)          # 列表滚动
poco("map").pinch(direction="in", percent=0.6)                  # 捏合缩小
poco("map").pan(direction="up", duration=2.0)                   # 平移
```

---

## 6. 等待与状态判断

```python
node = poco("android:id/button1")

node.exists()                          # 是否存在（不等待）
node.wait(timeout=3)                   # 等待出现，返回 bool
node.wait_for_appearance(timeout=120)  # 等待出现，超时抛异常
node.wait_for_disappearance(timeout=120)

poco.wait_for_any([poco("btn1"), poco("btn2")], timeout=10)   # 任一出现
poco.wait_for_all([poco("btn1"), poco("btn2")], timeout=10)   # 全部出现
```

---

## 7. 属性读取 / dump

```python
node = poco("com.example:id/title")

node.attr("text")          # 任意属性
node.get_name()            # name
node.get_text()            # text
node.get_position()        # 归一化坐标 [x, y]
node.get_size()            # 尺寸 [w, h]

# dump 整棵树（dict 结构，节点信息在 payload 里）
tree = poco.dump()
print(poco.get_screen_size())   # [1920, 1080]
```

### 遍历 dump 树（实用模板）

```python
def walk(node, depth=0, max_depth=20):
    if not isinstance(node, dict) or depth > max_depth:
        return
    p = node.get("payload") or {}
    name = p.get("name") or node.get("name", "")
    parts = ["  " * depth + f"[{depth}] {name}"]
    if p.get("text"):
        parts.append(f"text={p['text']!r}")
    for key in ("visible", "enabled", "touchable", "focusable", "focused"):
        if p.get(key) is True:
            parts.append(key)
    if p.get("pos") and p.get("size"):
        parts.append(f"pos={p['pos']} size={p['size']}")
    print("  ".join(parts))
    for child in node.get("children", []):
        walk(child, depth + 1)

walk(poco.dump(), max_depth=15)
```

---

## 8. 实战案例

### 案例 1：点击按钮

```python
poco("com.example:id/btn_login").click()
```

### 案例 2：按文本点击（正则）

```python
poco(textMatches="^立即领奖").click()
```

### 案例 3：列表里找指定项并点击

```python
items = poco("com.example:id/list").offspring("android:id/title")
for item in items:
    if "领奖" in item.get_text():
        item.click()
        break
```

### 案例 4：输入框填内容并提交

```python
search = poco("com.example:id/et_search")
search.click()
search.set_text("冒险岛")
poco("com.example:id/btn_search").click()
```

### 案例 5：等待页面加载后操作

```python
poco("com.example:id/btn_start").wait_for_appearance(timeout=15)
poco("com.example:id/btn_start").click()
```

### 案例 6：滑动列表找目标

```python
for _ in range(5):
    node = poco(text="目标项")
    if node.exists():
        node.click()
        break
    poco("com.example:id/list").scroll(direction="vertical", percent=0.5)
```

### 案例 7：dump 指定控件信息（排查用）

```python
node = poco("com.example:id/btn")
for key in ("name", "type", "text", "resourceId", "package",
            "visible", "enabled", "touchable", "clickable",
            "pos", "size", "boundsInParent"):
    print(f"{key}: {node.attr(key)}")
```

---

## 9. 常见坑

1. **`touchable=false` 点不动**：很多容器节点 `enabled/visible=true` 但 `touchable=false`，点击无效。优先选 `touchable=true` 的子节点，或直接用坐标点击。
2. **`poco()` 空选择器**：全量匹配，慢且警告。至少给 `name` 或 `text`。
3. **首次初始化慢**：pocoservice 首次安装 + instrumentation 要十几秒，之后 2~3s。别在每次操作前重新 `AndroidUiautomationPoco()`，全局建一次复用。
4. **和 uiautomator 冲突**：pocoservice 不能与 `io.appium.uiautomator2.server` / `com.github.uiautomator` 同时跑，初始化时会自动杀掉。
5. **`editalbe` 拼写错误**：Poco 内部把 editable 拼成 `editalbe`，查这个属性时注意。
6. **脚本结束要 `stop_running()`**：否则 pocoservice 后台常驻、forward 端口残留。
7. **`text` 为空**：很多 ImageView 没有 text，只能用 `resourceId` / `type` / 坐标定位。

---

## 10. 本项目的验证结果

`demo_poco.py`（项目根目录）实测：

```
初始化耗时 2.999s
控件树耗时 0.032s
屏幕尺寸 [1920, 1080]
```

对比 UIDump 桥接方案（`start_bridge.py` + `http://127.0.0.1:19789/dump`）：

```
/dump 耗时 ~1.0s   （content query 固定开销）
```

**AndroidUiautomationPoco 的 dump 快约 30 倍**，且不需要改 APK、不需要端口桥接、不需要无障碍权限。当前阶段优先用它。
