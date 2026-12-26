# Pro / Pro Max ↔ 前身 · 深对比审查 第二轮（2026-12-26）

> 第一轮（`parity-deep-audit-2026-12-26.md`）只做「顶层符号 + 中文文案」两类清点 → 修掉 G-01..G-11。
> 本轮补三层新对比：**类方法层**、**对话框 / 入口层**、**菜单 / 快捷键层**，回答一个问题：**是不是完全继承了？**
> 结论先说：**还没有完全继承**。新发现 2 个「有壳没入口」级别的缺口（G-12 / G-13），其余为深化项。

## 1. 机器清点（复跑 `tools/parity_symbols.py` / `tools/parity_strings.py`）

| 项 | Fusion v2.3.40 | Ultra v3.2.10 |
|---|---:|---:|
| 顶层函数 | 17 | 271 |
| 顶层类 | 24 | 96 |
| 「名字（含共享包）找不到」的顶层函数 | 11 / 17 | **61 / 271**（第一轮 72 → 61） |
| 中文文案字面量（len≥4） | 896 | 2849 |
| 未逐字命中 | 506 (56%) | **1919 (67%)**（第一轮 1952） |

**61 条 Ultra 未匹配**：与第一轮 §3.1 归类表同桶，无新面孔——
Qt/QSS/字体/日志/启动环境专属（该丢）、改名或共享包吸收（已等价）、UI glue（PySide 窗口方法 → 新版 action 或 QML）。
**11 条 Fusion 未匹配**：同上轮结论（旧 PySide 资源路径 / 图标 / QDialog 握手，QML 重写后该丢）。

## 2. 类方法层（新）

做法：抽 Ultra 96 个类的成员方法名，与 pro_max 的 py + QML 全量标识符（7297 个名字）求差。
名字命不中 ≠ 功能缺（QML 是重写，Python 侧多数被 action 化），**只按类人判**：

| Ultra 类（方法数） | 未命中 | 判定 |
|---|---:|---|
| PreviewDialog (115) | 113 | QML 重写（`PreviewDialog.qml` 等 12 件 + e2e 9/9）等价 |
| ProfessionalWindow (118) | 112 | QML 重写 + 24 action（`extra_actions*.py` + `wiring.py`）；等价 |
| MainWindow (95) | 88 | `Main.qml` 重写；等价（但工具菜单见 G-12） |
| SplashAnimation (38) | 34 | `motion/SplashAnimation.qml` 已有；**主流程未触发**（深化项） |
| MappingDialog (29) | 26 | `MappingDialog.qml` 重写；等价 |
| ExportConfirmDialog (24) | 22 | `ExportConfirmDialog.qml` 重写；等价 |
| **LoadSimulationDialog (23)** | 22 | **模型层已迁（`pro_max/analysis/loadsim_model.py`，含 LoadSimulationModel / presets / batch / sensitivity）；QML 没有对应窗口** → 见 G-12 |
| GroupPeriodEditDialog (23) | 16 | `strategy/GroupPeriodEditDialog.qml`；等价 |
| Config (62) | 15 | `services.config` 的迁移版本（migrate 到 v14–v20 是旧 config 版本链） |
| ColumnTypeHeader (15) | 14 | 并在 MappingDialog 里（QML 重写） |
| _GroupTreeController (16) | 13 | StrategyManager 的树在 QML 里（`strategy/StrategyManager.qml`） |
| FileListWidget (13) | 12 | `FilePanel.qml` |
| ProcessingThread (16) | 12 | pro_max/pipeline 重写 |
| ChargeDischargeManagerDialog (13) | 11 | `strategy/StrategyWindow.qml` + strategy_bridge |
| _PerGroupSettings (15) | 11 | Preview 的分组设置在 `preview_model`/`dialog_sessions` |
| DataPreviewDialog (10) | 9 | `PreviewDataPanel.qml` |
| TourOverlay (11) | 9 | `motion/TourOverlay.qml`；无触发点（深化） |
| SimulationConfigDialog (10) | 8 | `auxiliary/SimulationConfigDialog.qml` 已有；**无入口**（G-13） |
| PVFeedbackDialog / PVMonthMatchDialog / ProfessionalModeDialog | — | `auxiliary/*.qml` 已有；**无入口**（G-13） |
| ParkSimDialog (5) / SchemeComparisonDialog (4) / LoadSimDialog (7) | — | **Ultra 自身只有定义、零调用** → 不是缺口 |
| 其余（RippleButton/Glow/Toast/WindowAnimator/Anim/Particle…） | — | `motion/` 16 件已迁，见 B8-08（部分挂主窗） |

