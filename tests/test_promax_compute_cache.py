# -*- coding: utf-8 -*-
"""6 个性能 helper 迁移的回归（2026-12-26）：计算缓存 / 数据指纹 / MILP 超时与缓存。"""
from __future__ import annotations

import numpy as np

from pro_max.analysis import compute_cache as cc


def test_compute_cache_key_is_stable_and_sensitive():
    a = np.arange(96.0).reshape(1, 96)
    assert cc._compute_cache_key(a) == cc._compute_cache_key(a.copy())
    b = a * 2
    assert cc._compute_cache_key(a) != cc._compute_cache_key(b)


def test_get_or_compute_caches_and_invalidates():
    cc._invalidate_compute_cache()
    calls = {"n": 0}

    def make():
        calls["n"] += 1
        return 42

    key = cc._compute_cache_key(np.zeros((2, 4)))
    assert cc._get_or_compute(key, "stage1", make) == 42
    assert cc._get_or_compute(key, "stage1", make) == 42
    assert calls["n"] == 1
    # force 重算
    assert cc._get_or_compute(key, "stage1", make, force=True) == 42
    assert calls["n"] == 2
    cc._invalidate_compute_cache()
    cc._get_or_compute(key, "stage1", make)
    assert calls["n"] == 3


def test_data_fingerprint_changes_with_config():
    import pandas as pd

    from pro_max.analysis.dispatch import algo

    m = algo("milp")
    df = pd.DataFrame({"consume": [1.0, 2.0, 3.0], "produce": [0.0, 0.0, 0.0]})
    c1 = m.MilpConfig(devices=[m.MilpDevice(capacity=100.0, max_c_rate=0.5, price=1000.0)])
    c2 = m.MilpConfig(
        devices=[m.MilpDevice(capacity=100.0, max_c_rate=0.5, price=1000.0)],
        lifecycle=30,
    )

    assert cc._data_fingerprint(df, c1) != cc._data_fingerprint(df, c2)
    assert cc._data_fingerprint(df, c1) == cc._data_fingerprint(df.copy(), c1)


def test_cached_milp_solve_uses_cache(monkeypatch):
    import pandas as pd

    from pro_max.analysis.dispatch import algo

    m = algo("milp")
    df = pd.DataFrame({"consume": [1.0, 2.0, 3.0], "produce": [0.0, 0.0, 0.0]})
    config = m.MilpConfig(devices=[m.MilpDevice(capacity=100.0, max_c_rate=0.5, price=1000.0)])

    calls = {"n": 0}

    def fake(df_, cfg, timeout_s=cc.MILP_TIMEOUT_S, *, dt=None):
        calls["n"] += 1
        return m.MilpResult(status="optimal", capacity_kwh=99.0, solve_time_s=1.5)

    monkeypatch.setattr(cc, "_run_milp_with_timeout", fake)
    cc._milp_cache.clear()

    r1 = cc._cached_milp_solve(df, config, dt=0.25)
    assert calls["n"] == 1
    assert r1.capacity_kwh == 99.0

    r2 = cc._cached_milp_solve(df.copy(), config, dt=0.25)
    assert calls["n"] == 1  # 命中缓存，没有重新求解
    assert r2.solve_time_s == 0.0
