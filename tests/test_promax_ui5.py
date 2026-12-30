
from __future__ import annotations

import ast
import os
import unittest

from copy import deepcopy
from enum import StrEnum
from pathlib import Path

from pro_max.model.strategy import (
    GroupDraft,
    StrategyError,
    StrategyRules,
    StrategyService,
    builtin_groups,
    overnight_indices,
)

from pro_max.model.strategy_binding import StrategyBinding


class PT(StrEnum):
    CHARGE = "charge"
    DISCHARGE = "discharge"
    CHARGE_LABEL = "充电"
    DISCHARGE_LABEL = "放电"


def fake_parse_time(text):
    text = str(text).strip()

    if ":" in text:
        hour, minute = text.split(":")
        return int(hour) + int(minute) / 60

    if " " in text:
        hour, minute = text.split()
        return int(hour) + int(minute) / 60

    if text.isdigit() and len(text) in (3, 4):
        return int(text[:-2]) + int(text[-2:]) / 60

    return float(text)


def fake_fmt_hour(value):
    minutes = round(value * 60)

    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def fake_valid_periods(periods):
    """仅用于本测试的替身，不是 Ultra 业务校验器。"""

    intervals = []

    for period in periods:
        start = period["start"]
        end = period["end"]

        if not (0 <= start <= 24 and 0 <= end <= 24):
            return False, "时间越界", []

        if start == end:
            return False, "起止时间不能相同", []

        if end < start:
            intervals.extend([
                (start, 24),
                (0, end),
            ])
        else:
            intervals.append((start, end))

    intervals.sort()

    for index in range(1, len(intervals)):
        previous = intervals[index - 1]
        current = intervals[index]

        if current[0] < previous[1]:
            return False, "时段重叠", []

    return True, "", intervals


def period(start, end, typ=PT.CHARGE):
    return {
        "start": start,
        "end": end,
        "type": typ,
    }


def group(
    name="全年",
    months=None,
    periods=None,
):
    return {
        "name": name,
        "months": (
            list(months)
            if months is not None
            else [1, 2]
        ),
        "periods": (
            deepcopy(periods)
            if periods is not None
            else [period(8, 11)]
        ),
    }


class FakeConfig:
    def __init__(self):
        self.data = {
            "浙江": [
                group("冬季", [1, 2]),
                group(
                    "夏季",
                    [7, 8],
                    [period(14, 16, PT.DISCHARGE)],
                ),
            ]
        }

        self.saved = {}
        self.geometry = {}

        # ui.window_state.get/set_window_geometry 直接读写 cfg.cfg 字典（真 Config 同款接口）
        import threading

        self.cfg = {"window_geometry": {}}
        self._lock = threading.RLock()

        self.deny_save = False

    def save(self):
        return not self.deny_save

    def provinces(self):
        return list(self.data)

    def get_province_groups(self, name):
        # 故意返回真实引用，检测模型是否污染原数据。
        return self.data.get(name, [])

    def add_province(self, name):
        if name in self.data:
            return False

        self.data[name] = []
        return True

    def delete_province(self, name):
        if name not in self.data:
            return False

        del self.data[name]
        return True

    def rename_province(self, old, new):
        if old not in self.data:
            return False, "省份不存在"

        if new in self.data:
            return False, "省份已存在"

        self.data[new] = self.data.pop(old)
        return True, ""

    def add_group(self, province, name, months, periods):
        if self.deny_save:
            return False

        groups = self.data[province]

        if any(item["name"] == name for item in groups):
            return False

        if any(
            set(item["months"]) & set(months)
            for item in groups
        ):
            return False

        groups.append(group(name, months, periods))
        return True

    def update_group(
        self,
        province,
        old_name,
        name,
        months,
        periods,
    ):
        if self.deny_save:
            return False

        groups = self.data[province]

        if any(
            item["name"] != old_name
            and (
                item["name"] == name
                or set(item["months"]) & set(months)
            )
            for item in groups
        ):
            return False

        for index, item in enumerate(groups):
            if item["name"] == old_name:
                groups[index] = group(
                    name,
                    months,
                    periods,
                )
                return True

        return False

    def delete_group(self, province, name):
        items = self.data[province]

        for index, item in enumerate(items):
            if item["name"] == name:
                del items[index]
                return True

        return False

    def get_strat(self, province):
        return self.data.get(province)

    def save_strat(self, name, strategies):
        self.saved[name] = deepcopy(strategies)
        return True

    def get_window_geometry(self, name):
        return self.geometry.get(name)

    def set_window_geometry(self, name, value):
        self.geometry[name] = value


