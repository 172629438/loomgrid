# -*- coding: utf-8 -*-
"""储能收益模型：按省 xlsx 的公式（参数化）算 10 年收益与回本期。

复刻自《储能收益测算-福建.xlsx》：
  日充电成本 = Σ 充电价 × 容量 / 充电效率 × 次数
  日放电收入 = Σ 放电价 × 容量 × 放电效率 × 次数
  年收益     = (普通日收益 × (年运行天数-7-9月天数) + 7-9月日收益 × 7-9月天数) × DOD
  第 i 年    = 首年 × 保持率[i] + 需量电费节省
  EPC        = EPC 单价(元/Wh) × 容量(kWh) × 1000
"""
from __future__ import annotations

from .contracts import Candidate, RevenueModel

UNIT_KW = 125.0  # 单柜额定功率 kW（Hi-MO One L261-125K）


def daily_cycle_profit(model: RevenueModel, kwh: float, summer: bool = False) -> float:
    """一天的循环收益（放电收入 − 充电成本）。"""
    income = 0.0
    cost = 0.0
    for rule in model.cycles:
        n = rule.summer if summer else rule.normal
        if not n:
            continue
        dis_price = (rule.discharge_value if getattr(rule, "discharge_value", None) is not None
                     else model.price_of(rule.discharge_price))
        ch_price = (rule.charge_value if getattr(rule, "charge_value", None) is not None
                    else model.price_of(rule.charge_price))
        if dis_price is None or ch_price is None:
            continue
        income += dis_price * kwh * model.discharge_eff * n
        cost += ch_price * kwh / model.charge_eff * n
    return income - cost


def annual_cycle_profit(model: RevenueModel, kwh: float) -> float:
    normal = daily_cycle_profit(model, kwh, summer=False)
    summer = daily_cycle_profit(model, kwh, summer=True)
    days = model.run_days
    sdays = model.summer_days
    return (normal * max(0.0, days - sdays) + summer * sdays) * model.dod


def payback_year(cumulative: list[float], epc: float) -> float:
    """累计收益首次 ≥ EPC 的年份（线性插值，年为单位）。未回本返回 99.0。"""
    if not cumulative:
        return 99.0
    prev = 0.0
    for i, cum in enumerate(cumulative, start=1):
        if cum >= epc:
            if cum == prev:
                return float(i)
            return (i - 1) + (epc - prev) / (cum - prev)
        prev = cum
    return 99.0


def calc_candidate(model: RevenueModel, units: int, *, demand_saving: float | None = None,
                   kwh_override: float | None = None, params: dict | None = None) -> Candidate:
    """按省模型 + 柜数计算 [years] 年收益。

    v3.2.31fix: 与 finance_model.financial_summary 同一现金流口径（逐年净额 = year1×fade +
    需量节省 − 运维(EPC×om_rate)，末年加残值；年限/om_rate/残值率取 params）。原实现不含 O&M、
    固定 10 年、无残值 → 选型排序/结论回本期与财务表两个数。"""
    from .finance_model import _fade_for, _payback_from, normalize_params

    units = max(1, int(units))
    kwh = float(kwh_override) if kwh_override else model.kwh_per_unit * units
    year1 = annual_cycle_profit(model, kwh) * (1.0 - model.owner_share)
    if demand_saving is None:
        demand_saving = model.demand_saving
    p = normalize_params(params)
    years = int(p["years"])
    fade = _fade_for(model, years)
    epc = model.epc_per_wh * kwh * 1000.0
    om = epc * float(p["om_rate"])
    residual = epc * float(p["residual_rate"])
    yearly: list[float] = []
    cumulative: list[float] = []
    acc = 0.0
    for i in range(years):
        y = year1 * fade[i] + float(demand_saving) - om
        if i == years - 1:
            y += residual
        yearly.append(round(y, 2))
        acc += y
        cumulative.append(round(acc, 2))
    pb = _payback_from(yearly, epc)
    payback = 99.0 if pb is None else round(float(pb), 2)
    return Candidate(
        units=units, kw=units * UNIT_KW, kwh=round(kwh, 1), epc=round(epc, 2),
        model_name=model.name, year1=round(year1, 2), total10y=round(sum(yearly), 2),
        payback=payback, feasible=True, yearly=yearly, cumulative=cumulative,
        demand_saving=float(demand_saving),
    )


def candidate_for_units(models: list[RevenueModel], units: int, **kw) -> list[Candidate]:
    """对每个省模型（2.5充放 / 1.5充放）各算一个候选。"""
    return [calc_candidate(m, units, **kw) for m in models]
