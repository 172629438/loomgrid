# LoomGrid · 测算方法学（Methodology）

> 版本：v3.2.14（2026-12-15；2026-12-27 实施现状核对）｜算法包：`loomgrid-algos` 3.2.5｜适用范围：中国工商业用户侧（表后）储能单站点测算
> 本文每一个公式都与 `algorithms/` 的代码一一对应；每条假设都标明它的适用边界。
> 英文摘要见文末。

---

## 0. 范围与立场

LoomGrid 解决一个问题：给定一条负荷曲线和当地分时电价，回答「装多大、怎么充放、能省多少、几年回本」。

**它不做什么**：不做微网/离网架构搜索、不做多能互补、不做光伏系统设计——那是 HOMER / SAM 的主场。
**它严格做什么**：中国工商业储能这一件事，把口径写清楚、把数字算对、把误差摆在明面上。

---

## 1. 符号与约定

| 符号 | 含义 | 单位 |
|---|---|---|
| `load[t]` | 第 t 个采样点的负荷功率 | kW |
| `dt` | 采样步长（中点法权重，小时内） | h |
| `E` | 电池额定容量 | kWh |
| `Pmax` | 最大充放电功率（PCS 额定） | kW |
| `ηc` / `ηd` | 充电 / 放电效率（单向） | — |
| `soc_min` / `soc_max` | SOC 下限 / 上限比例 | — |
| `cap` | 变压器容量线（需量/容量上限） | kW |
| `soc_init` | 期初 SOC 比例（同时是期末闭环目标） | — |

约定：`SOC` 为**电池侧**电量（kWh）；空间（第 3 节）有电网侧口径的声明。

---

## 2. 输入

- **负荷曲线** `load[n_days, n_points]`：一般 15 分钟（96 点/日），也支持 24/48 点。
- **分时电价**：`periods`（时段）与 `price_map`（价格）。时段类型词表会被归一化：valley/deep_valley/低谷 → charge；peak/sharp_peak/高峰/尖峰 → discharge；flat 保留（不参与充放）。
- **电价数据**：`services/tou.py` 的 33 个电网价区（带 source/checked/note，见 §10）。每个省按月份给出 sharp/peak/flat/valley 区间。
- **任意价格序列**：`optimal_dispatch_lp` 接受任意 `buy_price[t]`、`sell_price[t]`——现货价、中长期价直接传进来即可（§7.4）。

---

## 3. 充放电空间（Charge / Discharge Space）

**定义（几何面积口径，用户 2026-11-10 定义）**：

```
充电空间 = Σ max(cap − load, 0) × dt           充电受「上限」约束（容量线）
放电空间 = Σ max(load, 0)      × dt           放电受「下限」约束（X 轴）
光伏返送 = Σ max(−load, 0)     × dt           充电的一种来源
```

**两侧不对称是设计如此**：充电不能超过申报需量/变压器容量，放电放到零为止。
**放电不封顶**：`min(load, cap)` 的封顶是 v2.3.40 前的旧实现（峰段负荷 > cap 时恒为 cap×时长，与输入无关）——已废弃。
**空间是纯物理量，不乘效率**：效率在容量层用 `k = DOD × 系统往返效率` 单独引入（`SOC 窗口 × 0.93` 是行业「整柜整体效率 88%」的口径）。

**三种测算模式**：

| 模式 | 充电空间 | 放电空间 |
|---|---|---|
| A 需量/套利 | `Σ max(cap−load,0)×dt` | `Σ max(load,0)×dt` |
| B 纯光伏 | `Σ min(rated_power, max(−load,0))×dt` | `Σ min(rated_power, max(load,0))×dt` |
| C 光伏+峰谷 | B 的充电 ∩ `max(cap−load,0)`（min） | B 的放电 ∩ A 的放电（取 min） |

**积分权重（`segment_weights`，中点法+端点补偿）**：对某段 `[s_start, s_end]` 内的点 `h_0..h_{n−1}`：

```
dt[0]  = (h0 + h1)/2 − s_start
dt[i]  = (h[i+1] − h[i−1])/2          (0<i<n−1)
dt[n−1]= s_end − (h[n−1] + h[n−2])/2
```

