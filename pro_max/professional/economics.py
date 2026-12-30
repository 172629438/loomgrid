# -*- coding: utf-8 -*-
"""`economic_summary(model, **overrides)` —— Ultra `ProfessionalWindow.calc_economic_summary` 的移植。

来源：Ultra v3.2.10 L17652–17864（全投资财务模型：NPV / IRR / 回收期 / 114 号文容量电价）。
口径全照原文：增值税*即征即退 6.5% 的 vat_effective、2.5% 年运维、25% 所得税、5% 残值、
年衰减、电池更换（循环寿命 / 日历寿命 15 年双约束）、逐年税后现金流、牛顿法 IRR（≤50 次）。
"""

from __future__ import annotations

import numpy as np

from pro_max.analysis.capacity_revenue import calc_capacity_revenue
from pro_max.analysis.data_quality import _analyze_demand_characteristics


def _rainflow_annual_cycles(spaces, cap, dod) -> float:
    """v3.2fix：rainflow 日深度序列 → 年等效循环（Ultra `calc_economic_summary` 同口径）。

    Ultra：对每日 min(充,放) 深度做 rainflow.extract_cycles →
    total_equiv = Σ count × min(range/(cap*dod), 1) → rf_annual = total_equiv × 365 / 天数。
    这里用仓库自带的 rainflow_count（四点栈）的 efc（双向吞吐 /(2×容量)）作 total_equiv。
    无数据 / 全平序列 → 返回 0.0。
    """
    daily_depths = []

    values = spaces.values() if isinstance(spaces, dict) else spaces

    for res in values:
        charge_segs = getattr(res, "charge", None) or []
        discharge_segs = getattr(res, "discharge", None) or []
        if not (charge_segs and discharge_segs):
            continue
        n_days = min(
            len(charge_segs[0]) if charge_segs else 0,
            len(discharge_segs[0]) if discharge_segs else 0,
        )
        for day in range(n_days):
            ch = sum(float(s[day]) for s in charge_segs if day < len(s))
            dh = sum(float(s[day]) for s in discharge_segs if day < len(s))
            daily_depths.append(min(ch, dh))

    if not daily_depths:
        return 0.0

    from algorithms.battery import rainflow_count

    rf = rainflow_count(
        np.asarray(daily_depths, dtype=float),
        capacity_ref=max(cap * dod, 1.0),
    )
    efc = float(rf.get("efc", 0.0) or 0.0)

    return efc * 365.0 / max(len(daily_depths), 1)


def _work_as_dict(model) -> dict:
    """model.work_data() 的 MonthData → Ultra 的 dict 形态（给 _analyze_demand_characteristics）。"""
    out = {}
    for key, item in model.work_data().items():
        out[str(key)] = {
            "load_array": item.load_array,
            "date_labels": list(item.date_labels),
            "time_labels": list(item.time_labels),
        }
    return out


def _net_demand_saving(model, monthly, demand_charge):
    """净需量法：储能充放电重构净负荷后算真实需量节省（Ultra `_calc_net_demand_saving`）。"""
    try:
        from pro_max.analysis.demand import load_array_to_series, calc_demand
    except Exception:
        return 0.0

    total = 0.0
    for key, data in monthly.items():
        arr = np.asarray(data["load_array"], dtype=float)
        if arr.ndim != 2 or arr.shape[0] == 0:
            continue
        res = model.spaces.get(key)
        if res is None or (not res.charge and not res.discharge):
            continue
        n_days, n_points = arr.shape
        net = arr.copy()
        for d in range(min(len(res.discharge), n_days)):
            seg = np.asarray(res.discharge[d])
            if seg.ndim == 1 and len(seg) == n_points:
                net[d] -= seg
        for d in range(min(len(res.charge), n_days)):
            seg = np.asarray(res.charge[d])
            if seg.ndim == 1 and len(seg) == n_points:
                net[d] += seg
        try:
            s0 = load_array_to_series(arr, data["time_labels"], data["date_labels"])
            s1 = load_array_to_series(np.maximum(net, 0), data["time_labels"], data["date_labels"])
            orig_max = float(calc_demand(s0).max_demand)
            net_max = float(calc_demand(s1).max_demand)
        except Exception:
            continue
        total += max(0.0, orig_max - net_max) * demand_charge
    return total


def _as_fraction(value, default: float) -> float:
    """把比例参数归一成 (0, 1]；>1 视为百分比；非法/<=0 回退 default。"""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return float(default)
    if not np.isfinite(number) or number <= 0:
        return float(default)
    if number > 1:
        number = number / 100.0
    return min(max(number, 1e-6), 1.0)


