# Pro / Pro Max 与前身的深对比审计（2026-12-26）

> 目的：确认重构体（Pro ↔ Fusion v2.3.40，Pro Max ↔ Ultra v3.2.10）**完全继承**前身功能，
> 把「完全继承」做成可机器复核的证据链，而不是 ledger 上一行口头「✅ 已迁」。
> 产物：`parity-deep-audit-symbols.md`（符号清点）/ `parity-deep-audit-strings.md`（文案清点）/ 本文件（判定与处置）。

## 1. 机器清点（脚本：`tools/parity_symbols.py` / `tools/parity_strings.py`，已入库）

| 项 | Fusion v2.3.40 | Ultra v3.2.10 |
|---|---:|---:|
| 顶层函数 | 17 | 271 |
| 顶层类 | 24 | 96 |
| 「名字（含共享包 algorithms/services/core/plotting/lgui）找不到」的函数 | **11 / 17** | **72 / 271**（初版清点 75，G-02/G-03 迁入后复跑） |
| 中文文案字面量（len≥4） | 896 | 2849 |
| 与之未逐字命中 | 506 (56%) | 1952 (69%)（初版 1961） |

**读法**：名字对不上 ≠ 功能缺（多数是改名 / 合并 / 被共享包吸收）；文案未逐字命中噪声更大
（旧文案带格式串/HTML，且 12-25/26 走查把文案统一改过）→ **只作线索，逐条人判**。

## 2. 逐条判定：真缺口（本轮发现）

### G-01【已修】ProfessionalServices 生产装配只有 2 个回调 → 专业分析窗口 20+ 动作全报「尚未接入分析服务」

- 证据：`pro_max/bridge/preview.py::_build_professional_services` 原来只传
  `segment_periods` / `segmented_spaces`；`services.actions == {}`；
  `economic_summary / diagnostic_summary / demand_summary / tariff_prices / fitted_curves / pv_output`
  全是 None。`pro_max/professional/adapters.py` 的 6 个 `bind_*` 在生产代码里**从没被调用**
  （`grep bind_engineer` 只有定义处）。
- 后果：`actions.ACTION_LABELS` 27 个 action、QML ProfessionalWindow 按钮调 `runAction(name)`
  → `ProfessionalServices.require` 抛 `ServiceUnavailable: 尚未接入分析服务：diagnose`。
  `serviceAvailable(name)` 读 snapshot.services.actions（空）→ 按钮本来就 disabled。
  e2e 没打到：`ui_dialog_audit` 只把 ProfessionalWindow 打开再关；`test_promax_ui4` 用 fake services。
- 修：新增 `pro_max/professional/wiring.py::build_professional_services()`（唯一生产装配入口）：
  - `fitted_curves = curve_fit.compute_fitted_curves`
  - `tariff_prices = PROVINCE_TARIFF_DB 的 (peak, valley)`（查不到返回 None，不冒充）
  - `diagnostic_summary = EnergyStorageEngineer.diagnose(...)` 包装
  - `demand_summary = demand.calc_demand` 逐月滑窗最大需量
  - `adapters.bind_engineer / bind_dispatch / bind_forecast / bind_mpc / bind_monte_carlo`
    → actions = diagnose / margin / dispatch / forecast / mpc / monteCarlo
  - `preview._build_professional_services` 改为调它
  - 测试：`tests/test_promax_professional_production.py`（4 条：装配、dispatch 端到端、
    demand_summary、unknown 省 tariff None）
- 未接（仍 None，不拿假服务冒充）：`economic_summary`（见 G-02）、`pv_output/pv_cities`（见 G-03）、
  `soc_needs` / `relevant_segments` / `sliding_demand`（model 里可走默认分支）。

### G-02【已修】`economic_summary` 没有移植

- Ultra `ProfessionalWindow.calc_economic_summary`（L17652–17864，213 行，含 114 号文容量电价
  `calc_capacity_revenue`、税/折旧/残值/电池更换/rainflow 循环）在 pro_max 没有等价实现。
