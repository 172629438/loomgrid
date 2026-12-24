# 复查记录 04 · `pro_max/analysis/` 经济·容量·电价·优化·风险（GPT 深审第 4 批，13 模块）

> 复查人：金轮。GPT 原文：`gpt-review-04-pmax-econ.md`
> 判定：**属实** / **存疑**（没复现或依赖口径）

| # | 模块 | GPT 结论 | 复查 | 证据 |
|---|---|---|---|---|
| 1 | demand | `rolling(min_periods=1)` 让首个采样点单独成 15 分钟需量 | **属实** | `pro_max/analysis/demand.py:233-235` `power.rolling(…, min_periods=1…)` |
| 2 | settlement_extra | 恒定正电价时 `avg_peak = 均价×1.2` 虚构 20% 价差 | **属实** | `settlement_extra.py:91-93` `avg_peak = (…) if peak_prices else avg_price * 1.2` |
| 3 | risk | `econ.get('irr'/'npv'/'payback_years', 0/99)` 把失败结果当真实结果 | **属实** | `risk.py:65` `payback_arr[i] = econ.get("payback_years", 99)`；`:119` `econ.get("payback_years", 0)` |
| 4 | optimizer | SOC 方程缺 dt（96 点 ×4） | **属实** | `optimizer.py:549-556` `soc[i] == soc[i-1] + (charge+pv_charge)*efficiency - discharge/efficiency` 无 dt |
| 5 | optimizer | 第一时段不进 SOC（`if i > 0`） | **属实** | `:514` `soc[0] == c_kwh*0.1`；`:548` `if i > 0:` |
| 6 | mpc | 第 0 步可免费充放、终态约束不在动态方程 | **属实** | `mpc.py:119-124` `if i > 0: states[i] == states[i-1] + charge*eta*dt - …`（i=0 空缺）；`:126` `states[n] >= states[0]*0.8` 又是个独立变量 |
| 7 | mpc | 同段充放用不同价格（peak/vally 双价）可套利 | **属实** | `:99-111` discharge 按 `9<=h<21` 取 peak 否则 valley；charge 按 `0<=h<8` 取 valley 否则 flat；无互斥 |
| 8 | mpc | 充电成本被无依据打三折（`*0.3`） | **属实** | `:254` `total_saving -= energy * price * 0.3` |
| 9 | finance | 简单回收期插值减错年份 / IRR 不验残差 | **属实（部分）** | `pro_max/analysis/finance.py` 是 `algo("finance")` 兼容层（即 `algorithms.finance`）；回收期公式已在 verify-01 #14 手算（150/100/50% → 3.0 应 2.0）；IRR 那半句本轮未单独验（不背书） |
| 10 | capacity | 需量收益系统性高估 | **存疑** | 已读 `pro_max/analysis/capacity.py:187` `scan_capacity()`，未复现 |
| 11 | tariff | 市场化曲线被压成 max/min/median | **存疑** | 已读 `pro_max/analysis/tariff.py:350` `_parse_market_csv()`，未复现 |
| 12 | simulation | SOC 下限凭空多放电 | **存疑** | 已读 `pro_max/analysis/simulation.py:11` `_simulate_daily_dispatch()`，未复现 |
| 13a | settlement | ⚠ 有疑点 | **存疑** | 已读 `pro_max/analysis/settlement.py` 全篇（1-121 行），未复现 |
| 13b | tariff_periods | ❌ 有 bug | **存疑** | 已读 `pro_max/analysis/tariff_periods.py` 全篇（1-179 行），未复现 |
| 13c | comparison | ❌ 有 bug | **存疑** | 已读 `pro_max/analysis/comparison.py` 全篇（1-301 行），未复现 |

## 结论

15 行里 **9 条属实**（demand / settlement_extra / risk / optimizer×2 / mpc×3 / finance），**6 条存疑未复现**（10·11·12·13a·13b·13c），无「不属实」。
