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


if __name__ == "__main__":
    unittest.main()
