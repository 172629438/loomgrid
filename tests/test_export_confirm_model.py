"""生成确认清单纯模型测试。

运行：
    python -m unittest discover -s tests -p "test_export_confirm_model.py" -v
"""

from __future__ import annotations

import copy
import os
import tempfile
import unittest
from pathlib import Path

from pro.model.export_confirm import (
    DUPLICATE_STATUS,
    ExportConfirmSession,
    apply_confirm_billings,
    int_key_map,
    wire_map,
)


def fake_generate_filename(template, context):
    return template.format(**context) + ".png"


def fake_sanitize_name(value):
    return value.replace("/", "_").replace(":", "_")


class ExportConfirmModelTest(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

        self.payload = {
            "summaries": [
                {
                    "asset_value": "A/001",
                    "month_str": "2026-01",
                    "sheet_name": "Sheet1",
                },
                {
                    "asset_value": "B002",
                    "month_str": "2026-02",
                    "sheet_name": "Sheet2",
                },
                {
                    "asset_value": "",
                    "month_str": "2026-03",
                    "sheet_name": "Sheet3",
                },
                {
                    "asset_value": "D004",
                    "month_str": "2026-04",
                    "sheet_name": "Sheet4",
                },
            ],

            # 刻意不使用连续索引和自然排序。
            "selected_indices": [2, 0, 3],

            "output_dir": str(self.root / "out"),

            "filename_template": "{year_month}_{sheet}",
            "title_template": "{table_no}_{year_month}",

            "classify_by_asset": True,

            "global_multiplier": 2.0,

            "per_group_multiplier": {
                "0": 3.25,
            },

            "per_group_billing": {
                "3": {
                    "type": "capacity",
                    "value": 300.0,
                },
            },

            "billing_dict": {
                "0": {
                    "type": "capacity",
                    "value": 100.0,
                },
                "3": {
                    "type": "capacity",
                    "value": 200.0,
                },
            },

            "highlight_flags": {
                "0": False,
                "2": True,
                "3": True,
            },
        }

    def tearDown(self):
        self._tmp.cleanup()

    def make_session(self, **overrides):
        payload = copy.deepcopy(self.payload)
        payload.update(overrides)

        return ExportConfirmSession(
            payload,
            fake_generate_filename,
            fake_sanitize_name,
        )

    # ------------------------------------------------------------------
    # 初始状态
    # ------------------------------------------------------------------

    def test_original_indices_and_order(self):
        session = self.make_session()

        self.assertEqual(
            [row.idx for row in session.rows],
            [2, 0, 3],
        )

        self.assertEqual(session.total_count, 3)
        self.assertEqual(session.checked_count, 3)

    def test_all_checked_but_no_rows_marked(self):
        session = self.make_session()

        self.assertTrue(all(row.checked for row in session.rows))
        self.assertTrue(all(not row.marked for row in session.rows))
        self.assertEqual(session.marked_count, 0)

    def test_initial_multiplier_fallback(self):
        session = self.make_session()

        self.assertEqual(
            session.row(0).multiplier_text,
            "3.2500",
        )

        self.assertEqual(
            session.row(2).multiplier_text,
            "2.0000",
        )

        self.assertTrue(session.row(0).custom_multiplier)
        self.assertFalse(session.row(2).custom_multiplier)

    def test_initial_billing_priority(self):
        session = self.make_session()

        self.assertEqual(session.row(3).billing_text, "300.00")
        self.assertEqual(session.row(0).billing_text, "100.00")
        self.assertEqual(session.row(2).billing_text, "")

        self.assertTrue(session.row(3).custom_billing)
        self.assertFalse(session.row(0).custom_billing)

    def test_initial_statistics(self):
        session = self.make_session()

        self.assertEqual(session.custom_multiplier_count, 1)
        self.assertEqual(session.custom_billing_count, 1)

        self.assertEqual(
            session.stats_text,
            "共 3 张图表 | 自定义倍率: 1 张 | 自定义容量: 1 张",
        )

    def test_highlight_default_true(self):
        session = self.make_session(highlight_flags=None)

        self.assertTrue(
            all(row.highlight for row in session.rows)
        )

    def test_partial_highlight_defaults_true(self):
        session = self.make_session(
            highlight_flags={"0": False}
        )

        self.assertFalse(session.row(0).highlight)
        self.assertTrue(session.row(2).highlight)

    def test_missing_asset(self):
        session = self.make_session()

        self.assertEqual(session.row(2).asset, "未命名")

        self.assertEqual(
            session.row(2).path_preview,
            os.path.join("其他", "2026-03_Sheet3.png"),
        )

    def test_invalid_index_rejected(self):
        with self.assertRaises(ValueError):
            self.make_session(selected_indices=[100])

    def test_duplicate_index_rejected(self):
        with self.assertRaises(ValueError):
            self.make_session(selected_indices=[0, 0])

    # ------------------------------------------------------------------
    # 文件名与目录
    # ------------------------------------------------------------------

    def test_classified_path_preview(self):
        session = self.make_session()

        self.assertEqual(
            session.row(0).path_preview,
            os.path.join("A_001", "2026-01_Sheet1.png"),
        )

    def test_non_classified_path_preview(self):
        session = self.make_session(classify_by_asset=False)

        self.assertEqual(
            session.row(0).path_preview,
            "2026-01_Sheet1.png",
        )

    def test_filename_context(self):
        session = self.make_session(
            filename_template="{table_no}_{asset}_{year_month}_{sheet}",
            classify_by_asset=False,
        )

        self.assertEqual(
            session.row(2).path_preview,
            "未命名_未命名_2026-03_Sheet3.png",
        )

    def test_existing_file_status(self):
        session = self.make_session()

        target = (
            Path(session.output_dir)
            / session.row(0).path_preview
        )

        target.parent.mkdir(parents=True)
        target.write_bytes(b"old")

        session.refresh_paths()

        self.assertEqual(
            session.row(0).status,
            DUPLICATE_STATUS,
        )

        self.assertNotIn("覆盖", session.row(0).status)

    def test_output_dir_refresh(self):
        session = self.make_session()

        old_path = (
            Path(session.output_dir)
            / session.row(3).path_preview
        )

        old_path.parent.mkdir(parents=True)
        old_path.write_bytes(b"old")

        session.refresh_paths()

        self.assertEqual(
            session.row(3).status,
            DUPLICATE_STATUS,
        )

        session.set_output_dir(str(self.root / "another"))
        session.refresh_paths()

        self.assertEqual(session.row(3).status, "")

    def test_create_folder(self):
        session = self.make_session()

        new_dir = session.create_folder("子目录")

        self.assertTrue(Path(new_dir).is_dir())
        self.assertEqual(session.output_dir, new_dir)

    def test_create_same_folder_is_allowed(self):
        session = self.make_session()

        existing = Path(session.output_dir) / "已经存在"
        existing.mkdir(parents=True)

        result = session.create_folder("已经存在")

        self.assertEqual(Path(result), existing)

    def test_create_folder_empty_name(self):
        session = self.make_session()

        with self.assertRaises(ValueError):
            session.create_folder("")

    # ------------------------------------------------------------------
    # 单格编辑
    # ------------------------------------------------------------------

    def test_edit_multiplier(self):
        session = self.make_session()

        self.assertTrue(
            session.edit(2, "multiplier", "7.12345")
        )

        self.assertEqual(
            session.per_group_multiplier[2],
            7.12345,
        )

        self.assertTrue(session.row(2).custom_multiplier)

        result = session.result(ensure_directory=False)

        self.assertEqual(result["multipliers"][2], 7.12345)

    def test_edit_multiplier_same_as_global_is_custom(self):
        session = self.make_session()

        session.edit(2, "multiplier", "2")

        self.assertTrue(session.row(2).custom_multiplier)

    def test_invalid_multiplier_restores_previous(self):
        session = self.make_session()

        self.assertFalse(
            session.edit(0, "multiplier", "abc")
        )

        self.assertEqual(
            session.row(0).multiplier_text,
            "3.2500",
        )

    def test_invalid_empty_multiplier_restores_global(self):
        session = self.make_session()

        self.assertFalse(
            session.edit(2, "multiplier", "")
        )

        self.assertEqual(
            session.row(2).multiplier_text,
            "2.0000",
        )

        self.assertFalse(session.row(2).custom_multiplier)

    def test_non_finite_multiplier_rejected(self):
        session = self.make_session()

        self.assertFalse(
            session.edit(2, "multiplier", "nan")
        )
        self.assertEqual(
            session.row(2).multiplier_text,
            "2.0000",
        )

    def test_non_finite_billing_rejected(self):
        session = self.make_session()
        before = session.row(2).billing_text

        self.assertFalse(
            session.edit(2, "billing", "inf")
        )
        self.assertEqual(session.row(2).billing_text, before)

    def test_single_multiplier_rejects_negative(self):
        session = self.make_session()

        self.assertFalse(
            session.edit(2, "multiplier", "-2.5")
        )

        self.assertNotIn(2, session.per_group_multiplier)
        self.assertEqual(session.row(2).multiplier_text, "2.0000")

    def test_edit_billing(self):
        session = self.make_session()

        session.edit(2, "billing", "450.75")

        self.assertEqual(
            session.per_group_billing[2],
            {
                "type": "capacity",
                "value": 450.75,
            },
        )

        self.assertTrue(session.row(2).custom_billing)

    def test_invalid_billing_restores_previous(self):
        session = self.make_session()

        self.assertFalse(
            session.edit(3, "billing", "bad")
        )

        self.assertEqual(
            session.row(3).billing_text,
            "300.00",
        )

    def test_clear_custom_billing(self):
        session = self.make_session()

        session.edit(3, "billing", "   ")

        self.assertNotIn(3, session.per_group_billing)

        self.assertEqual(session.row(3).billing_text, "")
        self.assertFalse(session.row(3).custom_billing)

        result = session.result(ensure_directory=False)

        self.assertNotIn(3, result["billings"])

    def test_clear_inherited_billing(self):
        session = self.make_session()

        session.edit(0, "billing", "")

        self.assertEqual(session.row(0).billing_text, "")

        result = session.result(ensure_directory=False)

        self.assertNotIn(0, result["billings"])

    def test_unknown_field_rejected(self):
        session = self.make_session()

        with self.assertRaises(ValueError):
            session.edit(0, "asset", "new-name")

    # ------------------------------------------------------------------
    # 行选中与生成勾选
    # ------------------------------------------------------------------

    def test_row_pick_does_not_change_checked(self):
        session = self.make_session()

        session.pick(0)

        self.assertTrue(session.row(0).marked)
        self.assertEqual(session.marked_count, 1)
        self.assertEqual(session.checked_count, 3)

    def test_checked_does_not_change_row_pick(self):
        session = self.make_session()

        session.pick(0)
        session.set_checked(0, False)

        self.assertTrue(session.row(0).marked)
        self.assertFalse(session.row(0).checked)

    def test_ctrl_multi_selection(self):
        session = self.make_session()

        session.pick(2)
        session.pick(3, ctrl=True)

        self.assertTrue(session.row(2).marked)
        self.assertTrue(session.row(3).marked)

        self.assertEqual(session.marked_count, 2)

        session.pick(2, ctrl=True)

        self.assertFalse(session.row(2).marked)
        self.assertEqual(session.marked_count, 1)

    def test_shift_selection_uses_display_order(self):
        session = self.make_session()

        session.pick(2)
        session.pick(3, shift=True)

        self.assertEqual(session.marked_count, 3)

    def test_select_deselect_invert(self):
        session = self.make_session()

        session.deselect_all()
        self.assertEqual(session.checked_count, 0)

        session.invert()
        self.assertEqual(session.checked_count, 3)

        session.set_checked(0, False)

        session.invert()

        self.assertEqual(session.checked_count, 1)
        self.assertTrue(session.row(0).checked)

        session.select_all()

        self.assertEqual(session.checked_count, 3)

    # ------------------------------------------------------------------
    # 批量修改
    # ------------------------------------------------------------------

    def test_batch_requires_marked_rows(self):
        session = self.make_session()

        with self.assertRaisesRegex(ValueError, "请先选中"):
            session.batch_multiplier(10)

        with self.assertRaisesRegex(ValueError, "请先选中"):
            session.batch_billing("100")

        with self.assertRaisesRegex(ValueError, "请先选中"):
            session.reset_custom()

    def test_batch_multiplier(self):
        session = self.make_session()

        session.pick(2)
        session.pick(3, ctrl=True)

        session.batch_multiplier(12.5)

        self.assertEqual(
            session.row(2).multiplier_text,
            "12.5000",
        )

        self.assertEqual(
            session.row(3).multiplier_text,
            "12.5000",
        )

        self.assertEqual(
            session.row(0).multiplier_text,
            "3.2500",
        )

        self.assertEqual(session.custom_multiplier_count, 3)

    def test_batch_multiplier_boundaries(self):
        session = self.make_session()

        session.pick(2)

        session.batch_multiplier(0.01)
        self.assertEqual(session.row(2).multiplier_text, "0.0100")

        session.batch_multiplier(10_000_000.0)

        self.assertEqual(
            session.row(2).multiplier_text,
            "10000000.0000",
        )

        with self.assertRaises(ValueError):
            session.batch_multiplier(0)

        with self.assertRaises(ValueError):
            session.batch_multiplier(10_000_001)

    def test_batch_billing(self):
        session = self.make_session()

        session.pick(0)
        session.pick(2, ctrl=True)

        session.batch_billing("678.9")

        self.assertEqual(session.row(0).billing_text, "678.90")
        self.assertEqual(session.row(2).billing_text, "678.90")

        self.assertTrue(session.row(0).custom_billing)
        self.assertTrue(session.row(2).custom_billing)

    def test_batch_billing_invalid_does_not_write(self):
        session = self.make_session()

        session.pick(3)

        before = copy.deepcopy(session.per_group_billing)

        self.assertFalse(session.batch_billing("invalid"))

        self.assertEqual(session.per_group_billing, before)
        self.assertEqual(session.row(3).billing_text, "300.00")

    def test_batch_clear_billing(self):
        session = self.make_session()

        session.pick(0)
        session.pick(3, ctrl=True)

        session.batch_billing("")

        self.assertEqual(session.row(0).billing_text, "")
        self.assertEqual(session.row(3).billing_text, "")

        result = session.result(ensure_directory=False)

        self.assertEqual(result["billings"], {})

    # ------------------------------------------------------------------
    # 重置与过滤
    # ------------------------------------------------------------------

    def test_reset_custom_multiplier(self):
        session = self.make_session()

        session.pick(0)
        session.reset_custom()

        self.assertEqual(
            session.row(0).multiplier_text,
            "2.0000",
        )

        self.assertFalse(session.row(0).custom_multiplier)

        # 原本不是自定义容量，不应该被重置。
        self.assertEqual(session.row(0).billing_text, "100.00")

    def test_reset_custom_billing_becomes_empty(self):
        session = self.make_session()

        session.pick(3)
        session.reset_custom()

        self.assertEqual(session.row(3).billing_text, "")

        self.assertFalse(session.row(3).custom_billing)

        self.assertNotIn(3, session.per_group_billing)

    def test_filter_custom(self):
        session = self.make_session()

        session.set_only_custom(True)

        self.assertEqual(
            [row.idx for row in session.visible_rows],
            [0, 3],
        )

        self.assertEqual(session.total_count, 3)

    def test_filter_reacts_to_reset(self):
        session = self.make_session()

        session.set_only_custom(True)

        session.pick(0)
        session.reset_custom()

        self.assertEqual(
            [row.idx for row in session.visible_rows],
            [3],
        )

    def test_filter_reacts_to_new_custom(self):
        session = self.make_session()

        session.set_only_custom(True)

        session.edit(2, "multiplier", "5")

        self.assertEqual(
            [row.idx for row in session.visible_rows],
            [2, 0, 3],
        )

    def test_select_all_includes_hidden_rows(self):
        session = self.make_session()

        session.set_only_custom(True)
        session.deselect_all()

        self.assertEqual(session.checked_count, 0)

        session.select_all()

        self.assertEqual(session.checked_count, 3)

    def test_result_includes_checked_hidden_rows(self):
        session = self.make_session()

        session.set_only_custom(True)

        result = session.result(ensure_directory=False)

        self.assertEqual(result["indices"], [2, 0, 3])

    # ------------------------------------------------------------------
    # 生成确认结果
    # ------------------------------------------------------------------

    def test_result_contains_complete_multiplier_values(self):
        session = self.make_session()

        result = session.result(ensure_directory=False)

        self.assertEqual(
            result["multipliers"],
            {
                2: 2.0,
                0: 3.25,
                3: 2.0,
            },
        )

    def test_result_contains_effective_billing(self):
        session = self.make_session()

        result = session.result(ensure_directory=False)

        self.assertEqual(
            result["billings"],
            {
                0: {
                    "type": "capacity",
                    "value": 100.0,
                },
                3: {
                    "type": "capacity",
                    "value": 300.0,
                },
            },
        )

    def test_result_excludes_unchecked(self):
        session = self.make_session()

        session.set_checked(0, False)

        result = session.result(ensure_directory=False)

        self.assertEqual(result["indices"], [2, 3])

        self.assertNotIn(0, result["multipliers"])
        self.assertNotIn(0, result["billings"])

    def test_result_requires_checked_item(self):
        session = self.make_session()

        session.deselect_all()

        with self.assertRaisesRegex(ValueError, "至少勾选一项"):
            session.result()

    def test_result_creates_output_dir(self):
        session = self.make_session()

        self.assertFalse(Path(session.output_dir).exists())

        result = session.result()

        self.assertTrue(Path(result["output_dir"]).is_dir())

    def test_result_rejects_directory_pointing_to_file(self):
        session = self.make_session()

        path = self.root / "file.txt"
        path.write_text("not a directory", encoding="utf-8")

        session.set_output_dir(str(path))

        with self.assertRaises(OSError):
            session.result()

    def test_highlight_result(self):
        session = self.make_session()

        session.set_highlight(2, False)

        result = session.result(ensure_directory=False)

        self.assertFalse(result["highlight_flags"][2])
        self.assertFalse(result["highlight_flags"][0])

    def test_return_preview_only_submits_highlight(self):
        session = self.make_session()

        session.edit(2, "multiplier", "99")
        session.edit(2, "billing", "500")

        session.set_checked(0, False)
        session.set_highlight(2, False)

        session.set_output_dir(str(self.root / "changed"))

        result = session.return_result()

        self.assertEqual(
            set(result),
            {
                "__return_to_preview__",
                "highlight_flags",
            },
        )

        self.assertTrue(result["__return_to_preview__"])
        self.assertFalse(result["highlight_flags"][2])

        self.assertNotIn("multipliers", result)
        self.assertNotIn("billings", result)
        self.assertNotIn("indices", result)
        self.assertNotIn("output_dir", result)

    def test_model_does_not_mutate_input_payload(self):
        payload = copy.deepcopy(self.payload)
        before = copy.deepcopy(payload)

        session = ExportConfirmSession(
            payload,
            fake_generate_filename,
            fake_sanitize_name,
        )

        session.edit(0, "multiplier", "999")
        session.edit(3, "billing", "888")
        session.set_highlight(0, True)

        self.assertEqual(payload, before)

    # ------------------------------------------------------------------
    # Runner 最终容量应用
    # ------------------------------------------------------------------

    def test_apply_billings_removes_deleted_fallback(self):
        custom = {
            3: {
                "type": "capacity",
                "value": 300.0,
            },
        }

        inherited = {
            3: {
                "type": "capacity",
                "value": 200.0,
            },
        }

        apply_confirm_billings(
            selected_indices=[3],
            billings={},
            per_group_billing=custom,
            billing_dict=inherited,
        )

        self.assertNotIn(3, custom)
        self.assertNotIn(3, inherited)

        # 与 Runner._generate_charts 的取值逻辑对拍。
        billing = custom.get(3) or inherited.get(3)

        self.assertIsNone(billing)

    def test_apply_billings_does_not_affect_unselected(self):
        custom = {
            0: {
                "type": "capacity",
                "value": 123.0,
            },
            3: {
                "type": "capacity",
                "value": 456.0,
            },
        }

        inherited = {
            0: {
                "type": "capacity",
                "value": 111.0,
            },
        }

        apply_confirm_billings(
            selected_indices=[3],
            billings={},
            per_group_billing=custom,
            billing_dict=inherited,
        )

        self.assertIn(0, custom)
        self.assertIn(0, inherited)

        self.assertNotIn(3, custom)

    def test_apply_billings_updates_confirmed_value(self):
        custom = {}
        inherited = {}

        apply_confirm_billings(
            selected_indices=[2],
            billings={
                "2": {
                    "type": "capacity",
                    "value": 900.0,
                },
            },
            per_group_billing=custom,
            billing_dict=inherited,
        )

        self.assertEqual(custom[2]["value"], 900.0)

    # ------------------------------------------------------------------
    # QVariantMap 索引转换
    # ------------------------------------------------------------------

    def test_wire_map_roundtrip(self):
        original = {
            2: False,
            7: True,
        }

        encoded = wire_map(original)

        self.assertEqual(
            encoded,
            {
                "2": False,
                "7": True,
            },
        )

        self.assertEqual(int_key_map(encoded), original)

    def test_empty_map_roundtrip(self):
        self.assertEqual(wire_map(None), {})
        self.assertEqual(int_key_map(None), {})


if __name__ == "__main__":
    unittest.main()
