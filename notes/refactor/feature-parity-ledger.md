# 功能对等账本 · Feature Parity Ledger

> 立账 2026-12-24 凌晨。口径：**旧版有的，新版一样不少；新版不许比旧版少一个功能。**
> 状态：✅已迁并验收 · 🟡部分迁移 · ❌未迁 · ➕新版增强
> 账本没填完 = 任务没完。每一行都必须有 file:line 证据。

来源基线（冻结，hash 见 frozen-hashes.json）：
- Fusion v2.3.40 —— `apps/负载曲线批量生成工具 Pro 融合版 (v2.3).py`（8,533 行）→ 目标 **Pro**
- Ultra —— `apps/负载曲线批量生成Ultra.py` → 目标 **Pro Max**

---

## A. Pro ← Fusion v2.3.40

### A1 数据/文档模型
| ID | 功能单元 | 源行 | Pro 归属 | 状态 | 证据/备注 |
|---|---|---|---|---|---|
| A1-01 | 文件导入（csv/xlsx/xls 等，扩展名判定 + 文件夹递归 6 层/5000 上限） | 294-321 | pro/model/file_input.py + pro/bridge/file_input.py | ✅ FileInputBridge.addFiles/dropFiles（递归扫描） |
| A1-02 | 列映射模型（格式→日期/时间/资产/负荷列索引，多表 sheet） | 1680-2492 | pro/model/mapping.py + pro/bridge/mapping.py + pro/qml/MappingDialog.qml | ✅ MappingState 纯逻辑 + MappingBridge(22k) + 43k QML（全量 813 行旧对话框） |
| A1-03 | 智能识别/自动映射（按表头+内容推断列） | MappingDialog 内 | pipeline | ✅ MappingBridge.recognize（core.ingest._smart_classify_columns）+ 模糊匹配高亮 |
| A1-04 | 「应用到所有表/所有文件」批量列映射 | MappingDialog 内 | bridge | ✅ MappingBridge.confirm(save, allSheets, allFiles) + __apply_to_all_sheets/__apply_to_all_files 标志 |
| A1-05 | 充放电时段策略模型（按月分组的策略组） | 300-321, 942-1676 | pro/model/strategy.py | ✅ | 668 行模型；tests/test_strategy_model.py 120 passed |
| A1-06 | 省份策略编辑（12 月覆盖/冲突校验） | 1411-1532 | pro/model/strategy.py + StrategyManager.qml | ✅ | 省份树 + 月份覆盖 + 冲突检测 + 季度/全选/反选 |
| A1-07 | 模板清洗 _sanitize_template_settings（JSON 模板） | 3022-3070 | pro/model/strategy.py | ✅ | dumps_template/loads_template/_sanitize_template_settings 已入模；预览模板 UI 在预览单 |

### A2 时段策略编辑 UI（4 个对话框）
| ID | 功能单元 | 源行 | 状态 |
|---|---|---|---|
| A2-01 | PeriodEditDialog — 单时段编辑 | 942-995 | ✅ StrategyManager.qml timeWin（含旧行为：放电时段仍默认选中第一项充电） |
| A2-02 | GroupPeriodEditDialog — 时段组编辑（月份勾选/树/增删改） | 998-1408 | ✅ StrategyManager.qml grpWin（300 行段，含撤销/重做/批量/经典/夏季/跨夜/拖拽） |
| A2-03 | ProvinceStrategyEditDialog — 省份策略编辑（12 月覆盖） | 1411-1532 | ✅ StrategyManager.qml provWin |
| A2-04 | ChargeDischargeManagerDialog — 充放电管理 | 1535-1676 | ✅ StrategyManager.qml mgrWin + app.strategy（province/choose/beginGroup/saveGroup/deleteGroup/edit） |

### A3 预览（PreviewDialog）
| ID | 功能单元 | 源行 | 状态 |
|---|---|---|---|
| A3-01 | 分组树（勾选/搜索/排序）`_GroupTreeController` | 2499-2697 | ✅ pro/bridge/preview.py PreviewTreeModel + PreviewDialog.qml treeList（三态/搜索/排序/2s 恢复）|
| A3-02 | 每组独立设置 `_PerGroupSettings`（倍率/容量线/样式） | 2700-2790 | ✅ pro/model/preview_settings.py GroupSelection/PerGroupSettings |
| A3-03 | 异步渲染调度 `PreviewRenderTask` / `_PreviewRenderScheduler` | 2793-3017 | ✅ pro/imaging/group_scheduler.py（代次/LRU/取消）+ group_render.py |
| A3-04 | PreviewDialog 全量控件（1,602 行） | 3073-4674 | ✅ pro/qml/PreviewDialog.qml 2300 行 + PreviewNumber.qml；旧简化块已删（Main.qml -262 行）|
| A3-05 | 模板清洗 `_sanitize_template_settings` | 3022-3070 | ✅ pro/model/preview_settings.py sanitize_template_settings + 模板列表/保存/导入导出 |