- `ProfessionalModel.update_economics()` → `services.require(services.economic_summary, "经济分析")` →
  仍会抛 ServiceUnavailable；`snapshot.services.economics = False` → QML 里经济相关入口 disabled。
- 修（2026-12-26）：
  - `pro_max/analysis/capacity_revenue.py`：`calc_capacity_revenue` + `COAL_CAPACITY_PRICE` + `PEAK_DURATION_DEFAULT`
    （Ultra v2.19 原样迁移；user_side 不适用，grid_side 含 2026–2030 退坡）
  - `pro_max/professional/economics.py::economic_summary(model, **overrides)`：Ultra 口径全照
    （vat 6.5% / om 2.5% / 所得税 25% / 残值 5% / 衰减 / 电池更换双约束 / 牛顿法 IRR）
  - wiring：`economic_summary=economic_summary`、`transformer_power_factor=XFMR_POWER_FACTOR(0.9)`
  - 测试：`test_promax_professional_production.py` +3（economic_summary 端到端 / overrides / capacity_revenue grid_side）
  - ~~**未做**：rainflow 循环计数那一段~~ → 2026-12-26 已补（d10a08d）：`_rainflow_annual_cycles`
    （rainflow_count 的 efc ×365/天数），`annual_cycles = max(daily_cycles*365, rf_annual)`
- 留：`bind_monte_carlo` 已绑，其 evaluate 走 economic_summary → Monte Carlo 现在可算（2026-12-26 已补
  `test_monte_carlo_end_to_end`，c8a9785）

### G-03【已修】PV 算法体系（KLEIN/HAURWITZ/ERBS/MONTHLY_AVG/PVLIB + 32 城辐照库）没迁

- Ultra L2472–3237 的 `PVAlgorithm` 枚举、`_PV_KLEIN_CURVES`（32 城×12 月）、`calc_pv_hourly_output` 在
  pro_max 没有（`grep KLEIN` 只有 adapters.py 的引用）；`pro_max/analysis/pv.py::simulate_pv_profile` 是
  简化模型（CITY_SUNSHINE_HOURS）。
- 修（2026-12-26）：`pro_max/analysis/pv_algorithm.py` 原样迁入 Ultra L2472–3237（89 KB，含全部常数/数据/函数），
  并补 module-level `KLEIN/HAURWITZ/ERBS/MONTHLY_AVG/PVLIB` 别名（adapters.bind_pv 要的写法）；
  wiring 里 `adapters.bind_pv(services, calc_pv_hourly_output, pv_algorithm, CITY_LAT_LON, PROVINCE_DEFAULT_CITY)`
  → `services.pv_output / pv_cities / province_default_city` 全接。
- 测试：`test_promax_professional_production.py` +2（pv wired / `apply_pv` 端到端）

### G-04 另见「名字未匹配」的其它候选项（逐条判定）

（见 §3）

### G-06【已修】Pro 主窗 `tools: tools` 自引用 → 主菜单与通知队列的 tools 全是 undefined

- 证据：`pro/qml/Main.qml` 里 `MainMenuBar { tools: tools }`、`MainNoticeQueue { tools: tools }` 两个子组件
  自身声明了 `required property var tools`，与 context property `tools` 同名。Qt 6 的绑定作用域先看
  对象自身属性 → `tools` 绑成自己（undefined）。e2e_pro 每次启动都报 5 条
  `MainNoticeQueue.qml:113 QML Connections: ... no signal of the target matches the name`，
  外加 `Unable to assign [undefined] to QObject*`。
- 后果：主菜单「打开输出 / 关于 / 导入导出配置」的 `tools.*` 调用全部落空；生成完成弹窗、
  错误/警告提示（MainNoticeQueue）从未在 QML 侧显示。e2e 走的是
  `tools.generationDialogRequested.connect(...)` 直连 Python 信号，绕过了 QML 一侧 → 测试一直绿。
