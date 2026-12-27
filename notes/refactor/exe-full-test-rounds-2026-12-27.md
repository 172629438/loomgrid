# LoomGrid 多轮全面深度测试 — 2026-12-27

> 范围：Pro / Pro Max（源码 + 冻结包 exe），每功能 / 每按键 / 每流程。
> 脚本：`tools/exe_deep_test.py`、`tools/ui_button_sweep*.py`、`tools/e2e_pro.py`、`tools/e2e_promax.py`、`tools/data_format_matrix.py`；UI 终审 `notes/refactor/gpt-ui-final-review-*`。
> 测试时提交：`232f015`（palette + 去 Emoji 后重新打包）。

## Round 1 · 源码回归基线（acceptance，commit 35d3eff）

pytest **1370 passed**；parity_pro / parity_pro_max 双 ALL GREEN；e2e_pro 9/9；e2e_promax 8/8；walkthrough PASS；acceptance 六条命令 rc=0。
（UI 改动后 pytest 1371（+`test_qml_no_emoji`），e2e_promax 8/8 复跑通过。）

## Round 2 · 全按键巡检（重跑，batch 5/6 后）

| 套件 | 记录 | key 组 | error | 耗时 |
|---|---:|---|---:|---:|
| `tools/ui_button_sweep.py`（Pro） | 127 | 10（mapping 16 / export 13 / notice 4 / preview 46 / prowin 8 / promode 2 / strategy 24 / main 9 / sim 4 / pvfb 1） | 0 | 751s |
| `tools/ui_button_sweep_promax.py`（Pro Max） | 114 | 4（mapping 14 / preview 52 / pro 35 / export 13） | 0 | 873s |
| `tools/ui_button_sweep_welcome.py`（欢迎页） | 3 | 1 | 0 | 18s |

（以上为 232f015 之后的最终代码重跑：`sweep_rerun_2026-12-27.log`（01:36–02:03）；Pro 首轮 793s / Pro Max 893s 是去 Emoji 之前的旧测量，已废。）
每条记录都含：`button`（文本）、`before_state` / `after_state` / `new_windows` / `still_visible`。零 error。

## Round 3 · 冻结包 exe（`python tools/exe_deep_test.py --with-e2e`）

| | Pro | Pro Max |
|---|---|---|
| exe 体积 / dist 文件 | 31.3 MB / 4033 | 31.3 MB / 4056 |
| 启动到窗口 | 1.78 s | 1.78 s |
| 10s 存活 / WorkingSet | ✓ / 248.9 MB | ✓ / 265.5 MB |
| WM_CLOSE 退出码 | 0 | 0（10/10 连测，见 §关闭稳定性） |
| 冻结包 e2e（`--e2e-pro` / `--e2e-promax`） | 9/9，34.1s | 8/8，32.5s |

### 关闭稳定性（`tools/exe_close_stability.py`，2026-12-27）

每轮：启动 exe（cwd=临时目录）→ 等主窗 → 3s → WM_CLOSE → 等退出（20s 上限），落盘 `build_release/ui_review/<key>_close_stability.json`（含 exe sha256 + mtime）。

| exe | sha256 前 16 位 | mtime | 结果 | 关闭耗时 |
|---|---|---|---|---|
| LoomGrid-Pro.exe | `154396320a0e517d` | 01:17:31 | **10/10 exit 0** | 0.16–0.18 s |
| LoomGrid-ProMax.exe | `e2929de74c8e92f1` | 02:06:28 | **10/10 exit 0** | 0.46–0.48 s |

（此前的 WM_CLOSE timeout→killed 发生在 232f015 构建与带 console.log 的调试包上；同一份源码干净重打后的指纹见上表。）

## Round 4 · 真实用户 GUI 走查（可见窗口，exe，真鼠标）

用 mcp_windows 的鼠标/键盘在**真实窗口**上走完一条完整流程（Pro）：
添加文件 → 文件对话框输入 `...\Temp\lg_userwalk\wide_96.xlsx` → 开始处理 → 配置字段映射（自动识别宽表，**确认**）→
负荷曲线预览（**生成图表**）→ 生成确认清单（**确定生成**）→ 生成完成（输出目录自动打开，2 个产物）→ 关闭 → Alt+F4。

产出（真实文件）：
- `C:\Users\LENOVO\AppData\Local\Temp\lg_userwalk\LoomGrid输出\未命名_2026-07_负荷曲线.png` — 112,714 B，2026-12-27 00:59:16
- `…\LoomGrid输出\生成报告.html` — 1,050 B，同上

