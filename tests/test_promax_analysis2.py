from __future__ import annotations

import ast
import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from pro_max.analysis import _shared
from pro_max.analysis import extensions as ext
from pro_max.analysis import html_report
from pro_max.analysis.comparison import (
    GlobalEconomics,
    Scenario,
    Scheme,
    SensitivityModel,
    compare_scenarios,
    compare_schemes,
    default_scenarios,
    normalize_sensitivity_params,
)
from pro_max.analysis.extension_html import _ext_html_section
from pro_max.analysis.forecast import (
    ForecastConfig,
    ForecastEngine,
    ForecastResult,
)
from pro_max.analysis.mpc import (
    MPCConfig,
    MPCController,
    MPCStep,
)
from pro_max.analysis.project import (
    build_project_state,
    load_project,
    project_defaults,
    resolve_output_dir,
    save_project,
)
from pro_max.analysis.pv import (
    compute_net_load,
    simulate_pv_profile,
)
from pro_max.analysis.settlement_extra import (
    AnnualSettlement,
    calc_demand_saving,
    calc_energy_saving,
    calc_monthly_settlement,
    calc_payback_timeline,
)
from pro_max.analysis.simulation import (
    _simulate_daily_dispatch,
    simulate_daily_dispatch,
)


class _PeriodType:
    CHARGE = "charge"
    DISCHARGE = "discharge"
    CHARGE_LABEL = "充电"
    DISCHARGE_LABEL = "放电"


def _parse(value):
    hour, minute = str(value).split(":")[:2]
    return int(hour) * 60 + int(minute)


def _expand(periods):
    result = []

    for p in periods:
        if p["start"] <= p["end"]:
            result.append(dict(p))
        else:
            result.append({**p, "end": 24})
            result.append({**p, "start": 0})

    return result


def _labels(n=24):
    step = 1440 // n
    return [
        f"{i * step // 60:02d}:{i * step % 60:02d}"
        for i in range(n)
    ]


PERIODS = [
    {"start": 0, "end": 8, "type": "charge"},
    {"start": 9, "end": 12, "type": "discharge"},
    {"start": 18, "end": 21, "type": "discharge"},
]


class AnalysisCase(unittest.TestCase):
    def setUp(self):
        bindings = {
            "_parse_min": _parse,
            "_normalize_time_column_name": str,
            "_expand_overnight": _expand,
            "PeriodType": _PeriodType,
            "BESS_SOC_MIN": 0.05,
            "BESS_SOC_MAX": 0.95,
            "CITY_SUNSHINE_HOURS": {"杭州": 4.0},
            "INDUSTRY_TEMPLATES": {},
            "EXT_CONFIG": {},
            "ENGINE_MODE_META": {
                "professional": {
                    "icon": "P",
                    "label": "专业模式",
                },
                "basic": {
                    "icon": "B",
                    "label": "基础模式",
                },
            },
        }

        context = patch.dict(
            _shared._BINDINGS,
            bindings,
            clear=True,
        )
        context.start()
        self.addCleanup(context.stop)


