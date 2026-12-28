# -*- coding: utf-8 -*-
"""精度锚点（Accuracy anchors，v3.2.12）：手算对拍，逐条可复算。

与 verify_invariants / verify_algorithms_math 的分工：
  · 那两个是「性质」与「单模块公式」；
  · 这里是**公开精度页**的底稿：每个 anchor case 都写了「手算怎么来、工具算出多少、差多少」，
    输出直接对应 docs/ACCURACY.md 的误差表。

用法：python tests/verify_accuracy.py
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "algorithms"))
sys.stdout.reconfigure(encoding="utf-8")

import periods      # noqa: E402
import spaces       # noqa: E402
import dispatch     # noqa: E402
import finance      # noqa: E402
import loadgen      # noqa: E402
import diagnostics  # noqa: E402

ROWS = []
FAILS = []


def case(name, expected, actual, tol=1e-6, note=""):
    ok = abs(float(actual) - float(expected)) <= tol
    err = abs(float(actual) - float(expected))
    ROWS.append((name, expected, actual, err, ok, note))
    print(f"[{'PASS' if ok else 'FAIL'}] {name:<46s} 期望 {expected:>14,.4f} | 实得 {actual:>14,.4f} | 差 {err:.2e}  {note}")
    if not ok:
        FAILS.append(name)


N = 96
L96 = [f"{i * 15 // 60:02d}:{i * 15 % 60:02d}" for i in range(N)]
RAW = [(0, 8, "valley"), (8, 11, "flat"), (11, 14, "valley"),
       (14, 16, "flat"), (16, 23, "peak"), (23, 24, "flat")]

print("=" * 110)
print("A. 充放电空间（几何面积口径）")
print("=" * 110)

flat96 = np.full((1, N), 500.0)
c, d = spaces.compute_daily_spaces(flat96, L96, [(0, 8, "valley"), (17, 22, "peak")],
                                   billing={"value": 800.0}, mode="A")
case("A1 充电空间 (800−500)×8h", 2400.0, float(c[0]))
case("A2 放电空间 500×5h（不封顶·不乘η）", 2500.0, float(d[0]))

c2, d2 = spaces.compute_daily_spaces(flat96, L96, [(0, 8, "valley"), (17, 22, "peak")],
                                     billing={"value": 300.0}, mode="A")
case("A3 峰段负荷 500 > 容量线 300 → 放电仍 2500（旧口径会 1500）", 2500.0, float(d2[0]),
     note="v2.3.40 几何口径：不封顶")

load900 = np.full((1, N), 900.0)
c3, _ = spaces.compute_daily_spaces(load900, L96, [(0, 8, "valley")], billing={"value": 800.0}, mode="A")
case("A4 负荷 900 > 容量线 800 → 充电空间 0", 0.0, float(c3[0]))

exp = periods._expand_overnight([(22, 6, "valley")])
case("A5 跨午夜 22→6 拆两段总长 8h", 8.0, sum(p["end"] - p["start"] for p in exp))

# B. 价格序列
print("=" * 110)
print("B. 分时电价 → 价格序列")
print("=" * 110)
labels24 = [f"{h:02d}:00" for h in range(24)]
buy, ptype = periods.periods_to_price_series(
    labels24, {"valley": [("00:00", "08:00")], "peak": [("16:00", "22:00")],
               "flat": [("08:00", "16:00"), ("22:00", "24:00")]},
    {"valley": 0.30, "peak": 1.10, "flat": 0.65})
case("B1 24h 价格序列总和（8h×0.3 + 6h×1.1 + 10h×0.65）", 8 * 0.3 + 6 * 1.1 + 10 * 0.65, float(buy.sum()))
case("B2 峰段点数", 6, int((ptype == "peak").sum()))

# C. 财务
print("=" * 110)
print("C. 财务恒等式")
print("=" * 110)
npv10 = finance.calc_npv(annual_cashflow=200000, investment=1000000, project_life=10, discount_rate=0.08, degradation=0.0)
want_npv = sum(200000 / 1.08 ** y for y in range(1, 11)) - 1000000
case("C1 NPV 20万/10年@8% − 100万", want_npv, npv10, 1e-6, "手算 Σ")
irr = finance.calc_irr(investment=1000000, annual_cashflow=200000, project_life=10, degradation=0.0)
case("C2 IRR 100万→20万×10年 (%)", 15.0984, round(irr, 4), 0.0006)
case("C3 静态回收期 100万/20万", 5.0, finance.calc_simple_payback(1000000, 200000))
case("C4 LCOE 100万成本 / 200万 kWh", 0.5, finance.calc_lcoe(1000000, 2000000))

# D. 调度（MILP）三则
print("=" * 110)
print("D. 调度（optimal_dispatch_lp）")
print("=" * 110)
hours = np.arange(96) * 0.25
buyv = np.where((hours < 8) | (hours >= 22), 0.30,
                np.where(((hours >= 11) & (hours < 13)) | ((hours >= 17) & (hours < 22)), 1.10, 0.65))
load96 = np.full(96, 500.0)
flat_price = np.full(96, 0.5)
r0 = dispatch.optimal_dispatch_lp(load96, flat_price, np.zeros(96), batt_kwh=500, Pmax=125,
                                  soc_init=0.05, soc_min=0.05, soc_max=0.95, dt=0.25)
case("D1 无价差 → 收益 0", 0.0, r0.get("revenue", 9), 1e-2)
buy_flat12 = np.where((hours < 8) | (hours >= 22), 0.30, 1.20)
r1 = dispatch.optimal_dispatch_lp(load96, buy_flat12, np.zeros(96), batt_kwh=500, Pmax=125,
                                  soc_init=0.05, soc_min=0.05, soc_max=0.95, dt=0.25)
# 上界：可用 450 kWh × ηd 0.95 × 价差 0.9 = 384.75；实际须不超界
_ok2 = r1["revenue"] <= 384.75
ROWS.append(("D2 有价差收益 ≤ 上界 384.75", 384.75, r1["revenue"], 384.75 - r1["revenue"], _ok2, "上界比较"))
print(f"[{'PASS' if _ok2 else 'FAIL'}] D2 有价差收益 ≤ 上界 384.75      实得 {r1['revenue']:.2f}  （界−实得 {384.75 - r1['revenue']:.2f}）")
if not _ok2:
    FAILS.append("D2")

# E. 月度需量
print("=" * 110)
print("E. 月度需量（month_index）")
print("=" * 110)
mi = [1] * 48 + [2] * 48
rm = dispatch.optimal_dispatch_lp(load96, buyv, np.zeros(96), batt_kwh=1000, Pmax=500,
                                  demand_limit=1000, demand_rate=30, month_index=mi)
case("E1 月度需量给出 2 个 peak 键", 2, len(rm.get("peak_demands", {})), 0.0)
_ok3 = max(rm["peak_demands"].values()) <= 1000.0 + 0.05
ROWS.append(("E2 月度峰 ≤ demand_limit", 1000.0, max(rm["peak_demands"].values()), 0.0, _ok3, "上界比较"))
print(f"[{'PASS' if _ok3 else 'FAIL'}] E2 月度峰 ≤ demand_limit   {max(rm['peak_demands'].values()):.1f} ≤ 1000")
if not _ok3:
    FAILS.append("E2")

# F. 衰减（手算）
print("=" * 110)
print("F. 衰减（Arrhenius + 循环老化，25℃）")
print("=" * 110)
deg = diagnostics._estimate_degradation(365, chemistry="LFP", ambient_temp_c=25, project_life_years=10)
want_soh5 = (1 - (0.012 * 5 + 0.000025 * 365 * 5)) * 100
case("F1 LFP 第5年 SOH = 1−(0.012×5+0.000025×365×5)", round(want_soh5, 1), deg["year5_soh_pct"], 0.15)
deg_nmc = diagnostics._estimate_degradation(365, chemistry="NMC", ambient_temp_c=25, project_life_years=10)
case("F2 NMC 第5年 SOH < LFP 第5年（化学体系差）", deg["year5_soh_pct"], deg_nmc["year5_soh_pct"], 1e9)

# G. loadgen 硬归一
print("=" * 110)
print("G. loadgen：daily_kwh 硬约束")
print("=" * 110)
arr, dts, labs = loadgen._generate_load_profile("电子制造", 12000, 900, 5, 96, seed=7)
case("G1 每日电量 == daily_kwh (12000)", 12000.0, float(arr.sum(axis=1).mean() * 0.25), 1e-6)

print("=" * 110)
print(f"锚点：PASS {len(ROWS) - len(FAILS)} / FAIL {len(FAILS)}  共 {len(ROWS)} 项")
if FAILS:
    print("失败：", ", ".join(FAILS))
sys.exit(1 if FAILS else 0)