发现：**走完流程后 Alt+F4 关主窗，LoomGrid-Pro.exe 进程仍驻留**（窗口全隐藏，进程 6028 未退）；
空启动状态下 WM_CLOSE 退出码 0 正常（`exe_deep_test` 多次）。→ 见「未解项」。

## Round 5 · 异常 / 数据格式复核

`tools/data_format_matrix.py` 12 种格式重跑，与 `data-format-matrix-2026-12-26.md` 一致：
10 种过（宽表 96/48、长表 采集时间、转置全天 48、无年份、多资产、CSV 宽/长、中文年月）；2 个**已知限制**（转置半天 <12h 不自动认；脏数据自动不中→手动宽表可扫）；宽表示数需手动选「正向有功示数表」。
badfile / cancel / retry / retryfail / badonly 由 e2e_pro 9/9 与 e2e_promax 8/8 覆盖（0 失败场景）。

## Round 6 · 逐窗口 UI 终审（GPT-6.3 Astra 看图，最高标准）

4 批（Pro 深 13 图 / Pro Max 深 15 图 / Pro 浅 12 图 / Pro Max 浅 15 图）：`notes/refactor/gpt-ui-final-review-batch{1..4}-*.md`。
初评：Pro 深 **5.4/10**、Pro Max 深 **5.9/10**（「未达高端商业软件交付标准」）。

已修（commit `232f015`）：
1. **Pro 专业分析各窗口缺 palette**（ComboBox / SpinBox / TabBar / CheckBox 深色下发白）→ `ProfessionalWindow` / `SimulationConfigDialog` / `PVFeedbackDialog` / `ProfessionalModeDialog` 补 palette.*；重截 pro 深浅 12+12。
2. **Pro Max QML 全库去 Emoji**（📋✅🔋📊⚡… 60+ 处，18 个文件；保留 ✓ ✕ ⚠ ● ☰ ▶ ▾ 等排版符号）；e2e_promax / button_sweep_promax / ui_review_shots_promax 的点击文案跟改；新增 `tests/test_qml_no_emoji.py`。
3. 顺带修复剥 emoji 后丢的空格（`文件: ` / `将覆盖: n 个文件` / `配置字段映射 - ` 等）。

整改后复评（`gpt-ui-final-review-v2-*`）：Pro 深 **6.1**（↑）、Pro Max 深 **5.2**（评分模型有波动，非严格可比）。

## 未解 / backlog

1. **Pro Max 关窗不退出** —— 已按翻案处理：只在带临时 console.log 的调试版上复现过，撤掉日志的干净构建未复现（2:10 复查 4/4、08:00 复查 11/11 全部 exit 0，见文末「关窗退出复查」）。→ **根因已补：与 Pro 同源（Qt 6.11 Quit 广播被次级窗口 onClosing 否决），已修（630a994），见文末「关窗驻留根因」。**
2. **Pro exe：走完完整流程后关主窗，进程驻留**（空状态退出正常）。→ **已定位并修复（630a994）**：`ExportConfirmDialog.onClosing` 无条件 `close.accepted = false` 把 Qt 6.11 的 Quit 广播整个否决掉；入口改 `lastWindowClosed → app.exit(0)` + onClosing 隐藏放行，见文末「关窗驻留根因」。
3. GPT 终审的结构性 backlog（未做，需下一轮）：图表主题/数字排版、信息层级与主操作唯一化、预览三栏重构、欢迎页焦点、
   空状态区分等（见 batch1~4 的 TOP 5 清单）。

## 追加（独立复核之后）

- 复核指出 Round 2 的巡检是 232f015（去 Emoji）之前跑的 → 01:36 起在最终代码上重跑三套：Pro 127（751s）、Pro Max 114、欢迎页 3，均 0 error（`sweep_rerun_2026-12-27.log` 已覆盖为新时间）。
- **关窗 bug 追查（复现只出现在带临时 console.log 的调试版上）**：
  - 临时 console.log 抓 stderr：`onClosing allowClose=false` → `onCloseReady` → `leaveWindow animated=true particles=true` → `fadeOut.start() running=true dur=320`；之后 `onFinished` / `onStopped` 都不来，连 1s 的 QML Timer 也不触发；但再发一次 WM_CLOSE 时 `onClosing` 还能打印（消息循环在）。→ 卡在 leaveWindow 之后，QML 动画/Timer 全不走。
  - 同状态的源码 `python -m pro_max`（带调试日志）也复现（早前一次「源码正常」是把 WM_CLOSE 也发给了附带的控制台窗口，不算数）。
  - 撤掉日志后：源码无重定向启动 WM_CLOSE rc 0、冻结包 2:10 复查 4/4、08:00 复查 11/11 全部 exit 0（见下条与「关窗退出复查」）。**干净构建未复现**——没有证据说与 frozen 或本轮 UI 改动有关（调试日志与复现是否因果，未证实）。
