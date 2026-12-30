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


class K5K6K8K10HelpersTests(unittest.TestCase):
    """GPT 设计（gpt-koujing-wiring-01）的 4 个口径 helper：K5 K6 K8 K10。"""

    def test_k8_resolve_capacity_kw(self):
        from services.capacity import resolve_capacity_kw

        self.assertEqual(resolve_capacity_kw("active_kw", capacity_kw=250), 250.0)
        self.assertIsNone(resolve_capacity_kw("active_kw"))
        self.assertAlmostEqual(
            resolve_capacity_kw("transformer_kva", transformer_kva=1000, power_factor=0.9),
            900.0,
        )
        self.assertIsNone(resolve_capacity_kw("transformer_kva"))
        with self.assertRaises(ValueError):
            resolve_capacity_kw("bogus")

    def test_k6_compute_cycles(self):
        from algorithms.battery import compute_cycles

        self.assertAlmostEqual(compute_cycles(80, 80, 100), 0.8)
        self.assertAlmostEqual(compute_cycles(50, 80, 100, cycle_metric="cycles"), 0.5)
        self.assertAlmostEqual(
            compute_cycles(80, 80, 100, efc_capacity_basis="usable", usable_kwh=90),
            80.0 / 90.0,
        )
        with self.assertRaises(ValueError):
            compute_cycles(1, 1, 0)

    def test_k5_resolve_24h_month(self):
        from core.timegrid import resolve_24h_month

        self.assertEqual(resolve_24h_month("2026-01-31", "auto"), 2)
        self.assertEqual(resolve_24h_month("2026-01-31", "next_day"), 2)
        self.assertEqual(resolve_24h_month("2026-01-31", "prev_day"), 1)
        self.assertEqual(resolve_24h_month("2026-12-31", "next_day"), 1)
        with self.assertRaises(ValueError):
            resolve_24h_month("2026-01-31", "bogus")

    def test_k10_apply_price_policy(self):
        from pro_max.analysis.settlement_extra import apply_price_policy

        self.assertEqual(apply_price_policy([-0.2, 0.5]), [-0.2, 0.5])
        self.assertEqual(apply_price_policy([-0.2, 0.5], "clamp_zero"), [0.0, 0.5])
        with self.assertRaises(ValueError):
            apply_price_policy([1], "bogus")


class K9AllowExportTests(unittest.TestCase):
    def test_allow_export_false_forces_zero_grid_out(self):
        from algorithms import dispatch

        T = 4
        load = np.zeros(T)
        buy = np.full(T, 0.3)
        sell = np.full(T, 0.5)

        base = dispatch.optimal_dispatch_lp(load, buy, sell, batt_kwh=10, Pmax=5, dt=1.0)
        banned = dispatch.optimal_dispatch_lp(
            load, buy, sell, batt_kwh=10, Pmax=5, dt=1.0, allow_export=False,
        )

        self.assertTrue(base.get("feasible"), base.get("message"))
        self.assertGreater(float(np.max(base["grid_out"])), 0.0)
        self.assertEqual(float(np.max(banned["grid_out"])), 0.0)


if __name__ == "__main__":
    unittest.main()


class K4DemandPolicyTests(unittest.TestCase):
    def test_strict_rejects_coarse_sampling(self):
        import pandas as pd

        from pro_max.analysis.demand import DemandConfig, calc_demand, calc_sliding_window

        idx = pd.date_range("2026-07-01", periods=24, freq="60min")
        s = pd.Series([100.0] * 24, index=idx)

        old = calc_sliding_window(s, 15)
        self.assertEqual(len(old), len(s))  # 旧行为：粗采样直接用自身

        with self.assertRaises(ValueError):
            calc_sliding_window(s, 15, demand_policy="strict")

        with self.assertRaises(ValueError):
            calc_demand(s, DemandConfig(demand_policy="strict"))