- 修：根窗口 `readonly property var toolsBridge: tools`（根对象没有 tools 属性，能拿到 context property）
  → `tools: win.toolsBridge`；新增 `tests/test_pro_main_qml_wiring.py` 3 条文本级回归。
  e2e_pro normal 的 warnings 由 5 → 0。提交 63ed08d。
- 连带：弹窗真的弹出来后，`tools/ui_dialog_audit.py` 在流程结束后点「时段策略」被模态的完成窗挡住
  （StrategyManager 记录消失 → walkthrough 判 FAIL）→ 已补一步：找 title「生成完成」的可见窗 →
  记按钮 → 点「关闭」→ 再去点时段策略（新增对话框记录 NoticeDialog(生成完成)）。提交 b5ddd23。

### G-07【已修】forecast 冷启动缺 INDUSTRY_TEMPLATES 绑定；chinese_calendar 跨年异常（168h 预测到 2027）

- 暴露：验收复核（只读杠精）指出「不是每个 action 都有 title/text 端到端断言」→ 补写
  `test_all_actions_end_to_end`（24 个全跑）时撞出来的：
  - `<14` 天的数据上 forecast 的 `_cold_start` 调 `source("INDUSTRY_TEMPLATES")` →
    `RuntimeError: 分析层缺少共享符号 'INDUSTRY_TEMPLATES'`；mpc 同因失败（mpc 内部调 forecast）。
  - `_holiday_adjustment` 用 chinese_calendar 查 `today + 168h`；今天 2026-12-26 → 跨到 2027-01-01 →
    `NotImplementedError: no available data for year 2027, only year between [2004, 2026] supported`。
- 修（be9a118）：forecast.py 顶部 `bind_source(INDUSTRY_TEMPLATES=industry_templates())`；
  `_holiday_adjustment` 的 is_holiday / is_workday 调用包 `try/except (ValueError, NotImplementedError)`
  → 超出节假日表范围的那几天不做调整（用原值）。
- 测试：`test_all_actions_end_to_end`（24 个 action 逐个 run_action，dict 且 title/text 非空）→ pytest 1294 passed。

## 3. 未匹配符号判定表（初版 75 条 Ultra 未匹配 → 归类；G-02/G-03 迁入后复跑剩 72 条）

### 3.1 归类

- **旧 Qt/QSS/字体/日志/启动环境专属，重构后该丢**（QML 主题 token 替代 QSS；exe 自带依赖）：
  `set_global_theme` / `invalidate_qss_cache` / `force_light_theme` / `force_dark_theme` / `_apply_theme_palette` /
  `apply_global_stylesheet` / `build_light_palette` / `build_dark_palette`（Fusion 侧）/ `_get_mpl` / `_get_mpatches` /
  `_safe_plt_figure` / `_detect_cjk_font` / `_get_embedded_font_family` / `_get_emoji_font_path` / `_load_emoji_fonts` /
  `get_default_font` / `apply_global_font` / `get_font_metrics` / `_set_log_dir` / `_create_file_handler` / `_init_logging_now` /
  `_setup_windows_environment` / `_setup_stderr_redirect` / `_thread_excepthook` / `safe_ui_op` / `_background_dep_check` /
  `_check_and_install_dependencies` / `_patched_main_init` / `_patched_open_settings` / `profile_ultra` / `_grade_color` /
  `_safe_step_label` / `_is_supported_file` / `_cache_enc_result` / `_show_welcome_if_needed`（QML 欢迎页另写）
- **改名 / 被共享包吸收（已等价）**：`_execute_plot_tasks` / `_process_plot_wrapper` → `workers.run_plot_tasks`；
  `calc_lcos` → `capacity/finance`；`extract_load_features` → `loadsim`；`solve_user_side_bess` / `solve_bess_arbitrage` → `dispatch`；
  `analyze_battery_cycles` / `format_cycle_report` → `extensions`/rainflow；`calc_demand_saving`/`calc_energy_saving`/
  `calc_monthly_settlement` → `settlement_extra`；`_parse_min_stl` → `_parse_min`；`_validate_periods_schema` → `tariff_periods`
