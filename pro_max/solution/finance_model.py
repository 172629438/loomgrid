# -*- coding: utf-8 -*-
"""一键方案 · 财务层：假设参数、现金流、NPV / IRR / 动态回收期 / LCOS。

口径（税前、不含融资）：
  第 0 年：-EPC；第 i 年：循环收益（year1×保持率[i]）+ 需量节省 − 运维（EPC×om_rate）。
  保持率：省模型给的 10 年 fade；年限 > 10 时第 10 年之后按 fade[-1] 持平（保守，未计电池更换）。
  折现率：discount_rate（默认 6%）。残值：residual_rate × EPC（默认 0）。
  LCOS = (EPC + Σ 运维折现) / Σ 放电量折现（放电量按保持率同比例衰减）。
所有函数纯 Python、无 Qt 依赖；结果四舍五入后可直接 JSON 序列化。
"""
from __future__ import annotations

import copy
import math
from typing import Any

from .contracts import Candidate, RevenueModel

__all__ = [
    "DEFAULT_PARAMS", "normalize_params", "apply_model_overrides",
    "annual_discharge_kwh", "financial_summary",
]

DEFAULT_PARAMS: dict[str, Any] = {
    "discount_rate": 0.06,   # 折现率
    "om_rate": 0.01,         # 年运维费 = EPC × om_rate
    "years": 10,             # 计算年限 5..20
    "residual_rate": 0.0,    # 期末残值 = EPC × residual_rate
    "price_scale": 1.0,      # 电价水平系数（四档电价同乘）
    "epc_per_wh": None,      # None = 用省模型值；否则覆盖（元/Wh）
    "dod": None,             # None = 用省模型值
    "efficiency": None,      # None = 用省模型值（同时覆盖充、放效率）
    "run_days": None,        # None = 用省模型值
    "demand_fee": None,      # None = 用省模型值（元/kW·月）
    # 商务模式假设（2.9 商务对比）：可在「假设与接入条件」里改，随 params 走
    "emc_share_owner": 0.15,   # EMC：业主分成（占毛收益）
    "lease_down_rate": 0.15,   # 融资租赁：首付占 EPC
    "lease_rate": 0.09,        # 融资租赁：年租金占 EPC
    "lease_years": 8,          # 融资租赁：租期（年）
}

_OPTIONAL_LIMITS = {
    "epc_per_wh": (0.1, 5.0),
    "dod": (0.5, 1.0),
    "efficiency": (0.5, 1.0),
    "run_days": (100.0, 365.0),
    "demand_fee": (0.0, 100.0),
}


def _clamp(value: Any, default: float | None, lo: float, hi: float) -> float | None:
    if value is None or value == "":
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(number):
        return default
    return max(lo, min(hi, number))


def normalize_params(params: Any = None) -> dict[str, Any]:
    """把界面/调用方传来的假设收敛到合法范围；None/空串按「用省模型默认」处理。"""
    src = params if isinstance(params, dict) else {}
    out: dict[str, Any] = dict(DEFAULT_PARAMS)
    out["discount_rate"] = _clamp(src.get("discount_rate", DEFAULT_PARAMS["discount_rate"]), 0.06, 0.0, 0.5)
    out["om_rate"] = _clamp(src.get("om_rate", DEFAULT_PARAMS["om_rate"]), 0.01, 0.0, 0.2)
    out["residual_rate"] = _clamp(src.get("residual_rate", DEFAULT_PARAMS["residual_rate"]), 0.0, 0.0, 0.5)
    out["price_scale"] = _clamp(src.get("price_scale", DEFAULT_PARAMS["price_scale"]), 1.0, 0.2, 2.0)
    out["emc_share_owner"] = _clamp(src.get("emc_share_owner", DEFAULT_PARAMS["emc_share_owner"]), 0.15, 0.0, 0.9)
    out["lease_down_rate"] = _clamp(src.get("lease_down_rate", DEFAULT_PARAMS["lease_down_rate"]), 0.15, 0.0, 0.9)
    out["lease_rate"] = _clamp(src.get("lease_rate", DEFAULT_PARAMS["lease_rate"]), 0.09, 0.0, 0.5)
    lease_years = _clamp(src.get("lease_years", DEFAULT_PARAMS["lease_years"]), 8.0, 1.0, 15.0)
    out["lease_years"] = int(round(lease_years or 8))
    years = _clamp(src.get("years", DEFAULT_PARAMS["years"]), 10.0, 5.0, 20.0)
    out["years"] = int(round(years or 10))
    for key, (lo, hi) in _OPTIONAL_LIMITS.items():
        out[key] = _clamp(src.get(key), None, lo, hi)
    return out


def apply_model_overrides(models: list[RevenueModel], params: dict[str, Any] | None) -> list[RevenueModel]:
    """按假设参数生成省模型副本（不修改入参）：EPC / DOD / 效率 / 运行天数 / 需量电价 / 电价系数。"""
    p = normalize_params(params)
    scale = float(p.get("price_scale") or 1.0)
    result: list[RevenueModel] = []
    for m in models:
        c = copy.deepcopy(m)
        if p.get("epc_per_wh") is not None:
            c.epc_per_wh = float(p["epc_per_wh"])
        if p.get("dod") is not None:
            c.dod = float(p["dod"])
        if p.get("efficiency") is not None:
            c.charge_eff = float(p["efficiency"])
            c.discharge_eff = float(p["efficiency"])
        if p.get("run_days") is not None:
            c.run_days = float(p["run_days"])
        if p.get("demand_fee") is not None:
            c.demand_fee = float(p["demand_fee"])
        if abs(scale - 1.0) > 1e-12:
            c.price_sharp *= scale
            c.price_peak *= scale
            c.price_flat *= scale
            c.price_valley *= scale
            c.price_pv *= scale
        result.append(c)
    return result


