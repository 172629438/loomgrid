### 1. 最可能的崩溃原因

**优先怀疑 QML Window、Bridge、QQmlEngine 的析构顺序，而不是嵌套事件循环本身。**

按嫌疑排序：

| 嫌疑 | 判断 |
|---|---|
| `deleteLater()` 未执行完就退出 | **最高**。离屏脚本没有持续运行的主事件循环，DeferredDelete 可能残留到退出阶段。 |
| `release()` 清空引用但没有 `bridge.deleteLater()` | **高**。ProfessionalBridge 仍挂在 Flow 下，可能与 Engine、QML 对象交错析构。 |
| `_keep` 只增不减 | 中。导致所有 Component 集中在退出时析构。 |
| `CppOwnership` | 本身没错，但意味着必须由应用负责对象生命周期，不能指望 QML GC 收尾。 |
| `loop.exec()` | 较低。嵌套循环会影响 DeferredDelete 的处理时机，但不是直接证据。 |

另外，代码中这条注释**不准确**：

```python
# 局部 QQmlComponent 析构会把 create 的窗口一并带走
```

Qt 的 `QQmlComponent.createWithInitialProperties()` 创建的对象由调用方负责管理，不要求 Component 与窗口同寿命。需要保活的是窗口本身。

还有一个关键异常：**如果 `TerminateProcess(GetCurrentProcess(), 0)` 确实成功执行，当前进程不应再因正常析构返回 `0xC0000005`。** 应检查是否真正执行到该行、调用是否成功，以及是否有其他线程提前崩溃。现有二分结果只能定位到专业模式链路，不能证明具体崩溃点。

### 2. 建议先落地的最小修复

核心原则：**强引用窗口直到实际销毁，先销毁窗口，再销毁 Bridge，最后销毁 Engine。**

**① 修改 `ProfessionalFlow.__init__` 和 `_create()`，删除 `_keep`。**

```python
# __init__
self._live = {}
```

`_create()` 保留原有创建和 Ownership 设置，将 `_keep` 那段替换为：

```python
key = id(window)
self._live[key] = (window, bridge)

if bridge.parent() is None:
    bridge.setParent(self)

window.destroyed.connect(bridge.deleteLater)
window.destroyed.connect(
    lambda *_: self._live.pop(key, None)
)

return window
```

**② 修改 `choose()` 的 finally。**

不要与窗口同时投递 Bridge 的删除请求，改由窗口实际销毁后触发：

```python
finally:
    self._chooser = None
    if window is not None:
        window.close()
        window.deleteLater()
    else:
        bridge.deleteLater()
```

**③ `create_window()` 的 release 保持简单。**

```python
def release():
    if self.current is bridge:
        self.current = None
    bridge._window = None
    window.deleteLater()

bridge.closed.connect(release)
```

此时 `_live` 负责保活，`window.destroyed` 负责安排 Bridge 删除。检查 `ProfessionalBridge.windowClosing()` 内部也不要提前销毁 Bridge。

**④ 最关键：在审计脚本退出前显式排空 DeferredDelete。**

```python
from PySide6.QtCore import QCoreApplication, QEvent

def drain_deletes():
    QCoreApplication.sendPostedEvents(
        None, QEvent.Type.DeferredDelete
    )
```

在 GUI 线程、所有嵌套循环已经返回后，修改 `EngineBundle.close()` 的收尾顺序：

```python
flow = self.professional_flow
flow.close()

for window, _ in list(flow._live.values()):
    window.deleteLater()

drain_deletes()  # Window
drain_deletes()  # Window.destroyed 投递的 Bridge

assert not flow._live, "专业模式窗口未完全销毁"

self.bridge.shutdown_preview()
drain_deletes()

self.engine.deleteLater()
drain_deletes()
```

这里假设 Engine 归 Bundle 独占管理。不要仅靠 `del engine`，尤其是 `flow.engine` 还持有引用。

**不要用 `processEvents()` 替代 `sendPostedEvents(...DeferredDelete)`。** 前者在手动驱动事件循环的场景下不保证处理掉延迟删除事件。

这是我会优先提交的生命周期修复，不修改审计判定逻辑。但没有原生崩溃栈和实际运行环境，不能诚实地保证它一定让该进程 exit 0。

### 3. 是否为 offscreen 平台问题

Qt Quick 离屏运行确实可能涉及场景图、图形后端、渲染线程的退出问题，但目前不能断定是 QQmlEngine 的已知缺陷。

用 PowerShell 做三组独立对照，环境变量必须在创建 QApplication 前设置：

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
$env:QSG_INFO = "1"

# A：单线程渲染循环
$env:QSG_RENDER_LOOP = "basic"
python tools/ui_dialog_audit.py
$LASTEXITCODE

# B：软件渲染
Remove-Item Env:QSG_RENDER_LOOP
$env:QT_QUICK_BACKEND = "software"
python tools/ui_dialog_audit.py
$LASTEXITCODE

# C：原生 Windows 平台
Remove-Item Env:QT_QUICK_BACKEND
$env:QT_QPA_PLATFORM = "windows"
python tools/ui_dialog_audit.py
$LASTEXITCODE
```

- **A 正常**：重点查渲染线程退出时序。
- **B 正常**：重点查 Qt Quick 场景图及图形后端。
- **仅 C 正常**：重点查 offscreen 平台相关行为。
- **全部仍崩**：优先用 WinDbg 捕获原生异常，检查 `Qt6Qml`、`Qt6Quick`、`shiboken6` 调用栈。

`0xC0000409` 也是 Windows 的 fast-fail 异常码，**并不必然意味着真的发生了栈缓冲区溢出**。要确定根因，最终以首次原生异常栈为准。