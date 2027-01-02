# -*- coding: utf-8 -*-
"""Pro Max 专业分析的扩展 action 适配（原 extra_actions / 2 / 3 / 4 合并为按领域的一份）。

都是 pro_max.analysis 已有算法的薄包装；按功能分组：
  - 灵敏度 / 峰谷对比 / 循环：risk / demand / algorithms.battery
  - 需量削减 / 算法对比 / 场景对比 / HTML 报告
  - 优化 / MILP / 负荷模拟 / 四目标对比
  - 电池对比 / 设备对比 / 光伏返送 / 导入光伏 / 导入电价
"""
from __future__ import annotations

import math
import os
from datetime import datetime

import numpy as np


def bind_sensitivity(services):
    def sensitivity(model, payload, progress, cancel):
        from pro_max.analysis.risk import run_sensitivity_analysis

        econ = services.economic_summary
        if econ is None:
            raise ValueError("经济分析服务未接入")

        peak, valley = model.price_params()
        cost = float(getattr(model.options, "system_cost_per_kwh", 750.0) or 750.0)

        ranges = {
            "peak_price": (round(peak * 0.8, 2), round(peak * 1.2, 2), 5),
            "valley_price": (round(valley * 0.8, 2), round(valley * 1.2, 2), 5),
            "system_cost_per_kwh": (cost * 0.8, cost * 1.2, 5),
        }
        res = run_sensitivity_analysis(lambda **kw: econ(model, **kw), ranges)

        rows = []
        for param, sweep in res.items():
            for value, irr, npv, payback in sweep:
                rows.append([param, str(value), str(irr), str(npv), str(payback)])

        return {
            "title": "敏感性分析",
            "text": "对 %s 各取 5 档扫描（IRR / NPV / 回收期）" % "、".join(res),
            "table": {
                "headers": ["参数", "取值", "IRR (%)", "NPV (¥)", "回收期 (年)"],
                "rows": rows,
            },
        }

    services.actions["sensitivity"] = sensitivity


def bind_peak_compare(services):
    def peak_compare(model, payload, progress, cancel):
        from pro_max.analysis.demand import load_array_to_series, compare_windows

        work = model.work_data()
        if not work:
            raise ValueError("无可用负荷数据")

        lines = []
        rows = []
        for key in sorted(work):
            item = work[key]
            try:
                s = load_array_to_series(item.load_array, item.time_labels, item.date_labels)
                w = compare_windows(s)
            except Exception:
                continue
            lines.append(
                "%s: 固定窗 %.1f / 滑窗 %.1f kW（Δ %.1f）"
                % (key, w["fixed_max"], w["sliding_max"], w["delta_kw"])
            )
            rows.append([
                str(key),
                "%.1f" % w["fixed_max"],
                "%.1f" % w["sliding_max"],
                "%.1f" % w["delta_kw"],
            ])

        return {
            "title": "削峰对比",
            "text": "\n".join(lines[:12]) or "无可算月份",
            "table": {
                "headers": ["月份", "固定窗最大需量(kW)", "滑窗最大需量(kW)", "差值(kW)"],
                "rows": rows,
            },
        }

    services.actions["peakCompare"] = peak_compare


def bind_cycle(services):
    def cycle(model, payload, progress, cancel):
        from algorithms.battery import rainflow_count

        depths = []
        for res in model.spaces.values():
            for d in range(res.days):
                ch = sum(float(s[d]) for s in res.charge if d < len(s))
                dh = sum(float(s[d]) for s in res.discharge if d < len(s))
                depths.append(min(ch, dh))

        if not depths:
            raise ValueError("无充放电空间数据")

        arr = np.asarray(depths, dtype=float)
        cap = float(getattr(model.options, "config_capacity", 0) or 0)
        # 与 economics._rainflow_annual_cycles 同口径：分母用可用容量 cap*dod（旧写法用额定容量，EFC 差 1/dod）。
        _dod = float(getattr(model.options, "dod", 95) or 95) / 100.0

        out = rainflow_count(arr, capacity_ref=(cap * _dod) if cap > 0 else 1.0)

        return {
            "title": "循环分析",
            "text": (
                "雨流计数（逐日）：整循环 %s 个、半循环 %s 个；EFC %s"
                % (out.get("n_full"), len(out.get("half_cycles") or []), out.get("efc"))
            ),
            "table": {
                "headers": ["指标", "值"],
                "rows": [
                    ["整循环数", str(out.get("n_full"))],
                    ["半循环数", str(len(out.get("half_cycles") or []))],
                    ["EFC（等效满充放）", str(out.get("efc"))],
                ],
            },
        }

    services.actions["cycle"] = cycle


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


