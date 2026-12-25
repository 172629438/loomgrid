"""用户侧储能调度结算。

复用 Ultra 旧 scheduler 中的结算表达式。
功率单位 kW，电量单位 kWh，金额单位元。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class ScheduleReport:
    charge_power: list[float]
    discharge_power: list[float]
    soc: list[float]
    grid_import: list[float]
    max_grid_import: float
    energy_cost: float
    demand_cost: float
    total_cost: float
    constraint_violations: dict[str, float]


@dataclass
class CapacityReport:
    optimal_power_kw: float
    optimal_capacity_kwh: float
    irr_percent: float
    payback_years: float
    annual_savings: float
    total_investment: float


def settle_dispatch(
    buy_price,
    grid_import,
    charge_power,
    discharge_power,
    *,
    step_hours: float,
    demand_charge_rate: float,
    max_grid_import: float | None = None,
    cycle_cost_rate: float = 0.0,
    price_policy: str = "allow",
) -> dict:
    """按单个需量计费周期结算调度成本。

    K10 price_policy：'allow'（默认，旧行为）/ 'clamp_zero'（负价截 0）。
    """

    if price_policy != "allow":
        from pro_max.analysis.settlement_extra import apply_price_policy
        buy_price = apply_price_policy(buy_price, price_policy)

    n = len(buy_price)

    if not (
        len(grid_import)
        == len(charge_power)
        == len(discharge_power)
        == n
    ):
        raise ValueError("调度结算序列长度必须一致")

    if step_hours <= 0:
        raise ValueError("step_hours 必须 > 0")

    if max_grid_import is None:
        max_grid_import = max(
            grid_import,
            default=0.0,
        )

    energy_cost = sum(
        buy_price[t] * grid_import[t] * step_hours
        for t in range(n)
    )

    demand_cost = (
        demand_charge_rate * max_grid_import
    )

    cycle_cost = sum(
        cycle_cost_rate
        * (charge_power[t] + discharge_power[t])
        * step_hours
        for t in range(n)
    )

    return {
        "max_grid_import": float(max_grid_import),
        "energy_cost": float(energy_cost),
        "demand_cost": float(demand_cost),
        "cycle_cost": float(cycle_cost),
        "total_cost": float(
            energy_cost + demand_cost + cycle_cost
        ),
    }


def to_schedule_report(result: Any) -> ScheduleReport:
    return ScheduleReport(
        charge_power=list(result.charge_power),
        discharge_power=list(result.discharge_power),
        soc=list(result.soc),
        grid_import=list(result.grid_import),
        max_grid_import=float(result.max_grid_import),
        energy_cost=float(result.energy_cost),
        demand_cost=float(result.demand_cost),
        total_cost=float(result.total_cost),
        constraint_violations=dict(
            result.constraint_violations
        ),
    )


def to_capacity_report(plan: Any) -> CapacityReport:
    return CapacityReport(
        optimal_power_kw=float(plan.optimal_power_kw),
        optimal_capacity_kwh=float(
            plan.optimal_capacity_kwh
        ),
        irr_percent=float(plan.irr_percent),
        payback_years=float(plan.payback_years),
        annual_savings=float(plan.annual_savings),
        total_investment=float(plan.total_investment),
    )
