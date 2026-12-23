from __future__ import annotations

import json

import pytest

from pro.model.strategy import (
    ALL_MONTHS,
    CHARGE,
    CHARGE_LABEL,
    DISCHARGE,
    MAX_HISTORY,
    StrategyEditor,
    StrategyError,
    StrategyRules,
    StrategyStore,
    classic_periods,
    covered_months,
    dumps_strategies,
    dumps_template,
    fmt_hour,
    invert_months,
    loads_strategies,
    loads_template,
    months_overlap,
    normalize_months,
    parse_flexible_time,
    periods_for_month,
    quarter_months,
    sanitize_template_settings,
    summer_periods,
    valid_periods,
)


def period(start=8, end=11, typ=CHARGE):
    return {"start": start, "end": end, "type": typ}


def group(name="全年", months=None, periods=None):
    return {
        "name": name,
        "months": list(months) if months is not None else [1],
        "periods": periods if periods is not None else [period()],
    }


def add(editor, start, end, type_index=0):
    editor.begin()
    editor.put(-1, str(start), str(end), type_index)


# ----------------------------------------------------------------------
# 时间输入
# ----------------------------------------------------------------------

@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("08:30", 8.5),
        ("8:30", 8.5),
        ("8.5", 8.5),
        ("8 30", 8.5),
        ("830", 8.5),
        ("0830", 8.5),
        (" 08:30 ", 8.5),
        ("00:00", 0),
        ("0", 0),
        ("24:00", 24),
        ("2400", 24),
        ("11", 11),
    ],
)
def test_parse_flexible_time(text, expected):
    assert parse_flexible_time(text) == pytest.approx(expected)


@pytest.mark.parametrize(
    "text",
    ["", "abc", "08:60", "8 99", "0999", "NaN", "inf"],
)
def test_invalid_time_format(text):
    with pytest.raises(ValueError):
        parse_flexible_time(text)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0, "00:00"),
        (8, "08:00"),
        (8.5, "08:30"),
        (11.25, "11:15"),
        (24, "24:00"),
    ],
)
def test_fmt_hour(value, expected):
    assert fmt_hour(value) == expected


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("-1", "2"),
        ("8", "25"),
        ("24:01", "11"),
    ],
)
def test_editor_time_range(start, end):
    editor = StrategyEditor()
    editor.begin()

    with pytest.raises(StrategyError) as exc:
        editor.put(-1, start, end, 0)

    assert exc.value.title == "时间格式错误"
    assert "0~24" in str(exc.value)
    assert editor.pending
    assert editor.periods == []


def test_invalid_input_can_be_corrected_in_same_dialog():
    editor = StrategyEditor()
    editor.begin()

    with pytest.raises(StrategyError):
        editor.put(-1, "bad", "11:00", 0)

    assert editor.pending

    editor.put(-1, "08:00", "11:00", 0)

    assert not editor.pending
    assert editor.periods == [period()]
    assert editor.undo_depth == 1


# ----------------------------------------------------------------------
# 独立时段校验
# ----------------------------------------------------------------------

def test_empty_periods_valid_for_editor_initialization():
    assert valid_periods([]) == (True, "", [])


def test_adjacent_periods_are_allowed():
    ok, _, _ = valid_periods([
        period(8, 11),
        period(11, 12, DISCHARGE),
    ])

    assert ok


def test_overlap_detected():
    ok, message, _ = valid_periods([
        period(8, 11),
        period(10, 12),
    ])

    assert not ok
    assert message


def test_overnight_expansion():
    original = [period(23, 7)]
    ok, _, expanded = valid_periods(original)

    assert ok

    assert expanded == [
        period(0, 7),
        period(23, 24),
    ]

    assert original == [period(23, 7)]


def test_overnight_overlap():
    ok, _, _ = valid_periods([
        period(23, 7),
        period(6, 8, DISCHARGE),
    ])

    assert not ok


def test_overnight_adjacent():
    ok, _, _ = valid_periods([
        period(23, 7),
        period(7, 11, DISCHARGE),
        period(18, 23, DISCHARGE),
    ])

    assert ok


