from __future__ import annotations

import unittest

import numpy as np

from pro_max.model.dialog_models import (
    ALL_YEARS,
    PVFeedbackModel,
    ProfessionalModeModel,
    PVMonthMatchModel,
    SimulationConfigModel,
)


class FakeConfigManager:
    def __init__(self, groups=None):
        self.groups = groups or {}

    def provinces(self):
        return list(self.groups)

    def get_province_groups(self, province):
        return self.groups[province]


class FakeSettingsModel:
    def __init__(self, summaries, billing):
        self.summaries = summaries
        self.billing = billing

    def effective_billing(self, index):
        return self.billing.get(index)


def minute_of(value):
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


class TestPVFeedbackModel(unittest.TestCase):
    def make_model(self):
        return PVFeedbackModel(
            monthly_data={
                "2025-02": {
                    "load_array": np.array([
                        [-1.0, 2.0, -3.0],
                        [1.0, 0.0, 5.0],
                    ]),
                    "date_labels": [
                        "2025-02-01",
                        "2025-02-02",
                    ],
                    "time_labels": [
                        "00:00",
                        "00:30",
                        "02:00",
                    ],
                },
                "2025-01": {
                    "load_array": np.array([
                        [-4.0],
                    ]),
                    "date_labels": ["2025-01-01"],
                    "time_labels": ["08:00"],
                },
            },
            global_multiplier=2.0,
            minute_of=minute_of,
        )

    def test_sorted_months(self):
        model = self.make_model()

        self.assertEqual(
            model.months,
            ["2025-01", "2025-02"],
        )

    def test_irregular_intervals_and_multiplier(self):
        model = self.make_model()

        sheet = model.refresh("2025-02")

        # dt = [0.5, 1.0, 1.5]
        # negative powers after multiplier = [2, 6]
        # energy = 2 * 0.5 + 6 * 1.5 = 10

        self.assertEqual(
            sheet["rows"][0],
            {
                "date": "2025-02-01",
                "energy": "10.000",
                "power": "6.000",
            },
        )

        self.assertEqual(
            sheet["rows"][1]["energy"],
            "0.000",
        )

        self.assertEqual(
            sheet["rows"][1]["power"],
            "0.000",
        )

        self.assertEqual(
            sheet["summary"],
            (
                "本月总返送电量: 10.000 kWh,"
                "最大返送功率: 6.000 kW"
            ),
        )

    def test_single_time_point(self):
        sheet = self.make_model().refresh("2025-01")

        self.assertEqual(
            sheet["rows"][0]["energy"],
            "0.000",
        )

        self.assertEqual(
            sheet["rows"][0]["power"],
            "8.000",
        )

    def test_unknown_month(self):
        model = self.make_model()

        self.assertEqual(
            model.refresh("2099-12"),
            {"summary": "", "rows": []},
        )

        self.assertEqual(
            model.refresh(""),
            {"summary": "", "rows": []},
        )

    def test_empty_monthly_data(self):
        model = PVFeedbackModel(
            monthly_data={},
            global_multiplier=1.0,
            minute_of=minute_of,
        )

        self.assertEqual(model.months, [])
        self.assertEqual(model.refresh("")["rows"], [])

    def test_descending_time_is_clamped(self):
        model = PVFeedbackModel(
            monthly_data={
                "2025-01": {
                    "load_array": [[-2.0, -8.0]],
                    "date_labels": ["D1"],
                    "time_labels": ["02:00", "01:00"],
                },
            },
            global_multiplier=1.0,
            minute_of=minute_of,
        )

        row = model.refresh("2025-01")["rows"][0]

        self.assertEqual(row["energy"], "0.000")
        self.assertEqual(row["power"], "8.000")

    def test_total_not_sum_of_rounded_days(self):
        model = PVFeedbackModel(
            monthly_data={
                "2025-01": {
                    "load_array": [
                        [-0.0004, 0.0],
                        [-0.0004, 0.0],
                    ],
                    "date_labels": ["D1", "D2"],
                    "time_labels": ["00:00", "01:00"],
                },
            },
            global_multiplier=1.0,
            minute_of=minute_of,
        )

        sheet = model.refresh("2025-01")

        self.assertEqual(sheet["rows"][0]["energy"], "0.000")
        self.assertEqual(sheet["rows"][1]["energy"], "0.000")

        self.assertIn("0.001 kWh", sheet["summary"])

    def test_zero_days(self):
        model = PVFeedbackModel(
            monthly_data={
                "2025-02": {
                    "load_array": np.empty((0, 2)),
                    "date_labels": [],
                    "time_labels": ["00:00", "01:00"],
                },
            },
            global_multiplier=1.0,
            minute_of=minute_of,
        )

        sheet = model.refresh("2025-02")

        self.assertEqual(sheet["rows"], [])

        self.assertEqual(
            sheet["summary"],
            (
                "本月总返送电量: 0.000 kWh,"
                "最大返送功率: 0.000 kW"
            ),
        )