- **性能类 helper（结果不变，只少优化）**：`_compute_cache_key` / `_get_or_compute` / `_invalidate_compute_cache` /
  `_data_fingerprint` / `_run_milp_with_timeout` / `_cached_milp_solve` → ⚠ 未迁（不影响计算结果，列出待办）
- **真缺（待修）**：`calc_capacity_revenue`（G-02 内）、`calc_pv_hourly_output` + PV 算法体系（G-03）、
  `compare_battery_options`（BESS_CATALOG 电池选型）、`batch_process_projects`（批量项目）、`show_tour_guide`（TourOverlay 未接）、
  `is_warning_muted` / `mute_warning`（告警静默）
- **UI glue（旧 PySide 窗口方法）→ 新版 action**：`_show_algorithm_comparison`→algorithmCompare、`_show_cycle_analysis`→cycle、
  `_run_demand_analysis`→demandReduction、`show_optimize_dialog`→optimization、`_run_capacity_planner`→…等。
  **但它们对应的 action 在 pro_max 里也没注册** → 见 G-05。
- **补充判定（复核指出 §3.1 初稿漏的）**：
  - Ultra：`set_engine_mode` / `get_engine_mode` → `ProfessionalOptions.engine`（basic/professional）内化，等价；
    `_haurwitz_clear_sky_ghi` → 已随 `pv_algorithm.py` 迁入（G-03）；`_release_tour_lock` → TourOverlay 去重锁（B8-08 e5f91fe 已将 TourOverlay 随 Effects 实例化，主流程触发点未接）；
    `_cleanup_orphan_tempfiles` → 未迁（孤儿临时文件清理，小，记 §6）；`_add_prophet_model` / `_add_xgboost_model` →
    `pro_max/analysis/forecast.py` 已内置 `_prophet` / `_xgboost` 候选（不走 register_model），等价；
    `_get_bess_setting` / `_set_bess_setting` → 参数持久化走 ProfessionalBridge 的 config 适配，等价；
    `_extract_load_data` → `model.work_data()`；`_run_bess_scheduler` → dispatch action（G-01 已绑）。
  - Fusion：`_app_dir` / `_asset_path` / `_app_icon` / `make_help_icon` / `_dialog_handshake` → 旧 PySide 资源路径 / 图标 /
    QDialog 握手，QML 重构后该丢。


### G-05【已修 · 24/24】QML 用了 24 个 actionName

- 实测：`ProfessionalWindow.qml` 的 `actionName` / `.run("...")` 去重 = **24 个**：
  algorithmCompare battery cycle demandReduction deviceCompare diagnose dispatch forecast heatmap htmlReport importPv
  margin milp monteCarlo mpc optimization pareto peakCompare pvFeedback scenarioCompare sensitivity settlement simulation stress
- 2026-12-26 收尾（61b0976）：
  - `extra_actions2.py`：demandReduction / algorithmCompare / scenarioCompare / htmlReport
  - `extra_actions3.py`：optimization / milp / simulation / pareto
  - `extra_actions4.py`：battery / deviceCompare / pvFeedback / importPv
  - 新迁 `pro_max/analysis/battery_catalog.py`（BESS_CATALOG + compare_battery_options，Ultra v2.26 原样）
  - 补依赖常量：`ENGINE_MODE_META`（ultra_legacy，html_report 的 fallback 模板要）+ `BESS_EFF_CH/DIS/RT`（optimizer 贪心回退要）
  - 修复两处 Ultra 旧坑：milp 的 `dt` 显式传（bridge 的 datetime 只到日期）；deviceCompare 取 `best_npv` 那份（Ultra 旧展示 `r.get('irr')` 恒 0）
  - 覆盖断言 `test_all_qml_actions_available`（24 名字全可解析）+ batch A/B/C 各 1 条端到端测试