def test_full_day():
    ok, _, expanded = valid_periods([period(0, 24)])

    assert ok
    assert expanded == [period(0, 24)]


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (8, 8),
        (0, 0),
        (24, 0),
        (24, 24),
        (-1, 2),
        (0, 25),
    ],
)
def test_invalid_boundaries_of_standalone_validator(start, end):
    ok, _, _ = valid_periods([period(start, end)])
    assert not ok


# ----------------------------------------------------------------------
# 模板
# ----------------------------------------------------------------------

def test_classic_template_exact_values():
    assert classic_periods() == [
        period(8, 11, DISCHARGE),
        period(18, 21, DISCHARGE),
        period(23, 7, CHARGE),
    ]


def test_summer_template_exact_values():
    assert summer_periods() == [
        period(10, 12, DISCHARGE),
        period(14, 16, DISCHARGE),
        period(19, 22, DISCHARGE),
        period(22, 6, CHARGE),
    ]


def test_both_templates_valid():
    assert valid_periods(classic_periods())[0]
    assert valid_periods(summer_periods())[0]


def test_template_instances_are_independent():
    first = classic_periods()
    first[0]["type"] = CHARGE

    assert classic_periods()[0]["type"] == DISCHARGE


def test_template_replace_is_one_history_action():
    editor = StrategyEditor()

    editor.preset("classic")
    editor.preset("summer")

    assert editor.undo_depth == 2
    assert editor.periods == summer_periods()

    editor.undo()

    assert editor.periods == classic_periods()

    editor.redo()

    assert editor.periods == summer_periods()


def test_invalid_template_rolls_back_history():
    rules = StrategyRules(
        validate=lambda periods: (False, "模板无效", [])
    )

    editor = StrategyEditor(rules=rules)

    with pytest.raises(StrategyError) as exc:
        editor.preset("classic")

    assert exc.value.title == "快速模板无效"
    assert editor.periods == []
    assert editor.undo_depth == 0


# ----------------------------------------------------------------------
# 编辑历史
# ----------------------------------------------------------------------

def test_new_editor_defaults():
    editor = StrategyEditor()

    assert editor.name == ""
    assert editor.original_name is None
    assert editor.months == []
    assert editor.periods == []
    assert not editor.can_undo
    assert not editor.can_redo
    assert not editor.pending
    assert editor.conflict() == ""


def test_cancel_does_not_create_undo_entry():
    editor = StrategyEditor()

    editor.begin()
    assert editor.can_undo

    editor.cancel()

    assert not editor.can_undo
    assert editor.periods == []


def test_cancel_keeps_legacy_redo_clearing():
    editor = StrategyEditor()

    editor.preset("classic")
    editor.undo()

    assert editor.can_redo

    editor.begin()
    editor.cancel()

    assert not editor.can_redo


def test_conflict_rolls_back_value_but_retains_history():
    editor = StrategyEditor()

    add(editor, 8, 11)

    editor.begin()

    with pytest.raises(StrategyError) as exc:
        editor.put(-1, "10", "12", 1)

    assert exc.value.title == "时段冲突"
    assert exc.value.close

    assert editor.periods == [period()]
    assert editor.undo_depth == 2
    assert not editor.pending


def test_edit_conflict_restores_original_period():
    editor = StrategyEditor()

    add(editor, 8, 11)
    add(editor, 12, 15)

    original = [dict(p) for p in editor.periods]

    editor.begin()

    with pytest.raises(StrategyError):
        editor.put(1, "10", "15", 1)

    assert editor.periods == original


def test_batch_change_undo_uses_dict_copy():
    editor = StrategyEditor(group())

    editor.begin()
    editor.batch_type([0], 1)

    assert editor.periods[0]["type"] == DISCHARGE

    editor.undo()

    assert editor.periods[0]["type"] == CHARGE

    editor.redo()

    assert editor.periods[0]["type"] == DISCHARGE