Σdt 恒等于 s_end − s_start（段时长）。时段区间**含左含右**（`searchsorted(left)` 到 `searchsorted(right)`）。
跨午夜时段（如 22→6）拆成 `[22,24)` + `[0,6)` 两段。
单点段：`dt[0] = s_end − s_start`。

`compute_daily_spaces(periods)` 与 `compute_segmented_spaces(segments)` 结果**逐值一致**（前者是后者的求和包装，v3.2.10 起）。

**已知边界**：`_normalize_periods` 不接受「按月/季分层」时段表（会 `ValueError`）——需先 `expand_month_periods(seasonal, month)` 展开。

---

## 4. 容量反推（Capacity sizing）

「容量不是拍出来的，是负荷曲线和电价结构挤出来的。」

```
某天的可搬能量 = min(充电空间_日, 放电空间_日)
容量 c 满足某天  ⟺  c ≤ 该天可搬能量
```

要点：**容量越小越容易满足**（装得比当天空间大就充不满/放不完）。因此：

- 要满足 `N` 天 → 取 `sorted(可搬能量)[len − N]`（第 `len−N+1` 小）
- 满足天数 = `sum((charge ≥ c) & (discharge ≥ c))`

两套评估判据（`services/capacity.py`）：

| 判据 | 含义 |
|---|---|
| `min_feasible`（保守·每段都要够） | `min(所有段当日值)` |
| `full_load`（宽松·任一次够即可） | `max(min(每对充、放))` |

**量纲纪律**：`daily_demand`（kWh，回答「装多大」）与 `daily_throughput`（kWh/天，回答「一天搬多少」）不可互换。

---

## 5. 调度三引擎（dispatch）

三个引擎并存是**验算手段**，不是冗余：贪心（快）→ 逐日仿真（看 SOC 轨迹）→ MILP（最优基准）。

### 5.1 `greedy_dispatch_annual`（新能源消纳优先，逐时）

每时步：`direct = min(ren, load)` → 余电充电（`min(Pmax, (soc_max−soc)/ηc/dt)`，受 Δsoc 限制）→ 缺额放电（`min(Pmax, (soc−soc_min)·ηd/dt)`）→ 未消纳计弃电 → 缺额购电。`ηc = ηd = √(η_roundtrip)`。

**注意**：无光伏/风电时它不会主动从电网买电——它**不是**峰谷套利引擎。

### 5.2 `simulate_daily_dispatch`（按时段类型逐点仿真）

- 充电：`p = min(Pmax, (soc_high−soc)/dt)` if `soc < soc_high`；`soc += p·dt·η`
- 放电：`p = min(Pmax, (soc−soc_low)/dt)` if `soc > soc_low`；`soc −= p·dt/η`
- 变压器：`xfmr_limit = 0.9 × transformer_capacity`；充电功率上限 = `xfmr_limit − load`
- `efficiency` 单程（默认 0.9）；SOC 用 `BESS_SOC_MIN/MAX`（0.05/0.95）；`initial_soc=0.2`
- 时段分类预计算（v3.2.11）：每时刻取「第一个命中的段」的类型

### 5.3 `optimal_dispatch_lp` —— MILP（scipy.optimize.milp / HiGHS）

> 函数名保留历史（LP），实现是 MILP：多一组 0/1 变量 `y[t]`。

**变量**（`4T + n_peak` 个 + 购售/弃电）：`ch[t]`, `dis[t]`, `soc[t]`, `y[t]∈{0,1}`, `peak_m`（需量）；购售分开建模 `grid_in[t]`, `grid_out[t]` 与方向 0/1 变量 `grid_mode[t]`（`allow_export=False` 时另加弃电变量吸收负负荷）。

**目标** `max`（按 `revenue_basis='incremental'` 时为相对无储能基准的增量）：
```
Σ_t ( sell[t]·grid_out[t] − buy[t]·grid_in[t] ) · dt − demand_rate · Σ_m peak_m
```
购售电通过 `grid_in − grid_out = load − ch + dis` 平衡；禁止同时购售（由 `grid_mode` 二值变量保证，|LP 松弛命中互补条件时可直接取松弛解，见下）。

