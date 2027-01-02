# -*- coding: utf-8 -*-
"""
Financial Metrics
=================

NPV / IRR / 静态与动态回收期 / LCOE。

本文件由 LoomGrid 主程序剥离而来，保留原始逻辑，仅去除 GUI 依赖。
原始出处：负荷曲线批量生成Ultra.py v3.2

依赖：numpy
"""

from __future__ import annotations
import math
import numpy as np
import logging
import logging.handlers
log = logging.getLogger(__name__)


class FinanceEngine:
    """统一财务引擎。所有模块通过此类计算NPV/IRR/回收期,确保一致。

    .. deprecated:: v3.2.10
       与下方 calc_npv / calc_irr 是两套并存实现，默认值不同
       （life 10 vs 15、discount 0.06 vs 0.07、degradation 0.0 vs 0.02、残值 0.1 vs 0），
       且参数顺序相反：npv(investment, annual_cashflow) vs calc_npv(annual_cashflow, investment)。
       新代码请用 calc_* 系列；v0.6.1 起 calc_npv/calc_irr 的参数是 keyword-only（`*`），
       调用必须写参数名：calc_npv(annual_cashflow=..., investment=...)，
       calc_irr(investment=..., annual_cashflow=...)。
    """

    @staticmethod
    def npv(investment, annual_cashflow, project_life=10, discount_rate=0.06,
            degradation=0.0, salvage_rate=0.1):
        """净现值。支持逐年衰减和残值。"""
        import math
        if math.isnan(annual_cashflow) or math.isinf(annual_cashflow) or math.isnan(investment):
            return float('-inf')
        npv_val = -investment
        for y in range(1, project_life + 1):
            cf = annual_cashflow * max(0, (1 - degradation) ** (y - 1))
            npv_val += cf / ((1 + discount_rate) ** y)
        npv_val += investment * salvage_rate / ((1 + discount_rate) ** project_life)
        return round(npv_val, 0)

    @staticmethod
    def irr(investment, annual_cashflow, project_life=10, degradation=0.0, guess=0.1):
        """Newton-Raphson法IRR。"""
        import math
        if math.isnan(investment) or math.isinf(investment): return 0.0
        if math.isnan(annual_cashflow) or annual_cashflow <= 0: return 0.0
        try:
            rate = guess
            for _ in range(200):
                npv_val = 0.0; dnpv = 0.0
                npv_val = -investment
                for y in range(1, project_life + 1):
                    cf = annual_cashflow * max(0, (1 - degradation) ** (y - 1))
                    npv_val += cf / ((1 + rate) ** y)
                    dnpv += -y * cf / ((1 + rate) ** (y + 1))
                if abs(dnpv) < 1e-12 or np.isnan(dnpv): break
                new_rate = rate - npv_val / dnpv
                if np.isnan(new_rate) or abs(new_rate - rate) < 1e-6:
                    rate = new_rate; break
                rate = new_rate
            # v3.2.31fix: 不再把 IRR 上限截到 99%（200% 与 150% 无法区分）；
            # 只保留下限（折现率定义域 rate > -1）。
            rate = max(-0.99, rate)
            return round(rate * 100, 1)
        except Exception:
            return 0.0

    @staticmethod
    def payback(investment, annual_cashflow, degradation=0.0):
        """简单回收期(年)。"""
        if annual_cashflow <= 0: return 99.0
        cum = 0.0
        for y in range(1, 50):
            cf = annual_cashflow * max(0, (1 - degradation) ** (y - 1))
            if cf <= 0:
                break
            # v3.2.5fix: 原式减的是上一年的 cf（(1-deg)**(y-2)），插值年数算错；
            # 手算：150/100/0.5 应 2.0 年，原式给 3.0。
            if cum + cf >= investment:
                return round(y - 1 + (investment - cum) / cf, 1)
            cum += cf
        return 99.0

    @staticmethod
    def discounted_payback(investment, annual_cashflow, discount_rate=0.06, degradation=0.0):
        """折现回收期——累计折现现金流转正年份。"""
        if annual_cashflow <= 0: return 99.0
        cum = -investment
        for y in range(1, 31):
            cf = annual_cashflow * max(0, (1 - degradation) ** (y - 1))
            cum += cf / ((1 + discount_rate) ** y)
            if cum >= 0:
                prev_cum = cum - cf / ((1 + discount_rate) ** y)
                return round(y - 1 + (-prev_cum) / (cf / ((1 + discount_rate) ** y)), 1)
        return 99.0


