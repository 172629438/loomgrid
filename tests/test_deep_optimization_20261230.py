# -*- coding: utf-8 -*-
"""深度优化回归（2026-12-30）：LP 优先精确加速 / 价格序列向量化 / CLI 扩展。"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'tools' / 'loomgrid_cli.py'


def _cli(*args):
    proc = subprocess.run(
        [sys.executable, str(CLI), *map(str, args)],
        cwd=str(ROOT), capture_output=True, text=True, encoding='utf-8',
    )
    return proc


@pytest.mark.parametrize('case', ['tou', 'sell_gt_buy', 'monthly_demand', 'negative_price'])
def test_lp_first_matches_full_milp(case, monkeypatch):
    from algorithms import dispatch

    if case == 'tou':
        T = 96
        h = np.arange(T) * 0.25
        load = 300 + 100 * np.sin(h / 24 * 2 * np.pi)
        buy = np.where(h < 8, 0.3, np.where(h < 16, 0.65, 1.1))
        sell = buy * 0.35
        kw = dict(batt_kwh=500, Pmax=250)
    elif case == 'sell_gt_buy':
        T = 8
        load = np.full(T, 20.0)
        buy = np.full(T, 0.30)
        sell = np.full(T, 0.60)
        kw = dict(batt_kwh=100, Pmax=50, eta_c=1.0, eta_d=1.0,
                  soc_min=0.0, soc_max=1.0, soc_init=0.5, dt=1.0)
    elif case == 'monthly_demand':
        load = np.array([100.0] * 48 + [200.0] * 48)
        buy = np.full(96, 0.5); sell = np.zeros(96)
        kw = dict(batt_kwh=100, Pmax=50, dt=1.0, demand_limit=300,
                  demand_rate=30, month_index=[1] * 48 + [2] * 48)
    else:
        T = 24
        load = np.full(T, 100.0)
        buy = np.full(T, -0.1); sell = np.full(T, -0.2)
        kw = dict(batt_kwh=100, Pmax=50, dt=1.0)

    fast = dispatch.optimal_dispatch_lp(load, buy, sell, **kw)
    monkeypatch.setattr(dispatch, '_FORCE_MILP', True)
    full = dispatch.optimal_dispatch_lp(load, buy, sell, **kw)
    monkeypatch.setattr(dispatch, '_FORCE_MILP', False)
    assert fast['feasible'] == full['feasible']
    assert fast['optimal'] and full['optimal']
    assert fast['revenue'] == pytest.approx(full['revenue'], abs=0.02)
    if fast['feasible']:
        assert float(np.minimum(fast['ch'], fast['dis']).max()) <= 1e-6
        assert float(np.minimum(fast['grid_in'], fast['grid_out']).max()) <= 1e-6


def test_price_series_index_vectorized_matches_timestamp_math():
    from algorithms.periods import periods_to_price_series

    labels = ['00:00', '08:00', '16:00', '23:45', '24:00']
    buy, kind = periods_to_price_series(
        labels, {'充电': [('00:00', '08:00')], '放电': [('16:00', '24:00')]},
        {'充电': 0.3, '放电': 1.1}, date_str='2025-03-01',
    )
    expect = [pd.Timestamp('2025-03-01') + pd.Timedelta(minutes=m)
              for m in (0, 480, 960, 1425, 1440)]
    assert list(buy.index) == expect
    # 区间左闭右开：24:00 是当天终点边界，不属于 16:00–24:00 这段，落到 default。
    assert buy.tolist() == pytest.approx([0.3, 0.0, 1.1, 1.1, 0.0])
    assert kind.tolist() == ['充电', 'flat', '放电', '放电', 'flat']


def test_promax_demand_series_vectorized_matches_loop():
    from pro_max.analysis.demand import load_array_to_series

    arr = np.array([[10.0, 20.0], [30.0, 40.0]])
    got = load_array_to_series(arr, ['00:00', '00:15'], ['2026-01-02', '2026-01-01'])
    assert got.index.name == 'timestamp'
    assert got.tolist() == [30.0, 40.0, 10.0, 20.0]
    assert got.index[0] == pd.Timestamp('2026-01-01 00:00')
    mw = load_array_to_series(arr, ['00:00', '00:15'], ['2026-01-01', '2026-01-02'], power_unit='MW')
    assert mw.tolist() == [10000.0, 20000.0, 30000.0, 40000.0]
    with pytest.raises(ValueError):
        load_array_to_series(arr, ['00:00'], ['2026-01-01', '2026-01-02'])


def test_promax_demand_price_series_handles_24h():
    from pro_max.analysis.demand import periods_to_price_series

    prices, kinds = periods_to_price_series(
        ['23:45', '24:00'], {'充电': [('00:00', '08:00')]}, default_price=0.7,
    )
    assert prices.index[1] == pd.Timestamp('2025-01-02 00:00')
    assert prices.tolist() == [0.7, 0.7]
    assert kinds.tolist() == ['flat', 'flat']


def test_cli_sweep_sensitivity_trace_npv(tmp_path):
    case = tmp_path / 'case.json'
    p = _cli('demo', case)
    assert p.returncode == 0, p.stderr

    p = _cli('sweep', case, '--capacities', '500,1000')
    assert p.returncode == 0, p.stderr
    sw = json.loads(p.stdout)
    assert [r['capacity'] for r in sw['rows']] == [500.0, 1000.0]
    assert 'pareto_indices' in sw

    p = _cli('sensitivity', case, '--n', '5')
    assert p.returncode == 0, p.stderr
    sens = json.loads(p.stdout)
    assert sens['tornado']['base'] > 0
    assert len(sens['tornado']['rows']) == 5
    assert sens['monte_carlo']['n'] == 5
    assert 'p90' in sens['monte_carlo']

    p = _cli('trace', case)
    assert p.returncode == 0, p.stderr
    bd = json.loads(p.stdout)
    assert bd['match'] is True and bd['recomputed_revenue'] == pytest.approx(981.0, abs=0.02)

    p = _cli('npv', '--cashflow', '200000', '--investment', '1000000',
             '--life', '10', '--discount', '0.08', '--degradation', '0')
    assert p.returncode == 0, p.stderr
    npv = json.loads(p.stdout)
    assert npv['npv'] == pytest.approx(342016.2798, abs=0.01)
    assert len(npv['rows']) == 10


def test_cli_batch_headless_pro(tmp_path):
    sample = ROOT / 'samples' / '示例_宽表.xlsx'
    assert sample.is_file()
    out = tmp_path / 'batch_out'
    p = _cli('batch', 'pro', sample, '--out', out, '--workers', '1')
    assert p.returncode == 0, p.stderr[-800:]
    summary = json.loads(p.stdout)
    assert summary['charts'] >= 1
    assert Path(summary['report']).is_file()
    assert any(out.glob('*.png'))


def test_demand_charge_sums_monthly_maxima_not_global_peak():
    """跨月数据：基本电费 = 各月最大需量之和 × 单价，旧实现只算全局最大月。"""
    from pro_max.analysis.demand import DemandConfig, calc_demand, calc_demand_charge

    idx = pd.date_range('2026-01-31 23:00', periods=8, freq='15min')
    power = pd.Series([10.0, 20.0, 100.0, 30.0, 300.0, 50.0, 40.0, 20.0], index=idx)
    result = calc_demand(power, DemandConfig(window_minutes=15, window_type='sliding', demand_price=40))
    assert float(result.monthly_max.iloc[0]) == 100.0
    assert float(result.monthly_max.iloc[1]) == 300.0
    charge = calc_demand_charge(result)
    assert charge['monthly_max_sum_kw'] == 400.0
    assert charge['demand_charge'] == 16000.0
