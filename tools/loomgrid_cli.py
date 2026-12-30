# -*- coding: utf-8 -*-
"""LoomGrid 命令行（2026-12-30 扩展）。

    python tools/loomgrid_cli.py demo [case.json]        # 写一份 96 点示例 case
    python tools/loomgrid_cli.py run <case.json>         # 跑 case → 摘要（JSON）
    python tools/loomgrid_cli.py sweep <case.json>       # 容量扫描 + Pareto 前沿
    python tools/loomgrid_cli.py sensitivity <case.json> # tornado + Monte Carlo（收益）
    python tools/loomgrid_cli.py trace <case.json>       # 调度账单逐项对账
    python tools/loomgrid_cli.py npv --cashflow ...     # NPV 逐年拆解
    python tools/loomgrid_cli.py batch pro|pro_max <files...> --out DIR  # 无头批量出图
"""
import argparse
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "algorithms"))
sys.path.insert(0, ROOT)

from casefile import make_demo_case, save_case, load_case, run_case  # noqa: E402


_SHARED_KEYS = ("eta_c", "eta_d", "soc_min", "soc_max", "soc_init",
                "demand_rate", "demand_limit")


def _numeric_params(case):
    """case.params 里的数值参数 + dt（非数值忽略，交给各命令默认值）。"""
    p = case.get("params") or {}
    out = {}
    for k in ("batt_kwh", "Pmax", "eta_c", "eta_d", "soc_min", "soc_max",
              "soc_init", "demand_rate", "demand_limit"):
        if k in p:
            try:
                out[k] = float(p[k])
            except (TypeError, ValueError):
                pass
    dt = float(case.get("dt", p.get("dt", 0.25)))
    return out, dt


def _cmd_sweep(a):
    from algorithms import pareto

    case = load_case(a.path)
    p, dt = _numeric_params(case)
    base_cap = p.get("batt_kwh", 1000.0)
    if a.capacities:
        caps = [float(x) for x in a.capacities.split(",") if x.strip()]
    else:
        caps = [base_cap * f for f in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)]
    ratio = (p.get("Pmax", base_cap * 0.5) / base_cap) if base_cap > 0 else 0.5
    shared = {k: p[k] for k in _SHARED_KEYS if k in p}
    rows = pareto.capacity_sweep(
        case["load_kw"], case["buy_price"], case["sell_price"], caps,
        Pmax_ratio=ratio, days_per_year=a.days_per_year,
        investment_per_kwh=a.investment_per_kwh,
        discount_rate=a.discount_rate, life=a.life,
        degradation=a.degradation, dt=dt, **shared,
    )
    front = pareto.pareto_front(rows)
    print(json.dumps({"rows": rows, "pareto_indices": front},
                     ensure_ascii=False, indent=2))
    return 0


def _cmd_sensitivity(a):
    from algorithms import dispatch as dispatch_mod
    from algorithms import sensitivity as sensitivity_mod

    case = load_case(a.path)
    p, dt = _numeric_params(case)
    load = np.asarray(case["load_kw"], dtype=float)
    buy = np.asarray(case["buy_price"], dtype=float)
    sell = np.asarray(case["sell_price"], dtype=float)
    base_cap = p.get("batt_kwh", 1000.0)
    base_pmax = p.get("Pmax", base_cap * 0.5)
    base_eta_c = p.get("eta_c", 0.95)
    base_eta_d = p.get("eta_d", 0.95)
    shared = {k: p[k] for k in _SHARED_KEYS if k in p
              and k not in ("eta_c", "eta_d")}
    sp = float(a.spread)

    def evaluate(params):
        scale = float(params.get("price_scale", 1.0))
        sell_scale = float(params.get("sell_scale", 1.0))
        res = dispatch_mod.optimal_dispatch_lp(
            load, buy * scale, sell * scale * sell_scale,
            batt_kwh=base_cap * float(params.get("capacity_scale", 1.0)),
            Pmax=base_pmax * float(params.get("power_scale", 1.0)),
            eta_c=min(1.0, base_eta_c * float(params.get("eta_scale", 1.0))),
            eta_d=min(1.0, base_eta_d * float(params.get("eta_scale", 1.0))),
            dt=dt, **shared,
        )
        return float(res.get("revenue", 0.0)) if res.get("feasible") else float("nan")

    base = {"price_scale": 1.0, "sell_scale": 1.0, "capacity_scale": 1.0,
            "power_scale": 1.0, "eta_scale": 1.0}
    vary = {
        "price_scale": (1.0 - sp, 1.0 + sp),
        "sell_scale": (1.0 - sp, 1.0 + sp),
        "capacity_scale": (1.0 - sp, 1.0 + sp),
        "power_scale": (1.0 - sp, 1.0 + sp),
        "eta_scale": (1.0 - float(a.eta_spread), 1.0),
    }
    tor = sensitivity_mod.tornado(base, vary, evaluate)
    mc = None
    if a.n > 0:
        dists = {
            "price_scale": ("uniform", 1.0 - sp, 1.0 + sp),
            "capacity_scale": ("normal", 1.0, sp / 2.0),
            "power_scale": ("normal", 1.0, sp / 2.0),
            "eta_scale": ("uniform", 1.0 - float(a.eta_spread), 1.0),
        }
        mc = sensitivity_mod.monte_carlo(base, dists, evaluate, n=a.n, seed=a.seed)
        mc = {k: v for k, v in mc.items() if k != "samples"}
    print(json.dumps({"tornado": tor, "monte_carlo": mc},
                     ensure_ascii=False, indent=2, default=str))
    return 0


