"""Ultra 财务兼容层。"""

from __future__ import annotations

import math

from ._source import algo

_finance = algo("finance")

calc_npv = _finance.calc_npv
calc_irr = _finance.calc_irr
calc_simple_payback = _finance.calc_simple_payback


def __getattr__(name: str):
    if name in {"calc_lcoe", "calc_payback_timeline"}:
        return getattr(_finance, name)
    raise AttributeError(name)


def _legacy_lcos(
    investment: float,
    annual_throughput_kwh: float,
    project_life: int = 15,
    discount_rate: float = 0.07,
    fixed_om_rate: float = 0.02,
    variable_om: float = 0.05,
) -> float:
    """Ultra 的 LCOS，不与 LCOE 混用。"""

    if not math.isfinite(investment) or investment < 0:
        return float("inf")

    if (
        not math.isfinite(annual_throughput_kwh)
        or annual_throughput_kwh <= 0
    ):
        return float("inf")

    npv_throughput = 0.0
    npv_om = 0.0

    for year in range(1, project_life + 1):
        discount = (1 + discount_rate) ** year

        npv_throughput += annual_throughput_kwh / discount

        annual_om = (
            investment * fixed_om_rate
            + annual_throughput_kwh * variable_om
        )
        npv_om += annual_om / discount

    if npv_throughput <= 0:
        return float("inf")

    return (investment + npv_om) / npv_throughput


calc_lcos = getattr(_finance, "calc_lcos", _legacy_lcos)


class FinanceEngine:
    """Ultra v2.31 独立财务口径。"""

    @staticmethod
    def npv(
        investment,
        annual_cashflow,
        project_life=10,
        discount_rate=0.06,
        degradation=0.0,
        salvage_rate=0.1,
    ):
        if (
            not math.isfinite(annual_cashflow)
            or math.isnan(investment)
        ):
            return float("-inf")

        # 常规输入直接复用通用算法；旧版另计期末残值。
        if degradation <= 1 and math.isfinite(investment):
            value = calc_npv(
                annual_cashflow,
                investment,
                project_life,
                discount_rate,
                degradation,
            )
        else:
            # 旧版对异常衰减率有逐年 max(0, ...) 处理。
            value = -investment
            for year in range(1, project_life + 1):
                cf = annual_cashflow * max(
                    0, (1 - degradation) ** (year - 1)
                )
                value += cf / ((1 + discount_rate) ** year)

        value += (
            investment * salvage_rate
            / ((1 + discount_rate) ** project_life)
        )
        return round(value, 0)

    @staticmethod
    def irr(
        investment,
        annual_cashflow,
        project_life=10,
        degradation=0.0,
        guess=0.1,
    ):
        if not math.isfinite(investment):
            return 0.0

        if math.isnan(annual_cashflow) or annual_cashflow <= 0:
            return 0.0

        try:
            rate = guess

            for _ in range(200):
                value = -investment
                derivative = 0.0

                for year in range(1, project_life + 1):
                    cf = annual_cashflow * max(
                        0, (1 - degradation) ** (year - 1)
                    )
                    value += cf / ((1 + rate) ** year)
                    derivative -= (
                        year * cf / ((1 + rate) ** (year + 1))
                    )

                if abs(derivative) < 1e-12 or math.isnan(derivative):
                    break

                new_rate = rate - value / derivative

                if (
                    math.isnan(new_rate)
                    or abs(new_rate - rate) < 1e-6
                ):
                    rate = new_rate
                    break

                rate = new_rate

            rate = max(-0.99, min(0.99, rate))
            return round(rate * 100, 1)

        except (ArithmeticError, ValueError, TypeError):
            return 0.0

    @staticmethod
    def payback(
        investment,
        annual_cashflow,
        degradation=0.0,
    ):
        if annual_cashflow <= 0:
            return 99.0

        cumulative = 0.0

        for year in range(1, 50):
            cf = annual_cashflow * max(
                0, (1 - degradation) ** (year - 1)
            )
            cumulative += cf

            if cumulative >= investment:
                if year == 1:
                    return round(investment / annual_cashflow, 1)

                # 保留 Ultra 原有插值表达式。
                previous_cf = annual_cashflow * max(
                    0, (1 - degradation) ** (year - 2)
                )

                return round(
                    year - 1
                    + (investment - (cumulative - previous_cf))
                    / max(cf, 1),
                    1,
                )

        return 99.0

    @staticmethod
    def discounted_payback(
        investment,
        annual_cashflow,
        discount_rate=0.06,
        degradation=0.0,
    ):
        if annual_cashflow <= 0:
            return 99.0

        cumulative = -investment

        for year in range(1, 31):
            cf = annual_cashflow * max(
                0, (1 - degradation) ** (year - 1)
            )
            discounted = cf / ((1 + discount_rate) ** year)
            cumulative += discounted

            if cumulative >= 0:
                previous = cumulative - discounted
                return round(
                    year - 1 + (-previous) / discounted,
                    1,
                )

        return 99.0
