# 口径共存落地记录（K1–K10）· 2026-12-24（夜）

依据：`notes/refactor/koujing-decisions-2026-12-24.md`（GPT 讨论，10 条全部共存）
参数载体：`core/conventions.py` → `Conventions`（frozen dataclass）+ `CHOICES` + `DEFAULT_CONVENTIONS`
测试：`tests/test_conventions.py`（11 条）

## 参数与默认值（`Conventions().to_dict()` 逐字核对）

| 口径 | 参数 | 默认 | 合法取值 |
|---|---|---|---|
| K1 需量收益基准 | `revenue_basis` | `incremental` | `incremental` / `net` |
| K2 积分语义 | `sample_semantics` | `interval_average` | `interval_average` / `instantaneous` |
| K2 时间戳位置 | `timestamp_position` | `start` | `start` / `end` |
| K3 容量口径 | `space_mode` | `geometric` | `geometric` / `executable` |
| K4 时间粒度策略 | `demand_policy` | `strict` | `strict` / `estimate` |
| K4 需量窗口 | `demand_window_minutes` | `15` | 正整数 |
| K5 24:00 归属 | `midnight_24_belongs_to` | `auto` | `auto` / `next_day` / `prev_day` |
| K6 循环指标 | `cycle_metric` | `efc` | `efc` / `cycles` |
| K6 EFC 容量基数 | `efc_capacity_basis` | `rated` | `rated` / `usable` |
| K7 效率输入 | `efficiency_mode` | `roundtrip` | `roundtrip` / `split` |
| K7 往返效率 | `eta_roundtrip` | `0.90` | (0, 1] |
| K7 充/放效率 | `eta_charge` / `eta_discharge` | `None` | (0, 1]；`split` 时必须都给 |
| K8 容量线单位 | `capacity_basis` | `active_kw` | `active_kw` / `transformer_kva` |
| K8 容量数值 | `capacity_kw` / `transformer_kva` / `power_factor` | `None` / `None` / `0.9` | >0 / >0 / (0,1] |
| K9 反送电 | `allow_export` / `export_limit_kw` / `export_price` | `False` / `0.0` / `None` | 布尔 / ≥0 / 有限数 |
| K10 负电价 | `negative_price_policy` | `allow` | `allow` / `clamp_zero` |

`Conventions` 是 frozen dataclass，`__post_init__` 自动 `validate()`；
`c.replace(**kw)` 改单项返回新实例；`c.to_dict()` 可落报告快照。

## 接线状态（诚实）

| 口径 | 状态 | 位置 / 备注 |
|---|---|---|
| K1 `revenue_basis` | ✅ 已接 | `algorithms/dispatch.py::optimal_dispatch_lp`（旧有）；测试对过默认值一致 |
| K7 `eta_charge/eta_discharge` | ✅ 已接 | `algorithms/dispatch.py::greedy_dispatch_annual` 新增可选参数：两者都给 = split；都省略 = 旧口径（`eta_roundtrip` 开方）；只给一个 → ValueError |
| K2 | ✅ 已接 | `services.timeline.unify_time_resolution(..., timestamp_position='end', step_minutes=)`：终点标记先回移一个周期再对齐；默认 start 旧行为 |
| K3 | ✅ helper | `core.spaces.resolve_space_mode(...)`：geometric 走原算法，executable 未实装明确报 NotImplementedError（不冒充）|
| K4 | ✅ 已接 | `pro_max/analysis/demand.py`：`DemandConfig.demand_policy`（None=旧行为 / strict 拒粗采样）+ `calc_sliding_window(demand_policy=)`；`window_minutes` 默认 15 与口径一致 |
| K5 `midnight_24_belongs_to` | ✅ 已接 | `core.timegrid.resolve_24h_ym` → 两份 `_parse_long_to_standard` 的 `__ym__`；调用点读 `mapping.get('midnight_24_belongs_to','auto')`（默认 auto = 旧行为）|
| K6 `cycle_metric` / `efc_capacity_basis` | ✅ 已接 | `pro_max.analysis.extensions._run_extensions` 的 `rainflow["k6"]`（compute_cycles，SOC 增量估充/放电量）；`DEFAULT_EXT_CONFIG` + `source(default=)`；默认不绑 EXT_CONFIG → extensions 仍空 |
| K8 `capacity_basis` | ✅ 已接 | `pro_max.preview_model.make_billing(..., capacity_basis, transformer_kva, power_factor)` → `resolve_capacity_kw`；`GroupSettings.apply("bill", ...)` 透传；默认 active_kw 旧行为；UI 未开放；**UI/form 已开**：PreviewStrategyPanel 下拉（kW/kVA）+ transformer_kva/power_factor 条件字段 |
| K9 | ✅ 已接 | `algorithms.dispatch.optimal_dispatch_lp(allow_export=None\|False, export_limit_kw=)`：False→grid_out 上行界 0；未传=None 保旧行为 |
| K10 `negative_price_policy` | ✅ 已接 | `pro_max.analysis.settlement.settle_dispatch(..., price_policy="allow"|"clamp_zero")` → `apply_price_policy(buy_price)`；默认 allow 旧行为 |

