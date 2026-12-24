# 走查确认项 · GPT 修 → 我二次审查 → 复验（2026-12-25 凌晨）

来源：`gpt-review-17-walkthrough-fixes.md`（GPT 出的最小修补）· `findings-merged-2026-12-24.md`（确认清单）
复验：pytest **1206 passed**、e2e_pro **8/8**、e2e_promax **7/7**、ui_audit 两个程序全部「有反馈」。

## 4 条文案/命名修补（GPT 出 → 我核 → 应用）

| # | 文件 | 原文 | 新文 |
|---|---|---|---|
| 04 | `pro/qml/PreviewDialog.qml` ~1355 | `text: "启用容量线（仅控制编辑权限）"` | `text: "允许编辑容量线"` |
| 24 | `pro_max/qml/MonitorPanel.qml` ~288 | `text: checked ? "继续" : "暂停"` | `text: checked ? "恢复日志滚动" : "暂停日志滚动"` |
| 54 | `pro_max/qml/PreviewStrategyPanel.qml` ~322 | `text: modelData + "×"` | `text: modelData + "倍"` |
| 16 | `pro_max/qml/FilePanel.qml` ~448 | `text: "快速模式"` | `text: "快速模式（跳过预览）"` |

## 我二次审查的要点

- 四处 oldText 全文 `count == 1`（不会误改），只改 `text`，不动交互/绑定。
- `ui_audit.py` 找快速模式 checkbox 靠 `'快速' in text` 子串 → 改名后仍命中（实测「有反馈」）。
- pytest / e2e / ui_audit 全量复验通过（见上）。

## 未做（继续挂着）

- 走查 60 条里其余 54 条 + gpt-review-11..14 的 36❌：未逐条复查。
- GPT 在 review-16 提的：fallback 严格模式（fallback>0 → 测试失败）、完整 UI 闭环拒绝分支、任务生命周期不变量、K7 golden case、统一验收证据包。
- `ui_dialog_audit` 离屏 teardown 非零退出（报告完整）未解决。