def make_rules(tariff_db=None):
    return StrategyRules(
        parse_time=fake_parse_time,
        fmt_hour=fake_fmt_hour,
        valid_periods=fake_valid_periods,
        period_type=PT,
        tariff_db=tariff_db or {},
    )


class TestStrategyModel(unittest.TestCase):
    def setUp(self):
        self.cfg = FakeConfig()
        self.rules = make_rules()

        self.service = StrategyService(
            self.cfg,
            self.rules,
        )

    def test_pure_model_has_no_pyside_or_pro_import(self):
        base = Path(__file__).resolve().parents[1]

        for filename in (
            "strategy.py",
            "strategy_binding.py",
        ):
            path = base / "pro_max" / "model" / filename

            tree = ast.parse(
                path.read_text(encoding="utf-8")
            )

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    modules = [
                        alias.name for alias in node.names
                    ]

                elif isinstance(node, ast.ImportFrom):
                    modules = [node.module or ""]

                else:
                    continue

                for name in modules:
                    self.assertFalse(
                        name == "PySide6"
                        or name.startswith("PySide6.")
                        or name == "pro"
                        or name.startswith("pro."),
                        name,
                    )

    def test_default_period_form(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
        )

        form = draft.period_form()

        self.assertEqual(form["start"], "08:00")
        self.assertEqual(form["end"], "11:00")
        self.assertEqual(form["typeIndex"], 0)

        self.assertEqual(
            form["labels"],
            ["充电", "放电"],
        )

    def test_existing_discharge_form_backfills_discharge(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
            self.cfg.data["浙江"][1],
        )

        form = draft.period_form(0)

        # 编辑已有放电时段时，下拉必须回填放电，不得在保存时翻成充电。
        self.assertEqual(form["typeIndex"], 1)

        # 列表仍必须正确识别原始放电时段。
        self.assertFalse(
            draft.view()["periods"][0]["charge"]
        )

    def test_flexible_time_delegation(self):
        for text in (
            "08:30",
            "8.5",
            "8 30",
            "830",
        ):
            with self.subTest(text=text):
                result = self.rules.parse_period(
                    text,
                    "11:00",
                    0,
                )

                self.assertEqual(result["start"], 8.5)
                self.assertEqual(result["end"], 11)
                self.assertEqual(result["type"], PT.CHARGE)

    def test_period_boundary_inclusive(self):
        result = self.rules.parse_period(
            "0",
            "24",
            1,
        )

        self.assertEqual(result["start"], 0)
        self.assertEqual(result["end"], 24)
        self.assertEqual(result["type"], PT.DISCHARGE)

    def test_period_invalid_time(self):
        for text in ("-1", "24.5", "abc", "nan"):
            with self.subTest(text=text):
                with self.assertRaises(StrategyError):
                    self.rules.parse_period(
                        text,
                        "11",
                        0,
                    )

    def test_period_editor_does_not_reject_overnight(self):
        result = self.rules.parse_period(
            "23",
            "7",
            0,
        )

        self.assertEqual(result["start"], 23)
        self.assertEqual(result["end"], 7)

    def test_equal_time_deferred_to_period_validator(self):
        result = self.rules.parse_period(
            "8",
            "8",
            0,
        )

        self.assertEqual(result["start"], result["end"])

        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
        )

        with self.assertRaises(StrategyError):
            draft.put_period(-1, "8", "8", 0)

    def test_overnight_adjacent_segments(self):
        items = [
            period(23, 24),
            period(0, 7),
            period(8, 11, PT.DISCHARGE),
        ]

        self.assertEqual(
            overnight_indices(items),
            {0, 1},
        )

    def test_direct_overnight_not_marked_as_split_pair(self):
        self.assertEqual(
            overnight_indices([period(23, 7)]),
            set(),
        )

    def test_different_types_are_not_overnight_pair(self):
        items = [
            period(23, 24),
            period(0, 7, PT.DISCHARGE),
        ]

        self.assertEqual(
            overnight_indices(items),
            set(),
        )

    def test_month_conflict_excludes_original_group(self):
        self.service.begin_group("浙江", "冬季")

        draft = self.service.require_draft()

        self.assertEqual(
            draft.month_conflicts(),
            ([], []),
        )

        draft.set_month(7, True)

        self.assertEqual(
            draft.month_conflicts(),
            ([7], ["夏季"]),
        )

        self.assertIn("夏季", draft.conflict_text())

    def test_month_conflict_blocks_save(self):
        self.service.begin_group("浙江", "冬季")

        draft = self.service.require_draft()

        draft.set_month(7, True)

        original = deepcopy(self.cfg.data)

        with self.assertRaises(StrategyError) as cm:
            self.service.save_group("冬季")

        self.assertEqual(cm.exception.title, "月份重叠")

        self.assertIsNotNone(self.service.draft)
        self.assertEqual(self.cfg.data, original)

    def test_single_month_does_not_push_history(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
        )

        draft.set_month(3, True)

        self.assertEqual(draft.months, {3})
        self.assertFalse(draft.can_undo)

    def test_all_months_history(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
        )

        draft.set_month(3, True)
        draft.set_all_months(True)

        self.assertEqual(
            draft.months,
            set(range(1, 13)),
        )

        draft.undo()
        self.assertEqual(draft.months, {3})

        draft.redo()

        self.assertEqual(
            draft.months,
            set(range(1, 13)),
        )

    def test_add_period_undo_redo(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
        )

        draft.put_period(-1, "8", "11", 0)

        self.assertEqual(len(draft.periods), 1)
        self.assertTrue(draft.can_undo)

        draft.undo()

        self.assertEqual(draft.periods, [])
        self.assertTrue(draft.can_redo)

        draft.redo()

        self.assertEqual(
            draft.periods,
            [period(8, 11)],
        )

    def test_invalid_add_does_not_mutate_or_push_history(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
        )

        draft.put_period(-1, "8", "11", 0)

        before = deepcopy(draft.periods)
        history_size = len(draft._undo_stack)

        with self.assertRaises(StrategyError):
            draft.put_period(-1, "10", "12", 1)

        self.assertEqual(draft.periods, before)

        self.assertEqual(
            len(draft._undo_stack),
            history_size,
        )

    def test_failed_edit_keeps_original(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
            group(
                periods=[
                    period(8, 11),
                    period(14, 16),
                ]
            ),
        )

        before = deepcopy(draft.periods)

        with self.assertRaises(StrategyError):
            draft.put_period(1, "10", "15", 1)

        self.assertEqual(draft.periods, before)

    def test_history_max_30(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
        )

        for index in range(45):
            draft.set_all_months(index % 2 == 0)

        self.assertEqual(
            len(draft._undo_stack),
            30,
        )

        for _ in range(30):
            draft.undo()

        self.assertFalse(draft.can_undo)

    def test_new_mutation_clears_redo(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
        )

        draft.apply_preset("classic")
        draft.undo()

        self.assertTrue(draft.can_redo)

        draft.apply_preset("summer")

        self.assertFalse(draft.can_redo)

    def test_batch_type_does_not_pollute_config(self):
        original = deepcopy(self.cfg.data)

        self.service.begin_group("浙江", "冬季")

        draft = self.service.require_draft()

        draft.change_type([0], 1)

        self.assertEqual(
            draft.periods[0]["type"],
            PT.DISCHARGE,
        )

        self.assertEqual(self.cfg.data, original)

        self.service.cancel_group()

        self.assertEqual(self.cfg.data, original)

    def test_batch_type_undo_redo_deep_copy(self):
        self.service.begin_group("浙江", "冬季")

        draft = self.service.require_draft()

        draft.change_type([0], 1)
        draft.undo()

        self.assertEqual(
            draft.periods[0]["type"],
            PT.CHARGE,
        )

        draft.redo()

        self.assertEqual(
            draft.periods[0]["type"],
            PT.DISCHARGE,
        )

    def test_move_uses_indices_not_display_text(self):
        # 故意构造相同时间、不同类型的旧数据，
        # 验证排序不会通过时间字符串寻找对象。
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
            group(
                periods=[
                    period(8, 11, PT.CHARGE),
                    period(8, 11, PT.DISCHARGE),
                    period(14, 16, PT.CHARGE),
                ]
            ),
        )

        selected = draft.move_periods([1], 0)

        self.assertEqual(selected, [0])

        self.assertEqual(
            draft.periods[0]["type"],
            PT.DISCHARGE,
        )

        self.assertEqual(
            draft.periods[1]["type"],
            PT.CHARGE,
        )

        draft.undo()

        self.assertEqual(
            draft.periods[0]["type"],
            PT.CHARGE,
        )

    def test_move_multiple_rows(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
            group(
                periods=[
                    period(0, 1),
                    period(2, 3),
                    period(4, 5),
                    period(6, 7),
                ]
            ),
        )

        selection = draft.move_periods([0, 2], 4)

        self.assertEqual(selection, [2, 3])

        self.assertEqual(
            [item["start"] for item in draft.periods],
            [2, 6, 0, 4],
        )

    def test_delete_multiple_periods(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
        )

        draft.apply_preset("summer")
        draft.delete_periods([0, 2])

        self.assertEqual(
            [item["start"] for item in draft.periods],
            [14, 22],
        )

        draft.undo()

        self.assertEqual(len(draft.periods), 4)

    def test_classic_preset_exact(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
        )

        draft.apply_preset("classic")

        self.assertEqual(
            draft.periods,
            [
                period(8, 11, PT.DISCHARGE),
                period(18, 21, PT.DISCHARGE),
                period(23, 7, PT.CHARGE),
            ],
        )

    def test_summer_preset_exact(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
        )

        draft.apply_preset("summer")

        self.assertEqual(
            draft.periods,
            [
                period(10, 12, PT.DISCHARGE),
                period(14, 16, PT.DISCHARGE),
                period(19, 22, PT.DISCHARGE),
                period(22, 6, PT.CHARGE),
            ],
        )

    def test_save_required_fields(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
        )

        with self.assertRaisesRegex(
            StrategyError,
            "请输入策略组名称",
        ):
            draft.save("  ")

        with self.assertRaisesRegex(
            StrategyError,
            "至少选择一个",
        ):
            draft.save("新组")

        draft.set_month(3, True)

        with self.assertRaisesRegex(
            StrategyError,
            "至少添加一个",
        ):
            draft.save("新组")

    def test_save_without_callback_returns_result(self):
        draft = GroupDraft(
            self.cfg,
            self.rules,
            "浙江",
        )

        draft.set_month(3, True)
        draft.put_period(-1, "8", "11", 0)

        result = draft.save("  春季  ")

        self.assertEqual(result["name"], "春季")
        self.assertEqual(result["months"], [3])
        self.assertEqual(result["periods"], [period(8, 11)])

        self.assertEqual(draft.result, result)

    def test_failed_callback_keeps_draft_open(self):
        self.cfg.deny_save = True

        self.service.begin_group("浙江", "冬季")

        draft = self.service.require_draft()

        draft.change_type([0], 1)

        with self.assertRaises(StrategyError) as cm:
            self.service.save_group("冬季新版")

        self.assertEqual(cm.exception.title, "保存失败")

        self.assertIs(self.service.draft, draft)

        self.assertEqual(
            draft.periods[0]["type"],
            PT.DISCHARGE,
        )

        self.cfg.deny_save = False

        result = self.service.save_group("冬季新版")

        self.assertEqual(result["name"], "冬季新版")
        self.assertIsNone(self.service.draft)

        saved = self.cfg.data["浙江"][0]

        self.assertEqual(saved["name"], "冬季新版")

        self.assertEqual(
            saved["periods"][0]["type"],
            PT.DISCHARGE,
        )

    def test_duplicate_name_rejected_by_callback(self):
        self.service.begin_group("浙江")

        draft = self.service.require_draft()

        draft.set_month(4, True)
        draft.put_period(-1, "8", "11", 0)

        with self.assertRaises(StrategyError):
            self.service.save_group("冬季")

        self.assertIsNotNone(self.service.draft)

    def test_province_cover(self):
        view = self.service.province_view("浙江")

        self.assertEqual(
            view["covered"],
            [1, 2, 7, 8],
        )

        self.assertEqual(
            view["groups"][0]["periodCount"],
            1,
        )

    def test_province_crud(self):
        self.service.add_province("  江苏  ")

        self.assertIn("江苏", self.cfg.provinces())

        with self.assertRaises(StrategyError):
            self.service.add_province("江苏")

        self.service.rename_province(
            "江苏",
            "江苏省",
        )

        self.assertIn("江苏省", self.cfg.provinces())

        self.service.delete_province("江苏省")

        self.assertNotIn(
            "江苏省",
            self.cfg.provinces(),
        )

    def test_builtin_single_season(self):
        groups = builtin_groups(
            "江苏",
            {
                "periods": [
                    (0, 6, "deep_valley"),
                    (6, 9, "valley"),
                    (9, 12, "peak"),
                    (12, 16, "flat"),
                ],
            },
            PT,
        )

        self.assertEqual(len(groups), 1)

        self.assertEqual(
            groups[0]["name"],
            "江苏全年",
        )

        self.assertEqual(
            groups[0]["months"],
            list(range(1, 13)),
        )

        self.assertEqual(
            [
                p["type"]
                for p in groups[0]["periods"]
            ],
            [
                PT.CHARGE,
                PT.CHARGE,
                PT.DISCHARGE,
                PT.DISCHARGE,
            ],
        )

    def test_builtin_multi_season(self):
        groups = builtin_groups(
            "江苏",
            {
                "periods": [
                    (
                        (1, 7, 8, 12),
                        [(0, 7, "valley")],
                    ),
                    (
                        (2, 3, 4, 5, 6, 9, 10, 11),
                        [(8, 11, "peak")],
                    ),
                ]
            },
            PT,
        )

        self.assertEqual(
            [item["name"] for item in groups],
            ["江苏夏冬", "江苏春秋"],
        )

    def test_import_never_overwrites_existing(self):
        db = {
            "浙江": {
                "periods": [
                    (0, 24, "peak"),
                ]
            },
            "江苏": {
                "periods": [
                    (0, 7, "valley"),
                    (8, 11, "peak"),
                ]
            },
        }

        original = deepcopy(self.cfg.data["浙江"])

        service = StrategyService(
            self.cfg,
            make_rules(db),
        )

        first = service.import_builtin()

        self.assertEqual(first["imported"], 1)
        self.assertEqual(first["skipped"], 1)

        self.assertEqual(
            self.cfg.data["浙江"],
            original,
        )

        second = service.import_builtin()

        self.assertEqual(second["imported"], 0)
        self.assertEqual(second["skipped"], 2)

        self.assertEqual(
            self.cfg.data["浙江"],
            original,
        )

    def test_export_strategy(self):
        name = self.service.export_strategy(
            "浙江",
            "浙江_导出",
        )

        self.assertEqual(name, "浙江_导出")

        self.assertEqual(
            self.cfg.saved[name],
            self.cfg.data["浙江"],
        )

    def test_select_no_province_is_allowed(self):
        result = self.service.execute(
            "selectProvince",
            {"province": ""},
        )

        self.assertEqual(result, "")

    def test_select_missing_province_is_rejected(self):
        with self.assertRaises(StrategyError):
            self.service.execute(
                "selectProvince",
                {"province": "不存在"},
            )

    def test_execute_draft_protocol(self):
        state = self.service.execute(
            "beginGroup",
            {
                "province": "浙江",
                "group": "",
            },
        )

        self.assertEqual(state["periods"], [])

        state = self.service.execute(
            "setMonth",
            {
                "month": 4,
                "checked": True,
            },
        )

        self.assertEqual(state["months"], [4])

        state = self.service.execute(
            "putPeriod",
            {
                "index": -1,
                "start": "8",
                "end": "11",
                "typeIndex": 0,
            },
        )

        self.assertEqual(
            state["periods"][0]["start"],
            "08:00",
        )

        self.assertTrue(state["canUndo"])

        result = self.service.execute(
            "saveGroup",
            {"name": "四月"},
        )

        self.assertEqual(result["name"], "四月")


