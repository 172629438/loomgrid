# 用户视角全业务流走查 · 2026-12-24（夜）

聚合工具：`tools/user_walkthrough.py`（依次跑 ui_audit / ui_dialog_audit / e2e_pro / e2e_promax）
聚合报告：`build_release/user_walkthrough_report.json`

一条用户路径：主窗控制 → 加文件 → 映射 → 预览（含专业模式） → 导出确认 → 生成 → 报告。

## Pro

| 步骤 | 用户动作 | 结果 | 证据 |
|---|---|---|---|
| 菜单 | 点「文件」菜单 → MenuItem 0→7 | 有反馈 | ui_audit |
| 主题 | 点「切换主题」（或 视图→暗色主题） | themeName 变 | ui_audit |
| 快速模式 | 点 CheckBox | tools.quickMode 变 | ui_audit |
| 时段策略 | 顶栏「时段策略」→ StrategyManager（71 钮）→ 点「添加策略组」「关闭」 | ok | ui_dialog_audit |
| 加文件 | `addFiles`（原生文件对话框离屏点不了）| — | e2e_pro |
| 映射 | MappingDialog（52 钮）→ 真点「确认」→ state scanning | ok | ui_dialog_audit / e2e_pro |
| 专业模式 | command('professional') → ProfessionalModeDialog（8 钮）→ 点「纯光伏消纳」→「进入分析」→ ProfessionalWindow（65 钮）→ 点「关闭」 | ok | ui_dialog_audit |
| 预览 | PreviewDialog（163 钮）→ 真点「确定」→ confirm | ok | ui_dialog_audit / e2e_pro |
| 导出确认 | ExportConfirmDialog（44 钮）→ 真点「确定生成」→ generating → done | ok | ui_dialog_audit / e2e_pro |
| 全流程 8 场景 | normal / resume / quick / cancel / batch / badfile / badonly / retry | 8/8 PASS | e2e_pro |

## Pro Max

| 步骤 | 用户动作 | 结果 | 证据 |
|---|---|---|---|
| 菜单 | 点「文件(&F)」菜单 | 有反馈 | ui_audit |
| 主题 | 浅色/深色 | themeName 变 | ui_audit |
| 快速模式 | CheckBox | quickMode 变 | ui_audit |
| 全流程 7 场景 | normal / quick / cancel / batch / badfile / badonly / retry | 7/7 PASS | e2e_promax |
| 对话框按钮 | 走 bridge 槽（`mp.confirm()` / `ep.confirm()` / `pv.finish()`） | — | **未 QTest 真点** |

## 没做到 / 限制（诚实）

- Pro Max 的对话框按钮还是 bridge 调用，不是 QTest 鼠标点（Pro 六个对话框已真点）。
- 原生「添加表格文件」文件对话框、系统目录打开（QDesktopServices）在离屏环境点不了。
- 「逐按键」仅覆盖安全控件（不点退出/清空/删除这类破坏性按钮）。
- `ui_dialog_audit.py` 写完报告后在离屏 QML teardown 阶段会非零退出（报告 & final_state 完整）；聚合器以报告本身判过（final_state=done + 6 个对话框有点击）。