class K2K3HelperTests(unittest.TestCase):
    def test_k2_normalize_samples_end_position(self):
        from core.timegrid import normalize_samples

        ts, vs = normalize_samples([15.0], [100.0], timestamp_position="end",
                                   step_minutes=15)
        self.assertEqual(ts, [0.0])
        self.assertEqual(vs, [100.0])
        self.assertAlmostEqual(sum(vs) * 15 / 60, 25.0)  # 100kW × 15min = 25kWh

    def test_k2_invalid_semantics(self):
        from core.timegrid import normalize_samples

        with self.assertRaises(ValueError):
            normalize_samples([0], [1], sample_semantics="bogus")

    def test_k3_space_mode(self):
        from core.spaces import resolve_space_mode

        self.assertEqual(resolve_space_mode("geometric"), "geometric")
        with self.assertRaises(NotImplementedError):
            resolve_space_mode("executable")
        with self.assertRaises(ValueError):
            resolve_space_mode("bogus")


class K3K10WiredTests(unittest.TestCase):
    def test_k3_compute_segmented_spaces_space_mode(self):
        from core.spaces import compute_segmented_spaces

        with self.assertRaises(NotImplementedError):
            compute_segmented_spaces(
                np.zeros((1, 2)), ["00:00", "00:15"], [], space_mode="executable",
            )

    def test_k10_settle_dispatch_price_policy(self):
        from pro_max.analysis.settlement import settle_dispatch

        common = dict(step_hours=1.0, demand_charge_rate=0.0)
        allow = settle_dispatch([-0.2, 0.5], [10, 10], [0, 0], [0, 0], **common)
        clamp = settle_dispatch([-0.2, 0.5], [10, 10], [0, 0], [0, 0],
                                price_policy="clamp_zero", **common)

        self.assertAlmostEqual(allow["energy_cost"], 3.0)   # -2 + 5
        self.assertAlmostEqual(clamp["energy_cost"], 5.0)   # 0 + 5


class K2WiredTests(unittest.TestCase):
    def test_k2_unify_time_resolution_end_position(self):
        from services.timeline import unify_time_resolution

        data = {"2026-07": {"load_array": [[10.0, 20.0, 30.0, 40.0]],
                             "time_labels": ["00:15", "00:30", "00:45", "01:00"]}}
        unify_time_resolution(data, timestamp_position="end", step_minutes=15)
        self.assertEqual(data["2026-07"]["time_labels"],
                         ["00:00", "00:15", "00:30", "00:45"])

        data2 = {"2026-07": {"load_array": [[10.0, 20.0, 30.0, 40.0]],
                              "time_labels": ["00:15", "00:30", "00:45", "01:00"]}}
        unify_time_resolution(data2)  # 默认 start：旧行为不变
        self.assertEqual(data2["2026-07"]["time_labels"],
                         ["00:15", "00:30", "00:45", "01:00"])