## 4. ledger 三条自注未接的结论（验收第 5 条）

- **B8-07「Preview 侧 pvDialogs 入口未接」→ 误注，无缺口**。Ultra 里 PVFeedbackDialog / SimulationConfigDialog /
  PVMonthMatchDialog 都只在 ProfessionalWindow 打开（L17265 / 18063 / 18446 所在 class = ProfessionalWindow）；
  PreviewDialog 只开 ProfessionalModeDialog（L21604）→ 对应 Pro Max 的 `command('professional')`（已接，
  ui_dialog_audit 实测「进入分析 ok」）。ledger 备注划掉。
- **B8-08「主窗动效接线片段未落」→ 成立，未修（口子）**〔**2026-12-26 已修 e5f91fe**：Main.qml 接 Motion + Effects，
  WindowAnimator 进出场 + toast 换 ToastManager，见 §6〕。pro_max/qml/motion/ 16 件的组件在，但 Main.qml 没 import motion、
  SplashAnimation / TourOverlay / WindowAnimator / RippleButton / GlowProgressBar / ParticleOverlay 未挂主窗。
  → 功能不缺（只少启动/导览/动画），列下一步。
- **B8-09「build_preview_scheduler 未接」→ 成立，但不是缺陷（等价路径已存在）**。预览渲染走
  `pro_max/imaging/preview_queue.PreviewQueue`（QThreadPool + cache + 代次）→ 覆盖 Ultra `_PreviewRenderScheduler`
  的职责；`bridge/preview_scheduler.py` 的 QObject adapter 没被调 → 冗余未接线。可删可接，不影响功能。

## 4.5 下一步（2026-12-26 当时）

1. G-02 economic_summary 移植（+ calc_capacity_revenue）
2. G-03 PV 算法体系移植（+ bind_pv）
3. 其它真缺：电池选型对比 / 批量项目 / TourOverlay / 四目标 action 的注册（哪些属于 adapters 未绑）
4. ledger 三条自注未接（B8-07 pvDialogs 入口 / B8-08 主窗动效 / B8-09 preview_scheduler）逐条结论
5. 回归 + 提交

---

## 5. 本轮已修清单（2026-12-26）

| 编号 | 内容 | 提交 |
|---|---|---|
| G-01 | ProfessionalServices 生产装配：wiring.py + 6 adapters + 4 services（+4 测试） | 26ee8cd |
| G-02 | economic_summary 移植（+ calc_capacity_revenue 114 号文） | ff2c4ab |
| G-03 | PV 算法体系迁入 pv_algorithm.py + bind_pv | 03ff151 |
| G-05 部分 | sensitivity / peakCompare / cycle 三个 extra action | a8bc4e9 |
| G-06 | Pro 主窗 tools 自引用（菜单/通知队列全哑）+ 3 条回归测试 | 63ed08d |
| G-05 完成 | 余下 12 个 action 全接（extra_actions2/3/4.py、battery_catalog.py）；24/24 可用 | 61b0976 |
| G-07 | forecast 冷启动绑定 INDUSTRY_TEMPLATES + chinese_calendar 跨年异常；24 action 端到端测试 | be9a118 |
| B8-08 | 主窗动效接线（Motion + Effects；animator 进出场 / toast 换 ToastManager）+ 4 条测试 | e5f91fe |
| G-08 | economic_summary rainflow 循环修正（_rainflow_annual_cycles）+ 测试 | d10a08d |
| G-09 | batch_process_projects / mute_warning / is_warning_muted 迁入 + 3 条测试 | 64417d6 |
| G-10 | 6 个性能 helper → compute_cache.py；milp 接 _cached_milp_solve | 47f40ef |
| G-11 | Monte Carlo / diagnostic_summary 端到端单测 | c8a9785 |
| 文档 | ledger 三条自注结论 + ledger B8-05 注记 + 报告 | 545dd0a |

## 6. 未修 / 口子（2026-12-26 二次收尾后：全部有结论）