## 说明

- 本轮落的是「参数 + 默认值 + 校验 + 标注」：全部 10 条口径在代码里有唯一出处，可序列化快照。
- 未接线项不动任何计算，避免无声改变历史结果；接线时按 GPT 的六阶段顺序（时间轴 → 设备物理 → 电费结算 → 生命周期 → 回归）。


## 2026-12-25 追加：GPT 设计（gpt-koujing-wiring-01）+ 落地

- 新增 helper：K5 `core.timegrid.resolve_24h_month`、K6 `algorithms.battery.compute_cycles`、
  K8 `services.capacity.resolve_capacity_kw`、K10 `settlement_extra.apply_price_policy`（4 个，纯函数、有测试）。
- 接进真函数：K4 `DemandConfig.demand_policy` + `calc_sliding_window(demand_policy=)`；K9 `optimal_dispatch_lp(allow_export=None, export_limit_kw=)`。
- 测试 `tests/test_conventions.py` 增 K5/K6/K8/K10 helper + K9 allow_export + K4 demand_policy（17 passed）。
- 未接主链：K5/K6/K8/K10 的 helper 还只是可调用的 API，ingest / battery 统计 / 容量线 / 结算的调用点未改（默认行为不变）。
- K2、K3 仍只有参数/默认。

- 2026-12-25 续：K2 `normalize_samples`、K3 `resolve_space_mode` 补上（helper，未接主链）；tests 20 passed。


## 2026-12-25 再接：K3 / K10 接进真函数

- K3：`core.spaces.compute_segmented_spaces(..., space_mode='geometric')` —— 开头 `resolve_space_mode` 校验；默认 geometric 旧行为；executable → NotImplementedError。
- K10：`pro_max.analysis.settlement.settle_dispatch(..., price_policy='allow')` —— 非 allow 时 `apply_price_policy` 处理 buy_price。
- 测试：K3K10WiredTests（`tests/test_conventions.py`），tests 22 passed。
- 仍只 helper 未接主链：K2 normalize_samples（services/timeline 入口未改）、K5 resolve_24h_month（ingest/time_fit 未改）、K6 compute_cycles（rainflow 不改，上层未调）、K8 resolve_capacity_kw（billing 组装处未改）。
- GPT 二审设计：`gpt-koujing-wiring-02.md`。

- 2026-12-25 三续：K2 接进 `services.timeline.unify_time_resolution`（可选 timestamp_position/sample_semantics/step_minutes，默认不改行为），tests 23 passed。

