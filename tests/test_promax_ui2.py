from __future__ import annotations

import csv
import json
import tempfile
import unittest

from pathlib import Path
from types import SimpleNamespace

import numpy as np

from pro_max.model.preview_model import (
    GroupInfo,
    GroupSelection,
    GroupSettings,
    PreviewSession,
    multiplier_value,
)
from pro_max.model.preview_jobs import (
    build_plan,
    calculate_demand,
    clean_asset,
    create_child_directory,
    export_chart_csv,
    export_template,
    import_template,
    read_group,
    resample_group,
)


def summary(asset, month, *, points=96):
    return SimpleNamespace(
        asset_value=asset,
        month_str=month,
        sheet_name="Sheet1",
        date_count=2,
        time_points=points,
        min_val=1.5,
        max_val=12.5,
        mapping={"format_type": "long"},
        dropped_ratio=0.0,
        conversion_failed=False,
    )


def summaries():
    return [
        summary("B", "2025-02"),
        summary("A", "2025-01"),
        summary("A", "2025-02"),
        summary("B", "2025-01"),
        summary(None, "2025-03"),
    ]


def make_session(**kwargs):
    return PreviewSession(
        summaries(),
        {
            "output_dir": "/tmp/loomgrid-output",
            "global_multiplier": 1.0,
        },
        **kwargs,
    )


class Provider:
    def __init__(self):
        self.data = {}

    def get_group_data(self, group):
        key = (group.asset_value, group.month_str)

        if key not in self.data:
            month = group.month_str

            self.data[key] = {
                "load_array": np.array([
                    [1.0, 2.0, 3.0, 4.0],
                    [5.0, 6.0, 7.0, 8.0],
                ]),
                "date_labels": [
                    f"{month}-01",
                    f"{month}-02",
                ],
                "time_labels": [
                    "00:00",
                    "06:00",
                    "12:00",
                    "18:00",
                ],
                "month_str": month,
                "asset": group.asset_value,
            }

        return self.data[key]


class TestGroupSelection(unittest.TestCase):
    def setUp(self):
        self.groups = [
            GroupInfo.from_summary(i, s)
            for i, s in enumerate(summaries())
        ]

    def test_initial_selection_skips_no_data(self):
        selection = GroupSelection(
            self.groups,
            no_data={1, 3},
        )

        self.assertEqual(
            selection.selected,
            {0, 2, 4},
        )

    def test_parent_partial_state(self):
        selection = GroupSelection(self.groups)

        selection.set_index(1, False)

        self.assertEqual(
            selection.parent_state({1, 2}),
            1,
        )

        selection.set_index(2, False)

        self.assertEqual(
            selection.parent_state({1, 2}),
            0,
        )

    def test_parent_skips_unavailable(self):
        selection = GroupSelection(
            self.groups,
            no_data={1},
        )

        self.assertEqual(
            selection.parent_state({1, 2}),
            2,
        )

        selection.set_asset("A", False)

        self.assertNotIn(1, selection.selected)
        self.assertNotIn(2, selection.selected)

        selection.set_asset("A", True)

        self.assertNotIn(1, selection.selected)
        self.assertIn(2, selection.selected)

    def test_filter_does_not_change_selection(self):
        selection = GroupSelection(self.groups)

        before = selection.selected.copy()

        selection.filter_text = "2025-02"

        visible = [
            row["groupIndex"]
            for row in selection.rows()
            if row["kind"] == "month"
        ]

        self.assertEqual(set(visible), {0, 2})
        self.assertEqual(before, selection.selected)

    def test_sort_preserves_original_indices(self):
        selection = GroupSelection(self.groups)
        selection.sort_key = "按月份"

        indices = {
            row["groupIndex"]
            for row in selection.rows()
            if row["kind"] == "month"
        }

        self.assertEqual(indices, set(range(5)))

    def test_selection_undo_deadline(self):
        now = [100.0]

        selection = GroupSelection(
            self.groups,
            clock=lambda: now[0],
        )

        selection.set_all(False)

        now[0] += 1.9

        self.assertTrue(selection.undo())
        self.assertEqual(len(selection.selected), 5)

        self.assertTrue(selection.redo())
        self.assertEqual(len(selection.selected), 0)

        selection.set_all(True)

        now[0] += 2.1

        self.assertFalse(selection.undo())

    def test_asset_multi_selection_appends(self):
        selection = GroupSelection(self.groups)

        selection.set_all(False)
        selection.set_index(4, True)

        selection.add_assets(["A"])

        self.assertEqual(
            selection.selected,
            {1, 2, 4},
        )


