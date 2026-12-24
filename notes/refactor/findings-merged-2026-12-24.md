# 双方发现汇总 · 互审 · 确认问题（2026-12-24 深夜 → 25 凌晨）

## 来源与数量

| 来源 | 文件 | 条数 / 结论 |
|---|---|---|
| 我（金轮）实测 | 本文件 §1（A–J） | 10 项 |
| GPT 深审 05–10 | `gpt-review-05..10.md` + `gpt-selfcheck-02.md` | 32❌ → 3 保留 / 18 降级 / 1 反驳 / 10 撤回 → 已修 7 |
| GPT 深审 11–14 | `gpt-review-11..14.md` | 44 模块 36❌ 5⚠ 3✅（未复查） |
| GPT 用户视角走查 | `gpt-walkthrough-01.md` | 60 条：P0 12 / P1 38 / P2 10（可确认 26 / 待验证 36） |
| GPT 审我的清单 | `gpt-review-16-selfcheck-of-my-findings.md` | A–J：成立 2 / 需补证 4 / 表述有问题 4 + 5 条补充建议 |

## §1 我（金轮）的发现清单（A–J）

A. `QTest.mouseClick` 传 QQuickItem → TypeError 被 except 吞 → 部分点击路径未发生真实鼠标事件；改 `btn.window()` 后真点生效。
B. `e2e_pro.EngineBundle` 未 `bind_professional_flow(ProfessionalFlow)` → 「专业模式」报「专业分析窗口服务尚未初始化」。
C. Pro Max 坏文件：MappingBridge 置 `_pending_skip` + notice；要 acknowledge() 才 skip。
D. Pro Max `clearFiles()` 走 `_ask('确认清空')` → `question` 信号 → `respond(token, True)` 才清。
E. Pro Max 失败后 busy 仍 True 到 `_finish_timer`（40 ms）；`addFiles` 异步。
F. K1–K10 无参数载体 → 建 `core/conventions.py`；K7 split 接 `greedy_dispatch_annual`；其余仅参数/默认。
G. 05–10 批 32❌ 经复查 + GPT 自查：3 保留 / 18 降级 / 1 反驳 / 10 撤回；已修 7 条。
H. Pro 六个对话框 QTest 真点成（52/163/44/71/8/65 钮）。
I. e2e_pro 5→8 场景、e2e_promax 4→7 场景。
J. `ui_dialog_audit` 写完报告后离屏 teardown 非零退出（0xC0000409/0xC0000005）。

## §2 我审 GPT（走查 60 条）· 抽查 6 条

| # | GPT 说 | 我的判定 | 依据 |
|---|---|---|---|
| 04 | 「启用容量线（仅控制编辑权限）」名实冲突 | **属实** | `pro/qml/PreviewDialog.qml:1355` 原文就是这句 |
| 14 | Pro Max「清空」没有确认（待验证） | **不属实** | `clearFiles()` 走 `_ask('确认清空')` → `question` 信号（e2e 实测要 respond 才清）|
| 16 | Pro Max 快速模式只有四个字 | **部分属实** | FilePanel text: "快速模式"；另有 ToolTip「跳过预览，使用已保存的默认参数」（hover 才见）|
| 24 | 「暂停」调的是 pauseLogs | **属实** | `pro_max/qml/MonitorPanel.qml:291 onToggled: app.pauseLogs(checked)` |
| 54 | 「×」按钮 | **属实** | `PreviewStrategyPanel.qml:322 text: modelData + "×"`（倍率快捷值）|
| 13 | Pro Max `done → reporting → done` | **属实** | e2e 状态序列里见过 |

其余 54 条未逐条复核。按 05–10 的经验：**GPT 的方向可参考，级别不可直接采信**（它在自查里承认过 P0 判得激进）。

## §3 他审我（gpt-review-16）要点

- **成立 2**：C、D（异步确认机制合理）；但 D「统一接受所有 question」有测试风险。
- **需补证 4**：B（因果链要核实际启动/绑定路径）、G/H/I（数量自洽但需回归证据；「点了」≠「生效」）。
- **表述有问题 4**：
  - A：说「全是假象」范围过大 → 应说「部分点击路径未证明发生真实鼠标事件」；
  - E：混淆失败通知 / 任务结束 / 异步就绪；
  - F：参数载体 ≠ 口径落地，且没交代 K1；
  - J：teardown 归因未坐实，非零退出应作为真实缺陷保留。
- **它补的 5 条**：历史测试可信度追溯（fallback>0 → 判失败）；完整 UI 闭环 + 拒绝/取消分支；任务生命周期不变量（终态唯一 / busy 必释放 / 失败可重试 / 旧回调不污染）；golden cases（尤其 K7 财务影响）；统一可复现验收证据包。

## §4 确认的问题（进入修）

**已修（本轮）**：05–10 保留 3 条 P0 + 4 条机制成立项；QTest mouseClick 根因；ProfessionalFlow 绑定缺口；K1–K10 参数载体 + K7 split 接线。

**确认 / 待修（交 GPT 修 → 我二次审查）**：
1. GPT 走查中经抽核属实的文案/命名类：04（容量线文案）、24（暂停=暂停日志）、54（×按钮）、16（快速模式无说明）。
2. 11–14 深审的 36❌（未复查）——先抽查再定。
3. fallback 严格模式：`fallback > 0 → 测试失败`。
4. K7 golden case（小规模可手算，默认口径 + split 口径）。
5. `ui_dialog_audit` 离屏 teardown 非零退出（待查）。
