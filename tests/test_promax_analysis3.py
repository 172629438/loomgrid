"""LoomGrid Pro Max 第三单分析层回归测试。"""

from __future__ import annotations

import csv
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from pro_max.analysis import loadsim as ls
from pro_max.analysis import loadsim_model as lm
from pro_max.analysis import park_sim as park
from pro_max.analysis import curve_fusion as fusion

from pro_max.analysis.pv_month_match import (
    PVMonthMatchModel,
    auto_match_pv_months,
)


HAS_PANDAS = importlib.util.find_spec("pandas") is not None
HAS_SCIPY = importlib.util.find_spec("scipy") is not None


def labels(minutes):
    return [
        f"{i // 60:02d}:{i % 60:02d}"
        for i in range(0, 1440, minutes)
    ]


def fake_load(config=None, seed=None):
    config = dict(config or {})

    n_days = config.get("n_days", 365)
    n_points = config.get("n_points", 96)

    value = float(config.get("avg_power_kw", 500))

    return {
        "load_array": np.full(
            (n_days, n_points),
            value,
            dtype=np.float64,
        ),
        "date_labels": [
            f"2025-01-{i + 1:02d}"
            for i in range(n_days)
        ],
        "time_labels": [
            f"{i:02d}:00"
            for i in range(n_points)
        ],
        "config": config,
        "month_str": "2025-01",
    }


def layer_tables(name):
    """仅用于算法单元测试的构造参数，不是生产模板。"""
    tables = {
        "INDUSTRY_PARAMS": {
            "机械加工": {
                "shift": "两班倒",
                "base_load": 0.2,
            },
            "测试行业": {
                "shift": "两班倒",
                "base_load": 0.2,
            },
        },
        "SHIFT_PROFILES_24H": {
            "两班倒": [1.0] * 24,
        },
        "PROVINCE_BASELINES": {
            "测试省": [
                0.5 if h < 12 else 1.5
                for h in range(24)
            ],
        },
        "SEASON_FACTORS": {
            "spring": 1.0,
            "summer": 1.2,
            "autumn": 0.95,
            "winter": 0.9,
        },
    }

    return tables[name]


class TestLoadServiceReuse(unittest.TestCase):

    def test_generate_is_service_function(self):
        self.assertIs(
            ls.generate_load_profile,
            ls._service.generate_load_profile,
        )

    def test_pv_is_service_function(self):
        self.assertIs(
            ls._add_pv_to_load,
            ls._service._add_pv_to_load,
        )

    def test_profile_shape(self):
        result = ls.generate_load_profile(
            {
                "industry": "电子制造",
                "n_days": 7,
                "n_points": 48,
                "noise_std": 0,
            },
            seed=123,
        )

        self.assertEqual(
            result["load_array"].shape,
            (7, 48),
        )

        self.assertEqual(len(result["date_labels"]), 7)
        self.assertEqual(len(result["time_labels"]), 48)

    def test_profile_seed_reproducible(self):
        config = {
            "n_days": 14,
            "n_points": 24,
            "noise_std": 0.1,
        }

        a = ls.generate_load_profile(config, seed=42)
        b = ls.generate_load_profile(config, seed=42)

        np.testing.assert_array_equal(
            a["load_array"],
            b["load_array"],
        )

    def test_pv_defensive_copy(self):
        source = np.full((1, 24), 100.0)
        before = source.copy()

        result = ls._add_pv_to_load(
            source,
            ["2025-06-01"],
            500,
            24,
        )

        np.testing.assert_array_equal(source, before)
        self.assertFalse(np.shares_memory(source, result))

    def test_pv_can_create_negative_load(self):
        source = np.full((1, 24), 10.0)

        result = ls._add_pv_to_load(
            source,
            ["2025-06-01"],
            500,
            24,
        )

        self.assertLess(np.min(result), 0)
        self.assertEqual(result[0, 0], 10.0)

    def test_pv_month_factor(self):
        arr = np.zeros((2, 96))

        result = ls._add_pv_to_load(
            arr,
            ["2025-01-01", "2025-06-01"],
            100,
            96,
        )

        self.assertAlmostEqual(np.min(result[0]), -55.0)
        self.assertAlmostEqual(np.min(result[1]), -100.0)


