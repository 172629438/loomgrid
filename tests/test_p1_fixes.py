# -*- coding: utf-8 -*-
"""11–14 批 P1 属实条目的回归测试（2026-12-25 修复）。

覆盖：
- #02 ui_logic：last_billing_* 进 defaults + 快速模式恢复容量线
- #24 stages._sample_df：CSV 读样本带 delimiter
- #21 报告同名：按 generate_filename 列表 + `_N` 顺延名回查 summary
"""
from __future__ import annotations

import os
import tempfile
import unittest
from types import SimpleNamespace

from plotting.naming import generate_filename

TPL = "{table_no}_{year_month}_负荷曲线"


def _summary(asset, month, file_path, sheet="Sheet1"):
    return SimpleNamespace(
        asset_value=asset,
        month_str=month,
        file_path=file_path,
        sheet_name=sheet,
    )


class UiLogicBillingDefaultsTests(unittest.TestCase):
    def test_defaults_has_last_billing(self):
        from pro_max.ui_logic import defaults

        d = defaults()
        self.assertIn("last_billing_enabled", d)
        self.assertIn("last_billing_value", d)
        self.assertIs(d["last_billing_enabled"], False)
        self.assertEqual(d["last_billing_value"], "")

    def test_validated_settings_keeps_last_billing(self):
        from pro_max.ui_logic import validated_settings

        out = validated_settings({
            "last_billing_enabled": True,
            "last_billing_value": "900",
        })
        self.assertIs(out["last_billing_enabled"], True)
        self.assertEqual(out["last_billing_value"], "900")
        # 类型不对仍被拒
        with self.assertRaises(ValueError):
            validated_settings({"last_billing_enabled": "yes"})

    def test_quick_preview_restores_billing(self):
        from pro_max.ui_logic import default_preview_settings

        cfg = {"last_billing_enabled": True, "last_billing_value": "900"}
        out = default_preview_settings(3, "/tmp/out", cfg)
        self.assertEqual(out["billing_dict"], {
            0: {"type": "capacity", "value": 900.0},
            1: {"type": "capacity", "value": 900.0},
            2: {"type": "capacity", "value": 900.0},
        })
        self.assertEqual(out["per_group_billing"], {})

        off = default_preview_settings(2, "/tmp/out", {"last_billing_enabled": False,
                                                       "last_billing_value": "900"})
        self.assertEqual(off["billing_dict"], {})
        bad = default_preview_settings(2, "/tmp/out", {"last_billing_enabled": True,
                                                       "last_billing_value": "abc"})
        self.assertEqual(bad["billing_dict"], {})


class SampleDelimiterTests(unittest.TestCase):
    def test_sample_df_uses_delimiter(self):
        from pro.pipeline.stages import _sample_df as pro_sample
        from pro_max.pipeline.stages import _sample_df as max_sample

        with tempfile.TemporaryDirectory() as tmp:
            fp = os.path.join(tmp, "semi.csv")
            with open(fp, "w", encoding="utf-8") as f:
                f.write("日期;时间;负荷\n2025-01-01;00:00;100\n2025-01-01;00:15;110\n")
            for fn in (pro_sample, max_sample):
                df = fn(fp, "CSV文件", 0, ";")
                self.assertIsNotNone(df)
                self.assertEqual(list(df.columns), ["日期", "时间", "负荷"])
                self.assertAlmostEqual(float(df.iloc[0]["负荷"]), 100.0)


class GenerationReportDuplicateNameTests(unittest.TestCase):
    def _summaries(self):
        return [
            _summary("A", "2025-01", "C:/data/one.xlsx", "S1"),
            _summary("A", "2025-01", "C:/data/two.xlsx", "S2"),
        ]

    def test_generation_report_suffix_matches_second(self):
        from pro.pipeline.generation_report import render_generation_report

        name = generate_filename(TPL, {"year_month": "2025-01", "table_no": "A",
                                       "asset": "A", "sheet": "S1"})
        stem, ext = os.path.splitext(name)
        with tempfile.TemporaryDirectory() as tmp:
            html = render_generation_report(
                output_dir=tmp,
                paths=[os.path.join(tmp, name), os.path.join(tmp, stem + "_1" + ext)],
                failed=[],
                summaries=self._summaries(),
                filename_template=TPL,
                generate_filename=generate_filename,
            )
            self.assertIn("one.xlsx", html)
            self.assertIn("two.xlsx", html)

    def test_export_report_suffix_matches_second(self):
        from services.export import _generation_name_index, _match_generation_summary

        index = _generation_name_index(self._summaries(), TPL)
        name = generate_filename(TPL, {"year_month": "2025-01", "table_no": "A",
                                       "asset": "A", "sheet": "S1"})
        self.assertEqual(len(index[name]), 2)
        stem, ext = os.path.splitext(name)
        first = _match_generation_summary(name, index)
        second = _match_generation_summary(stem + "_1" + ext, index)
        self.assertEqual(first.file_path, "C:/data/one.xlsx")
        self.assertEqual(second.file_path, "C:/data/two.xlsx")
        self.assertIsNone(_match_generation_summary("nope.png", index))