_PMS = 0.06  # 折现率（Ultra _run_pareto_analysis 用 0.06）


def _first_item(work):
    return work[next(iter(work))]


def _dt_hours(work) -> float:
    """每日采样步长（小时）。bridge_ultra_to_milp 的 datetime 只到日期（同一天多行同值），
    所以必须显式传 dt，否则 solve_milp_capacity 的等间隔检查会报错。"""
    try:
        arr = np.asarray(work[next(iter(work))]["load_array"])
        n_points = int(arr.shape[1])
    except Exception:
        n_points = 96
    return 24.0 / max(n_points, 1)


def bind_optimization(services):
    def optimization(model, payload, progress, cancel):
        from pro_max.analysis.optimizer import StorageOptimizer

        work = model.work_data()
        if not work:
            raise ValueError("无可用负荷数据")

        first = _first_item(work)
        arr = np.asarray(first.load_array, dtype=float)
        peak, valley = model.price_params()

        pv_arr = None
        if model.pv_profile:
            try:
                pv_arr = np.asarray(next(iter(model.pv_profile.values())), dtype=float)
            except Exception:
                pv_arr = None

        opt = StorageOptimizer(
            arr,
            list(first.time_labels),
            list(first.date_labels),
            peak_price=float(peak),
            valley_price=float(valley),
            system_cost_per_kwh=float(model.options.system_cost_per_kwh or 750.0),
            pv_array=pv_arr,
        )
        result = opt.optimize()

        objs = [
            ("最大NPV", "best_npv"),
            ("最快回本", "best_payback"),
            ("最大利润", "best_profit"),
            ("最高光伏", "best_pv"),
        ]
        rows = []
        for label, key in objs:
            r = result.get(key) or {}
            rows.append([
                label,
                str(r.get("power", "-")),
                str(r.get("capacity", "-")),
                "%.0f" % float(r.get("npv", 0) or 0),
                "%.1f" % float(r.get("payback", 0) or 0),
                "%.0f" % float(r.get("annual_net", 0) or 0),
                "%.1f%%" % float(r.get("pv_utilization", 0) or 0),
            ])

        best = result.get("best_npv") or {}
        text = (
            "最大NPV 配置：%s kW / %s kWh，NPV ¥%s，回收期 %s 年，年净收益 ¥%s"
            % (
                best.get("power", "-"),
                best.get("capacity", "-"),
                format(float(best.get("npv", 0) or 0), ",.0f"),
                "%.1f" % float(best.get("payback", 0) or 0),
                format(float(best.get("annual_net", 0) or 0), ",.0f"),
            )
        )

        return {
            "title": "储能优化",
            "text": text,
            "table": {
                "headers": ["优化目标", "功率(kW)", "容量(kWh)", "NPV(¥)",
                            "回收期(年)", "年净收益(¥)", "光伏利用率"],
                "rows": rows,
            },
        }

    services.actions["optimization"] = optimization


