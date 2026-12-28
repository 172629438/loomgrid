# LoomGrid · Methodology (English Summary)

> v3.2.13 (2026-12-15) · full Chinese version: [`docs/METHODOLOGY.md`](METHODOLOGY.md)
> accuracy anchors: [`docs/ACCURACY.md`](ACCURACY.md) · code: `algorithms/`

LoomGrid is a free, MIT-licensed (Anthropic excluded) sizing tool for **behind-the-meter C&I battery storage in China**.
Given a load curve and the local time-of-use (TOU) tariff, it answers: *how big, how to dispatch,
how much is saved, how many years to payback.*

## 1. Charge / discharge space (geometric definition)

```
charge space    = Σ max(cap − load, 0) × dt        (capped by the transformer/declared demand line)
discharge space = Σ max(load, 0)      × dt        (down to the x-axis — NOT capped)
PV export       = Σ max(−load, 0)      × dt
```

- The two sides are asymmetric by design: charging cannot exceed the declared demand; discharging
  stops at zero.
- **Space is a pure physical quantity: no efficiency is applied.** Efficiency enters the capacity
  layer as `k = DOD × round-trip efficiency`.
- Integration weights (`segment_weights`, midpoint + endpoint compensation):
  `dt[0]=(h0+h1)/2−s_start`, `dt[i]=(h[i+1]−h[i−1])/2`, `dt[n−1]=s_end−(h[n−1]+h[n−2])/2`;
  `Σdt = s_end − s_start`. Segment intervals are **closed on both ends** (searchsorted left/right).
- Three modes: **A** demand/arbitrage, **B** PV-only (negative-load charging with rated-power cap),
  **C** PV + TOU (intersection of A and B).
- `compute_daily_spaces` is a thin wrapper over `compute_segmented_spaces` → identical by construction.

## 2. Capacity sizing

```
energy a day can move = min(charge space, discharge space) for that day
capacity c satisfies a day  ⟺  c ≤ that day's energy
```

Capacity smaller ⇒ easier to satisfy. To satisfy `N` days out of `len`:
take `sorted(energy)[len − N]` (the `(len−N+1)`-th smallest).
`satisfied days = Σ (charge ≥ c) ∧ (discharge ≥ c)`.
Two evaluators (services/capacity.py): `min_feasible` (bottleneck: min over all segments) and
`full_load` (best single pair: max of min(charge, discharge) per pair).

## 3. Dispatch — three engines

1. **`greedy_dispatch_annual`** — renewable-first heuristic (no grid-charging → not a TOU engine).
2. **`simulate_daily_dispatch`** — rule-based per-step simulation; SOC bounds `BESS_SOC_MIN/MAX`
   (0.05/0.95), single-way `efficiency=0.9`; optional `transformer_capacity` (limit 0.9×cap).
3. **`optimal_dispatch_lp`** — MILP (scipy.optimize.milp, HiGHS), variables
   `ch[t], dis[t], soc[t], y[t]∈{0,1}, peak_m`:

```
max  Σ ( max(buy[t], sell[t])·dis[t] − buy[t]·ch[t] )·dt − demand_rate·Σ_m peak_m
s.t. soc[t] = soc[t−1] + ηc·ch[t]·dt − dis[t]/ηd·dt       (soc[−1] = soc_init·E)
     soc_min·E ≤ soc[t] ≤ soc_max·E
     soc[T−1] == soc_init·E                                (cycle closure)
     ch[t] ≤ Pmax·y[t];  dis[t] ≤ Pmax·(1−y[t])           (no simultaneous charge/discharge)
     load[t] − dis[t] + ch[t] ≤ peak_m(t)                  (monthly demand via month_index)
     peak_m ≤ demand_limit                                  (if given)
     load[t] + ch[t] − dis[t] ≤ transformer_capacity        (if given, v3.2.13)
```

- `month_index` gives one peak per month (demand charge = `demand_rate × Σ peaks`, result
  `peak_demands`); omitted → one peak for the whole horizon (legacy, value-identical).
- Sparse matrices; `time_limit=120 s`.
- Shared default parameter set: `DispatchParams` (`eta_c=0.95, eta_d=0.95, soc_min=0.05,
  soc_max=0.95, soc_init=0.5, dt_hours=0.25`; `lp_kwargs() / greedy_kwargs() / simulate_kwargs()`).

## 4. MILP capacity planning (`milp.py`, Ultra)