class TestForecast(AnalysisCase):
    def test_defaults(self):
        cfg = ForecastConfig()
        self.assertEqual(cfg.horizon_hours, 168)
        self.assertEqual(cfg.history_days, 60)
        self.assertEqual(cfg.freq_minutes, 15)
        self.assertEqual(cfg.confidence_levels, (0.80, 0.95))
        self.assertTrue(cfg.auto_model)

    def test_feature_shape_and_lags(self):
        values = np.arange(50, dtype=float)
        features = ForecastEngine()._build_features(values, 4)

        self.assertEqual(features.shape, (50, 9))
        self.assertEqual(features[30, 0], 29)
        self.assertEqual(features[30, 1], 26)
        self.assertEqual(features[30, 2], 2)
        self.assertEqual(features[4, 3], 2)
        self.assertEqual(features[4, 5], 4)
        self.assertAlmostEqual(features[0, 7], 1.0)

    def test_naive_short_history(self):
        pred, error = ForecastEngine._naive(
            np.array([1.0, 2.0]),
            6,
        )
        np.testing.assert_array_equal(
            pred,
            [1, 2, 1, 2, 1, 2],
        )
        self.assertEqual(error, 1.5)

    def test_naive_long_history_no_empty_slice(self):
        # 历史 60 点、预测 7 点：旧写法 train[-7:14] 切出空数组
        pred, error = ForecastEngine._naive(
            np.arange(60, dtype=float),
            7,
        )
        np.testing.assert_array_equal(
            pred,
            np.arange(53, 60, dtype=float),
        )
        # 真实的滞后差分误差：|x[t] - x[t-7]| = 7（旧实现拿模板和自己比，恒 0）
        self.assertEqual(error, 7.0)

    def test_inverse_error_ensemble(self):
        engine = ForecastEngine()

        pred = engine._select_models(
            {
                "naive": np.array([10.0, 10.0]),
                "ses": np.array([30.0, 30.0]),
            },
            {"naive": 1.0, "ses": 3.0},
            2,
        )

        np.testing.assert_allclose(pred, [15, 15])
        self.assertEqual(
            engine._best_model,
            "ensemble(naive+ses)",
        )

    def test_auto_model_false_selects_minimum(self):
        engine = ForecastEngine(
            ForecastConfig(auto_model=False)
        )

        pred = engine._select_models(
            {
                "naive": np.array([10.0]),
                "ses": np.array([20.0]),
            },
            {"naive": 3.0, "ses": 1.0},
            1,
        )

        self.assertEqual(engine._best_model, "ses")
        self.assertEqual(pred[0], 20)

    def test_no_models(self):
        engine = ForecastEngine()
        point = engine._select_models({}, {}, 4)

        np.testing.assert_array_equal(point, np.zeros(4))
        self.assertEqual(engine._best_model, "none")

    def test_fit_result(self):
        cfg = ForecastConfig(
            horizon_hours=24,
            freq_minutes=60,
        )
        engine = ForecastEngine(cfg)
        point = np.arange(24, dtype=float) + 100
        loads = np.tile(point, (15, 1))

        with patch.object(
            engine,
            "_fit_candidates",
            return_value=(
                {"naive": point},
                {"naive": 1.0},
                {},
            ),
        ), patch.object(
            engine,
            "_holiday_adjustment",
            side_effect=lambda x, *a: (x, None),
        ):
            result = engine.fit_predict(loads)

        self.assertEqual(len(result.point), 24)
        self.assertEqual(len(result.history), 24 * 7)
        self.assertEqual(result.mape, 0.0)
        self.assertEqual(result.rmse, 0.0)

        np.testing.assert_allclose(
            result.scenarios["optimistic"],
            point * 0.92,
        )
        np.testing.assert_allclose(
            result.scenarios["pessimistic"],
            point * 1.12,
        )

        self.assertIn("base", result.decomposition)
        self.assertIn("daily_pattern", result.decomposition)

    def test_cold_start(self):
        engine = ForecastEngine()
        engine._best_model = "naive"

        template = {
            "工厂": {
                "daily_load_factor": 1.0,
                "month_factors": [1.25] * 12,
            }
        }

        with patch.dict(
            _shared._BINDINGS,
            {"INDUSTRY_TEMPLATES": template},
        ):
            result = engine._cold_start(
                np.full((2, 24), 100.0),
                np.full(24, 100.0),
                None,
            )

        np.testing.assert_allclose(result, np.full(24, 110.0))
        self.assertEqual(
            engine._best_model,
            "naive+template(工厂)",
        )

    def test_first_point_peak_recommendations(self):
        engine = ForecastEngine()
        result = engine._recommendations(
            np.array([100.0, 50.0]),
            2,
        )
        self.assertGreaterEqual(len(result), 2)

    def test_online_history_capped(self):
        engine = ForecastEngine()

        for _ in range(105):
            engine.online_update(
                np.array([100.0]),
                np.array([80.0]),
            )

        self.assertEqual(len(engine._metrics_history), 100)
        self.assertAlmostEqual(
            engine._metrics_history[-1]["mape"],
            20.0,
        )

    def test_csv_partial_final_day(self):
        result = ForecastResult(
            point=np.arange(25, dtype=float)
        )

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "forecast.csv"

            result.to_csv(
                path,
                freq_minutes=60,
                start_date="2026-01-01",
            )

            with path.open(
                encoding="utf-8-sig",
                newline="",
            ) as stream:
                rows = list(csv.reader(stream))

            self.assertEqual(rows[0][0], "日期")
            self.assertEqual(rows[0][1], "00:00")
            self.assertEqual(rows[0][-1], "23:00")
            self.assertEqual(rows[1][0], "2026-01-01")
            self.assertEqual(rows[2][0], "2026-01-02")
            self.assertEqual(rows[2][1], "24.00")
            self.assertEqual(rows[2][2], "")