def bind_milp(services):
    def milp(model, payload, progress, cancel):
        from pro_max.analysis.dispatch import algo

        m = algo("milp")
        work = model.work_dict()
        if not work:
            raise ValueError("无可用负荷数据")

        peak, valley = model.price_params()

        # 分时电价时段：按月份取 live tariff 库的 periods（canonical 省名 + 当前导入价）。
        tariff_periods = {}
        try:
            from pro_max.analysis.month_keys import try_month_from_value
            from pro_max.analysis.tariff import get_tariff_periods

            for mk in work:
                mnum = try_month_from_value(mk)
                if mnum is None:
                    continue
                sel = get_tariff_periods(model.province, mnum)
                if sel:
                    tariff_periods[str(mnum)] = sel
        except Exception:
            tariff_periods = {}

        df = m.bridge_ultra_to_milp(
            work,
            strategy_periods=model.strategy_periods,
            pv_data=dict(model.pv_profile) if model.pv_profile else None,
            peak_price=float(peak),
            valley_price=float(valley),
            tariff_periods=tariff_periods,
        )
        if getattr(df, "empty", True):
            raise ValueError("MILP 数据桥接失败")

        unit_cap = float(model.options.unit_capacity or 261.248)
        unit_pow = float(model.options.unit_power or 125.0)
        dod = float(model.options.dod or 95)
        unit_price = float(model.options.system_cost_per_kwh or 750.0) * unit_cap

        devices = [
            m.MilpDevice(
                capacity=unit_cap * dod / 100.0,
                max_c_rate=unit_pow / unit_cap,
                price=unit_price,
            )
        ]
        try:
            from pro_max.analysis.tariff import get_tariff_demand_price

            demand_price = float(get_tariff_demand_price(model.province, 30.0))
        except Exception:
            demand_price = 30.0
        config = m.MilpConfig(
            devices=devices,
            demands_price={int(k): demand_price for k in sorted(df["month"].unique())},
            discount_rate=0.06,
            lifecycle=25,
        )

        # v3.2 缓存 + 60s 超时（Ultra _cached_milp_solve / _run_milp_with_timeout）
        from pro_max.analysis.compute_cache import _cached_milp_solve

        result = _cached_milp_solve(df, config, dt=_dt_hours(work))
        status = str(getattr(result, "status", "") or "")

        if status not in ("optimal", "feasible"):
            raise ValueError("MILP 求解未成功：%s" % (status or "未知"))

        cap = float(result.capacity_kwh) * 100.0 / dod if dod > 0 else float(result.capacity_kwh)

        return {
            "title": "MILP精准规划",
            "text": (
                "MILP 状态：%s（%d 行 / %d 个月）\n"
                "推荐配置：%s kWh（%s 台）\n"
                "求解耗时：%.1fs"
                % (
                    status,
                    len(df),
                    int(df["month"].nunique()),
                    round(cap, 1),
                    getattr(result, "device_count", "-"),
                    float(getattr(result, "solve_time_s", 0.0) or 0.0),
                )
            ),
            # run_action 会用它更新 model.options.config_capacity 并重算经济
            "capacity": round(cap, 1),
            # run_action 对 milp 还要校验 status ∈ {optimal, feasible}
            "status": status,
        }

    services.actions["milp"] = milp


def bind_simulation(services):
    def simulation(model, payload, progress, cancel):
        from pro_max.analysis.loadsim_model import (
            LoadSimulationParams,
            simulation_summary,
            simulate_from_params,
        )

        work = model.work_data()
        if not work:
            raise ValueError("无可用负荷数据")

        full, times, dates = model.full_load()
        arr = np.asarray(full, dtype=float)
        if arr.size == 0:
            raise ValueError("无可用负荷数据")

        n_points = arr.shape[1]
        daily = np.nansum(np.maximum(arr, 0), axis=1) * 24.0 / max(n_points, 1)
        daily_kwh = float(np.mean(daily))
        peak_kw = float(np.nanmax(arr))

        res_names = {96: "15分钟(96点)", 48: "30分钟(48点)", 24: "1小时(24点)"}
        params = LoadSimulationParams(
            province=str(model.province or "不使用") or "不使用",
            daily_kwh=max(daily_kwh, 1.0),
            peak_kw=max(peak_kw, 1.0),
            days=int(min(max(arr.shape[0], 7), 365)),
            resolution=res_names.get(n_points, "15分钟(96点)"),
        )

        sim = simulate_from_params(params, seed=0)
        sim_arr = sim.get("load_array") if isinstance(sim, dict) else None
        if sim_arr is None and isinstance(sim, dict):
            for key in ("array", "data", "profile"):
                if key in sim:
                    sim_arr = sim[key]
                    break

        if sim_arr is None:
            raise RuntimeError("负荷模拟未返回数据")

        sim_arr = np.asarray(sim_arr, dtype=float)
        if sim_arr.ndim != 2:
            raise RuntimeError("负荷模拟返回的数组不是二维")

        sim_dates = sim.get("date_labels") if isinstance(sim, dict) else None
        if not sim_dates:
            sim_dates = [
                "2025-01-%02d" % (i + 1) for i in range(sim_arr.shape[0])
            ]

        summary = simulation_summary(sim_arr, list(sim_dates))
        text = (
            "按当前数据特征生成 %d 天模拟负荷（%d 点/天）\n"
            "日均用电 %.0f kWh（工作日 %.0f / 周末 %.0f）\n"
            "峰值 %.0f kW，谷值 %.0f kW"
            % (
                summary["n_days"],
                summary["n_points"],
                summary["daily_kwh"],
                summary["weekday_kwh"],
                summary["weekend_kwh"],
                summary["peak_kw"],
                summary["min_kw"],
            )
        )

        return {
            "title": "负荷模拟",
            "text": text,
            "table": {
                "headers": ["指标", "值"],
                "rows": [
                    ["天数", str(summary["n_days"])],
                    ["采样点", str(summary["n_points"])],
                    ["日均用电 (kWh)", "%.0f" % summary["daily_kwh"]],
                    ["工作日 (kWh)", "%.0f" % summary["weekday_kwh"]],
                    ["周末 (kWh)", "%.0f" % summary["weekend_kwh"]],
                    ["峰值 (kW)", "%.0f" % summary["peak_kw"]],
                    ["谷值 (kW)", "%.0f" % summary["min_kw"]],
                ],
            },
        }

    services.actions["simulation"] = simulation


