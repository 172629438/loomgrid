from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pro.main_support import (
    apply_config_candidate,
    cleanup_old_logs,
    cleanup_temp_files,
    export_config,
    initial_output_dir,
    read_config_candidate,
)
from pro.pipeline.batch_policy import (
    extract_table_number_fallback,
    mapping_timeout_seconds,
    resolve_worker_plan,
)
from pro.pipeline.generation_report import (
    completion_text,
    generate_report,
    render_generation_report,
)
from pro.pipeline.quick_mode import (
    build_quick_settings,
    build_regeneration_settings,
    persist_preview_preferences,
)


class FakeConfig:
    def __init__(self, values=None):
        self.values = dict(values or {})
        self.cfg = {
            "app": copy.deepcopy(self.values),
        }

        self._lock = threading.RLock()

        self.fail_migrate = False
        self.fail_save = False
        self.save_returns_false = False

        self.period_requests = []

    def app_set(self, key, default=None):
        return self.values.get(key, default)

    def set_app(self, key, value):
        self.values[key] = value

    def get_periods_for_all_months(self, province):
        self.period_requests.append(province)

        return {
            "2026-01": [
                {
                    "name": province,
                }
            ]
        }

    def _migrate(self):
        self.cfg["migrated"] = True

        if self.fail_migrate:
            raise RuntimeError("迁移失败")

    def save(self):
        if self.fail_save:
            raise OSError("保存失败")

        if self.save_returns_false:
            return False

        return None


DEFAULTS = SimpleNamespace(
    DEFAULT_WEEKDAY_COLOR="#111111",
    DEFAULT_WEEKEND_COLOR="#222222",
    DEFAULT_HOLIDAY_COLOR="#333333",
    DEFAULT_WEEKEND_LINE_WIDTH=1.25,
    DEFAULT_HOLIDAY_LINE_WIDTH=1.75,
)


def fake_filename(template, context):
    return template.format(**context) + ".png"


def summary(asset, month, source):
    return SimpleNamespace(
        asset_value=asset,
        month_str=month,
        file_path=source,
        sheet_name="Sheet1",
    )


class QuickModeTests(unittest.TestCase):
    def test_default_settings(self):
        config = FakeConfig()

        result = build_quick_settings(
            config,
            [object(), object(), object()],
            "/output",
            DEFAULTS,
        )

        self.assertEqual(
            result["selected_indices"],
            [0, 1, 2],
        )

        self.assertEqual(
            result["global_multiplier"],
            1.0,
        )

        self.assertEqual(
            result["highlight_flags"],
            {
                0: True,
                1: True,
                2: True,
            },
        )

        self.assertTrue(result["show_daily"])
        self.assertTrue(result["show_avg"])

        self.assertFalse(result["show_max_demand"])
        self.assertFalse(result["dark_theme"])
        self.assertFalse(result["show_weekend_bg"])

        self.assertEqual(
            result["highlight_mode"],
            "none",
        )

        self.assertEqual(
            result["legend_position"],
            "right",
        )

        self.assertEqual(
            result["price_periods"],
            {},
        )

        self.assertEqual(
            result["filename_template"],
            "{table_no}_{year_month}_负荷曲线",
        )

    def test_ui_theme_does_not_change_chart_theme(self):
        config = FakeConfig(
            {
                "ui_dark_theme": True,
                "dark_theme": False,
            }
        )

        settings = build_quick_settings(
            config,
            [object()],
            "/output",
            DEFAULTS,
        )

        self.assertFalse(
            settings["dark_theme"]
        )

    def test_saved_defaults(self):
        config = FakeConfig(
            {
                "last_multiplier": 3.0,
                "highlight_enabled_default": False,
                "show_daily": False,
                "show_max_demand": True,
                "last_province_name": "浙江",
            }
        )

        settings = build_quick_settings(
            config,
            [object(), object()],
            "/output",
            DEFAULTS,
        )

        self.assertEqual(
            settings["global_multiplier"],
            3.0,
        )

        self.assertFalse(
            settings["show_daily"]
        )

        self.assertTrue(
            settings["show_max_demand"]
        )

        self.assertEqual(
            settings["highlight_flags"],
            {
                0: False,
                1: False,
            },
        )

        self.assertEqual(
            config.period_requests,
            ["浙江"],
        )

        self.assertTrue(
            settings["price_periods"]
        )

    def test_no_province(self):
        for province in (None, "", "无"):
            with self.subTest(province=province):
                config = FakeConfig(
                    {
                        "last_province_name": province,
                    }
                )

                settings = build_quick_settings(
                    config,
                    [object()],
                    "/output",
                    DEFAULTS,
                )

                self.assertEqual(
                    settings["price_periods"],
                    {},
                )

                self.assertEqual(
                    config.period_requests,
                    [],
                )

    def test_persist_highlight_defaults(self):
        config = FakeConfig()

        directory = persist_preview_preferences(
            config,
            {
                "output_dir": "/new",
                "global_multiplier": 2.5,
                "highlight_flags": {
                    0: False,
                    2: True,
                },
            },
            "/old",
        )

        self.assertEqual(directory, "/new")

        self.assertEqual(
            config.values["last_multiplier"],
            2.5,
        )

        self.assertTrue(
            config.values["highlight_enabled_default"]
        )

    def test_regeneration_keeps_original_indices(self):
        settings = build_quick_settings(
            FakeConfig(),
            [object()] * 5,
            "/output",
            DEFAULTS,
        )

        settings["selected_indices"] = [4, 1]

        regenerated = build_regeneration_settings(
            settings,
            {
                1: False,
                4: True,
            },
            "/output",
            DEFAULTS,
        )

        self.assertEqual(
            regenerated["selected_indices"],
            [4, 1],
        )

        self.assertEqual(
            regenerated["highlight_flags"],
            {
                1: False,
                4: True,
            },
        )


