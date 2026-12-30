
from __future__ import annotations

import os

import pytest

from pro.model.mapping import (
    FORMATS,
    MappingError,
    MappingState,
    best_match,
    load_names,
    mapping_pattern,
    normalized_options,
    pack_mapping_reply,
)

from pro.model.file_input import (
    collect_paths,
    file_row,
    file_stats,
    format_size,
    has_supported,
    is_supported_file,
    walk_dir,
)


COLS = [
    "采集日期",
    "采集时间",
    "资产编号",
    "总有功功率",
    "00:00",
    "00:15",
    "00:30",
]


def smart_long():
    return {
        "date_col": "采集日期",
        "time_col": "采集时间",
        "asset_col": "资产编号",
        "load_col": "总有功功率",
        "format_type": "long",
    }


def smart_wide():
    return {
        "date_col": "采集日期",
        "asset_col": "资产编号",
        "load_col": ["00:00", "00:15", "00:30"],
        "format_type": "wide",
    }


def test_default_options():
    assert normalized_options() == {
        "header_row": 0,
        "encoding": "auto",
        "delimiter": ",",
    }


def test_result_rejects_load_col_equal_to_date_col():
    state = MappingState(["甲", "乙", "丙"])
    assert state.form["date_col"] == "甲"
    assert state.form["load_col"] == "甲"
    with pytest.raises(MappingError):
        state.result()


@pytest.mark.parametrize("header", [0, 1, 10, 19])
def test_header_row_valid(header):
    assert (
        normalized_options(header_row=header)["header_row"]
        == header
    )


@pytest.mark.parametrize("header", [-1, 20, 99, "bad"])
def test_header_row_invalid(header):
    with pytest.raises(MappingError):
        normalized_options(header_row=header)


@pytest.mark.parametrize(
    "encoding",
    [
        "auto",
        "utf-8",
        "utf-8-sig",
        "gb18030",
        "gbk",
        "gb2312",
        "latin1",
    ],
)
def test_encodings(encoding):
    assert (
        normalized_options(encoding=encoding)["encoding"]
        == encoding
    )


@pytest.mark.parametrize(
    "delimiter",
    [",", ";", "\t", "|", " "],
)
def test_delimiters(delimiter):
    assert (
        normalized_options(delimiter=delimiter)["delimiter"]
        == delimiter
    )


def test_invalid_delimiter():
    with pytest.raises(MappingError):
        normalized_options(delimiter="::")


def test_load_name_string():
    assert load_names("总有功功率") == ["总有功功率"]


def test_load_name_list():
    assert load_names(["A", "B"]) == ["A", "B"]


def test_load_name_none():
    assert load_names(None) == []


def test_mapping_pattern_digits():
    assert mapping_pattern(
        "/data/用户202607负荷.xlsx"
    ) == "用户*负荷.xlsx"


def test_mapping_pattern_no_digits():
    assert mapping_pattern(
        "负荷.xlsx"
    ) == "*负荷.xlsx*"


def test_exact_match():
    assert best_match(
        "采集日期",
        COLS,
    ) == ("采集日期", 1.0)


def test_fuzzy_match():
    matched, score = best_match(
        "采集日期列",
        COLS,
    )

    assert matched == "采集日期"
    assert score >= 0.6


def test_fuzzy_failed():
    matched, score = best_match(
        "XYZ",
        COLS,
    )

    assert matched == "XYZ"
    assert score == 0.0


def test_all_formats_supported():
    assert FORMATS == (
        "long",
        "wide",
        "wide_transposed",
        "accumulated",
    )


def test_initial_unknown_format():
    state = MappingState(COLS)

    assert state.form["format_type"] == "long"
    assert state.format_failed


def test_switch_format_manually():
    state = MappingState(COLS)

    state.set_format("wide")

    assert not state.format_failed
    assert state.multi


def test_long_auto_mapping():
    state = MappingState(COLS)

    assert state.recommend(smart_long())

    result = state.result()

    assert result["date_col"] == "采集日期"
    assert result["time_col"] == "采集时间"
    assert result["asset_col"] == "资产编号"

    assert result["load_col"] == ["总有功功率"]

    assert result["format_type"] == "long"

    assert result["convert_accumulated"] is False