def bind_pareto(services):
    def pareto(model, payload, progress, cancel):
        """Ultra _run_pareto_analysis：两策略（最小可行容量 / 满载利用率）× 四目标表。"""
        work = model.work_data()
        if not work:
            raise ValueError("无可用负荷数据")

        peak_p, valley_p = model.price_params()
        unit_cap = float(model.options.unit_capacity or 261.248)
        unit_price = float(model.options.system_cost_per_kwh or 750.0) * unit_cap
        # v3.2.31fix: 四目标对比的三个固定假设改读高级模式参数（默认 0.06 / 25 年 / 0.02）。
        from core.advanced_params import get_param
        discount = float(get_param("PARETO_DISCOUNT_RATE"))
        lifecycle = int(get_param("PARETO_LIFECYCLE_YEARS"))
        degradation = float(get_param("PARETO_DEGRADATION"))

        # 年收益：用当前空间的总放电、总充电（与 Ultra 同式）
        total_ch = 0.0
        total_dis = 0.0
        for res in model.spaces.values():
            for seg in res.charge:
                total_ch += float(np.nansum(seg))
            for seg in res.discharge:
                total_dis += float(np.nansum(seg))

        # P1-4：按数据覆盖天数年化（与 economics.py 的 365/_n_days 口径一致）。
        n_days = 0
        for res in model.spaces.values():
            try:
                n_days += int(res.days)
            except Exception:
                pass
        if n_days <= 0:
            n_days = sum(int(getattr(item, "days", 0) or 0) for item in work.values())
        year_scale = 365.0 / max(n_days, 1)
        annual_revenue = (
            total_dis * float(peak_p) - total_ch * float(valley_p)
        ) * year_scale

        original_estimate = model.options.estimate
        original_cap = model.options.config_capacity

        rows = []
        try:
            for mode, label in (("minimum", "最小可行容量"), ("full", "满载利用率")):
                model.options.update({"estimate": mode})
                try:
                    cap = float(model.calculate_capacity() or 0.0)
                except Exception:
                    cap = 0.0

                # v3.2.31fix: 台数改 ceil（与 pro/model/professional.py 同口径）；原 round
                # 把 390/261.248=1.49 台算成 1 台（261 kWh < 需求 390 kWh）。
                num_units = max(1, math.ceil(cap / unit_cap - 1e-9)) if unit_cap > 0 else 1
                investment = num_units * unit_price

                npv_val = -investment
                for y in range(1, lifecycle + 1):
                    cf = annual_revenue * ((1 - degradation) ** (y - 1))
                    if y == 10:
                        cf -= investment * 0.6
                    npv_val += cf / ((1 + discount) ** y)

                cumulative = -investment
                payback = lifecycle
                for y in range(1, lifecycle + 1):
                    cf = annual_revenue * ((1 - degradation) ** (y - 1))
                    cumulative += cf
                    if cumulative >= 0:
                        payback = y - 1 + (cumulative - cf) / max(cf, 1)
                        break

                pv_rate = 0.0
                if model.pv_profile:
                    total_pv = 0.0
                    total_load = 0.0
                    for key, item in work.items():
                        total_load += float(np.sum(np.maximum(item.load_array, 0)))
                        arr_pv = model.pv_profile.get(key)
                        if arr_pv is None:
                            arr_pv = model.pv_profile.get(item.month)
                        if arr_pv is not None:
                            total_pv += float(np.sum(np.maximum(np.asarray(arr_pv), 0)))
                    if total_pv > 0:
                        pv_rate = min(95.0, min(total_pv, total_load) / max(total_pv, 1) * 100.0)

                rows.append([
                    label,
                    "%.0f" % cap,
                    str(num_units),
                    "%.1f" % (investment / 10000),
                    "%.1f" % (annual_revenue / 10000),
                    "%.1f" % payback,
                    "%.1f" % (npv_val / 10000),
                    "%.0f" % pv_rate,
                ])
        finally:
            model.options.update({"estimate": original_estimate})
            model.options.update({"config_capacity": original_cap})
            model.configured = model.options.config_capacity > 0

        return {
            "title": "四目标对比",
            "text": "策略 × 经济指标并排对比（25 年，折现 %.0f%%，年衰减 %.0f%%）"
            % (discount * 100, degradation * 100),
            "table": {
                "headers": ["策略", "容量(kWh)", "台数", "投资(万元)",
                            "年收益(万元)", "回收期(年)", "25年NPV(万元)", "光利率(%)"],
                "rows": rows,
            },
        }

    services.actions["pareto"] = pareto


