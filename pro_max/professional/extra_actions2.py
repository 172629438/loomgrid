# -*- coding: utf-8 -*-
"""G-05 续二：四个基于 pro_max.analysis 现成算法的 action adapter（批 A）。

- demandReduction   需量分析（demand.analyze_from_series，Ultra _run_demand_analysis 同源）
- algorithmCompare  需量算法对比（demand.compare_demand + format_demand_comparison）
- scenarioCompare   场景对比（comparison.compare_scenarios + economic_summary）
- htmlReport        专业 HTML 报告（html_report.generate_html_report）

全部是薄包装：不新增算法，只把 model → 函数参数 → {title, text, table} 的翻译补齐。
"""

from __future__ import annotations

import os
from datetime import datetime

import numpy as np


def _full_load(model):
    """(full, times, dates) —— 与 adapters/bind_engineer 同源。"""
    full, times, dates = model.full_load()
    arr = np.asarray(full, dtype=float)
    if arr.size == 0:
        raise ValueError("无可用负荷数据")
    return arr, list(times), list(dates)


def _demand_price(model, payload=None) -> float:
    """需量电价：payload 显式值 > 当前省份电价库 demand > 30。"""
    data = payload or {}
    if "demand_price" in data:
        try:
            return float(data["demand_price"])
        except (TypeError, ValueError):
            pass
    try:
        from pro_max.analysis.tariff import get_tariff_demand_price

        return float(get_tariff_demand_price(getattr(model, "province", ""), 30.0))
    except Exception:
        return 30.0


def bind_demand_reduction(services):
    def demand_reduction(model, payload, progress, cancel):
        from pro_max.analysis.demand import analyze_from_series, load_array_to_series

        full, times, dates = _full_load(model)
        series = load_array_to_series(full, times, dates)
        price = _demand_price(model, payload)

        res = analyze_from_series(series, window_minutes=15, demand_price=price)
        d = res["demand_result"]
        charge = res["charge"]
        cmp_ = res["comparison"]

        raw_monthly = getattr(d, "monthly_max", None)
        monthly = list(raw_monthly.items())[:12] if raw_monthly is not None else []
        detail = "\n".join("  %s: %.1f kW" % (str(k), float(v)) for k, v in monthly)

        text = (
            "全局最大需量: %.1f kW\n"
            "发生时刻: %s\n"
            "基本电费（各月最大需量合计）: ¥%s（按 %s 元/kW/月）\n"
            "滑动 vs 固定窗口: 滑动 %.1f / 固定 %.1f kW（Δ %+.1f）\n"
            "月度最大需量:\n%s"
            % (
                float(d.max_demand),
                d.peak_timestamp,
                format(float(charge.get("demand_charge", 0.0)), ",.0f"),
                price,
                float(cmp_["sliding_max"]),
                float(cmp_["fixed_max"]),
                float(cmp_["delta_kw"]),
                detail or "  （无分月数据）",
            )
        )

        return {
            "title": "需量分析",
            "text": text,
            "table": {
                "headers": ["月份", "最大需量 (kW)"],
                "rows": [[str(k), "%.1f" % float(v)] for k, v in monthly],
            },
        }

    services.actions["demandReduction"] = demand_reduction


def bind_algorithm_compare(services):
    def algorithm_compare(model, payload, progress, cancel):
        from pro_max.analysis.demand import compare_demand, format_demand_comparison

        full, times, dates = _full_load(model)
        res = compare_demand(
            full, times, dates, window_minutes=15, demand_price=_demand_price(model, payload)
        )
        return {"title": "算法对比", "text": format_demand_comparison(res)}

    services.actions["algorithmCompare"] = algorithm_compare


def bind_scenario_compare(services):
    def scenario_compare(model, payload, progress, cancel):
        from pro_max.analysis.comparison import (
            GlobalEconomics,
            compare_scenarios,
            default_scenarios,
        )
        from pro_max.professional.economics import economic_summary

        def econ_fn(power, capacity, dod, efficiency, system_cost, demand_charge, project_years):
            dod_frac = dod / 100.0 if dod > 1 else dod
            eff_frac = efficiency / 100.0 if efficiency > 1 else efficiency
            return economic_summary(
                model,
                rated_power=power,
                capacity=capacity,
                dod=dod_frac,
                efficiency=eff_frac,
                system_cost_per_kwh=system_cost,
                demand_charge=demand_charge,
                project_years=project_years,
            )

        base_config = {
            "power_kW": model.rated_power or 100,
            "capacity_kWh": model.options.config_capacity,
            "dod": model.options.dod,
            "efficiency": round(float(services.charge_efficiency) * 100),
        }
        scenarios = default_scenarios(base_config)
        global_economics = GlobalEconomics(
            system_cost_per_kwh=float(model.options.system_cost_per_kwh),
            demand_charge=_demand_price(model),
            project_years=10,
        )
        out = compare_scenarios(
            econ_fn, scenarios=scenarios, global_economics=global_economics
        )

        rows = []
        best_text = ""
        for i, (sc, disp) in enumerate(zip(scenarios, out["displays"])):
            if disp.get("status") == "ok":
                econ = out["results"][i] or {}
                rows.append([
                    sc.label,
                    "%.0f / %.0f" % (sc.power_kw, sc.capacity_kwh),
                    str(econ.get("irr", "")),
                    "%.0f" % float(econ.get("npv", 0) or 0),
                    str(econ.get("payback_years", "")),
                ])
                if i == out.get("best_index"):
                    best_text = disp.get("text", "")
            else:
                rows.append([sc.label, "%.0f / %.0f" % (sc.power_kw, sc.capacity_kwh),
                             disp.get("text", disp.get("status", "")), "", ""])

        best = scenarios[out["best_index"]] if scenarios else None

        return {
            "title": "场景对比",
            "text": "最优方案: %s\n%s" % (best.label if best else "-", best_text),
            "table": {
                "headers": ["场景", "功率/容量", "IRR (%)", "NPV (¥)", "回收期 (年)"],
                "rows": rows,
            },
        }

    services.actions["scenarioCompare"] = scenario_compare


def _report_dir() -> str:
    base = os.path.join(os.path.expanduser("~"), "LoomGridPro_Reports")
    os.makedirs(base, exist_ok=True)
    return base


def bind_html_report(services):
    def html_report(model, payload, progress, cancel):
        from pro_max.analysis.html_report import generate_html_report

        work = model.work_dict()
        if not work:
            raise ValueError("无可用负荷数据")

        econ = model.economics or model.update_economics()
        diag = model.diagnostics or {}

        out_dir = str((payload or {}).get("output_dir") or "").strip() or _report_dir()
        os.makedirs(out_dir, exist_ok=True)
        fp = os.path.join(
            out_dir, "方案报告_%s.html" % datetime.now().strftime("%Y%m%d_%H%M%S")
        )

        ok, msg = generate_html_report(
            work,
            econ,
            diag if isinstance(diag, dict) else {},
            fp,
            project_name=str(getattr(model, "asset", "") or ""),
            storage_config={
                "power_kw": model.rated_power or 0,
                "capacity_kwh": model.options.config_capacity,
            },
        )
        if not ok:
            raise RuntimeError("HTML 报告生成失败：%s" % msg)

        return {
            "title": "HTML专业报告",
            "text": "已生成：%s" % fp,
        }

    services.actions["htmlReport"] = html_report