def test_original_group_not_polluted_by_draft():
    original = group()

    editor = StrategyEditor(original)

    editor.begin()
    editor.batch_type([0], 1)

    assert original["periods"][0]["type"] == CHARGE

    editor.months.append(4)

    assert original["months"] == [1]


def test_history_limit():
    editor = StrategyEditor()

    for i in range(45):
        editor.preset("classic" if i % 2 else "summer")

    assert editor.undo_depth == MAX_HISTORY == 30

    for _ in range(30):
        editor.undo()

    assert not editor.can_undo
    assert editor.redo_depth == 30

    for _ in range(30):
        editor.redo()

    assert editor.undo_depth == 30
    assert not editor.can_redo


def test_history_cancel_at_capacity_matches_legacy():
    editor = StrategyEditor()

    for _ in range(30):
        editor.preset("classic")

    editor.begin()
    editor.cancel()

    # 旧流程先截断历史到 30，再弹出本次记录。
    assert editor.undo_depth == 29


def test_new_mutation_clears_redo():
    editor = StrategyEditor()

    editor.preset("classic")
    editor.undo()

    assert editor.can_redo

    editor.preset("summer")

    assert not editor.can_redo


def test_remove_multiple_rows():
    editor = StrategyEditor()

    editor.preset("summer")
    editor.begin()
    editor.remove([0, 2])

    assert editor.periods == [
        period(14, 16, DISCHARGE),
        period(22, 6, CHARGE),
    ]

    editor.undo()

    assert editor.periods == summer_periods()


def test_clear_and_undo():
    editor = StrategyEditor()

    editor.preset("classic")
    editor.begin()
    editor.clear()

    assert editor.periods == []

    editor.undo()

    assert editor.periods == classic_periods()


def test_undo_redo_empty_is_noop():
    editor = StrategyEditor()

    editor.undo()
    editor.redo()

    assert editor.periods == []


def test_move_downward():
    editor = StrategyEditor()

    editor.preset("classic")

    a, b, c = classic_periods()

    editor.move([0], 3)

    assert editor.periods == [b, c, a]

    editor.undo()

    assert editor.periods == [a, b, c]


def test_move_upward():
    editor = StrategyEditor()

    editor.preset("classic")

    a, b, c = classic_periods()

    editor.move([2], 0)

    assert editor.periods == [c, a, b]


def test_move_non_contiguous_selection():
    editor = StrategyEditor()

    editor.preset("summer")

    a, b, c, d = summer_periods()

    editor.move([0, 2], 4)

    assert editor.periods == [b, d, a, c]


def test_move_noop_does_not_push_history():
    editor = StrategyEditor()

    editor.preset("classic")
    editor.move([1], 2)

    assert editor.undo_depth == 1


def test_invalid_move_destination():
    editor = StrategyEditor()
    editor.preset("classic")

    with pytest.raises(StrategyError):
        editor.move([0], 9)


# ----------------------------------------------------------------------
# 行显示、跨夜
# ----------------------------------------------------------------------

def test_adjacent_midnight_split_marked():
    editor = StrategyEditor(group(periods=[
        period(23, 24),
        period(0, 7),
    ]))

    assert editor.overnight_indices() == {0, 1}

    assert editor.rows()[0]["label"] == "充电 (跨夜)"
    assert editor.rows()[1]["label"] == "充电 (跨夜)"


def test_single_overnight_period_not_marked():
    editor = StrategyEditor(group(periods=[
        period(23, 7),
    ]))

    assert editor.overnight_indices() == set()
    assert editor.rows()[0]["label"] == "充电"


def test_different_types_not_marked_overnight():
    editor = StrategyEditor(group(periods=[
        period(23, 24),
        period(0, 7, DISCHARGE),
    ]))

    assert editor.overnight_indices() == set()


def test_non_adjacent_overnight_not_marked():
    editor = StrategyEditor(group(periods=[
        period(23, 24),
        period(10, 11),
        period(0, 7),
    ]))

    assert editor.overnight_indices() == set()


def test_charge_label_recognized():
    editor = StrategyEditor(group(periods=[
        period(8, 11, CHARGE_LABEL)
    ]))

    assert editor.rows()[0]["charge"]
    assert editor.rows()[0]["label"] == "充电"