**约束**：
```
(1) soc[t] = soc[t−1] + ηc·ch[t]·dt − dis[t]/ηd·dt      t=0..T−1, soc[−1] 起点 = soc_init·E
(2) soc_min·E ≤ soc[t] ≤ soc_max·E
(3) soc[T−1] == soc_init·E                              公循环闭合（期末不白卖期初库存）
(4) ch[t] ≤ Pmax·y[t]  |  dis[t] ≤ Pmax·(1−y[t])        充放互斥
(5) load[t] − dis[t] + ch[t] ≤ peak_m(t)                需量约束（m 由 month_index 决定）
(6) peak_m ≤ demand_limit（若给）
(7) load[t] + ch[t] − dis[t] ≤ transformer_capacity（若给；净购电不超 cap）
```

- **`month_index`**（v3.2.11）：给定时按月各一个 `peak_m`（需量电费 = `demand_rate×Σpeaks`，返回 `peak_demands` dict）；**不传**则沿用「整段一个 peak」的旧行为（逐值一致）。
- **规模与实测**：稀疏矩阵（scipy.sparse），`time_limit=120s`；T=8760 不再 OOM。月度需量全 MILP 耗时实测（v3.2.13 起）：744 点 1.0 s / 2160 点 2.9 s / 8760 点 82.2–82.7 s（均 `optimal=True`）。v3.2.14 起返回 `optimal: bool`（`True`=求解器最优，`False`=时限内可行解）。
- **LP 松弛优先（2026-12-30 起）**：先解去掉整型约束的 LP 松弛（给出 MILP 最优值的上界）。若松弛解同一时段没有「同时充放」且没有「同时购售」（`min(ch,dis)≤tol`、`min(grid_in,grid_out)≤tol`），它就是 MILP 的可行解——上界达到即最优，直接采用、无需分支定界；出现互补冲突才回退完整 MILP。是精确加速不是启发式：同一 8760 点月度需量+变压器案例由全 MILP 的 >120s（时限可行解）变为 2.2s 且 `optimal=True`；96 点典型日约 20ms→4.7ms。
- **变压器/并网容量**（v3.2.13）：可选参数 `transformer_capacity`（kW）；给定时加约束 `load[t] + ch[t] − dis[t] ≤ transformer_capacity`（净购电不超它，不乘 0.9）；`None` 保持旧行为。注意 `simulate_daily_dispatch` 使用的是 `0.9 × transformer_capacity`（§5.2），两引擎口径不同。

### 5.4 三引擎的口径对齐

`DispatchParams`（v3.2.11）：`eta_c=0.95, eta_d=0.95, soc_min=0.05, soc_max=0.95, soc_init=0.5, dt_hours=0.25`，逐个引擎给 `lp_kwargs() / greedy_kwargs() / simulate_kwargs()`。
引擎自身的旧默认仍在（向后兼容）：`simulate` 的 `efficiency=0.9`、`greedy` 的 `eta_roundtrip=0.90`。

---

## 6. MILP 容量规划（`milp.py`，Ultra 能力）

- 变量：`Z[j]` 台数（int）、`B_Z[j]` 选型 0/1（Σ B_Z = 1）、`X_IN`/`X_OUT` 买/卖电、`Y_CH`/`Y_DIS`、`SOC[i]`、`D[m]` 月需量
- 平衡：`produce + X_IN − X_OUT + Y_DIS − Y_CH == consume`
- 约束：`X_IN ≤ D[month]`；`X_OUT ≤ produce`；`X_IN ≤ consume`（防买谷电转卖）；`Y_CH,Y_DIS ≤ P·Z`（P = Σ Z·c_rate·capacity）；`SOC` 递推 + 上下限；`Y_DIS ≤ SOC·η_dis`；年首尾 SOC 闭环
- 目标：**增量 NPV** = Σ_y (export_income − purchase_cost − demand_cost)/(1+r)^{y+1} − 投资 − 无储能基准的 NPV；更换年（Pack 300 月 / 电芯 96 月）按 `round(months/12)` 判定
- 依赖 ortools（SCIP→CBC）；无 ortools 时 `MilpResult(status='error')`
- 边界：25 年用同一组 8760 重复，**未含退化**（退化用 §7 的 multi_year 去做）

---

## 7. 衰减（Degradation）

### 7.1 `diagnostics._estimate_degradation`（年 SOH）