- **02:10 复查**：撤掉临时 console.log、从干净 HEAD 重打 pro_max 后，`exe_deep_test.py pro_max` 连续 4 次 WM_CLOSE `exit_code 0`（含 `--with-e2e` 的 8/8、启动 1.77s、内存 267.4 MB）。之前多次 timeout 的触发条件未定位（是否与带 console.log 的调试包有关未证实）。**当前最终包关窗正常**；
  另：源码 `python -m pro_max` 无重定向启动时 WM_CLOSE 也正常退出（rc 0）——之前「源码也复现」的结论是在带调试日志的版本上测的。

## 关窗退出复查（08:00，Pro Max 冻结包 · 11 条带时间戳记录）

> 复核的翻案条件：① ≥10 次带时间戳的连续退出记录（空态 + 走完流程后两条路径都覆盖）；② 两次 exe 指纹（sha256）对照；③ 报告两处说法统一（本轮已改：Round 3 表注、未解 1、追查段与 02:10 复查的冲突句）。

- **对象** `build_release/ui_exe/pro_max/dist/LoomGrid-ProMax/LoomGrid-ProMax.exe`（32,786,285 B，mtime 2026-12-27 02:06:28；dist 4056 文件 / 607.2 MB）
- **指纹（sha256）** `e2929de74c8e92f197cac7d8c65e3e9b1853be913ee9a3eff9b1a7a1135dbf2a` — 测试前 08:01:36 / 测试后 08:04:44 两次一致 → 全程测的是同一份产物
- **脚本** `C:\Users\LENOVO\.hanako\_tmp\ui_review\close_repeat_test.py`（原始记录同目录：`close_repeat_result.json`、`close_repeat_log.txt`）
- **方法** empty = 临时 cwd 启 exe → 等主窗 → 10s 存活 → `PostMessage(WM_CLOSE)` 主窗 → 等 ≤20s；e2e = `exe --e2e-promax` 整跑 8 场景（normal/quick/cancel/batch/badfile/badonly/retry/deny）→ 进程自然退出 → 读 `_internal/build_release/e2e_promax_report.json`

| # | 路径 | 开始 | 结束 | exit | 超时被杀 | 备注 |
|---:|---|---|---|---:|---|---|
| 1 | empty | 08:01:36 | 08:01:48 | 0 | 否 | startup 1.77s；WM_CLOSE→退 0.47s |
| 2 | empty | 08:01:48 | 08:02:00 | 0 | 否 | startup 1.77s；0.47s |
| 3 | empty | 08:02:00 | 08:02:12 | 0 | 否 | startup 1.77s；0.48s |
| 4 | empty | 08:02:13 | 08:02:25 | 0 | 否 | startup 1.77s；0.47s |
| 5 | empty | 08:02:25 | 08:02:37 | 0 | 否 | startup 1.77s；0.48s |
| 6 | empty | 08:02:37 | 08:02:49 | 0 | 否 | startup 1.77s；0.46s |
| 7 | empty | 08:02:49 | 08:03:01 | 0 | 否 | startup 1.52s；0.47s |
| 8 | empty | 08:03:01 | 08:03:13 | 0 | 否 | startup 1.52s；0.46s |
| 9 | e2e | 08:03:13 | 08:03:43 | 0 | 否 | 8/8 PASS，30.0s |
| 10 | e2e | 08:03:43 | 08:04:13 | 0 | 否 | 8/8 PASS，30.1s |
| 11 | e2e | 08:04:13 | 08:04:44 | 0 | 否 | 8/8 PASS，30.1s |

**判定：翻案成功。** 11/11 exit 0（8 次空启动 WM_CLOSE + 3 次全流程 8/8），timeout→killed 0 次；sha256 前后一致。加上 02:10 的 4/4，干净 HEAD 构建累计 15/15 正常退出。→「Pro Max 关窗不退出」从 P1 未解项撤下。