class TestLayeredLoad(unittest.TestCase):

    def setUp(self):
        tables_patch = patch.object(
            ls,
            "_table",
            side_effect=layer_tables,
        )

        self.addCleanup(tables_patch.stop)
        tables_patch.start()

    def run_layer(self, **kwargs):
        config = {
            "industry": "测试行业",
            "daily_kwh": 4800,
            "peak_kw": 800,
            "n_days": 14,
            "n_points": 96,
            "seed": 7,
        }

        config.update(kwargs)

        return ls._layered_profile_impl(**config)

    def test_shape(self):
        arr, dates, times = self.run_layer()

        self.assertEqual(arr.shape, (14, 96))
        self.assertEqual(len(dates), 14)
        self.assertEqual(len(times), 96)

    def test_first_date(self):
        _, dates, _ = self.run_layer()
        self.assertEqual(dates[0], "2025-01-01")

    def test_time_labels(self):
        _, _, times = self.run_layer()
        self.assertEqual(times[0], "00:00")
        self.assertEqual(times[-1], "23:45")

    def test_daily_energy_96(self):
        arr, _, _ = self.run_layer()

        np.testing.assert_allclose(
            arr.sum(axis=1) * 0.25,
            4800.0,
            atol=1e-8,
        )

    def test_daily_energy_48(self):
        arr, _, _ = self.run_layer(n_points=48)

        np.testing.assert_allclose(
            arr.sum(axis=1) * 0.5,
            4800.0,
            atol=1e-8,
        )

    def test_daily_energy_24(self):
        arr, _, _ = self.run_layer(n_points=24)

        np.testing.assert_allclose(
            arr.sum(axis=1),
            4800.0,
            atol=1e-8,
        )

    def test_no_equipment_scalar_cancellation(self):
        arr, _, _ = self.run_layer(
            weekend_atten=0.4,
            cv=0.3,
        )

        np.testing.assert_allclose(
            arr,
            np.repeat(arr[:1], len(arr), axis=0),
            atol=1e-9,
        )

    def test_zero_weekend_without_equipment(self):
        arr, _, _ = self.run_layer(
            weekend_atten=0.0,
        )

        # 2025-01-04、2025-01-05。
        np.testing.assert_array_equal(arr[3], 0.0)
        np.testing.assert_array_equal(arr[4], 0.0)

    def test_equipment_shape_effect(self):
        base, _, _ = self.run_layer()

        equipment, _, _ = self.run_layer(
            equipment=[{
                "power": 300,
                "count": 3,
                "simul": 0.8,
                "run_prob": 0.85,
            }],
        )

        self.assertFalse(np.allclose(base, equipment))

    def test_equipment_seed_reproducibility(self):
        config = {
            "equipment": [{
                "power": 120,
                "count": 5,
                "simul": 0.7,
                "run_prob": 0.75,
            }],
        }

        a, _, _ = self.run_layer(**config)
        b, _, _ = self.run_layer(**config)

        np.testing.assert_array_equal(a, b)

    def test_equipment_daily_energy(self):
        arr, _, _ = self.run_layer(
            equipment=[{
                "power": 200,
                "count": 4,
                "simul": 0.85,
            }],
        )

        np.testing.assert_allclose(
            arr.sum(axis=1) * 0.25,
            4800.0,
            atol=1e-8,
        )

    def test_nonpositive_equipment_ignored(self):
        a, _, _ = self.run_layer()
        b, _, _ = self.run_layer(
            equipment=[
                {"power": 100, "count": 0},
                {"power": -100, "count": 1},
            ],
        )

        np.testing.assert_array_equal(a, b)

    def test_province_changes_profile(self):
        a, _, _ = self.run_layer()
        b, _, _ = self.run_layer(province="测试省")

        self.assertFalse(np.allclose(a, b))

    def test_unknown_province_fallback(self):
        a, _, _ = self.run_layer()
        b, _, _ = self.run_layer(province="不存在省份")

        np.testing.assert_array_equal(a, b)

    def test_unknown_industry_fallback(self):
        a, _, _ = self.run_layer(industry="机械加工")
        b, _, _ = self.run_layer(industry="未知行业")

        np.testing.assert_array_equal(a, b)

    def test_three_year_dates(self):
        arr, dates, _ = self.run_layer(
            n_days=1095,
            n_points=24,
        )

        self.assertEqual(arr.shape, (1095, 24))

        self.assertEqual(dates[364], "2025-12-31")
        self.assertEqual(dates[365], "2026-01-01")
        self.assertEqual(dates[730], "2027-01-01")
        self.assertEqual(dates[-1], "2027-12-31")

    def test_peak_is_not_hard_cap(self):
        arr, _, _ = self.run_layer(
            peak_kw=10,
            daily_kwh=4800,
        )

        self.assertGreater(np.max(arr), 10)

    def test_public_layered_fallback(self):
        with patch.object(
            ls,
            "_existing_layered_engine",
            None,
        ):
            result = ls._generate_load_profile(
                "测试行业",
                4800,
                800,
                7,
                24,
                seed=7,
            )

        self.assertEqual(result[0].shape, (7, 24))

    def test_simulate_to_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "模拟.csv"

            with patch.object(
                ls,
                "_existing_layered_engine",
                None,
            ):
                returned = ls.simulate_to_csv(
                    path,
                    "测试行业",
                    4800,
                    800,
                    n_days=7,
                    n_points=24,
                    seed=7,
                )

            self.assertEqual(returned, path)

            self.assertTrue(
                path.read_bytes().startswith(b"\xef\xbb\xbf")
            )

            with path.open(
                encoding="utf-8-sig",
                newline="",
            ) as f:
                rows = list(csv.reader(f))

            self.assertEqual(len(rows), 8)
            self.assertEqual(len(rows[0]), 25)
            self.assertEqual(rows[0][0], "日期")
            self.assertEqual(rows[1][0], "2025-01-01")
            self.assertRegex(rows[1][1], r"^-?\d+\.\d{2}$")


class TestLoadFeatures(unittest.TestCase):

    def test_empty_input(self):
        self.assertIsNone(
            ls.extract_load_features([], [])
        )

    def test_one_dimensional_input(self):
        self.assertIsNone(
            ls.extract_load_features([1, 2, 3], [])
        )

    def test_constant_profile(self):
        arr = np.full((7, 24), 100.0)

        features = ls.extract_load_features(
            arr,
            ["2025-01-01"] * 7,
        )

        self.assertEqual(features["avg_power_kw"], 100.0)
        self.assertEqual(features["daily_load_factor"], 1.0)
        self.assertEqual(features["peak_valley_ratio"], 0.0)
        self.assertEqual(features["weekend_factor"], 1.0)

    def test_seven_day_positional_weekend(self):
        arr = np.array(
            [[100.0]] * 5 + [[50.0]] * 2
        )

        f = ls.extract_load_features(
            arr,
            ["2025-01-01"] * 7,
        )

        self.assertEqual(f["weekend_factor"], 0.5)
        self.assertEqual(f["avg_power_kw"], 85.7)

    def test_month_factor(self):
        arr = np.array([
            [50.0, 100.0],
            [100.0, 200.0],
        ])

        f = ls.extract_load_features(
            arr,
            ["2025-01-01", "2025-02-01"],
        )

        self.assertEqual(f["month_factors"][0], 0.5)
        self.assertEqual(f["month_factors"][1], 1.0)
        self.assertEqual(f["month_factors"][2], 1.0)

    def test_short_input_weekend_fallback(self):
        f = ls.extract_load_features(
            np.full((3, 24), 100.0),
            ["2025-01-01"] * 3,
        )

        self.assertEqual(f["weekend_factor"], 1.0)