class K5WiredTests(unittest.TestCase):
    """K5 24:00 归月接主链：resolve_24h_ym + 两份 _parse_long_to_standard 的 __ym__。"""

    CASES = [
        # (原始时间文本, 物理 dt, auto/next_day 的 __ym__, prev_day 的 __ym__)
        ("2026-04-30 24:00", "2026-05-01 00:00", "2026-05", "2026-04"),
        ("2025-12-31 24:00", "2026-01-01 00:00", "2026-01", "2025-12"),
        ("2024-02-29 24:00", "2024-03-01 00:00", "2024-03", "2024-02"),
        ("2026-01-15 24:00", "2026-01-16 00:00", "2026-01", "2026-01"),
        ("2026-01-01 00:00", "2026-01-01 00:00", "2026-01", "2026-01"),
    ]

    def test_k5_resolve_24h_ym_cases(self):
        import pandas as pd

        from core.timegrid import resolve_24h_ym

        combined = pd.Series([c[0] for c in self.CASES])
        dt = pd.to_datetime(pd.Series([c[1] for c in self.CASES]))
        auto = resolve_24h_ym(dt, combined, "auto")
        nxt = resolve_24h_ym(dt, combined, "next_day")
        prev = resolve_24h_ym(dt, combined, "prev_day")
        for i, c in enumerate(self.CASES):
            self.assertEqual(auto.iloc[i], c[2], c[0])
            self.assertEqual(nxt.iloc[i], c[2], c[0])
            self.assertEqual(prev.iloc[i], c[3], c[0])
        with self.assertRaises(ValueError):
            resolve_24h_ym(dt, combined, "bogus")

    def _frame(self):
        import pandas as pd

        return pd.DataFrame({
            "日期": ["2025-12-31 24:00", "2026-01-01 00:00"],
            "负荷": [10.0, 20.0],
        })

    def test_k5_core_parse_long_to_standard(self):
        from core.ingest import _parse_long_to_standard

        out, _ = _parse_long_to_standard(self._frame(), "日期", None, "负荷")
        self.assertEqual(sorted(out["__ym__"].tolist()), ["2026-01", "2026-01"])
        self.assertEqual(out["__load__"].groupby(out["__ym__"]).mean().tolist(), [15.0])
        # 默认 auto 与旧行为逐字一致：__ym__ == __dt__.strftime('%Y-%m')
        self.assertEqual(out["__ym__"].tolist(),
                         out["__dt__"].dt.strftime("%Y-%m").tolist())

        out2, _ = _parse_long_to_standard(
            self._frame(), "日期", None, "负荷", midnight_24_belongs_to="prev_day")
        self.assertEqual(sorted(out2["__ym__"].tolist()), ["2025-12", "2026-01"])
        self.assertEqual(out2["__load__"].groupby(out2["__ym__"]).mean().tolist(), [10.0, 20.0])
        # 只改归属月：物理时间逐字一致
        self.assertEqual(out["__dt__"].tolist(), out2["__dt__"].tolist())

    def test_k5_ultra_parse_long_to_standard(self):
        from pro_max.plot.ultra_ingest import _parse_long_to_standard as ultra_parse

        out, _, _ = ultra_parse(self._frame(), "日期", None, "负荷")
        self.assertEqual(sorted(out["__ym__"].tolist()), ["2026-01", "2026-01"])

        out2, _, _ = ultra_parse(
            self._frame(), "日期", None, "负荷", midnight_24_belongs_to="prev_day")
        self.assertEqual(sorted(out2["__ym__"].tolist()), ["2025-12", "2026-01"])
        self.assertEqual(out["__dt__"].tolist(), out2["__dt__"].tolist())


