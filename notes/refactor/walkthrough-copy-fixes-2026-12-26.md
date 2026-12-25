# 走查 60 条 · UX 文案/交互收尾（2026-12-26）

> 依据：`verify-walkthrough-logic-2026-12-25.md` 的 54 条复核表（属实 34 / 部分属实 17 / 不属实 3）。
> 文案决策：GPT-6.3 Astra，见 `gpt-a-walkthrough-copy-prompt-2026-12-26.md` → `gpt-a-walkthrough-copy-2026-12-26.md`。
> 本轮 = 第 1 批（术语统一 + 提示补齐）。第 2 批（交互类）= `walkthrough-copy-fixes-2-2026-12-26.md`。

## 第 1 批 · 已改（GPT 决策 D1–D11）

| 条 | 问题 | 改动（文件） | 改后 |
|---|---|---|---|
| #17 | 开始生成/开始处理/生成图表 三套文案 | `pro/qml/Main.qml` 主按钮 | 「开始生成」→「开始处理」（与菜单、Pro Max 一致） |
| #17 | Pro 预览主按钮叫「确定」（语义模糊） | `pro/qml/PreviewDialog.qml` footer | 「确定」→「生成图表」（与 Pro Max 一致）；`tools/e2e_pro.py` QTest 查找文本同步改「生成图表」 |
| #17 | Pro Max 空态引导写「③ 开始生成」 | `pro_max/qml/FilePanel.qml` | 「③ 开始处理」 |
| #60 | 文件面板用词不一致 | `pro_max/qml/FilePanel.qml` + `pro_max/qml/Main.qml` | 「数据文件」→「输入文件」；「添加」→「添加文件」；「删除」→「移除选中」；空态「选择文件」→「添加文件」；菜单 Action「删除选中」→「移除选中」 |
| #59 | 主题命名：暗色主题 vs 深色界面 | `pro/qml/MainMenuBar.qml` + `pro_max/qml/Main.qml` | 两端统一「深色模式」（GPT D4）；`tools/ui_audit.py` 的菜单项查找文本同步 |
| #28 | Max 侧「一键最大需量」无说明 | `pro_max/qml/PreviewStrategyPanel.qml` | 去 ⚡，按钮名「一键最大需量」；ToolTip「将分组的当月最大需量（负荷峰值）设为计费容量线」（同 Pro hint） |
| #29 | 「忽略负荷负值」无解释 / 两端不同文 | `pro_max/qml/ProfessionalWindow.qml` + `pro/qml/ProfessionalWindow.qml` | Max 加 ToolTip；Pro helpText 同步为「负值通常表示光伏返送。启用后，空间计算将忽略负荷负值。」（GPT D6） |
| #33 | 快速模式确认页「返回预览窗口」是死按钮 | `pro/pipeline/runner.py` confirm_payload + `pro/qml/ExportConfirmDialog.qml`；`pro_max/bridge/app.py` `_decode_run_dialog` + `pro_max/dialog_sessions.py` `ExportSession(quick_mode)` + `pro_max/bridge/run_dialogs.py` `ExportBridge.quickMode` + `pro_max/qml/ExportConfirmDialog.qml` | 确认 payload 带 `quick_mode`；`visible: !quickMode` 隐藏「返回预览窗口」（GPT D7：隐藏不禁用） |
| #52 | Max 预览图滚轮无提示 | `pro_max/qml/PreviewDialog.qml` footer | 常驻弱提示「图表区：滚轮切换分组　Ctrl+滚轮缩放」（GPT D8） |
| #22 | 「撤销识别」范围夸大（实际是最近一次识别/上次配置/可视化选列之前） | `pro/qml/MappingDialog.qml` + `pro_max/qml/MappingDialog.qml` | 改名「撤销上次映射」；ToolTip「恢复到上次自动识别、应用上次配置或可视化选列之前的状态。」（GPT D9） |
| #18 | 「跳过此文件」粒度不明 | `pro/qml/MappingDialog.qml`（两处）+ `pro_max/qml/MappingDialog.qml`（两处） | 保留文案；ToolTip「跳过此文件中的所有工作表，继续处理下一个文件。」（GPT D10） |
| #26 / #34 | 筛选下「全选」= 全体（含隐藏行） | `pro/qml/PreviewDialog.qml`（`root.v.search`）+ `pro_max/preview_model.py` `ui_state().filterText` + `pro_max/qml/PreviewDataPanel.qml` | 筛选生效时在全选旁显示弱提示「含筛选隐藏的分组」/「全选 / 全不选 含筛选隐藏的分组」；行为不变（GPT D11） |

## 第 1 批 · 没改的（写明原因）

| 条 | 原因 |
|---|---|
| #29 其余 3 个开关（需量限制/净需量法/降需测算） | GPT 建议补 tooltip，但读码：`net_demand` / `demand_reduce` 在 `pro_max/professional/` 只出现在 model 字段与校验列表，**没有计算消费点**（grep 仅 model.py:214-216/290-291/1185）。给它们写「会怎样」的说明=承诺未实现 → 不加。`need_capacity`（mode C 用）在 `model.py:1185` 有消费，但行为是「不开就不传 billing」；不写 tooltip，留待专业模式语义梳理时一起做。 |
| #15 「删除」按钮 | 随 #60 一起改为「移除选中」（确认框早已写明「不会删除磁盘上的源文件」）。 |
| #30 脱敏按钮 disabled | 能力位 `desensitize` False → 按钮禁；等 C1 capabilities 统一处置（见 pro-max 收尾台账）。 |

## 验证

- `python -m pytest tests -q` → 1269 passed
- `python tools/e2e_pro.py` → 8/8 PASS（含 resume：返回预览窗口；quick：确认页无返回按钮不影响）
- `python tools/e2e_promax.py` → 8/8 PASS