class TestSimulationModel(unittest.TestCase):

    def params(self):
        return lm.LoadSimulationParams(
            industry="电子制造",
        )

    def test_defaults(self):
        p = self.params()

        self.assertEqual(p.daily_kwh, 5000)
        self.assertEqual(p.peak_kw, 800)
        self.assertEqual(p.days, 365)
        self.assertEqual(p.n_points, 96)
        self.assertEqual(p.cv, 12)
        self.assertEqual(p.weekend, 40)
        self.assertTrue(p.season)

    def test_end_hour_index(self):
        p = self.params()
        self.assertEqual(p.end_h, 17)
        self.assertEqual(p.displayed_end_hour, 18)

    def test_old_window_config(self):
        p = self.params()

        self.assertEqual(
            p.to_config(),
            {
                "industry": "电子制造",
                "avg_power_kw": 5000 / 24.0,
                "n_days": 365,
                "n_points": 96,
                "noise_std": 0.12,
                "pv_kw": 0,
            },
        )

    def test_unused_controls_do_not_change_main_engine(self):
        p = self.params()
        original = p.to_config()

        p.province = "浙江"
        p.peak_kw = 2000
        p.weekend = 80
        p.season = False
        p.start_h = 6

        self.assertEqual(original, p.to_config())

    def test_resolution(self):
        p = self.params()

        p.resolution = "30分钟(48点)"
        self.assertEqual(p.n_points, 48)

        p.resolution = "1小时(24点)"
        self.assertEqual(p.n_points, 24)

        p.resolution = "未知"
        self.assertEqual(p.n_points, 96)

    def test_years(self):
        p = self.params()

        for years, days in ((1, 365), (2, 730), (3, 1095)):
            p.set_years(years)
            self.assertEqual(p.days, days)

    def test_invalid_years(self):
        with self.assertRaises(ValueError):
            self.params().set_years(4)

    def test_validation_daily(self):
        p = self.params()
        p.daily_kwh = 0

        with self.assertRaises(ValueError):
            p.validate()

    def test_validation_peak(self):
        p = self.params()
        p.peak_kw = -10

        with self.assertRaises(ValueError):
            p.validate()

    def test_validation_shift(self):
        p = self.params()
        p.end_h = p.start_h

        with self.assertRaises(ValueError):
            p.validate()

    def test_ui_day_boundary(self):
        p = self.params()

        p.days = 1095
        p.validate_ui_ranges()

        p.days = 1096

        with self.assertRaises(ValueError):
            p.validate_ui_ranges()

    def test_preset_round_trip(self):
        model = lm.LoadSimulationModel(params=self.params())

        model.params.resolution = "30分钟(48点)"
        model.params.daily_kwh = 6500

        model.save_preset("  预设A  ")
        model.params.daily_kwh = 1000

        self.assertTrue(model.load_preset("预设A"))
        self.assertEqual(model.params.daily_kwh, 6500)
        self.assertEqual(model.params.n_points, 48)

    def test_preset_index_resolution(self):
        p = lm.LoadSimulationParams.from_dict({
            "industry": "电子制造",
            "resolution": 2,
        })

        self.assertEqual(p.n_points, 24)

    def test_preset_delete(self):
        model = lm.LoadSimulationModel(params=self.params())

        model.save_preset("B")
        model.save_preset("A")

        self.assertEqual(model.preset_names(), ["A", "B"])

        model.delete_preset("A")

        self.assertFalse(model.load_preset("A"))

    def test_equipment_model(self):
        model = lm.LoadSimulationModel(params=self.params())

        model.add_equipment()

        self.assertEqual(
            model.equipment_config()[0]["run_prob"],
            0.85,
        )

        model.remove_equipment(-1)
        self.assertEqual(len(model.equipment), 1)

        model.remove_equipment(0)
        self.assertEqual(len(model.equipment), 0)

    def test_batch_mode_adds_first_row(self):
        model = lm.LoadSimulationModel(params=self.params())

        model.set_batch_mode(True)
        model.set_batch_mode(False)
        model.set_batch_mode(True)

        self.assertEqual(len(model.batch_rows), 1)

    def test_batch_config_ignores_peak(self):
        a = lm.BatchScenario(peak_kw=100)
        b = lm.BatchScenario(peak_kw=9000)

        self.assertEqual(a.to_config(), b.to_config())

    @patch.object(lm, "generate_load_profile", side_effect=fake_load)
    def test_batch_partial_failure(self, mocked):
        result = lm.simulate_batch([
            ["电子制造", "4800", "800", "7", "1小时(24点)"],
            ["电子制造", "坏数据", "800", "7", "1小时(24点)"],
            ["电子制造", "2400", "800", "7", "1小时(24点)"],
        ])

        self.assertEqual(result["success_count"], 2)
        self.assertEqual(len(result["errors"]), 1)
        self.assertEqual(result["errors"][0]["row"], 2)
        self.assertEqual(mocked.call_count, 2)

    @patch.object(lm, "generate_load_profile", side_effect=fake_load)
    def test_generate_updates_last_result(self, mocked):
        p = self.params()
        p.days = 7

        model = lm.LoadSimulationModel(params=p)
        data = model.generate(seed=10)

        self.assertIs(data, model.last_result)
        self.assertIsNotNone(model.statistics())
        self.assertIsNotNone(model.summary())

    def test_statistics(self):
        stats = lm.load_statistics(
            np.array([[0, 100], [0, 100]], dtype=float)
        )

        self.assertEqual(stats["peak"], 100)
        self.assertEqual(stats["avg"], 50)
        self.assertEqual(stats["par"], 2)
        self.assertEqual(stats["lf"], 0.5)
        self.assertEqual(stats["cv"], 0)
        self.assertEqual(stats["daily_mean"], 1200)

    def test_statistics_negative_energy_clipping(self):
        stats = lm.load_statistics(
            np.array([[-100, 200]], dtype=float)
        )

        self.assertEqual(stats["avg"], 50)
        self.assertEqual(stats["daily_mean"], 2400)

    def test_summary_real_weekday(self):
        arr = np.array([
            [100.0],
            [100.0],
            [100.0],
            [50.0],
            [50.0],
            [100.0],
            [100.0],
        ])

        dates = [
            f"2025-01-{i:02d}"
            for i in range(1, 8)
        ]

        summary = lm.simulation_summary(arr, dates)

        self.assertEqual(summary["weekday_kwh"], 2400)
        self.assertEqual(summary["weekend_kwh"], 1200)

    def test_preview_limit(self):
        arr = np.full((40, 24), 100.0)

        dates = [
            "2025-01-01"
            for _ in range(40)
        ]

        result = lm.preview_data(arr, dates)

        self.assertEqual(result["n_show"], 30)
        self.assertEqual(result["load_array"].shape, (30, 24))

    def test_estimate_peak(self):
        p = self.params()
        p.daily_kwh = 4800

        with patch.object(
            lm,
            "industry_templates",
            return_value={
                "电子制造": {"daily_load_factor": 0.8}
            },
        ):
            self.assertEqual(p.estimate_peak(), 250)