## 3. 对话框 / 入口层（新）——本轮主发现

| Ultra 入口（来源） | Pro Max | 状态 |
|---|---|---|
| ProfessionalWindow 24 个按钮 + importPrice | `ProfessionalWindow.qml` action → `services.actions` | ✅ 25/25 |
| PreviewDialog 的「专业模式」→ ProfessionalModeDialog | `command('professional')` 直接开 Pro 窗口 | ✅ 等价（旧 chooser 已废） |
| PVFeedbackDialog | `pvFeedback` action（文本/表格结果） | ✅ 功能等价；aux 窗口未接（G-13） |
| PVMonthMatchDialog | `importPv` → 自动月份匹配（`auto_match_pv_months`） | ✅ 功能等价（少了人工确认步骤）；aux 窗口未接（G-13） |
| SimulationConfigDialog（月模拟配置） | `simulation` action 是「按当前特征 7 天模拟」的统计版；**`auxiliary/SimulationConfigDialog` 无入口** | ✅ G-13 已修（948b221） |
| MainWindow「负荷模拟」按钮 → LoadSimulationDialog | **无对应窗口 / 无 service** → `app.invokeTool("simulation")` → 「功能尚未连接」 | ✅ G-12 已修（948b221） |

**G-12【已修 948b221】主窗「工具」菜单 5 个入口是空壳**
- 证据：`pro_max/qml/Main.qml` 的 `app.invokeTool("simulation"/"diagnosis"/"economics"/"optimization"/"batch"/"retry"/"reopen_preview")`（Main.qml:294/495/501/507、WorkbenchDialogs.qml:612/626/739）；`pro_max/bridge/app.py:2033-2050` 查 `self._services.get(name)` ——
  `build_app_services()` 只有 `preview_*` / `price_periods` 等 15 个键，**没有** simulation/diagnosis/economics/optimization/batch/retry/reopen_preview → 走 `toolRequested.emit(name, options)`，而 `toolRequested` **全仓库无监听** → 再弹「功能尚未连接」。
- 后果：Pro Max 主窗 工具菜单的「批量处理项目… / 储能诊断… / 经济测算… / 参数优化… / 负荷模拟」点了只弹提示；Ultra 里这 5 个都是真入口（其中「负荷模拟」是 `LoadSimulationDialog`，`loadsim_model.py` 已迁但无 UI）。
- 修法（下一步）：要么在 `app_services` 里注册这几个 service（接到对应桥/流程），要么把菜单项直接跳到 ProfessionalWindow 对应 action；负荷模拟窗口还需补 QML。

**G-13【已修 948b221】`auxiliary` 4 个对话框「有组件无入口」（B8-07 只做到模型+组件+单测）**
- 证据：`pro_max/bridge/auxiliary.py` 定义了 `openMode / openFeedback / openSimulation / openMatch`（:164/:214/:276/:409）与 `modeAccepted / feedbackAccepted / simulationAccepted / matchAccepted`（:36/:40/:41/:43）——
  全仓库 grep：**open\* 零调用方、accepted 信号零监听**；QML 侧只有 `ProfessionalWindow.qml` 底部 `Aux.AuxiliaryHost { api: bridge.auxiliary }`（挂载），没有任何地方 `bridge.auxiliary.openX()`。
- 后果：`auxiliary/ProfessionalModeDialog.qml`、`PVFeedbackDialog.qml`、`SimulationConfigDialog.qml`、`PVMonthMatchDialog.qml` 实际打不开（B8-07 台账写的「已接」只到组件层）。
- 修法（下一步）：在 ProfessionalWindow 加按钮 / 或把 `simulation` 按钮改成 `aux.openSimulation()`，并把 `simulationAccepted` 接到 `model.set_simulated(...)`；`matchAccepted` 接到 `set_pv_profile`。

## 4. 菜单 / 快捷键层（新）

- Ultra `MainWindow._create_menus`（L24638）：文件（添加文件/清空列表/删除选中/输出目录/保存/加载/最近文件/导入配置/导出配置/退出）、视图（深色模式）、工具（批量处理项目）、帮助（快捷键/用户手册/重新导览/查看日志/关于）。
- Pro Max `Main.qml` menuBar：`文件(&F)`（添加文件 / 移除选中 / 清空列表 / 保存项目 / 加载项目 / 输出目录 / 最近文件 / 导入配置… / 导出配置… / 退出）、`视图(&V)`（深色模式）、`工具(&T)`（批量处理项目… / 储能诊断… / 经济测算… / 参数优化… / 检查可选依赖 / 负荷模拟 / 健康评分）、`帮助(&H)`（快捷键一览 / 重新启动导览 / 查看日志 / 用户手册 F1 / 设置 / 关于）。
- 名称层面：Ultra 有的条目 Pro Max 都有；**但「工具」菜单的 5 个条目是 G-12 的空壳**。

