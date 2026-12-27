# UI 彻底重构 · 第 3 轮落地（2026-12-27）

继续第 1/2 轮。这一轮把「专业分析」与 Pro 预览窗也换上了 Fluent 外壳。

| 批 | 内容 | commit |
|---|---|---|
| 批 13 | **Pro 专业分析四件**：`pro/qml/ProfessionalWindow.qml`（786→2268 行，左 分析参数/充放时段/系统参数/设备参数 + 右 月度汇总/每日详情/空间预览 + 推荐配置 metric）、`ProfessionalModeDialog`、`SimulationConfigDialog`、`PVFeedbackDialog` | `b7a9699` |
| 批 14 | **Pro Max 专业分析**：`pro_max/qml/ProfessionalWindow.qml`（2037→6070 行，五业务页签：导入数据/负荷分析/容量配置/经济测算/报告 + 左参数 accordion + 右结果画布 + 底部 更多工具/导出CSV/导出报告/关闭） | `f464f4d` |
| 批 15 | **Pro 负荷曲线预览与设置**：`pro/qml/PreviewDialog.qml`（2326→4579 行，阶段条 + 左树形数据导航 + 图表画布 + 底部 模板/数据工具/下一步生成确认/生成图表） | `756c9ed` |

## 审校时修掉

- GPT 引入的缺字形符号：`▾ ▸`（Pro Max ProfessionalWindow accordion → `－/＋`；「更多工具 ▾」去符号）；`▾ ◂ ▸ ◀ ▶ ▴`（Pro PreviewDialog → `← → － ＋` 或去符号）。

## 验收证据

- `pytest tests -q` → **1379 passed**（`build_release/pytest-redesign-round3.txt`）
- `e2e_pro` → **9/9 PASS**；`e2e_promax` → **8/8 PASS**
- 截图：pro/pro_light 各 12 张、promax/promax_light 各 15 张（深/浅都重拍）
  - `pro_light/pro_04b_professional_window.png`、`promax_light/pro_max_04_professional.png`、`pro_light/pro_03_preview.png`

## 未做（下一轮）

- **Pro Max 预览家族**（C12：PreviewDialog + PreviewChart / PreviewCurvePanel / PreviewDataPanel / PreviewOutputPanel / PreviewStrategyPanel / PreviewPopups）
- **策略管理**（C7 / C15：pro 与 pro_max 的 StrategyManager / StrategyWindow 等）
- **Pro Max 辅助窗**（auxiliary/*：SimulationConfigDialog / PVFeedbackDialog / ProfessionalModeDialog / PVMonthMatchDialog / AuxiliaryWindow）
- 界面密度 / 主题跟随系统；老版对照表；acceptance-latest 刷新