class TestSensitivity(unittest.TestCase):

    def setUp(self):
        self.params = lm.LoadSimulationParams(
            industry="电子制造",
        )

    def test_steps(self):
        self.assertEqual(
            lm.parse_sensitivity_steps("100, 200,, 300"),
            [100.0, 200.0, 300.0],
        )

    def test_bad_steps(self):
        with self.assertRaises(ValueError):
            lm.parse_sensitivity_steps("100,坏数据")

    def test_daily_kwh_map(self):
        config = lm.sensitivity_config(
            self.params,
            "avg_power_kw",
            4800,
        )

        self.assertEqual(config["avg_power_kw"], 200.0)
        self.assertEqual(config["n_days"], 30)

    def test_peak_map(self):
        with patch.object(
            lm,
            "industry_templates",
            return_value={
                "电子制造": {
                    "daily_load_factor": 0.8,
                },
            },
        ):
            config = lm.sensitivity_config(
                self.params,
                "peak_kw",
                500,
            )

        self.assertEqual(config["avg_power_kw"], 400.0)

    def test_weekend_map(self):
        config = lm.sensitivity_config(
            self.params,
            "weekend",
            40,
        )

        self.assertAlmostEqual(config["weekend_factor"], 0.6)

    def test_weekend_clamp(self):
        config = lm.sensitivity_config(
            self.params,
            "weekend",
            150,
        )

        self.assertEqual(config["weekend_factor"], 0.0)

    def test_noise_map(self):
        config = lm.sensitivity_config(
            self.params,
            "noise",
            12,
        )

        self.assertEqual(config["noise_std"], 0.12)

    def test_noise_clamp(self):
        config = lm.sensitivity_config(
            self.params,
            "noise",
            150,
        )

        self.assertEqual(config["noise_std"], 1.0)

    def test_days_map(self):
        config = lm.sensitivity_config(
            self.params,
            "n_days",
            90.9,
        )

        self.assertEqual(config["n_days"], 90)

    def test_chinese_param_label(self):
        config = lm.sensitivity_config(
            self.params,
            "周末降幅(%)",
            25,
        )

        self.assertEqual(config["weekend_factor"], 0.75)

    @patch.object(lm, "generate_load_profile", side_effect=fake_load)
    def test_sensitivity_result_fields(self, mocked):
        rows = lm.run_sensitivity(
            self.params,
            "avg_power_kw",
            [2400, 4800],
            seed=11,
        )

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["avg"], 100.0)
        self.assertEqual(rows[1]["avg"], 200.0)
        self.assertEqual(rows[0]["daily_kwh"], 2400.0)
        self.assertEqual(rows[0]["lf"], 100.0)

        for key in (
            "step",
            "avg_power_kw",
            "peak",
            "avg",
            "par",
            "lf",
            "daily_mean",
            "daily_std",
            "cv",
        ):
            self.assertIn(key, rows[0])

    @patch.object(lm, "generate_load_profile", side_effect=fake_load)
    def test_sensitivity_table(self, mocked):
        results = lm.run_sensitivity(
            self.params,
            "avg_power_kw",
            [4800],
        )

        headers, rows = lm.sensitivity_table(
            results,
            "日均用电量(kWh)",
        )

        self.assertEqual(len(headers), 6)
        self.assertEqual(len(rows[0]), 6)
        self.assertEqual(rows[0][0], "4800.0")
        self.assertEqual(rows[0][4], "100.0")