def bind_battery(services):
    def battery_action(model, payload, progress, cancel):
        from pro_max.analysis.battery_catalog import compare_battery_options

        work = model.work_data()
        if not work:
            raise ValueError("无可用负荷数据")
        full, times, dates = model.full_load()
        from .model import month_number

        first_key = next(iter(work))
        first = work[first_key]
        _month = month_number(first_key)
        _periods = getattr(model, "strategy_periods", {}).get(str(_month), []) if _month else []

        rows_raw = compare_battery_options(
            np.asarray(full, dtype=float),
            time_labels=list(times),
            date_labels=list(dates),
            province=model.province,
            month=_month,
            periods=_periods,
            billing=getattr(first, "billing", None),
        )
        if not rows_raw:
            raise ValueError("电池选型无结果")

        rows = []
        for r in rows_raw:
            rows.append([
                str(r.get("name", r.get("model", ""))),
                str(r.get("chemistry", "?")),
                str(r.get("cycle_life", "")),
                "%.0f" % float(r.get("cost_per_kwh", 0) or 0),
                str(r.get("safety", "?")),
                "%.0f" % float(r.get("annual_revenue", 0) or 0),
                "%.1f" % float(r.get("payback_years", 0) or 0),
            ])

        best = rows_raw[0]
        return {
            "title": "电池选型",
            "text": (
                "按回收期排序，最优：%s（%s，%s 次循环）\n"
                "回收期 %.1f 年，年收益 ¥%s，ROI %.1f%%"
                % (
                    best.get("name", ""),
                    best.get("chemistry", "?"),
                    best.get("cycle_life", ""),
                    float(best.get("payback_years", 0) or 0),
                    format(float(best.get("annual_revenue", 0) or 0), ",.0f"),
                    float(best.get("roi_est", 0) or 0),
                )
            ),
            "table": {
                "headers": ["型号", "化学", "循环寿命", "单价(元/kWh)",
                            "安全", "年收益(¥)", "回收期(年)"],
                "rows": rows,
            },
        }

    services.actions["battery"] = battery_action