class TestStrategyBinding(unittest.TestCase):
    def setUp(self):
        self.current = "浙江"

        self.names = ["浙江", "江苏"]

        self.calls = []

        def set_province(value):
            self.current = value
            self.calls.append(("set", value))

        self.binding = StrategyBinding(
            get_province=lambda: self.current,

            set_province=set_province,

            list_provinces=lambda: self.names,

            refresh_provinces=lambda:
                self.calls.append(("list",)),

            invalidate_strategy=lambda:
                self.calls.append(("invalidate",)),

            refresh_preview=lambda:
                self.calls.append(("refresh",)),

            missing_province=lambda: "无",
        )

    def test_selected_province_reaches_professional(self):
        self.binding.select_province("江苏")

        self.assertEqual(
            self.binding.professional_province(),
            "江苏",
        )

        self.assertEqual(
            self.calls,
            [
                ("set", "江苏"),
                ("invalidate",),
                ("refresh",),
            ],
        )

    def test_same_province_strategy_changed(self):
        self.binding.strategy_saved("浙江")

        self.assertEqual(
            self.calls,
            [
                ("invalidate",),
                ("refresh",),
            ],
        )

    def test_other_province_strategy_changed(self):
        self.binding.strategy_saved("江苏")

        self.assertEqual(self.calls, [])

    def test_list_refresh_does_not_change_selection(self):
        self.binding.configuration_changed()

        self.assertEqual(self.current, "浙江")

        self.assertEqual(
            self.calls,
            [("list",)],
        )

    def test_rename_current_province(self):
        self.binding.province_renamed(
            "浙江",
            "浙江省",
        )

        self.assertEqual(self.current, "浙江省")

        self.assertIn(
            ("refresh",),
            self.calls,
        )

    def test_delete_current_province_uses_host_fallback(self):
        self.binding.province_deleted("浙江")

        self.assertEqual(self.current, "无")

        self.assertIn(
            ("refresh",),
            self.calls,
        )