class TestSmallSimulationModel(unittest.TestCase):

    def test_slider_config(self):
        cfg = lm.slider_config(
            "电子制造",
            500,
            78,
            22,
            75,
            5,
            100,
        )

        self.assertEqual(cfg["daily_load_factor"], 0.78)
        self.assertEqual(cfg["peak_valley_ratio"], 0.22)
        self.assertEqual(cfg["weekend_factor"], 0.75)
        self.assertEqual(cfg["noise_std"], 0.05)

    @patch.object(lm, "generate_load_profile", side_effect=fake_load)
    def test_typical_day_preview(self, mocked):
        config = {
            "noise_std": 0.2,
            "n_days": 365,
        }

        result = lm.typical_day_preview(config)

        self.assertEqual(result["load_array"].shape[0], 1)
        self.assertEqual(result["config"]["noise_std"], 0)
        self.assertEqual(config["noise_std"], 0.2)
        self.assertEqual(config["n_days"], 365)

    def test_tariff_default(self):
        self.assertEqual(
            lm.tariff_price_spread(),
            0.5,
        )

    def test_tariff_existing_province(self):
        db = {
            "浙江": {
                "peak": 1.25,
                "valley": 0.35,
            },
        }

        self.assertEqual(
            lm.tariff_price_spread("浙江", db),
            0.9,
        )

    def test_tariff_unknown_province(self):
        self.assertEqual(
            lm.tariff_price_spread("不存在", {}),
            0.7,
        )

    @patch.object(lm, "generate_load_profile", side_effect=fake_load)
    def test_bess_quick_calc(self, mocked):
        result = lm.quick_bess_calc(
            {"avg_power_kw": 500},
            power_kw=500,
            cap_kwh=2000,
            price_per_wh=1.0,
            price_spread=0.5,
        )

        self.assertEqual(result["daily_charge_kwh"], 1800)
        self.assertAlmostEqual(
            result["daily_discharge_kwh"],
            1674,
        )
        self.assertAlmostEqual(
            result["annual_kwh"],
            611010,
        )
        self.assertAlmostEqual(
            result["annual_revenue"],
            305505,
        )
        self.assertEqual(
            result["total_investment"],
            2000000,
        )


class TestParkSimulation(unittest.TestCase):

    def test_empty_assets(self):
        with self.assertRaises(ValueError):
            park.simulate_park([])

    def test_auto_asset_name(self):
        model = park.ParkSimModel()
        model.add_asset(name="  ")

        self.assertEqual(model.assets[0].name, "资产1")

    def test_asset_summary(self):
        model = park.ParkSimModel()
        model.add_asset(power=300)
        model.add_asset(power=500)

        self.assertEqual(
            model.summary(),
            {
                "asset_count": 2,
                "total_power": 800,
            },
        )

    def test_asset_delete(self):
        model = park.ParkSimModel()

        model.add_asset()
        model.remove_asset(-1)

        self.assertEqual(model.asset_count, 1)

        model.remove_asset(0)

        self.assertEqual(model.asset_count, 0)

    @patch.object(park, "generate_load_profile", side_effect=fake_load)
    def test_asset_addition(self, mocked):
        result = park.simulate_park(
            [
                {
                    "industry": "电子制造",
                    "power": 300,
                },
                {
                    "industry": "机械加工",
                    "power": 500,
                },
            ],
            n_days=7,
            n_points=24,
        )

        np.testing.assert_array_equal(
            result["load_array"],
            np.full((7, 24), 800.0),
        )

        self.assertEqual(result["asset_count"], 2)
        self.assertEqual(result["total_power"], 800)
        self.assertEqual(result["asset"], "园区总负荷")

    @patch.object(park, "generate_load_profile", side_effect=fake_load)
    def test_park_noise(self, mocked):
        park.simulate_park(
            [park.ParkAsset()],
            n_days=7,
        )

        self.assertEqual(
            mocked.call_args.args[0]["noise_std"],
            0.03,
        )

    @patch.object(park, "generate_load_profile", side_effect=fake_load)
    def test_asset_seed_sequence(self, mocked):
        park.simulate_park(
            [
                park.ParkAsset(),
                park.ParkAsset(),
            ],
            seed=20,
            n_days=7,
        )

        self.assertEqual(
            mocked.call_args_list[0].kwargs["seed"],
            20,
        )

        self.assertEqual(
            mocked.call_args_list[1].kwargs["seed"],
            21,
        )

    @patch.object(park, "generate_load_profile", side_effect=fake_load)
    def test_park_pv_applied_once(self, mocked):
        with patch.object(
            park,
            "_add_pv_to_load",
            side_effect=lambda arr, dates, kw, points: arr - kw,
        ) as pv:
            result = park.simulate_park(
                [
                    park.ParkAsset(power=300),
                    park.ParkAsset(power=500),
                ],
                pv_kw=100,
                n_days=7,
                n_points=24,
            )

        pv.assert_called_once()

        np.testing.assert_array_equal(
            result["load_array"],
            np.full((7, 24), 700.0),
        )

    def test_real_park_reproducible(self):
        assets = [
            park.ParkAsset(power=300),
            park.ParkAsset(power=500),
        ]

        a = park.simulate_park(
            assets,
            seed=25,
            n_days=7,
            n_points=24,
        )

        b = park.simulate_park(
            assets,
            seed=25,
            n_days=7,
            n_points=24,
        )

        np.testing.assert_array_equal(
            a["load_array"],
            b["load_array"],
        )


