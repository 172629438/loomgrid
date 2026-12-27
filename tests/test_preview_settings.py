# -*- coding: utf-8 -*-
from __future__ import annotations

import ast
import copy
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pytest

from pro.model.preview_settings import (
    DEFAULT_TEMPLATE,
    DISPLAY_DEFAULTS,
    GroupSelection,
    PerGroupSettings,
    PreviewSession,
    capacity_input,
    date_panel_html,
    line_input,
    mult_input,
    periods_fingerprint,
    render_fingerprint,
    sanitize_template_settings,
)


@dataclass
class Summary:
    asset_value: str | None
    month_str: str

    date_count: int = 30
    time_points: int = 96

    min_val: float = -2.0
    max_val: float = 12.5

    sheet_name: str = "Sheet1"
    file_path: str = "/tmp/test.xlsx"

    mapping: dict = field(default_factory=dict)


class Config:
    def __init__(self):
        self.data = {}
        self.templates = {}
        self.period_calls = []

    def app_set(self, key, default):
        return self.data.get(key, default)

    def set_app(self, key, value):
        self.data[key] = value

    def provinces(self):
        return ["浙江", "江苏"]

    def get_periods_for_month(self, province, month):
        self.period_calls.append((province, month))

        return [{
            "start": "08:00",
            "end": "12:00",
            "type": f"{province}-{month}",
        }]

    def get_periods_for_all_months(self, province):
        return {
            month: self.get_periods_for_month(province, month)
            for month in range(1, 13)
        }

    def save_template(self, name, settings):
        self.templates[name] = copy.deepcopy(settings)

    def get_template(self, name):
        return self.templates.get(name)

    def get_template_names(self):
        return list(self.templates)


@pytest.fixture
def summaries():
    return [
        Summary("B", "2024-03"),
        Summary("A", "2024-02"),
        Summary("A", "2024-01"),
        Summary("B", "2024-01"),
        Summary(None, "2024-04"),
    ]


@pytest.fixture
def config():
    return Config()


@pytest.fixture
def session(summaries, config):
    return PreviewSession(
        summaries, config,
        output_dir="/tmp/out",
    )


def test_pure_model_has_no_qt_dependency():
    path = (
        Path(__file__).resolve().parents[1]
        / "pro" / "model" / "preview_settings.py"
    )

    tree = ast.parse(path.read_text(encoding="utf-8"))

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("PySide6")

        elif isinstance(node, ast.ImportFrom):
            assert not (node.module or "").startswith("PySide6")


def test_default_selected_all(summaries):
    selection = GroupSelection(summaries)
    assert selection.checked == {0, 1, 2, 3, 4}


def test_no_data_cannot_be_checked(summaries):
    selection = GroupSelection(summaries, {1, 4})

    assert selection.checked == {0, 2, 3}

    selection.set_group(1, True)
    assert 1 not in selection.checked

    selection.set_all(True)
    assert selection.checked == {0, 2, 3}


def test_parent_partial_state(summaries):
    selection = GroupSelection(summaries)

    selection.set_group(1, False)

    assert selection.parent_state([1, 2]) == 1

    selection.set_group(2, False)
    assert selection.parent_state([1, 2]) == 0

    selection.set_asset("A", True)
    assert selection.parent_state([1, 2]) == 2


def test_parent_all_no_data_legacy_edge(summaries):
    selection = GroupSelection(summaries, {1, 2})
    assert selection.parent_state([1, 2]) == 2


def test_filter_asset_and_month(summaries):
    selection = GroupSelection(summaries)

    selection.search = " a "

    rows = selection.rows()

    assert {
        r["groupIndex"]
        for r in rows if not r["parentRow"]
    } == {1, 2}

    selection.search = "2024-01"

    rows = selection.rows()

    assert {
        r["groupIndex"]
        for r in rows if not r["parentRow"]
    } == {2, 3}


def test_filter_does_not_change_selection(summaries):
    selection = GroupSelection(summaries)
    before = selection.checked.copy()

    selection.search = "不存在"

    assert selection.rows() == []
    assert selection.checked == before


def test_parent_operation_includes_hidden_children(summaries):
    selection = GroupSelection(summaries)

    selection.search = "2024-02"
    selection.set_asset("A", False)

    assert 1 not in selection.checked
    assert 2 not in selection.checked