def calc_npv(*, annual_cashflow: float, investment: float,
             project_life: int = 15, discount_rate: float = 0.07,
             degradation: float = 0.02) -> float:
    """净现值(考虑容量衰减). v2.27fix: NaN/Inf 输入防护.

    v0.6.1 (A-15): 参数改为 keyword-only —— calc_irr 是 (investment, annual_cashflow)，
    与这里 (annual_cashflow, investment) 顺序相反，位置传参极易把两者对调。
    """
    if math.isnan(annual_cashflow) or math.isinf(annual_cashflow):
        return float('-inf')
    if math.isnan(investment) or math.isinf(investment):
        return float('-inf')
    npv = -investment
    for year in range(1, project_life + 1):
        cf = annual_cashflow * ((1 - degradation) ** (year - 1))
        npv += cf / ((1 + discount_rate) ** year)
    return npv


def calc_irr(*, investment: float, annual_cashflow: float,
             project_life: int = 15, degradation: float = 0.02,
             guess: float = 0.1, tolerance: float = 1e-6) -> float | None:
    """Newton-Raphson 法计算 IRR(%).
    v2.29fix: 修复Newton更新误置于for-else分支的退化bug,恢复为每次迭代更新.
    v2.29fix: 增加 NaN/Inf 输入防护,对齐 calc_npv/calc_lcos.
    v0.6.1 (A-15): 参数改为 keyword-only（与 calc_npv 的参数序相反，见其 docstring）。
    """
    if math.isnan(investment) or math.isinf(investment):
        return None
    if math.isnan(annual_cashflow) or math.isinf(annual_cashflow):
        return None
    if annual_cashflow <= 0:
        return None
    try:
        rate = guess
        for _ in range(200):
            # 标准折现现金流的经济有效域为 rate > -1。
            if not math.isfinite(rate) or rate <= -1.0:
                break
            npv = -investment
            dnpv = 0.0
            for y in range(1, project_life + 1):
                cf = annual_cashflow * ((1 - degradation) ** (y - 1))
                d = (1 + rate) ** y
                npv += cf / d
                dnpv += -y * cf / ((1 + rate) ** (y + 1))
            if (not math.isfinite(npv) or not math.isfinite(dnpv)
                    or abs(dnpv) < 1e-12):
                break
            new_rate = rate - npv / dnpv
            if not math.isfinite(new_rate) or new_rate <= -1.0:
                break
            if abs(new_rate - rate) < tolerance:
                return new_rate * 100
            rate = new_rate
        else:
            log.warning(f"calc_irr: Newton法未在200次迭代内收敛 (investment={investment}, cashflow={annual_cashflow})")
    except (ZeroDivisionError, OverflowError):
        pass
    # v3.2.10: Newton 不收敛时的二分兜底（README 曾承诺 brentq 兜底，实际全仓库没有）。
    # 不引入 scipy：直接对 NPV(r) 在 [-0.99, 10] 区间做二分。
    def _npv_at(r: float) -> float:
        total = -investment
        for y in range(1, project_life + 1):
            total += annual_cashflow * ((1 - degradation) ** (y - 1)) / ((1 + r) ** y)
        return total

    lo, hi = -0.99, 10.0
    try:
        f_lo, f_hi = _npv_at(lo), _npv_at(hi)
    except (OverflowError, ZeroDivisionError):
        return None
    if f_lo == 0.0:
        return lo * 100
    if f_hi == 0.0:
        return hi * 100
    if f_lo * f_hi < 0:
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            f_mid = _npv_at(mid)
            if f_mid == 0.0 or (hi - lo) < 1e-12:
                return mid * 100
            if f_lo * f_mid < 0:
                hi, f_hi = mid, f_mid
            else:
                lo, f_lo = mid, f_mid
        return 0.5 * (lo + hi) * 100
    # v2.15: 不收敛时返回 None 而非 nan,避免下游排序/比较出现不可预测行为
    return None


def calc_simple_payback(investment: float, annual_savings: float) -> float:
    """简单回收期 (年)."""
    if annual_savings <= 0:
        return float('inf')
    return investment / annual_savings


def calc_lcoe(total_cost: float, total_energy_kwh: float) -> float | None:
    """平准化度电成本（LCOE / LCOS）= 全生命周期总成本 / 全生命周期总放电量。

    v3.2.10: README 列了 LCOE 但全仓库没有实现，这里补上。
    分母用**放电量**（不是充电量）：中间有往返效率损耗。
    分母 <= 0 时返回 None。
    """
    if total_energy_kwh is None or total_energy_kwh <= 0:
        return None
    return total_cost / total_energy_kwh


def calc_payback_timeline(investment: float, monthly_savings: list[float]) -> dict:
    """计算投资回收时间线.

    Returns:
        {
            "payback_month": int (0-indexed),
            "cumulative_savings": [...],
            "remaining_investment": [...],
        }
    """
    cumulative = []
    cum_sum = 0.0
    payback_month = -1

    for i, saving in enumerate(monthly_savings):
        cum_sum += saving
        cumulative.append(cum_sum)
        if payback_month < 0 and cum_sum >= investment:
            payback_month = i

    return {
        "payback_month": payback_month,
        "cumulative_savings": cumulative,
        "remaining_investment": [investment - s for s in cumulative],
    }
