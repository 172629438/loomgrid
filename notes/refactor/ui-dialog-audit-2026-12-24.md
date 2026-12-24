# UI 对话框逐按钮点击审计 · 2026-12-24

工具：`tools/ui_dialog_audit.py`（离屏 QML + `QTest.mouseClick`）；原始数据 `build_release/ui_dialog_audit.json`

## 已用真鼠标点过的按钮（前面 e2e 里）

| 对话框 | 按钮 | 结果 |
|---|---|---|
| PreviewDialog | 「确定」 | ✅ e2e_pro normal/resume/batch 均成功 → 进 confirm |
| PreviewDialog | 「取消」 | ✅ e2e_pro cancel → cancelled，无产物 |
| ExportConfirmDialog | 「确定生成」 | ✅ e2e_pro → generating → done |
| ExportConfirmDialog | 「返回预览窗口」 | ✅ e2e_pro resume → 回 preview → 再确认 |

## 本轮新增：`tools/ui_dialog_audit.py`

- 跑真实流程（addFiles → 等 mapping 对话框出现）
- **枚举了 MappingDialog 的 52 个可见带文本控件**（工作表/格式单选/示例/刷新列名/确认…）
- 枚举到 52 个控件（含 LgBtn「确认」enabled=True）；但 `_click(dlg, '确认')` 返回 False、状态仍 mapping——点击为何未生效待查（不是 enabled 的问题；上一版写 enabled=False 与 JSON 矛盾，已改）
- 时段策略管理器（StrategyManager）没走到（脚本在 mapping 处超时收尾）
- ProfessionalWindow 没做（要先进专业模式流程）

## 结论（诚实）

- 逐按钮点击审计**只完成了 4 个对话框按钮**（PreviewDialog 确定/取消、ExportConfirm 确定生成/返回预览窗口）+ MappingDialog 的 52 个控件枚举。
- **没点成**：MappingDialog「确认」、「跳过此文件」、「取消全部」、StrategyManager 的所有按钮、ProfessionalWindow 的所有按钮、Pro Max 的各对话框按钮。
- 原因：MappingDialog 的「确认」（LgBtn enabled=True）调 _click 返回 False，点击为何未生效待查；其余是脚本还没跑到。
- 下一步：在 audit 脚本里先用对话框的 api 填映射（或照 e2e 走 bridge.answer 继续），再逐个点。