def _segment_direction(seg) -> str | None:
    """返回时段方向 'charge' / 'discharge'；无法识别返回 None。"""
    if not isinstance(seg, dict):
        return None
    raw_type = seg.get("type")
    text = str(getattr(raw_type, "value", raw_type)).strip().lower()
    if "discharge" in text or "放电" in text or "peak" in text:
        return "discharge"
    if (
        "charge" in text or "充电" in text
        or "valley" in text or "低谷" in text or "深谷" in text
    ):
        return "charge"
    return None


def _constrained_energy_totals(
    spaces,
    capacity: float,
    dod: float,
    rated_power: float,
    charge_eff: float,
    discharge_eff: float,
) -> tuple[float, float]:
    """场景容量/功率/效率约束下的数据覆盖期充放电量合计。

    生产 SpaceResult 的 charge/discharge 列表与 segments 同长（N4），
    反向段是补零占位数组；按 segments 方向取真实数组（对不上时退回全数组，
    补零数组不影响 nansum，只是没有逐段功率上限）。每个真实段数组与
    容量×DOD（充电侧除以 η_ch，放电侧乘 η_dis）及 额定功率×段时长 取小后求和。
    """
    usable = max(float(capacity), 0.0) * max(float(dod), 0.0)
    if usable <= 0 or rated_power is None or rated_power <= 0:
        return 0.0, 0.0

    charge_limit = usable / max(charge_eff, 1e-6)
    discharge_limit = usable * max(discharge_eff, 0.0)
    total_charge = 0.0
    total_discharge = 0.0

    for res in spaces.values():
        charge_arrays = list(getattr(res, "charge", None) or [])
        discharge_arrays = list(getattr(res, "discharge", None) or [])
        segments = getattr(res, "segments", None) or []
        aligned = len(segments) == len(charge_arrays) == len(discharge_arrays)

        if aligned:
            for index, seg in enumerate(segments):
                direction = _segment_direction(seg)
                if direction is None:
                    continue
                try:
                    start = float(seg.get("start", 0.0))
                    end = float(seg.get("end", 0.0))
                except (TypeError, ValueError):
                    start = end = 0.0
                duration = max(end - start, 0.0)
                if direction == "charge":
                    limit = charge_limit
                    if rated_power > 0 and duration > 0:
                        limit = min(limit, rated_power * duration)
                    values = np.asarray(charge_arrays[index], dtype=float)
                    total_charge += float(np.nansum(np.minimum(values, limit)))
                else:
                    limit = discharge_limit
                    if rated_power > 0 and duration > 0:
                        limit = min(limit, rated_power * duration)
                    values = np.asarray(discharge_arrays[index], dtype=float)
                    total_discharge += float(
                        np.nansum(np.minimum(values, limit))
                    )
        else:
            for arr in charge_arrays:
                values = np.asarray(arr, dtype=float)
                total_charge += float(np.nansum(np.minimum(values, charge_limit)))
            for arr in discharge_arrays:
                values = np.asarray(arr, dtype=float)
                total_discharge += float(
                    np.nansum(np.minimum(values, discharge_limit))
                )

    return total_charge, total_discharge