class ReportProducedMapTests(unittest.TestCase):
    """C2-5 / E4：导出端按组回传「实际落盘路径」→ 报告用权威映射，不靠 `_N` 后缀猜。"""

    def _summaries(self):
        return [
            _summary("A", "2025-01", "C:/data/one.xlsx", "S1"),
            _summary("A", "2025-01", "C:/data/two.xlsx", "S2"),
        ]

    def _names(self):
        name = generate_filename(TPL, {"year_month": "2025-01", "table_no": "A",
                                       "asset": "A", "sheet": "S1"})
        stem, ext = os.path.splitext(name)
        return name, stem + "_1" + ext

    @staticmethod
    def _row(html, basename):
        import re
        m = re.search(r"<tr><td>\d+</td><td>" + re.escape(basename) + r"</td>.*?</tr>", html)
        return m.group(0) if m else ""

    def test_export_report_produced_map_wins_over_suffix_guess(self):
        """组序反了也不靠后缀猜：x.png 实际是第二组的，x_1.png 是第一组的。"""
        from services.export import generate_report

        s1, s2 = self._summaries()
        n1, n2 = self._names()
        with tempfile.TemporaryDirectory() as tmp:
            p1 = os.path.join(tmp, n1)
            p2 = os.path.join(tmp, n2)
            produced = [(s2, p1), (s1, p2)]  # 权威映射：与 `_N` 后缀顺序相反
            report = generate_report([p1, p2], [], [s1, s2], tmp, TPL, produced=produced)
            html = open(report, encoding="utf-8").read()

        row1 = self._row(html, n1)
        row2 = self._row(html, n2)
        self.assertIn("two.xlsx", row1)
        self.assertNotIn("one.xlsx", row1)
        self.assertIn("one.xlsx", row2)
        self.assertNotIn("two.xlsx", row2)

    def test_generation_report_produced_map_wins_over_suffix_guess(self):
        from pro.pipeline.generation_report import render_generation_report

        s1, s2 = self._summaries()
        n1, n2 = self._names()
        html = render_generation_report(
            output_dir="/tmp",
            paths=[n1, n2],
            failed=[],
            summaries=[s1, s2],
            filename_template=TPL,
            generate_filename=generate_filename,
            produced=[(s2, n1), (s1, n2)],
        )
        row1 = self._row(html, n1)
        row2 = self._row(html, n2)
        self.assertIn("two.xlsx", row1)
        self.assertIn("one.xlsx", row2)

    def test_no_produced_falls_back_to_suffix_match(self):
        """无 produced 记录时仍走旧回退（`_N` 后缀）——不丢老行为。"""
        from services.export import generate_report

        s1, s2 = self._summaries()
        n1, n2 = self._names()
        with tempfile.TemporaryDirectory() as tmp:
            report = generate_report([os.path.join(tmp, n1), os.path.join(tmp, n2)],
                                     [], [s1, s2], tmp, TPL)
            html = open(report, encoding="utf-8").read()
        self.assertIn("one.xlsx", self._row(html, n1))
        self.assertIn("two.xlsx", self._row(html, n2))

    def test_produced_map_ignores_malformed_items(self):
        from services.export import _produced_path_map

        s1 = self._summaries()[0]
        m = _produced_path_map([None, (s1,), (s1, ""), (s1, "/x/y/z.png")])
        self.assertIn("z.png", m)
        self.assertIs(m["z.png"], s1)


