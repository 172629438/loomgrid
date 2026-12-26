# -*- coding: utf-8 -*-
"""GPT 写代码批 5（plotting：curves / fonts / naming）落地后的锁测 —— 2026-12-26。

PLT-01 偶数窗口移动平均长度必须等于输入长度；小 n 也要出移动平均 /
PLT-02 Windows 保留名（含多扩展名/尾点/截断后）必须清洗 /
PLT-04 全 NaN 列求均值不出空切片告警 /
PLT-06 fonts.__all__ 不能是嵌套元组 /
PLT-08 降采样索引：n<=target 返回 None。
"""
from __future__ import annotations

import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def test_plt01_smooth_even_window_keeps_length():
    from plotting.curves import _smooth_edge_safe

    y = np.arange(10.0)
    assert len(_smooth_edge_safe(y, 2)) == 10
    assert len(_smooth_edge_safe(y, 4)) == 10
    assert len(_smooth_edge_safe(y, 3)) == 10


def test_plt01_moving_avg_small_n_still_generated():
    from plotting.curves import _compute_fits

    x = np.arange(6)
    y = np.tile(np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0]), (2, 1))
    res = _compute_fits(x, y, ['moving_avg'])
    assert 'moving_avg' in res
    assert len(res['moving_avg'][0]) == 6


def test_plt02_sanitize_name_windows_rules():
    from plotting.naming import _WINDOWS_RESERVED_NAMES, _sanitize_name

    s = _sanitize_name('CON.txt')
    assert s.split('.')[0].upper() not in _WINDOWS_RESERVED_NAMES
    # 尾点/尾空格必须清掉（Windows 会悄悄吃掉结尾的点）
    assert not _sanitize_name('name...').endswith('.')
    assert not _sanitize_name('name   ').endswith(' ')
    assert not _sanitize_name('x' * 100).endswith('.')
    assert len(_sanitize_name('x' * 100)) <= 50


def test_plt04_finite_column_mean_all_nan_column():
    from plotting.curves import _finite_column_mean

    y = np.array([[np.nan, 1.0], [np.nan, 3.0]])
    m = _finite_column_mean(y)
    assert np.isnan(m[0])
    assert m[1] == 2.0


def test_plt06_fonts_all_is_flat():
    from plotting import fonts

    assert all(isinstance(x, str) for x in fonts.__all__)


def test_plt08_downsample_indices():
    from plotting.curves import _downsample_indices

    assert _downsample_indices(10, 500) is None
    idx = _downsample_indices(1000, 500)
    assert idx is not None and len(idx) == 500
    assert idx[0] == 0 and idx[-1] == 999