def test_assets_additive(summaries):
    selection = GroupSelection(summaries, {2})

    selection.checked = {0}
    selection.select_assets(["A"])

    assert selection.checked == {0, 1}


def test_unnamed_asset_not_in_asset_dialog(summaries):
    selection = GroupSelection(summaries)
    assert selection.assets() == ["A", "B"]


def test_sort_preserves_original_indices(summaries):
    selection = GroupSelection(summaries)

    selection.sort_key = "按月份"

    groups = selection.groups()

    assert list(groups) == ["A", "B", "未命名"]
    assert groups["A"] == [2, 1]
    assert groups["B"] == [3, 0]


def test_expand_collapse_and_search(summaries):
    selection = GroupSelection(summaries)

    selection.toggle_expanded("A")

    assert not any(
        row["groupIndex"] == 1
        for row in selection.rows()
    )

    selection.search = "A"

    assert any(
        row["groupIndex"] == 1
        for row in selection.rows()
    )


def test_undo_selection_within_two_seconds(summaries):
    selection = GroupSelection(summaries)

    selection.checked = {1, 3}
    selection.set_all(False, now=100)

    assert selection.checked == set()
    assert selection.undo_check(now=101.999)
    assert selection.checked == {1, 3}
    assert not selection.undo_check(now=101.999)


def test_selection_undo_expires(summaries):
    selection = GroupSelection(summaries)

    selection.set_all(False, now=100)

    assert not selection.undo_check(now=102)
    assert selection.checked == set()


def test_latest_selection_snapshot_wins(summaries):
    selection = GroupSelection(summaries)

    selection.checked = {1}
    selection.set_all(False, now=10)
    selection.set_all(True, now=11.9)

    assert selection.undo_check(now=13)
    assert selection.checked == set()


def test_global_multiplier_fallback(summaries):
    model = PerGroupSettings(summaries, 2.5)

    assert model.effective_multiplier(1) == 2.5

    model.set_custom_multiplier(1, 7)

    assert model.effective_multiplier(1) == 7
    assert model.effective_multiplier(2) == 2.5


def test_multiplier_undo(summaries):
    model = PerGroupSettings(summaries, 2)

    model.set_custom_multiplier(0, 8)

    assert model.undo_last_mult(0)
    assert model.effective_multiplier(0) == 2
    assert not model.has_custom_mult(0)
    assert not model.undo_last_mult(0)


def test_multiplier_undo_only_last_change(summaries):
    model = PerGroupSettings(summaries, 1)

    model.set_custom_multiplier(0, 3)
    model.set_custom_multiplier(0, 7)

    assert model.undo_last_mult(0)
    assert model.effective_multiplier(0) == 3
    assert not model.undo_last_mult(0)


def test_global_multiplier_clears_custom(summaries):
    model = PerGroupSettings(summaries, 1)
    model.set_custom_multiplier(1, 3)

    model.apply_global_multiplier(5)

    assert model.global_multiplier == 5
    assert model.get_custom_multipliers() == {}

    assert model.undo_last_mult(1)
    assert model.effective_multiplier(1) == 3


def test_capacity_fallback(summaries):
    model = PerGroupSettings(summaries, 1)

    model.set_global_billing(
        "A", {"type": "capacity", "value": 90}
    )

    model.set_custom_billing(
        1, {"type": "capacity", "value": 120}
    )

    assert model.effective_billing(1)["value"] == 120
    assert model.effective_billing(2)["value"] == 90

    model.set_custom_billing(1, None)

    assert model.effective_billing(1)["value"] == 90
    assert not model.has_custom_bill(1)


def test_capacity_undo_restores_old_effective_value(summaries):
    model = PerGroupSettings(summaries, 1)

    model.set_global_billing(
        "A", {"type": "capacity", "value": 200}
    )

    model.set_custom_billing(
        1, {"type": "capacity", "value": 300}
    )

    assert model.undo_last_bill(1)
    assert model.effective_billing(1)["value"] == 200

    # 旧版撤销到资产容量后会形成专属容量。
    assert model.has_custom_bill(1)


def test_zero_capacity_is_not_none(session):
    session.bill_enabled = True
    session.capacity_draft = 0.0

    session.apply_billing("current")

    assert session.result()["billing_dict"][0] == {
        "type": "capacity",
        "value": 0.0,
    }