def test_conflict_label():
    editor = StrategyEditor(group(periods=[
        period(8, 11),
        period(10, 12),
    ]))

    assert editor.conflict().startswith("⚠ ")


# ----------------------------------------------------------------------
# 月份和保存
# ----------------------------------------------------------------------

@pytest.mark.parametrize(
    ("quarter", "expected"),
    [
        (1, [1, 2, 3]),
        (2, [4, 5, 6]),
        (3, [7, 8, 9]),
        (4, [10, 11, 12]),
    ],
)
def test_quarters(quarter, expected):
    assert quarter_months(quarter) == expected


def test_month_inversion():
    assert invert_months([]) == list(ALL_MONTHS)
    assert invert_months(ALL_MONTHS) == []

    assert invert_months([1, 3, 12]) == [
        2, 4, 5, 6, 7, 8, 9, 10, 11,
    ]


def test_normalize_months():
    assert normalize_months([8, 6, 7, 6]) == [6, 7, 8]


@pytest.mark.parametrize("month", [0, 13, -1, True, 1.5, "1"])
def test_invalid_month(month):
    with pytest.raises(ValueError):
        normalize_months([month])


def test_month_coverage():
    groups = [
        group("冬", [12, 1, 2]),
        group("夏", [6, 7, 8]),
    ]

    assert covered_months(groups) == [1, 2, 6, 7, 8, 12]


def test_month_conflict_exclude_self():
    groups = [
        group("冬", [12, 1, 2]),
        group("夏", [6, 7, 8]),
    ]

    assert months_overlap(groups, [1, 3])
    assert not months_overlap(groups, [1, 3], exclude_index=0)
    assert months_overlap(groups, [1, 8], exclude_index=0)


def test_save_validation_order():
    editor = StrategyEditor()

    with pytest.raises(StrategyError, match="请输入策略组名称"):
        editor.result("  ", [])

    with pytest.raises(StrategyError, match="请至少选择一个适用月份"):
        editor.result("春季", [])

    with pytest.raises(StrategyError, match="请至少添加一个充放电时段"):
        editor.result("春季", [1])


def test_save_invalid_periods():
    editor = StrategyEditor(group(periods=[
        period(8, 11),
        period(10, 12),
    ]))

    with pytest.raises(StrategyError) as exc:
        editor.result("冬季", [12])

    assert exc.value.title == "时段校验失败"


def test_save_trim_sort_copy():
    editor = StrategyEditor()
    editor.preset("classic")

    result = editor.result("  夏季  ", [8, 6, 7])

    assert result["name"] == "夏季"
    assert result["months"] == [6, 7, 8]

    result["periods"][0]["type"] = CHARGE

    assert editor.periods[0]["type"] == DISCHARGE


def test_month_resolution_returns_copy():
    groups = [
        group("夏季", [6, 7, 8], summer_periods()),
    ]

    assert periods_for_month(groups, 1) == []

    periods = periods_for_month(groups, 7)

    assert periods == summer_periods()

    periods[0]["type"] = CHARGE

    assert groups[0]["periods"][0]["type"] == DISCHARGE


# ----------------------------------------------------------------------
# 省份和策略配置
# ----------------------------------------------------------------------

def test_province_crud():
    store = StrategyStore()

    assert store.provinces() == []
    assert store.add_province("浙江")
    assert not store.add_province("浙江")
    assert not store.add_province("  ")

    assert store.add_province("广东")
    assert store.provinces() == ["浙江", "广东"]

    assert not store.rename_province("浙江", "广东")
    assert store.rename_province("浙江", "江苏")

    assert store.provinces() == ["江苏", "广东"]

    assert store.delete_province("江苏")
    assert not store.delete_province("江苏")

    assert store.provinces() == ["广东"]


