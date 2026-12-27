# 关窗不走 / 进程驻留：根因与修复（2026-12-27）

## 现象

- **Pro**：空启动关主窗，进程正常退出；**走完一整条流程**（添加 → 映射 → 预览 → 生成确认 → 生成完成）
  之后关主窗，窗口消失但 `LoomGrid-Pro.exe` 进程驻留（约 360 MB，主线程 idle 在 `app.exec()`）。
  复现：`py-spy dump` → `main (app.py:125)` 单线程 idle；`EnumWindows` 见「生成确认清单」
  的 `Qt6110QWindow` 仍在（visible=False，但平台句柄还在）。
- **Pro Max**：曾间歇性 WM_CLOSE 超时（232f015 构建）→ 干净重打后 15/15 → 4/4 exit 0。
- 第二轮复核意见：只要证明「主窗口关了 = 进程一定退」即可；本次把它查到了底。

## 根因（Qt 6.11 源码级）

`QCoreApplication::quit()`（qcoreapplication.cpp:2116）→ `QCoreApplicationPrivate::quit()` 给
application 对象 **发一个 `QEvent::Quit`**。`QGuiApplication::event()`（qguiapplication.cpp:2114）接住它：

```cpp
case QEvent::Quit:
    for (QWindow *topLevelWindow : QGuiApplication::topLevelWindows()) {
        if (!topLevelWindow->handle())
            continue;
        if (!topLevelWindow->close()) {   // ← 任一窗口 close() 返回 false
            e->ignore();
            return true;                  // ← 整个退出被否决
        }
    }
    break;
```

而自动退出路径 `QGuiApplicationPrivate::maybeLastWindowClosed()`（:3924）→ `quitAutomatically()`
（qcoreapplication.cpp:2069）→ `postEvent(q, new QEvent(QEvent::Quit))` —— 就是上面这条广播。

所以：**任何一个还持平台句柄的顶层窗口，只要 `onClosing` 里写了 `close.accepted = false`
（QML 常见的「关闭=取消」写法），就能把整个退出请求 ignore 掉。**

- **Pro 的元凶**：`pro/qml/ExportConfirmDialog.qml` 的 `onClosing` 无条件
  `close.accepted = false`（注释「ApplicationWindow 被复用，只隐藏，不销毁」）。
  流程里它被 `show()` 过 → 有平台句柄 → 主窗关闭 → `lastWindowClosed` → `quitAutomatically`
  → Quit 广播 → `exportDlg->close()` → 拒绝 → Quit ignored → `app.exec()` 永不返回。
  空启动时它从没 show 过 → 没句柄 → 广播跳过 → 正常退出。**完美对上「空启动好、流程后死」。**
- **Pro Max 同源**：`RunPanelWindow.onClosing`（`if (panelActive) accepted=false`）、
  `PreviewDialog.onClosing`（`if (!programmaticClose && b.active) accepted=false`）同理。

## 修法（三处，缺一不可）

| # | 文件 | 改动 |
|---|---|---|
| ① | `pro/app.py`、`pro_max/app.py` | `app.lastWindowClosed.connect(lambda: app.exit(0))` — 最后一个 primary 窗口关了就直接 `exit(0)`，**不经过会被次级窗口否决的 Quit 广播** |
| ② | `pro_max/qml/Main.qml` `onExitReady` | `Qt.quit()` → `Qt.exit(0)`（`Qt.quit()` 走的就是同一条被否决的广播） |
| ③ | `pro/qml/ExportConfirmDialog.qml`、`pro/qml/PreviewDialog.qml`、`pro_max/qml/PreviewDialog.qml`、`pro_max/qml/RunPanelWindow.qml` | onClosing 只在**可见**时拦：`if (!visible) { close.accepted = true; return }` / `if (panelActive && visible)` — 隐藏窗口被程序化 `close()`（Quit 广播逐个 close 顶层窗口）必须放行 |

① 是主路径（确定性退出）；③ 修的是 Qt/OS 自己发 Quit 的场景（会话结束、`Qt.quit()` 等）
——之前隐藏窗口一样能把系统关机的 Quit 广播否决掉。

## 验证（2026-12-27）

- 源码探针（真实窗口 `QT_QPA_PLATFORM=windows`，走完整条 normal 流程 → `root.close()`）：
  **`exec returned rc=0 after 0.51 s`**，`lastWindowClosed fired: True`。（修前：`lastWindowClosed`
  已经 fired，但 exec 永不返回 → 证明确实是 Quit 广播被否决，而不是 lastWindowClosed 没发。）
- `tests/_quit_broadcast_probe.py pro`：`FINAL_STATE=done → QUIT_ACCEPTED=1`（修前 = 0）。
- `tests/_quit_broadcast_probe.py pro_max`（复刻 exitReady：allowClose → win.close() → Quit）：
  `QUIT_ACCEPTED=1`。
- `tests/test_quit_not_vetoed.py`：8 条静态钉 + 2 条探针回归，**8 passed**。
- 全量：`pytest tests -q` → **1379 passed**；`e2e_pro` 9/9；`e2e_promax` 8/8。
- exe 复测（重打后）见下文续。

## exe 复测（重打 11:19/11:21，rc=0）

- `exe_deep_test pro --with-e2e`：startup 1.77s / mem 257.4 MB / WM_CLOSE exit 0 / 冻结包 e2e 9/9。
- `exe_deep_test pro_max --with-e2e`：startup 2.43s / mem 266.4 MB / WM_CLOSE exit 0 / 冻结包 e2e 8/8。
- **Pro exe 真窗走完整条流程 → WM_CLOSE 主窗 → 2s 内进程退出**（修前驻留；pid 23528）。
- **Pro Max exe 真窗走完整条流程 → WM_CLOSE 主窗 → 「确认退出（文件列表中有 1 个文件…）」→ 是 → 进程退出**（pid 32140）。

> 注（Pro Max）：有文件时关主窗的「确认退出」提问是 `requestClose` 的 `_rows` 分支（设计行为），
> 自动化的 WM_CLOSE 测试若当时列表非空，会看起来像「卡住」——要与真 bug 区分。