def test_disable_capacity_does_not_remove_existing_line(session):
    session.bill_enabled = True
    session.capacity_draft = 10
    session.apply_billing("current")

    session.bill_enabled = False

    assert session.settings.effective_billing(0)["value"] == 10

    session.apply_billing("current")

    assert session.settings.effective_billing(0) is None


def test_global_capacity_applied_per_asset(session):
    session.bill_enabled = True
    session.capacity_draft = 50

    session.apply_billing("all")

    assert session.settings.get_custom_billings() == {}

    for idx in range(len(session.summaries)):
        assert (
            session.settings.effective_billing(idx)["value"] == 50
        )


def test_scope_all_includes_no_data(summaries, config):
    session = PreviewSession(
        summaries, config, no_data_indices={2}
    )

    assert 2 not in session.scope_indices("selected")
    assert 2 in session.scope_indices("all")


def test_draft_multiplier_not_yet_applied(session):
    session.mult_draft = 9

    assert session.settings.global_multiplier == 1
    assert session.make_template()["multiplier"] == 1

    session.apply_multiplier("current")

    assert session.settings.global_multiplier == 1
    assert session.settings.effective_multiplier(0) == 9


def test_peak_values_enable_capacity(session):
    session.apply_peak_values({0: 12.3456, 1: -3.0})

    assert session.bill_enabled
    assert session.settings.effective_billing(0)["value"] == 12.3456
    assert session.settings.effective_billing(1)["value"] == -3.0

    # SpinBox 仅显示两位；模型峰值不提前截断。
    assert session.capacity_draft == 12.35


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (-1, 0.01),
        (0, 0.01),
        (0.01, 0.01),
        (10000000, 10000000),
        (10000001, 10000000),
        ("bad", 1.0),
    ],
)
def test_multiplier_range(value, expected):
    assert mult_input(value) == expected


def test_capacity_range():
    assert capacity_input(-1) == 0
    assert capacity_input(99999999) == 10000000
    assert capacity_input(1.234) == 1.23


def test_line_width_range():
    assert line_input(-5) == 0.5
    assert line_input(6) == 5
    assert line_input(1.75) == 1.75


def test_sanitize_not_dict():
    assert sanitize_template_settings(None) == {}
    assert sanitize_template_settings([]) == {}


def test_sanitize_bad_values():
    raw = {
        "multiplier": "abc",
        "capacity_value": True,
        "show_daily": "yes",
        "show_avg": 1,
        "show_max_demand": "true",
        "weekday_color": "red",
        "weekend_color": None,
        "holiday_color": 1,
        "highlight_mode": "bad",
        "legend_position": "middle",
        "filename_template": [],
        "title_template": 123,
    }

    result = sanitize_template_settings(raw)

    assert result["multiplier"] == 1.0
    assert result["capacity_value"] == 0.0
    assert result["show_daily"] is True
    assert result["show_avg"] is False
    assert result["show_max_demand"] is False
    assert result["weekday_color"] == "#FFFFFF"
    assert result["weekend_color"] == "#E8F4FF"
    assert result["holiday_color"] == "#FFE8E8"
    assert result["highlight_mode"] == "none"
    assert result["legend_position"] == "right"
    assert result["filename_template"] == DEFAULT_TEMPLATE
    assert result["title_template"] == ""

    assert raw["multiplier"] == "abc"


def test_sanitize_unknown_fields_preserved():
    result = sanitize_template_settings({
        "show_daily": True,
        "future_field": {"a": 1},
    })

    assert result["future_field"] == {"a": 1}


def test_sanitize_old_color_check_only_prefix():
    settings = sanitize_template_settings({
        "weekday_color": "#not-a-valid-color"
    })

    assert settings["weekday_color"] == "#not-a-valid-color"


def test_missing_template_fields_use_old_loader_defaults(session):
    session.load_template({"show_daily": True})

    assert session.options["show_avg"] is True
    assert session.options["show_max_demand"] is True


def test_invalid_template_bool_differs_from_missing(session):
    session.load_template({
        "show_daily": True,
        "show_avg": 123,
        "show_max_demand": "invalid",
    })

    assert session.options["show_avg"] is False
    assert session.options["show_max_demand"] is False


