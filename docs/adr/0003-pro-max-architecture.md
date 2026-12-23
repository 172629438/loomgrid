# ADR-0003 · Pro Max 架构：Pro 的壳 + 全量分析引擎

| 项 | 值 |
|---|---|
| 状态 | 已定稿 · 经 GPT 会诊复核 |
| 日期 | 2026-12-24 |
| 替代 | `apps/负荷曲线批量生成Ultra.py`（Ultra v3.2.10，36,476 行，SHA-256 `99371f55…ccf4`） |
| 输入 | `notes/refactor/ultra-understanding.md`（100% 覆盖）· ADR-0001 · ADR-0002 |

---

## 1. 背景：Ultra 是什么形状

| 段 | 行区间 | 内容 |
|---|---|---|
| 1 | 1–7,305 | 基础层：延迟导入、字体、DesignTokens / 动效组件、缓存、时间/时段解析、数据质量、PV 模型、电价库、行业指纹、格式识别 |
| 2 | 7,306–13,633 | Config（v20 迁移）、扫描/摄入（`DataProvider`）、绘图核心、渲染调度 |
| 3 | 13,634–19,226 | `ProfessionalWindow`（约 250 方法）、`PVFeedbackDialog`、`SimulationConfigDialog`、`PVMonthMatchDialog` |
| 4 | 19,227–24,344 | `PreviewDialog`（**3,072 行**：19227–22298）、`ExportConfirmDialog`、负荷生成、`LoadSimulationDialog` |
| 5 | 24,345–30,687 | `MainWindow`、`ProcessingThread`、`SplashAnimation` / `BlueprintTransition` / `MappingProgressTransition`、`TourOverlay`、报告、Monte Carlo、方案对比 |
| 6 | 30,688–36,476 | **分析层**：`EnergyStorageEngineer` 13 步、`FinanceEngine`、scan / sensitivity、MILP（`solve_milp_capacity`）、Dispatch、需量、`ForecastEngine`、`MPCController`、结算、`_run_extensions` |

规模：**36,476 行 · 96 类 · 271 函数 · 880 方法**，一个文件装下整条产品线。

**它比 Fusion 多出来的东西**（Pro 没有、Pro Max 必须有）：
MILP 全局容量规划（OR-Tools SCIP，全年时段）· 四目标 Pareto（`StorageOptimizer`）· 13 步综合诊断 ·
`ForecastEngine`（7 模型竞赛）· `MPCController`（滚动优化）· 结算/回收期时间线 ·
`_run_extensions`（rainflow 循环分析 / SARIMA 日峰值 / 联合 LP / Arrhenius 退化 / FlexPower 序贯）·
三层叠加负荷生成引擎 · Monte Carlo · 多方案对比 · 项目存取 · 13 个动效组件。

**事实上的债**（逐行精读的发现，详见账本「四、缺陷候选」20 条）：
`@dataclass` 错位（31909 处一个孤立装饰器把 `ReportEngine` 套歪，`DemandCompareResult` / `AnnualSettlement` 没被 dataclass）·
DOD 三套口径打架 · `StorageOptimizer.optimize` 只算最后一档成本场景 · `_dispatch_greedy` 光伏充电量恒 0 ·
`_run_extensions` 对 `PeriodType(str, Enum)` 的 `str()` 判断在 3.11+ 恒为 DISCHARGE ·
`SplashAnimation.closeEvent` 不恢复 `gc.enable()` · 等等。

---

## 2. 决策

### D1 · 壳与 Pro 共用：同一套 `lgui/` 表现层 kit + 设计系统（ADR-0002）

- Pro Max 不重造 UI 基础：组件、主题 token、桥基类、`ReplyChannel`（ADR-0001 §D4）都来自 `lgui/`。
- `pro_max/` 只写**自己的屏**（专业分析的 A/B/C 三模式、预测、MPC、诊断报告……）与桥。

### D2 · 分析引擎独立成包 `pro_max/analysis/**`（新增，纯 Python，零 Qt、可单测）