```
Q_loss = k_cal(T)·t + k_cyc(T)·N
k(T)   = k_25 · exp( (Ea/R)·(1/298.15 − 1/T) )        Arrhenius 温度加速
LFP (25℃): k_cal = 0.012/年, k_cyc = 0.000025/次；NMC: 0.018 / 0.000040
Ea_cal = 24 000 J/mol,  Ea_cyc = 15 000 J/mol
SOH_y = 1 − (k_cal·y + k_cyc·ΣN)；SOH<70% 记 replacement_year
```
标定基准（25℃、365 循环/年）：LFP 第 5 年 ~88%、第 10 年 ~79%；NMC 第 5 年 ~83%、第 8 年 ~72%。

### 7.2 `dispatch.multi_year_dispatch`（把 SOH 接进调度）

逐年：`E_y = batt_kwh · SOH_y / 100`，其余参数不变重解一次 `optimal_dispatch_lp`；
`annual = daily_revenue × days_per_year`；`NPV = Σ annual_y / (1+r)^y`。

### 7.3 `battery.rainflow_count` 与循环老化（v3.2.12）

对 SOC 轨迹（或任何时间序列）做 **4 点 rainflow 计数**（ASTM E1049-85 两遍法的经典实现），
输出 `{cycles: {幅度: 次数}, total_efc}`。循环老化用 **DoD 幂律**：
`Q_cyc = k_cyc · EFC · f(DoD)`, `f(DoD) = (DoD/DOD_ref)^0.8`（可选）——详见 `algorithms/battery.py`。

### 7.4 市场化电价（现货 / 中长期）

`optimal_dispatch_lp` 的 `buy_price` / `sell_price` 是**任意长度 T 的数组**，不要求分时时段：
把 15 分钟或小时级的现货价直接传进来就是「现货场景」。示例：`examples/spot_price_demo.py`。

- 2025-12（发改办价格〔2025〕1656 号）起，自 2026-03-01 开始 9 地（贵州、河北南网、湖北、陕西、吉林、
  云南、重庆、辽宁、河南）的市场化用户不再执行政府核定的固定分时电价。`services/tou.py` 内置的
  **仍是代理购电用户的目录分时电价**——直接参与市场交易的项目请传现货/中长期曲线。
- 价差不再固定：`max(buy, sell)` 的“自用优先”逻辑对任意价格序列仍成立（放电要么省 buy、要么得 sell）。

---

## 8. 财务（finance）

| 指标 | 公式 |
|---|---|
| NPV | `−I + Σ_{y=1..L} C·(1−d)^{y−1}/(1+r)^y`（`calc_npv`；另有残值版 `FinanceEngine.npv`） |
| IRR | 解 NPV(r)=0；Newton（200 次）→ 不收敛时手写二分 `[−0.99, 10]`（v3.2.10 补） |
| 静态回收期 | `I / 年收益` |
| 动态回收期 | 累计折现现金流转正年 + 线性插值 |
| LCOE | `总成本 / 全生命周期总放电量`（分母用**放电量**，不是充电量） |

**两套引擎**：`calc_npv / calc_irr / calc_simple_payback`（默认 life 15 / r 0.07 / deg 0.02 / 无残值）
与 `FinanceEngine.*`（life 10 / r 0.06 / deg 0.0 / 残值 0.1）——**默认值不同且参数顺序相反**（`FinanceEngine.npv(investment, cf)` vs `calc_npv(cf, investment)`）。新代码用 `calc_*`；`FinanceEngine` 已标 deprecated。v0.6.1 起 `calc_npv` / `calc_irr` 的参数为 keyword-only（必须写参数名：`calc_npv(annual_cashflow=…, investment=…)`、`calc_irr(investment=…, annual_cashflow=…)`），避免把顺序记反。

---

## 9. 负荷生成（loadgen）与指纹诊断（diagnostics）

**loadgen（三层叠加）**：L1 省基线 × 班制模板（午休 0.3、非班时衰减、周末 atten）→ L2 设备 Markov（run/idle/off 三态 + 故障率 + 同时率）→ L3 日噪声 `N(1, cv)` + 高斯平滑（无 scipy 时 5 点滑动均值）→ `daily_kwh` 硬归一化。行业目录 25 个（`INDUSTRY_DIRECTORY`）。

