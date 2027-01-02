"""储能调度与 MILP 桥。

已有算法直接复用；仅保留旧版独立 PuLP 接口的兼容实现。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from ._source import algo
from .settlement import settle_dispatch


_dispatch = algo("dispatch")

greedy_dispatch_annual = _dispatch.greedy_dispatch_annual
optimal_dispatch_lp = _dispatch.optimal_dispatch_lp


def __getattr__(name: str):
    if name in {
        "multi_year_dispatch",
        "simulate_daily_dispatch",
    }:
        return getattr(_dispatch, name)

    if name in {
        "MilpDevice",
        "MilpConfig",
        "MilpResult",
        "solve_milp_capacity",
        "bridge_ultra_to_milp",
    }:
        return getattr(algo("milp"), name)

    raise AttributeError(name)


@dataclass
class BESSParams:
    capacity: float
    soc_min: float
    soc_max: float
    p_ch_max: float
    p_dis_max: float
    eta_ch: float = 0.95
    eta_dis: float = 0.95


@dataclass
class DispatchInput:
    timestamps: list[Any]
    load_forecast: list[float]
    buy_price: list[float]
    bess: BESSParams
    initial_soc: float
    demand_charge_rate: float
    step_hours: float
    terminal_soc_target: float | None = None
    cycle_cost_rate: float = 0.0


@dataclass
class DispatchResult:
    charge_power: list[float]
    discharge_power: list[float]
    net_bess_power: list[float]
    soc: list[float]
    grid_import: list[float]
    max_grid_import: float
    energy_cost: float
    demand_cost: float
    total_cost: float
    constraint_violations: dict[str, float]


def _pulp():
    try:
        import pulp
    except ImportError as exc:
        raise RuntimeError(
            "当前环境未提供旧版 PuLP 调度求解器"
        ) from exc

    return pulp


def _validate(inp: DispatchInput) -> None:
    n = len(inp.timestamps)

    if n == 0:
        raise ValueError("时间序列为空")

    if not (
        len(inp.load_forecast)
        == len(inp.buy_price)
        == n
    ):
        raise ValueError(
            "load_forecast, buy_price 长度必须一致"
        )

    if inp.step_hours <= 0:
        raise ValueError("step_hours 必须 > 0")

    if any(
        not math.isfinite(x)
        for x in inp.load_forecast
    ):
        raise ValueError(
            "load_forecast 包含 NaN 或 Inf,请先清洗数据"
        )

    if any(
        not math.isfinite(x)
        for x in inp.buy_price
    ):
        raise ValueError(
            "buy_price 包含 NaN 或 Inf,请先清洗数据"
        )

    if any(x < 0 for x in inp.load_forecast):
        raise ValueError("负荷不能为负")

    if any(x < 0 for x in inp.buy_price):
        raise ValueError("电价不能为负")

    bess = inp.bess

    if bess.capacity <= 0:
        raise ValueError("储能容量必须 > 0")

    if bess.soc_min < 0 or bess.soc_max > bess.capacity:
        raise ValueError("SOC 边界超出容量")

    if bess.p_ch_max < 0 or bess.p_dis_max < 0:
        raise ValueError("功率边界不能为负")


def _legacy_user_side_bess(
    dispatch_input: DispatchInput,
) -> DispatchResult:
    pl = _pulp()
    _validate(dispatch_input)

    inp = dispatch_input
    bess = inp.bess
    step = inp.step_hours

    times = range(len(inp.timestamps))

    model = pl.LpProblem(
        "user_side_bess",
        pl.LpMinimize,
    )

    charge = {
        t: pl.LpVariable(
            f"ch_{t}",
            lowBound=0,
            upBound=bess.p_ch_max,
        )
        for t in times
    }

    discharge = {
        t: pl.LpVariable(
            f"dis_{t}",
            lowBound=0,
            upBound=bess.p_dis_max,
        )
        for t in times
    }

    soc = {
        t: pl.LpVariable(
            f"soc_{t}",
            lowBound=bess.soc_min,
            upBound=bess.soc_max,
        )
        for t in times
    }

    grid = {
        t: pl.LpVariable(
            f"grid_{t}",
            lowBound=0,
        )
        for t in times
    }

    is_ch = {
        t: pl.LpVariable(
            f"ich_{t}",
            cat=pl.LpBinary,
        )
        for t in times
    }

    is_dis = {
        t: pl.LpVariable(
            f"idis_{t}",
            cat=pl.LpBinary,
        )
        for t in times
    }

    max_grid = pl.LpVariable(
        "max_grid",
        lowBound=0,
    )

    for t in times:
        model += is_ch[t] + is_dis[t] <= 1

        model += (
            charge[t] <= bess.p_ch_max * is_ch[t]
        )
        model += (
            discharge[t] <= bess.p_dis_max * is_dis[t]
        )

        model += discharge[t] <= inp.load_forecast[t]

        model += (
            grid[t]
            == inp.load_forecast[t]
            + charge[t]
            - discharge[t]
        )

        model += max_grid >= grid[t]

        previous = (
            inp.initial_soc if t == 0 else soc[t - 1]
        )

        model += (
            soc[t]
            == previous
            + bess.eta_ch * charge[t] * step
            - discharge[t] * step / bess.eta_dis
        )

    if inp.terminal_soc_target is not None:
        model += (
            soc[len(times) - 1]
            == inp.terminal_soc_target
        )

    energy_cost = pl.lpSum(
        inp.buy_price[t] * grid[t] * step
        for t in times
    )

    cycle_cost = pl.lpSum(
        inp.cycle_cost_rate
        * (charge[t] + discharge[t])
        * step
        for t in times
    )

    demand_cost = inp.demand_charge_rate * max_grid

    model += energy_cost + demand_cost + cycle_cost

    model.solve(pl.PULP_CBC_CMD(msg=False))

    status = pl.LpStatus[model.status]

    if status != "Optimal":
        raise RuntimeError(
            f"用户侧BESS LP求解失败: {status}"
        )

    ch = [pl.value(charge[t]) for t in times]
    dis = [pl.value(discharge[t]) for t in times]
    soc_values = [pl.value(soc[t]) for t in times]
    grid_values = [pl.value(grid[t]) for t in times]

    settlement = settle_dispatch(
        inp.buy_price,
        grid_values,
        ch,
        dis,
        step_hours=step,
        demand_charge_rate=inp.demand_charge_rate,
        max_grid_import=pl.value(max_grid),
        cycle_cost_rate=inp.cycle_cost_rate,
    )

    return DispatchResult(
        charge_power=ch,
        discharge_power=dis,
        net_bess_power=[
            ch[t] - dis[t] for t in times
        ],
        soc=soc_values,
        grid_import=grid_values,
        max_grid_import=settlement["max_grid_import"],
        energy_cost=settlement["energy_cost"],
        demand_cost=settlement["demand_cost"],
        total_cost=settlement["total_cost"],
        constraint_violations={},
    )


def _legacy_bess_arbitrage(
    prices: list[float],
    capacity: float = 10.0,
    p_max: float = 3.0,
    eta: float = 0.95,
    initial_soc: float = 5.0,
    dt: float = 1.0,
    enforce_terminal_soc: bool = False,
) -> dict:
    pl = _pulp()
    times = range(len(prices))

    model = pl.LpProblem(
        "bess_arbitrage",
        pl.LpMaximize,
    )

    p_ch = {
        t: pl.LpVariable(
            f"pch_{t}",
            lowBound=0,
            upBound=p_max,
        )
        for t in times
    }

    p_dis = {
        t: pl.LpVariable(
            f"pdis_{t}",
            lowBound=0,
            upBound=p_max,
        )
        for t in times
    }

    soc = {
        t: pl.LpVariable(
            f"soc_{t}",
            lowBound=capacity * 0.1,
            upBound=capacity,
        )
        for t in times
    }

    u_ch = {
        t: pl.LpVariable(
            f"uch_{t}",
            cat=pl.LpBinary,
        )
        for t in times
    }

    u_dis = {
        t: pl.LpVariable(
            f"udis_{t}",
            cat=pl.LpBinary,
        )
        for t in times
    }

    for t in times:
        model += u_ch[t] + u_dis[t] <= 1

        model += p_ch[t] <= p_max * u_ch[t]
        model += p_dis[t] <= p_max * u_dis[t]

        previous = initial_soc if t == 0 else soc[t - 1]

        model += (
            soc[t]
            == previous
            + eta * p_ch[t] * dt
            - p_dis[t] * dt / eta
        )

    if enforce_terminal_soc:
        model += soc[len(times) - 1] == initial_soc

    model += pl.lpSum(
        prices[t] * (p_dis[t] - p_ch[t]) * dt
        for t in times
    )

    model.solve(pl.PULP_CBC_CMD(msg=False))

    status = pl.LpStatus[model.status]

    if status != "Optimal":
        raise RuntimeError(
            f"储能套利LP求解失败: {status}"
        )

    return {
        "objective": pl.value(model.objective),
        "p_ch": [
            pl.value(p_ch[t]) for t in times
        ],
        "p_dis": [
            pl.value(p_dis[t]) for t in times
        ],
        "soc": [
            pl.value(soc[t]) for t in times
        ],
    }


# 已剥离的同名实现优先。
solve_user_side_bess = getattr(
    _dispatch,
    "solve_user_side_bess",
    _legacy_user_side_bess,
)

solve_bess_arbitrage = getattr(
    _dispatch,
    "solve_bess_arbitrage",
    _legacy_bess_arbitrage,
)

# 如果算法包已包含对应数据模型，也保持类型身份一致。
BESSParams = getattr(_dispatch, "BESSParams", BESSParams)  # type: ignore[misc]
DispatchInput = getattr(  # type: ignore[misc]
    _dispatch,
    "DispatchInput",
    DispatchInput,
)
DispatchResult = getattr(  # type: ignore[misc]
    _dispatch,
    "DispatchResult",
    DispatchResult,
)