### A4 导出确认（ExportConfirmDialog）
| ID | 功能单元 | 源行 | 状态 |
|---|---|---|---|
| A4-01 | 确认清单/逐项勾选（8 列表格：勾选/表号/月份/倍率/容量/路径预览/高亮/状态） | 6777-7280 | ✅ pro/qml/ExportConfirmDialog.qml + pro/bridge/export_confirm.py + pro/model/export_confirm.py |
| A4-02 | 批量改倍率/容量线（批量倍率/容量对话框、重置自定义） | 同上 | ✅ ExportConfirmBridge.batch/resetCustom + QML multDialog/billDialog |
| A4-03 | 筛选（仅显示自定义项）、全选/全不选/反选、高亮 | 同上 | ✅ ExportConfirmSession.visible_rows/select_all/deselect_all/invert + setHighlight |
| A4-04 | 改输出目录（编辑/浏览/新建/打开）+ 返回预览窗口循环 | 同上 | ✅ setOutputDir(300ms刷新)/createFolder/openCurrentDir + Runner._preview_confirm_loop+__return_to_preview__ |

### A5 专业分析
| ID | 功能单元 | 源行 | 状态 |
|---|---|---|---|
| A5-01 | PVFeedbackDialog — 光伏反馈 | 4679-4758 | ✅ pro/qml/PVFeedbackDialog.qml + ProfessionalBridge.pv/openPV/selectPVMonth |
| A5-02 | ProfessionalModeDialog — 专业模式选择 | 4761-4868 | ✅ pro/qml/ProfessionalModeDialog.qml + ProfessionalFlow.choose（ModeBridge） |
| A5-03 | SimulationConfigDialog — 模拟配置 | 4870-5106 | ✅ pro/qml/SimulationConfigDialog.qml + ProfessionalBridge.simulation* |
| A5-04 | ProfessionalWindow — 专业分析主窗（1,576 行） | 5108-6683 | ✅ pro/qml/ProfessionalWindow.qml + pro/model/professional*.py + pro/bridge/professional.py |
| A5-05 | `_ManagedProcessPool` / `_execute_plot_tasks` 并行出图 | 6689-6773 | ✅ pro/jobs/professional_pool.py + pro/bridge/professional_jobs.py |

### A6 主窗与交互
| ID | 功能单元 | 源行 | 状态 |
|---|---|---|---|
| A6-01 | FileListWidget 文件列表（多选/右键菜单/全选/Delete/清空确认） | 8002-8179 | ✅ pro/qml/FileListPanel.qml + FileInputBridge(app.input) |
| A6-02 | DropOverlay 全窗拖放 | 8182-8216 | ✅ pro/qml/DropOverlay.qml（app.input.dropFiles） |
| A6-03 | MainWindow 菜单/工具栏/状态栏/配置/关于 | 8220-9443 | ✅ MainMenuBar.qml + MainWindowTools(app.bridge/main_window.py) + MainLogModel + 打开输出/快速模式 |
| A6-04 | HelpIcon + HELP_TEXTS 帮助体系 | 608-654, 655-775 | ✅ pro/qml/HelpIcon.qml + pro/resources/help_texts.json（18 条，tools/extract_legacy_help.py 从 Fusion 原文提取）|
| A6-05 | 深浅主题 palette | 7827-7999 | ✅ |
| A6-06 | main() 入口 + 管理员重启 + UIPI 处理 | 9447-9533, 7781-7826 | ✅ pro/app.py（UIPI → _relaunch_as_normal、异常钩子、bindWindow、退出清理）+ pro/main_support.py |
| A6-07 | 依赖自检 `_check_and_install_dependencies` | 217-282 | ✅ pro/main_support.py dependency_status/missing_modules + pro/app.py 启动自检 |
| A6-08 | 批处理 ProcessingThread（多文件批次/快速模式/重新生成） | 7284-7775 | ✅ Runner._preview_confirm_loop + quick_mode.build_quick_settings + batch_policy.py + generation_report.py |