def test_template_load_resets_group_overrides(session):
    session.settings.set_custom_multiplier(0, 15)

    session.settings.set_custom_billing(
        0, {"type": "capacity", "value": 555}
    )

    session.load_template({
        "show_daily": True,
        "multiplier": 3,
        "billing_enabled": True,
        "capacity_value": 200,
    })

    assert session.settings.global_multiplier == 3
    assert session.settings.get_custom_multipliers() == {}
    assert session.settings.get_custom_billings() == {}

    for idx in range(len(session.summaries)):
        assert (
            session.settings.effective_billing(idx)["value"] == 200
        )

    assert not session.settings.undo_last_mult(0)


def test_template_disabled_capacity_clears_old_lines(session):
    session.bill_enabled = True
    session.capacity_draft = 200
    session.apply_billing("all")

    session.load_template({
        "show_daily": True,
        "billing_enabled": False,
    })

    assert session.result()["billing_dict"] == {}


def test_template_round_trip(session):
    session.options.update({
        "highlight_mode": "grouped",
        "dark_theme": True,
        "mark_anomalies": True,
        "weekend_line_width": 2.3,
        "holiday_line_width": 3.4,
        "legend_position": "bottom",
    })

    session.bill_enabled = True
    session.capacity_draft = 88.8

    template = session.make_template()

    session.load_template(template)

    assert session.make_template() == template


def test_month_not_guessed(session, config):
    session.province = "浙江"

    assert session.periods_for(0, lambda _: None) == []
    assert config.period_calls == []


def test_no_province_no_periods(session, config):
    assert session.periods_for(0, lambda _: 3) == []
    assert config.period_calls == []


def test_month_period_lookup(session, config):
    session.province = "浙江"

    periods = session.periods_for(0, lambda _: 3)

    assert config.period_calls == [("浙江", 3)]
    assert periods[0]["type"] == "浙江-3"


def test_period_fingerprint_order_preserved():
    a = [
        {"start": "08:00", "end": "10:00", "type": "峰"},
        {"start": "10:00", "end": "12:00", "type": "平"},
    ]

    assert periods_fingerprint(a) != periods_fingerprint(a[::-1])


def test_render_fingerprint_includes_title():
    fp1 = render_fingerprint(
        1, None, DISPLAY_DEFAULTS, [], "标题一"
    )

    fp2 = render_fingerprint(
        1, None, DISPLAY_DEFAULTS, [], "标题二"
    )

    assert fp1 != fp2


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("show_daily", False),
        ("show_avg", False),
        ("show_max_demand", True),
        ("highlight_mode", "weekend"),
        ("weekday_color", "#123456"),
        ("weekend_color", "#123456"),
        ("holiday_color", "#123456"),
        ("weekend_line_width", 2),
        ("holiday_line_width", 2),
        ("show_weekend_bg", True),
        ("legend_position", "bottom"),
        ("mark_anomalies", True),
        ("dark_theme", True),
    ],
)
def test_all_display_fields_affect_fingerprint(key, value):
    old = dict(DISPLAY_DEFAULTS)
    new = dict(old)
    new[key] = value

    assert render_fingerprint(
        1, None, old, [], ""
    ) != render_fingerprint(
        1, None, new, [], ""
    )


def test_billing_and_multiplier_affect_fingerprint():
    options = dict(DISPLAY_DEFAULTS)

    base = render_fingerprint(
        1, None, options, [], ""
    )

    assert base != render_fingerprint(
        2, None, options, [], ""
    )

    assert base != render_fingerprint(
        1, {"type": "capacity", "value": 0},
        options, [], ""
    )


def test_result_rejects_no_selection(session):
    session.selection.checked.clear()

    with pytest.raises(ValueError, match="请至少选择一个分组"):
        session.result()


def test_result_preserves_integer_keys(session):
    session.settings.set_custom_multiplier(1, 5)

    session.settings.set_custom_billing(
        1, {"type": "capacity", "value": 90}
    )

    result = session.result()

    assert result["per_group_multiplier"] == {1: 5}

    assert result["per_group_billing"][1]["value"] == 90
    assert result["billing_dict"][1]["value"] == 90

    assert "1" not in result["billing_dict"]


def test_result_effective_billing_only_checked(session):
    session.bill_enabled = True
    session.capacity_draft = 60
    session.apply_billing("all")

    session.selection.checked = {1, 3}

    result = session.result()

    assert set(result["billing_dict"]) == {1, 3}
    assert result["per_group_billing"] == {}


def test_result_custom_settings_include_unchecked(session):
    session.settings.set_custom_multiplier(1, 7)

    session.settings.set_custom_billing(
        1, {"type": "capacity", "value": 15}
    )

    session.selection.checked = {0}

    result = session.result()

    assert result["per_group_multiplier"] == {1: 7}
    assert 1 in result["per_group_billing"]
    assert 1 not in result["billing_dict"]