## 5. 结论

**还没有完全继承。** 本轮新增 2 个缺口（G-12 / G-13，均属「入口层」）—— 当日已修（948b221，见下）；第一轮留档的深化项仍在：

| 编号 | 内容 | 状态 |
|---|---|---|
| G-12 | 主窗工具菜单 5 个入口空壳 → 已修：invokeTool 无 service 时 `_tool_fallback_route` 改跳「打开专业分析窗口 A」 | ✅ 已修 948b221 |
| G-13 | auxiliary 对话框无入口 → 已修（部分）：ProfessionalWindow 加「负荷模拟配置…」→ `bridge.auxiliary.openSimulation()`，`simulationAccepted` → `_on_simulation_accepted` → `simulation_apply.apply_simulation_configs` | ✅ 已修 948b221（openMatch/PVMonthMatch 仍无入口，importPv action 已等价覆盖） |
| B8-08 深化 | SplashAnimation / TourOverlay / RippleButton / GlowProgressBar / MappingProgressTransition / BlueprintTransition 无触发点 | ⚠ 深化项 |
| 口径 | pareto 25 年 NPV vs economic_summary 10 年 | ⚠ 并存未统一 |
| simulation | `simulation` action 是统计版，非 Ultra SimulationConfigDialog 全功能 | ⚠ 与 G-13 同根 |

## 6. 已修记录（948b221）

- **G-12**：`pro_max/bridge/app.py::_tool_fallback_route(name, preview_ui)` —— `AppBridge.invokeTool` 在 `app_services` 无 service 时，对 simulation / diagnosis / economics / optimization / batch 先调 `preview_ui.openProfessional("A")`（打开专业分析窗口），不再弹「功能尚未连接」。
- **G-13**：`ProfessionalWindow.qml` 新增「负荷模拟配置…」按钮 → `bridge.auxiliary.openSimulation()`；`ProfessionalBridge._on_simulation_accepted(configs)` → `pro_max/professional/simulation_apply.py::apply_simulation_configs(model, configs)` —— 按 Ultra `_execute_simulation` 的三种策略（平均曲线 / 最大需量日保留 / 循环复制）把目标月写成该月真实天数的模拟负荷，再 `invalidate()` + `recalculate()`。
- 测试：`tests/test_promax_simulation_apply.py` 5 条（average / cycle copy / noop / QML openSimulation 入口 / `_tool_fallback_route`）。
- 未做（留档）：`openMatch`（PVMonthMatchDialog）仍无 QML 入口 —— importPv action 的自动匹配已等价覆盖；`openFeedback` / `openMode` 同（pvFeedback action / command('professional') 已等价）。
- 回归：pytest 1318 passed。

- 补充（7e028ac）：`openFeedback` / `openMode` 也加了 QML 入口（ProfessionalWindow「光伏返送（对话框）」「专业模式选择…」）；offscreen 实测点按钮 → `activeDialog == "feedback"`；此前实测「负荷模拟配置…」→ `simulation`、`importPvMatch` → `match`。至此 auxiliary 4 个对话框全部有入口 + 有监听。

## 7. 深化项与口径 —— 结论（2026-12-26 第三轮）

| 项 | 结论 | 理由 |
|---|---|---|
| SplashAnimation | **不接主流程** | Pro Max 启动 0.18s（Ultra 1.03s），叠 startup splash 是负优化；组件与自测仍在 `motion/` |
| TourOverlay | **不接**（已有等价） | 主窗「重新启动导览」→ `WorkbenchDialogs.openTour()` 的 tourDlg 已在（菜单可用）；TourOverlay 是 Ultra 的全屏导览版 |
| RippleButton / GlowProgressBar | **不接** | 主窗/专业窗口按钮统一用 `LgBtn`（主题一致性）；全局替换是视觉重做，不在收尾范围 |
| MappingProgressTransition / BlueprintTransition | **不接** | QML 映射对话框自带进度条（QML 原生）；transition 层要盖全屏，与现在流程冲突 |
| pareto 25 年 vs economic_summary 10 年 | **保持双口径** | Ultra 的 `_run_pareto_analysis` 本来就是 25 年/2%衰减/第10年换电；`economic_summary` 是 10 年含税模型。两者同名不同义，报告并存记录——统一会在数值上偏离 Ultra 原口径 |