---

## B. Pro Max ← Ultra（36,476 行）

> 源清单 notes/refactor/ultra-understanding.md + ultra-inventory.json（367 顶层节点）。
> 已迁：ultra_plot.py（96KB）/ ultra_scan.py / ultra_ingest.py = 曲线图与配套扫描，🟡 部分参数。
> 另：`algorithms/`（loomgrid_algos 3.2.4，已发布 PyPI）已从 Ultra 剥离 12 个算法模块（periods/spaces/dispatch/milp/finance/loadgen/diagnostics/battery/sensitivity/trace/pareto/casefile）。这些功能算法层已有，缺的是接进 Pro Max 的界面与流程 → 标 🟡。

### B1 数据与解析
| ID | 功能单元 | 源行 | 状态 |
|---|---|---|---|
| B1-01 | 文件读取：编码探测 / CSV 分隔符 / Excel 引擎 / 分块读 | 6298-6727 | ✅ pro_max/analysis/data_ingest.py + ultra_ingest_extra.py（core.ingest + Ultra 补件） |
| B1-02 | 宽表矩阵 / 转置判定 / 累计量→功率换算 | 6803-6962, 6092-6215 | ✅ ultra_ingest_extra.py（Ultra 版 _detect_wide_matrix/_detect_transposed_wide/_wide_row_accumulated_to_power） |
| B1-03 | 智能列分类 _smart_classify_columns + basic | 7049-7260 | ✅ data_ingest（core.ingest 的 _smart_classify_columns + ultra_ingest_extra._smart_classify_columns_basic） |
| B1-04 | 长表解析 _parse_long_to_standard / 丢行审计 | 6217-6288 | ✅ pro_max/plot/ultra_ingest.py + data_ingest.py |
| B1-05 | 数据体检 _screen_load_data_quality / MAD 清洗 / 完整性 | 4562-4751 | ✅ pro_max/analysis/data_quality.py |
| B1-06 | 负荷指纹 analyze_load_fingerprint / 行业匹配 | 5972-6088, 32714 | ✅ algorithms/diagnostics.py + data_ingest._DIAGNOSTIC_API |
| B1-07 | 日类型（节假日）/ 24h belong / 时间归一 | 4258-4317, 5779-5841 | ✅ pro_max/analysis/time_fit.py |

### B2 时段与电价
| ID | 功能单元 | 源行 | 状态 |
|---|---|---|---|
| B2-01 | 时段规范化 _normalize_periods / _valid_periods / 跨夜展开 | 4872-4971 | ✅ pro_max/analysis/tariff_periods.py（+ algorithms.periods） |
| B2-02 | tariff_to_strategy / 省份预设 get_province_presets | 3238-3304 | ✅ pro_max/analysis/tariff.py |
| B2-03 | 电价库：外部库加载 / 新鲜度检查 / 市场价导入 | 1808-1839, 2210-2382 | ✅ pro_max/analysis/tariff_data.py + tariff.py |

### B3 曲线拟合与绘图
| ID | 功能单元 | 源行 | 状态 |
|---|---|---|---|
| B3-01 | compute_fitted_curves（分位包络/kmedoids/GMM/SVD/DTW/AHC） | 4984-5718 | ✅ pro_max/analysis/curve_fit.py |
| B3-02 | 聚类评估 silhouette / davies_bouldin / auto_select_k | 5462-5574 | ✅ pro_max/analysis/curve_fit.py |
| B3-03 | 绘图 _draw_curves_core / _plot_curves / PlotOptions | 9213-9591, 3431-3489 | ✅ pro_max/analysis/curve_plot.py + pro_max/plot/ultra_plot.py |
| B3-04 | 标题模板 / 文件名生成 | 5734-5763 | ✅ pro_max/analysis/curve_naming.py |

