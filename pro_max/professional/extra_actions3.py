# -*- coding: utf-8 -*-
"""G-05 续三：批 B —— optimization / milp / simulation / pareto 四个 action adapter。

- optimization  储能优化：StorageOptimizer.optimize（四目标：max NPV / 最快回本 / 最大利润 / 最高光伏）
- milp          MILP 精准规划：algorithms.milp（bridge_ultra_to_milp → solve_milp_capacity）
- simulation    负荷模拟：loadsim_model.simulate_from_params（按当前数据特征生成典型曲线并给统计）
- pareto        四目标对比：按「最小可行容量 / 满载利用率」两策略各算容量 → 25 年 NPV / 回收期 / 光利率

Ultra 原实现都在 ProfessionalWindow 的方法里（弹窗 + 计算混写）；这里只搬计算，弹窗交给 QML 的
run_action 结果窗（title / text / table）。
"""

from __future__ import annotations

import numpy as np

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
        discount = _PMS
        lifecycle = 25
        degradation = 0.02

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

                num_units = max(1, int(round(cap / unit_cap))) if unit_cap > 0 else 1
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
