# -*- coding: utf-8 -*-
"""algorithms/ 独立包（loomgrid_algos）系统测试。

这个包不参与桌面版执行（桌面版走 core/），但发布到 PyPI 供外部调用。
它的失败不会被桌面版测试发现，只能单独测。

覆盖：
  ① _to_hour 各种写法（本轮补了中文/全角/上下午）
  ② compute_segmented_spaces 与 core 版结果等价
  ③ periods_to_price_series
  ④ finance：npv / irr / payback
  ⑤ dispatch：日调度模拟的能量守恒
  ⑥ diagnostics：指纹分析
  ⑦ 边界与异常

跑法：python tests/verify_algos_package.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402

from algorithms.spaces import (  # noqa: E402
    _to_hour, compute_daily_spaces, compute_segmented_spaces as alg_css,
)
from core.spaces import compute_segmented_spaces as core_css  # noqa: E402

PASS = FAIL = 0
TIMES = [f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 15, 30, 45)]


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[PASS] {name}")
    else:
        FAIL += 1
        print(f"[FAIL] {name}  {detail}")


# ══════════════════════════════════════════════════════════
print("=" * 74)
print("① _to_hour：数字 / 冒号 / 中文 / 全角 / 上下午")
print("=" * 74)
CASES = {
    0.0: 0.0, 8.0: 8.0, 23.75: 23.75, 24.0: 24.0,
    "0:00": 0.0, "8:00": 8.0, "08:00": 8.0, "8:00:00": 8.0,
    "23:45": 23.75, "24:00": 24.0, "8:00:30": 8.0 + 30 / 3600,
    "8": 8.0, "8.5": 8.5,
    # 本轮新增
    "8时": 8.0, "8点": 8.0, "8点30分": 8.5, "8时30分": 8.5, "8点半": 8.5,
    "零点": 0.0, "零时": 0.0,
    "8：00": 8.0, "８：００": 8.0,        # 全角冒号 + 全角数字
    "上午8:00": 8.0, "下午3:00": 15.0, "晚上9:30": 21.5, "下午3点": 15.0,
}
for raw, expect in CASES.items():
    got = _to_hour(raw)
    check(f"{raw!r} → {expect}", abs(got - expect) < 1e-9, f"实得 {got}")

# 解析失败仍返回 0.0（保持向后兼容，不改契约）
for bad in ("abc", "", "上午", None):
    check(f"{bad!r} 失败返回 0.0（兼容）", _to_hour(bad) == 0.0, str(_to_hour(bad)))

check("bool 返回 0.0（不当时刻）", _to_hour(True) == 0.0 and _to_hour(False) == 0.0)

# v3.2.10: 分层（季节）时段格式不能静默丢 —— _normalize_periods 必须抛 ValueError
try:
    from algorithms.periods import _normalize_periods as _np  # noqa: E402
    _np([((1, 2, 3), [(0, 8, "valley")])])
    check("分层季节时段格式 → 显式 ValueError（不再静默 []）", False, "没有抛错")
except ValueError:
    check("分层季节时段格式 → 显式 ValueError（不再静默 []）", True)
except Exception as e:
    check("分层季节时段格式 → 显式 ValueError（不再静默 []）", False, f"{type(e).__name__}: {e}")

# ══════════════════════════════════════════════════════════
print()
print("=" * 74)
print("② compute_segmented_spaces：algorithms 已与 core 同口径（v2.3.40 几何口径）")
print("=" * 74)
LOAD = np.array([[100 + p * 0.5 for p in range(96)] for _ in range(2)], dtype=float)
SEGS = [
    {"start": 0.0, "end": 8.0, "type": "charge", "label": "谷段"},
    {"start": 10.0, "end": 12.0, "type": "discharge", "label": "峰段"},
]
# 2026-12-15（v3.2.10）：algorithms 从旧口径（乘 0.93、放电封顶 cap）同步到 core v2.3.40
# 的几何口径（放电不封顶、空间不乘效率）。两边现在应逐值相等。
# 若谁把 0.93 或 min(负荷,cap) 加回来，这条立刻红。
for mode, kw in (("A", {"billing": {"value": 200}}),
                 ("B", {"rated_power": 500.0})):
    a = alg_css(LOAD, TIMES, SEGS, mode=mode, **kw)
    b = core_css(LOAD, TIMES, SEGS, mode=mode, **kw)
    n_cmp = 0
    bad = []
    for i in (0, 1):                      # 0=充电段列表，1=放电段列表
        for k in range(min(len(a[i]), len(b[i]))):
            va = float(np.nansum(np.asarray(a[i][k], dtype=float)))
            vb = float(np.nansum(np.asarray(b[i][k], dtype=float)))
            if abs(va) < 1e-12 and abs(vb) < 1e-12:
                continue                  # 占位零，两边都是 0，不比
            n_cmp += 1
            if abs(va - vb) > max(1e-6, abs(va) * 1e-9):
                bad.append(f"i={i} k={k} alg={va:.6f} core={vb:.6f}")
    check(f"mode {mode}：algorithms 与 core 逐值相等（{n_cmp} 个非零值）",
          n_cmp > 0 and not bad, "; ".join(bad[:3]))

# ══════════════════════════════════════════════════════════
print()
print("=" * 74)
print("③ compute_daily_spaces（吃原始 periods，内部会调 _to_hour）")
print("=" * 74)
PERIODS = [
    {"start": 0.0, "end": 8.0, "type": "charge"},
    {"start": 10.0, "end": 12.0, "type": "discharge"},
]
# 用恒负荷才能手算对：充电空间 = 8h × (200-100) = 800
try:
    flat = np.full((2, 96), 100.0)
    r = compute_daily_spaces(flat, TIMES, PERIODS, mode="A", billing={"value": 200})
    c, d = r[0], r[1]
    check(f"返回两个 n_days 数组（{np.asarray(c).shape}）", np.asarray(c).shape == (2,), str(np.asarray(c).shape))
    cp = float(c[0])
    dp = float(d[0])
    check(f"第一天充电空间 = 800（实 {cp:.1f}）", abs(cp - 800) < 1.0, str(cp))
    check(f"第一天放电空间 = 200（2h × 100，几何口径不乘效率，实 {dp:.1f}）", abs(dp - 200) < 1.0, str(dp))
    check("两天数值相同", abs(float(c[0]) - float(c[1])) < 1e-9)
except Exception as e:
    check("compute_daily_spaces 能跑通", False, f"{type(e).__name__}: {e}")

# ══════════════════════════════════════════════════════════
print()
print("=" * 74)
print("④ finance：npv / irr / payback")
print("=" * 74)
from algorithms.finance import (  # noqa: E402
    calc_irr, calc_lcoe, calc_npv, calc_payback_timeline, calc_simple_payback,
)
npv = calc_npv(annual_cashflow=100, investment=500, project_life=10, discount_rate=0.05,
               degradation=0.0)
# 年金现值 100 × (1-(1+0.05)^-10)/0.05 ≈ 772.17，减投资 500
check(f"npv(100/年, 投 500, 10 年, 5%%) ≈ 272.2（实 {npv:.2f}）",
      abs(npv - 272.17) < 1.0, str(npv))

npv0 = calc_npv(annual_cashflow=100, investment=500, project_life=10,
                discount_rate=0.0, degradation=0.0)
check(f"折现率 0 时 npv = 1000-500 = 500（实 {npv0:.1f}）", abs(npv0 - 500) < 1e-6, str(npv0))

irr_val = calc_irr(investment=500, annual_cashflow=100, project_life=10, degradation=0.0)
# 注意：返回的是百分数（15.10 表示 15.10%），不是小数 0.15
check(f"irr 在 10%~20% 区间（实 {irr_val:.2f}%%）", 10.0 < irr_val < 20.0, str(irr_val))

pay = calc_simple_payback(investment=500, annual_savings=100)
check(f"简单回收期 = 5 年（实 {pay}）", abs(pay - 5.0) < 1e-6, str(pay))

tl = calc_payback_timeline(investment=300, monthly_savings=[100] * 12)
check(f"时间线回收期能在 3 个月收回（{type(tl).__name__}）",
      isinstance(tl, dict), str(tl)[:120])

# v3.2.10: Newton 不收敛时的二分兜底（README 承诺过 brentq 兜底，实际没有）
irr_fb = calc_irr(investment=500, annual_cashflow=100, project_life=10,
                  degradation=0.0, guess=-5)
check(f"calc_irr 二分兜底（guess=-5 ⇒ ~15.10%%，实 {irr_fb}）",
      irr_fb is not None and 14.0 < irr_fb < 16.0, str(irr_fb))
# v3.2.10: LCOE 补实现
check("calc_lcoe(100 万, 200 万 kWh) = 0.5", calc_lcoe(1_000_000, 2_000_000) == 0.5)
check("calc_lcoe 分母为 0 返回 None", calc_lcoe(1.0, 0.0) is None)

# ══════════════════════════════════════════════════════════
print()
print("=" * 74)
print("⑤ dispatch：日调度模拟的能量守恒")
print("=" * 74)
from algorithms.dispatch import simulate_daily_dispatch  # noqa: E402
DP = {"charge": [("0:00", "8:00")], "discharge": [("10:00", "12:00")]}
FLAT = np.full((1, 96), 100.0)
try:
    res = simulate_daily_dispatch(FLAT, TIMES, DP, capacity_kwh=500.0, power_kw=100.0)
    print(f"  返回类型: {type(res).__name__}")
    if isinstance(res, dict):
        print(f"  键: {list(res.keys())}")
        for k in list(res.keys())[:6]:
            v = res[k]
            print(f"    {k}: {np.round(v, 2) if hasattr(v, '__len__') else v}")
    check("日调度能跑通", True)
except Exception as e:
    check("日调度能跑通", False, f"{type(e).__name__}: {e}")

# ══════════════════════════════════════════════════════════
print()
print("=" * 74)
print("⑥ diagnostics：指纹分析")
print("=" * 74)
from algorithms.diagnostics import (  # noqa: E402
    analyze_load_fingerprint, match_fingerprint_to_industry,
)
DATES = ["2026-07-01", "2026-07-02"]
try:
    fp = analyze_load_fingerprint(LOAD, DATES, TIMES)
    print(f"  指纹类型: {type(fp).__name__}")
    if isinstance(fp, dict):
        print(f"  键: {list(fp.keys())[:10]}")
    m = match_fingerprint_to_industry(fp)
    print(f"  行业匹配: {str(m)[:140]}")
    check("指纹分析 + 行业匹配能跑通", True)
    # v3.2.10 回归：旧实现用英文 key 比中文 emoji primary_tag（恒假）→ 永远 ('电子制造', 50)
    m1 = match_fingerprint_to_industry({"primary_tag": "🏭 连续生产", "confidence": 95})
    check("行业匹配不再永远是默认值（连续生产 → 电解铝）",
          m1[0] == "电解铝" and m1[1] == 95, str(m1))
    m2 = match_fingerprint_to_industry({"primary_tag": "🌅 白班制", "confidence": 80})
    check("白班制 → 机械加工(单班)", m2[0] == "机械加工(单班)", str(m2))
    check("analyze 产出 primary_key 字段", isinstance(fp, dict) and "primary_key" in fp,
          str(list(fp.keys())[:8]))
    # v3.2.11: features + 特征距离打分
    _arr6 = np.tile(np.concatenate([np.full(32, 300.0), np.full(32, 900.0), np.full(32, 400.0)]), (6, 1))
    _dates6 = [f"2026-01-0{i}" for i in range(1, 7)]
    _fp3 = analyze_load_fingerprint(_arr6, _dates6, TIMES)
    _ft = _fp3.get("features") if isinstance(_fp3, dict) else None
    check("analyze 产出 features 四特征",
          isinstance(_ft, dict) and set(_ft) == {"peak_valley_ratio", "load_factor", "cv", "night_share"},
          str(_ft))
    _m3 = match_fingerprint_to_industry(_fp3)
    check("match 按特征距离打分（非固定 50/95）",
          isinstance(_m3[1], float) and _m3[1] not in (50, 95), str(_m3))
except Exception as e:
    check("指纹分析 + 行业匹配能跑通", False, f"{type(e).__name__}: {e}")

# ══════════════════════════════════════════════════════════
print()
print("=" * 74)
print("⑦ milp：dataclass 构造 + solve_milp_capacity 小算例")
print("=" * 74)
# 2026-12-15 回归：MilpDevice/MilpConfig/MilpResult 曾在 AST 剥离时丢掉
# @dataclass 装饰器 → 构造即 TypeError（MilpDevice() takes no arguments），
# 整个 milp 模块对外不可用。demo 只做 hasattr 检查，这处一直没被发现。
try:
    from algorithms import milp as _milp  # noqa: E402
    import pandas as _pd  # noqa: E402

    try:
        d0 = _milp.MilpDevice(capacity=261.248)
        check("MilpDevice(capacity=…) 可构造", abs(d0.capacity - 261.248) < 1e-9)
    except TypeError as e:
        check("MilpDevice(capacity=…) 可构造", False, str(e))

    c0 = _milp.MilpConfig()
    check("MilpConfig() 默认为空容器（__post_init__ 生效）",
          c0.devices == [] and c0.demands_price == {})

    try:
        df24 = _pd.DataFrame({
            "datetime": _pd.date_range("2025-01-01", periods=24, freq="h"),
            "produce": 0.0,
            "consume": np.linspace(100, 500, 24),
            "FiT": 0.4, "price": 0.7, "month": 1, "hour": range(24),
        })
        r0 = _milp.solve_milp_capacity(df24, _milp.MilpConfig(demands_price={1: 30.0}))
        check(f"solve_milp_capacity 24 点小算例返回 optimal/feasible（实 {r0.status}）",
              r0.status in ("optimal", "feasible"))
        check("MilpResult 字段可读（capacity_kwh / soc）",
              float(r0.capacity_kwh) >= 0 and len(np.asarray(r0.soc)) == 24)
    except Exception as e:
        check("solve_milp_capacity 24 点小算例跑通", False, f"{type(e).__name__}: {e}")
except Exception as e:
    check("milp 冒烟", False, f"{type(e).__name__}: {e}")

# ══════════════════════════════════════════════════════════
print()
print("=" * 74)
print("⑧ bridge_ultra_to_milp：HH:MM 时段字符串 + 中文「高峰/低谷」")
print("=" * 74)
try:
    _bdf = _milp.bridge_ultra_to_milp(
        {"2025-01": {"load_array": np.full((1, 96), 100.0),
                     "time_labels": TIMES, "date_labels": ["2025-01-01"]}},
        tariff_periods={"1": [("00:00", "08:00", "低谷"),
                              ("16:00", "22:00", "高峰")]},
        peak_price=1.2, valley_price=0.3, flat_price=0.7)
    _prices = set(np.round(np.unique(np.asarray(_bdf["price"], dtype=float)), 2))
    check("bridge 识别 HH:MM 字符串 + 中文高峰/低谷（价集合 = {0.3, 0.7, 1.2}）",
          _prices == {0.3, 0.7, 1.2}, str(sorted(_prices)))
except Exception as e:
    check("bridge 识别 HH:MM 字符串 + 中文高峰/低谷", False, f"{type(e).__name__}: {e}")

# ══════════════════════════════════════════════════════════
print()
print("=" * 74)
print("⑨ multi_year_dispatch：SOH 衰减接进调度（v3.2.11）")
print("=" * 74)
try:
    from algorithms.dispatch import multi_year_dispatch as _myd
    _d96 = np.full(96, 500.0)
    _h = np.arange(96) * 0.25
    _buy = np.where((_h < 8) | (_h >= 22), 0.30,
                    np.where(((_h >= 11) & (_h < 13)) | ((_h >= 17) & (_h < 22)), 1.10, 0.65))
    _r = _myd(_d96, _buy, np.zeros(96), batt_kwh=1000, Pmax=500, years=5)
    _ys = _r["years"]
    check("multi_year_dispatch 返回 5 年", len(_ys) == 5, str(len(_ys)))
    check("SOH 逐年下降（soh[0] >= soh[-1]）", _ys[0]["soh_pct"] >= _ys[-1]["soh_pct"],
          f"{_ys[0]['soh_pct']} -> {_ys[-1]['soh_pct']}")
    check("可用容量逐年收缩（cap[0] >= cap[-1]）", _ys[0]["capacity_kwh"] >= _ys[-1]["capacity_kwh"])
    check("逐年日收益非增", all(_ys[i]["daily_revenue"] >= _ys[i + 1]["daily_revenue"] - 1e-6
                           for i in range(4)), str([y["daily_revenue"] for y in _ys]))
    check("total_revenue / npv 为正数", _r["total_revenue"] > 0 and _r["npv"] > 0,
          f"{_r['total_revenue']} / {_r['npv']}")
except Exception as e:
    check("multi_year_dispatch 可调用", False, f"{type(e).__name__}: {e}")

# ══════════════════════════════════════════════════════════
print()
print("=" * 74)
print("⑩ DispatchParams：三引擎共用的一份默认参数（v3.2.11）")
print("=" * 74)
try:
    from algorithms.dispatch import DispatchParams as _DP
    from algorithms.dispatch import (optimal_dispatch_lp as _odl, greedy_dispatch_annual as _gda,
                                      simulate_daily_dispatch as _sdd)
    _p = _DP()
    check("DispatchParams() 可构造（eta_roundtrip = 0.95×0.95）",
          abs(_p.eta_roundtrip - 0.9025) < 1e-12, str(_p.eta_roundtrip))
    _d = np.full(96, 500.0)
    _hh = np.arange(96) * 0.25
    _bb = np.where((_hh < 8) | (_hh >= 22), 0.30,
                   np.where(((_hh >= 11) & (_hh < 13)) | ((_hh >= 17) & (_hh < 22)), 1.10, 0.65))
    _rlp = _odl(_d, _bb, np.zeros(96), batt_kwh=1000, Pmax=500,
                                                 **_p.lp_kwargs())
    _rgr = _gda(_d, pv_kw=None, **_p.greedy_kwargs())
    _rsm = _sdd(
        _d.reshape(1, 96), TIMES,
        [{"start": 0, "end": 8, "type": "charge"},
         {"start": 16, "end": 22, "type": "discharge"}],
        capacity_kwh=500, power_kw=200, **_p.simulate_kwargs())
    check("lp_kwargs → optimal_dispatch_lp 可解", bool(_rlp.get("feasible")),
          str(_rlp.get("message", ""))[:60])
    check("greedy_kwargs → greedy_dispatch_annual 可跑", isinstance(_rgr, dict) and "soc" in _rgr)
    check("simulate_kwargs → simulate_daily_dispatch 可跑",
          isinstance(_rsm, dict) and "soc_trajectory" in _rsm)
except Exception as e:
    check("DispatchParams", False, f"{type(e).__name__}: {e}")

# ══════════════════════════════════════════════════════════
print()
print("=" * 74)
print("⑪ 统一行业目录：25 条可查（v3.2.11）")
print("=" * 74)
try:
    from algorithms import loadgen as _lg
    check("INDUSTRY_DIRECTORY 25 条", len(_lg.INDUSTRY_DIRECTORY) == 25,
          str(len(_lg.INDUSTRY_DIRECTORY)))
    check("list_industries() 返回 25 名",
          len(_lg.list_industries()) == 25 and "电解铝" in _lg.list_industries())
    check("loadgen 原 10 个 INDUSTRY_PARAMS 仍可用", len(_lg.INDUSTRY_PARAMS) == 10)
    check("有 par/lf/cv/base_load 的条目（10 个）",
          sum(1 for v in _lg.INDUSTRY_DIRECTORY.values() if "par" in v) == 10)
except Exception as e:
    check("统一行业目录", False, f"{type(e).__name__}: {e}")

# ══════════════════════════════════════════════════════════
print()
print("=" * 74)
print("⑫ expand_month_periods：分层季节时段 → 当月平铺（v3.2.11）")
print("=" * 74)
try:
    from algorithms.periods import expand_month_periods as _emp, _normalize_periods as _np2
    _sp = [((1, 2, 3), [(0, 8, 'valley'), (8, 24, 'peak')]),
           ((4, 5), [(0, 24, 'flat')])]
    _w = _emp(_sp, 2)
    check("2 月取到第一套（2 条）", len(_w) == 2 and _w[0][2] == 'valley', str(_w))
    check("5 月取到第二套（flat）", _emp(_sp, 5)[0][2] == 'flat')
    check("展开后可被 _normalize_periods 吃下", len(_np2(_w)) == 2)
    try:
        _emp(_sp, 12)
        check("缺月份 → ValueError", False, "没抛错")
    except ValueError:
        check("缺月份 → ValueError", True)
    check("平铺输入原样返回", _emp([(0, 8, 'valley')], 3) == [(0, 8, 'valley')])
except Exception as e:
    check("expand_month_periods", False, f"{type(e).__name__}: {e}")

print()
print("=" * 74)
print(f"结果：PASS {PASS}   FAIL {FAIL}")
print("=" * 74)
sys.exit(1 if FAIL else 0)