class ConfigTests(unittest.TestCase):
    def test_migrate_failure_rolls_back_memory(self):
        config = FakeConfig(
            {
                "quick_mode": True,
            }
        )

        previous = config.cfg

        candidate = {
            "app": {
                "quick_mode": False,
            }
        }

        config.fail_migrate = True

        with self.assertRaises(RuntimeError):
            apply_config_candidate(
                config,
                candidate,
            )

        self.assertIs(config.cfg, previous)

        self.assertNotIn(
            "migrated",
            candidate,
        )

    def test_save_failure_rolls_back_memory(self):
        config = FakeConfig()
        previous = config.cfg

        config.fail_save = True

        with self.assertRaises(OSError):
            apply_config_candidate(
                config,
                {
                    "app": {},
                },
            )

        self.assertIs(
            config.cfg,
            previous,
        )

    def test_save_false_rolls_back_memory(self):
        config = FakeConfig()
        previous = config.cfg

        config.save_returns_false = True

        with self.assertRaises(OSError):
            apply_config_candidate(
                config,
                {
                    "app": {},
                },
            )

        self.assertIs(
            config.cfg,
            previous,
        )

    def test_invalid_schema_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"

            path.write_text(
                '{"unknown": true}',
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                read_config_candidate(
                    path,
                    lambda data: "app" in data,
                )

    def test_export_preserves_chinese(self):
        config = FakeConfig()

        config.cfg = {
            "省份": "浙江",
        }

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"

            export_config(
                config,
                path,
            )

            text = path.read_text(
                encoding="utf-8"
            )

            self.assertIn("浙江", text)

            self.assertEqual(
                json.loads(text),
                config.cfg,
            )


class BatchPolicyTests(unittest.TestCase):
    def test_less_than_one_gb(self):
        plan = resolve_worker_plan(
            plot_workers=8,
            scan_workers=6,
            maximum_size=0,
            huge_file_size=100,
            available_bytes=1024 ** 3 - 1,
        )

        self.assertEqual(plan.plot_workers, 1)
        self.assertEqual(plan.scan_workers, 1)

    def test_exactly_one_gb(self):
        plan = resolve_worker_plan(
            plot_workers=8,
            scan_workers=6,
            maximum_size=0,
            huge_file_size=100,
            available_bytes=1024 ** 3,
        )

        self.assertEqual(plan.plot_workers, 4)
        self.assertEqual(plan.scan_workers, 3)

    def test_exactly_two_gb(self):
        plan = resolve_worker_plan(
            plot_workers=8,
            scan_workers=6,
            maximum_size=0,
            huge_file_size=100,
            available_bytes=2 * 1024 ** 3,
        )

        self.assertEqual(plan.plot_workers, 8)
        self.assertEqual(plan.scan_workers, 6)

    def test_no_psutil_huge_file(self):
        plan = resolve_worker_plan(
            plot_workers=8,
            scan_workers=6,
            maximum_size=101,
            huge_file_size=100,
            available_bytes=None,
        )

        self.assertEqual(plan.plot_workers, 8)
        self.assertEqual(plan.scan_workers, 1)

    def test_huge_file_exact_boundary(self):
        plan = resolve_worker_plan(
            plot_workers=8,
            scan_workers=6,
            maximum_size=100,
            huge_file_size=100,
            available_bytes=None,
        )

        self.assertEqual(plan.scan_workers, 6)

    def test_table_number_fallback(self):
        self.assertEqual(
            extract_table_number_fallback(
                "客户A_表号：123456_202601.xlsx"
            ),
            "123456",
        )

        self.assertEqual(
            extract_table_number_fallback(
                "客户B_202601.xlsx"
            ),
            "",
        )

    def test_mapping_timeout(self):
        self.assertEqual(
            mapping_timeout_seconds(FakeConfig()),
            60,
        )

        self.assertEqual(
            mapping_timeout_seconds(
                FakeConfig(
                    {
                        "mapping_timeout": "invalid",
                    }
                )
            ),
            60,
        )

        self.assertEqual(
            mapping_timeout_seconds(
                FakeConfig(
                    {
                        "mapping_timeout": 0,
                    }
                )
            ),
            60,
        )

        self.assertEqual(
            mapping_timeout_seconds(
                FakeConfig(
                    {
                        "mapping_timeout": 120,
                    }
                )
            ),
            120,
        )


class ReportTests(unittest.TestCase):
    def test_full_filename_matching(self):
        document = render_generation_report(
            output_dir="/output",
            paths=[
                "10_202601_负荷曲线.png",
            ],
            failed=[],
            summaries=[
                summary(
                    "1",
                    "202601",
                    "错误匹配.xlsx",
                ),
                summary(
                    "10",
                    "202601",
                    "正确匹配.xlsx",
                ),
            ],
            filename_template=(
                "{table_no}_{year_month}_负荷曲线"
            ),
            generate_filename=fake_filename,
            generated_at=datetime(
                2026,
                1,
                1,
                12,
                0,
                0,
            ),
        )

        self.assertIn(
            "正确匹配.xlsx",
            document,
        )

        self.assertNotIn(
            "错误匹配.xlsx",
            document,
        )

    def test_html_escape(self):
        document = render_generation_report(
            output_dir="/A&B",
            paths=[
                "A&B_202601_负荷曲线.png",
            ],
            failed=[
                "<script>alert(1)</script>",
            ],
            summaries=[
                summary(
                    "A&B",
                    "202601",
                    "A&B楼负荷.xlsx",
                ),
            ],
            filename_template=(
                "{table_no}_{year_month}_负荷曲线"
            ),
            generate_filename=fake_filename,
        )

        self.assertIn("A&amp;B", document)

        self.assertIn(
            "&lt;script&gt;",
            document,
        )

        self.assertNotIn(
            "<script>",
            document,
        )

    def test_report_write_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = generate_report(
                output_dir=tmp,
                paths=[
                    "1_202601_负荷曲线.png",
                ],
                failed=[],
                summaries=[
                    summary(
                        "1",
                        "202601",
                        "源文件.xlsx",
                    ),
                ],
                filename_template=(
                    "{table_no}_{year_month}_负荷曲线"
                ),
                generate_filename=fake_filename,
            )

            self.assertIsNotNone(result)

            self.assertTrue(
                Path(result).is_file()
            )

    def test_report_failure_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing"

            with self.assertLogs(
                "pro.pipeline.generation_report",
                level="ERROR",
            ):
                result = generate_report(
                    output_dir=str(missing),
                    paths=[],
                    failed=[],
                    summaries=[],
                    filename_template="",
                    generate_filename=fake_filename,
                )

            self.assertIsNone(result)

            message = completion_text(
                str(missing),
                2,
                result,
            )

            self.assertNotIn("None", message)

            self.assertIn(
                "报告生成失败",
                message,
            )


class MainSupportTests(unittest.TestCase):
    def test_invalid_output_fallback(self):
        config = FakeConfig(
            {
                "last_output_dir": "",
            }
        )

        with patch(
            "pro.main_support.os.path.expanduser",
            return_value="/home/test",
        ):
            directory = initial_output_dir(
                config
            )

        self.assertEqual(
            directory,
            os.path.join(
                "/home/test",
                "Desktop",
                "负荷曲线输出",
            ),
        )

    def test_existing_output_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = FakeConfig(
                {
                    "last_output_dir": tmp,
                }
            )

            self.assertEqual(
                initial_output_dir(config),
                tmp,
            )

    def test_cleanup_only_first_level_tmp(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)

            temporary = directory / "unfinished.tmp"
            finished = directory / "finished.png"
            nested = directory / "nested"

            nested.mkdir()

            temporary.write_text(
                "temporary",
                encoding="utf-8",
            )

            finished.write_text(
                "finished",
                encoding="utf-8",
            )

            nested_temp = nested / "other.tmp"

            nested_temp.write_text(
                "nested",
                encoding="utf-8",
            )

            removed = cleanup_temp_files(
                directory
            )

            self.assertEqual(removed, 1)

            self.assertFalse(
                temporary.exists()
            )

            self.assertTrue(
                finished.exists()
            )

            self.assertTrue(
                nested_temp.exists()
            )

    def test_log_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            logs = Path(tmp) / "logs"

            logs.mkdir()

            for index in range(13):
                path = logs / f"log_{index:03d}.txt"

                path.write_text(
                    "test",
                    encoding="utf-8",
                )

            unrelated = logs / "other.txt"

            unrelated.write_text(
                "other",
                encoding="utf-8",
            )

            removed = cleanup_old_logs(
                tmp
            )

            self.assertEqual(removed, 3)

            self.assertEqual(
                len(list(logs.glob("log_*.txt"))),
                10,
            )

            self.assertTrue(
                unrelated.exists()
            )


if __name__ == "__main__":
    unittest.main()