def test_group_crud_and_overlap():
    store = StrategyStore()

    store.add_province("浙江")

    assert store.add_group(
        "浙江", "夏", [6, 7, 8], summer_periods()
    )

    assert not store.add_group(
        "浙江", "其他", [8, 9], classic_periods()
    )

    assert store.add_group(
        "浙江", "冬", [1, 2, 12], classic_periods()
    )

    assert store.update_group(
        "浙江", "夏", "夏季", [6, 7, 8, 9], summer_periods()
    )

    assert not store.update_group(
        "浙江", "夏季", "错误", [1, 6], summer_periods()
    )

    groups = store.get_province_groups("浙江")

    assert groups[0]["name"] == "夏季"
    assert groups[0]["months"] == [6, 7, 8, 9]

    assert store.delete_group("浙江", "冬")
    assert len(store.get_province_groups("浙江")) == 1


def test_group_copy_isolation():
    store = StrategyStore()

    store.add_province("浙江")
    store.add_group("浙江", "全年", [1], classic_periods())

    groups = store.get_province_groups("浙江")

    groups[0]["months"].append(12)
    groups[0]["periods"][0]["type"] = CHARGE

    actual = store.get_province_groups("浙江")

    assert actual[0]["months"] == [1]
    assert actual[0]["periods"] == classic_periods()


def test_delete_province_removes_groups():
    store = StrategyStore()

    store.add_province("江苏")
    store.add_group("江苏", "冬", [12], classic_periods())

    store.delete_province("江苏")

    assert store.get_province_groups("江苏") == []


def test_store_month_resolution():
    store = StrategyStore()

    store.add_province("浙江")
    store.add_group("浙江", "夏", [6, 7, 8], summer_periods())

    assert store.periods_for_month("浙江", 7) == summer_periods()
    assert store.periods_for_month("浙江", 1) == []


def test_serialization_roundtrip():
    original = {
        "浙江": [group("夏", [6, 7, 8], summer_periods())],
        "广东": [],
    }

    text = dumps_strategies(original)

    assert "浙江" in text
    assert loads_strategies(text) == original


def test_file_persistence(tmp_path):
    path = tmp_path / "nested" / "strategies.json"

    first = StrategyStore(path)

    first.add_province("浙江")
    first.add_group("浙江", "夏", [6, 7, 8], summer_periods())

    assert path.exists()

    second = StrategyStore(path)

    assert second.provinces() == ["浙江"]

    assert second.get_province_groups("浙江") == [
        group("夏", [6, 7, 8], summer_periods())
    ]


def test_corrupt_file_is_not_overwritten(tmp_path):
    path = tmp_path / "strategies.json"
    path.write_text("{broken", encoding="utf-8")

    with pytest.raises(json.JSONDecodeError):
        StrategyStore(path)

    assert path.read_text(encoding="utf-8") == "{broken"


def test_failed_reload_keeps_in_memory_state(tmp_path):
    path = tmp_path / "strategies.json"

    store = StrategyStore(path)
    store.add_province("浙江")

    path.write_text("{", encoding="utf-8")

    with pytest.raises(json.JSONDecodeError):
        store.reload()

    assert store.provinces() == ["浙江"]


def test_failed_write_does_not_commit_memory(tmp_path, monkeypatch):
    import pro.model.strategy as module

    path = tmp_path / "strategies.json"
    store = StrategyStore(path)

    store.add_province("浙江")
    original = path.read_text(encoding="utf-8")

    def fail(*args):
        raise OSError("模拟磁盘写入失败")

    monkeypatch.setattr(module, "atomic_write_text", fail)

    with pytest.raises(OSError):
        store.add_province("江苏")

    assert store.provinces() == ["浙江"]
    assert path.read_text(encoding="utf-8") == original


def test_import_invalid_json_does_not_replace_store():
    store = StrategyStore()

    store.add_province("浙江")

    with pytest.raises(ValueError):
        store.import_json('{"version": 99, "provinces": {}}')

    assert store.provinces() == ["浙江"]


# ----------------------------------------------------------------------
# 旧版模板清洗
# ----------------------------------------------------------------------

@pytest.mark.parametrize("value", [None, [], "abc", 42, True])
def test_sanitize_non_dict(value):
    assert sanitize_template_settings(value) == {}