class TestMPC(AnalysisCase):
    def test_defaults(self):
        cfg = MPCConfig()

        self.assertEqual(cfg.horizon_steps, 96)
        self.assertEqual(cfg.battery_capacity_kwh, 500)
        self.assertEqual(cfg.battery_power_kw, 250)
        self.assertEqual(cfg.soc_min, 0.05)
        self.assertEqual(cfg.soc_max, 0.95)

    def test_greedy_without_pv(self):
        controller = MPCController()

        controller._engine.fit_predict = Mock(
            return_value=ForecastResult(
                point=np.full(24, 100.0)
            )
        )

        with patch.object(
            controller,
            "_milp_plan",
            return_value=None,
        ):
            result = controller.optimize(
                np.full((5, 24), 100.0)
            )

        self.assertEqual(len(result.steps), 24)
        self.assertEqual(len(result.soc_trajectory), 25)
        self.assertEqual(result.total_charge_kwh, 0)
        self.assertAlmostEqual(
            result.total_discharge_kwh,
            23.75,
        )
        self.assertAlmostEqual(
            result.total_saving,
            23.75 * 1.1,
        )
        self.assertAlmostEqual(
            result.soc_trajectory[-1],
            0.05,
        )
        self.assertEqual(result.steps[0].action, "idle")
        self.assertEqual(result.steps[9].action, "discharge")

    def test_pv_charge_and_net_load(self):
        controller = MPCController()

        controller._engine.fit_predict = Mock(
            return_value=ForecastResult(
                point=np.full(24, 100.0)
            )
        )

        pv = np.zeros((1, 24))
        pv[0, 0] = 20

        with patch.object(
            controller,
            "_milp_plan",
            return_value=None,
        ):
            result = controller.optimize(
                np.full((5, 24), 100.0),
                pv_array=pv,
            )

        self.assertEqual(result.steps[0].action, "charge")
        self.assertEqual(result.steps[0].predicted_load, 80)
        self.assertEqual(result.total_charge_kwh, 20)
        self.assertAlmostEqual(
            result.steps[0].cost_saving,
            -20 * 0.3,  # v3.2.5fix: 充电成本不再打三折（旧期望 -20*0.3*0.3）
        )

    def test_milp_guidance(self):
        controller = MPCController()

        controller._engine.fit_predict = Mock(
            return_value=ForecastResult(
                point=np.full(24, 200.0)
            )
        )

        plan = [(50, 0)] + [(0, 0)] * 23

        with patch.object(
            controller,
            "_milp_plan",
            return_value=plan,
        ):
            result = controller.optimize(
                np.full((1, 24), 200.0)
            )

        self.assertEqual(result.steps[0].power_kw, 50)
        self.assertIn(
            "策略: MILP+贪心",
            result.recommendations,
        )

    def test_execution_and_feedback(self):
        controller = MPCController()
        controller._engine.online_update = Mock()

        for _ in range(24):
            index = controller.record_execution(
                MPCStep(
                    soc_after=0.4,
                    predicted_load=100,
                )
            )
            controller.feedback(110, index)

        self.assertEqual(len(controller._history), 24)
        self.assertEqual(controller._soc, 0.4)
        controller._engine.online_update.assert_called_once()

        actual, predicted = (
            controller._engine.online_update.call_args.args
        )

        np.testing.assert_array_equal(actual, np.full(24, 110))
        np.testing.assert_array_equal(predicted, np.full(24, 100))


class TestSimulation(AnalysisCase):
    def test_zero_capacity(self):
        result = simulate_daily_dispatch(
            np.zeros((2, 24)),
            _labels(),
            [],
            0,
            100,
        )

        self.assertEqual(
            result["soc_trajectory"].shape,
            (2, 24),
        )
        self.assertEqual(result["final_soc"], 0)

    def test_single_point(self):
        result = _simulate_daily_dispatch(
            np.zeros((2, 1)),
            ["00:00"],
            [],
            500,
            100,
        )

        self.assertEqual(
            result["soc_trajectory"].shape,
            (2, 2),
        )

    def test_transformer_limit(self):
        result = _simulate_daily_dispatch(
            np.full((1, 24), 890.0),
            _labels(),
            [{"start": 0, "end": 1, "type": "charge"}],
            500,
            100,
            transformer_capacity=1000,
        )

        self.assertEqual(
            result["transformer_limit_events"],
            1,
        )
        self.assertEqual(result["charge_kwh"][0], 10)
        self.assertAlmostEqual(result["final_soc"], 21.8)

    def test_nan_legacy_trajectory(self):
        load = np.full((1, 24), 100.0)
        load[0, 0] = np.nan

        result = _simulate_daily_dispatch(
            load,
            _labels(),
            [],
            500,
            100,
        )

        # v0.6.1：NaN 时刻不动作，SOC 轨迹沿用当前值（旧版停在初始化的 0%）
        self.assertEqual(result["soc_trajectory"][0, 1], 20)
        self.assertEqual(result["soc_trajectory"][0, 2], 20)

    def test_first_period_wins(self):
        periods = [
            {"start": 0, "end": 8, "type": "other"},
            {"start": 0, "end": 8, "type": "charge"},
        ]

        result = _simulate_daily_dispatch(
            np.zeros((1, 24)),
            _labels(),
            periods,
            500,
            100,
        )

        self.assertEqual(result["charge_kwh"][0], 0)