**diagnostics**：`analyze_load_fingerprint` 给 `primary_tag/key/confidence` + `features`
（`peak_valley_ratio = P95/P05`，`load_factor = mean/peak`，`cv = std(daily_avg)/mean`，`night_share = mean(2–5h)/peak`）。
`match_fingerprint_to_industry`：有 features → 加权距离 `0.35·|Δpar/par| + 0.25·|Δlf| + 0.20·|Δcv| + 0.20·|Δbase|`，`score = 100/(1+d)`；无 features → 旧标签映射。

---

## 10. 电价数据与政策台账

- 33 个电网价区（`services/tou.py: PROVINCE_TOU`）：每省 `source`（文号+发文机关+日期）、`checked`（核验日）、`note`（备注/警示）、`months`（按月的 sharp/peak/flat/valley 与 ratios）。
- **数据口径**：电网代理购电用户的目录分时电价；不适用于直接参与市场交易的用户（1656 号文，2026-03-01 起 9 地市场化用户不再执行固定分时电价）。
- **台账查询**（`services/tariff_ledger.py`，v3.2.12）：`ledger(province)` / `ledger_rows()` / `lookup(province, year, month)`；`checked` 过期的条目会被标出。
- **有效期**：每条记录带 `checked` 日期——用到某条记录前应核对当地最新公告（台账号据不替代政策原文）。

---

## 11. 已知边界（必须诚实说出的）

1. `optimal_dispatch_lp` 自 v3.2.13 起支持可选 `transformer_capacity`，不给则仍不加；`simulate_daily_dispatch` 的 `transformer_capacity` 采用 `0.9` 折减系数（§5.2），与 MILP 的 `cap` 原值口径不同。
2. `optimal_dispatch_lp` 的 LP 松弛优先路径对典型价差场景可精确求解（8760 点约 2.2s）；若松弛解出现同时充放/同时购售，会回退完整 MILP，此时 T=8760 仍可能耗时数十秒至 120s 时限（受 `time_limit=120s` 保护；见 §5.3）。
3. 效率为常数（未做负载率曲线；`battery.efficiency_curve` 提供 helper）。
4. 退化：`_estimate_degradation` 是经验 Arrhenius+线性循环模型，不是电化学模型。
5. `algorithms` 的 `compute_segmented_spaces` 与 `core` v2.3.40 几何口径一致；**Ultra v3.2.10 起已同步**（v3.2.9 及以前为旧口径）。
6. 负荷数据质量决定上限：列映射错则一路错。
7. 单位：电能 kWh、功率 kW、价格 元/kWh、需量 元/kW/周期（月）。`soc` 数组单位 kWh（0–1 比例见 MilpResult）。

---

## 12. 引用与修订

- 方法学：本文档 v3.2.14（2026-12-15；2026-12-27 实施现状核对）。改口径必改此文件 + CHANGELOG。
- 算法包：`loomgrid-algos` 3.2.5；`algorithms/` 当前 14 个 `.py`（含 `_common.py`、`__init__.py`）。
- 精度锚点：`docs/ACCURACY.md` + `tests/verify_accuracy.py`（手算对拍，逐条可复算）。
- 回归：`tests/verify_*.py`（121 个验证脚本；CI unit job 用 `tools/run_all_tests.py --core` 跑 106 个，algorithms job 另跑 3 个纯算法脚本共 65 项断言）。
- 许可：source-available（MIT + Anthropic exclusion 条款，见 `LICENSE`）。

### English summary

LoomGrid is a source-available sizing tool (MIT license with an Anthropic exclusion) for behind-the-meter C&I battery storage in China.
It computes geometric charge/discharge space from the load curve and local time-of-use tariff
(`charge = Σmax(cap−load,0)dt`, `discharge = Σmax(load,0)dt`), derives capacity via
`c ≤ min(charge, discharge)` over `len−N` order statistics, dispatches with three engines
(greedy / daily simulation / MILP with mutual-exclusion, SOC-cycle closure, and an optional transformer-capacity constraint), and evaluates
economics with NPV/IRR/payback/LCOE plus an Arrhenius+cycle SOH degradation model.
All formulas are documented in `docs/METHODOLOGY.md` and anchored by hand-calculated
acceptance cases in `tests/verify_accuracy.py`.
