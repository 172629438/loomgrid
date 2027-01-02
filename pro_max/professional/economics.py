# -*- coding: utf-8 -*-
"""`economic_summary(model, **overrides)` —— Ultra `ProfessionalWindow.calc_economic_summary` 的移植。

来源：Ultra v3.2.10 L17652–17864（全投资财务模型：NPV / IRR / 回收期 / 114 号文容量电价）。
口径全照原文：增值税*即征即退 6.5% 的 vat_effective、2.5% 年运维、25% 所得税、5% 残值、
年衰减、电池更换（循环寿命 / 日历寿命 15 年双约束）、逐年税后现金流、牛顿法 IRR（≤50 次）。
"""

from __future__ import annotations

import math

import numpy as np

from core.advanced_params import get_param
from pro_max.analysis.capacity_revenue import calc_capacity_revenue
from pro_max.analysis.data_quality import _analyze_demand_characteristics


def _rainflow_annual_cycles(spaces, cap, dod) -> float:
    """日深度 → 年等效满循环数（EFC）。

    v3.2.31fix: 原把逐日 min(充,放) 深度序列交给 rainflow_count 的 efc
    （Σ|Δdepth|/(2·cap·dod)）——它量的是「日间深度的波动」，恒定每日一充一放
    直接得 0（365 次/年 → 0）。EFC 的语义是「等效满循环数」：
        日 EFC = min(充_day, 放_day) / (cap·dod)；年 = Σ日 EFC × 365 / 天数。
    无数据 → 0.0。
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

    depths = np.asarray(daily_depths, dtype=float)
    cap_ref = max(cap * dod, 1.0)
    efc_total = float(np.nansum(depths) / cap_ref)
    return efc_total * 365.0 / max(len(daily_depths), 1)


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
    """净需量法：用逐点充放曲线重构净负荷后算真实需量节省（Ultra `_calc_net_demand_saving`）。

    v3.2.31fix: SpaceResult.charge/discharge 是「每段一条、长度=n_days」的日能量数组，
    不是逐点功率曲线。旧实现按 len(seg)==n_points 判断，生产形状下永远不成立 →
    net==arr → net_saving 恒 0 → 开关静默失效（结果与未勾选相同）。
    现改用 core.spaces.space_curves_for_day 按日还原逐点曲线（与专业预览同源）。
    """
    try:
        from pro_max.analysis.demand import load_array_to_series, calc_demand
        from core.spaces import space_curves_for_day
        from core.timegrid import _normalize_time_column_name, _parse_min
    except Exception:
        return 0.0

    opts = getattr(model, "options", None)
    mode = str(getattr(opts, "mode", "A") or "A")
    ignore_negative = bool(getattr(opts, "ignore_negative", False))
    try:
        rated = float(opts.rated_power) if mode in ("B", "C") else None
    except Exception:
        rated = None

    work = {}
    try:
        work = model.work_data()
    except Exception:
        work = {}
    first_billing = next(
        (it.billing for it in work.values() if getattr(it, "billing", None) and it.billing.get("value")),
        None,
    ) if isinstance(work, dict) else None

    total = 0.0
    for key, data in monthly.items():
        arr = np.asarray(data["load_array"], dtype=float)
        if arr.ndim != 2 or arr.shape[0] == 0:
            continue
        res = model.spaces.get(key)
        if res is None:
            continue
        segments = getattr(res, "segments", None) or []
        if not segments:
            continue
        labels = list(data.get("time_labels") or [])
        if len(labels) != arr.shape[1]:
            continue
        hours = np.asarray(
            [_parse_min(_normalize_time_column_name(str(t))) / 60.0 for t in labels],
            dtype=float,
        )
        if not np.isfinite(hours).all():
            continue
        item = work.get(key) if isinstance(work, dict) else None
        mult = getattr(item, "multiplier", None)
        if mult is None:
            mult = getattr(model, "global_multiplier", 1.0)
        try:
            mult = float(mult)
        except (TypeError, ValueError):
            mult = 1.0
        billing = None
        if item is not None and getattr(item, "billing", None) and item.billing.get("value"):
            billing = item.billing
        elif first_billing:
            billing = first_billing
        if mode == "C" and not getattr(opts, "need_capacity", False):
            billing = None
        cap = None
        if isinstance(billing, dict):
            try:
                cap = float(billing.get("value") or 0.0) or None
            except (TypeError, ValueError):
                cap = None
        net = arr.copy()
        try:
            for d in range(arr.shape[0]):
                ch, dis, _pv = space_curves_for_day(
                    arr[d] * mult,
                    hours,
                    segments,
                    mode=mode,
                    cap=cap,
                    rated_power=rated,
                    ignore_negative=ignore_negative,
                )
                net[d] = arr[d] + ch - dis
        except Exception:
            continue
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
    # v3.2.31fix: 需量电价默认取省级电价库（原写死 30；福建 25 / 广东 32 / 上海 33）。
    _demand_default = 30.0
    try:
        from pro_max.analysis.tariff import get_tariff_demand_price
        _demand_default = float(get_tariff_demand_price(getattr(model, "province", "") or "", 30.0))
    except Exception:
        _demand_default = 30.0
    demand_charge = float(overrides.get("demand_charge", _demand_default))
    system_cost_per_kwh = float(overrides.get("system_cost_per_kwh", opts.system_cost_per_kwh))
    annual_degradation = float(overrides.get("annual_degradation", opts.degradation))
    project_years = int(overrides.get("project_years", 10))
    discount_rate = float(overrides.get("discount_rate", 0.06))
    rated_cycle_life = float(overrides.get("rated_cycle_life", get_param("ECON_RATED_CYCLE_LIFE")))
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
    from core.advanced_params import one_way_from_system as _ow
    _one_way = _ow(0.93)   # v3.2.31fix: 系统效率 93% → 单边（口径：rte=sqrt / oneway=0.93）
    base_charge_eff = _as_fraction(getattr(services, "charge_efficiency", _one_way), _one_way)
    base_discharge_eff = _as_fraction(getattr(services, "discharge_efficiency", _one_way), _one_way)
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
    _n_months = 0
    for _key, data in monthly.items():
        arr = np.asarray(data["load_array"])
        if arr.ndim != 2 or arr.shape[0] == 0:
            continue
        month_peak = float(max(
            (np.nanmax(arr[d]) for d in range(arr.shape[0]) if not np.all(np.isnan(arr[d]))),
            default=0.0,
        ))
        monthly_demand_saving += min(reducible_kw, rated_power, month_peak) * demand_charge
        _n_months += 1

    # v3.2.31fix: 需量节省按月合计后年化（×12/月数）——原只有套利年化，需量停在覆盖期原值，
    # 部分年数据时同一「年收益」里混两套时间尺度（30 天/1 月：3000 → 36000）。
    if monthly_demand_saving > 0 and _n_months > 0:
        demand_saving = monthly_demand_saving * 12.0 / _n_months
    else:
        demand_saving = effective_kw * demand_charge * 12.0

    if getattr(opts, "net_demand", False):
        net_saving = _net_demand_saving(model, monthly, demand_charge)
        if net_saving > 0:
            demand_saving = net_saving * 12.0 / max(_n_months, 1)

    discharge_hours = cap / max(rated_power, 1.0) if rated_power > 0 else 2.0
    cap_rev = calc_capacity_revenue(
        rated_power,
        discharge_hours,
        province=model.province or None,
        storage_type=getattr(opts, "storage_type", "user_side"),
    )
    capacity_revenue = cap_rev["annual_revenue"]

    # v3.2.31fix: 这几项原写死；开除高级模式后在「高级模式参数」里可自定义。
    vat_effective = float(get_param("ECON_VAT_RATE"))
    om_rate = float(get_param("ECON_OM_RATE"))
    income_tax_rate = float(get_param("ECON_INCOME_TAX_RATE"))

    full_annual_benefit = annual_arbitrage * (1 - vat_effective) + demand_saving + capacity_revenue
    annual_om = cap * system_cost_per_kwh * om_rate
    annual_depreciation = cap * system_cost_per_kwh / max(project_years, 1)
    salvage_value = cap * system_cost_per_kwh * float(get_param("ECON_SALVAGE_RATE"))

    CALENDAR_LIFE_MAX = int(get_param("ECON_CALENDAR_LIFE_MAX"))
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
    # v3.2.31fix: battery_life_years < 1 时 int() 得 0，0 不满足 replacement_year>0 → 永不更换。
    replacement_year = (
        max(1, int(math.ceil(battery_life_years)))
        if battery_life_years < project_years else -1
    )

    # ---- 逐年税后现金流 ----
    # v3.2.31fix: 衰减口径与 finance.calc_npv / optimizer 统一为几何 (1−d)^(y−1)
    # （原线性 1−d·y 且第 1 年就衰减）；且只折减随电池吞吐变化的套利，
    # 需量节省与容量收益不随电池容量衰减。
    arbitrage_after_vat = annual_arbitrage * (1 - vat_effective)
    non_deg_benefit = demand_saving + capacity_revenue
    cashflows = [-cap * system_cost_per_kwh]
    for y in range(1, project_years + 1):
        ratio = max(0.0, 1.0 - annual_degradation) ** (y - 1)
        pre_tax_cf = arbitrage_after_vat * ratio + non_deg_benefit - annual_om
        taxable = max(0.0, pre_tax_cf - annual_depreciation)
        tax = taxable * income_tax_rate
        cf = pre_tax_cf - tax
        if replacement_year > 0 and y == replacement_year:
            cf -= cap * system_cost_per_kwh * float(get_param("ECON_REPLACEMENT_COST_RATIO"))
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

    irr_raw = irr
    irr = min(max(irr, -1.0), 1.0) if not np.isnan(irr) else 0.0
    # v3.2.31fix: 原始 IRR 超出 ±100% 被夹断时要标风险（原 irr_risk=False，100% 当成真值）。
    irr_clipped = bool((not np.isnan(irr_raw)) and (irr_raw < -1.0 or irr_raw > 1.0))
    irr_risk = (abs(irr) < 1e-10 or not irr_converged or irr < 0 or irr_clipped)

    cum = 0.0
    payback = float("inf")
    for i, cf in enumerate(cashflows[1:], 1):
        cum += cf
        if cum >= -cashflows[0]:
            payback = i - 1 + (-cashflows[0] - (cum - cf)) / cf if cf > 0 else i
            break

    system_cost = cap * system_cost_per_kwh

    return {
        # v3.2.31fix: 字段名是 annual_*，值要年化（原为覆盖期总量，30 天时少报 12 倍）。
        "annual_charge_kwh": round(total_charge_kwh * _year_scale, 1),
        "annual_discharge_kwh": round(total_discharge_kwh * _year_scale, 1),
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
        "irr_clipped": irr_clipped,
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
