"""结算兼容出口；优先使用上一单 settlement 中的实现。"""

from __future__ import annotations

from dataclasses import dataclass

from . import settlement as _settlement


@dataclass
class _SettlementPeriod:
    period: str
    energy_cost_without_bess: float
    energy_cost_with_bess: float
    demand_without_bess: float
    demand_with_bess: float
    demand_saving: float
    energy_saving: float
    total_saving: float
    bess_cycles: float


SettlementPeriod = getattr(
    _settlement, "SettlementPeriod", _SettlementPeriod
)


@dataclass
class _AnnualSettlement:
    year: int
    monthly_settlements: list[SettlementPeriod]  # type: ignore[valid-type]
    total_energy_saving: float
    total_demand_saving: float
    total_saving: float
    total_cycles: float
    avg_monthly_demand_reduction_kw: float


AnnualSettlement = getattr(
    _settlement, "AnnualSettlement", _AnnualSettlement
)


def _calc_demand_saving(
    demand_before: float,
    demand_after: float,
    demand_price: float,
) -> float:
    return (demand_before - demand_after) * demand_price


def _calc_energy_saving(
    energy_cost_before: float,
    energy_cost_after: float,
) -> float:
    return energy_cost_before - energy_cost_after


calc_demand_saving = getattr(
    _settlement, "calc_demand_saving", _calc_demand_saving
)

calc_energy_saving = getattr(
    _settlement, "calc_energy_saving", _calc_energy_saving
)


def _calc_monthly_settlement(
    month_str: str,
    load_kwh_daily: list[float],
    price_daily: list[float],
    demand_before_kw: float,
    demand_after_kw: float,
    demand_price: float,
    bess_throughput_kwh: float,
    bess_capacity_kwh: float,
    energy_savings_ratio: float | None = None,
) -> SettlementPeriod:  # type: ignore[valid-type]
    energy_without = sum(
        load * price
        for load, price in zip(
            load_kwh_daily, price_daily, strict=False
        )
    )

    avg_price = sum(price_daily) / max(len(price_daily), 1)

    peak_prices = [p for p in price_daily if p > avg_price]
    valley_prices = [p for p in price_daily if p <= avg_price]

    # v3.2.5fix: 峰价/谷价样本为空时不能再凭空造价差（原 avg_price*1.2 / *0.7 →
    # 恒定正电价也能扇出 20% 套利）；没峰没谷就是没价差。
    avg_peak = (
        sum(peak_prices) / max(len(peak_prices), 1)
        if peak_prices else avg_price
    )
    avg_valley = (
        sum(valley_prices) / max(len(valley_prices), 1)
        if valley_prices else avg_price
    )

    price_spread = max(0.0, avg_peak - avg_valley)

    participation = (
        1.0 if energy_savings_ratio is None
        else max(0.0, min(1.0, energy_savings_ratio))
    )

    energy_with = max(
        0,
        energy_without
        - bess_throughput_kwh * price_spread * participation,
    )

    demand_saving = calc_demand_saving(
        demand_before_kw,
        demand_after_kw,
        demand_price,
    )
    energy_saving = calc_energy_saving(
        energy_without,
        energy_with,
    )

    return SettlementPeriod(
        period=month_str,
        energy_cost_without_bess=energy_without,
        energy_cost_with_bess=energy_with,
        demand_without_bess=demand_before_kw,
        demand_with_bess=demand_after_kw,
        demand_saving=demand_saving,
        energy_saving=energy_saving,
        total_saving=demand_saving + energy_saving,
        bess_cycles=(
            bess_throughput_kwh / bess_capacity_kwh
            if bess_capacity_kwh > 0 else 0
        ),
    )


def _calc_payback_timeline(
    investment: float,
    monthly_savings: list[float],
) -> dict:
    cumulative = []
    total = 0.0
    payback_month = -1

    for index, saving in enumerate(monthly_savings):
        total += saving
        cumulative.append(total)

        if payback_month < 0 and total >= investment:
            payback_month = index

    return {
        "payback_month": payback_month,
        "cumulative_savings": cumulative,
        "remaining_investment": [
            investment - saving for saving in cumulative
        ],
    }


calc_monthly_settlement = getattr(
    _settlement,
    "calc_monthly_settlement",
    _calc_monthly_settlement,
)

calc_payback_timeline = getattr(
    _settlement,
    "calc_payback_timeline",
    _calc_payback_timeline,
)


__all__ = [
    "SettlementPeriod",
    "AnnualSettlement",
    "calc_demand_saving",
    "calc_energy_saving",
    "calc_monthly_settlement",
    "calc_payback_timeline",
]


def apply_price_policy(prices, policy="allow"):
    """K10 负电价口径：allow 原样；clamp_zero 把负价截成 0。返回 list[float]。"""
    if policy not in ("allow", "clamp_zero"):
        raise ValueError("negative_price_policy 必须为 allow 或 clamp_zero")
    out = [float(x) for x in prices]
    if policy == "clamp_zero":
        out = [0.0 if x < 0 else x for x in out]
    return out