class TestProfessionalModeModel(unittest.TestCase):
    def make_model(
        self,
        province="无",
        groups=None,
        billing=None,
    ):
        return ProfessionalModeModel(
            config_manager=FakeConfigManager(groups),
            settings_model=FakeSettingsModel(
                summaries=["S1", "S2"],
                billing=billing or {},
            ),
            summaries=["S1"],
            current_province=province,
            current_idx=0,
        )

    def test_mode_a_requires_both(self):
        model = self.make_model()

        self.assertEqual(
            model.validate("A"),
            (
                "需量管理/峰谷套利模式必须选择省份策略.\n"
                "未设置容量线(需量限制)."
            ),
        )

    def test_mode_b_no_requirement(self):
        model = self.make_model()

        self.assertEqual(model.validate("B"), "")

    def test_mode_c_warning_blocks_entry(self):
        model = self.make_model()

        self.assertEqual(
            model.validate("C"),
            "混合模式建议选择省份策略以定义放电时段.",
        )

    def test_mode_c_does_not_require_billing(self):
        model = self.make_model(
            province="江苏",
            groups={"江苏": ["策略1"]},
        )

        self.assertEqual(model.validate("C"), "")

    def test_zero_groups_still_has_strategy(self):
        model = self.make_model(
            province="江苏",
            groups={"江苏": []},
            billing={0: {"value": 100}},
        )

        self.assertEqual(model.status()["groupCount"], "0")
        self.assertEqual(model.validate("A"), "")

    def test_zero_billing_is_not_set(self):
        model = self.make_model(
            province="江苏",
            groups={"江苏": ["策略1"]},
            billing={0: {"value": 0}},
        )

        self.assertFalse(model.status()["hasBilling"])

        self.assertEqual(
            model.validate("A"),
            "未设置容量线(需量限制).",
        )

    def test_billing_outside_selected_summaries(self):
        model = self.make_model(
            billing={1: {"value": 500}},
        )

        self.assertFalse(model.has_billing())

    def test_validation_rechecks_live_settings(self):
        model = self.make_model(
            province="江苏",
            groups={"江苏": ["策略1"]},
        )

        self.assertFalse(model.status()["hasBilling"])

        model.settings_model.billing[0] = {"value": 200}

        self.assertEqual(model.validate("A"), "")

    def test_duplicate_summary_matches(self):
        model = self.make_model()

        model.settings_model.summaries = ["S1", "S1"]
        model.settings_model.billing = {
            0: {"value": 0},
            1: {"value": 80},
        }

        self.assertTrue(model.has_billing())


