# -*- coding: utf-8 -*-
"""算法层性能基准（v3.2.11）。

用法：python tools/bench_algorithms.py [--rounds 3]

量的是常用规模的耗时（365×96 负荷 / 8760 点全年 / 96 点单日）：
  periods_to_price_series(8760) / compute_segmented_spaces(365×96)
  compute_daily_spaces(365×96) / simulate_daily_dispatch(365×96)
  greedy_dispatch_annual(8760) / optimal_dispatch_lp(96)
  loadgen 30×96 / diagnostics 30×96
每项跑 rounds 遍取最小值。
"""
import argparse
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "algorithms"))

import periods      # noqa: E402
import spaces       # noqa: E402
import dispatch     # noqa: E402
import loadgen      # noqa: E402
import diagnostics  # noqa: E402

RAW = [(0, 8, "valley"), (8, 11, "flat"), (11, 14, "valley"),
       (14, 16, "flat"), (16, 23, "peak"), (23, 24, "flat")]
N = 96
LAB = [f"{i * 15 // 60:02d}:{i * 15 % 60:02d}" for i in range(N)]
SEGS = periods._segment_periods(RAW)
rng = np.random.RandomState(0)
LOAD365 = rng.rand(365, N) * 300 + 200
BIGLAB = LAB * 91
BUY = np.where(np.arange(N) < 32, 0.3, np.where(np.arange(N) < 64, 0.65, 1.1))
SELL = BUY * 0.35


def tmin(fn, rounds):
    best = 1e9
    for _ in range(rounds):
        t0 = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t0)
    return best * 1000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=3)
    a = ap.parse_args()
    r = max(1, a.rounds)

    rows = [
        ("periods_to_price_series(8760 标签)", lambda: periods.periods_to_price_series(
            BIGLAB, {"valley": [("00:00", "08:00")], "peak": [("16:00", "22:00")]},
            {"valley": 0.3, "peak": 1.1})),
        ("compute_segmented_spaces(365×96 A)", lambda: spaces.compute_segmented_spaces(
            LOAD365, LAB, SEGS, billing={"value": 800.0}, mode="A")),
        ("compute_daily_spaces(365×96 A)", lambda: spaces.compute_daily_spaces(
            LOAD365, LAB, RAW, billing={"value": 800.0}, mode="A")),
        ("simulate_daily_dispatch(365×96)", lambda: dispatch.simulate_daily_dispatch(
            LOAD365, LAB, RAW, 500, 200)),
        ("greedy_dispatch_annual(8760)", lambda: dispatch.greedy_dispatch_annual(
            LOAD365.ravel())),
        ("optimal_dispatch_lp(96)", lambda: dispatch.optimal_dispatch_lp(
            LOAD365[0], BUY, SELL, batt_kwh=1000, Pmax=500)),
        ("loadgen 30 天×96", lambda: loadgen._generate_load_profile(
            "电子制造", 12000, 900, 30, 96, seed=42)),
        ("diagnostics 30×96", lambda: diagnostics.analyze_load_fingerprint(
            LOAD365[:30], [f"2026-01-{d + 1:02d}" for d in range(30)], LAB)),
    ]
    print(f"{'项':44s} {'ms':>10s}")
    print("-" * 60)
    for name, fn in rows:
        print(f"{name:44s} {tmin(fn, r):10.2f}")
    print("-" * 60)
    print(f"（每项取 {r} 遍最小值；python {sys.version.split()[0]}）")


if __name__ == "__main__":
    main()
