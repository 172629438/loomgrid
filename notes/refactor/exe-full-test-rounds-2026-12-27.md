# LoomGrid 多轮全面深度测试 — 2026-12-27

> 范围：Pro / Pro Max（源码 + 冻结包 exe），每功能 / 每按键 / 每流程。
> 脚本：`tools/exe_deep_test.py`、`tools/ui_button_sweep*.py`、`tools/e2e_pro.py`、`tools/e2e_promax.py`、`tools/data_format_matrix.py`；UI 终审 `notes/refactor/gpt-ui-final-review-*`。
> 测试时提交：`232f015`（palette + 去 Emoji 后重新打包）。

## Round 1 · 源码回归基线（acceptance，commit 35d3eff）

pytest **1370 passed**；parity_pro / parity_pro_max 双 ALL GREEN；e2e_pro 9/9；e2e_promax 8/8；walkthrough PASS；acceptance 六条命令 rc=0。
（UI 改动后 pytest 1371（+`test_qml_no_emoji`），e2e_promax 8/8 复跑通过。）

## Round 2 · 全按键巡检（重跑，batch 5/6 后）

| 套件 | 记录 | window-state | error | 耗时 |
|---|---:|---|---:|---:|
| `tools/ui_button_sweep.py`（Pro） | 127 | 10（mapping 16 / export 13 / notice 4 / preview 46 / prowin 8 / promode 2 / strategy 24 / main 9 / sim 4 / pvfb 1） | 0 | 793s |
| `tools/ui_button_sweep_promax.py`（Pro Max） | 114 | 4（mapping 14 / preview 52 / pro 35 / export 13） | 0 | 893s |
| `tools/ui_button_sweep_welcome.py`（欢迎页） | 3 | 1 | 0 | 18s |

每条记录都含：`button`（文本）、`before_state` / `after_state` / `new_windows` / `still_visible`。零 error。

## Round 3 · 冻结包 exe（`python tools/exe_deep_test.py --with-e2e`）

| | Pro | Pro Max |
|---|---|---|
| exe 体积 / dist 文件 | 31.3 MB / 4033 | 31.3 MB / 4056 |
| 启动到窗口 | 1.78 s | 1.78 s |
| 10s 存活 / WorkingSet | ✓ / 248.9 MB | ✓ / 265.5 MB |
| WM_CLOSE 退出码 | 0 | **timeout→killed（未解）** |
| 冻结包 e2e（`--e2e-pro` / `--e2e-promax`） | 9/9，34.1s | 8/8，32.5s |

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

1. **Pro Max 关窗不退出**：曾在 232f015 构建与带 console.log 的调试包上复现；干净 HEAD 重打后 4/4 正常退出（见文末追加）。**原因未彻底查清**，当作可疑点留档。
2. **Pro exe：走完完整流程后关主窗，进程驻留**（空状态退出正常）。**待查**。
3. GPT 终审的结构性 backlog（未做，需下一轮）：图表主题/数字排版、信息层级与主操作唯一化、预览三栏重构、欢迎页焦点、
   空状态区分等（见 batch1~4 的 TOP 5 清单）。

## 追加（独立复核之后）

- 复核指出 Round 2 的巡检是 232f015（去 Emoji）之前跑的 → 01:36 起在最终代码上重跑三套：Pro 127（751s）、Pro Max 114、欢迎页 3，均 0 error（`sweep_rerun_2026-12-27.log` 已覆盖为新时间）。
- **关窗 bug 追查（已定位到步骤，未修）**：
  - 源码 `python -m pro_max` 关主窗同样卡住（早前「源码正常」的结论是错的：那次把 WM_CLOSE 也发给了附带的控制台窗口）。
  - 临时 console.log 抓 stderr：`onClosing allowClose=false` → `onCloseReady` → `leaveWindow animated=true particles=true` → `fadeOut.start() running=true dur=320`；之后 `onFinished` / `onStopped` 都不来，连 1s 的 QML Timer 也不触发；但再发一次 WM_CLOSE 时 `onClosing` 还能打印（消息循环在）。
  - → 不是 frozen 特有、也不是这轮 UI 改动引入；窗口在 leaveWindow 之后的 QML 动画/Timer 全不走。**待修**（临时只读日志已撤）。
- **02:10 复查**：撤掉临时 console.log、从干净 HEAD 重打 pro_max 后，`exe_deep_test.py pro_max` 连续 4 次 WM_CLOSE `exit_code 0`（含 `--with-e2e` 的 8/8、启动 1.77s、内存 267.4 MB）。之前多次 timeout 的触发条件未定位（是否与带 console.log 的调试包有关未证实）。**当前最终包关窗正常**；
  另：源码 `python -m pro_max` 无重定向启动时 WM_CLOSE 也正常退出（rc 0）——之前「源码也复现」的结论是在带调试日志的版本上测的。
