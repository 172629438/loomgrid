from __future__ import annotations

import os
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import Mock

from pro_max.model.dialog_sessions import (
    DialogTools,
    ExportSession,
    MappingSession,
    ReadRequest,
    ReadResult,
    read_columns_and_sample,
)


@dataclass
class Summary:
    asset_value: str
    month_str: str
    sheet_name: str = "Sheet1"


def make_tools(**overrides):
    values = {
        "generate_filename": lambda tpl, ctx: (
            f"{ctx['asset']}_{ctx['year_month']}.png"
        ),
        "sanitize_name": lambda s: s.replace("/", "_"),
        "get_columns_fast": lambda *args: [
            "日期", "时间", "表号", "负荷"
        ],
        "get_pd": lambda: None,
        "detect_enc": lambda fp: "utf-8",
        "smart_classify_columns": lambda cols, df: {},
        "detect_wide_matrix": lambda df, cols: (None, None),
        "normalize_time_column_name": lambda s: s,
        "parse_min": lambda s: 0 if s == "00:00" else -1,
        "invalid_minutes": -1,
        "looks_like_date": lambda s: "-" in s,
    }
    values.update(overrides)
    return DialogTools(**values)


class FakeConfig:
    def __init__(self):
        self.history = None
        self.recommended = None
        self.saved = []
        self.success = True

    def recommend(self, fp, sheet, cols):
        return self.recommended

    def last_map(self):
        return self.history

    def set_last_map(self, mapping):
        self.history = mapping

    def add_map(self, pattern, sheet, mapping):
        self.saved.append((pattern, sheet, mapping))
        return self.success


class ExportSessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

        self.data = [
            Summary(f"A{i}", "2026-01")
            for i in range(20)
        ]

    def build(self, **kwargs):
        params = {
            "all_summaries": self.data,
            "selected_indices": [2, 9, 17],
            "filename_tpl": "{asset}_{year_month}",
            "title_tpl": "",
            "output_dir": self.tmp.name,
            "classify": False,
            "global_multiplier": 100.0,
        }
        params.update(kwargs)
        return ExportSession(make_tools(), **params)

    def test_default_rows(self):
        s = self.build()

        self.assertEqual(s.order, [2, 9, 17])
        self.assertEqual(s.rows[2].mult_text, "100.0000")
        self.assertEqual(s.rows[2].bill_text, "")
        self.assertTrue(s.rows[17].checked)
        self.assertTrue(s.view(17)["highlight"])
        self.assertEqual(s.stats()["checked"], 3)

    def test_original_indices_not_view_positions(self):
        s = self.build()

        s.edit(17, "mult", "88.5")
        s.set_filter(True)

        self.assertEqual(s.visible_indices(), [17])
        self.assertEqual(s.mult[17], 88.5)
        self.assertNotIn(0, s.mult)

    def test_multiplier_and_billing_precedence(self):
        s = self.build(
            per_group_multiplier={9: 80.0},
            per_group_billing={
                9: {"type": "capacity", "value": 500}
            },
            billing_dict={
                9: {"type": "capacity", "value": 300},
                17: {"type": "capacity", "value": 600},
            },
        )

        self.assertEqual(s.rows[9].mult_text, "80.0000")
        self.assertEqual(s.rows[9].bill_text, "500.00")
        self.assertEqual(s.rows[17].bill_text, "600.00")
        self.assertFalse(s.custom(17))

    def test_invalid_inline_value_restores(self):
        s = self.build(per_group_multiplier={9: 82.5})

        text = s.edit(9, "mult", "abc")

        self.assertEqual(text, "82.5000")
        self.assertEqual(s.mult[9], 82.5)

    def test_non_finite_inline_value_rejected(self):
        s = self.build(per_group_multiplier={9: 82.5})

        text = s.edit(9, "mult", "nan")

        self.assertEqual(text, "82.5000")
        self.assertEqual(s.mult[9], 82.5)

    def test_non_finite_billing_rejected(self):
        s = self.build()

        s.edit(9, "bill", "inf")

        self.assertEqual(s.rows[9].bill_text, "")
        self.assertNotIn(9, s.bill)

    def test_batch_non_finite_capacity_rejected(self):
        s = self.build()
        s.mark(2)

        with self.assertRaises(ValueError):
            s.batch_billing("nan")

        self.assertNotIn(2, s.bill)

    def test_inline_precision_retained_on_accept(self):
        s = self.build()

        s.edit(9, "mult", "1.123456")
        s.edit(9, "bill", "2.987654")

        result = s.result()

        self.assertEqual(result["multipliers"][9], 1.123456)
        self.assertEqual(result["billings"][9]["value"], 2.987654)

    def test_empty_bill_does_not_reappear_from_default(self):
        s = self.build(
            billing_dict={
                9: {"type": "capacity", "value": 300}
            }
        )

        s.edit(9, "bill", "500")
        s.edit(9, "bill", "")

        self.assertEqual(s.rows[9].bill_text, "")
        self.assertNotIn(9, s.bill)
        self.assertNotIn(9, s.result()["billings"])

    def test_batch_requires_row_selection(self):
        s = self.build()

        self.assertEqual(s.stats()["checked"], 3)

        with self.assertRaises(ValueError):
            s.batch_multiplier("12")

    def test_ctrl_shift_selection(self):
        s = self.build()

        s.mark(2)
        s.mark(17, shift=True)

        self.assertEqual(s.marked, {2, 9, 17})

        s.mark(9, ctrl=True)
        self.assertEqual(s.marked, {2, 17})

    def test_batch_only_updates_marked_rows(self):
        s = self.build()

        s.mark(9)
        s.batch_multiplier("12.5")
        s.batch_billing("123")

        self.assertEqual(s.rows[9].mult_text, "12.5000")
        self.assertEqual(s.rows[9].bill_text, "123.00")
        self.assertNotIn(2, s.mult)
        self.assertNotIn(17, s.bill)

    def test_batch_bounds(self):
        s = self.build()
        s.mark(2)

        for value in ("0", "-1", "10000001", "bad"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    s.batch_multiplier(value)

        s.batch_multiplier("0.01")
        self.assertEqual(s.mult[2], 0.01)

        s.batch_multiplier("10000000")
        self.assertEqual(s.mult[2], 10000000.0)

    def test_batch_negative_capacity_rejected(self):
        s = self.build()
        s.mark(2)

        with self.assertRaises(ValueError):
            s.batch_billing("-1")

        self.assertNotIn(2, s.bill)

    def test_batch_blank_deletes(self):
        s = self.build()
        s.mark(2)

        s.batch_billing("50")
        s.batch_billing("   ")

        self.assertNotIn(2, s.bill)
        self.assertEqual(s.rows[2].bill_text, "")

    def test_reset_custom(self):
        s = self.build()

        s.mark(9)
        s.batch_multiplier("12")
        s.batch_billing("123")
        s.reset_custom()

        self.assertEqual(s.rows[9].mult_text, "100.0000")
        self.assertEqual(s.rows[9].bill_text, "")
        self.assertFalse(s.custom(9))

    def test_overwrite_does_not_hide_custom(self):
        s = self.build(per_group_multiplier={9: 80})

        path = Path(self.tmp.name) / s.rows[9].preview
        path.touch()
        s.refresh_paths()
        s.set_filter(True)

        self.assertTrue(s.rows[9].overwrite)
        self.assertEqual(s.visible_indices(), [9])
        self.assertEqual(s.stats()["customMult"], 1)
        self.assertEqual(s.stats()["overwrite"], 1)

        s.rows[9].checked = False
        self.assertEqual(s.stats()["overwrite"], 0)

    def test_select_all_includes_hidden_rows(self):
        s = self.build(per_group_multiplier={9: 80})

        s.set_filter(True)
        s.select(False)

        self.assertEqual(s.stats()["checked"], 0)

        s.select(None)

        self.assertEqual(s.stats()["checked"], 3)

    def test_classification(self):
        s = self.build(classify=True)

        self.assertEqual(
            s.rows[2].preview,
            os.path.join("A2", "A2_2026-01.png"),
        )

    def test_missing_asset_folder(self):
        self.data[2].asset_value = ""
        s = self.build(classify=True)

        self.assertEqual(s.rows[2].asset, "未命名")
        self.assertTrue(
            s.rows[2].preview.startswith("其他" + os.sep)
        )

    def test_accept_only_checked(self):
        s = self.build()
        s.rows[9].checked = False

        result = s.result()

        self.assertEqual(result["indices"], [2, 17])
        self.assertEqual(
            result["multipliers"], {2: 100.0, 17: 100.0}
        )
        self.assertNotIn(9, result["billings"])

    def test_accept_none(self):
        s = self.build()
        s.select(False)

        with self.assertRaisesRegex(ValueError, "至少勾选"):
            s.result()

    def test_accept_creates_output_dir(self):
        path = Path(self.tmp.name) / "new" / "nested"
        s = self.build(output_dir=str(path))

        result = s.result()

        self.assertTrue(path.is_dir())
        self.assertEqual(result["output_dir"], str(path))

    def test_return_preview_only_highlight(self):
        original = {2: True, 9: True}

        s = self.build(highlight_flags=original)
        s.highlight_flags[9] = False
        s.edit(2, "mult", "333")

        result = s.preview_result()

        self.assertEqual(set(result), {"highlight_flags"})
        self.assertFalse(result["highlight_flags"][9])
        self.assertTrue(original[9])

    def test_string_indices_from_json(self):
        s = self.build(
            per_group_multiplier={"9": 80},
            highlight_flags={"17": False},
        )

        self.assertTrue(s.custom(9))
        self.assertFalse(s.view(17)["highlight"])


class MappingSessionTests(unittest.TestCase):
    def build(self, tools=None, cols=None, **kwargs):
        s = MappingSession(
            tools or make_tools(),
            fp="load2026.csv",
            sheet="CSV文件",
            **kwargs,
        )

        s.populate(
            ReadResult(
                cols or ["日期", "时间", "表号", "00:00", "00:15", "负荷"],
                None,
            ),
            initial=True,
        )
        return s

    def test_defaults(self):
        s = self.build()

        self.assertEqual(s.fmt, "long")
        self.assertEqual(s.header, 0)
        self.assertEqual(s.encoding, "auto")
        self.assertEqual(s.delimiter, ",")
        self.assertTrue(s.save)
        self.assertFalse(s.all_files)
        self.assertFalse(s.all_sheets)

    def test_long_result_load_is_list(self):
        s = self.build()

        s.set_field("date", "日期")
        s.set_field("time", "时间")
        s.set_field("asset", "表号")
        s.set_field("load", "负荷")

        r = s.result()

        self.assertEqual(r["load_col"], ["负荷"])
        self.assertEqual(r["format_type"], "long")
        self.assertEqual(r["time_col"], "时间")
        self.assertEqual(r["asset_col"], "表号")
        self.assertFalse(r["transpose"])
        self.assertFalse(r["convert_accumulated"])

    def test_optional_fields_none(self):
        s = self.build()

        r = s.result()

        self.assertIsNone(r["time_col"])
        self.assertIsNone(r["asset_col"])

    def test_wide_requires_loads(self):
        s = self.build()
        s.set_format("wide")

        with self.assertRaises(ValueError):
            s.result()

        self.assertIn("load", s.errors)

    def test_wide_order_matches_columns(self):
        s = self.build()
        s.set_format("wide")

        s.toggle_load("00:15", True)
        s.toggle_load("00:00", True)

        r = s.result()

        self.assertEqual(r["load_col"], ["00:00", "00:15"])
        self.assertIsNone(r["time_col"])

    def test_long_clears_multi_selection(self):
        s = self.build()
        s.set_format("wide")
        s.toggle_load("00:00", True)
        s.set_format("long")

        self.assertEqual(s.loads, [])

    def test_transposed_time_required(self):
        s = self.build(
            cols=["日期", "时间", "表号", "2026-01-01"]
        )

        s.set_format("wide_transposed")
        s.toggle_load("2026-01-01", True)

        with self.assertRaises(ValueError):
            s.result()

        self.assertIn("time", s.errors)

        s.set_field("time", "时间")
        result = s.result()

        self.assertEqual(result["format_type"], "wide_transposed")
        self.assertTrue(result["transpose"])
        self.assertEqual(result["time_col"], "时间")

    def test_accumulated_flags(self):
        s = self.build()
        s.set_format("accumulated")
        s.toggle_load("00:00", True)

        r = s.result()

        self.assertTrue(r["convert_accumulated"])
        self.assertFalse(r["transpose"])
        self.assertIsNone(r["time_col"])

    def test_aggregate_validation(self):
        s = self.build(
            cols=["日期", "时间", "2026-01-01"]
        )

        s.set_format("wide_transposed")
        s.set_field("date", "")
        s.set_field("time", "")

        errors = s.validate()

        self.assertEqual(set(errors), {"date", "time", "load"})

    def test_clear_only_corrected_error(self):
        s = self.build()
        s.set_format("wide")
        s.set_field("date", "")
        s.validate()

        s.set_field("date", "日期")

        self.assertNotIn("date", s.errors)
        self.assertIn("load", s.errors)

    def test_smart_precedes_history(self):
        cfg = FakeConfig()
        cfg.recommended = {
            "date_col": "时间",
            "load_col": "表号",
        }

        tools = make_tools(
            smart_classify_columns=lambda c, d: {
                "date_col": "日期",
                "load_col": ["负荷"],
                "format_type": "long",
            }
        )

        s = self.build(tools=tools, cfg=cfg)

        self.assertEqual(s.date, "日期")
        self.assertEqual(s.load, "负荷")
        self.assertIn("智能识别", s.confidence)

    def test_fallback_to_history(self):
        cfg = FakeConfig()
        cfg.recommended = {
            "date_col": "日期",
            "load_col": "负荷",
            "format_type": "long",
        }

        s = self.build(cfg=cfg)

        self.assertEqual(s.load, "负荷")
        self.assertIn("历史配置", s.confidence)

    def test_fuzzy_is_suggestion_not_assignment(self):
        s = self.build(
            cols=["日期", "原始负荷", "load_value_2026"]
        )

        s.set_field("load", "原始负荷")

        s.apply_history({
            "date_col": "日期",
            "load_col": "load_value_2025",
            "format_type": "long",
        })

        self.assertEqual(s.load, "原始负荷")
        self.assertTrue(s.warnings)

    def test_legacy_wide_load_string(self):
        s = self.build()

        s.apply_history({
            "date_col": "日期",
            "load_col": "00:15",
            "format_type": "wide",
        })

        self.assertEqual(s.loads, ["00:15"])

    def test_undo_restores_transpose(self):
        s = self.build()

        s.set_format("wide_transposed")
        s.set_field("time", "时间")
        s.toggle_load("00:00", True)

        before = s.snapshot()

        s.save_snapshot()
        s.apply_smart({
            "format_type": "long",
            "date_col": "日期",
            "load_col": "负荷",
        })
        s.undo()

        self.assertEqual(s.snapshot(), before)
        self.assertIsNone(s.pre_auto)

    def test_visual_initial_mapping_precedence(self):
        s = self.build(
            initial_mapping={
                "format_type": "long",
                "date_col": "日期",
                "load_col": "负荷",
            }
        )

        s.apply_visual({
            "format_type": "long",
            "date_col": "日期",
            "load_col": "表号",
        })

        self.assertEqual(s.load, "负荷")

    def test_refresh_preserves_valid_selection(self):
        s = self.build()

        s.set_field("date", "日期")
        s.set_field("load", "负荷")
        s.set_field("asset", "表号")

        s.populate(
            ReadResult(["新列", "日期", "负荷"], None),
            initial=False,
        )

        self.assertEqual(s.date, "日期")
        self.assertEqual(s.load, "负荷")
        self.assertEqual(s.asset, "")

    def test_apply_all_no_recursive_reference(self):
        s = self.build(
            multi_sheet=True,
            batch_multi_file=True,
        )

        s.set_option("allSheets", True)
        s.set_option("allFiles", True)

        result = s.result()
        base = result["__base_mapping"]

        self.assertTrue(result["__apply_to_all_sheets"])
        self.assertTrue(result["__apply_to_all_files"])
        self.assertFalse(any(k.startswith("__") for k in base))
        self.assertIsNot(base, result)

        base["load_col"].append("不会污染主结果")
        self.assertNotIn("不会污染主结果", result["load_col"])

    def test_single_sheet_ignores_all_sheet_option(self):
        s = self.build()
        s.set_option("allSheets", True)
        s.set_option("allFiles", True)

        result = s.result()

        self.assertNotIn("__apply_to_all_sheets", result)
        self.assertNotIn("__apply_to_all_files", result)

    def test_header_and_delimiter(self):
        s = self.build()

        s.set_option("header", 19)
        s.set_option("delimiter", " ")

        r = s.result()

        self.assertEqual(r["header_row"], 19)
        self.assertEqual(r["delimiter"], " ")

    def test_save_pattern(self):
        cfg = FakeConfig()
        s = self.build(cfg=cfg)

        result = s.result()
        warning = s.persist(result)

        self.assertEqual(warning, "")
        self.assertEqual(cfg.saved[0][0], "load*.csv")
        self.assertEqual(cfg.history, result)

    def test_unsaved_still_updates_last_map(self):
        cfg = FakeConfig()
        s = self.build(cfg=cfg)
        s.set_option("save", False)

        result = s.result()
        s.persist(result)

        self.assertEqual(cfg.history, result)
        self.assertEqual(cfg.saved, [])

    def test_save_failure_is_warning(self):
        cfg = FakeConfig()
        cfg.success = False
        s = self.build(cfg=cfg)

        warning = s.persist(s.result())

        self.assertIn("保存失败", warning)

    def test_csv_read_uses_current_options(self):
        frame = Mock()
        frame.columns = ["日期", "负荷"]

        pd = Mock()
        pd.read_csv.return_value = frame

        columns = Mock(return_value=["日期", "负荷"])

        tools = make_tools(
            get_columns_fast=columns,
            get_pd=lambda: pd,
        )

        request = ReadRequest(
            fp="test.csv",
            sheet="CSV文件",
            header=3,
            encoding="gb18030",
            delimiter=";",
        )

        result = read_columns_and_sample(tools, request)

        columns.assert_called_once_with(
            "test.csv", None, 3, "gb18030", ";"
        )

        pd.read_csv.assert_called_once_with(
            "test.csv",
            encoding="gb18030",
            sep=";",
            header=3,
            nrows=200,
        )

        self.assertIs(result.sample, frame)

    def test_sample_failure_does_not_destroy_columns(self):
        pd = Mock()
        pd.read_csv.side_effect = ValueError("bad sample")

        tools = make_tools(get_pd=lambda: pd)

        result = read_columns_and_sample(
            tools,
            ReadRequest("test.csv", "CSV文件", 0, "auto", ","),
        )

        self.assertTrue(result.columns)
        self.assertIsNone(result.sample)
        self.assertIn("bad sample", result.sample_error)


if __name__ == "__main__":
    unittest.main()
