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
| K2 | ⏳ 仅参数/默认 | 待接入 `core/spaces.py`、`services/timeline.py` 的积分/时间戳语义 |
| K3 | ⏳ 仅参数/默认 | 待接入 `services/capacity.py` / `algorithms/spaces.py` |
| K4 | ⏳ 仅参数/默认 | 待接入需量计算（`demand_window_minutes`）与估算披露（`demand_policy`） |
| K5 | ⏳ 仅参数/默认 | `core/timegrid._24H_BELONGS_TO_CURRENT_MONTH` 布尔开关 → 待映射到三值 `midnight_24_belongs_to` |
| K6 | ⏳ 仅参数/默认 | 待接入 `algorithms/battery.py` 的 EFC/循环统计 |
| K8 | ⏳ 仅参数/默认 | 待接入容量线（容量线单位换算 kVA×pf） |
| K9 | ⏳ 仅参数/默认 | 待接入 LP 购售电（`allow_export` 默认禁止反送，「之前 audit 记的购售电同价套利」相邻） |
| K10 | ⏳ 仅参数/默认 | 待接入 `pro_max/analysis/settlement_extra.py` 等 `max(0, price)` 截断点 |

## 说明

- 本轮落的是「参数 + 默认值 + 校验 + 标注」：全部 10 条口径在代码里有唯一出处，可序列化快照。
- 未接线项不动任何计算，避免无声改变历史结果；接线时按 GPT 的六阶段顺序（时间轴 → 设备物理 → 电费结算 → 生命周期 → 回归）。