class K6WiredTests(unittest.TestCase):
    """K6 循环口径接上层：_run_extensions 的 rainflow['k6'] + DEFAULT_EXT_CONFIG + HTML。"""

    ARR = None

    def _raw(self):
        import numpy as np

        if K6WiredTests.ARR is None:
            K6WiredTests.ARR = np.tile(np.linspace(100, 500, 96), (30, 1))
        return {
            "load_array": K6WiredTests.ARR,
            "time_labels": ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)],
            "periods": [],
            "recommendation": {"capacity_kwh": 1000, "power_kw": 500},
            "tariff_info": {},
        }

    @staticmethod
    def _bindings():
        def _parse(value):
            hour, minute = str(value).split(":")[:2]
            return int(hour) * 60 + int(minute)

        return {
            "_parse_min": _parse,
            "_normalize_time_column_name": str,
            "BESS_SOC_MIN": 0.05,
            "BESS_SOC_MAX": 0.95,
        }

    def test_k6_attach_matrix(self):
        import numpy as np
        from unittest.mock import patch

        from pro_max.analysis import _shared
        from pro_max.analysis.extensions import _attach_k6_cycle_metric

        seq = np.array([0.8, 0.2, 0.4])
        with patch.dict(_shared._BINDINGS, self._bindings(), clear=True):
            rf = {}
            _attach_k6_cycle_metric(rf, seq, 100.0, {"rainflow": {}}, True)
            self.assertAlmostEqual(rf["k6"]["value"], 0.60)          # efc = 60/100
            self.assertAlmostEqual(rf["k6"]["charge_kwh"], 20.0)
            self.assertAlmostEqual(rf["k6"]["discharge_kwh"], 60.0)

            rf2 = {}
            _attach_k6_cycle_metric(
                rf2, seq, 100.0, {"rainflow": {"cycle_metric": "cycles"}}, True)
            self.assertAlmostEqual(rf2["k6"]["value"], 0.20)          # min(20,60)/100

            rf3 = {}
            _attach_k6_cycle_metric(
                rf3, seq, 100.0, {"rainflow": {"efc_capacity_basis": "usable"}}, True)
            self.assertAlmostEqual(rf3["k6"]["value"], 60.0 / 90.0)   # usable=100*(0.95-0.05)

            rf4 = {}
            _attach_k6_cycle_metric(rf4, seq, 100.0, {"rainflow": {}}, False)  # 模拟失败
            self.assertNotIn("k6", rf4)

            rf5 = {}
            _attach_k6_cycle_metric(rf5, np.array([0.5]), 100.0, {}, True)      # 太短
            self.assertNotIn("k6", rf5)

            rf6 = {}
            _attach_k6_cycle_metric(
                rf6, seq, 100.0, {"rainflow": {"cycle_metric": "bogus"}}, True)
            self.assertNotIn("k6", rf6)

    def test_k6_run_extensions_keeps_rainflow_fields(self):
        from unittest.mock import patch

        from pro_max.analysis import _shared, extensions as ext

        with patch.dict(_shared._BINDINGS, self._bindings(), clear=True):
            res = ext._run_extensions(
                self._raw(), {}, config={"rainflow": {"enabled": True}})
        rf = res["rainflow"]
        self.assertIn("equivalent_full_cycles", rf)
        self.assertIn("k6", rf)
        self.assertEqual(rf["k6"]["cycle_metric"], "efc")
        self.assertAlmostEqual(
            rf["k6"]["value"], rf["k6"]["discharge_kwh"] / 1000.0)

    def test_k6_default_config_none_returns_empty(self):
        from unittest.mock import patch

        from pro_max.analysis import _shared, extensions as ext

        with patch.dict(_shared._BINDINGS, {}, clear=True):
            self.assertEqual(ext._run_extensions(self._raw(), {}), {})

        # 默认常量四段齐 + K6 两键
        cfg = ext.DEFAULT_EXT_CONFIG
        self.assertEqual(set(cfg), {"rainflow", "peak_predict", "joint_optimize", "degradation"})
        self.assertEqual(cfg["rainflow"]["cycle_metric"], "efc")
        self.assertEqual(cfg["rainflow"]["efc_capacity_basis"], "rated")

    def test_k6_html_section(self):
        from pro_max.analysis.extension_html import _ext_html_section

        html = _ext_html_section({"rainflow": {
            "equivalent_full_cycles": 10, "half_cycles": 2,
            "dod_bins": {"0-20%": 2}, "total_throughput_kwh": 100.0,
            "k6": {
                "value": 0.612, "cycle_metric": "efc", "efc_capacity_basis": "rated",
                "charge_kwh": 20.0, "discharge_kwh": 61.2,
            },
        }})
        self.assertIn("K6", html)
        self.assertIn("0.612", html)
        self.assertIn("额定容量", html)

        # 旧雨流为 0 时 K6 仍单独展示
        html2 = _ext_html_section({"rainflow": {
            "equivalent_full_cycles": 0, "k6": {
                "value": 0.0, "cycle_metric": "cycles",
                "efc_capacity_basis": "usable", "charge_kwh": 0.0, "discharge_kwh": 0.0,
            },
        }})
        self.assertIn("K6", html2)


