# -*- coding: utf-8 -*-
"""v0.6.1 性能批（P-opt）的三条回归：MILP 缓存命中不就地改、调度器 inflight、inspect 缓存。"""
from __future__ import annotations

import os
import time

import pandas as pd


def test_milp_cache_hit_returns_copy_and_keeps_stored_time(monkeypatch):
    from algorithms.milp import MilpResult
    from pro_max.analysis import compute_cache as cc

    df = pd.DataFrame({"consume": [10.0, 20.0], "produce": [0.0, 0.0]})
    calls = {"n": 0}

    def fake_run(d, config, *, dt=None):
        calls["n"] += 1
        return MilpResult(status="optimal", solve_time_s=5.0, objective=1.0)

    monkeypatch.setattr(cc, "_run_milp_with_timeout", fake_run)
    cc._milp_cache.clear()
    try:
        first = cc._cached_milp_solve(df, None)
        second = cc._cached_milp_solve(df, None)
        assert first is not second
        assert first.solve_time_s == 5.0
        assert second.solve_time_s == 0.0
        fp = cc._data_fingerprint(df, None, None)
        assert cc._milp_cache[fp].solve_time_s == 5.0  # 存着的那份不被命中改写
        assert calls["n"] == 1
    finally:
        cc._milp_cache.clear()


def test_group_scheduler_inflight_counts_jobs():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from pro.imaging.group_scheduler import GroupScheduler

    sched = GroupScheduler()
    try:
        assert sched.inflight == 0
        sched.request(0, ("fp",), lambda cancelled: None)
        assert sched.inflight == 1
        sched.reset()
        assert sched.inflight == 0
    finally:
        sched.shutdown()
    assert app is not None


def test_inspect_caches_by_file_version(tmp_path, monkeypatch):
    from api import routes_ingest as ri

    path = tmp_path / "load.xlsx"
    pd.DataFrame({"时间": ["00:00", "00:15"], "负荷": [1.0, 2.0]}).to_excel(
        path, index=False)

    monkeypatch.setattr(ri, "_path_allowed", lambda _p: True)
    ri._INSPECT_CACHE.clear()
    try:
        first = ri.inspect({"path": str(path)})
        second = ri.inspect({"path": str(path)})
        assert first.get("ok") is True
        assert first == second
        assert first is not second  # 缓存返回的是深拷贝

        later = time.time() + 5
        pd.DataFrame({"时间": ["00:00"], "负荷": [9.0]}).to_excel(path, index=False)
        os.utime(path, (later, later))
        third = ri.inspect({"path": str(path)})
        assert third != first  # 文件版本变了 → 缓存失效重读
    finally:
        ri._INSPECT_CACHE.clear()