class TestPV(AnalysisCase):
    def test_net_load_preserves_export(self):
        actual = compute_net_load(
            [[100, 50]],
            [[40, 80]],
        )
        np.testing.assert_array_equal(actual, [[60, -30]])

    def test_offline_shape_and_night(self):
        profile, meta = simulate_pv_profile(
            np.zeros((3, 96)),
            _labels(96),
            100,
        )

        self.assertEqual(profile.shape, (3, 96))
        self.assertEqual(profile[0, 0], 0)
        self.assertGreater(profile[0, 48], 0)
        np.testing.assert_array_equal(profile[0], profile[2])

        self.assertEqual(meta["model"], "sine_simplified")
        self.assertFalse(meta["online"])
        self.assertEqual(meta["temp_derate"], 0.9125)

    def test_offline_integral(self):
        profile, meta = simulate_pv_profile(
            np.zeros((1, 96)),
            _labels(96),
            100,
            latitude=30,
            tilt_angle=30,
        )

        integrate = getattr(np, "trapezoid", None)
        if integrate is None:
            integrate = np.trapz

        daily = integrate(profile[0], np.arange(96) / 4)

        self.assertAlmostEqual(
            daily,
            100 * 4.0 * 1.15 * 0.80 * 0.9125,
            places=6,
        )
        self.assertEqual(meta["tilt_correction"], 1.15)

    def test_online_mock(self):
        response = Mock()
        response.read.return_value = json.dumps({
            "outputs": {
                "hourly": [{"P": 1000}] * 24,
            }
        }).encode()

        context = Mock()
        context.__enter__ = Mock(return_value=response)
        context.__exit__ = Mock(return_value=False)

        with patch(
            "pro_max.analysis.pv.urllib.request.urlopen",
            return_value=context,
        ):
            profile, meta = simulate_pv_profile(
                np.zeros((1, 24)),
                _labels(),
                100,
                use_online=True,
                latitude=30,
                longitude=120,
            )

        self.assertTrue(meta["online"])
        self.assertEqual(meta["annual_kwh_est"], 24)
        self.assertEqual(profile[0, 0], 1000)

    def test_online_failure_falls_back(self):
        with patch(
            "pro_max.analysis.pv.urllib.request.urlopen",
            side_effect=OSError("offline"),
        ):
            profile, meta = simulate_pv_profile(
                np.zeros((1, 24)),
                _labels(),
                100,
                use_online=True,
                latitude=30,
                longitude=120,
            )

        self.assertEqual(profile.shape, (1, 24))
        self.assertFalse(meta["online"])