class K8WiredTests(unittest.TestCase):
    """K8 容量线单位：make_billing / GroupSettings.apply(capacity_basis=...) / result()。"""

    @staticmethod
    def _summaries():
        from types import SimpleNamespace

        def s(asset, month):
            return SimpleNamespace(
                asset_value=asset, month_str=month, sheet_name="Sheet1",
                date_count=2, time_points=96, min_val=1.5, max_val=12.5,
                mapping={"format_type": "long"}, dropped_ratio=0.0,
                conversion_failed=False,
            )

        return [s("A", "2025-01"), s("A", "2025-02"), s("B", "2025-01")]

    def test_make_billing_regression(self):
        from pro_max.model.preview_model import make_billing

        self.assertEqual(make_billing(123.456), {"type": "capacity", "value": 123.46})
        self.assertEqual(make_billing("200"), {"type": "capacity", "value": 200.0})
        self.assertEqual(make_billing(0), {"type": "capacity", "value": 0.0})
        with self.assertRaises(ValueError):
            make_billing("abc")
        with self.assertRaises(ValueError):
            make_billing(2e7)

    def test_make_billing_transformer_kva(self):
        from pro_max.model.preview_model import make_billing

        self.assertEqual(
            make_billing(capacity_basis="transformer_kva", transformer_kva=1000,
                         power_factor=0.9),
            make_billing(900),
        )
        self.assertEqual(
            make_billing(capacity_basis="transformer_kva", transformer_kva=1000,
                         power_factor=0.8)["value"],
            800.0,
        )
        with self.assertRaises(ValueError):
            make_billing(capacity_basis="transformer_kva")
        with self.assertRaises(ValueError):
            make_billing(100, capacity_basis="bogus")

    def test_preview_session_billing_kva_reaches_result(self):
        from pro_max.model.preview_model import PreviewSession

        session = PreviewSession(self._summaries(), {"output_dir": "/tmp/x"})
        session.settings.apply(
            "bill", [0], None, as_global=True,
            capacity_basis="transformer_kva", transformer_kva=1000, power_factor=0.9,
        )
        session.settings.apply("bill", [1], 500)

        out = session.result()
        self.assertEqual(out["billing_dict"][0]["value"], 900.0)
        self.assertEqual(out["billing_dict"][1]["value"], 500.0)
        self.assertEqual(out["billing_dict"][2]["value"], 900.0)
        # as_global 写入 global_billing（不动 custom）；[1] 是专属覆盖
        self.assertEqual(out["per_group_billing"], {1: {"type": "capacity", "value": 500.0}})

    def test_apply_bill_none_still_clears_override(self):
        from pro_max.model.preview_model import PreviewSession

        session = PreviewSession(self._summaries(), {"output_dir": "/tmp/x"})
        session.settings.apply("bill", [0], 900)
        session.settings.apply("bill", [0], None)  # 清除专属覆盖（旧语义）
        self.assertEqual(session.settings.custom_billing, {})


class ConventionsResolveTests(unittest.TestCase):
    """共存优化：resolve_conventions 来源优先级（overrides > settings > cfg.conventions > 默认）。"""

    def test_defaults(self):
        from core.conventions import DEFAULT_CONVENTIONS, resolve_conventions

        self.assertEqual(resolve_conventions().to_dict(), DEFAULT_CONVENTIONS.to_dict())
        self.assertEqual(resolve_conventions({}, {}).to_dict(), DEFAULT_CONVENTIONS.to_dict())

    def test_nested_and_flat_settings(self):
        from core.conventions import resolve_conventions

        c = resolve_conventions({"conventions": {"midnight_24_belongs_to": "prev_day"}})
        self.assertEqual(c.midnight_24_belongs_to, "prev_day")
        # 平铺字段 > settings['conventions']
        c2 = resolve_conventions({
            "conventions": {"midnight_24_belongs_to": "prev_day"},
            "midnight_24_belongs_to": "next_day",
            "unrelated_key": 1,
        })
        self.assertEqual(c2.midnight_24_belongs_to, "next_day")

    def test_overrides_and_unset(self):
        from core.conventions import UNSET, resolve_conventions

        settings = {"cycle_metric": "cycles"}
        # 显式覆盖 > settings
        self.assertEqual(resolve_conventions(settings, {"cycle_metric": "efc"}).cycle_metric, "efc")
        # UNSET = 没传，不覆盖
        self.assertEqual(
            resolve_conventions(settings, {"cycle_metric": UNSET}).cycle_metric, "cycles")
        # 显式 None 对可空字段生效；非法值抛 ValueError
        c = resolve_conventions({"conventions": {"eta_charge": 0.95}}, {"eta_charge": None})
        self.assertIsNone(c.eta_charge)
        with self.assertRaises(ValueError):
            resolve_conventions(None, {"cycle_metric": "bogus"})

    def test_forced_beats_overrides(self):
        from core.conventions import resolve_conventions

        c = resolve_conventions(None, {"space_mode": "executable"}, forced={"space_mode": "geometric"})
        self.assertEqual(c.space_mode, "geometric")

    def test_snapshot_shape(self):
        from core.conventions import conventions_snapshot

        snap = conventions_snapshot(
            {"cycle_metric": "cycles"},
            {"midnight_24_belongs_to": "prev_day"},
            applied=["cycle_metric", "not_a_field"],
        )
        self.assertEqual(snap["version"], "v2")
        self.assertEqual(snap["effective"]["cycle_metric"], "cycles")
        self.assertEqual(snap["effective"]["midnight_24_belongs_to"], "prev_day")
        self.assertEqual(snap["requested"], {"midnight_24_belongs_to": "prev_day"})
        self.assertEqual(snap["applied"], ["cycle_metric"])
        plain = conventions_snapshot()
        self.assertNotIn("requested", plain)
        self.assertNotIn("applied", plain)