class TestOptionalStrategyQml(unittest.TestCase):
    """需要现有 Pro Max PySide6 环境的烟雾测试。"""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault(
            "QT_QPA_PLATFORM",
            "offscreen",
        )

        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QGuiApplication
            from PySide6.QtQml import (
                QQmlComponent,
                QQmlEngine,
            )

            from pro_max.bridge.strategy_bridge import (
                StrategyBridge,
            )

        except ImportError as exc:
            raise unittest.SkipTest(
                f"缺少可选的 Qt 测试环境: {exc}"
            ) from exc

        cls.QUrl = QUrl
        cls.QQmlComponent = QQmlComponent
        cls.QQmlEngine = QQmlEngine

        cls.app = (
            QGuiApplication.instance()
            or QGuiApplication([])
        )

        cls.StrategyBridge = StrategyBridge

    def setUp(self):
        self.cfg = FakeConfig()

        self.engine = self.QQmlEngine()

        self.bridge = self.StrategyBridge(
            self.cfg,
            make_rules(),
            self.engine,
        )

    def test_bridge_error_envelope(self):
        result = self.bridge.call(
            "beginGroup",
            {
                "province": "不存在",
                "group": "",
            },
        )

        self.assertFalse(result["ok"])
        self.assertTrue(result["title"])
        self.assertTrue(result["message"])

    def test_bridge_geometry_roundtrip(self):
        key = "PeriodEditDialog"

        self.bridge.saveGeometry(
            key,
            100,
            120,
            500,
            360,
        )

        self.assertEqual(
            self.bridge.loadGeometry(key),
            {
                "x": 100,
                "y": 120,
                "width": 500,
                "height": 360,
            },
        )

    def test_manager_component_creation(self):
        path = (
            Path(__file__).resolve().parents[1]
            / "pro_max"
            / "qml"
            / "strategy"
            / "StrategyManager.qml"
        )

        component = self.QQmlComponent(
            self.engine,
            self.QUrl.fromLocalFile(str(path)),
        )

        def errors():
            return "\n".join(
                error.toString()
                for error in component.errors()
            )

        self.assertFalse(
            component.isError(),
            errors(),
        )

        skin = {
            "bg": "#f5f7fa",
            "bg2": "#ffffff",
            "bg3": "#eef2f7",
            "text": "#243447",
            "text2": "#65758a",
            "textOnAccent": "#ffffff",
            "accent": "#2366d1",
            "danger": "#bf3545",
            "success": "#23835e",
            "warning": "#9a6818",
            "line": "#d7dfeb",
            "fsSm": 12,
            "fsMd": 14,
            "fsLg": 17,
            "radSm": 5,
            "radMd": 8,
        }

        window = component.createWithInitialProperties({
            "api": self.bridge,
            "skin": skin,
        })

        self.assertIsNotNone(
            window,
            errors(),
        )

        if window is not None:
            # 2026-12-27 Fluent 重构（C15）：左导航 240 + 右策略详情 两欄布局 → 最小宽高改为 800×540
            self.assertEqual(
                window.property("minimumWidth"),
                800,
            )

            self.assertEqual(
                window.property("minimumHeight"),
                540,
            )

            window.deleteLater()

        self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
