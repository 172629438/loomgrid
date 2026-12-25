# -*- coding: utf-8 -*-
"""pro_max/app_services —— preview_services 装配（capabilities 来源）。"""
from __future__ import annotations

import unittest

import numpy as np


class AppServicesTests(unittest.TestCase):
    def test_registered_and_unregistered(self):
        from pro_max.app_services import build_app_services

        s = build_app_services()
        for name in (
            "preview_parse_title", "preview_day_type", "preview_parse_date",
            "preview_holiday_available", "preview_clean_mad", "preview_demand",
            "preview_resample", "preview_provinces", "price_periods",
            "preview_commit_overrides", "preview_render_full", "preview_vector",
        ):
            self.assertTrue(callable(s.get(name)), name)
        # 没有实现的不注册 → capabilities 保持 False
        # （preview_professional 由 PreviewBridge.__init__ 绑定，不在这里）
        for name in (
            "preview_professional", "preview_strategy_manager",
            "preview_fusion", "preview_desensitize",
        ):
            self.assertIsNone(s.get(name), name)

    def test_full_render_is_ultra_adapter(self):
        """C1 fullRender：process_render + 3 个可调用 → ultra_render_adapter 合成。"""
        from pro_max.app_services import build_app_services

        s = build_app_services()
        render = s.get("preview_render_full")
        self.assertTrue(callable(render))
        # 适配器的闭包名（ultra_render_adapter 返回的 render）
        self.assertEqual(getattr(render, "__name__", ""), "render")

    def test_price_periods_shape(self):
        from pro_max.app_services import _price_periods
        from services.tou import list_provinces

        periods = _price_periods(list_provinces()[0])
        self.assertEqual(len(periods), 12)
        self.assertTrue(any(periods.values()))

    def test_demand_adapter(self):
        from pro_max.app_services import _demand

        arr = np.tile(np.full(96, 100.0), (3, 1))
        labels = ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)]
        value, extra = _demand(arr, labels)
        self.assertAlmostEqual(value, 100.0, places=6)
        self.assertIsNone(extra)

    def test_resample_adapter(self):
        from pro_max.app_services import _resample

        arr = np.zeros((2, 96))
        arr[0, :] = 10.0
        labels = ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)]
        new_arr, new_labels = _resample(arr, labels, 60)
        self.assertEqual(np.asarray(new_arr).shape, (2, 24))
        self.assertEqual(len(new_labels), 24)

    def test_commit_overrides_validation(self):
        from pro_max.app_services import _commit_overrides

        class _Runner:
            summaries = [object(), object(), object()]

            def __init__(self):
                self.data_overrides = {}

        runner = _Runner()
        good = {
            1: {
                "load_array": [[1.0, 2.0], [3.0, 4.0]],
                "time_labels": ["00:00", "12:00"],
                "date_labels": ["2025-01-01", "2025-01-02"],
            }
        }
        self.assertTrue(_commit_overrides(runner, good))
        self.assertEqual(set(runner.data_overrides), {1})

        with self.assertRaises(ValueError):
            _commit_overrides(runner, {9: good[1]})
        with self.assertRaises(ValueError):
            _commit_overrides(runner, {1: {"load_array": [[1.0]], "time_labels": ["00:00"],
                                           "date_labels": ["2025-01-01", "2025-01-02"]}})


class ExtensionsFallbackTests(unittest.TestCase):
    def test_run_extensions_without_bindings_via_default_api(self):
        from unittest.mock import patch

        from pro_max.analysis import _shared, extensions as ext

        arr = np.tile(np.linspace(100, 500, 96), (30, 1))
        raw = {
            "load_array": arr,
            "time_labels": ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)],
            "periods": [],
            "recommendation": {"capacity_kwh": 1000, "power_kw": 500},
            "tariff_info": {},
        }
        with patch.dict(_shared._BINDINGS, {}, clear=True):
            res = ext._run_extensions(raw, {}, config=ext.DEFAULT_EXT_CONFIG)
        self.assertIn("rainflow", res)
        self.assertIn("k6", res["rainflow"])

    def test_enable_default_extensions(self):
        from unittest.mock import patch

        from pro_max.analysis import _shared, extensions as ext

        with patch.dict(_shared._BINDINGS, {}, clear=True):
            ext.enable_default_extensions()
            self.assertIn("EXT_CONFIG", _shared._BINDINGS)
            self.assertEqual(_shared._BINDINGS["EXT_CONFIG"], ext.DEFAULT_EXT_CONFIG)


class AnalysisLayerWiringTests(unittest.TestCase):
    """analysis 层迁移补全：UltraAPI 能找到搬进 pro_max.analysis 的符号 + diagnose 能跑。"""

    NAMES = (
        "_compute_data_health_score", "_classify_consumer_type",
        "_analyze_demand_characteristics", "_decompose_load_trend",
        "_extreme_day_analysis", "check_tariff_db_freshness", "tariff_to_strategy",
        "_recommend_display_params", "estimate_dr_revenue", "_infer_dt_minutes",
        "_get_operating_days", "CAP_MAX_POWER_KW", "ECON_VAT_RATE",
        "XFMR_POWER_FACTOR", "PROVINCE_TARIFF_DB", "DQ_HEALTH_ABORT_THRESHOLD",
    )

    def test_default_api_resolves_moved_symbols(self):
        from pro_max.analysis._source import DEFAULT_API

        for name in self.NAMES:
            self.assertIsNotNone(DEFAULT_API.get(name), name)

    def test_diagnose_with_default_api(self):
        from pro_max.analysis.engineer import EnergyStorageEngineer

        arr = np.tile(np.linspace(100, 500, 96), (30, 1))
        labels = ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)]
        dates = ["2026-07-%02d" % (i + 1) for i in range(30)]
        r = EnergyStorageEngineer.diagnose(
            load_array=arr, time_labels=labels, date_labels=dates, province="浙江",
        )
        self.assertIsNone(r.get("error"))
        self.assertIn("recommendation", r)

    def test_diagnose_with_extensions_config_has_k6(self):
        from pro_max.analysis.engineer import EnergyStorageEngineer
        from pro_max.analysis.extensions import DEFAULT_EXT_CONFIG

        arr = np.tile(np.linspace(100, 500, 96), (30, 1))
        labels = ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)]
        dates = ["2026-07-%02d" % (i + 1) for i in range(30)]
        r = EnergyStorageEngineer.diagnose(
            load_array=arr, time_labels=labels, date_labels=dates, province="浙江",
            extensions_config=DEFAULT_EXT_CONFIG,
        )
        self.assertIn("rainflow", r.get("extensions") or {})
        self.assertIn("k6", r["extensions"]["rainflow"])


if __name__ == "__main__":
    unittest.main()