- ~~G-05 余下 **12 个 action 未注册**~~ → **已修（61b0976）24/24**（测试：test_all_qml_actions_available + batch A/B/C + test_all_actions_end_to_end）
- ~~B8-08 主窗动效接线未落~~ → **已修（e5f91fe）**：Main.qml `import "motion" as Fx` + `Fx.Motion{tokens:theme}` +
  `Fx.Effects{parent:win.Overlay.overlay}`；WindowAnimator：`enterWindow()` 驱动 `contentItem.opacity`（Binding），
  `onCloseReady` 走 `leaveWindow()` → `exitReady` 再真关；`bringToast` 改 `fx.toast`（旧 toastPopup / toastTimer /
  toastQueue 删）。`tests/test_promax_main_motion_wiring.py` 4 条；e2e_promax 8/8、warnings 0。
  未挂进主流程的：SplashAnimation / TourOverlay / RippleButton / GlowProgressBar / MappingProgressTransition /
  BlueprintTransition —— 它们在 Effects 里已实例化（`fx.mapping / blueprint / tour` 可调），但主流程没有触发点：
  不算缺口，记为「深化项」。
- ~~economic_summary 未带 rainflow 修正~~ → **已修（d10a08d）**：`_rainflow_annual_cycles(spaces, cap, dod)` —— 逐日
  min(充,放) 深度 → `algorithms.battery.rainflow_count` 的 efc → ×365/天数；
  `annual_cycles = max(daily_cycles×365, rf_annual)`。测试 `test_rainflow_annual_cycles_helper`。
- ~~未迁 batch_process_projects / mute_warning~~ → **已修（64417d6）**：ultra_legacy.py 追加
  `is_warning_muted / mute_warning / batch_process_projects`（Ultra v2.17 / v2.26 原语义）；
  `tests/test_ultra_legacy_migrations.py` 3 条。
- ~~性能 helper（_compute_cache_key 等 6 个）未迁~~ → **已修（47f40ef）**：`pro_max/analysis/compute_cache.py`
  （6 个全迁；`_run_milp_with_timeout` 多透传 dt）；milp action 改调 `_cached_milp_solve`（60s 超时 + 指纹缓存）。
  `tests/test_promax_compute_cache.py` 4 条。
- ~~Monte Carlo、diagnostic_summary 未做端到端单测~~ → **已修（c8a9785）**：`test_monte_carlo_end_to_end`、
  `test_diagnostic_summary_end_to_end`。

**结论：§6 已无悬空条目。**

## 7. 回归（2026-12-26）

- `python tools/parity_pro.py` → **PARITY_PRO: ALL GREEN**；`python tools/parity_pro_max.py` → **PARITY_PRO_MAX: ALL GREEN**
- `python tools/acceptance_bundle.py --with-walkthrough` → **all commands rc=0**（@8ee10e3，§6 二次收尾后）：
  pytest **1308 passed**、e2e_pro **9/9**、e2e_promax **8/8**、user_walkthrough **PASS**

### 7.1 parity_pro 的不稳定（已修，2026-12-26）

- 现象：把 parity 加进 acceptance_bundle 后，parity_pro 两次撞 5min 保险丝（Fusion 侧无输出：fusion_W1 / fusion_A1、fusion_T1 空 → A07..A12 anchor None）。
- 根因（读 Fusion 冻结源）：`ProcessingThread._preview_interaction` / `_export_confirm_interaction` 是
  `signals.emit(...)` → `dialog_event.clear()` → `dialog_event.wait()`；主线程应答若比 worker 快，
  `set()` 被随后的 `clear()` 吞掉 → `wait()` 永等。
- 修：`tools/parity_pro.py` 三个应答回调（on_mapping / on_preview / on_export_confirm）改为
  `QTimer.singleShot(50, ...)` 延后 50ms 再 set（先让 worker 进 wait）→ 重跑 `PARITY_PRO: ALL GREEN`。
- 未改 Fusion 冻结文件（frozen-hashes 不动）。
