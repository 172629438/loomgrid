# -*- coding: utf-8 -*-
"""v0.6.1 T-11：pro_max.plot.ultra_plot._calc_sliding_window_demand 手算锚点。

该函数此前在 CI 零覆盖（超测 28%，整个函数体没执行）。这里用两三个能心算的小样本钉住：
  · 15 分钟区间平均功率、30 分钟滑窗：max = 150
  · 含 NaN 的窗口不参评：max = 100
  · 窗宽非法 → ValueError
"""
from __future__ import annotations

import numpy as np
import pytest


def _fn():
    from pro_max.plot.ultra_plot import _calc_sliding_window_demand
    return _calc_sliding_window_demand


LABELS = ['00:00', '00:15', '00:30', '00:45']


def test_sliding_window_handcalc_basic():
    load = np.array([[100.0, 200.0, 100.0, 0.0]])
    mx, daily = _fn()(load, LABELS, window_minutes=30)
    # [0,30]: (100*15+200*15)/30=150 ; [15,45]: 150 ; [30,60]: 50
    assert mx == pytest.approx(150.0)
    assert daily[0] == pytest.approx(150.0)


def test_sliding_window_handcalc_nan_excluded():
    load = np.array([[100.0, np.nan, 100.0, 100.0]])
    mx, daily = _fn()(load, LABELS, window_minutes=15)
    # 含 NaN 的区间窗 [15,30] 被剔除，其余 100
    assert mx == pytest.approx(100.0)
    assert daily[0] == pytest.approx(100.0)


def test_sliding_window_invalid_window():
    load = np.array([[100.0, 100.0, 100.0, 100.0]])
    with pytest.raises(ValueError):
        _fn()(load, LABELS, window_minutes=0)


def test_sliding_window_two_points_one_full_window():
    # 两个 15 分钟区间：最后区间沿用前间隔 → 日长 30 分钟，30 分钟窗刚好完整 → 100
    load = np.array([[100.0, 100.0]])
    mx, _ = _fn()(load, ['00:00', '00:15'], window_minutes=30)
    assert mx == pytest.approx(100.0)