class DefaultEqualsLegacyTests(unittest.TestCase):
    """GPT P0-1 基线：显式传旧口径默认值 == 不传（旧行为不变）。"""

    def test_k9_none_equals_omitted(self):
        from algorithms import dispatch

        load = np.zeros(4)
        buy = np.full(4, 0.3)
        sell = np.full(4, 0.5)
        kw = dict(batt_kwh=10, Pmax=5, dt=1.0)
        a = dispatch.optimal_dispatch_lp(load, buy, sell, **kw)
        b = dispatch.optimal_dispatch_lp(load, buy, sell, allow_export=None, **kw)
        self.assertAlmostEqual(a["revenue"], b["revenue"])
        self.assertTrue(np.allclose(a["grid_out"], b["grid_out"]))

    def test_k10_allow_equals_default(self):
        from pro_max.analysis.settlement import settle_dispatch

        args = ([-0.2, 0.5], [10, 10], [0, 0], [0, 0])
        common = dict(step_hours=1.0, demand_charge_rate=0.0)
        a = settle_dispatch(*args, **common)
        b = settle_dispatch(*args, price_policy="allow", **common)
        self.assertEqual(a["energy_cost"], b["energy_cost"])

    def test_k4_none_equals_default(self):
        import pandas as pd

        from pro_max.analysis.demand import calc_sliding_window

        idx = pd.date_range("2026-07-01", periods=24, freq="60min")
        s = pd.Series([100.0] * 24, index=idx)
        a = calc_sliding_window(s, 15)
        b = calc_sliding_window(s, 15, demand_policy=None)
        self.assertTrue(a.equals(b))

    def test_k2_start_equals_default(self):
        from services.timeline import unify_time_resolution

        def mk():
            return {"2026-07": {"load_array": [[10.0, 20.0, 30.0, 40.0]],
                               "time_labels": ["00:15", "00:30", "00:45", "01:00"]}}

        a = mk()
        unify_time_resolution(a)
        b = mk()
        unify_time_resolution(b, timestamp_position="start")
        self.assertEqual(a["2026-07"]["time_labels"], b["2026-07"]["time_labels"])
        self.assertEqual(
            np.asarray(a["2026-07"]["load_array"]).tolist(),
            np.asarray(b["2026-07"]["load_array"]).tolist(),
        )


class P03WiringTests(unittest.TestCase):
    """P0-3 真实入口传参：conventions 进 defaults + K5 mapping 注入 + K4 demand 适配。"""

    def test_ui_logic_defaults_has_conventions(self):
        from pro_max.model.ui_logic import defaults, validated_settings

        self.assertEqual(defaults()["conventions"], {})
        out = validated_settings({"conventions": {"midnight_24_belongs_to": "prev_day"}})
        self.assertEqual(out["conventions"]["midnight_24_belongs_to"], "prev_day")

    def test_apply_conventions_to_mapping(self):
        from core.conventions import Conventions, apply_conventions_to_mapping

        auto = Conventions()
        self.assertNotIn("midnight_24_belongs_to", apply_conventions_to_mapping({}, auto))
        prev = Conventions(midnight_24_belongs_to="prev_day")
        m = apply_conventions_to_mapping({"date_col": "d"}, prev)
        self.assertEqual(m["midnight_24_belongs_to"], "prev_day")
        # mapping 已有值优先
        m2 = apply_conventions_to_mapping({"midnight_24_belongs_to": "next_day"}, prev)
        self.assertEqual(m2["midnight_24_belongs_to"], "next_day")

    def test_demand_adapter_demand_policy(self):
        from pro_max.app_services import _demand

        arr = np.full((2, 24), 100.0)
        labels = ["%02d:00" % i for i in range(24)]
        value, _ = _demand(arr, labels)  # 默认 None：旧行为，不报错
        self.assertTrue(value > 0)
        with self.assertRaises(ValueError):
            _demand(arr, labels, demand_policy="strict")  # 60min 粗采样 → strict 拒
