# -*- coding: utf-8 -*-
"""随机属性测试（v3.2.11）：不看具体数字用例，而是拿随机输入验「算法不变量」。

覆盖：
  A. periods —— 归一化幂等；价格序列与暴力逐点一致
  B. spaces  —— 非负；daily == 分段求和；容量线上移 → 充电空间不降
  C. dispatch —— LP 解的 SOC 界、充放互斥、期末闭合、能量守恒
  D. finance —— NPV@IRR ≈ 0
  E. diagnostics —— analyze 必带 primary_key，且 match 认它

用法：python tests/verify_properties.py      （固定种子，可复现）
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
import diagnostics  # noqa: E402

PASS = FAIL = 0
FAILS = []


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[PASS] {name}  {detail}")
    else:
        FAIL += 1
        FAILS.append(name)
        print(f"[FAIL] {name}  {detail}")


rng = np.random.RandomState(20261215)
TYPES = ["valley", "flat", "peak"]

# ─────────────────────────────── A. periods ───────────────────────────────
print("=" * 78)
print("A. periods")
print("=" * 78)

ok = True
for _ in range(20):
    cuts = sorted(rng.choice(np.arange(0, 25), size=5, replace=False).tolist())
    seg = [(cuts[i], cuts[i + 1], TYPES[rng.randint(3)]) for i in range(4)]
    p1 = periods._normalize_periods(seg)
    p2 = periods._normalize_periods(p1)
    ok &= (p1 == p2)
check("_normalize_periods 幂等（20 组随机时段）", ok)


def brute_price(labels, grouped, pmap, default):
    """逐点暴力（等价于旧实现）—— 作为向量化版本的独立参照。"""
    out = []
    for t in labels:
        cur = periods._parse_time_min(t)
        price = default
        typ = "flat"
        for k, ivs in grouped.items():
            for a, b in ivs:
                s, e = periods._parse_time_min(a), periods._parse_time_min(b)
                hit = (s <= cur < e) if s <= e else (cur >= s or cur < e)
                if hit:
                    price = pmap.get(k, default)
                    typ = k
        out.append((price, typ))
    return out


labels = [f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 15, 30, 45)]
grp = {"valley": [("00:00", "08:00")], "peak": [("16:00", "22:00")],
       "flat": [("08:00", "11:00"), ("22:00", "24:00")]}
pm = {"valley": 0.3, "peak": 1.1, "flat": 0.65}
buy, ptype = periods.periods_to_price_series(labels, grp, pm)
br = brute_price(labels, grp, pm, 0.0)
same = all(abs(buy.iloc[i] - br[i][0]) < 1e-12 and ptype.iloc[i] == br[i][1]
           for i in range(len(labels)))
check("periods_to_price_series 与暴力逐点一致", same)

# 跨午夜
grp2 = {"valley": [("22:00", "06:00")]}
buy2, _ = periods.periods_to_price_series(labels, grp2, {"valley": 0.3})
br2 = brute_price(labels, grp2, {"valley": 0.3}, 0.0)
check("跨午夜（22:00→06:00）与暴力一致",
      all(abs(buy2.iloc[i] - br2[i][0]) < 1e-12 for i in range(len(labels))))

# ─────────────────────────────── B. spaces ───────────────────────────────
print()
print("=" * 78)
print("B. spaces")
print("=" * 78)

N = 96
L96 = [f"{i * 15 // 60:02d}:{i * 15 % 60:02d}" for i in range(N)]
RAW = [(0, 8, "valley"), (8, 11, "flat"), (11, 14, "valley"),
       (14, 16, "flat"), (16, 23, "peak"), (23, 24, "flat")]
segs = periods._segment_periods(RAW)

nonneg = True
for _ in range(10):
    load = rng.rand(rng.randint(1, 6), N) * 400 + 50
    c, d = spaces.compute_daily_spaces(load, L96, RAW, billing={"value": 800.0}, mode="A")
    nonneg &= bool((c >= 0).all() and (d >= 0).all())
check("空间非负（10 组随机负荷）", nonneg)

load = rng.rand(5, N) * 400 + 50
c, d = spaces.compute_daily_spaces(load, L96, RAW, billing={"value": 800.0}, mode="A")
cs, ds, _, _ = spaces.compute_segmented_spaces(load, L96, segs, billing={"value": 800.0}, mode="A")
check("daily == Σ 分段（充电）", abs(float(c.sum()) - sum(float(np.nansum(x)) for x in cs)) < 1e-6)
check("daily == Σ 分段（放电）", abs(float(d.sum()) - sum(float(np.nansum(x)) for x in ds)) < 1e-6)

c_lo, _ = spaces.compute_daily_spaces(load, L96, RAW, billing={"value": 600.0}, mode="A")
c_hi, _ = spaces.compute_daily_spaces(load, L96, RAW, billing={"value": 900.0}, mode="A")
check("容量线上移 → 充电空间不降", bool((c_hi >= c_lo - 1e-9).all()))

# ─────────────────────────────── C. dispatch ───────────────────────────────
print()
print("=" * 78)
print("C. dispatch (optimal_dispatch_lp)")
print("=" * 78)

ok_bound = ok_mutex = ok_bal = ok_close = ok_nonneg_rev = True
for _ in range(15):
    load = rng.rand(N) * 400 + 200
    buyv = np.where(rng.rand(N) < 0.35, 1.1, np.where(rng.rand(N) < 0.5, 0.3, 0.65))
    sellv = buyv * rng.uniform(0, 0.5)
    si = rng.uniform(0.05, 0.95)
    r = dispatch.optimal_dispatch_lp(load, buyv, sellv, batt_kwh=1000, Pmax=500,
                                     soc_min=0.05, soc_max=0.95, soc_init=si, dt=0.25)
    if not r.get("feasible"):
        ok_bal = False
        continue
    ch, dis, soc = np.asarray(r["ch"]), np.asarray(r["dis"]), np.asarray(r["soc"])
    ok_bound &= bool((soc >= 0.05 * 1000 - 1e-4).all() and (soc <= 0.95 * 1000 + 1e-4).all())
    ok_mutex &= int(np.sum((ch > 1e-5) & (dis > 1e-5))) == 0
    dE = float(np.sum(ch * 0.95 * 0.25) - np.sum(dis / 0.95 * 0.25))
    ok_bal &= abs(dE - float(soc[-1] - si * 1000)) < 1e-3 + abs(dE) * 1e-3
    ok_close &= abs(float(soc[-1]) - si * 1000) < 1e-3
    ok_nonneg_rev &= float(r["revenue"]) >= -1e-6

check("SOC 在 [soc_min, soc_max] 内（15 组随机）", ok_bound)
check("无同时充放（15 组随机）", ok_mutex)
check("能量守恒 Σ(ηc·ch − dis/ηd)dt == ΔSOC", ok_bal)
check("期末 SOC == 期初（随机 soc_init）", ok_close)
check("收益非负", ok_nonneg_rev)

# ─────────────────────────────── D. finance ───────────────────────────────
print()
print("=" * 78)
print("D. finance")
print("=" * 78)

ok_irr = True
for _ in range(20):
    inv = float(rng.uniform(50e4, 200e4))
    cf = float(rng.uniform(0.1 * inv, 0.5 * inv))
    life = int(rng.randint(5, 20))
    deg = float(rng.uniform(0, 0.03))
    irr = finance.calc_irr(investment=inv, annual_cashflow=cf, project_life=life, degradation=deg)
    if irr is None:
        ok_irr = False
        continue
    r = irr / 100.0
    npv_at = -inv + sum(cf * (1 - deg) ** (y - 1) / (1 + r) ** y for y in range(1, life + 1))
    ok_irr &= abs(npv_at) < max(1.0, inv * 1e-4)
check("NPV@IRR ≈ 0（20 组随机）", ok_irr)

# ─────────────────────────────── E. diagnostics ───────────────────────────────
print()
print("=" * 78)
print("E. diagnostics")
print("=" * 78)

tail = np.full(N, 300.0); tail[16 * 4:22 * 4] = 800.0   # 白天高、夜里低
arr = np.tile(tail, (10, 1))
dates = [f"2026-01-{d + 1:02d}" for d in range(10)]
fp = diagnostics.analyze_load_fingerprint(arr, dates, L96)
check("analyze 返回 primary_key", isinstance(fp, dict) and "primary_key" in fp, str(fp.get("primary_key")))
if isinstance(fp, dict) and fp.get("primary_key"):
    m = diagnostics.match_fingerprint_to_industry(fp)
    check("match 使用 primary_key（非默认兜底）",
          m[0] != "电子制造" or fp.get("primary_key") == "two_shift", str(m))

print()
print("=" * 78)
print(f"结果：PASS {PASS}   FAIL {FAIL}")
print("=" * 78)
if FAILS:
    print("失败：", ", ".join(FAILS))
sys.exit(1 if FAIL else 0)
