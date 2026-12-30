from __future__ import annotations

import ast
import importlib.util
import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from pro_max.model import ui_logic as ui


ROOT = Path(__file__).resolve().parents[1]


class WorkbenchLogicTests(unittest.TestCase):
    def test_pure_logic_has_no_qt_import(self):
        source = (ROOT / "pro_max" / "model" / "ui_logic.py").read_text(
            encoding="utf-8"
        )
        tree = ast.parse(source)

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue

            for name in names:
                self.assertFalse(name.startswith("PySide6"))
                self.assertNotEqual(name.split(".")[0], "pro")

    def test_supported_extensions_and_recursive_scan(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            nested = folder / "nested"
            nested.mkdir()

            (folder / "a.csv").write_text("a,b", encoding="utf-8")
            (nested / "b.XLSX").write_bytes(b"x")
            (nested / "c.xls").write_bytes(b"x")
            (nested / "ignored.txt").write_text("x", encoding="utf-8")
            (nested / "~$lock.xlsx").write_bytes(b"x")

            result = ui.scan_paths([str(folder)])

            self.assertEqual(result["total"], 3)
            self.assertEqual(len(result["rows"]), 3)
            self.assertFalse(result["overflow"])

    def test_duplicate_within_same_drop(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "a.csv"
            p.write_text("a,b", encoding="utf-8")

            result = ui.scan_paths([str(p), str(p)])
            self.assertEqual(len(result["rows"]), 1)
            self.assertEqual(result["duplicates"], 1)

    def test_duplicate_against_existing_list(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "a.csv"
            p.write_text("a,b", encoding="utf-8")

            result = ui.scan_paths([str(p)], existing=[str(p)])
            self.assertEqual(result["rows"], [])
            self.assertEqual(result["duplicates"], 1)

    def test_same_basename_different_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = []

            for name in ("first", "second"):
                folder = root / name
                folder.mkdir()
                p = folder / "a.csv"
                p.write_text("x", encoding="utf-8")
                paths.append(str(p))

            result = ui.scan_paths(paths)
            self.assertEqual(len(result["rows"]), 2)

    def test_limit_exactly_200(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)

            for i in range(200):
                (folder / f"{i:03d}.csv").write_text(
                    "x", encoding="utf-8",
                )

            result = ui.scan_paths([str(folder)])
            self.assertFalse(result["overflow"])
            self.assertEqual(len(result["rows"]), 200)

    def test_limit_over_200(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)

            for i in range(201):
                (folder / f"{i:03d}.csv").write_text(
                    "x", encoding="utf-8",
                )

            result = ui.scan_paths([str(folder)])
            self.assertEqual(result["total"], 201)
            self.assertTrue(result["overflow"])
            self.assertEqual(len(result["rows"]), 200)

    def test_huge_threshold_is_strictly_greater(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)

            a = folder / "a.csv"
            b = folder / "b.csv"
            a.write_bytes(b"x" * 10)
            b.write_bytes(b"x" * 11)

            result = ui.scan_paths(
                [str(folder)], huge_bytes=10,
            )
            self.assertEqual(result["huge"], [str(b)])

    def test_memory_warning_boundary(self):
        self.assertFalse(ui.memory_estimate(20, 100)["warn"])
        self.assertTrue(ui.memory_estimate(21, 100)["warn"])

    def test_price_freshness(self):
        stamp = datetime(2026, 7, 1)

        self.assertEqual(
            ui.price_age_months("2026-01", stamp), 6,
        )
        self.assertEqual(
            ui.price_age_months("2025-12", stamp), 7,
        )
        self.assertEqual(
            ui.price_age_months("bad", stamp), -1,
        )

    def test_recent_files_limit_and_order(self):
        values = [f"/test/{i}.csv" for i in range(12)]
        result = ui.update_recent([], values)

        self.assertEqual(len(result), 10)
        self.assertEqual(result[0], "/test/11.csv")

        result = ui.update_recent(result, ["/test/7.csv"])
        self.assertEqual(result[0], "/test/7.csv")
        self.assertEqual(result.count("/test/7.csv"), 1)

    def test_default_quick_mode(self):
        cfg = ui.defaults()
        result = ui.default_preview_settings(3, "/out", cfg)

        self.assertEqual(result["selected_indices"], [0, 1, 2])
        self.assertTrue(result["show_daily"])
        self.assertTrue(result["show_avg"])
        self.assertFalse(result["show_max_demand"])
        self.assertEqual(result["highlight_mode"], "none")
        self.assertEqual(result["global_multiplier"], 1.0)
        self.assertEqual(
            result["highlight_flags"], {0: True, 1: True, 2: True},
        )

    def test_ui_theme_and_chart_theme_independent(self):
        cfg = ui.defaults()

        cfg["dark_theme"] = True
        cfg["chart_dark_theme"] = False

        result = ui.default_preview_settings(1, "/out", cfg)
        self.assertFalse(result["dark_theme"])

        cfg["dark_theme"] = False
        cfg["chart_dark_theme"] = True

        result = ui.default_preview_settings(1, "/out", cfg)
        self.assertTrue(result["dark_theme"])

    def test_invalid_multiplier(self):
        for value in (
            None, -1, 0, float("nan"), float("inf"), "bad",
        ):
            with self.subTest(value=value):
                self.assertEqual(ui.positive_float(value), 1.0)

    def test_settings_boundaries(self):
        for workers in (1, 32):
            self.assertEqual(
                ui.validated_settings(
                    {"scan_workers": workers}
                )["scan_workers"],
                workers,
            )

        for workers in (0, 33):
            with self.assertRaises(ValueError):
                ui.validated_settings({"scan_workers": workers})

        for processes in (0, 9):
            with self.assertRaises(ValueError):
                ui.validated_settings({"plot_processes": processes})

    def test_invalid_configuration_types(self):
        with self.assertRaises(ValueError):
            ui.validated_settings({"quick_mode": "yes"})

        with self.assertRaises(ValueError):
            ui.validated_settings({"scan_workers": True})

        with self.assertRaises(ValueError):
            ui.validated_settings({"last_multiplier": float("nan")})

    def test_log_buffer_keeps_errors_after_burst(self):
        buffer = ui.LogBuffer()

        for i in range(100):
            buffer.append(f"info {i}", "info")

        buffer.append("important", "error")

        while buffer.pending:
            buffer.flush(50)

        errors = buffer.history("error")

        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["message"], "important")

    def test_log_history_is_bounded(self):
        buffer = ui.LogBuffer()

        for i in range(2200):
            buffer.append(str(i))

        while buffer.pending:
            buffer.flush()

        self.assertEqual(len(buffer.history()), 2000)

    def test_log_queue_is_bounded(self):
        buffer = ui.LogBuffer()

        for i in range(6200):
            buffer.append(str(i))

        self.assertLessEqual(buffer.pending, 5000)
        self.assertGreater(buffer.dropped, 0)

    def test_log_idle_interval(self):
        buffer = ui.LogBuffer()
        for _ in range(6):
            buffer.flush()

        self.assertEqual(buffer.interval, 500)

        buffer.append("wake")
        buffer.flush()

        self.assertEqual(buffer.interval, 100)

    def test_atomic_json_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"

            data = {"province": "江苏", "multiplier": 1.2}
            ui.write_json(path, data)

            self.assertEqual(ui.read_json(path), data)
            self.assertEqual(
                list(Path(directory).glob(".loomgrid-*.tmp")), [],
            )

    def test_session_restore_ignores_missing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "exists.csv"
            p.write_text("x", encoding="utf-8")

            state = {
                "files": [
                    str(p),
                    str(p),
                    str(Path(directory) / "missing.csv"),
                ]
            }

            self.assertEqual(ui.restorable_files(state), [str(p)])

    def test_workbench_project_round_trip(self):
        doc = ui.project_document(
            ["/input/a.csv"],
            "/output",
            ui.defaults(),
            {"/input/a.csv": {"date_col": "日期"}},
        )

        restored = ui.validate_project(
            json.loads(json.dumps(doc, ensure_ascii=False))
        )

        self.assertEqual(restored["files"], ["/input/a.csv"])
        self.assertEqual(
            restored["mappings"]["/input/a.csv"]["date_col"], "日期",
        )

    def test_unknown_project_is_rejected(self):
        with self.assertRaises(ValueError):
            ui.validate_project({"format": "unknown"})

    def test_html_escapes_user_text(self):
        with tempfile.TemporaryDirectory() as directory:
            result = {
                "output_dir": directory,
                "paths": ["normal.png"],
                "failed": ['<script>alert("x")</script>'],
            }

            reports = ui.write_generation_reports(
                result, ui.defaults(), ["source.csv"],
            )

            text = Path(reports["report"]).read_text(encoding="utf-8")

            self.assertNotIn("<script>", text)
            self.assertIn("&lt;script&gt;", text)
            self.assertTrue(Path(reports["meta"]).is_file())

    def test_no_old_package_imports(self):
        targets = [
            ROOT / "pro_max" / "model" / "ui_logic.py",
            ROOT / "pro_max" / "bridge" / "app.py",
        ]

        for path in targets:
            tree = ast.parse(path.read_text(encoding="utf-8"))

            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    self.assertNotEqual(
                        (node.module or "").split(".")[0], "pro",
                    )

                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotEqual(
                            alias.name.split(".")[0], "pro",
                        )


@unittest.skipUnless(
    importlib.util.find_spec("PySide6") is not None,
    "当前环境未安装 PySide6",
)
class WorkbenchQmlLoadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ.setdefault("QT_QUICK_BACKEND", "software")

        from PySide6.QtGui import QGuiApplication

        cls.qt_app = QGuiApplication.instance() or QGuiApplication([])

    def test_qml_components_compile(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtQml import QQmlComponent, QQmlEngine

        engine = QQmlEngine()
        directory = ROOT / "pro_max" / "qml"

        for name in (
            "FilePanel.qml",
            "MonitorPanel.qml",
            "WorkbenchDialogs.qml",
            "RunDialogs.qml",
            "Main.qml",
        ):
            with self.subTest(component=name):
                component = QQmlComponent(engine)
                component.loadUrl(
                    QUrl.fromLocalFile(str(directory / name))
                )

                while component.isLoading():
                    self.qt_app.processEvents()

                errors = "\n".join(
                    error.toString() for error in component.errors()
                )

                self.assertTrue(component.isReady(), errors)


if __name__ == "__main__":
    unittest.main()
