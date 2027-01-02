# -*- coding: utf-8 -*-
"""算法一致性守卫：确保 algorithms/ 剥离层与主程序同名函数语义不漂移。

为什么需要这个
--------------
仓库里同一套算法有三份实现：主程序（Ultra）、剥离层（algorithms/）、历史快照（legacy/）。
2026-10 的两轮修复里，有 3 处修复只落在剥离层、主程序没跟上（充电口径、LP 放电收益、
分段返回结构），造成「同一算法两个都会跑、谁对没有权威判定」。这份脚本把「两边必须一致」
变成断言：源码骨架一致 + 同输入数值一致。

四层检查
--------
A. 源码骨架：未演进函数去 docstring / 注释 / 空行后逐字比对
B. 常量一致：效率、SOC 边界等模块级常量两边相同
C. 同输入数值一致：固定输入跑两版，比对结果（含结构长度）
D. 已演进函数语义/新能力验证：每个 allowlist 条目都必须有对应验证

已知演进差异（白名单，打印 ADVANCED，不算 FAIL）
------------------------------------------------
Ultra 已冻结在 v3.2.10，algorithms/ 后续有意加入 transformer_capacity、
month_index、K7 split 效率、非有限数防护、NaN 处理等能力。EVOLVED 逐项写明
原因并在 D 段用数值/语义测试覆盖；不在 EVOLVED 里的源码差异仍然直接 FAIL，
不允许未知漂移静默通过。

已失去对比对象（不再检查）
--------------------------
compute_daily_spaces：Ultra v3.2.9 的 C2 修复已删除该函数，Fusion 从未有过。
只剩 algorithms 独一份，没有「两版对比」可做；其行为由 verify_pipeline 覆盖。

用法
----
    python tests/verify_alg_parity.py          # 全部检查
    python tests/verify_alg_parity.py -v       # 打印每条明细
"""
from __future__ import annotations

import ast
import os
import sys
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ULTRA = os.path.join(ROOT, "apps", "负荷曲线批量生成Ultra.py")
ALG_DIR = os.path.join(ROOT, "algorithms")
sys.path.insert(0, ALG_DIR)
if ROOT not in sys.path:
    sys.path.append(ROOT)

VERBOSE = "-v" in sys.argv

PASS = FAIL = WARN = 0
ADVANCED = 0
FAILURES = []
WARNINGS = []
ADVANCED_ITEMS = []


def ok(name, detail=""):
    global PASS
    PASS += 1
    print(f"[PASS] {name}" + (f"  {detail}" if VERBOSE and detail else ""))


def bad(name, detail=""):
    global FAIL
    FAIL += 1
    FAILURES.append((name, detail))
    print(f"[FAIL] {name}  {detail}")


def warn(name, detail=""):
    """已知漂移：不掩盖、不算红，但每次跑都打印出来。"""
    global WARN
    WARN += 1
    WARNINGS.append((name, detail))
    print(f"[WARN] {name}  {detail}")


def advanced(name, detail=""):
    """已在 allowlist 登记、且有语义/数值覆盖的有意演进。"""
    global ADVANCED
    ADVANCED += 1
    ADVANCED_ITEMS.append((name, detail))
    print(f"[ADVANCED] {name}  {detail}")


def norm(src: str) -> list[str]:
    """去掉 docstring、注释、空行，只留代码骨架。

    v0.6.1：行尾注释也不算骨架 —— `# type: ignore[...]` 只给 mypy 看，不改变语义。
    """
    src = re.sub(r'"""[\s\S]*?"""', "", src)
    src = re.sub(r"'''[\s\S]*?'''", "", src)
    out = []
    for ln in src.splitlines():
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        s = re.sub(r"\s+#.*$", "", s).strip()
        if s:
            out.append(s)
    return out