def test_long_accumulated():
    state = MappingState(COLS)

    state.recommend(smart_long())
    state.set_field("long_acc", True)

    result = state.result()

    assert result["format_type"] == "long"
    assert result["convert_accumulated"] is True


def test_wide_loads():
    state = MappingState(COLS)

    state.recommend(smart_wide())

    result = state.result()

    assert result["load_col"] == [
        "00:00",
        "00:15",
        "00:30",
    ]

    assert result["time_col"] is None


def test_wide_ignores_long_acc():
    state = MappingState(COLS)

    state.recommend(smart_long())

    state.set_field("long_acc", True)

    state.set_format("wide")
    state.toggle_load("00:00", True)

    assert state.result()["convert_accumulated"] is False


def test_wide_transposed_preserved():
    state = MappingState(COLS)

    record = smart_wide()
    record["format_type"] = "wide_transposed"

    state.recommend(record)

    result = state.result()

    assert result["format_type"] == "wide_transposed"
    assert len(result["load_col"]) == 3


def test_accumulated_format():
    state = MappingState(COLS)

    record = smart_wide()
    record["format_type"] = "accumulated"

    state.recommend(record)

    result = state.result()

    assert result["format_type"] == "accumulated"
    assert result["convert_accumulated"] is True


def test_multi_load_order_is_sheet_order():
    state = MappingState(COLS)

    state.set_format("wide")

    state.toggle_load("00:30", True)
    state.toggle_load("00:00", True)
    state.toggle_load("00:15", True)

    assert state.result()["load_col"] == [
        "00:00",
        "00:15",
        "00:30",
    ]


def test_uncheck_load():
    state = MappingState(COLS)

    state.recommend(smart_wide())

    state.toggle_load("00:15", False)

    assert state.result()["load_col"] == [
        "00:00",
        "00:30",
    ]


def test_empty_wide_load_rejected():
    state = MappingState(COLS)

    state.set_format("wide")

    with pytest.raises(
        MappingError,
        match="至少勾选",
    ):
        state.result()


def test_empty_date_rejected():
    state = MappingState(COLS)

    state.set_field("date_col", "")

    with pytest.raises(
        MappingError,
        match="日期列",
    ):
        state.result()


def test_empty_long_load_rejected():
    state = MappingState(COLS)

    state.set_field("load_col", "")

    with pytest.raises(
        MappingError,
        match="负荷列",
    ):
        state.result()


def test_invalid_field_rejected():
    state = MappingState(COLS)

    with pytest.raises(MappingError):
        state.set_field("date_col", "不存在")


def test_invalid_format_rejected():
    state = MappingState(COLS)

    with pytest.raises(MappingError):
        state.set_format("unknown")


def test_multi_clears_time():
    state = MappingState(COLS)

    state.recommend(smart_long())

    assert state.form["time_col"] == "采集时间"

    state.set_format("wide")

    assert state.form["time_col"] == ""

    state.set_field("time_col", "采集时间")

    assert state.form["time_col"] == ""


def test_smart_has_priority_over_history():
    state = MappingState(COLS)

    state.recommend(
        smart_long(),
        smart_wide(),
    )

    assert state.form["format_type"] == "long"


def test_history_fallback():
    state = MappingState(COLS)

    assert state.recommend(
        None,
        smart_wide(),
    )

    assert state.form["format_type"] == "wide"
    assert "历史配置" in state.message


def test_history_fuzzy_highlight():
    state = MappingState(COLS)

    record = smart_long()

    record["date_col"] = "采集日期列"

    state.apply_last(record)

    assert state.form["date_col"] == "采集日期"
    assert state.marks["date_col"] == ["采集日期"]
    assert "相似度" in state.message


def test_history_without_date_match():
    state = MappingState(COLS)

    record = smart_long()

    record["date_col"] = "XYZ"

    with pytest.raises(MappingError):
        state.apply_last(record)