class TestResampling(unittest.TestCase):

    def test_resolution_inference(self):
        for minutes in (5, 15, 30, 60):
            with self.subTest(minutes=minutes):
                self.assertEqual(
                    fusion._infer_data_resolution(
                        labels(minutes)
                    ),
                    minutes,
                )

    def test_resolution_fallback(self):
        self.assertEqual(
            fusion._infer_data_resolution([]),
            60,
        )

        self.assertEqual(
            fusion._infer_data_resolution(
                ["00:00", "00:00"]
            ),
            60,
        )

    def test_same_resolution(self):
        arr = np.ones((3, 96))
        times = labels(15)

        result, returned = fusion.resample_load_data(
            arr,
            times,
            15,
        )

        self.assertIs(result, arr)
        self.assertIs(returned, times)

    def test_single_point(self):
        arr = np.array([[12.0]])

        result, times = fusion.resample_load_data(
            arr,
            ["00:00"],
            15,
        )

        self.assertEqual(result.shape, (1, 1))
        self.assertEqual(times, ["00:00"])

    def test_mean_downsample(self):
        arr = np.arange(96, dtype=float)[None, :]

        result, times = fusion.resample_load_data(
            arr,
            labels(15),
            60,
        )

        self.assertEqual(result.shape, (1, 24))
        self.assertEqual(len(times), 24)
        self.assertEqual(result[0, 0], 1.5)

    def test_energy_conservation(self):
        rng = np.random.RandomState(9)
        arr = rng.random_sample((7, 96)) * 500

        result, _ = fusion.resample_load_data(
            arr,
            labels(15),
            60,
            method="mean",
        )

        np.testing.assert_allclose(
            arr.sum(axis=1) * 0.25,
            result.sum(axis=1),
        )

    def test_downsample_modes(self):
        arr = np.arange(96, dtype=float)[None, :]

        for method, expected in (
            ("max", 3.0),
            ("min", 0.0),
            ("first", 0.0),
            ("mean", 1.5),
            ("auto", 1.5),
        ):
            with self.subTest(method=method):
                result, _ = fusion.resample_load_data(
                    arr,
                    labels(15),
                    60,
                    method=method,
                )

                self.assertEqual(
                    result[0, 0],
                    expected,
                )

    def test_nanmean_downsample(self):
        arr = np.arange(96, dtype=float)[None, :]
        arr[0, 0] = np.nan

        result, _ = fusion.resample_load_data(
            arr,
            labels(15),
            60,
        )

        self.assertEqual(result[0, 0], 2.0)

    def test_linear_upsample(self):
        arr = np.arange(24, dtype=float)[None, :]

        result, times = fusion.resample_load_data(
            arr,
            labels(60),
            15,
        )

        self.assertEqual(result.shape, (1, 96))
        self.assertEqual(len(times), 96)

        np.testing.assert_allclose(
            result[0, :5],
            [0, 0.25, 0.5, 0.75, 1.0],
        )

        self.assertEqual(result[0, -1], 23)

    def test_forward_upsample(self):
        arr = np.arange(24, dtype=float)[None, :]

        result, _ = fusion.resample_load_data(
            arr,
            labels(60),
            15,
            method="forward",
        )

        np.testing.assert_array_equal(
            result[0, :8],
            [0, 0, 0, 0, 1, 1, 1, 1],
        )

    def test_five_minute_shape(self):
        result, times = fusion.resample_load_data(
            np.ones((2, 96)),
            labels(15),
            5,
        )

        self.assertEqual(result.shape, (2, 288))
        self.assertEqual(len(times), 288)

    def test_unused_method_returns_original(self):
        arr = np.ones((2, 96))

        result, times = fusion.resample_load_data(
            arr,
            labels(15),
            60,
            method="linear",
        )

        self.assertIs(result, arr)
        self.assertEqual(len(times), 96)

    @unittest.skipUnless(HAS_SCIPY, "SciPy 未安装")
    def test_cubic_nonnegative(self):
        arr = np.full((1, 24), -10.0)

        result, _ = fusion.resample_load_data(
            arr,
            labels(60),
            15,
            method="cubic",
        )

        self.assertEqual(result.shape, (1, 96))
        self.assertTrue(np.all(result >= 0))