class TestSimulationConfigModel(unittest.TestCase):
    def make_model(self):
        return SimulationConfigModel(
            available_years=[2024, 2025],
            monthly_data={
                "2024-03": {},
                "2024-01": {},
                "2024-08": {},
                "2025-06": {},
                "2025-12": {},
                "2024-2": {},
                "其他": {},
            },
            season_map={
                "春季": [2, 3, 4],
                "夏季": [5, 6, 7, 8],
            },
        )

    @staticmethod
    def row(model, month):
        return next(
            row
            for row in model.grid_snapshot()["rows"]
            if row["month"] == month
        )

    def test_year_order_and_default(self):
        model = self.make_model()

        self.assertEqual(
            model.year_labels,
            ["2024", "2025", ALL_YEARS],
        )

        self.assertEqual(model.current_year(), 2024)
        self.assertFalse(model.average_all)

    def test_existing_month_pattern(self):
        model = self.make_model()

        self.assertEqual(
            model.existing_months(2024),
            [3, 1, 8],
        )

    def test_grid_default(self):
        model = self.make_model()

        grid = model.grid_snapshot()

        self.assertEqual(len(grid["rows"]), 12)

        self.assertEqual(
            grid["sources"],
            ["01月", "03月", "08月"],
        )

        self.assertTrue(self.row(model, 1)["existing"])

        self.assertEqual(
            self.row(model, 1)["strategyIndex"],
            0,
        )

        self.assertFalse(self.row(model, 2)["existing"])

        self.assertEqual(
            self.row(model, 2)["strategyIndex"],
            1,
        )

    def test_nearest_tie_keeps_data_order(self):
        model = self.make_model()

        grid = model.grid_snapshot()
        february = self.row(model, 2)

        self.assertEqual(
            grid["sources"][february["sourceIndex"]],
            "03月",
        )

    def test_existing_strategy_cannot_change(self):
        model = self.make_model()

        model.set_strategy(1, 3)

        self.assertEqual(
            self.row(model, 1)["strategyIndex"],
            0,
        )

    def test_source_can_change_on_existing_month(self):
        model = self.make_model()

        model.set_source(1, 2)

        self.assertEqual(
            self.row(model, 1)["sourceIndex"],
            2,
        )

        self.assertNotIn(1, model.collect_configs()[2024])

    def test_collect_preserves_integer_keys(self):
        model = self.make_model()

        model.set_strategy(2, 3)
        model.set_source(2, 0)

        configs = model.collect_configs()

        self.assertIn(2024, configs)
        self.assertNotIn("2024", configs)

        self.assertEqual(
            configs[2024][2],
            {
                "src": "01月",
                "strategy": "最大需量日保留",
            },
        )

        self.assertNotIn(1, configs[2024])
        self.assertNotIn(3, configs[2024])
        self.assertNotIn(8, configs[2024])

    def test_no_simulation_skips_month(self):
        model = self.make_model()

        model.set_strategy(2, 0)

        self.assertNotIn(
            2,
            model.collect_configs()[2024],
        )

    def test_average_all_rebuilds_grid(self):
        model = self.make_model()

        model.set_strategy(2, 3)
        model.set_source(2, 0)

        model.set_average_all(True)

        self.assertEqual(
            self.row(model, 2)["strategyIndex"],
            2,
        )

        self.assertEqual(
            self.row(model, 2)["sourceIndex"],
            1,
        )

        model.set_average_all(False)

        self.assertEqual(
            self.row(model, 2)["strategyIndex"],
            1,
        )

    def test_recommend_prefers_same_season(self):
        model = self.make_model()

        self.assertEqual(
            model.find_best_source(5, [3, 8]),
            8,
        )

        self.assertEqual(
            model.find_best_source(10, [3, 8]),
            8,
        )

    def test_recommend_does_not_replace_strategy(self):
        model = self.make_model()

        model.set_strategy(5, 3)

        response = model.auto_fill()

        self.assertEqual(response["title"], "完成")

        self.assertEqual(
            self.row(model, 5)["strategyIndex"],
            3,
        )

        self.assertEqual(
            model.collect_configs()[2024][5]["src"],
            "08月",
        )

    def test_all_years_has_no_grid(self):
        model = self.make_model()

        grid = model.change_year(ALL_YEARS)

        self.assertEqual(grid["rows"], [])

        self.assertIn("请先选择一个具体年份", grid["hint"])

        response = model.auto_fill()

        self.assertEqual(response["title"], "提示")

    def test_legacy_unvisited_year_is_not_synthesized(self):
        model = self.make_model()

        model.change_year(ALL_YEARS)

        configs = model.collect_configs()

        self.assertIn(2024, configs)
        self.assertNotIn(2025, configs)

    def test_year_string_key_normalized(self):
        # 11–14 P1 #03 修复：change_year 传 QComboBox 文本（"2025"）时
        # _refresh_grid 统一存成 int 键。旧的 "字符串键 / 整数字键分家" 行为
        # （切年后 collect_configs 返回 {}）已作为 bug 修掉。
        model = self.make_model()

        grid = model.change_year("2025")

        self.assertEqual(len(grid["rows"]), 12)

        model.set_strategy(1, 3)

        self.assertIn(2025, model.collect_configs())

        # Checkbox refresh uses the integer year.
        model.set_average_all(True)

        self.assertIn(2025, model.collect_configs())

    def test_legacy_all_years_collects_built_integer_grids(self):
        model = self.make_model()

        model.change_year("2025")
        model.set_average_all(True)

        model.change_year(ALL_YEARS)

        self.assertEqual(
            set(model.collect_configs()),
            {2024, 2025},
        )

    def test_year_without_data(self):
        model = SimulationConfigModel(
            available_years=[2027],
            monthly_data={},
            season_map=None,
        )

        grid = model.grid_snapshot()

        self.assertEqual(grid["rows"], [])

        self.assertEqual(
            grid["warning"],
            "2027年没有可用数据,无法模拟.",
        )

        self.assertEqual(
            model.auto_fill()["message"],
            "2027年没有可用数据,无法推荐.",
        )

        self.assertEqual(model.collect_configs(), {})

    def test_empty_available_years(self):
        model = SimulationConfigModel(
            available_years=[],
            monthly_data={},
            season_map=None,
        )

        self.assertEqual(model.year_labels, [ALL_YEARS])
        self.assertIsNone(model.current_year())

        self.assertEqual(model.collect_configs(), {})

    def test_all_existing_no_configs(self):
        model = SimulationConfigModel(
            available_years=[2024],
            monthly_data={
                f"2024-{month:02d}": {}
                for month in range(1, 13)
            },
            season_map={},
        )

        self.assertEqual(model.collect_configs(), {})