class TestExtensions(AnalysisCase):
    def test_rainflow_short(self):
        for seq in ([], [0.2], [0.2, 0.8]):
            result = ext._rainflow_cycle_count(seq)
            self.assertEqual(result["equivalent_full_cycles"], 0)
            self.assertEqual(result["half_cycles"], [])

    def test_rainflow_simple_cycle(self):
        result = ext._rainflow_cycle_count(
            [0.2, 0.8, 0.2],
            1000,
        )

        self.assertEqual(result["half_cycles"], 2)
        self.assertEqual(result["equivalent_full_cycles"], 0.6)
        self.assertEqual(result["total_throughput_kwh"], 1200)

    def test_rainflow_percent_equivalence(self):
        a = ext._rainflow_cycle_count([0.2, 0.8, 0.2])
        b = ext._rainflow_cycle_count([20, 80, 20])
        self.assertEqual(a, b)

    def test_rainflow_flat(self):
        result = ext._rainflow_cycle_count([0.5] * 50)
        self.assertEqual(result["note"], "无有效循环")

    def test_peak_history_min(self):
        result = ext._peak_predict_sarima(
            [100, 120, np.nan],
            history_min=14,
        )

        self.assertEqual(result["status"], "skipped")
        self.assertIn("2天", result["note"])

    def test_degradation_lfp(self):
        result = ext._estimate_degradation(365)

        self.assertEqual(result["year5_soh_pct"], 89.4)
        self.assertEqual(result["year10_soh_pct"], 78.9)
        self.assertEqual(result["replacement_year"], 15)
        self.assertEqual(result["cal_loss_rate"], 1.2)
        self.assertEqual(result["cyc_loss_rate"], 0.0025)

    def test_degradation_nmc(self):
        result = ext._estimate_degradation(
            365,
            chemistry="NMC",
        )

        self.assertEqual(result["year5_soh_pct"], 83.7)
        self.assertEqual(result["replacement_year"], 10)

    def test_degradation_clamping(self):
        result = ext._estimate_degradation(
            -1,
            chemistry="unknown",
            ambient_temp_c=120,
            project_life_years=0,
        )

        self.assertEqual(result["chemistry"], "LFP")
        self.assertEqual(result["cycles_per_year"], 0)
        self.assertEqual(result["ambient_temp_c"], 80)
        self.assertEqual(len(result["yearly_soh_pct"]), 1)

    def test_degradation_temperature(self):
        cold = ext._estimate_degradation(365, ambient_temp_c=15)
        hot = ext._estimate_degradation(365, ambient_temp_c=45)

        self.assertGreater(
            cold["year10_soh_pct"],
            hot["year10_soh_pct"],
        )

    def test_soc_30_day_limit(self):
        seq = ext._simulate_soc_for_rainflow(
            np.ones((365, 24)),
            _labels(),
            PERIODS,
            1000,
            500,
        )

        self.assertEqual(len(seq), 30 * 24)
        self.assertTrue(np.all(seq >= 0.05))
        self.assertTrue(np.all(seq <= 0.95))

    def test_sequential_targets(self):
        load = np.ones((2, 24))
        load[0, 10] = 300
        load[1, 11] = 400
        load[1, 19] = 500

        result = ext._sequential_plan(
            load,
            _labels(),
            PERIODS,
            1000,
            500,
        )

        self.assertEqual(result["phase1_charge_windows"], 1)
        self.assertEqual(result["phase1_discharge_windows"], 2)
        self.assertEqual(result["phase2_peak_targets"], 4)
        self.assertEqual(
            result["phase2_top3_peaks"][0]["load_kw"],
            500,
        )
        self.assertEqual(
            result["phase3_daily_charge_headroom_kwh"],
            800,
        )

    def test_extensions_annualization(self):
        config = {
            "rainflow": {"enabled": True},
            "degradation": {"enabled": True},
        }

        with patch.object(
            ext,
            "_rainflow_cycle_count",
            return_value={"equivalent_full_cycles": 30},
        ):
            result = ext._run_extensions(
                {
                    "load_array": np.ones((90, 24)),
                    "time_labels": _labels(),
                },
                {},
                config=config,
            )

        self.assertAlmostEqual(
            result["degradation"]["cycles_per_year"],
            365,
        )

    def test_extensions_tuple_periods(self):
        result = ext._run_extensions(
            {
                "load_array": np.ones((2, 24)),
                "time_labels": _labels(),
                "periods": [
                    (0, 8, "valley"),
                    (9, 12, "peak"),
                ],
            },
            {},
            config={},
        )

        self.assertEqual(
            result["sequential_plan"]["phase1_charge_windows"],
            1,
        )
        self.assertEqual(
            result["sequential_plan"]["phase1_discharge_windows"],
            1,
        )

    def test_joint_lp_invalid_dimensions(self):
        result = ext._joint_optimize_lp(
            np.ones(10),
            [],
            [],
            {},
            1000,
            500,
        )

        self.assertEqual(result["status"], "skipped")

    @unittest.skipUnless(
        importlib.util.find_spec("scipy") is not None,
        "scipy 未安装",
    )
    def test_joint_lp_small(self):
        result = ext._joint_optimize_lp(
            np.full((2, 24), 300.0),
            _labels(),
            PERIODS,
            {"peak": 1.1, "valley": 0.3, "flat": 0.7},
            500,
            250,
        )

        self.assertEqual(result["status"], "ok", result)
        self.assertEqual(len(result["optimal_soc_kwh"]), 48)
        self.assertLessEqual(
            result["soc_consistency_error_kwh"],
            0.001,
        )

    def test_extension_html_empty(self):
        self.assertEqual(_ext_html_section({}), "")
        self.assertEqual(
            _ext_html_section({
                "peak_predict": {"status": "skipped"}
            }),
            "",
        )

    def test_extension_html_sections(self):
        html = _ext_html_section({
            "rainflow": ext._rainflow_cycle_count([0, 1, 0]),
            "degradation": ext._estimate_degradation(365),
        })

        self.assertIn("Rainflow", html)
        self.assertIn("Arrhenius", html)
        self.assertIn("逐年SOH", html)