def test_missing_template_fields_are_not_invented():
    result = sanitize_template_settings({})

    assert result == {
        "highlight_mode": "none",
        "legend_position": "right",
    }


def test_invalid_template_numbers():
    result = sanitize_template_settings({
        "multiplier": "abc",
        "capacity_value": True,
        "weekend_line_width": None,
        "holiday_line_width": [],
    })

    assert result["multiplier"] == 1.0
    assert result["capacity_value"] == 0.0
    assert result["weekend_line_width"] == 1
    assert result["holiday_line_width"] == 1


def test_valid_template_numbers_preserved():
    result = sanitize_template_settings({
        "multiplier": 0,
        "capacity_value": -10,
        "weekend_line_width": 2.5,
    })

    assert result["multiplier"] == 0
    assert result["capacity_value"] == -10
    assert result["weekend_line_width"] == 2.5


def test_template_booleans():
    fields = [
        "show_daily",
        "show_avg",
        "show_max_demand",
        "mark_anomalies",
        "billing_enabled",
        "show_weekend_bg",
        "dark_theme",
    ]

    result = sanitize_template_settings({
        key: 1 for key in fields
    })

    assert result["show_daily"] is True

    for key in fields[1:]:
        assert result[key] is False


def test_template_text_fields():
    result = sanitize_template_settings({
        "title_template": 42,
        "filename_template": None,
    })

    assert result["title_template"] == ""

    assert result["filename_template"] == (
        "{table_no}_{year_month}_负荷曲线"
    )


def test_template_colors_match_old_prefix_rule():
    result = sanitize_template_settings({
        "weekday_color": "invalid",
        "weekend_color": None,
        "holiday_color": "#not-a-real-color",
    })

    assert result["weekday_color"] == "#FFFFFF"
    assert result["weekend_color"] == "#E8F4FF"

    # 旧版只检查 startswith('#')，不进行实际颜色解析。
    assert result["holiday_color"] == "#not-a-real-color"


@pytest.mark.parametrize(
    "mode",
    ["none", "weekend", "holiday", "grouped"],
)
def test_valid_highlight_modes(mode):
    result = sanitize_template_settings({
        "highlight_mode": mode
    })

    assert result["highlight_mode"] == mode


@pytest.mark.parametrize("position", ["right", "bottom"])
def test_valid_legend_positions(position):
    result = sanitize_template_settings({
        "legend_position": position
    })

    assert result["legend_position"] == position


def test_unknown_template_fields_preserved():
    original = {
        "custom": {"x": 1},
        "show_daily": "yes",
        "highlight_mode": "invalid",
        "legend_position": "left",
    }

    result = sanitize_template_settings(original)

    assert result["custom"] == {"x": 1}
    assert result["show_daily"] is True
    assert result["highlight_mode"] == "none"
    assert result["legend_position"] == "right"

    assert original["show_daily"] == "yes"


def test_template_serialization():
    original = {
        "multiplier": "invalid",
        "show_daily": True,
        "custom": "浙江",
    }

    assert loads_template(dumps_template(original)) == (
        sanitize_template_settings(original)
    )


# ----------------------------------------------------------------------
# 旧核心注入
# ----------------------------------------------------------------------

def test_custom_rules_injection():
    calls = []

    def old_parse(text):
        calls.append(text)
        return {"八点": 8, "十一点": 11}[text]

    def old_validate(periods):
        return True, "", periods

    rules = StrategyRules(
        parse=old_parse,
        fmt=lambda value: f"{value}时",
        validate=old_validate,
        charge="C",
        discharge="D",
        charge_label="充电",
        discharge_label="放电",
    )

    editor = StrategyEditor(rules=rules)

    editor.begin()
    editor.put(-1, "八点", "十一点", 0)

    assert calls == ["八点", "十一点"]
    assert editor.periods == [period(8, 11, "C")]
    assert editor.rows()[0]["start"] == "8时"

    editor.preset("classic")

    assert editor.periods[0]["type"] == "D"
    assert editor.periods[-1]["type"] == "C"