Variables: `Z[j]` integer units, `B_Z[j]` choice (Σ B_Z = 1), `X_IN/X_OUT`, `Y_CH/Y_DIS`, `SOC[i]`,
`D[m]` monthly demand. Balance `produce + X_IN − X_OUT + Y_DIS − Y_CH == consume`,
`X_OUT ≤ produce`, `X_IN ≤ consume` (no buy-and-resell), `Y_CH,Y_DIS ≤ P`, `Y_DIS ≤ SOC·η_dis`,
year-end SOC closure. Objective: incremental NPV vs no-storage baseline; replacement years from
`pack_replace_months=300` / `cell_replace_months=96` (rounded to years, inside the horizon).
No degradation inside the 25-year repetition (use `multi_year_dispatch` instead).

## 5. Degradation

- `diagnostics._estimate_degradation` (25 °C, 365 cycles/yr calibration):
  `Q_loss = k_cal(T)·t + k_cyc(T)·N`, `k(T)=k25·exp((Ea/R)(1/298.15 − 1/T))`;
  LFP: 0.012/yr, 0.000025/cycle; NMC: 0.018, 0.000040. SOH<70% → replacement year.
- `battery.rainflow_count` (turning-point 3-point), `battery.rainflow_count_4point` (ASTM E1049-85
  4-point: B–C is a cycle when `|C−B| ≤ |B−A|` and `|C−B| ≤ |D−C|`) → EFC.
- `battery.soh_curve_from_cycles`: `Q(y) = k_cal·accel·y + k_cyc·accel·EFC·y·(DoD/DoD_ref)^0.8`.
- `dispatch.multi_year_dispatch`: each year `E_y = E·SOH_y/100` → re-solve → annual = daily×days_per_year,
  `NPV = Σ annual_y/(1+r)^y`. Accepts an explicit `soh_curve=`.

## 6. Finance

| Metric | Formula |
|---|---|
| NPV | `−I + Σ_{y=1..L} C·(1−d)^{y−1}/(1+r)^y` (`calc_npv`) |
| IRR | solve NPV(r)=0 — Newton (200 iters), fallback bisection on [−0.99, 10] |
| Payback | `I / annual savings`; discounted payback by interpolation |
| LCOE | total cost / total discharged kWh (`calc_lcoe`) |

Two engines coexist: `calc_*` (life 15, r 0.07, deg 0.02) and `FinanceEngine.*` (life 10, r 0.06,
deg 0, salvage 0.1) — **different defaults and reversed argument order**; `FinanceEngine` is deprecated.
Since v0.6.1 `calc_npv` / `calc_irr` take keyword-only arguments
(`calc_npv(annual_cashflow=…, investment=…)`, `calc_irr(investment=…, annual_cashflow=…)`).

## 7. Load generation & fingerprint diagnostics

- `loadgen`: L1 province baseline × shift template → L2 equipment Markov (run/idle/off) →
  L3 daily noise + Gaussian smoothing → hard normalisation to `daily_kwh`. 25-industry directory
  (`INDUSTRY_DIRECTORY`), 10 with full `INDUSTRY_PARAMS`.
- `diagnostics.analyze_load_fingerprint`: `primary_key` + `features` (`peak_valley_ratio=P95/P05`,
  `load_factor=mean/peak`, `cv`, `night_share`). `match_fingerprint_to_industry`: weighted feature
  distance `0.35·|Δpar/par| + 0.25·|Δlf| + 0.20·|Δcv| + 0.20·|Δbase|`, `score = 100/(1+d)`;
  falls back to the label map when no features.

## 8. Tariffs & policy ledger

33 grid pricing zones in `services/tou.py` (`source` with document number, `checked` date, `note`,
`months{sharp,peak,flat,valley,ratios}`). `services/tariff_ledger.py` exposes
`ledger / ledger_rows / lookup(province, year, month) / stale`.
The dataset is the **agent-purchase (代理购电) catalogue TOU tariff** — not the market price for
direct market participants (since 2026-03-01, nine provinces no longer apply the fixed TOU table
to market users, 发改办价格〔2025〕1656 号). Any price series can be passed to
`optimal_dispatch_lp(buy_price=..., sell_price=...)` (spot/market scenario, `examples/spot_price_demo.py`).

## 9. Known boundaries

1. LP adds no transformer constraint unless `transformer_capacity=` is given; `simulate_daily_dispatch` has its own.
2. `optimal_dispatch_lp` with T=8760 is sparse (no OOM) but its solve time is measured separately in NOTES.
3. Constant efficiencies (use `pareto.efficiency_curve` helper for load-dependent shapes).
4. Degradation is an empirical Arrhenius + linear-cycle model, not electrochemical.
5. `algorithms` spaces follow core v2.3.40 geometric definition; Ultra v3.2.10 and later are synced too
   (v3.2.9 and earlier used the old definition).
6. Data quality dominates accuracy: a wrong column mapping propagates all the way.
7. Units: kWh, kW, ¥/kWh, ¥/kW-period.