class TestComparison(AnalysisCase):
    def test_scheme_force_and_billing(self):
        diagnose = Mock(side_effect=[
            {
                "economics": {
                    "annual_revenue": 100,
                    "payback_years": 5,
                }
            },
            {
                "economics": {
                    "annual_revenue": 200,
                    "payback_years": 6,
                }
            },
        ])

        result = compare_schemes(
            np.ones((1, 24)),
            _labels(),
            ["2026-01-01"],
            "浙江",
            1,
            scheme_a=Scheme(200, 400),
            scheme_b=Scheme(300, 600),
            diagnose_fn=diagnose,
        )

        first, second = diagnose.call_args_list

        self.assertEqual(first.kwargs["billing"], {"value": 200})
        self.assertEqual(second.kwargs["billing"], {"value": 300})
        self.assertEqual(first.kwargs["force_power_kw"], 200)
        self.assertEqual(second.kwargs["force_capacity_kwh"], 600)

        self.assertEqual(result["rows"][2][3], "B优")
        self.assertEqual(result["rows"][3][3], "A优")
        self.assertEqual(len(result["rows"]), 8)

    def test_scheme_tie_reports_tie(self):
        # v3.2.31fix: 平局不再判 B 优（原 va==vb 走 else → B）。
        result = compare_schemes(
            np.zeros((1, 24)),
            _labels(),
            [],
            "浙江",
            1,
            diagnose_fn=lambda *args, **kwargs: {},
        )

        self.assertEqual(result["rows"][2][3], "持平")
        self.assertEqual(result["rows"][5][3], "持平")

    def test_default_scenarios(self):
        scenarios = default_scenarios({
            "power_kW": 450,
            "capacity_kWh": 900,
        })

        self.assertEqual(scenarios[0].label, "当前配置")
        self.assertEqual(scenarios[0].power_kw, 450)
        self.assertEqual(scenarios[2].efficiency, 88)

    def test_scenario_best(self):
        calc = Mock(side_effect=[
            {"irr": 8.0, "npv": 100},
            {"irr": 12.0, "npv": 200},
        ])

        result = compare_scenarios(
            calc,
            [
                Scenario("A", 200, 400),
                Scenario("B", 300, 600),
                Scenario("C", 400, 800, enabled=False),
            ],
            global_economics=GlobalEconomics(1200, 35, 15),
        )

        self.assertEqual(result["best_index"], 1)
        self.assertEqual(result["best_irr"], 12.0)
        self.assertIsNone(result["results"][2])
        self.assertEqual(calc.call_count, 2)
        self.assertEqual(
            calc.call_args_list[0].args,
            (200, 400, 90, 90, 1200, 35, 15),
        )

    def test_scenario_failure_isolated(self):
        calc = Mock(side_effect=[
            ValueError("bad"),
            {"irr": 5},
            {"irr": 5},
        ])

        result = compare_scenarios(calc)

        self.assertIsNone(result["results"][0])
        self.assertEqual(result["best_index"], 1)
        self.assertEqual(result["displays"][0]["status"], "error")

    def test_slider_normalization(self):
        values = normalize_sensitivity_params({
            "peak_price": 1.2,
            "system_cost": 1.4,
            "efficiency": 90,
            "degradation": 1.5,
        })

        self.assertEqual(values["peak_price"], 1.2)
        self.assertEqual(values["system_cost"], 1.4)
        self.assertEqual(values["efficiency"], 0.90)
        self.assertEqual(values["degradation"], 0.015)

    def test_slider_ticks(self):
        model = SensitivityModel()
        model.set_tick("efficiency", 200)
        model.set_tick("degradation", 20)

        result = model.get_params_normalized()
        self.assertAlmostEqual(result["efficiency"], 0.96)
        self.assertAlmostEqual(result["degradation"], 0.02)


class TestSettlement(AnalysisCase):
    def test_demand_and_energy(self):
        self.assertEqual(calc_demand_saving(500, 400, 40), 4000)
        self.assertEqual(calc_demand_saving(400, 500, 40), -4000)
        self.assertEqual(calc_energy_saving(900, 700), 200)

    def test_monthly(self):
        result = calc_monthly_settlement(
            "2026-01",
            [100, 100],
            [0.3, 1.1],
            500,
            400,
            40,
            50,
            100,
        )

        self.assertAlmostEqual(
            result.energy_cost_without_bess, 140
        )
        self.assertAlmostEqual(
            result.energy_cost_with_bess, 100
        )
        self.assertAlmostEqual(result.energy_saving, 40)
        self.assertAlmostEqual(result.demand_saving, 4000)
        self.assertAlmostEqual(result.total_saving, 4040)
        self.assertEqual(result.bess_cycles, 0.5)

    def test_ratio_clamp_and_zero_capacity(self):
        result = calc_monthly_settlement(
            "2026-01",
            [100, 100],
            [0.3, 1.1],
            500,
            400,
            40,
            50,
            0,
            energy_savings_ratio=-1,
        )

        self.assertEqual(result.energy_saving, 0)
        self.assertEqual(result.bess_cycles, 0)

    def test_payback_zero_based(self):
        result = calc_payback_timeline(100, [30, 40, 50])

        self.assertEqual(result["payback_month"], 2)
        self.assertEqual(
            result["cumulative_savings"],
            [30, 70, 120],
        )
        self.assertEqual(
            result["remaining_investment"],
            [70, 30, -20],
        )

    def test_no_payback(self):
        self.assertEqual(
            calc_payback_timeline(100, [])["payback_month"],
            -1,
        )

    def test_annual_object(self):
        annual = AnnualSettlement(
            year=2026,
            monthly_settlements=[],
            total_energy_saving=0,
            total_demand_saving=0,
            total_saving=0,
            total_cycles=0,
            avg_monthly_demand_reduction_kw=0,
        )
        self.assertEqual(annual.year, 2026)


