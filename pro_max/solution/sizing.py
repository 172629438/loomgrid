# -*- coding: utf-8 -*-
"""配置选型：柜数 1..N 枚举 → 约束过滤 → 经济排序 → 推荐。

约束（简化、可解释）：
  - 单柜 125kW（Hi-MO One L261-125K），柜数上限 = 峰值负荷 / 125（不超过 20 台）；
  - 需量削减：每柜最多削 125 kW，封顶 demand_shave_target（默认 300kW，与样例“保守预估 300kW”一致）；
  - 需量电费节省 = 削减 kW × 需量电价(元/kW·月) × 12。
推荐：可行候选里先看能否覆盖需量削减目标（demand_saving 达到最高档），再取回本期最短（同分取 10 年收益高者）。
"""
from __future__ import annotations

from .contracts import Candidate, LoadProfile, RevenueModel
from .revenue import UNIT_KW, calc_candidate

__all__ = ["enumerate_candidates", "recommend", "DEFAULT_SHAVE_KW"]

DEFAULT_SHAVE_KW = 300.0


def demand_saving_for(units: int, model: RevenueModel, shave_kw: float) -> float:
    """所选台数能实际削减的需量电费（元/年）：min(台数×125, 目标) × 需量电价 × 12。"""
    kw = min(units * UNIT_KW, max(0.0, shave_kw))
    return kw * model.demand_fee * 12.0


_demand_saving = demand_saving_for


def enumerate_candidates(models: list[RevenueModel], load: LoadProfile, *,
                         shave_kw: float = DEFAULT_SHAVE_KW,
                         max_units: int | None = None,
                         params: dict | None = None) -> list[Candidate]:
    """枚举 柜数 × 模型 → 候选列表（带 feasible/note）。"""
    if not models:
        return []
    unit_kw = UNIT_KW
    peak = float(getattr(load, "peak_kw", 0.0) or 0.0)
    hard_max = max(1, int(peak // unit_kw)) if peak > 0 else 10
    cap = int(max_units if max_units is not None else min(20, hard_max))
    cap = max(1, cap)

    out: list[Candidate] = []
    for units in range(1, cap + 1):
        kw = units * unit_kw
        for m in models:
            ds = _demand_saving(units, m, shave_kw)
            c = calc_candidate(m, units, demand_saving=ds, params=params)
            feasible = True
            note = ""
            if kw > peak:
                feasible = False
                note = f"功率 {kw:.0f}kW 超过峰值负荷 {peak:.0f}kW"
            c.feasible = feasible
            c.note = note
            out.append(c)
    return out


def recommend(candidates: list[Candidate]) -> Candidate | None:
    """推荐规则：可行 → 能覆盖目标需量削减（demand_saving 达到最高档）→ 回本期最短。

    需量削减目标由 shave_kw 决定（默认 300kW → 至少 3 台 125kW）；
    覆盖之后再看回本期，同分取 10 年收益高者。
    """
    ok = [c for c in candidates if c.feasible]
    if not ok:
        return None
    max_ds = max(c.demand_saving for c in ok)
    if max_ds > 0:
        covered = [c for c in ok if c.demand_saving >= max_ds - 1e-6]
        pool = covered or ok
    else:
        pool = ok
    return min(pool, key=lambda c: (c.payback, -c.total10y))
