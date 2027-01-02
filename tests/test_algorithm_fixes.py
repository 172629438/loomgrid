# -*- coding: utf-8 -*-
"""算法修复回归：trace 账单拆解、MILP 更换周期、periods 与 core 对齐。"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from algorithms import dispatch, milp, periods, spaces, trace
from core.periods import _segment_periods as core_segment_periods


def _tiny_milp_df() -> pd.DataFrame:
    return pd.DataFrame({
        "datetime": pd.date_range("2025-01-01", periods=4, freq="h"),
        "produce": 0.0,
        "consume": 100.0,
        "FiT": 0.4,
        "price": 0.7,
        "month": 1,
        "hour": range(4),
    })


def _solve_flat_device(lifecycle: int, cell_months: int) -> milp.MilpResult:
    device = milp.MilpDevice(
        capacity=100.0, max_c_rate=0.5, price=1000.0, eta_ch=0.9, eta_dis=0.9,
    )
    config = milp.MilpConfig(
        devices=[device],
        demands_price={1: 0.0},
        lifecycle=lifecycle,
        cell_replace_months=cell_months,
        pack_replace_months=300,
        discount_rate=0.1,
        device_count=1,
    )
    return milp.solve_milp_capacity(_tiny_milp_df(), config, dt=1.0)


def test_dispatch_breakdown_net_sell_gt_buy_separates_buy_and_sell():
    T = 8
    load = np.full(T, 20.0)
    buy = np.full(T, 0.30)
    sell = np.full(T, 0.60)
    r = dispatch.optimal_dispatch_lp(
        load, buy, sell, batt_kwh=100, Pmax=50, eta_c=1.0, eta_d=1.0,
        soc_min=0.0, soc_max=1.0, soc_init=0.5, dt=1.0, revenue_basis="net",
    )
    assert r["feasible"]

    ch = np.asarray(r["ch"], dtype=float)
    dis = np.asarray(r["dis"], dtype=float)
    grid_in = np.asarray(r["grid_in"], dtype=float)
    grid_out = np.asarray(r["grid_out"], dtype=float)
    assert float(grid_out.max()) > 1e-6
    assert float(np.minimum(grid_in, grid_out).max()) < 1e-7
    assert float(np.minimum(ch, dis).max()) < 1e-7

    net = load + ch - dis
    expect_buy = float(np.sum(np.maximum(net, 0.0) * buy))
    expect_sell = float(np.sum(np.maximum(-net, 0.0) * sell))
    expect_energy = expect_buy - expect_sell
    assert r["buy_cost"] == pytest.approx(expect_buy, abs=1e-9)
    assert r["sell_revenue"] == pytest.approx(expect_sell, abs=1e-9)
    assert r["energy_cost"] == pytest.approx(expect_energy, abs=1e-9)
    assert r["operating_cost"] == pytest.approx(expect_energy, abs=1e-9)
    assert r["revenue"] == pytest.approx(round(-expect_energy, 2), abs=0.01)

    bd = trace.dispatch_breakdown(r, load, buy, sell, dt=1.0)
    assert bd["match"] and bd["verification_status"] == "ok"
    assert bd["revenue_basis"] == "net"
    assert bd["recomputed_revenue"] == pytest.approx(r["revenue"], abs=0.02)
    assert bd["buy_cost"] == pytest.approx(expect_buy, abs=0.02)
    assert bd["sell_revenue"] == pytest.approx(expect_sell, abs=0.02)
    assert bd["operating_cost"] == pytest.approx(expect_energy, abs=0.02)
    assert bd["recomputed_revenue"] == pytest.approx(-bd["operating_cost"], abs=0.02)
    assert bd["discharge_revenue"] > 0
    assert bd["demand_enabled"] is False and bd["demand_cost"] == 0.0


def test_dispatch_breakdown_monthly_demand_net_and_incremental():
    load = np.array([100.0] * 4 + [200.0] * 4)
    buy = np.full(8, 0.50)
    sell = np.zeros(8)
    month_index = [1] * 4 + [2] * 4
    kw = dict(
        batt_kwh=100, Pmax=50, eta_c=0.95, eta_d=0.95,
        soc_min=0.05, soc_max=0.95, soc_init=0.5, dt=1.0,
        demand_limit=300, demand_rate=30, month_index=month_index,
    )

    r_net = dispatch.optimal_dispatch_lp(load, buy, sell, revenue_basis="net", **kw)
    r_inc = dispatch.optimal_dispatch_lp(load, buy, sell, revenue_basis="incremental", **kw)
    assert r_net["feasible"] and r_inc["feasible"]
    assert r_net["demand_enabled"] is True
    assert r_net["peak_demands"] == {"1": 100.0, "2": 200.0}
    # 无价差、峰谷和不变 → 电池不动：电费 600，需量 300×30=9000。
    assert r_net["energy_cost"] == pytest.approx(600.0, abs=1e-6)
    assert r_net["baseline_demand_cost"] == pytest.approx(9000.0, abs=1e-6)
    assert r_net["demand_cost"] == pytest.approx(9000.0, abs=1e-6)
    assert r_net["operating_cost"] == pytest.approx(9600.0, abs=1e-6)
    assert r_net["revenue"] == pytest.approx(-9600.0, abs=0.01)
    assert r_inc["revenue"] == pytest.approx(0.0, abs=0.01)

    bd_net = trace.dispatch_breakdown(
        r_net, load, buy, sell, dt=1.0, demand_rate=30, month_index=month_index)
    assert bd_net["match"] and bd_net["revenue_basis"] == "net"
    assert bd_net["demand_enabled"] is True
    assert bd_net["demand_cost"] == pytest.approx(9000.0, abs=0.02)
    assert bd_net["baseline_cost"] == pytest.approx(9600.0, abs=0.02)
    assert bd_net["operating_cost"] == pytest.approx(9600.0, abs=0.02)
    assert bd_net["recomputed_revenue"] == pytest.approx(-9600.0, abs=0.02)

    bd_inc = trace.dispatch_breakdown(
        r_inc, load, buy, sell, dt=1.0, demand_rate=30, month_index=month_index)
    assert bd_inc["match"] and bd_inc["revenue_basis"] == "incremental"
    assert bd_inc["recomputed_revenue"] == pytest.approx(0.0, abs=0.02)
    assert bd_inc["baseline_cost"] == pytest.approx(bd_inc["operating_cost"], abs=0.02)


def test_dispatch_breakdown_counts_demand_rate_without_limit():
    # v3.2.31fix: demand_rate 非 0 时也要建 peak 变量；原实现只认 demand_limit，
    # 只给 demand_rate 的调用方需量费静默为 0（收益被高估）。
    load = np.full(8, 20.0)
    buy = np.full(8, 0.30)
    sell = np.zeros(8)
    r = dispatch.optimal_dispatch_lp(
        load, buy, sell, batt_kwh=10, Pmax=5, eta_c=0.95, eta_d=0.95,
        soc_min=0.05, soc_max=0.95, soc_init=0.5, dt=1.0, demand_rate=30.0,
    )
    assert r["feasible"]
    assert r["demand_enabled"] is True
    assert r["demand_cost"] > 0.0
    assert r["demand_cost"] == pytest.approx(r["peak_demand"] * 30.0, abs=0.05)
    bd = trace.dispatch_breakdown(r, load, buy, sell, dt=1.0, demand_rate=30.0)
    assert bd["match"]
    assert bd["demand_enabled"] is True
    assert bd["demand_cost"] == pytest.approx(r["demand_cost"], abs=0.05)


def test_dispatch_breakdown_with_transformer_constraint_reconciles():
    load = np.full(8, 100.0)
    buy = np.full(8, 0.30)
    sell = np.zeros(8)
    r = dispatch.optimal_dispatch_lp(
        load, buy, sell, batt_kwh=100, Pmax=50, eta_c=0.95, eta_d=0.95,
        soc_min=0.05, soc_max=0.95, soc_init=0.5, dt=1.0,
        transformer_capacity=110.0,
    )
    assert r["feasible"]
    net = load + np.asarray(r["ch"]) - np.asarray(r["dis"])
    assert float(net.max()) <= 110.0 + 1e-4
    bd = trace.dispatch_breakdown(r, load, buy, sell, dt=1.0)
    assert bd["match"]
    assert bd["recomputed_revenue"] == pytest.approx(r["revenue"], abs=0.02)


def test_dispatch_breakdown_graceful_on_infeasible_empty_and_malformed():
    buy = np.ones(4)
    sell = np.zeros(4)

    infeasible = trace.dispatch_breakdown(
        {"feasible": False, "message": "infeasible"}, np.ones(4), buy, sell)
    assert infeasible["feasible"] is False
    assert infeasible["status"] == "infeasible"
    assert infeasible["match"] is False

    empty = trace.dispatch_breakdown(
        {"feasible": True, "ch": [], "dis": [], "revenue": 0.0}, [], [], [])
    assert empty["feasible"] is False
    assert empty["status"] == "empty"
    assert empty["match"] is False

    malformed = trace.dispatch_breakdown(
        {"feasible": True, "ch": [1.0, 2.0], "dis": [1.0], "revenue": 0.0},
        np.ones(2), np.ones(2), np.ones(2))
    assert malformed["status"] == "invalid_shape"
    assert malformed["match"] is False

    nonfinite = trace.dispatch_breakdown(
        {"feasible": True, "ch": [0.0, 0.0], "dis": [0.0, 0.0]},
        [1.0, np.nan], [1.0, 1.0], [1.0, 1.0])
    assert nonfinite["status"] == "non_finite"
    assert nonfinite["match"] is False

    missing = trace.dispatch_breakdown(
        {"feasible": True, "ch": [0.0, 0.0], "dis": [0.0, 0.0]},
        [10.0, 10.0], [0.5, 0.5], [0.2, 0.2], dt=1.0)
    assert missing["verification_status"] == "missing_reported"
    assert missing["match"] is False


def test_milp_replacement_years_1_based_and_boundary_policy():
    assert milp._replacement_years(96, 25) == [8, 16, 24]
    assert milp._replacement_years(300, 25) == []
    assert milp._replacement_years(24, 5) == [2, 4]
    assert milp._replacement_years(12, 1) == []
    assert milp._replacement_years(0, 25) == []


@pytest.mark.parametrize(
    ("lifecycle", "cell_months", "cell_years", "pack_years"),
    [
        (5, 24, [2, 4], []),
        (25, 96, [8, 16, 24], []),
        (30, 96, [8, 16, 24], [25]),
    ],
)
def test_milp_replacement_cost_multiple_events_handcalc(
    lifecycle, cell_months, cell_years, pack_years,
):
    r = _solve_flat_device(lifecycle, cell_months)
    assert r.status in ("optimal", "feasible")
    # 无套利时最优解不操作电池，目标值 = -初始投资 - 各更换年折现成本。
    price, discount = 1000.0, 0.1
    expected = -price
    expected -= 0.6 * price * sum(1.0 / ((1.0 + discount) ** y) for y in cell_years)
    expected -= price * sum(1.0 / ((1.0 + discount) ** y) for y in pack_years)
    assert r.objective == pytest.approx(expected, rel=1e-6, abs=1e-4)


def test_segment_periods_normalizes_aliases_merges_overlap_and_labels_flat():
    segs = periods._segment_periods([
        (0, 8, "valley"),
        {"start": "06:00", "end": "12:00", "type": "deep_valley"},
        (12, 14, "peak"),
    ])
    assert [(s["type"], s["start"], s["end"], s["label"]) for s in segs] == [
        ("charge", 0.0, 12.0, "充电1"),
        ("discharge", 12.0, 14.0, "放电1"),
    ]
    flat = periods._segment_periods([(8, 12, "flat")])
    assert len(flat) == 1
    assert flat[0]["label"] == "平段"
    assert flat[0]["type"] == "flat"

    with pytest.raises(ValueError, match="重叠"):
        periods._segment_periods([(0, 8, "valley"), (6, 12, "peak")])


def test_segment_periods_matches_core_and_avoids_double_counting_area():
    canonical = [
        {"start": 22.0, "end": 6.0, "type": "charge"},
        {"start": 10.0, "end": 12.0, "type": "discharge"},
    ]
    alg = periods._segment_periods(canonical)
    core = core_segment_periods(canonical)
    sig = lambda rows: [
        (s["type"], round(float(s["start"]), 4), round(float(s["end"]), 4), s["label"])
        for s in rows
    ]
    assert sig(alg) == sig(core)
    assert sig(alg) == [("charge", 22.0, 6.0, "充电1"), ("discharge", 10.0, 12.0, "放电1")]

    times = [f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 15, 30, 45)]
    load = np.full((1, 96), 100.0)
    overlapping = [(0, 8, "valley"), (6, 12, "deep_valley"), (14, 16, "peak")]
    charge, discharge = spaces.compute_daily_spaces(
        load, times, overlapping, billing={"value": 200.0}, mode="A")
    # 合并成 0-12h 充电（12×100=1200），若重复计面积会得到 1400。
    assert float(charge[0]) == pytest.approx(1200.0, abs=1e-6)
    assert float(discharge[0]) == pytest.approx(200.0, abs=1e-6)