class TestProject(AnalysisCase):
    def test_defaults_are_independent(self):
        a = project_defaults()
        b = project_defaults()

        a["plot_options"]["mark_anomalies"] = True

        self.assertFalse(
            b["plot_options"]["mark_anomalies"]
        )

    def test_save_load_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / "中文负荷.csv"
            data.write_text("日期,00:00", encoding="utf-8")

            path = root / "储能项目.hproj"

            state = build_project_state(
                file_list=[data, root / "missing.csv"],
                output_dir=str(root),
                global_multiplier=2.5,
                active_province="浙江",
                mappings={"原始功率": "负荷"},
                app_settings={"quick_mode": True},
            )

            ok, message = save_project(state, path)
            self.assertTrue(ok, message)

            loaded, message = load_project(path)

            self.assertIsNotNone(loaded)
            self.assertEqual(loaded["version"], "2.28")
            self.assertEqual(loaded["global_multiplier"], 2.5)
            self.assertEqual(loaded["active_province"], "浙江")
            self.assertEqual(loaded["file_list"], [str(data)])
            self.assertTrue(loaded["quick_mode"])
            self.assertEqual(
                resolve_output_dir(loaded),
                str(root),
            )

            previous = path.read_bytes()
            state["global_multiplier"] = 3

            ok, message = save_project(state, path)
            self.assertTrue(ok, message)

            backup = Path(str(path) + ".bak")
            self.assertEqual(backup.read_bytes(), previous)

    def test_missing_file(self):
        state, message = load_project(
            "/path-that-does-not-exist/test.hproj"
        )
        self.assertIsNone(state)
        self.assertIn("不存在", message)

    def test_invalid_project_formats(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "broken.hproj"

            for raw, expected in (
                ("", "为空"),
                ("{", "格式错误"),
                ("[]", "JSON对象"),
                ("{}", "缺少版本号"),
            ):
                with self.subTest(raw=raw):
                    path.write_text(raw, encoding="utf-8")
                    state, message = load_project(path)
                    self.assertIsNone(state)
                    self.assertIn(expected, message)

    def test_old_and_future_versions(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.hproj"

            for version in ("2.15", "2.25", "2.28", "9.99"):
                with self.subTest(version=version):
                    path.write_text(
                        json.dumps({
                            "version": version,
                            "file_list": [],
                        }),
                        encoding="utf-8",
                    )

                    state, message = load_project(path)
                    self.assertIsNotNone(state, message)
                    self.assertEqual(state["version"], version)

    def test_missing_data_file_is_skipped(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.hproj"

            path.write_text(
                json.dumps({
                    "version": "2.28",
                    "file_list": [
                        str(Path(folder) / "deleted.csv")
                    ],
                }),
                encoding="utf-8",
            )

            state, message = load_project(path)
            self.assertEqual(state["file_list"], [])
            self.assertIn("0 个文件", message)


class TestHTML(AnalysisCase):
    def test_clean_economics(self):
        original = {
            "annual_charge_kwh": "bad",
            "annual_discharge_kwh": None,
            "npv": True,
            "annual_cycles": 365,
        }

        cleaned = html_report._clean_economics(original)

        self.assertEqual(cleaned["annual_charge_kwh"], 0)
        self.assertEqual(cleaned["annual_discharge_kwh"], 0)
        self.assertEqual(cleaned["npv"], 0)
        self.assertEqual(cleaned["daily_cycles"], 1)
        self.assertEqual(original["annual_charge_kwh"], "bad")

    def test_pct(self):
        self.assertEqual(html_report._pct(30, 100), 30)
        self.assertEqual(html_report._pct(10, 0), 0)

    def test_fallback_report(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "report.html"

            diagnostic = {
                "total_days": 2,
                "extensions": {
                    "degradation": ext._estimate_degradation(365)
                },
            }

            econ = {
                "npv": None,
                "annual_cycles": 365,
                "annual_benefit": 10000,
                "annual_arbitrage": 8000,
                "demand_saving": 2000,
                "monte_carlo": {
                    "irr": {
                        "p10": 5,
                        "p50": 10,
                        "p90": 15,
                    },
                    "loss_probability": 3,
                    "n_simulations": 1000,
                },
            }

            with patch.object(
                html_report,
                "TEMPLATE_PATH",
                root / "missing-template.html",
            ):
                ok, message = html_report.generate_html_report(
                    {
                        "2026-01": {
                            "load_array": np.array([
                                [100, 200],
                                [150, 250],
                            ])
                        }
                    },
                    econ,
                    diagnostic,
                    path,
                    company_name="A&B",
                    project_name="<script>alert(1)</script>",
                    engine_mode="basic",
                    pv_config={
                        "annual_kwh": "missing",
                        "efficiency": 0.8,
                    },
                )

            self.assertTrue(ok, message)
            self.assertEqual(message, path)

            text = path.read_text(encoding="utf-8")

            self.assertNotIn("<script>alert(1)</script>", text)
            self.assertIn("&lt;script&gt;", text)
            self.assertIn("A&amp;B", text)
            self.assertIn("175.0", text)
            self.assertIn("250.0", text)
            self.assertIn("光伏配置", text)
            self.assertIn("蒙特卡洛风险分析", text)
            self.assertIn("Arrhenius", text)
            self.assertIn("基础模式结果仅供参考", text)

    def test_empty_report(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "empty.html"

            with patch.object(
                html_report,
                "TEMPLATE_PATH",
                root / "none.html",
            ):
                ok, message = html_report.generate_html_report(
                    None,
                    None,
                    None,
                    path,
                )

            self.assertTrue(ok, message)
            self.assertIn(
                "暂无月数据",
                path.read_text(encoding="utf-8"),
            )

    @unittest.skipUnless(
        importlib.util.find_spec("jinja2") is not None,
        "jinja2 未安装",
    )
    def test_template_branch(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "report.html"
            template = root / "report_template.html"

            template.write_text(
                "{{ cover_title }}|{{ econ.npv }}",
                encoding="utf-8",
            )

            with patch.object(
                html_report,
                "TEMPLATE_PATH",
                template,
            ):
                ok, message = html_report.generate_html_report(
                    {},
                    {"npv": 12345},
                    {},
                    path,
                    project_name="测试项目",
                )

            self.assertTrue(ok)
            self.assertEqual(message, "ok")
            self.assertEqual(
                path.read_text(encoding="utf-8"),
                "测试项目|12,345",
            )


class TestRisk(unittest.TestCase):
    def test_monte_carlo_reuses_existing(self):
        from algorithms.sensitivity import monte_carlo, tornado
        from pro_max.analysis import risk

        self.assertIs(risk.monte_carlo, monte_carlo)
        self.assertIs(risk.tornado, tornado)

    def test_monte_carlo_contract_and_seed(self):
        from pro_max.analysis.risk import run_monte_carlo

        def econ(**kwargs):
            value = kwargs["price"]
            return {
                "irr": value * 10,
                "npv": value * 1000,
                "payback_years": 5,
            }

        uncertainties = {
            "price": {
                "base": 1.0,
                "std": 0.1,
                "type": "normal",
            },
        }

        a = run_monte_carlo(
            econ,
            uncertainties,
            n_simulations=50,
            seed=42,
        )
        b = run_monte_carlo(
            econ,
            uncertainties,
            n_simulations=50,
            seed=42,
        )

        self.assertEqual(a["samples"], b["samples"])
        self.assertEqual(a["valid_simulations"], 50)
        self.assertEqual(a["failed_simulations"], 0)
        self.assertIn("below_benchmark_probability", a)

    def test_monte_carlo_cancel(self):
        import threading

        from pro_max.analysis.risk import run_monte_carlo

        event = threading.Event()
        event.set()

        result = run_monte_carlo(
            lambda **kwargs: {"irr": 1},
            {},
            n_simulations=10,
            cancel_event=event,
        )

        self.assertTrue(result["cancelled"])
        self.assertEqual(result["n_simulations"], 0)

    def test_sensitivity_sweep(self):
        from pro_max.analysis.risk import run_sensitivity_analysis

        def econ(**kwargs):
            price = kwargs["price"]

            if price == 1:
                raise ValueError("skip")

            return {
                "irr": price * 10,
                "npv": price * 100,
                "payback_years": 5,
            }

        result = run_sensitivity_analysis(
            econ,
            {"price": (0, 2, 3)},
        )

        self.assertEqual(
            result["price"],
            [
                (0.0, 0.0, 0.0, 5),
                (2.0, 20.0, 200.0, 5),
            ],
        )


class TestAnalysisArchitecture(unittest.TestCase):
    def test_new_modules_have_no_qt_imports(self):
        analysis = Path(_shared.__file__).parent

        names = (
            "_shared.py",
            "simulation.py",
            "pv.py",
            "risk.py",
            "comparison.py",
            "project.py",
            "settlement_extra.py",
            "forecast.py",
            "mpc.py",
            "extensions.py",
            "extension_html.py",
            "html_report.py",
        )

        for name in names:
            with self.subTest(module=name):
                tree = ast.parse(
                    (analysis / name).read_text(encoding="utf-8")
                )

                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            self.assertFalse(
                                alias.name.startswith("PySide6")
                            )

                    elif isinstance(node, ast.ImportFrom):
                        self.assertFalse(
                            (node.module or "").startswith("PySide6")
                        )


if __name__ == "__main__":
    unittest.main()