class TestGroupSettings(unittest.TestCase):
    def test_global_and_custom_multiplier(self):
        session = make_session()

        session.apply_setting("mult", "current", 10)

        self.assertEqual(
            session.settings.effective_multiplier(0),
            10,
        )

        self.assertEqual(
            session.settings.effective_multiplier(1),
            1,
        )

        session.apply_setting("mult", "all", 100)

        self.assertEqual(
            session.settings.custom_multiplier,
            {},
        )

        self.assertEqual(
            session.settings.global_multiplier,
            100,
        )

    def test_same_asset_multiplier(self):
        session = make_session(no_data={3})

        changed = session.apply_setting(
            "mult",
            "same_asset",
            20,
        )

        self.assertEqual(changed, {0})

    def test_selected_scope(self):
        session = make_session()

        session.selection.set_all(False)
        session.selection.set_index(1, True)
        session.selection.set_index(4, True)

        changed = session.apply_setting(
            "mult", "selected", 12.3456
        )

        self.assertEqual(changed, {1, 4})

        self.assertEqual(
            session.settings.custom_multiplier,
            {1: 12.3456, 4: 12.3456},
        )

    def test_global_undo_restores_previous_overrides(self):
        session = make_session()

        session.apply_setting(
            "mult", "current", 10
        )

        session.apply_setting(
            "mult", "all", 100
        )

        session.history("mult")

        self.assertEqual(
            session.settings.global_multiplier,
            1.0,
        )

        self.assertEqual(
            session.settings.effective_multiplier(0),
            10,
        )

        session.history("mult", redo=True)

        self.assertEqual(
            session.settings.global_multiplier,
            100,
        )

        self.assertFalse(session.settings.custom_multiplier)

    def test_billing_clear_restores_global(self):
        session = make_session()

        session.apply_setting("bill", "all", 300)
        session.apply_setting("bill", "current", 500)

        self.assertEqual(
            session.settings.effective_billing(0)["value"],
            500,
        )

        session.apply_setting(
            "bill", "current", None
        )

        self.assertEqual(
            session.settings.effective_billing(0)["value"],
            300,
        )

        session.history("bill")

        self.assertEqual(
            session.settings.effective_billing(0)["value"],
            500,
        )

    def test_zero_billing_is_valid(self):
        session = make_session()

        session.apply_setting("bill", "current", 0)

        self.assertEqual(
            session.result()["billing_dict"][0],
            {"type": "capacity", "value": 0.0},
        )

    def test_multiplier_boundaries(self):
        self.assertEqual(multiplier_value(0.01), 0.01)

        self.assertEqual(
            multiplier_value(10000000),
            10000000,
        )

        for value in (
            0,
            -1,
            float("inf"),
            float("nan"),
            10000001,
        ):
            with self.assertRaises(ValueError):
                multiplier_value(value)


class TestPreviewOptions(unittest.TestCase):
    def test_max_demand_enables_billing(self):
        session = make_session()

        session.set_field("show_max_demand", True)

        self.assertTrue(session.form["billing_enabled"])

        session.set_field("show_max_demand", False)

        self.assertTrue(session.form["billing_enabled"])

    def test_percentile(self):
        session = make_session()

        session.set_field("fit_enabled", True)
        session.set_field("fit_algorithm", "percentile")
        session.set_field("fit_param", 95)

        options = session.plot_options()

        self.assertTrue(options["enable_fit_overlay"])
        self.assertEqual(options["fit_percentile"], 95.0)

    def test_svd_ratio(self):
        session = make_session()

        session.set_field("fit_enabled", True)
        session.set_field("fit_algorithm", "svd")
        session.set_field("fit_param", 88)

        self.assertAlmostEqual(
            session.plot_options()["fit_n_components"],
            0.88,
        )

    def test_cluster_count(self):
        session = make_session()

        session.set_field("fit_enabled", True)
        session.set_field("fit_algorithm", "kmedoids")

        self.assertEqual(
            session.plot_options()["fit_n_clusters"],
            3,
        )

        session.set_field("fit_param", 7)

        self.assertEqual(
            session.plot_options()["fit_n_clusters"],
            7,
        )

    def test_disabled_fit_does_not_replace_raw_daily(self):
        session = make_session()

        session.set_field("fit_algorithm", "gmm")
        session.set_field("replace_with_fit", True)
        session.set_field("fit_enabled", False)

        options = session.plot_options()

        self.assertFalse(options["enable_fit_overlay"])
        self.assertFalse(options["replace_with_fit"])

    def test_title_in_fingerprint(self):
        session = make_session()

        before = session.fingerprint(0)

        session.set_field(
            "title_template",
            "{year_month}_新标题",
        )

        self.assertNotEqual(
            before,
            session.fingerprint(0),
        )

    def test_period_fingerprint_uses_contents(self):
        session = make_session()

        periods = {
            2: [
                {
                    "start": "08:00",
                    "end": "12:00",
                    "type": "peak",
                }
            ]
        }

        session.set_periods("测试省", periods)

        before = session.fingerprint(0)

        session.set_periods(
            "测试省",
            json.loads(json.dumps(periods)),
        )

        self.assertEqual(
            session.fingerprint(0),
            before,
        )

        changed = session.set_periods(
            "测试省",
            {
                2: [
                    {
                        "start": "09:00",
                        "end": "12:00",
                        "type": "peak",
                    }
                ]
            },
        )

        self.assertEqual(changed, {0, 2})

    def test_cleaning_does_not_cross_asset(self):
        session = make_session()

        session.set_field("clean_enabled", True)

        cleaned = {
            "load_array": np.ones((2, 4)),
            "date_labels": ["2025-02-01", "2025-02-02"],
            "time_labels": ["00:00", "06:00", "12:00", "18:00"],
        }

        session.set_cleaned({0: cleaned}, {})

        self.assertIsNotNone(session.data_override(0))
        self.assertIsNone(session.data_override(2))

        session.set_field("clean_enabled", False)

        self.assertIsNone(session.data_override(0))

    def test_filename_warning(self):
        session = make_session()

        session.set_field(
            "filename_template",
            "a:b/c",
        )

        self.assertTrue(session.filename_warning())

    def test_result_has_integer_keys_and_fit(self):
        session = make_session()

        session.apply_setting("mult", "current", 10)
        session.apply_setting("bill", "current", 80)

        session.set_field("fit_algorithm", "percentile")
        session.set_field("fit_enabled", True)
        session.set_field("fit_param", 95)

        result = session.result()

        self.assertEqual(result["per_group_multiplier"][0], 10)

        self.assertEqual(
            result["billing_dict"][0]["value"],
            80,
        )

        self.assertEqual(
            result["fit_algorithm"],
            "percentile",
        )

        self.assertTrue(result["enable_fit_overlay"])
        self.assertEqual(result["fit_percentile"], 95)

        self.assertEqual(
            set(result["highlight_flags"]),
            set(range(5)),
        )

    def test_empty_selection_rejected(self):
        session = make_session()

        session.selection.set_all(False)

        with self.assertRaises(ValueError):
            session.result()