def economic_summary(model, **overrides) -> dict:
    """全投资财务模型（Ultra 同名口径）。overrides 最高优先级。

    P1-2 场景对比扩展：除价格/成本/年限外还接受 rated_power（kW）、
    capacity/config_capacity（kWh）、efficiency（单向，0~1 或百分比）、
    charge_efficiency / discharge_efficiency。只要给出这些参数之一，年充放电量
    就按 空间曲线 / 容量×DOD / 额定功率×时段时长 / 充放电效率 逐段取最小重算，
    使功率、容量、效率同时进入年收益、需量与投资；不传时保持原口径。
    """
    opts = model.options

    flow_override_keys = (
        "capacity", "config_capacity", "rated_power", "power",
        "efficiency", "charge_efficiency", "discharge_efficiency",
    )
    flow_constrained = any(key in overrides for key in flow_override_keys)

    peak_price, valley_price = model.price_params()
    peak_price = float(overrides.get("peak_price", peak_price))
    valley_price = float(overrides.get("valley_price", valley_price))
    flat_price = float(overrides.get("flat_price", 0.6))
    demand_charge = float(overrides.get("demand_charge", 30.0))
    system_cost_per_kwh = float(overrides.get("system_cost_per_kwh", opts.system_cost_per_kwh))
    annual_degradation = float(overrides.get("annual_degradation", opts.degradation))
    project_years = int(overrides.get("project_years", 10))
    discount_rate = float(overrides.get("discount_rate", 0.06))
    rated_cycle_life = float(overrides.get("rated_cycle_life", 6000))
    dod = _as_fraction(overrides.get("dod", (opts.dod or 90) / 100.0), 0.9)

    if "capacity" in overrides:
        cap = float(overrides["capacity"] or 0.0)
    elif "config_capacity" in overrides:
        cap = float(overrides["config_capacity"] or 0.0)
    else:
        cap = float(opts.config_capacity or 0.0)

    if "rated_power" in overrides:
        rated_power = float(overrides["rated_power"] or 0.0)
    elif "power" in overrides:
        rated_power = float(overrides["power"] or 0.0)
    else:
        try:
            rated_power = float(model.rated_power or 100.0)
        except Exception:
            rated_power = float(opts.rated_power or 100.0)

    services = getattr(model, "services", None)
    base_charge_eff = _as_fraction(getattr(services, "charge_efficiency", 0.93), 0.93)
    base_discharge_eff = _as_fraction(getattr(services, "discharge_efficiency", 0.93), 0.93)
    charge_eff = _as_fraction(overrides.get("charge_efficiency", base_charge_eff), base_charge_eff)
    discharge_eff = _as_fraction(
        overrides.get("discharge_efficiency", base_discharge_eff), base_discharge_eff
    )
    if "efficiency" in overrides:
        shared_eff = _as_fraction(overrides["efficiency"], base_charge_eff)
        charge_eff = shared_eff
        discharge_eff = shared_eff

    # ---- 总量（模型 spaces：逐段数组，nansum） ----
    total_charge_kwh = 0.0
    total_discharge_kwh = 0.0
    _n_days = 0
    for res in model.spaces.values():
        for seg in res.charge:
            total_charge_kwh += float(np.nansum(seg))
        for seg in res.discharge:
            total_discharge_kwh += float(np.nansum(seg))
        try:
            _n_days += int(res.days)
        except Exception:
            pass
    _n_days = max(_n_days, 1)
    _year_scale = 365.0 / _n_days   # 数据覆盖 N 天 → 年化用 365/N（gpt-6.3-astra 评审选 C）

    if flow_constrained:
        total_charge_kwh, total_discharge_kwh = _constrained_energy_totals(
            model.spaces, cap, dod, rated_power, charge_eff, discharge_eff,
        )

    # ---- 峰谷套利 ----
    if opts.mode == "B":
        annual_arbitrage = total_discharge_kwh * peak_price * _year_scale
    elif opts.mode == "C":
        annual_arbitrage = (total_discharge_kwh * peak_price - total_charge_kwh * flat_price) * _year_scale
    else:
        annual_arbitrage = (total_discharge_kwh * peak_price - total_charge_kwh * valley_price) * _year_scale

    monthly = _work_as_dict(model)
    demand = _analyze_demand_characteristics(monthly) if monthly else {}
    reducible_kw = demand.get("reducible", 0)

    effective_kw = min(reducible_kw, rated_power)

    monthly_demand_saving = 0.0
    for _key, data in monthly.items():
        arr = np.asarray(data["load_array"])
        if arr.ndim != 2 or arr.shape[0] == 0:
            continue
        month_peak = float(max(
            (np.nanmax(arr[d]) for d in range(arr.shape[0]) if not np.all(np.isnan(arr[d]))),
            default=0.0,
        ))
        monthly_demand_saving += min(reducible_kw, rated_power, month_peak) * demand_charge

    demand_saving = (
        monthly_demand_saving if monthly_demand_saving > 0
        else effective_kw * demand_charge * 12.0
    )

    if getattr(opts, "net_demand", False):
        net_saving = _net_demand_saving(model, monthly, demand_charge)
        if net_saving > 0:
            demand_saving = net_saving

    discharge_hours = cap / max(rated_power, 1.0) if rated_power > 0 else 2.0
    cap_rev = calc_capacity_revenue(
        rated_power,
        discharge_hours,
        province=model.province or None,
        storage_type=getattr(opts, "storage_type", "user_side"),
    )
    capacity_revenue = cap_rev["annual_revenue"]

    vat_effective = 0.065
    om_rate = 0.025
    income_tax_rate = 0.25

    full_annual_benefit = annual_arbitrage * (1 - vat_effective) + demand_saving + capacity_revenue
    annual_om = cap * system_cost_per_kwh * om_rate
    annual_depreciation = cap * system_cost_per_kwh / max(project_years, 1)
    salvage_value = cap * system_cost_per_kwh * 0.05

    CALENDAR_LIFE_MAX = 15
    daily_cycles = (
        min(total_charge_kwh, total_discharge_kwh) / (cap * dod * _n_days)
        if cap > 0 and dod > 0 else 1
    )
    annual_cycles = daily_cycles * 365

    # v3.2fix：rainflow 电池循环计数 —— 比总量÷容量更精确（Ultra 同口径）
    try:
        rf_annual = _rainflow_annual_cycles(model.spaces, cap, dod)
        if rf_annual > 0:
            annual_cycles = max(annual_cycles, rf_annual)
    except Exception:
        pass

    cycle_life_years = rated_cycle_life / max(annual_cycles, 0.01)
    battery_life_years = min(cycle_life_years, CALENDAR_LIFE_MAX)
    replacement_year = int(battery_life_years) if battery_life_years < project_years else -1

    # ---- 逐年税后现金流 ----
    cashflows = [-cap * system_cost_per_kwh]
    for y in range(1, project_years + 1):
        effective_cap = cap * max(0.0, 1.0 - annual_degradation * y)
        ratio = effective_cap / max(cap, 1.0)
        pre_tax_cf = full_annual_benefit * ratio - annual_om
        taxable = max(0.0, pre_tax_cf - annual_depreciation)
        tax = taxable * income_tax_rate
        cf = pre_tax_cf - tax
        if replacement_year > 0 and y == replacement_year:
            cf -= cap * system_cost_per_kwh * 0.4
        if y == project_years:
            cf += salvage_value
        cashflows.append(cf)

    npv = sum(cf / ((1 + discount_rate) ** i) for i, cf in enumerate(cashflows))

    def _npv_at_rate(r):
        if r <= -0.99:
            return float("-inf") if cashflows[0] < 0 else float("inf")
        return sum(cf / ((1 + r) ** i) for i, cf in enumerate(cashflows))

    irr = discount_rate
    irr_converged = False
    for _ in range(50):
        npv_val = _npv_at_rate(irr)
        deriv = sum(
            -i * cf / ((1 + irr) ** (i + 1))
            for i, cf in enumerate(cashflows) if i > 0
        )
        if abs(deriv) < 1e-12 or np.isnan(deriv) or np.isinf(deriv):
            break
        irr_new = irr - npv_val / deriv
        if np.isnan(irr_new) or np.isinf(irr_new):
            break
        if abs(irr_new - irr) < 1e-6:
            irr = irr_new
            irr_converged = True
            break
        irr = irr_new

    irr = min(max(irr, -1.0), 1.0) if not np.isnan(irr) else 0.0
    irr_risk = (abs(irr) < 1e-10 or not irr_converged or irr < 0)

    cum = 0.0
    payback = float("inf")
    for i, cf in enumerate(cashflows[1:], 1):
        cum += cf
        if cum >= -cashflows[0]:
            payback = i - 1 + (-cashflows[0] - (cum - cf)) / cf if cf > 0 else i
            break

    system_cost = cap * system_cost_per_kwh

    return {
        "annual_charge_kwh": round(total_charge_kwh, 1),
        "annual_discharge_kwh": round(total_discharge_kwh, 1),
        "annual_arbitrage": round(annual_arbitrage, 0),
        "demand_saving": round(demand_saving, 0),
        "capacity_revenue": round(capacity_revenue, 0),
        "capacity_ratio": cap_rev["ratio"],
        "annual_benefit": round(full_annual_benefit, 0),
        "system_cost": round(system_cost, 0),
        "payback_years": round(payback, 2) if payback != float("inf") else float("inf"),
        "npv": round(npv, 0),
        "irr": round(irr * 100, 2),
        "irr_risk": irr_risk,
        "price_spread": round(peak_price - valley_price, 2),
        "spread_warning": (peak_price - valley_price) < 0.30,
        "annual_om": round(annual_om, 0),
        "effective_tax_rate": round(income_tax_rate * 100, 1),
        "reducible_kw": round(reducible_kw, 1),
        "annual_cycles": round(annual_cycles, 0),
        "battery_life_years": round(battery_life_years, 1),
        "replacement_year": replacement_year,
        "rated_power_kw": round(rated_power, 2),
        "capacity_kwh": round(cap, 2),
        "charge_efficiency": round(charge_eff, 4),
        "discharge_efficiency": round(discharge_eff, 4),
    }