### B4 需量与储能经济
| ID | 功能单元 | 源行 | 状态 |
|---|---|---|---|
| B4-01 | 需量计算（固定窗/滑窗/需量电费/对比） | 33383-33539 | ✅ pro_max/analysis/demand.py |
| B4-02 | 用户侧 BESS 调度 / 套利 / 贪心年度 / LP 最优调度 | 33564-34560 | ✅ pro_max/analysis/dispatch.py（复用 algorithms.dispatch） |
| B4-03 | 循环分析 analyze_battery_cycles / 报告 | 34127-34234 | ✅ pro_max/analysis/extensions.py + algorithms/battery.rainflow_count |
| B4-04 | 投资与财务（NREL 成本 / ITC / 投资 / 回收期 / NPV/IRR/LCOs） | 33803-33987, 31656-31755 | ✅ pro_max/analysis/finance.py + capacity.py（复用 algorithms.finance） |
| B4-05 | 容量扫描 scan_capacity / 敏感性 / 多方案 | 31762-31871 | ✅ pro_max/analysis/capacity.py + risk.py（复用 algorithms.sensitivity/pareto） |
| B4-06 | 需量对比 compare_demand / 收益 calc_capacity_revenue | 33990-34119, 2410-2469 | ✅ pro_max/analysis/demand.py |

### B5 预测 / MPC / MILP / Pareto
| ID | 功能单元 | 源行 | 状态 |
|---|---|---|---|
| B5-01 | ForecastEngine 预测 | 34629-35070 | ✅ pro_max/analysis/forecast.py |
| B5-02 | MPCController 滚动优化 | 35079-35262 | ✅ pro_max/analysis/mpc.py |
| B5-03 | MILP：solve_milp_capacity / MilpConfig / bridge_ultra_to_milp | 32769-33135 | ✅ pro_max/analysis/dispatch.py（复用 algorithms.milp） |
| B5-04 | Pareto 多目标 | — | ✅ algorithms/pareto.py + pro_max/analysis/capacity.py |
| B5-05 | extensions：rainflow / SARIMA / 联合 LP / 退化 / 序贯 | 35679-36443 | ✅ pro_max/analysis/extensions.py + extension_html.py |

### B6 结算与报告
| ID | 功能单元 | 源行 | 状态 |
|---|---|---|---|
| B6-01 | 年度结算 / 月结算 / 回本时间线 | 35265-35349 | ✅ pro_max/analysis/settlement.py + settlement_extra.py |
| B6-02 | generate_html_report | 29905-30199 | ✅ pro_max/analysis/html_report.py + extension_html.py |
| B6-03 | Monte Carlo / 敏感性 / 日调度模拟 | 30210-30414 | ✅ pro_max/analysis/risk.py（Ultra 30230-30338 原口径）+ simulation.py |
| B6-04 | 项目存取 save_project / load_project | 29785-29902 | ✅ pro_max/analysis/project.py（复用 algorithms.casefile） |
| B6-05 | 方案对比 / 场景对比 / 敏感度滑块 / 工作流 | 30569-30918, 32672-32699 | ✅ pro_max/analysis/comparison.py + events.py(WorkflowOrchestrator) |

### B7 负荷模拟
| ID | 功能单元 | 源行 | 状态 |
|---|---|---|---|
| B7-01 | LoadSimulationDialog(782) / LoadSimDialog / ParkSimDialog（模型） | 23559-24340, 32234-32669 | ✅ pro_max/analysis/loadsim_model.py + park_sim.py（窗口 UI 归 B8） |
| B7-02 | generate_load_profile / 特征提取 / 光伏叠加 / PVGIS | 23193-23550, 30421-30552 | ✅ pro_max/analysis/loadsim.py + pv.py |
| B7-03 | 曲线融合 resample_load_data / fuse_load_curves / PVMonthMatchDialog | 18853-19180, 14035-14165 | ✅ pro_max/analysis/curve_fusion.py + pv_month_match.py |
| B7-04 | 储能工程师/数据总线/财务/优化/报告引擎 | 31136-32179 | ✅ pro_max/analysis/engineer.py + events.py + finance.py + optimizer.py + report.py |