def annual_discharge_kwh(model: RevenueModel, kwh: float) -> float:
    """首年放电量（kWh，交付到负载侧）：按省模型循环次数 × DOD × 效率。"""
    def _daily(summer: bool) -> float:
        energy = 0.0
        for rule in model.cycles:
            n = rule.summer if summer else rule.normal
            if n:
                energy += kwh * model.discharge_eff * n
        return energy
    days = float(model.run_days)
    sdays = float(model.summer_days)
    return (_daily(False) * max(0.0, days - sdays) + _daily(True) * sdays) * float(model.dod)


def _fade_for(model: RevenueModel, years: int) -> list[float]:
    base = [float(x) for x in (model.fade or []) if x is not None]
    if not base:
        base = [0.95, 0.9, 0.865, 0.835, 0.81, 0.79, 0.77, 0.75, 0.73, 0.71]
    if len(base) >= years:
        return base[:years]
    return base + [base[-1]] * (years - len(base))


def _irr(cashflows: list[float]) -> float | None:
    """二分法求 IRR（IRR 即让 NPV=0 的折现率）；无符号变化返回 None。"""
    if not cashflows or cashflows[0] >= 0:
        return None

    def npv(rate: float) -> float:
        total = 0.0
        for i, cf in enumerate(cashflows):
            total += cf / ((1.0 + rate) ** i)
        return total

    lo, hi = -0.95, 5.0
    f_lo, f_hi = npv(lo), npv(hi)
    if not (math.isfinite(f_lo) and math.isfinite(f_hi)) or f_lo * f_hi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2.0
        f_mid = npv(mid)
        if abs(f_mid) < 1e-9 or hi - lo < 1e-12:
            break
        if f_lo * f_mid <= 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2.0


def _payback_from(nets: list[float], capex: float) -> float | None:
    """累计净现金流首次 ≥ EPC 的年份（线性插值）；未回本 None。"""
    prev = 0.0
    for i, net in enumerate(nets, 1):
        if prev + net >= capex:
            if net <= 0:
                return float(i)
            return round((i - 1) + (capex - prev) / net, 2)
        prev += net
    return None


def financial_summary(chosen: Candidate, model: RevenueModel,
                      params: dict[str, Any] | None = None) -> dict[str, Any]:
    """按所选候选 + 省模型 + 假设参数，输出现金流与财务指标。"""
    p = normalize_params(params)
    years = int(p["years"])
    r = float(p["discount_rate"])
    capex = float(chosen.epc)
    fade = _fade_for(model, years)
    cycle1 = float(chosen.year1)
    ds = float(chosen.demand_saving)
    om = capex * float(p["om_rate"])
    residual = capex * float(p["residual_rate"])

    nets: list[float] = []
    cum: list[float] = []
    disc_cum: list[float] = []
    acc = 0.0
    dacc = -capex
    for i in range(1, years + 1):
        net = cycle1 * fade[i - 1] + ds - om
        if i == years:
            net += residual
        nets.append(round(net, 2))
        acc += net
        cum.append(round(acc, 2))
        dacc += net / ((1.0 + r) ** i)
        disc_cum.append(round(dacc, 2))

    cashflow = [round(-capex, 2)] + nets
    npv = sum(cf / ((1.0 + r) ** i) for i, cf in enumerate(cashflow))
    irr = _irr(cashflow)
    payback = _payback_from(nets, capex)
    # 动态回收期：折现累计首次转正的年份（-capex 计入第 0 年）
    dynamic = None
    prev = -capex
    for i, net in enumerate(nets, 1):
        cur = prev + net / ((1.0 + r) ** i)
        if cur >= 0:
            step = cur - prev
            dynamic = round((i - 1) + (-prev) / step, 2) if step > 0 else float(i)
            break
        prev = cur

    energy1 = annual_discharge_kwh(model, float(chosen.kwh))
    pv_energy = sum(energy1 * fade[i - 1] / ((1.0 + r) ** i) for i in range(1, years + 1))
    pv_om = sum(om / ((1.0 + r) ** i) for i in range(1, years + 1))
    lcos = (capex + pv_om) / pv_energy if pv_energy > 0 else None
    total_net = sum(nets)

    return {
        "params": p,
        "years": years,
        "discount_rate": r,
        "capex": round(capex, 2),
        "om_annual": round(om, 2),
        "residual": round(residual, 2),
        "fade": fade,
        "cashflow": cashflow,
        "yearly": nets,
        "cumulative": cum,
        "discounted_cumulative": disc_cum,
        "npv": round(npv, 2),
        "irr": round(irr * 100.0, 2) if irr is not None else None,
        "payback": payback,
        "dynamic_payback": dynamic,
        "lcos": round(lcos, 4) if lcos is not None and math.isfinite(lcos) else None,
        "discharge_kwh_year1": round(energy1, 1),
        "total_net": round(total_net, 2),
        "roi": round(total_net / capex, 4) if capex > 0 else None,
    }