| 模块 | 内容 | 来自 Ultra（行段） |
|---|---|---|
| `_units.py` | **单一来源口径**：`combined_factor()` = DOD × 系统效率、dod 口径、时间步长换算（会诊 §9.3-5，最先落） | — |
| `engineer.py` | `EnergyStorageEngineer` 13 步 `diagnose`、`sweep_capacity`（48 组） | 31136–31551 |
| `finance.py` | `FinanceEngine`（NPV/IRR/payback/LCOE）、`calc_npv` / `calc_irr` / `calc_lcos` | 31588–31755 |
| `scan.py` | `scan_capacity`、`scan_capacity_multi_scenario`、`sensitivity_analysis` | 31762–31871 |
| `optimizer.py` | `StorageOptimizer`（四目标 Pareto） | 31968–32179 |
| `report_engine.py` | `ReportEngine`（text / html / markdown 三格式） | 31912–31960 |
| `loadgen.py` | `_generate_load_profile`（三层叠加）、`generate_load_profile`、`simulate_to_csv` | 23193–23487 |
| `milp.py` | `MilpDevice` / `MilpConfig` / `MilpResult`、`solve_milp_capacity`（SCIP）、`bridge_ultra_to_milp`、`_no_storage_benefit` | 32769–33135 |
| `demand.py` | `DemandConfig`/`DemandResult`、`calc_fixed_window` / `calc_sliding_window` / `calc_demand` / `calc_demand_charge` / `compare_windows` / `analyze_from_series` | 33326–33539 |
| `dispatch.py` | `BESSParams` / `DispatchInput` / `DispatchResult`、`solve_user_side_bess`、`solve_bess_arbitrage`、`greedy_dispatch_annual`、`optimal_dispatch_lp`、`_validate` | 33564–34560 |
| `cost.py` | `CostScenario`、`NRELCostData`、`ITCConfig`、`CapacityPlan`、`InvestmentParams`、`get_nrel_costs`、`resolve_investment_params`、`calc_investment`、`calc_simple_payback` | 33803–33987 |
| `settlement.py` | `SettlementPeriod`、`calc_demand_saving`、`calc_energy_saving`、`calc_monthly_settlement`、`calc_payback_timeline` | 34609–35349 |
| `forecast.py` | `ForecastConfig` / `ForecastResult` / `ForecastEngine`（7 模型竞赛 + 误差倒数集成） | 34629–35070 |
| `mpc.py` | `MPCConfig` / `MPCStep` / `MPCResult` / `MPCController` | 35079–35262 |
| `extensions.py` | `_rainflow_cycle_count`、`_peak_predict_sarima`、`_joint_optimize_lp`、`_estimate_degradation`、`_sequential_plan`、`analyze_battery_cycles`、`_run_extensions` | 34127–34234、35679–36443 |
| `montecarlo.py` | `run_monte_carlo` | 30230–30338 |
| `health.py` | `_compute_data_health_score`、`_recommend_display_params`、`match_fingerprint_to_industry` | 30922–31087、32714–32761 |
| `explain.py` | `format_*` 文案（`format_cycle_report`、`format_demand_comparison`、`get_nrel_cost_summary`） | — |

**约定**：`analysis` 里的模块不许 `import PySide6`；只吃 numpy/pandas/scipy/ortools 等；
参数与返回值是 dataclass / ndarray——账本里的 `已核实` 类型签名照抄，不得「顺手改签名」。
上表共 **17 个模块**（`engineer` … `explain`）+ `_units.py` = 18 个文件（会诊 C10：旧口径写 16，已统一）。

### D3 · 桥：按「屏」切，不按旧类切