def bind_device_compare(services):
    def device_compare(model, payload, progress, cancel):
        from pro_max.analysis.battery_catalog import BESS_CATALOG
        from pro_max.analysis.optimizer import StorageOptimizer

        work = model.work_data()
        if not work:
            raise ValueError("无可用负荷数据")

        first = work[next(iter(work))]
        _items = list(work.values())
        arr = np.concatenate(
            [np.asarray(item.load_array, dtype=float) for item in _items], axis=0
        )
        # 日期列表要与 arr 行对齐：竖拼了所有月，却只传首月 date_labels 会让 optimizer
        # 只采样/只统计首月（v0.6.1 修 PM-09）。
        _dates = []
        for _it in _items:
            _dates.extend(list(_it.date_labels))
        if len(_dates) != arr.shape[0]:
            _dates = list(first.date_labels)
        devices = [
            {"label": v["name"], "cost": v["cost_per_kwh"]}
            for v in BESS_CATALOG.values()
        ]

        opt = StorageOptimizer(arr, list(first.time_labels), _dates)
        results = opt.compare_devices(devices)

        # compare_devices 返回 {label: {best_npv, best_payback, best_profit, best_pv}}
        # （Ultra 旧展示直接 r.get('irr') 恒为 0；这里取 best_npv 那份作代表）
        picks = []
        for name, r in results.items():
            best = (r or {}).get("best_npv") or {}
            picks.append((name, best))
        ordered = sorted(
            picks, key=lambda kv: float(kv[1].get("irr", 0) or 0), reverse=True
        )

        lines = ["设备比选结果（按 IRR 排序）："]
        rows = []
        for name, r in ordered:
            lines.append(
                "%s: IRR=%.1f%% NPV=¥%s 回收期=%.1f年"
                % (
                    name,
                    float(r.get("irr", 0) or 0),
                    format(float(r.get("npv", 0) or 0), ",.0f"),
                    float(r.get("payback", 0) or 0),
                )
            )
            rows.append([
                str(name),
                "%.1f%%" % float(r.get("irr", 0) or 0),
                "%.0f" % float(r.get("npv", 0) or 0),
                "%.1f" % float(r.get("payback", 0) or 0),
            ])

        return {
            "title": "设备比选",
            "text": "\n".join(lines),
            "table": {
                "headers": ["设备", "IRR", "NPV(¥)", "回收期(年)"],
                "rows": rows,
            },
        }

    services.actions["deviceCompare"] = device_compare


def bind_pv_feedback(services):
    def pv_feedback(model, payload, progress, cancel):
        from pro_max.analysis.demand import _parse_time_min
        from pro_max.model.dialog_models import PVFeedbackModel

        work = model.work_dict()
        if not work:
            raise ValueError("无可用负荷数据")

        feedback = PVFeedbackModel(work, 1.0, _parse_time_min)

        lines = []
        rows = []
        for month in feedback.months:
            sheet = feedback.refresh(month)
            summary = str(sheet.get("summary") or "")
            if summary:
                lines.append("%s — %s" % (month, summary))
            for row in (sheet.get("rows") or [])[:31]:
                rows.append([
                    str(row.get("date", "")),
                    str(row.get("energy", "")),
                    str(row.get("power", "")),
                ])

        if not lines:
            return {
                "title": "光伏返送详情",
                "text": "当前负荷数据里没有负值（返送）记录。",
                "table": {"headers": ["日期", "返送电量(kWh)", "最大返送功率(kW)"], "rows": []},
            }

        return {
            "title": "光伏返送详情",
            "text": "\n".join(lines[:24]),
            "table": {
                "headers": ["日期", "返送电量(kWh)", "最大返送功率(kW)"],
                "rows": rows[:120],
            },
        }

    services.actions["pvFeedback"] = pv_feedback


def _read_pv_table(path):
    """读光伏数据文件 → (dates:list[str], values:np.ndarray[n, k])。"""
    import pandas as pd

    ext = os.path.splitext(path)[1].lower()
    df = pd.read_csv(path) if ext == ".csv" else pd.read_excel(path)

    if df.empty:
        raise ValueError("光伏数据文件为空")

    date_col = df.columns[0]
    dates = [str(v) for v in df[date_col].astype(str).tolist()]

    nums = df.select_dtypes(include=[np.number])
    if nums.empty:
        raise ValueError("光伏数据文件没有数值列")

    return dates, nums.to_numpy(dtype=float)