class TestPVMonthMatchModel(unittest.TestCase):
    def test_sort_and_match_month_number(self):
        model = PVMonthMatchModel(
            load_months=["2025-08", "2025-03"],
            pv_months=["2023-08", "2024-03"],
        )

        self.assertEqual(
            model.load_months,
            ["2025-03", "2025-08"],
        )

        self.assertEqual(
            model.confirm([True, True]),
            {
                "2025-03": "2024-03",
                "2025-08": "2023-08",
            },
        )

    def test_same_number_prefers_first_sorted_pv(self):
        model = PVMonthMatchModel(
            ["2025-03"],
            ["2024-03", "2023-03"],
        )

        self.assertEqual(
            model.confirm([True]),
            {"2025-03": "2023-03"},
        )

    def test_nearest_tie(self):
        model = PVMonthMatchModel(
            ["2025-02"],
            ["2024-03", "2024-01"],
        )

        self.assertEqual(
            model.confirm([True]),
            {"2025-02": "2024-01"},
        )

    def test_non_circular_month_distance(self):
        model = PVMonthMatchModel(
            ["2025-01"],
            ["2024-12", "2024-04"],
        )

        self.assertEqual(
            model.confirm([True]),
            {"2025-01": "2024-04"},
        )

    def test_manual_match_selected_only(self):
        model = PVMonthMatchModel(
            ["2025-01", "2025-02", "2025-03"],
            ["01", "03"],
        )

        model.apply_match([0, 1], 1)

        self.assertEqual(
            model.confirm([True, True, False]),
            {
                "2025-01": "03",
                "2025-02": "03",
            },
        )

    def test_auto_resets_manual_match(self):
        model = PVMonthMatchModel(
            ["2025-01"],
            ["01", "03"],
        )

        model.apply_match([0], 1)

        self.assertEqual(
            model.confirm([True]),
            {"2025-01": "03"},
        )

        model.auto_match()

        self.assertEqual(
            model.confirm([True]),
            {"2025-01": "01"},
        )

    def test_unchecked_all_is_valid_empty_result(self):
        model = PVMonthMatchModel(
            ["2025-01", "2025-02"],
            ["01", "02"],
        )

        self.assertEqual(
            model.confirm([False, False]),
            {},
        )

    def test_no_pv_months(self):
        model = PVMonthMatchModel(
            ["2025-01"],
            [],
        )

        self.assertEqual(
            model.rows()[0]["matched"],
            "?",
        )

        self.assertEqual(model.confirm([True]), {})

    def test_no_load_months(self):
        model = PVMonthMatchModel([], ["01", "02"])

        self.assertEqual(model.rows(), [])
        self.assertEqual(model.confirm([]), {})

    def test_original_auto_type_and_manual_text_type(self):
        model = PVMonthMatchModel(
            ["2025-03"],
            [3, 8],
        )

        self.assertEqual(
            model.confirm([True]),
            {"2025-03": 3},
        )

        model.apply_match([0], 1)

        self.assertEqual(
            model.confirm([True]),
            {"2025-03": "8"},
        )

    def test_manual_without_selection_is_noop(self):
        model = PVMonthMatchModel(
            ["2025-01"],
            ["01", "03"],
        )

        model.apply_match([], 1)

        self.assertEqual(
            model.confirm([True]),
            {"2025-01": "01"},
        )


# ----------------------------------------------------------------------
# Optional QObject bridge tests
# ----------------------------------------------------------------------