- 2026-12-25 四续：K5 接主链（GPT 设计 → `gpt-k5-wiring-01.md`）
  - 新增 `core.timegrid.resolve_24h_ym(dt, combined, mode)`：只改 `__ym__`（归属月），`__dt__/__date__/__t__` 物理时间不动；`prev_day` 只回拨「原文 24:00 且 `__dt__` 落在月初（跨月）」的行，年份取原日期年份。
  - `core/ingest.py::_parse_long_to_standard` 与 `pro_max/plot/ultra_ingest.py::_parse_long_to_standard` 签名末尾加 `midnight_24_belongs_to='auto'`；原 `__ym__ = __dt__.strftime('%Y-%m')` 行改由 `resolve_24h_ym` 产出。
  - 调用点透传：core `_scan_long_chunk`（L1308）、ultra `_scan_long_chunk`、`services/provider._load_group_data`（L352）、`pro_max/pipeline/ultra_provider._parse_long_to_standard` wrapper；值均取 `mapping.get('midnight_24_belongs_to', 'auto')`。
  - `tools/extract_ultra_ingest.py` 增加 K5 后处理补丁（重跑 extract 产出与手改逐字节一致，SHA256 实测 same=True）。
  - 旧开关 `24h_belongs_current_month` 不接管（不映射为 prev_day，避免历史配置从「不生效」变「生效」）。
  - 测试：`tests/test_conventions.py::K5WiredTests` 3 条（月末/年末/闰日/月内/正常 00:00 + 两份 parser + 默认逐字回归）。tests 1224 passed。

- 2026-12-25 五续：K6 接上层（GPT 设计 → `gpt-k6-wiring-01.md`）
  - `pro_max/analysis/extensions.py`：新增 `DEFAULT_EXT_CONFIG`（照 Ultra 35668-35674 + rainflow.cycle_metric/efc_capacity_basis 两个键）、`_attach_k6_cycle_metric`（SOC 相邻增量估 charge/discharge → `algorithms.battery.compute_cycles` → `results["rainflow"]["k6"]`，不覆盖 `equivalent_full_cycles`）；`_run_extensions` 的 `cfg = source("EXT_CONFIG", default=None)`，None → 返回 {}。
  - `pro_max/analysis/_shared.py::source(name, default=...)` 加 sentinel 默认值（不传仍抛原 RuntimeError）。
  - `pro_max/analysis/engineer.py`：`ext = extension(raw, report); if ext: report["extensions"] = ext`（空 dict 不再写进 report）。
  - `pro_max/analysis/extension_html.py`：K6 展示块独立于旧雨流（旧雨流=0 也显示）。
  - 发现（未修，记这里）：runtime 没有任何 `bind_source(...)` 调用 → `_shared._BINDINGS` 为空；`EnergyStorageEngineer.diagnose(DEFAULT_API)` 实测返回 `{'error': "缺少 Ultra 分析依赖 '_compute_data_health_score'…"}`。analysis 层在主链未接线（tests 自己有绑定）。K6 需显式绑定后生效。
  - tests 1232 passed（+4，K6WiredTests）。
- 2026-12-25 六续：K8 接主链（GPT 设计 → `gpt-k8-wiring-01.md`）
  - `pro_max/preview_model.make_billing(value=None, *, capacity_basis='active_kw', transformer_kva=None, power_factor=0.9)` → `resolve_capacity_kw`，内部永远输出 kW；默认 active_kw 走原 `capacity_value` 校验/舍入（旧行为）。
  - `GroupSettings.apply('bill', ...)` 增 keyword-only 透传；value=None 且（非 transformer_kva 或未给 kVA）→ None（保留清除专属覆盖旧语义）。
  - 不改 UI schema（无 form 字段）；K8b（四处 transformer 折算收口：engineer:499/689、optimizer:545、professional/model:494-501）另案未做。
  - tests 1232 passed（+4，K8WiredTests）。

- 2026-12-25 七续：口径共存「产品层」第一步（GPT 建议 → `gpt-koujing-next-01.md`；决定 → `koujing-coexistence-next.md`）
  - `core.conventions` 新增 `UNSET` 哨兵 + `resolve_conventions(settings=None, overrides=None, *, forced=None)`；
    优先级 forced > overrides > 项目 settings 平铺 > settings['conventions'] > 默认。tests `ConventionsResolveTests` 4 条。
  - 决定：K6 保持显式启用；K8 要加 UI（下一轮）；K3 保持 NotImplementedError；冲突规则按上。
  - 下一轮：P0-1 差异基线 / P0-3 真实入口传参 / P1-4 生效口径快照 / P1-5 K6 启用入口 / P1-6 K8 UI。
