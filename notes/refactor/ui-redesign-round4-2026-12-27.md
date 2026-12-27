# UI 彻底重构 · 第 4 轮落地（2026-12-27）

这一轮把 **Pro Max 预览家族（C12）** 全部换上 Fluent，并补上老版对照表。

| 批 | 内容 | commit |
|---|---|---|
| 批 16a | `pro_max/qml/PreviewDialog.qml` 594→2194 行（顶部 数据/设置 + 图表工具栏 上一组/下一组/适应窗口/缩放/网格视图/交互模式/导出 + 底部 返回/取消/生成图表/更多）＋ `PreviewChart.qml` 672→1910 行（图表为中心 + 网格视图） | `2aa15f7` |
| 批 16b | `PreviewCurvePanel` 721→1352 行 · `PreviewDataPanel` 360→951 行 · `PreviewOutputPanel` 405→803 行 | `e398827` |
| 批 16c | `PreviewStrategyPanel` 646→1072 行 · `PreviewPopups` 503→1038 行 | `fe7fc4b` |
| — | 老版（Fusion / Ultra）逐项对照表 `old-vs-new-comparison-2026-12-27.md` | `9a5a48a` |

## 本轮发现与修复

- **e2e_promax cancel 场景失败**：新预览窗的按钮是局部组件 `WorkButton`（类名不是 `Button*`），e2e 的 `cls_prefix='Button'` 过滤把它滤掉了 → 去掉 cls_prefix（靠 prefer_bottom 取最底那个）。
- **4 张预览页签截图一模一样**：C12 宽屏才默认展开右侧设置栏（`layoutBand===3`，width≥1320）；shot 脚本只 set 了 width → 再补 `navigationRequested/settingsRequested = true`，4 张图现在各不相同了。
- **策略管理截图缺失（15→14）**：「充放电策略管理」按钮现在只在「策略」页签显示 → shot 脚本切 `currentTab=2` + `StrategyManager.openManager()` 兜底。
- **QML 编译失败**：GPT 在 `PreviewStrategyPanel` 的 TextField 上写了 `locale: Qt.locale("C")`（TextField 无此属性）→ 删。
- 测试适配：`test_ui_review_regressions` 的 PreviewDialog token 断言改成新 token 名。

## 验收证据

- `python -m pytest tests -q` → **1379 passed**（`build_release/pytest-redesign-round4.txt`）
- `e2e_pro` → 9/9；`e2e_promax` → **8/8 PASS**
- 截图：pro/pro_light 各 12 张、promax/promax_light 各 15 张（深/浅已重拍）
- `tools/acceptance_bundle.py --with-walkthrough` → 刷新 `build_release/acceptance-latest.json`
- `HEAD == origin/main == 85bdda4`（16c 是 `fe7fc4b`；之后 docs：9a5a48a 对照表、85bdda4 本轮报告 + acceptance）

## 仍未做（下一轮）

- 策略管理（C7 / C15）：pro 与 pro_max 的 StrategyManager / StrategyWindow / ProvinceStrategyEditDialog / GroupPeriodEditDialog / PeriodEditDialog / StrategyButton
- Pro Max 辅助窗（auxiliary/*：SimulationConfigDialog / PVFeedbackDialog / ProfessionalModeDialog / PVMonthMatchDialog / AuxiliaryWindow）
- 界面密度 / 跟随系统
- 缺字形残留：pro/PreviewNumber.qml、pro/strategy/StrategyManager.qml、pro_max/PreviewDataPanel…（上轮已查的部分）等