try:
    import PySide6.QtCore  # noqa: F401  # 仅探测 PySide6 可用性
except ImportError:
    HAS_PYSIDE6 = False
else:
    HAS_PYSIDE6 = True


@unittest.skipUnless(HAS_PYSIDE6, "PySide6 not installed")
class TestAuxiliaryBridge(unittest.TestCase):
    def setUp(self):
        from pro_max.bridge.auxiliary import AuxiliaryBridge

        self.bridge = AuxiliaryBridge()

    def test_cancel_does_not_submit(self):
        model = PVMonthMatchModel(
            ["2025-01"],
            ["01"],
        )

        results = []
        cancelled = []

        self.bridge.matchAccepted.connect(results.append)
        self.bridge.cancelled.connect(cancelled.append)

        self.assertTrue(self.bridge.present_match(model))

        self.assertTrue(self.bridge.busy)

        self.bridge.cancel("match")

        self.assertEqual(results, [])
        self.assertEqual(cancelled, ["match"])

        self.assertFalse(self.bridge.busy)

    def test_empty_match_is_accepted(self):
        model = PVMonthMatchModel(
            ["2025-01"],
            ["01"],
        )

        results = []

        self.bridge.matchAccepted.connect(results.append)

        self.bridge.present_match(model)
        self.bridge.acceptMatch([False])

        self.assertEqual(results, [{}])
        self.assertFalse(self.bridge.busy)

    def test_reject_second_concurrent_dialog(self):
        first = PVMonthMatchModel(["2025-01"], ["01"])
        second = PVMonthMatchModel(["2025-02"], ["02"])

        self.assertTrue(self.bridge.present_match(first))
        self.assertFalse(self.bridge.present_match(second))

        self.assertEqual(self.bridge.activeDialog, "match")

        self.bridge.closeActive()

        self.assertTrue(self.bridge.present_match(second))

    def test_mode_validation_keeps_session_open(self):
        mode = ProfessionalModeModel(
            config_manager=FakeConfigManager(),
            settings_model=FakeSettingsModel([], {}),
            summaries=[],
            current_province="无",
            current_idx=0,
        )

        accepted = []

        self.bridge.modeAccepted.connect(accepted.append)

        self.bridge.present_mode(mode)

        warning = self.bridge.enterMode("A")

        self.assertTrue(warning)
        self.assertTrue(self.bridge.busy)
        self.assertEqual(accepted, [])

        self.assertEqual(self.bridge.enterMode("B"), "")

        self.assertEqual(accepted, ["B"])
        self.assertFalse(self.bridge.busy)

    def test_simulation_integer_keys_delivered(self):
        from pro_max.bridge.auxiliary import SimulationSession

        model = SimulationConfigModel(
            [2024],
            {"2024-03": {}},
            {},
        )

        session = SimulationSession(
            model=model,
            use_simulation=False,
            restore_original=lambda: None,
        )

        results = []

        self.bridge.simulationAccepted.connect(
            results.append
        )

        self.bridge.present_simulation(session)

        self.assertEqual(self.bridge.acceptSimulation(), "")

        self.assertIn(2024, results[0])
        self.assertIn(1, results[0][2024])

        self.assertIsInstance(
            next(iter(results[0])),
            int,
        )

    def test_simulation_empty_keeps_dialog_open(self):
        from pro_max.bridge.auxiliary import SimulationSession

        model = SimulationConfigModel(
            [2024],
            {},
            {},
        )

        self.bridge.present_simulation(
            SimulationSession(
                model,
                False,
                lambda: None,
            )
        )

        self.assertEqual(
            self.bridge.acceptSimulation(),
            "没有配置任何模拟月份,请检查设置.",
        )

        self.assertTrue(self.bridge.busy)

    def test_restore_only_once_and_keeps_session_open(self):
        from pro_max.bridge.auxiliary import SimulationSession

        calls = []

        self.bridge.present_simulation(
            SimulationSession(
                model=SimulationConfigModel(
                    [2024],
                    {"2024-01": {}},
                    {},
                ),
                use_simulation=True,
                restore_original=lambda: calls.append(True),
            )
        )

        self.assertTrue(self.bridge.restoreSimulation())
        self.assertFalse(self.bridge.restoreSimulation())

        self.assertEqual(calls, [True])
        self.assertTrue(self.bridge.busy)


if __name__ == "__main__":
    unittest.main()