def _cmd_trace(a):
    from algorithms import dispatch as dispatch_mod
    from algorithms import trace as trace_mod

    case = load_case(a.path)
    p, dt = _numeric_params(case)
    month_index = case.get("month_index")
    kw = {k: v for k, v in p.items() if k in _SHARED_KEYS or k in ("batt_kwh", "Pmax")}
    if month_index is not None:
        kw["month_index"] = month_index
    res = dispatch_mod.optimal_dispatch_lp(
        case["load_kw"], case["buy_price"], case["sell_price"], dt=dt, **kw)
    bd = trace_mod.dispatch_breakdown(
        res, case["load_kw"], case["buy_price"], case["sell_price"],
        dt=dt, demand_rate=p.get("demand_rate", 0.0),
        month_index=month_index, demand_limit=p.get("demand_limit"),
    )
    print(json.dumps(bd, ensure_ascii=False, indent=2, default=str))
    return 0 if bd.get("match") else 1


def _cmd_npv(a):
    from algorithms import trace as trace_mod

    b = trace_mod.npv_breakdown(a.cashflow, a.investment, a.life,
                               a.discount, a.degradation)
    print(json.dumps(b, ensure_ascii=False, indent=2))
    return 0


def _cmd_batch(a):
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    files = [os.path.abspath(x) for x in a.files]
    if a.app == "pro":
        from pro.contracts import RunSpec
        from pro.pipeline.headless import run_headless
    else:
        from pro_max.contracts import RunSpec
        from pro_max.pipeline.headless import run_headless
    spec = RunSpec(files=files, output_dir=out)
    result = run_headless(spec, workers_n=a.workers, out_workers=a.workers,
                          make_report=not a.no_report)
    summary = {
        "app": a.app,
        "output_dir": result.get("output_dir"),
        "charts": len(result.get("paths") or []),
        "failed": list(result.get("failed") or []),
        "report": result.get("report"),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["charts"] > 0 else 1


def main(argv=None):
    ap = argparse.ArgumentParser(prog="loomgrid", description="LoomGrid CLI（中国工商业储能测算）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_demo = sub.add_parser("demo", help="写一份 96 点示例 case（JSON）")
    p_demo.add_argument("path", nargs="?", default="case_demo.json")

    p_run = sub.add_parser("run", help="跑 case.json → 摘要")
    p_run.add_argument("path")

    p_sweep = sub.add_parser("sweep", help="容量扫描 + Pareto 前沿（JSON）")
    p_sweep.add_argument("path")
    p_sweep.add_argument("--capacities", default="", help="逗号分隔的候选容量 kWh；缺省=基准容量×0.5/0.75/1/1.25/1.5/2")
    p_sweep.add_argument("--days-per-year", type=float, default=330.0)
    p_sweep.add_argument("--investment-per-kwh", type=float, default=750.0)
    p_sweep.add_argument("--discount-rate", type=float, default=0.06)
    p_sweep.add_argument("--life", type=int, default=15)
    p_sweep.add_argument("--degradation", type=float, default=0.015)

    p_sens = sub.add_parser("sensitivity", help="单因子 tornado + Monte Carlo（收益）")
    p_sens.add_argument("path")
    p_sens.add_argument("--spread", type=float, default=0.2)
    p_sens.add_argument("--eta-spread", type=float, default=0.05)
    p_sens.add_argument("--n", type=int, default=200)
    p_sens.add_argument("--seed", type=int, default=42)

    p_trace = sub.add_parser("trace", help="调度账单逐项对账")
    p_trace.add_argument("path")

    p_npv = sub.add_parser("npv", help="NPV 逐年拆解")
    p_npv.add_argument("--cashflow", type=float, required=True)
    p_npv.add_argument("--investment", type=float, required=True)
    p_npv.add_argument("--life", type=int, default=15)
    p_npv.add_argument("--discount", type=float, default=0.07)
    p_npv.add_argument("--degradation", type=float, default=0.02)

    p_batch = sub.add_parser("batch", help="无头批量出图（Pro / Pro Max，无需打开 GUI）")
    p_batch.add_argument("app", choices=("pro", "pro_max"))
    p_batch.add_argument("files", nargs="+")
    p_batch.add_argument("--out", required=True)
    p_batch.add_argument("--workers", type=int, default=1)
    p_batch.add_argument("--no-report", action="store_true")

    a = ap.parse_args(argv)
    if a.cmd == "demo":
        c = make_demo_case()
        save_case(a.path, c)
        print(f"written {a.path}（{len(c['load_kw'])} 点）")
        return 0
    if a.cmd == "run":
        out = run_case(load_case(a.path))
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out.get("feasible") else 1
    if a.cmd == "sweep":
        return _cmd_sweep(a)
    if a.cmd == "sensitivity":
        return _cmd_sensitivity(a)
    if a.cmd == "trace":
        return _cmd_trace(a)
    if a.cmd == "npv":
        return _cmd_npv(a)
    if a.cmd == "batch":
        return _cmd_batch(a)
    return 2


if __name__ == "__main__":
    sys.exit(main())