def test_manual_fallback():
    state = MappingState(COLS)

    matched = state.recommend(
        None,
        None,
        manual=True,
    )

    assert matched is False

    assert state.form["date_col"] == "采集日期"
    assert state.form["asset_col"] == "资产编号"

    assert state.form["load_col"] == "采集时间"


def test_no_recommendation_initial():
    state = MappingState(COLS)

    assert not state.recommend()

    assert "手动选择" in state.message


def test_undo_long_accumulated():
    state = MappingState(COLS)

    state.recommend(smart_long())

    state.set_field("long_acc", True)

    before = state.snapshot()

    state.recommend(smart_wide())

    assert state.form["format_type"] == "wide"

    assert state.undo()

    assert state.form == before["form"]

    assert state.form["long_acc"] is True
    assert not state.can_undo


def test_undo_wide_selection():
    state = MappingState(COLS)

    state.recommend(smart_wide())
    state.toggle_load("00:15", False)

    state.recommend(smart_long())

    assert state.undo()

    assert state.form["format_type"] == "wide"

    assert state.form["load_list"] == [
        "00:00",
        "00:30",
    ]


def test_undo_is_single_level():
    state = MappingState(COLS)

    state.recommend(smart_long())

    assert state.undo()
    assert not state.undo()


def test_all_sheets_and_files_flags():
    state = MappingState(COLS)

    state.recommend(smart_long())

    result = state.result(
        all_sheets=True,
        all_files=True,
    )

    assert result["__apply_to_all_sheets"] is True
    assert result["__apply_to_all_files"] is True

    base = result["__base_mapping"]

    assert base["date_col"] == "采集日期"

    assert "__base_mapping" not in base


def test_base_mapping_independent():
    state = MappingState(COLS)

    state.recommend(smart_wide())

    result = state.result(all_sheets=True)

    result["load_col"].clear()

    assert result["__base_mapping"]["load_col"] == [
        "00:00",
        "00:15",
        "00:30",
    ]


def test_csv_options_in_result():
    state = MappingState(
        COLS,
        options={
            "header_row": 3,
            "encoding": "gb18030",
            "delimiter": "\t",
        },
    )

    state.recommend(smart_long())

    result = state.result(is_csv=True)

    assert result["header_row"] == 3
    assert result["delimiter"] == "\t"


def test_excel_delimiter_default():
    state = MappingState(
        COLS,
        options={
            "header_row": 0,
            "encoding": "auto",
            "delimiter": ";",
        },
    )

    state.recommend(smart_long())

    result = state.result(is_csv=False)

    assert result["delimiter"] == ","


def test_reply_adapter():
    state = MappingState(COLS)

    state.recommend(smart_long())

    result = state.result(
        all_sheets=True,
        all_files=True,
    )

    reply = pack_mapping_reply(
        "Sheet1",
        result,
        "gbk",
    )

    assert reply["sheet"] == "Sheet1"
    assert reply["encoding"] == "gbk"
    assert reply["apply_all_sheets"] is True
    assert reply["apply_all_files"] is True

    assert reply["mapping"] == result


@pytest.mark.parametrize(
    "filename",
    [
        "a.csv",
        "a.CSV",
        "a.xlsx",
        "a.xls",
        "a.xlsm",
        "a.xlsb",
        "数据.XLSX",
    ],
)
def test_supported_files(filename):
    assert is_supported_file(filename)


@pytest.mark.parametrize(
    "filename",
    [
        "",
        "a.txt",
        "a.exe",
        "a.zip",
        "a.xlsx.exe",
        "a.csv.bak",
    ],
)
def test_unsupported_files(filename):
    assert not is_supported_file(filename)


def test_size_format():
    assert format_size(1024) == "1.0 KB"

    assert format_size(
        1024 * 1024
    ) == "1.0 MB"

    assert format_size(0) == "0.0 KB"
    assert format_size(-1) == "未知"


def test_file_stats(tmp_path):
    fp = tmp_path / "A.csv"
    fp.write_bytes(b"1234")

    rows = [
        file_row(str(fp)),
        file_row(str(tmp_path / "missing.csv")),
    ]

    stats = file_stats(rows)

    assert stats["count"] == 2
    assert stats["bytes"] == 4
    assert stats["unknown"] == 1