class TestCurveFusion(unittest.TestCase):

    def setUp(self):
        self.a = np.full((3, 24), 100.0)
        self.b = np.full((2, 24), 150.0)
        self.times = labels(60)

    def test_add(self):
        result, times, meta = fusion.fuse_load_curves(
            self.a,
            self.times,
            self.b,
            self.times,
        )

        self.assertEqual(result.shape, (2, 24))
        self.assertEqual(len(times), 24)

        np.testing.assert_array_equal(result, 250.0)

        self.assertEqual(meta["mode"], "add")
        self.assertEqual(meta["source_days_a"], 3)
        self.assertEqual(meta["source_days_b"], 2)

    def test_subtract_negative_preserved(self):
        result, _, _ = fusion.fuse_load_curves(
            self.a,
            self.times,
            self.b,
            self.times,
            mode="subtract",
        )

        np.testing.assert_array_equal(result, -50.0)

    def test_subtract_zero_label(self):
        _, _, meta = fusion.fuse_load_curves(
            self.a,
            self.times,
            self.a,
            self.times,
            mode="subtract",
        )

        self.assertEqual(
            meta["label"],
            "相减(全零—A=B)",
        )

    def test_weighted(self):
        result, _, meta = fusion.fuse_load_curves(
            self.a,
            self.times,
            self.b,
            self.times,
            mode="weighted",
            weight=0.25,
        )

        np.testing.assert_array_equal(result, 137.5)

        self.assertEqual(
            meta["label"],
            "加权(25%/75%)",
        )

    def test_weight_clamp(self):
        for weight, expected in (
            (-1, 150),
            (2, 100),
        ):
            with self.subTest(weight=weight):
                result, _, _ = fusion.fuse_load_curves(
                    self.a,
                    self.times,
                    self.b,
                    self.times,
                    mode="weighted",
                    weight=weight,
                )

                np.testing.assert_array_equal(
                    result,
                    expected,
                )

    def test_unknown_mode(self):
        result, times, meta = fusion.fuse_load_curves(
            self.a,
            self.times,
            self.b,
            self.times,
            mode="unknown",
        )

        self.assertIsNone(result)
        self.assertIsNone(times)
        self.assertIn("error", meta)

    def test_auto_resample_finer(self):
        b = np.full((2, 96), 150.0)

        result, times, meta = fusion.fuse_load_curves(
            self.a,
            self.times,
            b,
            labels(15),
        )

        self.assertEqual(result.shape, (2, 96))
        self.assertEqual(len(times), 96)

        # 旧元数据记录 A 的原始精度。
        self.assertEqual(meta["resolution"], 60)
        self.assertEqual(meta["n_points"], 96)

    def test_inputs_not_modified(self):
        before_a = self.a.copy()
        before_b = self.b.copy()

        fusion.fuse_load_curves(
            self.a,
            self.times,
            self.b,
            self.times,
            mode="subtract",
        )

        np.testing.assert_array_equal(self.a, before_a)
        np.testing.assert_array_equal(self.b, before_b)


class TestDateAndMonthHelpers(unittest.TestCase):

    def test_has_year(self):
        self.assertTrue(
            fusion._date_has_year("2025-06-29")
        )
        self.assertTrue(
            fusion._date_has_year("06/29/1999")
        )
        self.assertFalse(
            fusion._date_has_year("06-29")
        )

    def test_compact_year_legacy_behavior(self):
        self.assertFalse(
            fusion._date_has_year("20250629")
        )

    def test_extract_year(self):
        self.assertEqual(
            fusion._extract_year("2025/06/29"),
            2025,
        )

        self.assertEqual(
            fusion._extract_year("1999-01-01"),
            0,
        )

    def test_patch_date_year(self):
        result = fusion._patch_date_year(
            [
                "6-9",
                "06/29",
                "6月9日",
                "2024-01-02",
                "未知",
            ],
            2025,
        )

        self.assertEqual(
            result,
            [
                "2025-06-09",
                "2025-06-29",
                "2025-06-09",
                "2024-01-02",
                "未知",
            ],
        )

    def test_slice_normal_month(self):
        data = {
            "date_labels": [
                "2025-06-01",
                "2025-07-01",
                "2025-07-02",
            ],
            "load_array": np.array([
                [10],
                [20],
                [30],
            ]),
            "asset": "资产A",
        }

        result = fusion._slice_to_month(data, "2025-07")

        self.assertEqual(result["load_array"].shape, (2, 1))
        self.assertEqual(result["asset"], "资产A")
        self.assertEqual(len(data["date_labels"]), 3)

    def test_slice_raw_b(self):
        data = {
            "date_labels": [
                "06-01",
                "07-01",
            ],
            "load_array": np.array([[10], [20]]),
        }

        result = fusion._slice_to_month(
            data,
            "2025-07",
            is_raw_b=True,
        )

        self.assertEqual(
            result["date_labels"],
            ["07-01"],
        )

    def test_slice_missing_month_returns_empty(self):
        data = {
            "date_labels": ["2025-06-01"],
            "load_array": np.ones((1, 24)),
        }

        result = fusion._slice_to_month(data, "2025-09")

        # 目标月无匹配时返回空结果，不再回退全量数据
        self.assertEqual(result["date_labels"], [])
        self.assertEqual(result["load_array"].shape, (0, 24))
        self.assertEqual(len(data["date_labels"]), 1)

    def test_slice_raw_b_with_year_labels(self):
        data = {
            "date_labels": ["2025-06-01", "2025-07-01"],
            "load_array": np.array([[10], [20]]),
        }

        result = fusion._slice_to_month(
            data,
            "07",
            is_raw_b=True,
        )

        self.assertEqual(result["date_labels"], ["2025-07-01"])

    def test_slice_none(self):
        self.assertIsNone(
            fusion._slice_to_month(None, "2025-07")
        )