class K8UiModelTests(unittest.TestCase):
    """共存 P1-6：K8 容量线单位的 form 字段 / 校验 / apply_setting 折算。"""

    @staticmethod
    def _summaries():
        def s(asset, month):
            return SimpleNamespace(
                asset_value=asset, month_str=month, sheet_name="Sheet1",
                date_count=2, time_points=96, min_val=1.5, max_val=12.5,
                mapping={"format_type": "long"}, dropped_ratio=0.0,
                conversion_failed=False,
            )

        return [s("A", "2025-01"), s("B", "2025-01")]

    def _session(self):
        from pro_max.preview_model import PreviewSession

        return PreviewSession(self._summaries(), {"output_dir": "/tmp/x"})

    def test_defaults_active_kw(self):
        s = self._session()
        self.assertEqual(s.form["capacity_basis"], "active_kw")
        self.assertEqual(s.form["power_factor"], 0.9)

    def test_set_field_validation(self):
        s = self._session()
        s.set_field("capacity_basis", "transformer_kva")
        self.assertEqual(s.form["capacity_basis"], "transformer_kva")
        with self.assertRaises(ValueError):
            s.set_field("capacity_basis", "bogus")
        with self.assertRaises(ValueError):
            s.set_field("power_factor", 0)
        with self.assertRaises(ValueError):
            s.set_field("transformer_kva", -1)

    def test_apply_setting_transformer_kva(self):
        s = self._session()
        s.set_field("billing_enabled", True)
        s.set_field("capacity_basis", "transformer_kva")
        s.set_field("power_factor", 0.9)
        s.apply_setting("bill", "current", 1000)
        self.assertEqual(s.settings.effective_billing(s.current)["value"], 900.0)

    def test_default_basis_unchanged(self):
        s = self._session()
        s.set_field("billing_enabled", True)
        s.apply_setting("bill", "current", 500)
        self.assertEqual(s.settings.effective_billing(s.current)["value"], 500.0)

    def test_undo_redo_restores_basis_kva_pf_atomically(self):
        """K8 undo/redo 原子恢复（GPT 复审 C2-3）。"""
        s = self._session()
        s.set_field("billing_enabled", True)
        s.set_field("capacity_basis", "transformer_kva")
        s.set_field("power_factor", 0.9)
        s.apply_setting("bill", "current", 1000)
        self.assertEqual(s.settings.effective_billing(s.current)["value"], 900.0)
        self.assertEqual(float(s.form["transformer_kva"]), 1000.0)

        s.history("bill")  # undo：billing 与三元组一并回退
        self.assertIsNone(s.settings.effective_billing(s.current))
        self.assertEqual(s.form["capacity_basis"], "transformer_kva")
        self.assertEqual(float(s.form["transformer_kva"]), 0.0)

        s.history("bill", redo=True)
        self.assertEqual(s.settings.effective_billing(s.current)["value"], 900.0)
        self.assertEqual(float(s.form["transformer_kva"]), 1000.0)

    def test_persisted_settings_keys(self):
        s = self._session()
        ps = s.persisted_settings()
        for key in ("capacity_basis", "transformer_kva", "power_factor"):
            self.assertIn(key, ps)

    def test_result_carries_basis_fields(self):
        s = self._session()
        s.set_field("billing_enabled", True)
        s.set_field("capacity_basis", "transformer_kva")
        out = s.result()
        self.assertEqual(out["capacity_basis"], "transformer_kva")
        self.assertEqual(out["power_factor"], 0.9)


class ConventionsSnapshotMetaTests(unittest.TestCase):
    def test_meta_has_conventions_and_capacity_basis(self):
        import json
        import tempfile

        from pro_max import ui_logic as ui

        with tempfile.TemporaryDirectory() as d:
            result = {"output_dir": d, "paths": ["a.png"], "failed": []}
            settings = ui.defaults()
            settings["preview_settings"] = {
                "global_multiplier": 1.0,
                "capacity_basis": "transformer_kva",
                "transformer_kva": 1000.0,
                "power_factor": 0.9,
            }
            reports = ui.write_generation_reports(result, settings, ["s.csv"])
            with open(reports["meta"], encoding="utf-8") as fh:
                meta = json.load(fh)
            self.assertIn("conventions", meta)
            self.assertEqual(meta["conventions"]["version"], "v2")
            self.assertIn("effective", meta["conventions"])
            self.assertEqual(meta["preview_settings"]["capacity_basis"], "transformer_kva")


class RetryFailedTests(unittest.TestCase):
    """Pro「重试失败项」：run_plot_tasks 的 indices 契约。"""

    def test_plot_tasks_indices_length_mismatch(self):
        from pro.pipeline import workers

        with self.assertRaises(ValueError):
            workers.run_plot_tasks([], None, None, 0, indices=[1])


class ProfessionalOverrideKeyTests(unittest.TestCase):
    """verify-11-14 P0 #2/#4：专业分析的覆盖数据按 asset|month 键，cleaned 优先、否则 resampled。"""

    def _session(self):
        from pro_max.preview_model import PreviewSession

        return PreviewSession(K8UiModelTests._summaries(), {"output_dir": "/tmp/x"})

    def test_override_by_key(self):
        s = self._session()
        self.assertIsNone(s.override_by_key())
        s.set_resampled(0, {"load_array": [[1.0]], "time_labels": ["00:00"],
                            "date_labels": ["2025-01-01"]})
        out = s.override_by_key()
        self.assertEqual(list(out), ["A|2025-01"])
        self.assertEqual(out["A|2025-01"]["load_array"], [[1.0]])

        # clean_enabled 时 cleaned 优先
        s.form["clean_enabled"] = True
        s.cleaned[0] = {"load_array": [[2.0]], "time_labels": ["00:00"],
                        "date_labels": ["2025-01-01"]}
        self.assertEqual(s.override_by_key()["A|2025-01"]["load_array"], [[2.0]])


if __name__ == "__main__":
    unittest.main()