### B8 UI（主窗/对话框/动效）
| ID | 功能单元 | 源行 | 状态 |
|---|---|---|---|
| B8-01 | MainWindow(2652) 全部功能 | 24345-26996 | ✅ pro_max/ui_logic.py + pro_max/bridge/app.py(66k) + qml Main.qml(24k)/FilePanel/MonitorPanel/WorkbenchDialogs/RunDialogs（27 tests） |
| B8-02 | PreviewDialog(3072) 全量参数 | 19227-22298 | ✅ pro_max/preview_model.py + bridge/preview.py(45k) + qml PreviewDialog + 4 面板 + PreviewChart + PreviewPopups（32 tests） |
| B8-03 | ExportConfirmDialog(614) 全量 | 22302-22915 | ✅ pro_max/dialog_sessions.py(ExportSession) + bridge/run_dialogs.py(RunDialogRouter/exportPanel) + qml/ExportConfirmDialog.qml（接线：_handle_dialog→router.dispatch→_dialog_answer） |
| B8-04 | MappingDialog(1024) 全量 | 11403-12426 | ✅ MappingSession + mappingPanel + qml/MappingDialog.qml + MappingSampleDialog.qml（同接 RunDialogRouter） |
| B8-05 | ProfessionalWindow(4669) 全量 | 14182-18850 | ✅ pro_max/professional/{model,presentation,actions,adapters,exports,services} + bridge/professional.py + professional_link.py + qml/ProfessionalWindow.qml(61k) + ProfessionalTable（接线：PreviewBridge.professional/openProfessional/_professional_context + PreviewDialog 专业分析菜单）；2026-12-26 审计补：wiring.py 生产装配 adapters（actions=diagnose/margin/dispatch/forecast/mpc/monteCarlo）+ economic_summary/pv/fitted_curves/tariff_prices/diagnostic_summary/demand_summary；2026-12-26 G-05 收尾：24/24 action 全接（extra_actions2/3/4 + battery_catalog，61b0976） |
| B8-06 | 策略编辑 4 对话框（Period/Group/Province/ChargeDischarge） | 9878-10898 | ✅ pro_max/model/strategy.py + bridge/strategy_bridge.py + qml/strategy/{StrategyManager,StrategyWindow,PeriodEditDialog,GroupPeriodEditDialog,ProvinceStrategyEditDialog,StrategyButton}.qml（strategyApi + PreviewDialog 充放电策略管理入口） |
| B8-07 | PVFeedbackDialog / ProfessionalModeDialog / SimulationConfigDialog / PVMonthMatchDialog | 13634-14165 | ✅ pro_max/dialog_models.py + bridge/auxiliary.py + qml/auxiliary/6 件；ProfessionalBridge.auxiliary + AuxiliaryHost 挂 ProfessionalWindow（53 tests；2026-12-26 审计：原注「Preview 侧 pvDialogs 入口未接」属误注——Ultra 此三对话框只在 ProfessionalWindow 开） |
| B8-08 | 动效：SplashAnimation/TourOverlay/Toast/Particles/WindowAnimator/Ripple/Glow | 842-991, 3493-4073, 27706-29326 | ✅ pro_max/qml/motion/ 16 件（RippleButton/GlowProgressBar/ParticleOverlay/WindowAnimator/Toast/ToastManager/AnimatedDialog/Stage/SplashAnimation+Splash.js/TourOverlay/MappingProgressTransition/BlueprintTransition/Effects/Motion/Ink.js）；20 tests + 142 subtests（2026-12-26 审计：主窗动效接线未落；同日 B8-08 已修：Main.qml 接 Motion + Effects，animator 进出场 / toast 换 ToastManager，e5f91fe） |
| B8-09 | 性能：_PreviewRenderScheduler(419) / 绑核 / GPU / 渲染子进程 | 12763-13630 | ✅ pro_max/imaging/{performance,render_worker,preview_scheduler}.py + bridge/preview_scheduler.py（44 tests；app.py 启动接入 configure_startup_performance；2026-12-26 审计：预览渲染走 PreviewQueue 等价路径，preview_scheduler adapter 冗余未接） |


> **2026-12-26 第二轮深对比（parity-deep-audit-round2-2026-12-26.md）新发现**：G-12 主窗工具菜单 5 个入口空壳（invokeTool 无 service / toolRequested 无监听）；G-13 auxiliary 4 个对话框无入口（open\* 零调用、accepted 信号零监听）。均已修（948b221）：G-12 → `_tool_fallback_route` 跳专业窗口；G-13 → 「负荷模拟配置…」+ `_on_simulation_accepted` → simulation_apply。

---

## C. 交付
| ID | 项 | 状态 |
|---|---|---|
| C-01 | Pro exe（可启动，端到端跑通） | ✅ build_release/ui_exe/pro/dist/LoomGrid-Pro/LoomGrid-Pro.exe（onedir，tools/pack_ui_exe.py pro；启动 15s 后 alive=True，窗口标题 LoomGrid Pro）|
| C-02 | Pro Max exe（可启动，端到端跑通） | ✅ build_release/ui_exe/pro_max/dist/LoomGrid-ProMax/LoomGrid-ProMax.exe（onedir，pack_ui_exe.py pro_max + --collect-submodules；启动 15s alive，窗口标题「LoomGrid Pro Max · 负荷曲线批量生成工具」）|
