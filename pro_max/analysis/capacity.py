"""Ultra 双模式成本模型、典型日容量扫描和单参数敏感性。"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

from .finance import (
    calc_irr,
    calc_lcos,
    calc_npv,
    calc_simple_payback,
)


class CostScenario(Enum):
    CONSERVATIVE = "conservative"
    MODERATE = "moderate"
    ADVANCED = "advanced"
    MANUAL = "manual"


@dataclass
class NRELCostData:
    battery_pack_cost: dict[str, float] = field(
        default_factory=lambda: {
            "conservative": 283.0,
            "moderate": 241.0,
            "advanced": 189.0,
        }
    )
    bos_cost: dict[str, float] = field(
        default_factory=lambda: {
            "conservative": 371.0,
            "moderate": 339.0,
            "advanced": 290.0,
        }
    )
    fixed_om_rate: float = 0.025
    variable_om: float = 0.0005
    typical_life: int = 15
    typical_degradation: float = 0.02
    typical_rte: dict[str, float] = field(
        default_factory=lambda: {
            "LFP": 0.85,
            "NMC": 0.87,
            "LFP_LD": 0.84,
        }
    )
    usd_to_cny: float = 7.2


@dataclass
class ITCConfig:
    base_rate: float = 0.30
    domestic_content: bool = False
    energy_community: bool = False

    @property
    def total_rate(self) -> float:
        rate = self.base_rate

        if self.domestic_content:
            rate += 0.10

        if self.energy_community:
            rate += 0.10

        return min(rate, 0.50)


@dataclass
class CapacityPlan:
    optimal_power_kw: float
    optimal_capacity_kwh: float
    duration_hours: float
    irr_percent: float
    npv: float
    payback_years: float
    annual_savings: float
    annual_revenue: float
    total_investment: float
    lcos: float
    cost_scenario: str = ""
    capex_per_kwh: float = 0.0
    capex_per_kw: float = 0.0


@dataclass
class InvestmentParams:
    cost_scenario: CostScenario = CostScenario.MODERATE
    capex_per_kwh: float = 0.0
    capex_per_kw: float = 0.0
    fixed_om_rate: float = 0.02
    variable_om: float = 0.05
    discount_rate: float = 0.07
    project_life: int = 15
    degradation_rate: float = 0.02
    exchange_rate: float = 7.2
    itc: ITCConfig | None = None


_NREL_DATA = NRELCostData()


def get_nrel_costs(
    scenario: CostScenario,
    exchange_rate: float = 7.2,
) -> tuple[float, float]:
    key = scenario.value
    pack = _NREL_DATA.battery_pack_cost.get(key, 241.0)
    bos = _NREL_DATA.bos_cost.get(key, 290.0)

    return pack * exchange_rate, bos * exchange_rate


def resolve_investment_params(
    params: InvestmentParams,
) -> tuple[float, float, float, float]:
    if params.cost_scenario == CostScenario.MANUAL:
        return (
            params.capex_per_kwh,
            params.capex_per_kw,
            params.fixed_om_rate,
            params.variable_om,
        )

    pack, bos = get_nrel_costs(
        params.cost_scenario,
        params.exchange_rate,
    )

    return (
        pack,
        bos,
        _NREL_DATA.fixed_om_rate,
        _NREL_DATA.variable_om,
    )


def get_nrel_cost_summary(exchange_rate: float = 7.2) -> str:
    lines = [
        "═══ NREL ATB 2024 BESS 成本 ═══",
        f"汇率: USD 1 = CNY {exchange_rate:.1f}",
        "",
    ]

    for scenario, label in (
        (CostScenario.CONSERVATIVE, "保守"),
        (CostScenario.MODERATE, "中等"),
        (CostScenario.ADVANCED, "先进"),
    ):
        pack, bos = get_nrel_costs(scenario, exchange_rate)
        lines.append(
            f"  {label}: 电池 ¥{pack:,.0f}/kWh, "
            f"BOS ¥{bos:,.0f}/kW, "
            f"4h系统 ¥{pack * 4 + bos:,.0f}/kW"
        )

    lines.extend([
        "",
        "来源: Cole, Ramasamy & Turan 2025 NREL/TP-6A40-93281",
        "      Ramasamy et al. 2023 NREL/TP-7A40-87610",
    ])

    return "\n".join(lines)


def calc_investment(
    power_kw: float,
    capacity_kwh: float,
    params: InvestmentParams | None = None,
) -> float:
    params = params or InvestmentParams()

    capex_kwh, capex_kw, _, _ = resolve_investment_params(params)

    gross = capacity_kwh * capex_kwh + power_kw * capex_kw

    if params.itc:
        gross *= 1.0 - params.itc.total_rate

    return gross


def scan_capacity(
    load_profile: list[float],
    price_spread: float,
    discharge_hours_range: tuple[float, float] = (0.5, 6.0),
    step: float = 0.5,
    demand_charge_rate: float = 40.0,
    invest_params: InvestmentParams | None = None,
    power_factor: float = 0.30,
    dod: float = 0.8,
) -> list[CapacityPlan]:
    params = invest_params or InvestmentParams()

    start, end = discharge_hours_range

    if (
        not math.isfinite(step)
        or step <= 0
        or not math.isfinite(start)
        or not math.isfinite(end)
    ):
        raise ValueError("扫描范围必须有限，step 必须大于 0")

    capex_kwh, capex_kw, fixed_om, var_om = (
        resolve_investment_params(params)
    )

    peak_load = max(load_profile) if len(load_profile) else 1.0

    results: list[CapacityPlan] = []
    duration = start

    while duration <= end:
        power_kw = peak_load * power_factor
        capacity_kwh = power_kw * duration

        daily_arbitrage = capacity_kwh * dod * price_spread
        daily_demand_saving = (
            power_kw * demand_charge_rate / 30
        )
        annual_throughput = capacity_kwh * dod * 365

        investment = calc_investment(
            power_kw,
            capacity_kwh,
            params,
        )

        # v3.2.31fix: IRR/NPV 与 LCOS 同一成本口径——年现金流扣 O&M（固定按投资比例 +
        # 可变按吞吐），并把 params.degradation_rate 显式传入（原走 calc_* 默认 0.02）。
        annual_om = (
            investment * fixed_om
            + annual_throughput * var_om
        )
        annual_savings = (
            daily_arbitrage + daily_demand_saving
        ) * 365 - annual_om

        payback = calc_simple_payback(
            investment,
            annual_savings,
        )

        irr = calc_irr(
            investment=investment,
            annual_cashflow=annual_savings,
            project_life=params.project_life,
            degradation=params.degradation_rate,
        )

        irr_val = (
            float(irr)
            if irr is not None
            else float("-inf")
        )

        npv = calc_npv(
            annual_cashflow=annual_savings,
            investment=investment,
            project_life=params.project_life,
            discount_rate=params.discount_rate,
            degradation=params.degradation_rate,
        )

        lcos = calc_lcos(
            investment,
            annual_throughput,
            params.project_life,
            params.discount_rate,
            fixed_om,
            var_om,
        )

        results.append(
            CapacityPlan(
                optimal_power_kw=power_kw,
                optimal_capacity_kwh=capacity_kwh,
                duration_hours=duration,
                irr_percent=irr_val,
                npv=npv,
                payback_years=payback,
                annual_savings=annual_savings,
                annual_revenue=annual_savings,
                total_investment=investment,
                lcos=lcos,
                cost_scenario=params.cost_scenario.value,
                capex_per_kwh=capex_kwh,
                capex_per_kw=capex_kw,
            )
        )

        next_duration = duration + step
        if next_duration <= duration:
            raise ValueError("扫描步长过小，浮点数无法推进")
        duration = next_duration

    results = [
        plan for plan in results
        if plan.annual_savings > 0
        and math.isfinite(plan.irr_percent)
    ]

    results.sort(
        key=lambda plan: plan.irr_percent,
        reverse=True,
    )

    return results


def scan_capacity_multi_scenario(
    load_profile: list[float],
    price_spread: float,
    demand_charge_rate: float = 40.0,
    exchange_rate: float = 7.2,
) -> dict[str, list[CapacityPlan]]:
    results = {}

    for scenario in (
        CostScenario.CONSERVATIVE,
        CostScenario.MODERATE,
        CostScenario.ADVANCED,
    ):
        params = InvestmentParams(
            cost_scenario=scenario,
            exchange_rate=exchange_rate,
        )

        results[scenario.value] = scan_capacity(
            load_profile,
            price_spread,
            demand_charge_rate=demand_charge_rate,
            invest_params=params,
        )

    return results


def sensitivity_analysis(
    base_investment: float,
    base_annual_savings: float,
    param_name: str,
    values: list[float],
    project_life: int = 15,
) -> list[dict]:
    results = []

    for value in values:
        if param_name == "capex":
            investment = base_investment * value
            savings = base_annual_savings
        elif param_name == "savings":
            investment = base_investment
            savings = base_annual_savings * value
        else:
            continue

        results.append({
            "value": value,
            "irr_percent": calc_irr(
                investment=investment, annual_cashflow=savings, project_life=project_life
            ),
            "payback_years": calc_simple_payback(
                investment, savings
            ),
            "npv": calc_npv(
                annual_cashflow=savings, investment=investment, project_life=project_life
            ),
        })

    return results