| 桥 | 对应旧实现 | 说明 |
|---|---|---|
| `bridge/app.py` | `MainWindow`（24,345+）| 同 Pro 的 AppBridge，多「专业分析」入口 |
| `bridge/preview.py` | `PreviewDialog`（3,072 行）| 拆成 8 个独立的 QML 面板文件，桥只保留数据 |
| `bridge/pro.py` | `ProfessionalWindow`（约 250 方法）| 按三模式（A/B/C）与结果页拆成子对象：`SpaceBridge`、`CapacityBridge`、`EconBridge`、`DiagBridge` |
| `bridge/sim.py` | `LoadSimulationDialog` / `LoadSimDialog` / `ParkSimDialog` | 负荷生成与园区模拟 |
| `bridge/compare.py` | `SchemeComparisonDialog` / `ScenarioComparisonDialog` | 方案 A/B 对比、多场景对比 |
| `bridge/forecast.py` | `ForecastEngine` 的 UI 出口 | |
| `bridge/mpc.py` | `MPCController` 的 UI 出口 | |
| `bridge/extensions.py` | `_run_extensions` 的 UI 出口（HTML 表） | |

**删掉的胶水**：`DataBus`（QObject 单例事件总线）、`WorkflowOrchestrator`（单例）、
`_patched_main_init` / `_patched_open_settings`（monkey patch `MainWindow.__init__` 和设置框的补丁）——
这些是「往旧窗口上凿洞」的补丁，Pro Max 是新生，**直接写进自己的界面**，不再打补丁。
`_ModuleShim`（往 `sys.modules` 塞假包）、`profile_ultra`（cProfile 出口）也不迁。

### D4 · 同一引擎，两条线：Pro 与 Pro Max 共享什么

```
              lgui/   (QML 组件库 · 主题 · ReplyChannel · 桥基类 · 设计 token)
             ↗        ↑
   pro/  ──┘        └── pro_max/
   (轻量线：Fusion 的等价物)      (全量线：Ultra 的等价物)
   core / services / plotting / algorithms  ← 共用，不动
```

- `pro/` 不依赖 `pro_max/`；`pro_max/` 也不 import `pro/`。
- 两线各自的 `__main__.py` 独立入口；打包两个 exe（`LoomGrid Pro.exe` / `LoomGrid Pro Max.exe`）。
- `analysis/` 里与 Pro 无交集的模块放 `pro_max/analysis/`；如果将来 Pro 也要用（例如 `finance`），再挪到
  `services/`——**现在不挪**，避免动到冻结层。

### D5 · 缺陷的处理原则：「可用路径等价，死路修好并记账」

1. **旧版能跑通的路径 → 数值逐项同值**（对拍全绿，见 §D7）。这是「业务逻辑不变」的边界。
2. **旧版必崩的路径**（`compare_demand` 的 TypeError、`_patched_open_settings` 的 ValueError、
   `_run_extensions` 的 `PeriodType` 误判、`fit_algo_combo` 恒 None……账本 §四 1–20）→
   **修好**，并在 `CHANGELOG.md`「Pro Max 行为差异」单列，逐条写「旧表现 / 新表现 / 为什么」。
3. **口径打架**（DOD 三套）→ 收成**单一来源**（`analysis` 里只能有一个 `combined_factor()`）；
   修完要对拍：若旧结果是按错的口径算的，以「文档口径」为准并在差异清单标红。
4. 不做「为了兼容的兼容」：不为崩溃的旧行为保留崩溃。

### D6 · 性能：继承 Pro 的手段 + 分析层自己的三条

| 手段 | 说明 |
|---|---|
| 大计算一律 `analysis`（纯函数）→ 可 `ProcessPool`，不占 UI 线程 | `solve_milp_capacity`、`scan_capacity`、`ForecastEngine.fit`、`run_monte_carlo` |
| 求解器带时限与取消 | `solve_milp_capacity` 的 time limit、`run_monte_carlo` 的 cancel + 每 100 次进度回调 |
| 缓存键：数据指纹 + 参数指纹 | 复用 `_data_fingerprint` 口径（shape + 列名 + 统计 + config 参数 → 16 位） |
| 延迟导入 | 分析包内 `ortools` / `statsmodels` / `xgboost` / `prophet` 首次用到才 import |

