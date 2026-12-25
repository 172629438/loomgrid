# 结构性缺口 · 第一轮接线（2026-12-25 续）

接着 `fix-p1-2026-12-25.md` 里「未修（结构性，不是小补丁）」的两条来做。

## 1. pro_max preview_services 从未被调用 → capabilities 全 False

**修法**：新增 `pro_max/app_services.py::build_app_services()`，`pro_max/app.py` 改为
`AppBridge(services=build_app_services())`。

**只注册仓库里确有实现的服务**（不虚标）：

| 能力键 | 实现 |
|---|---|
| preview_parse_title / default_title | `plotting.naming.parse_title_template` / `generate_default_title` |
| preview_day_type / parse_date / holiday_available | `core.timegrid._get_day_type` / `_parse_date_flexible` / `_is_holiday_available` |
| preview_provinces / price_periods | `services.tou.list_provinces` / `periods_for`（12 个月映射） |
| preview_clean_mad | `pro_max.analysis.data_quality._clean_asset_data_mad` |
| preview_demand | 适配器：拼 DatetimeIndex → `analysis.demand.calc_demand(series, DemandConfig())`（默认 demand_policy=None 旧行为） |
| preview_resample | `pro_max.analysis.curve_fusion.resample_load_data` |
| preview_commit_overrides | 新适配器：校验维度后 `runner.set_data_overrides()`（全验过才写） |
| fit_names / fit_guides | `preview_services.curve_fit_metadata()` |

**未注册（能力位仍 False，按钮仍禁）**：vector / professional / strategy_manager / fusion / desensitize / fullRender。

**配套**：`pro_max/pipeline/runner.py` 加 `data_overrides` + `set_data_overrides()`；
`_generate_charts` 里 `data = self.data_overrides.get(orig_idx) or provider.get_group_data(summary)`
—— 否则 preview 有清洗/重采样覆盖时点「生成图表」会报「尚未接入数据覆盖提交接口」。

**测试**：`tests/test_app_services.py`（7 条：服务注册/未注册、price_periods 形状、demand 适配、resample 适配、commit_overrides 校验、extensions 回退）。

## 2. `_shared.source()` 运行时没有 bind → extensions 一调就 RuntimeError

`pro_max/analysis/_shared.py::source()` 加第三来源兜底：`_source.DEFAULT_API.get(name)`。
（`_parse_min` / PeriodType / BESS_SOC_MIN / BESS_SOC_MAX 都能从 algorithms.* 查到 → extensions 的路通了。）

**K6 显式启用入口**（P1-5）：
- `extensions.enable_default_extensions()`：`bind_source(EXT_CONFIG=DEFAULT_EXT_CONFIG)`（默认不绑，行为不变）。
- `EnergyStorageEngineer.diagnose(..., extensions_config=None)`：传入 config 时 `extensions(raw, report, config=扩展配置)`。

**测试**：`test_app_services.py::ExtensionsFallbackTests`（无 bindings 下 `_run_extensions(..., config=DEFAULT_EXT_CONFIG)` 出 rainflow + k6；enable_default_extensions 绑定）。

## 还没做的（承接）

- **pro_max analysis 层 23/27 符号缺失**：`_compute_data_health_score`、`_get_operating_days`、`_recommend_display_params`、`estimate_dr_revenue`、`_infer_dt_minutes` 及 CAP_*/ECON_*/CHARGE_MODE_* 等常量在 Ultra 单文件里没迁；且 `AnalysisBridge` 也没被实例化过 → 属整层迁移，另开一轮。
- **Pro 完成页/失败明细/重试**：`MainNoticeQueue.qml` 未被引用、`generationDialogRequested` 无 QML 连接。
- 共存计划：P0-1 差异基线、P0-3 真实入口传参、P1-4 生效口径快照、P1-6 K8 UI。

## 3. pro_max analysis 层 23/27 缺符号 → 迁移补全（2026-12-25 再续）

- 新增 `pro_max/analysis/ultra_legacy.py`：把 Ultra 里还遗漏的符号搬过来
  `_compute_data_health_score` / `_recommend_display_params` / `estimate_dr_revenue` /
  `_infer_dt_minutes` / `_get_operating_days` + 常量 CAP_* / ECON_* / CHARGE_MODE_* /
  XFMR_POWER_FACTOR / DQ_HEALTH_ABORT_THRESHOLD / CAP_DAYS_PER_YEAR / DR_SUBSIDY_DB / DR_DEFAULT_PRICE。
- `UltraAPI._EXTRA_MODULES`：加 `pro_max.analysis.{ultra_legacy,data_quality,tariff,tariff_data,extensions}`
  → `_classify_consumer_type` / `_analyze_demand_characteristics` / `_decompose_load_trend` /
  `_extreme_day_analysis` / `tariff_to_strategy` / `check_tariff_db_freshness` / `PROVINCE_TARIFF_DB` /
  `run_extensions` 都能从 DEFAULT_API 找到（之前只找 algorithms.* / services.*）。
- 实测：`EnergyStorageEngineer.diagnose(load_array, ...)` 用 DEFAULT_API 不再报错（返回
  data_profile / consumer / demand / recommendation / economics / …）；带 `extensions_config=DEFAULT_EXT_CONFIG`
  会出 `extensions.rainflow.k6`。
- 测试：`tests/test_app_services.py::AnalysisLayerWiringTests` 3 条（符号解析 16 个 / diagnose 无 error /
  带 extensions 出 k6）。pytest 1264 passed。
- 仍待：`AnalysisBridge` 还没被实例化（没有 QML 入口）；`_get_operating_days` 目前固定 330（原 Ultra 读 Config）。