def top_funcs(path):
    src = open(path, encoding="utf-8", errors="replace").read()
    tree = ast.parse(src)
    return {n.name: ast.get_source_segment(src, n) or "" for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def const_block(path, names):
    """取模块级常量赋值（形如 NAME = 0.93）。"""
    src = open(path, encoding="utf-8", errors="replace").read()
    out = {}
    for ln in src.splitlines():
        m = re.match(r"^([A-Z][A-Z0-9_]{2,})\s*=\s*([0-9.]+)\s*(?:#.*)?$", ln.strip())
        if m and m.group(1) in names:
            out[m.group(1)] = float(m.group(2))
    return out


# ────────────────────────────────────────────────────────────────
# A. 源码骨架一致
# ────────────────────────────────────────────────────────────────
print("=" * 78)
print("A. 源码骨架一致（Ultra 主程序 vs algorithms 剥离层）")
print("=" * 78)

import spaces
import dispatch
import periods
import finance
import loadgen
import diagnostics  # noqa: E402

MODULES = [spaces, dispatch, periods, finance, loadgen, diagnostics]
alg_funcs = {}
for mod in MODULES:
    for name, code in top_funcs(mod.__file__).items():
        alg_funcs.setdefault(name, (mod.__name__, code))

ultra_funcs = top_funcs(ULTRA)
shared = sorted(set(ultra_funcs) & set(alg_funcs))
print(f"同名顶层函数 {len(shared)} 个\n")

same, diff = [], []

# 显式 allowlist：每条必须对应 D 段的一项语义/数值验证，禁止无理由放过未知差异
EVOLVED = {
    "calc_irr": "非有限数/rate<=-1 防护；正常输入仍数值等价（D1）；v0.6.1 起 keyword-only（参数序与 calc_npv 相反）",
    "calc_npv": "v0.6.1 A-15 签名改为 keyword-only（参数序与 calc_irr 相反）；算法与数值不变（D9）",
    "compute_segmented_spaces": "局部 NaN 用 nansum 忽略而非整段归零；有限输入仍等价（D2）",
    "_segment_periods": "对齐 core：归一化别名 + 同向重叠合并 + 异向重叠报错 + 平段标签（D3）",
    "greedy_dispatch_annual": "K7 split 效率 eta_charge/eta_discharge；旧 roundtrip 调用等价（D4）",
    "optimal_dispatch_lp": "购售电分开 + revenue_basis/allow_export/export_limit + 月度需量/变压器 + 账单字段（D5）",
    "simulate_daily_dispatch": "η 口径修正 + NaN 延续 SOC + 效率校验；未触界输入仍等价（D6）",
    "_generate_load_profile": "Markov 停机分支可达性修复：p_off 判定移到 p_restart 之前（旧 elif r<p_off 恒不成立）；正常抽样分布不变（v0.6.1）",
    "periods_to_price_series": "24:00 标签改用分钟偏移构造 Timestamp（pd.Timestamp('YYYY-MM-DD 24:00') 抛 DateParseError）；常规标签等价（v0.6.1）",
    "match_fingerprint_to_industry": "有 features 时 INDUSTRY_PARAMS 短名经 INDUSTRY_ALIASES 归一为 25 行业目录名（D10）",
}
EVOLVED_TESTED = set()

for name in shared:
    a, b = norm(ultra_funcs[name]), norm(alg_funcs[name][1])
    if a == b:
        same.append(name)
    elif name in EVOLVED:
        advanced(f"已知演进: {name}", EVOLVED[name])
    else:
        diff.append(name)

if diff:
    for name in diff:
        a, b = norm(ultra_funcs[name]), norm(alg_funcs[name][1])
        only_u = [x for x in a if x not in b]
        only_a = [x for x in b if x not in a]
        bad(f"源码不一致: {name}",
            f"Ultra 独有 {len(only_u)} 行 / algorithms 独有 {len(only_a)} 行"
            + (f" | 首个差异: {only_u[0][:80]}" if only_u else "")
            + (f" | {only_a[0][:80]}" if only_a else ""))
else:
    ok(f"未演进同名函数源码骨架一致（{len(same)} 个；另有 {len(set(shared) & set(EVOLVED))} 个明确演进）")

if VERBOSE:
    print("  一致:", ", ".join(same))

unused_allowlist = sorted(set(EVOLVED) - set(shared))
if unused_allowlist:
    warn("EVOLVED allowlist 存在未命中的函数", ", ".join(unused_allowlist))

# ────────────────────────────────────────────────────────────────
# B. 常量一致
# ────────────────────────────────────────────────────────────────
print()
print("=" * 78)
print("B. 关键常量一致")
print("=" * 78)

CONSTS = ["BESS_EFF_CHARGE", "BESS_EFF_DISCHARGE", "BESS_SOC_MIN", "BESS_SOC_MAX", "BESS_DOD_DEFAULT"]
ultra_const = const_block(ULTRA, set(CONSTS))
alg_const = {}
for mod in MODULES:
    alg_const.update(const_block(mod.__file__, set(CONSTS)))

for c in CONSTS:
    u, a = ultra_const.get(c), alg_const.get(c)
    if u is None and a is None:
        ok(f"{c} 两边均未定义为常量（跳过）")
    elif u is not None and a is not None and abs(u - a) < 1e-9:
        ok(f"{c} = {u}")
    else:
        bad(f"{c} 不一致", f"Ultra={u} algorithms={a}")


# ────────────────────────────────────────────────────────────────
# C. 数值输出一致
# ────────────────────────────────────────────────────────────────
print()
print("=" * 78)
print("C. 同输入数值一致")
print("=" * 78)


def mk(module, name):
    """把 Ultra 版函数注入一份独立命名空间（不影响模块本身）。"""
    g = dict(module.__dict__)
    exec(compile(ultra_funcs[name], f"<ultra:{name}>", "exec"), g)
    return g[name]


N = 96
LABELS = [f"{(i * 15) // 60}:{(i * 15) % 60:02d}" for i in range(N)]
RAW = [(0, 8, "valley"), (8, 11, "flat"), (11, 14, "valley"),
       (14, 16, "flat"), (16, 23, "peak"), (23, 24, "flat")]

# C1 平坦负荷，三种模式
flat = np.full((5, N), 500.0)
peaky = np.tile(np.concatenate([np.full(32, 300.0), np.full(32, 900.0), np.full(32, 400.0)]), (5, 1))
neg = np.tile(np.concatenate([np.full(32, -200.0), np.full(64, 600.0)]), (5, 1))

# 原此处对比 compute_daily_spaces（Ultra vs algorithms），
# 但 Ultra v3.2.9 的 C2 修复已删除该函数、Fusion 从未有过，已无对比对象。
# algorithms 侧该函数的行为由 verify_pipeline / verify_invariants 覆盖。

# C2 分段空间：结构 + 能量
segs = periods._segment_periods(RAW)
u_seg = mk(spaces, "compute_segmented_spaces")
ur = u_seg(flat, LABELS, segs, billing={"value": 800.0}, mode="A")
ar = spaces.compute_segmented_spaces(flat, LABELS, segs, billing={"value": 800.0}, mode="A")
struct_same = (len(ur[0]) == len(ar[0]) and len(ur[1]) == len(ar[1])
               and ur[2] == ar[2] and ur[3] == ar[3])
# v3.2.10：Ultra 已同步 core v2.3.40 几何口径（与 algorithms 同一份源码骨架）→
# 两者能量应逐项相等（原先的「能量差=已知口径分叉」已消除）。
u_chg = sum(float(np.nansum(x)) for x in ur[0]); a_chg = sum(float(np.nansum(x)) for x in ar[0])
u_dis = sum(float(np.nansum(x)) for x in ur[1]); a_dis = sum(float(np.nansum(x)) for x in ar[1])
energy_same = abs(u_chg - a_chg) < 1e-6 and abs(u_dis - a_dis) < 1e-6
if struct_same and energy_same:
    ok("compute_segmented_spaces 结构+能量一致",
       f"充 {u_chg:.1f} / 放 {u_dis:.1f}")
else:
    bad("compute_segmented_spaces 不一致",
        f"结构 {struct_same} | 充 Ultra {u_chg:.1f} vs alg {a_chg:.1f} / 放 Ultra {u_dis:.1f} vs alg {a_dis:.1f}")

# C3 财务三式
from finance import calc_npv, calc_irr, calc_simple_payback  # noqa: E402
u_npv = mk(finance, "calc_npv")
u_irr = mk(finance, "calc_irr")
u_pb = mk(finance, "calc_simple_payback")
cases = [(200000.0, 1000000.0, 10, 0.08), (80507.0, 750000.0, 15, 0.06)]
# v0.6.1 A-15：algorithms 的 calc_npv/calc_irr 改为 keyword-only（两函数参数序相反）。
# Ultra 冻结版仍是位置参数，对拍时各按自己的调用形式，数值必须一致。
def _alg_npv(c):
    return calc_npv(annual_cashflow=c[0], investment=c[1], project_life=c[2],
                    discount_rate=c[3])


def _alg_irr(c):
    return calc_irr(investment=c[0], annual_cashflow=c[1], project_life=c[2])


npv_ok = all(abs(u_npv(*c) - _alg_npv(c)) < 1e-6 for c in cases)
(ok if npv_ok else bad)("calc_npv 一致", f"{[round(_alg_npv(c), 2) for c in cases]}")
irr_ok = all(abs((u_irr(*c[:3]) or 0) - (_alg_irr(c) or 0)) < 1e-6 for c in cases)
(ok if irr_ok else bad)("calc_irr 一致", f"{[_alg_irr(c) for c in cases]}")
pb_ok = abs(u_pb(1000000.0, 200000.0) - calc_simple_payback(1000000.0, 200000.0)) < 1e-9
(ok if pb_ok else bad)("calc_simple_payback 一致", f"{calc_simple_payback(1000000.0, 200000.0)}")

# C4 LP 调度
buy = np.array([0.3] * 32 + [0.65] * 12 + [0.3] * 12 + [0.65] * 8 + [1.1] * 28 + [0.65] * 4)[:N]
u_lp = mk(dispatch, "optimal_dispatch_lp")
for tag, sell in (("sell=0", np.zeros(N)), ("sell=0.35×buy", buy * 0.35)):
    ur_lp = u_lp(flat[0], buy, sell, batt_kwh=1000, Pmax=500, soc_min=0.05, soc_max=0.95)
    ar_lp = dispatch.optimal_dispatch_lp(flat[0], buy, sell, batt_kwh=1000, Pmax=500, soc_min=0.05, soc_max=0.95)
    if ur_lp.get("feasible") and ar_lp.get("feasible"):
        d = abs(ur_lp["revenue"] - ar_lp["revenue"])
        (ok if d < 0.02 else bad)(f"optimal_dispatch_lp {tag}", f"收益 {ar_lp['revenue']:.2f}（差 {d:.4f}）")
    else:
        bad(f"optimal_dispatch_lp {tag}", f"可行性不一致 {ur_lp.get('feasible')}/{ar_lp.get('feasible')}")

# C5 时段归一化三态
u_norm = mk(periods, "_normalize_periods")
forms = {
    "dict": [{"start": 8.0, "end": 11.0, "type": "flat"}],
    "tuple": [(8, 11, "flat")],
    "HH:MM": [("08:00", "11:00", "flat")],
}
for tag, p in forms.items():
    try:
        r = u_norm(p)
        r2 = periods._normalize_periods(p)
        (ok if r == r2 else bad)(f"_normalize_periods {tag}", f"{r}")
    except Exception as e:
        bad(f"_normalize_periods {tag}", f"{type(e).__name__}: {e}")

# ────────────────────────────────────────────────────────────────
# D. 已演进函数：语义/新能力验证（allowlist 每条必须有覆盖）
# ────────────────────────────────────────────────────────────────
print()
print("=" * 78)
print("D. 已演进函数的语义/新能力验证")
print("=" * 78)

# D1 calc_irr：非有限数/rate<=-1 防护 + 越界 guess 走二分兜底
from finance import calc_irr as _calc_irr  # noqa: E402

_irr_edges = [
    _calc_irr(investment=float("nan"), annual_cashflow=100.0, project_life=10, degradation=0.0),
    _calc_irr(investment=100.0, annual_cashflow=float("inf"), project_life=10, degradation=0.0),
    _calc_irr(investment=100.0, annual_cashflow=-1.0, project_life=10, degradation=0.0),
]
_irr_fb = _calc_irr(investment=500.0, annual_cashflow=100.0, project_life=10,
                    degradation=0.0, guess=-5)
_d1_ok = (all(v is None for v in _irr_edges)
          and _irr_fb is not None and abs(_irr_fb - 15.0984144771) < 1e-4)
EVOLVED_TESTED.add("calc_irr")
(ok if _d1_ok else bad)("calc_irr 非有限数防护 + 越界 guess 二分兜底", f"fallback={_irr_fb}")

# D2 compute_segmented_spaces：局部 NaN 只跳过该点，不把整段归零
_nan_load = np.full((1, N), 100.0)
_nan_load[0, 10] = np.nan
_nan_seg = [{"start": 0.0, "end": 8.0, "type": "charge", "label": "充电1"}]
_alg_nan_c, _, _, _ = spaces.compute_segmented_spaces(
    _nan_load, LABELS, _nan_seg, billing={"value": 200.0}, mode="A")
_u_css = mk(spaces, "compute_segmented_spaces")
_ultra_nan_c, _, _, _ = _u_css(
    _nan_load, LABELS, _nan_seg, billing={"value": 200.0}, mode="A")
_a_nan = float(_alg_nan_c[0][0])
_u_nan = float(_ultra_nan_c[0][0])
_d2_ok = np.isfinite(_a_nan) and 0.0 < _a_nan < 800.0 and abs(_u_nan) < 1e-12
EVOLVED_TESTED.add("compute_segmented_spaces")
(ok if _d2_ok else bad)("compute_segmented_spaces 局部 NaN 不归零整段",
                        f"alg={_a_nan:.3f}（有限） vs Ultra={_u_nan:.3f}")

# D3 _segment_periods：别名归一化 / 同向重叠合并 / 异向冲突 / 平段 / 跨午夜
def _seg_sig(rows):
    return [(s["type"], round(float(s["start"]), 4), round(float(s["end"]), 4),
             s["label"]) for s in rows]

_alias_seg = periods._segment_periods([
    (0, 8, "valley"),
    {"start": "06:00", "end": "12:00", "type": "deep_valley"},
    (12, 14, "peak"),
])
_d3_alias = _seg_sig(_alias_seg) == [
    ("charge", 0.0, 12.0, "充电1"), ("discharge", 12.0, 14.0, "放电1")]
_d3_conflict = False
try:
    periods._segment_periods([(0, 8, "valley"), (6, 12, "peak")])
except ValueError:
    _d3_conflict = True
_d3_flat = periods._segment_periods([(8, 12, "flat")])
_d3_flat_ok = (len(_d3_flat) == 1 and _d3_flat[0]["label"] == "平段"
               and _d3_flat[0]["start"] == 8.0 and _d3_flat[0]["end"] == 12.0)
_plain = [(0, 4, "charge"), (4, 8, "charge"), (10, 12, "discharge")]
_u_seg = mk(periods, "_segment_periods")
_d3_plain = _seg_sig(_u_seg(_plain)) == _seg_sig(periods._segment_periods(_plain))
try:
    from core.periods import _segment_periods as _core_segment_periods
    _canonical = [
        {"start": 22.0, "end": 6.0, "type": "charge"},
        {"start": 10.0, "end": 12.0, "type": "discharge"},
    ]
    _d3_core = _seg_sig(_core_segment_periods(_canonical)) == _seg_sig(
        periods._segment_periods(_canonical))
except Exception as exc:
    _d3_core = False
    _d3_core_exc = f"{type(exc).__name__}: {exc}"
else:
    _d3_core_exc = ""
_d3_ok = _d3_alias and _d3_conflict and _d3_flat_ok and _d3_plain and _d3_core
EVOLVED_TESTED.add("_segment_periods")
(ok if _d3_ok else bad)(
    "_segment_periods 归一化/重叠/平段/跨午夜语义",
    f"alias={_d3_alias} conflict={_d3_conflict} flat={_d3_flat_ok} "
    f"plain={_d3_plain} core={_d3_core} {_d3_core_exc}",
)

# D4 greedy_dispatch_annual：旧 roundtrip 数值等价 + K7 split 手算
from dispatch import greedy_dispatch_annual as _greedy  # noqa: E402

_u_greedy = mk(dispatch, "greedy_dispatch_annual")
_gl = np.array([50.0, 50.0, 50.0, 50.0])
_gp = np.array([100.0, 100.0, 0.0, 0.0])
_gkw = dict(batt_kwh=100.0, c_rate=1.0, eta_roundtrip=0.81,
            soc_init_frac=0.5, soc_min_frac=0.1, soc_max_frac=0.95, dt_hours=1.0)
_ug = _u_greedy(_gl, _gp, **_gkw)
_ag = _greedy(_gl, _gp, **_gkw)
_g_scalars = ("total_gen", "total_load", "total_import", "total_curtail", "direct_use")
_g_arrays = ("soc", "grid_import", "bess_charge", "bess_discharge", "curtailment")
_d4_common = (all(abs(float(_ug[k]) - float(_ag[k])) < 1e-9 for k in _g_scalars)
              and all(np.allclose(_ug[k], _ag[k], atol=1e-9, rtol=0) for k in _g_arrays))
_sg = _greedy(np.array([0.0, 0.0]), np.array([100.0, 0.0]),
              batt_kwh=100.0, c_rate=1.0, eta_charge=0.81, eta_discharge=0.9,
              soc_init_frac=0.5, soc_min_frac=0.1, soc_max_frac=0.95, dt_hours=1.0)
_d4_split = (abs(float(_sg["soc"][-1]) - 95.0) < 1e-6
             and abs(float(_sg["bess_charge"][0]) - 45.0 / 0.81) < 1e-6
             and abs(float(_sg["total_curtail"]) - (100.0 - 45.0 / 0.81)) < 1e-6)
_d4_guard = False
try:
    _greedy(np.array([1.0]), eta_charge=0.9)
except ValueError:
    _d4_guard = True
_d4_ok = _d4_common and _d4_split and _d4_guard
EVOLVED_TESTED.add("greedy_dispatch_annual")
(ok if _d4_ok else bad)("greedy_dispatch_annual 旧口径等价 + K7 split 手算",
                        f"common={_d4_common} split={_d4_split} guard={_d4_guard}")

# D5 optimal_dispatch_lp：购售电分开 / net / 月度需量 / 变压器 / 输入防护
_T8 = 8
_l8 = np.full(_T8, 20.0)
_b8 = np.full(_T8, 0.30)
_s8 = np.full(_T8, 0.60)
_r_export = dispatch.optimal_dispatch_lp(
    _l8, _b8, _s8, batt_kwh=100, Pmax=50, eta_c=1.0, eta_d=1.0,
    soc_min=0.0, soc_max=1.0, soc_init=0.5, dt=1.0)
_d5_export = False
if _r_export.get("feasible"):
    _gi = np.asarray(_r_export["grid_in"], dtype=float)
    _go = np.asarray(_r_export["grid_out"], dtype=float)
    _d5_export = (
        float(np.max(_go)) > 1e-6
        and float(np.minimum(_gi, _go).max()) < 1e-7
        and abs(_r_export["energy_cost"]
                - (_r_export["buy_cost"] - _r_export["sell_revenue"])) < 1e-9
        and abs(_r_export["revenue"]
                - round(_r_export["baseline_cost"] - _r_export["operating_cost"], 2)) <= 0.01
    )

_l_d = np.array([100.0, 100.0, 100.0, 100.0, 200.0, 200.0, 200.0, 200.0])
_b_d = np.array([0.30, 0.30, 0.30, 0.30, 0.80, 0.80, 0.80, 0.80])
_s_d = np.zeros(_T8)
_mi = [1] * 4 + [2] * 4
_dkw = dict(batt_kwh=100, Pmax=50, eta_c=0.95, eta_d=0.95,
            soc_min=0.05, soc_max=0.95, soc_init=0.5, dt=1.0,
            month_index=_mi, demand_rate=30, demand_limit=300)
_r_net = dispatch.optimal_dispatch_lp(_l_d, _b_d, _s_d, revenue_basis="net", **_dkw)
_r_inc = dispatch.optimal_dispatch_lp(_l_d, _b_d, _s_d, revenue_basis="incremental", **_dkw)
_d5_demand = False
if _r_net.get("feasible") and _r_inc.get("feasible"):
    _net_flow = _l_d + np.asarray(_r_net["ch"]) - np.asarray(_r_net["dis"])
    _obs1, _obs2 = float(_net_flow[:4].max()), float(_net_flow[4:].max())
    _pd = _r_net.get("peak_demands", {})
    _d5_demand = (
        _r_net.get("demand_enabled") is True
        and set(_pd) == {"1", "2"}
        and abs(float(_pd["1"]) - _obs1) <= 0.05
        and abs(float(_pd["2"]) - _obs2) <= 0.05
        and abs(_r_net["demand_cost"] - 30.0 * (_obs1 + _obs2)) <= 0.2
        and abs(_r_net["operating_cost"]
                - (_r_net["energy_cost"] + _r_net["demand_cost"])) < 1e-6
        and abs(_r_net["revenue"] + _r_net["operating_cost"]) <= 0.01
        and abs(_r_inc["revenue"]
                - round(_r_inc["baseline_cost"] - _r_inc["operating_cost"], 2)) <= 0.01
    )

_r_trans = dispatch.optimal_dispatch_lp(
    np.full(_T8, 100.0), np.full(_T8, 0.30), np.zeros(_T8),
    batt_kwh=100, Pmax=50, eta_c=0.95, eta_d=0.95,
    soc_min=0.05, soc_max=0.95, soc_init=0.5, dt=1.0,
    transformer_capacity=110.0)
_d5_trans = bool(_r_trans.get("feasible")) and float(
    (np.full(_T8, 100.0) + np.asarray(_r_trans["ch"])
     - np.asarray(_r_trans["dis"])).max()) <= 110.0 + 1e-4

_r_noexp = dispatch.optimal_dispatch_lp(
    _l8, _b8, _s8, batt_kwh=100, Pmax=50, eta_c=1.0, eta_d=1.0,
    soc_min=0.0, soc_max=1.0, soc_init=0.5, dt=1.0, allow_export=False)
_r_lim = dispatch.optimal_dispatch_lp(
    _l8, _b8, _s8, batt_kwh=100, Pmax=50, eta_c=1.0, eta_d=1.0,
    soc_min=0.0, soc_max=1.0, soc_init=0.5, dt=1.0, export_limit_kw=5.0)
_d5_export_cap = (
    bool(_r_noexp.get("feasible")) and float(np.max(_r_noexp["grid_out"])) == 0.0
    and bool(_r_lim.get("feasible")) and float(np.max(_r_lim["grid_out"])) <= 5.0 + 1e-6
)

def _raises_value_error(call):
    try:
        call()
    except ValueError:
        return True
    return False

_d5_guards = (
    _raises_value_error(lambda: dispatch.optimal_dispatch_lp([], [], []))
    and _raises_value_error(lambda: dispatch.optimal_dispatch_lp(
        np.array([1.0, np.nan]), np.array([0.3, 0.3]), np.array([0.0, 0.0])))
    and _raises_value_error(lambda: dispatch.optimal_dispatch_lp(
        np.ones(2), np.ones(2), np.zeros(2), dt=0.0))
    and _raises_value_error(lambda: dispatch.optimal_dispatch_lp(
        np.ones(2), np.ones(2), np.zeros(2), eta_c=0.0))
    and _raises_value_error(lambda: dispatch.optimal_dispatch_lp(
        np.ones(2), np.ones(2), np.zeros(2), revenue_basis="bogus"))
)
_d5_ok = (_d5_export and _d5_demand and _d5_trans
          and _d5_export_cap and _d5_guards)
EVOLVED_TESTED.add("optimal_dispatch_lp")
(ok if _d5_ok else bad)(
    "optimal_dispatch_lp 新口径（sell>buy/net/月度需量/变压器/导出限制/防护）",
    f"export={_d5_export} demand={_d5_demand} trans={_d5_trans} "
    f"cap={_d5_export_cap} guards={_d5_guards}",
)

# D6 simulate_daily_dispatch：安全窗口等价 + η 边界修正 + NaN 保持 SOC + 效率校验
_u_sim = mk(dispatch, "simulate_daily_dispatch")
_sim_load = np.full((2, 96), 100.0)
_sim_p = [{"start": 0.0, "end": 8.0, "type": "charge"},
          {"start": 16.0, "end": 22.0, "type": "discharge"}]
_sim_kw = dict(capacity_kwh=1000.0, power_kw=10.0, efficiency=0.9,
               initial_soc=0.2, soc_min=0.05, soc_max=0.95)
_us = _u_sim(_sim_load, LABELS, _sim_p, **_sim_kw)
_as = dispatch.simulate_daily_dispatch(_sim_load, LABELS, _sim_p, **_sim_kw)
_d6_common = all(
    np.allclose(_us[k], _as[k], atol=1e-12, rtol=0)
    for k in ("soc_trajectory", "charge_kwh", "discharge_kwh")
) and abs(float(_us["final_soc"]) - float(_as["final_soc"])) < 1e-12

_nan_sim_load = np.full((1, 96), 100.0)
_nan_sim_load[0, 1] = np.nan
_as_nan = dispatch.simulate_daily_dispatch(
    _nan_sim_load, LABELS, [{"start": 0.0, "end": 8.0, "type": "charge"}],
    capacity_kwh=1000.0, power_kw=10.0, efficiency=0.9,
    initial_soc=0.2, soc_min=0.05, soc_max=0.95)
_d6_nan = (abs(float(_as_nan["soc_trajectory"][0, 2])
               - float(_as_nan["soc_trajectory"][0, 1])) < 1e-12
           and float(_as_nan["soc_trajectory"][0, 1]) > 20.0)

_as_bound = dispatch.simulate_daily_dispatch(
    np.full((1, 96), 100.0), LABELS, [{"start": 0.0, "end": 1.0, "type": "charge"}],
    capacity_kwh=100.0, power_kw=100.0, efficiency=0.8,
    initial_soc=0.9, soc_min=0.05, soc_max=0.95)
_d6_bound = (abs(float(_as_bound["charge_kwh"][0]) - 6.25) < 1e-6
             and abs(float(_as_bound["final_soc"]) - 95.0) < 1e-6)
_d6_guard = _raises_value_error(lambda: dispatch.simulate_daily_dispatch(
    np.full((1, 96), 100.0), LABELS, _sim_p, capacity_kwh=100.0,
    power_kw=10.0, efficiency=0.0))
_d6_ok = _d6_common and _d6_nan and _d6_bound and _d6_guard
EVOLVED_TESTED.add("simulate_daily_dispatch")
(ok if _d6_ok else bad)(
    "simulate_daily_dispatch 等价窗口 + η 边界/NaN 轨迹/效率防护",
    f"common={_d6_common} nan={_d6_nan} bound={_d6_bound} guard={_d6_guard}",
)

# D7：loadgen Markov 停机分支可达性（v0.6.1）——同 seed 可复现、形状与有限性。
try:
    _lg_a = loadgen._generate_load_profile("电解铝", 5000.0, 350.0, 3, 24, seed=7)
    _lg_b = loadgen._generate_load_profile("电解铝", 5000.0, 350.0, 3, 24, seed=7)
    _lg_ok = (isinstance(_lg_a, tuple)
              and np.asarray(_lg_a[0]).shape == (3, 24)
              and np.array_equal(np.asarray(_lg_a[0]), np.asarray(_lg_b[0]))
              and np.isfinite(np.asarray(_lg_a[0], dtype=float)).all())
except Exception:
    _lg_ok = False
EVOLVED_TESTED.add("_generate_load_profile")
(ok if _lg_ok else bad)(
    "_generate_load_profile 可复现/形状/有限（Markov 停机分支修复）", str(_lg_ok))

# D8：periods_to_price_series 接受 24:00（v0.6.1）
try:
    _pps_buy, _pps_type = periods.periods_to_price_series(
        ["00:00", "23:45", "24:00"], {"充电": [("00:00", "08:00")]})
    _pps_ok = (len(_pps_buy) == 3 and abs(float(_pps_buy.iloc[0]) - 0.3) < 1e-9)
except Exception:
    _pps_ok = False
EVOLVED_TESTED.add("periods_to_price_series")
(ok if _pps_ok else bad)("periods_to_price_series 接受 24:00 标签", str(_pps_ok))

# D9 calc_npv：v0.6.1 A-15 改为 keyword-only（参数序与 calc_irr 相反）；数值不变
try:
    calc_npv(200000.0, 1000000.0, 10, 0.08)
    _npv_pos_err = False
except TypeError:
    _npv_pos_err = True
_npv_kw = calc_npv(annual_cashflow=200000.0, investment=1000000.0,
                   project_life=10, discount_rate=0.08)
_npv_ref = sum(200000.0 * (0.98 ** (y - 1)) / (1.08 ** y) for y in range(1, 11)) - 1000000.0
_npv_ok = _npv_pos_err and abs(_npv_kw - _npv_ref) < 1e-6
EVOLVED_TESTED.add("calc_npv")
(ok if _npv_ok else bad)("calc_npv keyword-only + 手算锚点（10 年 @8% 衰减 2%）",
                         f"{_npv_kw:,.2f}")

# D10：match_fingerprint_to_industry 返回名归一到 25 行业目录（v3.2.31fix）
try:
    _fp_name, _fp_conf = diagnostics.match_fingerprint_to_industry(
        {"features": {"peak_valley_ratio": 1.4, "load_factor": 0.82,
                      "cv": 0.08, "night_share": 0.6}})
    _fp_ok = _fp_name in loadgen.INDUSTRY_DIRECTORY and _fp_name == "化工(连续)"
except Exception:
    _fp_ok = False
EVOLVED_TESTED.add("match_fingerprint_to_industry")
(ok if _fp_ok else bad)(
    "match_fingerprint_to_industry 别名归一（化工 → 化工(连续)）", str(_fp_ok))

_untested = sorted((set(shared) & set(EVOLVED)) - EVOLVED_TESTED)
if _untested:
    bad("EVOLVED allowlist 缺少语义/数值验证", ", ".join(_untested))
else:
    ok(f"EVOLVED allowlist {len(set(shared) & set(EVOLVED))} 项全部有语义/数值覆盖")

# ────────────────────────────────────────────────────────────────
print()
print("=" * 78)
print(f"结果：PASS {PASS}   FAIL {FAIL}   ADVANCED {ADVANCED}   WARN {WARN}")
print("=" * 78)
if ADVANCED_ITEMS:
    print("\n已知演进差异（allowlist，已通过语义/数值验证，不计失败）：")
    for n, d in ADVANCED_ITEMS:
        print(f"  · {n}  {d}")
if WARNINGS:
    print("\n告警项（已知漂移，不计入失败）：")
    for n, d in WARNINGS:
        print(f"  · {n}  {d}")
if FAILURES:
    print("\n失败项：")
    for n, d in FAILURES:
        print(f"  - {n}  {d}")
sys.exit(1 if FAIL else 0)