@unittest.skipUnless(HAS_PANDAS, "pandas 未安装")
class TestFusionRawLoading(unittest.TestCase):

    def read_csv(self, content, mapping, time_points=None):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.csv"

            path.write_text(
                content,
                encoding="utf-8",
            )

            return fusion._load_raw_for_fusion(
                path,
                None,
                mapping,
                True,
                "utf-8",
                time_points,
                None,
            )

    def test_wide(self):
        data, error = self.read_csv(
            "日期,A,B\n07-01,10,20\n07-02,30,40\n",
            {
                "date_col": "日期",
                "load_col": "A,B",
                "format_type": "wide",
            },
        )

        self.assertIsNone(error)
        self.assertEqual(data["load_array"].shape, (2, 2))
        self.assertEqual(
            data["time_labels"],
            ["00:00", "12:00"],
        )

        np.testing.assert_array_equal(
            data["load_array"],
            [[10, 20], [30, 40]],
        )

    def test_numeric_column_indices(self):
        data, error = self.read_csv(
            "日期,A,B\n07-01,10,20\n",
            {
                "date_col": "日期",
                "load_col": "1,2",
                "format_type": "wide",
            },
        )

        self.assertIsNone(error)

        np.testing.assert_array_equal(
            data["load_array"],
            [[10, 20]],
        )

    def test_column_list(self):
        data, error = self.read_csv(
            "日期,A,B\n07-01,10,20\n",
            {
                "date_col": "日期",
                "load_col": ["B", "A"],
                "format_type": "wide",
            },
        )

        self.assertIsNone(error)

        np.testing.assert_array_equal(
            data["load_array"],
            [[20, 10]],
        )

    def test_fallback_numeric_columns(self):
        data, error = self.read_csv(
            "日期,资产,A,B\n07-01,1,10,20\n",
            {
                "date_col": "日期",
                "asset_col": "资产",
                "format_type": "wide",
            },
            time_points=1,
        )

        self.assertIsNone(error)

        np.testing.assert_array_equal(
            data["load_array"],
            [[10]],
        )

    def test_wide_invalid_number_to_nan(self):
        data, error = self.read_csv(
            "日期,A,B\n07-01,错误,20\n",
            {
                "date_col": "日期",
                "load_col": "A,B",
                "format_type": "wide",
            },
        )

        self.assertIsNone(error)
        self.assertTrue(np.isnan(data["load_array"][0, 0]))

    def test_long_datetime_split(self):
        data, error = self.read_csv(
            "时间,负荷\n"
            "2025-07-01 00:00,10\n"
            "2025-07-01 00:15,20\n"
            "2025-07-02 00:00,30\n",
            {
                "date_col": "时间",
                "load_col": "负荷",
                "format_type": "long",
            },
        )

        self.assertIsNone(error)
        self.assertEqual(data["load_array"].shape, (2, 2))

        self.assertEqual(
            data["date_labels"],
            ["2025-07-01", "2025-07-02"],
        )

        self.assertTrue(
            np.isnan(data["load_array"][1, 1])
        )

    def test_long_missing_date(self):
        data, error = self.read_csv(
            "负荷\n100\n",
            {
                "date_col": "日期",
                "load_col": "负荷",
                "format_type": "long",
            },
        )

        self.assertIsNone(data)
        self.assertIn("未找到日期列", error)

    def test_no_numeric_load_column(self):
        data, error = self.read_csv(
            "日期,备注\n07-01,说明\n",
            {
                "date_col": "日期",
                "format_type": "wide",
            },
        )

        self.assertIsNone(data)
        self.assertEqual(error, "未找到有效负荷数据列")


class TestPVMonthMatching(unittest.TestCase):

    def test_exact_month(self):
        result = auto_match_pv_months(
            ["2025-01", "2025-07"],
            ["01", "07"],
        )

        self.assertEqual(
            result,
            {
                "2025-01": "01",
                "2025-07": "07",
            },
        )

    def test_ignore_year(self):
        result = auto_match_pv_months(
            ["2025-07"],
            ["2024-07"],
        )

        self.assertEqual(
            result["2025-07"],
            "2024-07",
        )

    def test_nearest_month(self):
        result = auto_match_pv_months(
            ["2025-07"],
            ["03", "08"],
        )

        self.assertEqual(result["2025-07"], "08")

    def test_equal_distance_first_sorted(self):
        result = auto_match_pv_months(
            ["2025-07"],
            ["08", "06"],
        )

        self.assertEqual(result["2025-07"], "06")

    def test_not_circular_distance(self):
        result = auto_match_pv_months(
            ["2025-12"],
            ["01", "09"],
        )

        self.assertEqual(result["2025-12"], "09")

    def test_empty_pv_months(self):
        result = auto_match_pv_months(
            ["2025-01"],
            [],
        )

        self.assertEqual(result, {})

    def test_empty_load_months(self):
        self.assertEqual(
            auto_match_pv_months([], ["01"]),
            {},
        )

    def test_manual_multi_selection(self):
        model = PVMonthMatchModel(
            ["2025-01", "2025-02"],
            ["01", "02"],
        )

        model.apply_match(
            ["2025-01", "2025-02"],
            "02",
        )

        self.assertEqual(
            model.confirm(),
            {
                "2025-01": "02",
                "2025-02": "02",
            },
        )

    def test_only_checked_returned(self):
        model = PVMonthMatchModel(
            ["2025-01", "2025-02"],
            ["01", "02"],
        )

        model.set_checked("2025-01", False)

        self.assertEqual(
            model.confirm(),
            {"2025-02": "02"},
        )

    def test_auto_match_resets_manual_mapping(self):
        model = PVMonthMatchModel(
            ["2025-01"],
            ["01", "02"],
        )

        model.apply_match(["2025-01"], "02")
        self.assertEqual(model.match_map["2025-01"], "02")

        model.auto_match()

        self.assertEqual(model.match_map["2025-01"], "01")

    def test_auto_match_keeps_checked_state(self):
        model = PVMonthMatchModel(
            ["2025-01", "2025-02"],
            ["01", "02"],
        )

        model.set_checked("2025-01", False)
        model.auto_match()

        self.assertEqual(
            model.confirm(),
            {"2025-02": "02"},
        )

    def test_match_map_defensive_copy(self):
        model = PVMonthMatchModel(
            ["2025-01"],
            ["01"],
        )

        mapping = model.match_map
        mapping.clear()

        self.assertEqual(
            model.match_map,
            {"2025-01": "01"},
        )

    def test_unmatched_rows(self):
        model = PVMonthMatchModel(
            ["2025-01"],
            [],
        )

        self.assertEqual(
            model.rows()[0]["pv_month"],
            "?",
        )

        self.assertEqual(model.confirm(), {})


if __name__ == "__main__":
    unittest.main()