def _payload_path(payload) -> str:
    """payload.path 或 payload.url（QFileDialog 的 file:// URL）→ 本地路径。"""
    payload = payload or {}
    path = str(payload.get("path") or "").strip()
    if path:
        return path

    url = str(payload.get("url") or "").strip()
    if not url:
        return ""

    if url.startswith("file:"):
        from urllib.parse import unquote, urlparse

        p = urlparse(url).path
        if p.startswith("/") and len(p) > 2 and p[2] == ":":
            p = p[1:]
        return unquote(p)

    return url


def bind_import_pv(services):
    def import_pv(model, payload, progress, cancel):
        from pro_max.analysis.pv_month_match import auto_match_pv_months
        from pro_max.analysis.month_keys import year_month_key

        path = _payload_path(payload)
        if not path:
            return {
                "title": "导入光伏数据",
                "text": (
                    "请在「光伏数据文件」中对准 data 文件后再点：当前入口需要文件路径。\n"
                    "支持 .xlsx / .xls / .csv：首列为日期，数值列为各时刻光伏功率。"
                ),
            }

        if not os.path.isfile(path):
            raise ValueError("光伏数据文件不存在：%s" % path)

        dates, values = _read_pv_table(path)

        # P1-8：日期文本统一规范成 YYYY-MM（兼容 2025/01/01、2025-1-1、时间戳）。
        pv_keys = [year_month_key(d) for d in dates]
        pv_months = sorted(set(pv_keys))
        work = model.work_data()
        load_months = list(work.keys())

        match_map = auto_match_pv_months(load_months, pv_months)

        applied = 0
        profile = {}
        for load_month, pv_month in (match_map or {}).items():
            idx = [i for i, key in enumerate(pv_keys) if key == pv_month]
            if not idx:
                continue
            arr = values[idx]
            profile[load_month] = arr
            applied += 1

        if not profile:
            raise ValueError("光伏数据与负荷月份无法匹配")

        model.set_pv_profile(profile, {"source": path, "months": applied})
        model.recalculate()

        return {
            "title": "导入光伏数据",
            "text": "已导入光伏数据：匹配 %d 个月（来源：%s）" % (applied, os.path.basename(path)),
        }

    services.actions["importPv"] = import_pv


def apply_pv_match(model, dates, values, match_map):
    """G-13：PVMonthMatchDialog 确认的「负荷月→光伏月」映射 → set_pv_profile + 重算。

    返回应用到的月份数（0 表示拿不到匹配）。
    """
    from pro_max.analysis.month_keys import year_month_key

    pv_keys = [year_month_key(d) for d in dates]
    profile = {}
    for load_month, pv_month in (match_map or {}).items():
        target = year_month_key(pv_month)
        idx = [i for i, key in enumerate(pv_keys) if key == target]
        if idx:
            profile[load_month] = values[idx]
    if not profile:
        return 0

    model.set_pv_profile(profile, {"months": len(profile)})
    model.recalculate()
    return len(profile)


def bind_import_price(services):
    """导入市场化电价（Ultra `_on_import_price` → tariff.import_market_prices）。"""

    def import_price(model, payload, progress, cancel):
        from pro_max.analysis.tariff import import_market_prices

        path = _payload_path(payload)
        if not path:
            return {
                "title": "导入市场化电价",
                "text": "请通过「导入电价」文件对话框选择 .csv / .json 电价文件。",
            }

        if not os.path.isfile(path):
            raise ValueError("电价文件不存在：%s" % path)

        res = import_market_prices(path)

        if isinstance(res, dict) and res.get("error"):
            raise ValueError(str(res["error"]))

        parts = []
        if isinstance(res, dict):
            if res.get("province"):
                parts.append("省份 %s" % res["province"])
            if res.get("count") is not None:
                parts.append("%s 条" % res["count"])
            if res.get("format"):
                parts.append(str(res["format"]))

        return {
            "title": "导入市场化电价",
            "text": "已导入市场化电价%s" % (("（%s）" % "，".join(parts)) if parts else ""),
        }

    services.actions["importPrice"] = import_price
