# Pro / Pro Max 与前身的深对比审计（2026-12-26）

> 目的：确认重构体（Pro ↔ Fusion v2.3.40，Pro Max ↔ Ultra v3.2.10）**完全继承**前身功能，
> 把「完全继承」做成可机器复核的证据链，而不是 ledger 上一行口头「✅ 已迁」。
> 产物：`parity-deep-audit-symbols.md`（符号清点）/ `parity-deep-audit-strings.md`（文案清点）/ 本文件（判定与处置）。

## 1. 机器清点（脚本：`lg_parity_symbols.py` / `lg_parity_strings.py`，均在 `_tmp/scripts`）

| 项 | Fusion v2.3.40 | Ultra v3.2.10 |
|---|---:|---:|
| 顶层函数 | 17 | 271 |
| 顶层类 | 24 | 96 |
| 「名字（含共享包 algorithms/services/core/plotting/lgui）找不到」的函数 | **11 / 17** | **75 / 271** |
| 中文文案字面量（len≥4） | 896 | 2849 |
| 与之未逐字命中 | 506 (56%) | 1961 (69%) |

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

### G-02【未修 · 下一步】`economic_summary` 没有移植

- Ultra `ProfessionalWindow.calc_economic_summary`（L17652–17864，213 行，含 114 号文容量电价
  `calc_capacity_revenue`、税/折旧/残值/电池更换/rainflow 循环）在 pro_max **没有等价实现**。
- `ProfessionalModel.update_economics()` → `services.require(services.economic_summary, "经济分析")` →
  仍会抛 ServiceUnavailable；`snapshot.services.economics = False` → QML 里经济相关入口 disabled。
- 拟：新建 `pro_max/professional/economics.py::economic_summary(model, **overrides)`，照 Ultra 口径移植
  （含 `calc_capacity_revenue`）；Monte Carlo 的 evaluate 也走它。

### G-03【未修 · 下一步】PV 算法体系（KLEIN/HAURWITZ/ERBS/MONTHLY_AVG/PVLIB + 32 城辐照库）没迁

- Ultra L2472–3200 的 `PVAlgorithm` 枚举、`_PV_KLEIN_CURVES`（32 城×12 月）、`calc_pv_hourly_output` 在
  pro_max 没有（`grep KLEIN` 只有 adapters.py 的引用）；`pro_max/analysis/pv.py::simulate_pv_profile` 是
  简化模型（CITY_SUNSHINE_HOURS）。
- 后果：`adapters.bind_pv` 不能调；`services.pv_output=None` → QML 的「光伏」区不可用（`serviceAvailable`）。

### G-04 另见「名字未匹配」的其它候选项（逐条判定）

（见 §3）

## 3. 未匹配符号判定表（75 条 Ultra 未匹配 → 归类）

（下一轮补齐完整判定；先记结论分类）

- **旧 Qt 竖屏/QSS 专属，已废弃该丢**：`set_global_theme` / `invalidate_qss_cache` / `force_light_theme` /
  `force_dark_theme` / `_apply_theme_palette` / `apply_global_stylesheet` / `build_light_palette` /
  `build_dark_palette` / `_get_mpl` / `_get_mpatches` / `_safe_plt_figure` / `_detect_cjk_font` 等字体 7 件套。
- **改名/被共享包吸收**：`_execute_plot_tasks`→`run_plot_tasks`；`analyze_battery_cycles`→
  `extensions`/`algorithms.battery`；`calc_lcos`→`capacity/finance`；`extract_load_features`→`loadsim`；
  `calc_demand_saving`/`calc_energy_saving`/`calc_monthly_settlement`→`settlement_extra`；
  `solve_user_side_bess`/`solve_bess_arbitrage`→`dispatch`。
- **真缺**：`calc_capacity_revenue`（G-02 内）、`calc_pv_hourly_output`（G-03）、`compare_battery_options`
  （BESS_CATALOG 电池选型对比）、`batch_process_projects`（批量项目）、`show_tour_guide`（TourOverlay 未接）、
  `show_optimize_dialog`（四目标对话框——`optimizer` 有算法，QML「四目标对比」按钮在但 action 未注册 → 同 G-01 的
  actions 空）。

## 4. 待办（下一步）

1. G-02 economic_summary 移植（+ calc_capacity_revenue）
2. G-03 PV 算法体系移植（+ bind_pv）
3. 其它真缺：电池选型对比 / 批量项目 / TourOverlay / 四目标 action 的注册（哪些属于 adapters 未绑）
4. ledger 三条自注未接（B8-07 pvDialogs 入口 / B8-08 主窗动效 / B8-09 preview_scheduler）逐条结论
5. 回归 + 提交