class TestPreviewJobs(unittest.TestCase):
    def test_provider_is_not_modified(self):
        session = make_session()
        provider = Provider()

        group = session.summaries[0]

        original = provider.get_group_data(group)

        before = original["load_array"].copy()

        override = {
            "load_array": np.zeros((2, 4)),
        }

        result = read_group(provider, group, override)

        np.testing.assert_array_equal(
            original["load_array"],
            before,
        )

        np.testing.assert_array_equal(
            result["load_array"],
            np.zeros((2, 4)),
        )

    def test_demand_uses_effective_multiplier(self):
        session = make_session()
        provider = Provider()

        session.apply_setting("mult", "current", 10)

        plan = build_plan(session, provider, 0)

        def calculate(array, labels):
            return float(np.max(array)), None

        result = calculate_demand(
            [plan],
            calculate,
        )

        self.assertEqual(result, {0: 80.0})

    def test_cleaning_adapter(self):
        session = make_session()
        provider = Provider()

        plans = [
            build_plan(session, provider, 0),
            build_plan(session, provider, 3),
        ]

        def cleaner(monthly, mad_threshold, mode):
            self.assertEqual(mode, "replace")
            self.assertEqual(mad_threshold, 3.0)

            return monthly, {
                "removed_days": 0,
                "total_days": 4,
                "removed_per_month": {},
            }

        indexed, stats = clean_asset(
            plans,
            cleaner,
            "replace",
            3.0,
        )

        self.assertEqual(set(indexed), {0, 3})
        self.assertEqual(stats["total_days"], 4)

    def test_resample_isolated(self):
        session = make_session()
        provider = Provider()

        plan = build_plan(session, provider, 0)

        def resample(array, labels, target):
            self.assertEqual(target, 60)

            return (
                np.ones((2, 24)),
                [f"{hour:02d}:00" for hour in range(24)],
            )

        result = resample_group(
            plan,
            resample,
            60,
        )

        self.assertEqual(
            result["load_array"].shape,
            (2, 24),
        )

        original = provider.get_group_data(
            session.summaries[0]
        )

        self.assertEqual(
            original["load_array"].shape,
            (2, 4),
        )

    def test_csv_original_values_without_multiplier(self):
        session = make_session()
        provider = Provider()

        session.apply_setting(
            "mult", "current", 100
        )

        plan = build_plan(session, provider, 0)

        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "data.csv"

            export_chart_csv(plan, file)

            with file.open(
                encoding="utf-8-sig",
                newline="",
            ) as stream:
                rows = list(csv.reader(stream))

            self.assertEqual(rows[0][0], "日期")
            self.assertEqual(rows[1][1], "1.000")
            self.assertEqual(rows[2][-1], "8.000")

    def test_template_roundtrip(self):
        session = make_session()

        session.set_field("show_daily", False)
        session.set_field("dark_theme", True)

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "params.json"

            export_template(session.template(), path)

            loaded = import_template(path)

            other = make_session()
            other.load_template(loaded)

            self.assertFalse(other.form["show_daily"])
            self.assertTrue(other.form["dark_theme"])

    def test_child_directory_validation(self):
        with tempfile.TemporaryDirectory() as folder:
            created = create_child_directory(
                folder,
                "新输出目录",
            )

            self.assertTrue(Path(created).is_dir())

            for invalid in ("", "..", "../other", "a/b"):
                with self.assertRaises(ValueError):
                    create_child_directory(
                        folder,
                        invalid,
                    )


if __name__ == "__main__":
    unittest.main()