def test_result_exact_keys(session):
    assert set(session.result()) == {
        "selected_indices",
        "global_multiplier",
        "per_group_multiplier",
        "per_group_billing",
        "output_dir",
        "province_name",
        "show_daily",
        "show_avg",
        "show_max_demand",
        "highlight_mode",
        "weekday_color",
        "weekend_color",
        "holiday_color",
        "weekend_line_width",
        "holiday_line_width",
        "show_weekend_bg",
        "legend_position",
        "mark_anomalies",
        "dark_theme",
        "title_template",
        "filename_template",
        "billing_dict",
        "classify_by_asset",
        "price_periods",
        "highlight_flags",
    }


def test_result_strips_templates_persist_does_not(session, config):
    session.title = "  title  "
    session.filename = "  filename  "

    assert session.result()["title_template"] == "title"
    assert session.result()["filename_template"] == "filename"

    session.persist()

    assert config.data["last_title_template"] == "  title  "
    assert config.data["last_filename_template"] == "  filename  "


def test_result_carries_resume_highlight_flags(session):
    session.selection.checked = {0, 1}
    assert session.result()["highlight_flags"] == {0: True, 1: True}

    session.highlight_flags = {0: False, 1: True}
    assert session.result()["highlight_flags"] == {0: False, 1: True}

def test_persist_only_on_explicit_call(session, config):
    session.set_option("dark_theme", True)
    assert config.data == {}

    session.persist()

    assert config.data["dark_theme"] is True
    assert config.data["last_province_name"] == "无"
    assert config.data["last_multiplier"] == 1.0


def test_info_html_uses_effective_multiplier(session):
    session.settings.set_custom_multiplier(0, 3)

    text = session.info_html()

    assert "-6.00" in text
    assert "37.50" in text


def test_scan_summary_formats(session):
    session.summaries[0].mapping = {
        "format_type": "accumulated"
    }

    session.summaries[1].mapping = {
        "format_type": "wide_transposed"
    }

    text = session.scan_summary()

    assert "(示数转功率)" in text
    assert "(宽表)" in text


@pytest.mark.parametrize("character", list('<>:"/\\|?*'))
def test_filename_warning(session, character):
    session.filename = "abc" + character + "def"
    assert "非法字符" in session.filename_warning()


def test_valid_filename(session):
    session.filename = DEFAULT_TEMPLATE
    assert session.filename_warning() == ""


def test_title_preview_uses_unnamed_fallback(session):
    session.navigate(4)
    session.title = "{table_no}_{year_month}"

    assert session.title_preview(
        lambda template, ctx: template.format(**ctx)
    ) == "预览: 未命名_2024-04"


def test_empty_title_preview(session):
    session.title = "   "

    assert session.title_preview(
        lambda *_: "unused"
    ) == "预览: (空)"


def test_date_panel_none_mode():
    output = date_panel_html(
        ["2024-01-01"],
        DISPLAY_DEFAULTS,
        datetime.fromisoformat,
        lambda *_args, **_kwargs: "weekday",
    )

    assert "当前未启用日期突出" in output
    assert "周一" in output


def test_date_panel_holiday_mode():
    options = dict(DISPLAY_DEFAULTS)
    options["highlight_mode"] = "holiday"

    calls = []

    def classify(date, *, enable_holiday):
        calls.append(enable_holiday)
        return "holiday"

    output = date_panel_html(
        ["2024-01-01"],
        options,
        datetime.fromisoformat,
        classify,
    )

    assert calls == [True]
    assert "节假日" in output
    assert options["holiday_color"] in output


def test_date_panel_weekend_mode():
    options = dict(DISPLAY_DEFAULTS)
    options["highlight_mode"] = "weekend"

    def classify(date, *, enable_holiday):
        assert enable_holiday is False
        return "weekend"

    output = date_panel_html(
        ["2024-01-06"],
        options,
        datetime.fromisoformat,
        classify,
    )

    assert "周六" in output
    assert "周末" in output


def test_empty_session(config):
    session = PreviewSession([], config)

    assert session.current == -1
    assert not session.valid
    assert session.info_html() == ""
    assert not session.navigate(0)

    with pytest.raises(ValueError):
        session.result()
