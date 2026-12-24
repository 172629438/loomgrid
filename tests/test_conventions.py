from __future__ import annotations

import inspect
import unittest

import numpy as np

from algorithms import dispatch
from core.conventions import CHOICES, CONVENTIONS_VERSION, Conventions


class ConventionsDefaultsTests(unittest.TestCase):
    def test_defaults_match_decisions_table(self):
        c = Conventions()
        expected = {
            "revenue_basis": "incremental",
            "sample_semantics": "interval_average",
            "timestamp_position": "start",
            "space_mode": "geometric",
            "demand_policy": "strict",
            "demand_window_minutes": 15,
            "midnight_24_belongs_to": "auto",
            "cycle_metric": "efc",
            "efc_capacity_basis": "rated",
            "efficiency_mode": "roundtrip",
            "eta_roundtrip": 0.90,
            "eta_charge": None,
            "eta_discharge": None,
            "capacity_basis": "active_kw",
            "capacity_kw": None,
            "transformer_kva": None,
            "power_factor": 0.9,
            "allow_export": False,
            "export_limit_kw": 0.0,
            "export_price": None,
            "negative_price_policy": "allow",
        }

        self.assertEqual(c.to_dict(), expected)

    def test_choice_defaults_are_first(self):
        c = Conventions()

        for field, choices in CHOICES.items():
            self.assertEqual(getattr(c, field), choices[0], field)

    def test_invalid_choice_raises(self):
        with self.assertRaises(ValueError):
            Conventions(revenue_basis="bogus")

        with self.assertRaises(ValueError):
            Conventions(negative_price_policy="drop")

    def test_split_requires_both_etas(self):
        with self.assertRaises(ValueError):
            Conventions(efficiency_mode="split")

        c = Conventions(
            efficiency_mode="split",
            eta_charge=0.95,
            eta_discharge=0.95,
        )
        self.assertEqual(c.efficiency_mode, "split")

    def test_eta_bounds(self):
        with self.assertRaises(ValueError):
            Conventions(eta_roundtrip=0)

        with self.assertRaises(ValueError):
            Conventions(eta_charge=1.5)

        with self.assertRaises(ValueError):
            Conventions(power_factor=0)

        with self.assertRaises(ValueError):
            Conventions(demand_window_minutes=0)

        with self.assertRaises(ValueError):
            Conventions(export_limit_kw=-1)

    def test_replace_returns_new_instance(self):
        c = Conventions()
        c2 = c.replace(revenue_basis="net")

        self.assertEqual(c.revenue_basis, "incremental")
        self.assertEqual(c2.revenue_basis, "net")
        self.assertEqual(c2.eta_roundtrip, c.eta_roundtrip)

    def test_version_constant(self):
        self.assertTrue(CONVENTIONS_VERSION)


class K1WiringTests(unittest.TestCase):
    def test_dispatch_default_matches_conventions(self):
        sig = inspect.signature(dispatch.optimal_dispatch_lp)

        self.assertEqual(
            sig.parameters["revenue_basis"].default,
            Conventions().revenue_basis,
        )


class K7EfficiencyTests(unittest.TestCase):
    def test_greedy_split_equals_roundtrip_sqrt(self):
        load = np.full(96, 100.0)

        with_roundtrip = dispatch.greedy_dispatch_annual(
            load,
            batt_kwh=100.0,
            c_rate=0.5,
            eta_roundtrip=0.9025,
            dt_hours=0.25,
        )
        with_split = dispatch.greedy_dispatch_annual(
            load,
            batt_kwh=100.0,
            c_rate=0.5,
            eta_charge=0.95,
            eta_discharge=0.95,
            dt_hours=0.25,
        )

        self.assertAlmostEqual(
            with_roundtrip["total_import"],
            with_split["total_import"],
            places=6,
        )

    def test_greedy_half_specified_raises(self):
        with self.assertRaises(ValueError):
            dispatch.greedy_dispatch_annual(
                np.array([1.0]),
                eta_charge=0.9,
            )

    def test_greedy_out_of_range_raises(self):
        with self.assertRaises(ValueError):
            dispatch.greedy_dispatch_annual(
                np.array([1.0]),
                eta_charge=1.2,
                eta_discharge=0.9,
            )


if __name__ == "__main__":
    unittest.main()