### 附：Pro exe 走完完整流程后关主窗 → 进程驻留（08:05–08:07 复现）

- 08:05:06 启动 Pro 冻结包（pid 11784），用 mcp_windows 真鼠标走完：添加文件（`wide_96.xlsx`）→ 开始处理 → 配置字段映射（自动识别宽表，确认）→ 负荷曲线预览 → 生成图表 → 生成确认清单 → 确定生成 → 生成完成（输出目录自动打开）。
  产物：`…\Temp\lg_userwalk\LoomGrid输出\未命名_2026-07_负荷曲线_1.png`（112,714B，08:06:57）、`生成报告.html`（1,052B，08:06:57）。
- 08:07 向主窗（hwnd 11930364）`PostMessage(WM_CLOSE)` → 15.0s 内未退出（WaitForSingleObject=258），可见窗口 0；`IsWindow(11930364)=False`（窗口已销毁）；再等 5s 仍 alive；`Get-Process`：CPU 3.86s、Threads 203、HandleCount 2178、Responding True、MainWindowHandle 0。
- `py-spy dump --pid 11784`：MainThread 停在 `app.py:125` 的 `rc = app.exec()` —— 事件循环没有返回，不是 Python 线程 join 阻塞；进程里还残留隐藏窗「生成确认清单」（`Qt6110QWindow`，visible=0）。
- 与 Round 4 的观察相同（那次是 Alt+F4，进程 6028 未退）→ **已复现，待查 root cause**。清理：Stop-Process 11784（窗口已关、explorer 输出目录窗也已关）。

## 关窗驻留根因（11:15–11:35，commit `630a994`）

详情：`notes/refactor/quit-veto-root-cause-2026-12-27.md`。一句话：

> Qt 6.11 的 `quit()` 给 application 发 `QEvent::Quit`，`QGuiApplication::event()` 把「还持平台句柄的顶层窗口」逐个 `close()`；
> 任一窗口 `onClosing` 写 `close.accepted = false` → `e->ignore()` → 整个退出被否决。
> Pro 的 `ExportConfirmDialog.onClosing` 无条件拒（走完流程后已有句柄）→ 主窗关了 `app.exec()` 不返回；空启动它没 show 过→无句柄→正常。

**修（630a994）**：① 两个入口 `lastWindowClosed → app.exit(0)`；② Pro Max `onExitReady` 的 `Qt.quit()` → `Qt.exit(0)`；
③ ExportConfirmDialog / PreviewDialog / RunPanelWindow 的 `onClosing` 只在可见时拦（隐藏窗口被程序化 close 必须放行）。

**验证（修后重打 + 真窗走查）**

| 项 | 结果 |
|---|---|
| 源码探针（真窗口，走完 normal 流程 → `root.close()`） | `exec returned rc=0 after 0.51 s`（修前：`lastWindowClosed` 发了但 exec 永不返回） |
| `tests/_quit_broadcast_probe.py pro` / `pro_max` | 修前 `QUIT_ACCEPTED=0` → 修后 **1 / 1** |
| pytest | **1379 passed**（新增 `tests/test_quit_not_vetoed.py` 8 条） |
| e2e_pro / e2e_promax（源码） | **9/9** · **8/8** |
| 重打 | Pro 86s / Pro Max 85s，rc=0；`LoomGrid-Pro.exe` 32,786,526 B 11:19:36；`LoomGrid-ProMax.exe` 32,786,532 B 11:21:00 |
| `exe_deep_test pro --with-e2e` | startup 1.77s、mem 257.4 MB、WM_CLOSE exit 0、冻结包 e2e **9/9** |
| `exe_deep_test pro_max --with-e2e` | startup 2.43s、mem 266.4 MB、WM_CLOSE exit 0、冻结包 e2e **8/8** |
| **Pro exe 真窗走完整条流程 → WM_CLOSE 主窗** | **2s 内进程退出**（pid 23528 消失）—— 修前驻留 |
| **Pro Max exe 真窗走完整条流程 → WM_CLOSE 主窗** | 弹「确认退出：文件列表中有 1 个文件…」→ 点「是」→ **进程退出**（pid 32140 消失） |

> 注：Pro Max 在有文件时关主窗会问一句「确认退出」（`requestClose` 的 `_rows` 分支，设计行为）——自动化的 WM_CLOSE 测试若当时`_rows` 非空，会看起来像「卡住」，需在报告里区分于真 bug。