判据同 ADR-0001 §D8（启动、空闲 RSS、诊断耗时、导出吞吐）。

### D7 · 等价对拍（Pro Max 版锚点）

**当前实现（`tools/parity_pro_max.py`）**：与 ADR-0001 §D9 同一套 A01–A12 锚点 × 4 场景，
Ultra 侧真跑 Ultra 的 `ProcessingThread`（shim 模块让 spawn 子进程能 import `lg_ultra`），
Pro Max 侧 `pro_max.pipeline.headless.run_headless`。当前 **48/48 全绿**：
- A08/A10 的图像字节一致 —— 搬了 Ultra 的绘图栈（`pro_max/plot/ultra_plot.py`，会诊 C7：临时保真桥）。
- A01/A02（A1 长表示数）也过了 —— 搬了 Ultra 的 `_scan_long_chunk` + `_convert_accumulated_to_power`
  （`pro_max/plot/ultra_ingest.py`）并在 `pro_max/pipeline/ultra_provider.py` 里把
  `services.provider._parse_long_to_standard` 换成 Ultra 版（适配签名，只影响 Pro Max 进程）——
  会诊 §9.4-1 的 (a) 方案。

**待实现（analysis 层落地后）**：Ultra 独有的 10 条 B01–B10：

| # | 锚点 | 容差 |
|---|---|---|
| B01 | `EnergyStorageEngineer.diagnose` 13 步输出（健康分、需量、空间、推荐容量/功率、IRR、风险） | 1e-9 / 精确 |
| B02 | `scan_capacity` 全部候选（按 IRR 排序的前 20） | 1e-9 |
| B03 | `solve_milp_capacity` 的 objective / capacity / power / demands | 1e-6（求解器容差） |
| B04 | `greedy_dispatch_annual` 的总吞吐 / 购电 / 弃电 | 1e-9 |
| B05 | `optimal_dispatch_lp` 的 revenue / peak_demand / soc 轨迹 | 1e-6 |
| B06 | `calc_demand` 的 max_demand / monthly_max | 1e-9 |
| B07 | `ForecastEngine` 的 point 预测（固定模型、固定 seed） | 1e-6 |
| B08 | `calc_monthly_settlement` 的逐期节省 + `calc_payback_timeline` 的回收月 | 1e-9 / 精确 |
| B09 | `_estimate_degradation` 的逐 SOH 列表、更换年 | 1e-9 / 精确 |
| B10 | `_rainflow_cycle_count` 的等效全循环 / 吞吐 | 精确 |

- **随机性的锚点要钉种子**：`generate_load_profile`（旧版 `seed=None` 时用全局 `np.random`）——
  对拍时显式传 seed；不收 seed 的写明「不纳入数值对拍，只拍结构与边界」。
- 判据同 Pro：**全绿**才算等价；差异清单必须为空（除 §D5 第 2、3 类已登记项）。

---

## 3. 后果

**收益**：36k 单文件拆成「纯分析包 + 桥 + QML 屏」；分析层可单测、可复用（也能反哺 `loomgrid-algos`）；
13 个动效组件由 `lgui` 的动效系统统一重做（ADR-0004），不再各自实现 QPropertyAnimation。

**代价**：把 36k 行搬进模块并逐一对拍是重活；有多少「隐藏耦合」只有拆的时候才知道。

**不做**：不重写 `core/services/plotting`；不把 Pro 的功能裁剪掉（Pro Max 是超集，**除** 旧版那些补丁）；
不保留 `DataBus` 单例事件总线（改为 QML 信号）。

---

## 4. 待决（回填）

1. ~~GPT-6.3 Astra 第 01 轮会诊待补~~ → 已回：`notes/refactor/gpt-session-02.md`（同 ADR-0001）。
2. `analysis/` 的公开 API 是否对外（loomgrid-algos 3.x 加 `engineer` / `milp` 模块）——等 7/8 步定型后定。
