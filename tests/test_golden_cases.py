# -*- coding: utf-8 -*-
"""K7 golden cases：可手算的小规模算例（GPT review-16 建议的「golden cases」）。"""
from __future__ import annotations

import unittest

import numpy as np

from algorithms import dispatch


class GreedyGoldenCase(unittest.TestCase):
    """greedy_dispatch_annual：PV 余电充电 + 缺额放电（eta=1，手算）。"""

    def test_pv_charge_discharge_handcalc(self):
        load = np.array([50.0, 50.0, 50.0, 50.0])
        pv = np.array([100.0, 100.0, 0.0, 0.0])

        r = dispatch.greedy_dispatch_annual(
            load, pv, batt_kwh=100.0, c_rate=1.0, eta_roundtrip=1.0,
            soc_init_frac=0.5, soc_min_frac=0.1, soc_max_frac=0.95, dt_hours=1.0,
        )

        # t0: 余 50 → 充 45 到 SOC 95（弃 5）；t1: SOC 满 → 弃 50（共 55）
        # t2: 缺 50，SOC 95→45；t3: 缺 50，SOC 45→10（放 35），缺 15 从电网买
        self.assertAlmostEqual(r["total_import"], 15.0, places=6)
        self.assertAlmostEqual(r["total_curtail"], 55.0, places=6)
        self.assertAlmostEqual(r["direct_use"], 100.0, places=6)
        self.assertAlmostEqual(r["total_gen"], 200.0, places=6)
        self.assertAlmostEqual(r["total_load"], 200.0, places=6)
        self.assertAlmostEqual(float(r["soc"][-1]), 10.0, places=6)

        # 能量守恒：发电 = 直供 + 弃电 + 充电
        self.assertAlmostEqual(
            r["total_gen"],
            r["direct_use"] + r["total_curtail"] + float(np.sum(r["bess_charge"])) * 1.0,
            places=6,
        )

    def test_split_efficiency_golden(self):
        """K7 split：eta_charge=0.81 充电 → SOC 从 50 到 95 需 ch=55.5556（手算）。"""
        load = np.array([0.0, 0.0])
        pv = np.array([100.0, 0.0])

        r = dispatch.greedy_dispatch_annual(
            load, pv, batt_kwh=100.0, c_rate=1.0,
            eta_charge=0.81, eta_discharge=0.9,
            soc_init_frac=0.5, soc_min_frac=0.1, soc_max_frac=0.95, dt_hours=1.0,
        )

        self.assertAlmostEqual(float(r["soc"][-1]), 95.0, places=4)
        self.assertAlmostEqual(float(r["bess_charge"][0]), (95.0 - 50.0) / 0.81, places=4)
        self.assertAlmostEqual(float(r["total_curtail"]), 100.0 - (95.0 - 50.0) / 0.81, places=4)


class LpGoldenCase(unittest.TestCase):
    """optimal_dispatch_lp：两段电价，手算收益 35 元。"""

    def test_two_price_arbitrage_handcalc(self):
        load = np.full(4, 100.0)
        buy = np.array([0.3, 0.3, 1.0, 1.0])
        sell = np.zeros(4)

        r = dispatch.optimal_dispatch_lp(
            load, buy, sell, batt_kwh=100.0, Pmax=50.0,
            eta_c=1.0, eta_d=1.0, soc_min=0.0, soc_max=1.0,
            soc_init=0.5, dt=1.0,
        )

        self.assertTrue(r.get("feasible"), r.get("message"))
        # 基线 4×100 度电 = 260 元；套利：充 50 度 @0.3=15，放 50 度 @1.0=50 → 省 35
        self.assertAlmostEqual(r["revenue"], 35.0, places=4)


if __name__ == "__main__":
    unittest.main()
