# -*- coding: utf-8 -*-
"""GPT 写代码批 2（algorithms：dispatch / milp / finance / battery）落地后的锁测 —— 2026-12-26。

ALG-01 bridge 保留日内时间戳（原来全写同一天 → dt 推不出来）/
ALG-02 NaN 负荷不调度但 SOC 必须延续（原来留 0 → 虚假归零）/
ALG-04 IRR 有效域 rate > -1（原来可能收敛到 < -100% 的伪根）/
ALG-06 效率有效域（原来静默替换/除零）/
ALG-07 rainflow 转折点方向比较（原来乘法下溢漏计）/
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

LABELS24 = ['%02d:00' % h for h in range(24)]


def test_alg01_bridge_keeps_intraday_timestamps():
    """BRIDGE 的 datetime 必须带日内时刻，否则自动 dt 推不出来。"""
    from algorithms.milp import bridge_ultra_to_milp

    monthly = {
        '2026-07': {
            'load_array': np.full((1, 4), 100.0),
            'time_labels': ['00:00', '06:00', '12:00', '18:00'],
            'date_labels': ['2026-07-01'],
        }
    }
    df = bridge_ultra_to_milp(monthly)
    assert len(df) == 4
    assert df['datetime'].nunique() == 4
    assert df['datetime'].iloc[0] == pd.Timestamp('2026-07-01 00:00:00')
    assert df['datetime'].iloc[1] == pd.Timestamp('2026-07-01 06:00:00')
    assert df['datetime'].iloc[3] == pd.Timestamp('2026-07-01 18:00:00')


def test_alg02_nan_load_keeps_soc_trajectory():
    """NaN 负荷 → 这一步不调度，但 SOC 轨迹必须延续（不能掉到 0）。"""
    from algorithms.dispatch import simulate_daily_dispatch

    load = np.full((1, 24), 100.0)
    load[0, 0] = np.nan
    # v0.6.1(A-07)：simulate 默认 initial_soc 与 DispatchParams 对齐为 0.5；本用例钉 0.2 的轨迹语义
    r = simulate_daily_dispatch(load, LABELS24, [], capacity_kwh=500, power_kw=100, initial_soc=0.2)
    traj = r['soc_trajectory'][0]
    assert traj[0] == pytest.approx(20.0)
    assert traj[1] == pytest.approx(20.0)  # 旧实现这里留 0
    assert traj[-1] == pytest.approx(20.0)


def test_alg04_irr_stays_in_valid_domain():
    """Newton 不收敛时兜底也必须在 (-100%, +∞) 内，不能返回 <-100% 的伪根。"""
    from algorithms.finance import calc_irr

    r = calc_irr(investment=1e12, annual_cashflow=1.0)
    assert r is None or r > -100.0
    # 正常可解场景仍应给出正收益
    ok = calc_irr(investment=100.0, annual_cashflow=20.0, project_life=10, degradation=0.0)
    assert ok is not None and ok > 0


def test_alg06_efficiency_domain_rejects_bad_values():
    """效率必须在 (0, 1] 内；0 / 越界不得静默当 0.9 用。"""
    from algorithms.dispatch import optimal_dispatch_lp, simulate_daily_dispatch

    load = np.full((1, 24), 100.0)
    with pytest.raises(ValueError):
        simulate_daily_dispatch(load, LABELS24, [], capacity_kwh=500, power_kw=100, efficiency=0.0)
    with pytest.raises(ValueError):
        simulate_daily_dispatch(load, LABELS24, [], capacity_kwh=500, power_kw=100, efficiency=1.2)
    with pytest.raises(ValueError):
        optimal_dispatch_lp(load[0], np.full(24, 1.0), np.full(24, 0.4), eta_c=0.0)
    with pytest.raises(ValueError):
        optimal_dispatch_lp(load[0], np.full(24, 1.0), np.full(24, 0.4), eta_d=1.5)


def test_alg07_turning_points_underflow():
    """极小幅值下乘法会下溢成 0，方向比较仍须认出转折点。"""
    from algorithms.battery import _turning_points

    tp = _turning_points([0.0, 1e-200, 0.0])
    assert tp == [0.0, 1e-200, 0.0]
    # 单调序列不应产生多余转折点
    assert _turning_points([1.0, 2.0, 3.0]) == [1.0, 3.0]
    # 常规峰谷仍正常
    assert _turning_points([0.0, 5.0, 1.0, 4.0, 0.0]) == [0.0, 5.0, 1.0, 4.0, 0.0]