def test_has_supported_file(tmp_path):
    fp = tmp_path / "A.xlsx"
    fp.touch()

    assert has_supported([str(fp)])


def test_has_supported_directory(tmp_path):
    fp = tmp_path / "A.csv"
    fp.touch()

    assert has_supported([str(tmp_path)])


def test_has_supported_unsupported_only(tmp_path):
    (tmp_path / "A.txt").touch()

    assert not has_supported([str(tmp_path)])


def test_probe_recurses_like_walk_dir(tmp_path):
    sub = tmp_path / "nested"
    sub.mkdir()

    (sub / "A.csv").touch()

    assert has_supported([str(tmp_path)])

    found, limit = walk_dir(str(tmp_path))

    assert len(found) == 1
    assert not limit


def test_probe_limit(tmp_path):
    unsupported = []

    for i in range(64):
        path = tmp_path / f"{i}.txt"
        path.touch()
        unsupported.append(str(path))

    supported = tmp_path / "A.csv"
    supported.touch()

    paths = unsupported + [str(supported)]

    assert not has_supported(paths, max_probe=64)
    assert has_supported(paths, max_probe=65)


def test_directory_depth_limit(tmp_path):
    current = tmp_path

    for depth in range(8):
        (current / f"{depth}.csv").touch()

        current = current / "child"
        current.mkdir()

    found, limited = walk_dir(
        str(tmp_path),
        max_depth=6,
    )

    assert len(found) == 7
    assert not limited

    assert not any(
        os.path.basename(path) == "7.csv"
        for path in found
    )


def test_directory_file_limit(tmp_path):
    for i in range(12):
        (tmp_path / f"{i}.csv").touch()

    found, limited = walk_dir(
        str(tmp_path),
        max_files=5,
    )

    assert len(found) == 5
    assert limited


def test_collect_mixed_paths(tmp_path):
    supported = tmp_path / "A.csv"
    unsupported = tmp_path / "B.txt"

    supported.touch()
    unsupported.touch()

    result = collect_paths([
        str(supported),
        str(unsupported),
        str(tmp_path / "missing.xlsx"),
    ])

    assert result["files"] == [
        str(supported.resolve())
    ]

    assert result["skipped"] == 2


def test_preview_rows():
    pd = pytest.importorskip("pandas")

    from pro.model.mapping_io import preview_rows

    sample = pd.DataFrame({
        "日期": ["2026-07-01", "2026-07-02"],
        "功率": [100, 200],
    })

    rows = preview_rows(
        ["日期", "功率"],
        sample,
    )

    assert rows[0]["number"] == 1
    assert rows[0]["sample1"] == "2026-07-01"

    assert rows[1]["dtype"] == "整数"
    assert rows[1]["sample2"] == "200"
    assert rows[1]["sample3"] == ""


def test_preview_without_sample():
    from pro.model.mapping_io import preview_rows

    rows = preview_rows(["A", "B"], None)

    assert len(rows) == 2
    assert rows[0]["dtype"] == "未知"
    assert rows[1]["sample1"] == ""


@pytest.mark.parametrize(
    "kind, shape",
    [
        ("long", (192, 2)),
        ("wide", (2, 97)),
        ("accumulated", (192, 3)),
    ],
)
def test_sample_frame_shape(kind, shape):
    pytest.importorskip("pandas")
    pytest.importorskip("numpy")

    from pro.model.mapping_io import build_sample_frame

    frame = build_sample_frame(kind)

    assert frame.shape == shape


def test_sample_accumulated_daily_reset():
    pytest.importorskip("pandas")
    pytest.importorskip("numpy")

    from pro.model.mapping_io import build_sample_frame

    frame = build_sample_frame("accumulated")

    assert frame.iloc[0]["正向有功电度"] == 0

    assert frame.iloc[95]["正向有功电度"] > 0

    assert frame.iloc[96]["正向有功电度"] == 0

    assert frame.iloc[97]["正向有功电度"] > 0
