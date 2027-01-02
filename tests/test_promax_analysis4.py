"""Pro Max 第 4 单：B1/B2/B3 回归与仓库接口契约。"""

from __future__ import annotations

import copy
import json
import threading
from datetime import date, datetime, timedelta

import numpy as np
import pytest

from pro_max.analysis import curve_fit as fit
from pro_max.analysis import curve_naming as naming
from pro_max.analysis import data_ingest as ingest
from pro_max.analysis import data_quality as quality
from pro_max.analysis import tariff
from pro_max.analysis import tariff_data
from pro_max.analysis import tariff_periods as periods
from pro_max.analysis import time_fit


# ----------------------------------------------------------------------
# Fixtures
# ----------------------------------------------------------------------


@pytest.fixture
def load_matrix():
    rng = np.random.RandomState(42)
    x = np.arange(24, dtype=float)

    profiles = [
        70 + 12 * np.sin(x / 24 * 2 * np.pi),
        130 + 20 * np.cos(x / 24 * 2 * np.pi),
        200 + 15 * np.sin((x - 5) / 24 * 2 * np.pi),
    ]

    return np.vstack(
        [
            profile + rng.normal(0, 1.5, size=24)
            for profile in profiles
            for _ in range(10)
        ]
    )


@pytest.fixture
def monthly_data(load_matrix):
    return {
        "2025-01": {
            "load_array": load_matrix,
            "date_labels": [
                f"2025-01-{day:02d}"
                for day in range(1, 31)
            ],
            "time_labels": [
                f"{hour:02d}:00"
                for hour in range(24)
            ],
        }
    }


@pytest.fixture
def isolated_tariff_db():
    assert tariff.wait_for_external_tariff(timeout=10)

    with tariff._tariff_db_lock:
        previous = copy.deepcopy(tariff.PROVINCE_TARIFF_DB)
        previous_updated = tariff.TARIFF_DB_LAST_UPDATED

        tariff.PROVINCE_TARIFF_DB.clear()
        tariff.PROVINCE_TARIFF_DB.update(
            copy.deepcopy(tariff_data.PROVINCE_TARIFF_DB)
        )
        tariff.TARIFF_DB_LAST_UPDATED = (
            tariff_data.TARIFF_DB_LAST_UPDATED
        )

    try:
        yield tariff.PROVINCE_TARIFF_DB
    finally:
        with tariff._tariff_db_lock:
            tariff.PROVINCE_TARIFF_DB.clear()
            tariff.PROVINCE_TARIFF_DB.update(previous)
            tariff.TARIFF_DB_LAST_UPDATED = previous_updated


# ----------------------------------------------------------------------
# B1-01 ~ B1-04 / B1-06
# ----------------------------------------------------------------------


def test_ingest_repository_contract():
    backends = ingest.resolve_ingest_backends()

    assert backends["_smart_classify_columns"] in {
        "pro_max.plot.ultra_ingest",
        "core.ingest",
    }

    assert backends["_parse_long_to_standard"] in {
        "pro_max.plot.ultra_ingest",
        "core.ingest",
    }

    assert (
        backends["analyze_load_fingerprint"]
        == "algorithms.diagnostics"
    )

    for name in backends:
        assert callable(getattr(ingest, name))


def test_csv_read_and_delimiter(tmp_path):
    path = tmp_path / "load.csv"

    path.write_text(
        "日期;时间;正向有功功率\n"
        "2025-01-01;00:00;100\n"
        "2025-01-01;00:15;120\n",
        encoding="utf-8-sig",
    )

    assert ingest._detect_csv_delimiter(path) == ";"

    columns = ingest.get_columns_fast(
        str(path),
        delimiter=";",
    )

    assert columns == ["日期", "时间", "正向有功功率"]

    df = ingest._read_file_full(
        str(path),
        delimiter=";",
    )

    assert df.shape == (2, 3)


def test_csv_force_chunk(tmp_path):
    path = tmp_path / "chunk.csv"
    path.write_text("a,b\n1,2\n3,4\n", encoding="utf-8")

    df = ingest._read_file_full(
        str(path),
        force_chunk=True,
    )

    assert list(df.columns) == ["a", "b"]
    assert len(df) == 2


@pytest.mark.parametrize(
    "classifier",
    [
        "_smart_classify_columns",
        "_smart_classify_columns_basic",
    ],
)
def test_active_power_column_priority(classifier):
    cols = [
        "日期",
        "测点1",
        "时间",
        "四象限无功功率",
        "功率因数",
        "正向有功功率",
    ]

    result = getattr(ingest, classifier)(cols)

    assert result["load_col"] == "正向有功功率"
    assert result["time_col"] == "时间"


def test_accumulated_column_fallback():
    cols = ["日期", "时间", "总电量"]

    result = ingest._smart_classify_columns_basic(cols)

    assert result["load_col"] == "总电量"
    assert result["accumulated_hint"] is True


def test_long_to_standard():
    import pandas as pd

    df = pd.DataFrame(
        {
            "日期": ["2025-01-01", "2025-01-01"],
            "时间": ["00:00", "00:15"],
            "负荷": [100.0, 120.0],
            "资产": ["A", "A"],
        }
    )

    result, ratio, failed = ingest._parse_long_to_standard(
        df,
        "日期",
        "时间",
        "负荷",
        multiplier=2.0,
        asset_col="资产",
    )

    assert ratio == 0.0
    assert not failed
    assert result["__load__"].tolist() == [200.0, 240.0]
    assert result["__ym__"].tolist() == ["2025-01", "2025-01"]
    assert result["__asset__"].tolist() == ["A", "A"]


def test_long_missing_column_raises():
    import pandas as pd

    df = pd.DataFrame({"日期": ["2025-01-01"]})

    with pytest.raises(KeyError):
        ingest._parse_long_to_standard(
            df,
            "日期",
            None,
            "不存在的负荷列",
        )


def test_wide_detection():
    import pandas as pd

    df = pd.DataFrame(
        {
            "日期": ["2025-01-01", "2025-01-02"],
            "00:00": [1, 2],
            "00:15": [2, 3],
            "00:30": [3, 4],
        }
    )

    date_col, load_cols = ingest._detect_wide_matrix(
        df,
        list(df.columns),
    )

    assert date_col == "日期"
    assert load_cols == ["00:00", "00:15", "00:30"]


def test_transposed_wide_detection():
    import pandas as pd

    df = pd.DataFrame(
        {
            "时间": ["00:00", "00:15", "00:30"],
            "2025-01-01": [1, 2, 3],
            "2025-01-02": [4, 5, 6],
        }
    )

    result = ingest._detect_transposed_wide(
        df,
        list(df.columns),
    )

    assert result is not None
    assert result["transpose"] is True
    assert result["time_col"] == "时间"
    assert result["date_cols"] == ["2025-01-01", "2025-01-02"]


def test_numeric_power_columns_not_transposed_dates():
    import pandas as pd

    df = pd.DataFrame(
        {
            "时间": ["00:00", "00:15", "00:30"],
            "正向有功功率": [512.3, 500.2, 520.8],
            "无功功率": [21.2, 25.1, 26.3],
            "电流": [3.1, 3.2, 3.4],
        }
    )

    assert (
        ingest._detect_transposed_wide(df, list(df.columns))
        is None
    )


def test_wide_accumulated_power():
    import pandas as pd

    df = pd.DataFrame(
        {
            "00:00": [1000.0],
            "00:15": [1025.0],
            "00:30": [1055.0],
            "00:45": [1075.0],
        }
    )

    result = ingest._wide_row_accumulated_to_power(
        df,
        list(df.columns),
    )

    assert list(result.columns) == [
        "00:00",
        "00:15",
        "00:30",
    ]

    np.testing.assert_allclose(
        result.iloc[0].to_numpy(dtype=float),
        [100, 120, 80],
    )


def test_single_day_accumulated_power():
    import pandas as pd

    df = pd.DataFrame(
        {
            "日期": ["2025-01-01"] * 5,
            "时间": [
                "00:00",
                "00:15",
                "00:30",
                "00:45",
                "01:00",
            ],
            "示数": [1000, 1025, 1050, 1075, 1100],
        }
    )

    result, failed = ingest._convert_accumulated_to_power(
        df,
        "日期",
        "时间",
        "示数",
    )

    assert not failed
    assert len(result) == 4

    np.testing.assert_allclose(
        result["示数"].to_numpy(dtype=float),
        [100, 100, 100, 100],
    )


# ----------------------------------------------------------------------
# B1-05
# ----------------------------------------------------------------------


def test_screen_quality_insufficient_days():
    arr = np.array([[1.0], [1000.0]])
    data = {"load_array": arr}

    result = quality._screen_load_data_quality(data)

    assert result is data
    assert result["load_array"] is arr


def test_screen_quality_iqr_and_no_input_mutation():
    arr = np.array(
        [[10.0], [11.0], [12.0], [13.0], [14.0], [5000.0]]
    )

    original = arr.copy()
    data = {"load_array": arr}

    result = quality._screen_load_data_quality(data)

    assert result["load_array"][-1, 0] == pytest.approx(12.5)

    np.testing.assert_array_equal(arr, original)


def test_screen_quality_constant_column_protection():
    arr = np.array(
        [[10.0], [10.0], [10.0], [10.0], [10.0], [100.0]]
    )

    result = quality._screen_load_data_quality(
        {"load_array": arr}
    )

    assert result["load_array"][-1, 0] == 10.0


def test_screen_quality_nan_preserved():
    arr = np.array(
        [[10.0], [10.0], [np.nan], [10.0], [10.0], [1000.0]]
    )

    result = quality._screen_load_data_quality(
        {"load_array": arr}
    )

    assert np.isnan(result["load_array"][2, 0])
    assert result["load_array"][-1, 0] == 10


def test_mad_insufficient_days():
    data = {
        "2025-01": {
            "load_array": np.ones((4, 24)),
        }
    }

    result, stats = quality._clean_asset_data_mad(data)

    assert result == data

    assert stats == {
        "total_days": 4,
        "removed_days": 0,
        "removed_per_month": {},
    }


@pytest.mark.parametrize("mode", ["replace", "exclude"])
def test_mad_outlier(mode):
    arr = np.full((10, 24), 100.0)
    arr[-1] = 10000.0

    data = {
        "2025-01": {
            "load_array": arr,
            "date_labels": [f"d{i}" for i in range(10)],
        }
    }

    cleaned, stats = quality._clean_asset_data_mad(
        data,
        mode=mode,
    )

    assert stats["total_days"] == 10
    assert stats["removed_days"] == 1
    assert stats["removed_per_month"] == {"2025-01": 1}

    output = cleaned["2025-01"]

    if mode == "replace":
        assert output["load_array"].shape == (10, 24)
        assert output["date_labels"][-1] == "d9"

        np.testing.assert_allclose(
            output["load_array"][-1],
            100.0,
        )
    else:
        assert output["load_array"].shape == (9, 24)
        assert output["date_labels"][-1] == "d8"

    assert arr[-1, 0] == 10000.0


def test_mad_mixed_resolution():
    data = {
        "2025-01": {
            "load_array": np.full((5, 24), 100.0),
        },
        "2025-02": {
            "load_array": np.full((5, 96), 100.0),
        },
    }

    data["2025-02"]["load_array"][-1] = 10000

    cleaned, stats = quality._clean_asset_data_mad(data)

    assert stats["removed_days"] == 1
    assert cleaned["2025-01"]["load_array"].shape == (5, 24)
    assert cleaned["2025-02"]["load_array"].shape == (5, 96)


def test_completeness(monthly_data):
    result = quality._assess_data_completeness(monthly_data)

    assert result["total_days"] == 30
    assert result["missing_days"] == 335
    assert result["coverage"] == 8.2
    assert result["resolution"] == "60分钟 (24点/天)"
    assert any("60分钟" in msg for msg in result["issues"])


def test_completeness_empty_dates():
    result = quality._assess_data_completeness(
        {"2025-01": {"time_labels": list(range(96))}}
    )

    assert result["issues"] == ["无日期数据"]
    assert result["resolution"] == "15分钟 (96点/天)"


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        ([100, 100, 100], "连续生产型"),
        ([100, 75, 50], "双班制"),
        ([100, 50, 0], "单班制/商业型"),
        ([100, 0, 0], "间歇型/低负载率"),
    ],
)
def test_consumer_classification(row, expected):
    data = {
        "2025-01": {
            "load_array": np.tile(row, (30, 1)),
        }
    }

    result = quality._classify_consumer_type(data)

    assert result["type"] == expected
    assert result["confidence"] == "高"
    assert result["sample_days"] == 30


def test_classification_strict_threshold():
    data = {
        "2025-01": {
            "load_array": np.array([[100.0, 80.0, 75.0]])
        }
    }

    result = quality._classify_consumer_type(data)

    # (100 + 80 + 75) / 3 / 100 == 0.85
    assert result["load_factor"] == 0.85
    assert result["type"] == "双班制"


def test_extreme_days():
    data = {
        "2025-01": {
            "load_array": np.array(
                [[i, i + 1, i + 2] for i in range(10)]
            ),
            "date_labels": [f"d{i}" for i in range(10)],
        }
    }

    result = quality._extreme_day_analysis(data)

    assert len(result["top_high"]) == 5
    assert len(result["top_low"]) == 5
    assert result["top_high"][0] == (11.0, "d9")
    assert result["top_low"][0] == (0.0, "d0")


def test_demand_characteristics():
    data = {
        "2025-01": {
            "load_array": np.array(
                [[100.0], [200.0], [300.0], [400.0], [500.0]]
            )
        }
    }

    result = quality._analyze_demand_characteristics(
        data,
        transformer_capacity=1000,
    )

    assert result == {
        "max_demand": 500.0,
        "p95_demand": 480.0,
        "reducible": 20.0,
        "utilization": 50.0,
    }


def test_load_trend():
    data = {
        "2025-01": {"load_array": np.array([[100.0]])},
        "2025-02": {"load_array": np.array([[110.0]])},
        "2025-03": {"load_array": np.array([[120.0]])},
    }

    result = quality._decompose_load_trend(data)

    assert result["growth_rate"] == 109.1
    assert result["r_squared"] == 1.0


def test_load_trend_insufficient_months():
    assert quality._decompose_load_trend({}) == {
        "growth_rate": 0,
        "r_squared": 0,
    }


# ----------------------------------------------------------------------
# B1-07
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "2026-10-01",
        "2026/10/01",
        "2026.10.01",
        "2026 10 01",
        "20261001",
        "2026年10月1日",
    ],
)
def test_flexible_date(text):
    assert time_fit._parse_date_flexible(text) == date(2026, 10, 1)


def test_flexible_yearless_date():
    assert time_fit._parse_date_flexible("10-01") == date(
        datetime.now().year,
        10,
        1,
    )


def test_invalid_date():
    assert time_fit._parse_date_flexible("20260230") is None
    assert time_fit._get_day_type("invalid") == "weekday"


def test_time_normalize():
    assert time_fit._normalize_fullwidth_chars(" １２：３０ ") == "12:30"
    assert time_fit._normalize_time_key("９点１５分") == "9:15"
    assert time_fit._normalize_time_key("９点") == "9:00"


def test_weekday_without_holiday_dependency():
    assert time_fit._get_day_type("2025-01-04") == "weekend"
    assert time_fit._get_day_type("2025-01-06") == "weekday"


def test_24h_belong_roundtrip():
    previous = time_fit._get_24h_belong()

    try:
        time_fit._set_24h_belong(True)
        assert time_fit._get_24h_belong() is True

        time_fit._set_24h_belong(False)
        assert time_fit._get_24h_belong() is False
    finally:
        time_fit._set_24h_belong(previous)


# ----------------------------------------------------------------------
# B2-01
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("charge", "charge"),
        ("valley", "charge"),
        ("deep_valley", "charge"),
        ("深谷", "charge"),
        ("低谷", "charge"),
        ("充电(低谷)", "charge"),
        ("peak", "discharge"),
        ("sharp_peak", "discharge"),
        ("尖峰", "discharge"),
        ("高峰", "discharge"),
        ("放电(高峰)", "discharge"),
        ("flat", "flat"),
        ("平段", "平段"),
    ],
)
def test_period_vocabulary(raw, expected):
    assert periods._canon_period_type(raw) == expected


def test_period_mixed_formats():
    result = periods._normalize_periods(
        [
            {"start": 0, "end": 8, "type": "valley"},
            ("08:00", "11:30", "flat"),
            ["11:30", "14:00", "peak"],
        ]
    )

    assert result == [
        {"start": 0.0, "end": 8.0, "type": "charge"},
        {"start": 8.0, "end": 11.5, "type": "flat"},
        {"start": 11.5, "end": 14.0, "type": "discharge"},
    ]


def test_seasonal_input_rejected_by_algorithm_layer():
    with pytest.raises(ValueError, match="分层"):
        periods._normalize_periods(
            [((1, 2), [(0, 8, "valley")])]
        )


def test_overnight_split():
    result = periods._expand_overnight(
        [(22, 8, "valley")]
    )

    assert result == [
        {"start": 22.0, "end": 24.0, "type": "charge"},
        {"start": 0.0, "end": 8.0, "type": "charge"},
    ]


def test_period_adjacent_valid():
    assert periods._valid_periods(
        [(0, 8, "valley"), (8, 24, "peak")]
    ) == (True, "", [])


def test_period_conflicts():
    valid, message, conflicts = periods._valid_periods(
        [(22, 8, "valley"), (7, 10, "peak")]
    )

    assert valid is False
    assert "时段重叠" in message
    assert len(conflicts) == 1


def test_period_zero_length():
    valid, message, _ = periods._valid_periods(
        [(8, 8, "peak")]
    )

    assert not valid
    assert "零时长" in message


def test_period_out_of_bounds():
    valid, message, _ = periods._valid_periods(
        [(-1, 8, "valley")]
    )

    assert not valid
    assert "越界" in message


def test_empty_periods_valid():
    assert periods._valid_periods([]) == (True, "", [])


# ----------------------------------------------------------------------
# B2-02 / B2-03
# ----------------------------------------------------------------------


def test_builtin_tariff_inventory():
    expected = {
        "浙江", "江苏", "安徽", "上海", "福建",
        "广东", "广西", "海南",
        "山东", "北京", "天津", "河北", "山西", "蒙东", "蒙西",
        "河南", "湖南", "湖北", "江西",
        "四川", "重庆", "云南", "贵州", "西藏",
        "陕西", "甘肃", "青海", "宁夏", "新疆",
        "辽宁", "吉林", "黑龙江",
    }

    db = tariff_data.PROVINCE_TARIFF_DB

    assert set(db) == expected
    assert len(db) == 32

    for province, item in db.items():
        assert {
            "peak",
            "valley",
            "flat",
            "demand",
            "periods",
            "mode",
            "note",
        } <= set(item), province

        assert tariff._validate_tariff_periods(
            item["periods"]
        ), province


def test_builtin_month_coverage():
    for province, item in tariff_data.PROVINCE_TARIFF_DB.items():
        raw = item["periods"]

        if not periods._is_seasonal_periods(raw):
            continue

        months = [
            month
            for month_group, _ in raw
            for month in month_group
        ]

        assert sorted(months) == list(range(1, 13)), province


def test_builtin_regions_independent():
    db = tariff_data.PROVINCE_TARIFF_DB

    assert db["广西"]["periods"] is not db["海南"]["periods"]
    assert db["辽宁"]["periods"] is not db["吉林"]["periods"]


def test_province_default_month(isolated_tariff_db):
    assert tariff.tariff_to_strategy(
        "浙江"
    ) == tariff.tariff_to_strategy("浙江", 1)


def test_zhejiang_strategy(isolated_tariff_db):
    assert tariff.tariff_to_strategy("浙江", 3) == [
        (0, 8, "charge"),
        (8, 11, "charge"),
        (11, 14, "charge"),
        (14, 16, "charge"),
        (16, 23, "discharge"),
        (23, 24, "charge"),
    ]


def test_jiangsu_flat_assignment(isolated_tariff_db):
    strategy = tariff.tariff_to_strategy("江苏", 7)

    assert (6, 11, "charge") in strategy
    assert (13, 14, "discharge") in strategy
    assert (22, 24, "discharge") in strategy


def test_hebei_deep_valley(isolated_tariff_db):
    assert (12, 15, "charge") in tariff.tariff_to_strategy(
        "河北",
        1,
    )


def test_sichuan_overnight_flat_assignment(isolated_tariff_db):
    strategy = tariff.tariff_to_strategy("四川", 7)

    assert (23, 24, "discharge") in strategy
    assert (0, 1, "charge") in strategy


def test_sichuan_overnight_valley(isolated_tariff_db):
    strategy = tariff.tariff_to_strategy("四川", 3)

    assert (22, 24, "charge") in strategy
    assert (0, 8, "charge") in strategy


def test_anhui_no_duplicate_valley_hour(isolated_tariff_db):
    # v3.2.31fix: 删除安徽两组尾部的 (23,24,V)（已被 23→6 的跨夜谷段覆盖），不再重复计 1 小时。
    strategy = tariff.tariff_to_strategy("安徽", 3)

    assert strategy.count((23, 24, "charge")) == 1
    # 全天 24 小时恰好覆盖一次（跨夜段按 24-s+e 展开）
    hours = sum((e - s) if e > s else (24 - s + e) for s, e, _ in strategy)
    assert hours == 24


def test_unknown_province(isolated_tariff_db):
    assert tariff.tariff_to_strategy("不存在的省份") == []


def test_all_province_presets(isolated_tariff_db):
    presets = tariff.get_province_presets(6)

    assert len(presets) == 32
    assert all(presets.values())


@pytest.mark.parametrize(
    ("age", "expected"),
    [
        (0, (False, False)),
        (90, (False, False)),
        (91, (True, False)),
        (180, (True, False)),
        (181, (True, True)),
    ],
)
def test_tariff_freshness(
    isolated_tariff_db,
    monkeypatch,
    age,
    expected,
):
    updated = datetime.now() - timedelta(days=age)

    monkeypatch.setattr(
        tariff,
        "TARIFF_DB_LAST_UPDATED",
        updated.strftime("%Y-%m-%d"),
    )

    warned, stale, _ = tariff.check_tariff_db_freshness()

    assert (warned, stale) == expected


def test_tariff_invalid_date(
    isolated_tariff_db,
    monkeypatch,
):
    monkeypatch.setattr(
        tariff,
        "TARIFF_DB_LAST_UPDATED",
        "bad-date",
    )

    assert tariff.check_tariff_db_freshness() == (
        False,
        False,
        "",
    )


def test_external_tariff_json_seasonal(
    isolated_tariff_db,
    tmp_path,
):
    path = tmp_path / "price_strategies.json"

    path.write_text(
        json.dumps(
            {
                "_metadata": {"updated": "2026-08-01"},
                "测试省": {
                    "peak": 1.2,
                    "flat": 0.6,
                    "valley": 0.2,
                    "periods": [
                        [[1, 2], [[0, 8, "valley"]]],
                        [[7, 8], [[8, 12, "peak"]]],
                    ],
                    "mode": "两充两放",
                },
                "无效省": {
                    "periods": [],
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    assert tariff._load_external_tariff_db([path])

    assert tariff.TARIFF_DB_LAST_UPDATED == "2026-08-01"

    assert tariff.tariff_to_strategy("测试省", 7) == [
        (8, 12, "discharge")
    ]

    assert "无效省" not in tariff.PROVINCE_TARIFF_DB


def test_invalid_mixed_tariff_periods():
    assert not tariff._validate_tariff_periods([])
    assert not tariff._validate_tariff_periods(
        [
            [0, 8, "valley"],
            [[1, 2], [[8, 12, "peak"]]],
        ]
    )


def test_market_json_import(isolated_tariff_db, tmp_path):
    path = tmp_path / "market.json"

    path.write_text(
        json.dumps(
            {
                "province": "市场测试",
                "peak": 1.5,
                "flat": 0.6,
                "valley": 0.1,
                "periods": [[0, 8, "valley"]],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result = tariff.import_market_prices(str(path))

    assert result["format"] == "json"
    assert result["province"] == "市场测试"
    assert tariff.PROVINCE_TARIFF_DB["市场测试"]["peak"] == 1.5


def test_market_import_atomic_failure(
    isolated_tariff_db,
    tmp_path,
):
    previous = copy.deepcopy(tariff.PROVINCE_TARIFF_DB)

    path = tmp_path / "broken.json"

    path.write_text(
        json.dumps(
            [
                {"province": "浙江", "peak": 999},
                None,
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result = tariff.import_market_prices(str(path))

    assert "error" in result
    assert tariff.PROVINCE_TARIFF_DB == previous


def test_market_csv_curve(isolated_tariff_db, tmp_path):
    path = tmp_path / "custom_curve.csv"

    path.write_text(
        "hour,price\n"
        "0,0.1\n"
        "1,0.3\n"
        "2,0.7\n"
        "3,1.3\n",
        encoding="utf-8",
    )

    result = tariff.import_market_prices(str(path))

    assert result == {
        "province": "custom_curve",
        "format": "csv_curve",
    }

    info = tariff.PROVINCE_TARIFF_DB["custom_curve"]

    assert info["peak"] == 1.3
    assert info["valley"] == 0.1
    assert info["flat"] == pytest.approx(0.5)
    assert info["demand"] == 25
    assert len(info["periods"]) == 6


def test_market_csv_province(isolated_tariff_db, tmp_path):
    path = tmp_path / "provinces.csv"

    path.write_text(
        "province,peak,valley,flat,mode,note\n"
        "市场A,1.4,0.2,0.7,两充两放,测试\n",
        encoding="utf-8",
    )

    result = tariff.import_market_prices(str(path))

    assert result == {"count": 1, "format": "csv"}
    assert tariff.PROVINCE_TARIFF_DB["市场A"]["peak"] == 1.4


# ----------------------------------------------------------------------
# B3-01 / B3-02
# ----------------------------------------------------------------------


def test_empty_fit_metadata():
    curves, meta = fit.compute_fitted_curves(None)

    assert curves == []

    assert meta == {
        "algorithm": "none",
        "weights": [],
        "silhouette": None,
        "dbi": None,
        "best_k": None,
        "warnings": [],
        "n_days": 0,
    }


def test_none_algorithm_ignores_input(load_matrix):
    curves, meta = fit.compute_fitted_curves(
        load_matrix,
        algorithm="none",
    )

    assert curves == []
    assert meta["n_days"] == 0


def test_all_nan_fit_empty():
    arr = np.full((10, 24), np.nan)

    curves, meta = fit.compute_fitted_curves(
        arr,
        algorithm="kmedoids",
    )

    assert curves == []
    assert meta["n_days"] == 0


def test_percentile_fit():
    arr = np.array(
        [
            [1.0, 10.0],
            [2.0, 20.0],
            [3.0, 30.0],
            [4.0, 40.0],
            [5.0, 50.0],
        ]
    )

    curves, meta = fit.compute_fitted_curves(
        arr,
        algorithm="percentile",
    )

    assert len(curves) == 2

    np.testing.assert_allclose(curves[0][0], [3, 30])
    np.testing.assert_allclose(curves[1][0], [4.6, 46])

    assert curves[0][1] == "P50 中位数日"
    assert curves[1][1] == "P90 上包络"
    assert meta["weights"] == [0.5, 0.5]


def test_percentile_50_only(load_matrix):
    curves, meta = fit.compute_fitted_curves(
        load_matrix,
        algorithm="percentile",
        fit_percentile=50,
    )

    assert len(curves) == 1
    assert meta["weights"] == [1.0]


def test_nan_column_removed_in_fit(load_matrix):
    arr = load_matrix.copy()
    arr[:, 4] = np.nan

    curves, meta = fit.compute_fitted_curves(
        arr,
        algorithm="percentile",
    )

    assert meta["n_days"] == 30
    # 全 NaN 列不参与拟合，但结果要放回原列位置（24 点），第 4 列为 NaN
    assert len(curves[0][0]) == 24
    assert np.isnan(curves[0][0][4])
    assert not np.isnan(curves[0][0][5])


def test_kmedoids_real_curves_and_determinism(load_matrix):
    first = fit._fit_kmedoids(load_matrix, k=3)
    second = fit._fit_kmedoids(load_matrix, k=3)

    assert len(first) == 3

    for (a, label_a), (b, label_b) in zip(
        first,
        second,
        strict=True,
    ):
        np.testing.assert_array_equal(a, b)
        assert label_a == label_b

        assert any(
            np.array_equal(a, row)
            for row in load_matrix
        )


def test_kmedoids_metadata(load_matrix):
    curves, meta = fit.compute_fitted_curves(
        load_matrix,
        algorithm="kmedoids",
        fit_n_clusters=3,
    )

    assert len(curves) == 3
    assert meta["best_k"] == 3
    assert meta["weights"] == [1 / 3] * 3

    assert -1 <= meta["silhouette"] <= 1
    assert meta["dbi"] >= 0
    assert meta["warnings"] == []


def test_kmedoids_small_sample_guard(load_matrix):
    curves, meta = fit.compute_fitted_curves(
        load_matrix[:4],
        algorithm="kmedoids",
        fit_n_clusters=6,
    )

    assert len(curves) == 1
    assert meta["best_k"] == 1

    assert any(
        "自动降至 1" in text
        for text in meta["warnings"]
    )


def test_gmm_fit_and_input_preserved(load_matrix):
    original = load_matrix.copy()

    curves, meta = fit.compute_fitted_curves(
        load_matrix,
        algorithm="gmm",
        fit_n_clusters=3,
    )

    assert len(curves) == 3
    assert meta["best_k"] == 3
    assert sum(meta["weights"]) == pytest.approx(1.0)

    assert all(
        curve.shape == (24,)
        for curve, _ in curves
    )

    np.testing.assert_array_equal(load_matrix, original)


def test_gmm_single_component(load_matrix):
    curves, meta = fit.compute_fitted_curves(
        load_matrix[:5],
        algorithm="gmm",
    )

    assert len(curves) == 1
    assert curves[0][1] == "GMM 均值"
    assert meta["best_k"] == 1
    assert meta["weights"] == [1.0]


def test_gmm_weight_label_normalization():
    curves = [
        (np.zeros(2), "GMM 分量1 (33%)"),
        (np.zeros(2), "GMM 分量2 (33%)"),
        (np.zeros(2), "GMM 分量3 (33%)"),
    ]

    weights = fit._gmm_component_weights_from_labels(
        np.zeros((10, 2)),
        curves,
    )

    np.testing.assert_allclose(weights, [1 / 3] * 3)


def test_svd_reconstruction(load_matrix):
    curves, meta = fit.compute_fitted_curves(
        load_matrix,
        algorithm="svd",
        fit_n_components=2,
    )

    assert len(curves) == 2
    assert curves[0][1].startswith("SVD PC1")
    assert "2成分" in curves[1][1]
    assert meta["weights"] == [0.5, 0.5]

    np.testing.assert_allclose(
        curves[1][0],
        np.mean(load_matrix, axis=0),
        atol=1e-9,
    )


def test_dtw_distance():
    a = np.array([0.0, 1.0, 2.0])
    b = np.array([0.0, 1.0, 1.0, 2.0])

    assert fit._dtw_distance(a, a) == 0
    assert fit._dtw_distance(a, b) == 0
    assert fit._dtw_distance(b, a) == 0


def test_dtw_known_cost():
    assert fit._dtw_distance(
        np.array([1.0, 2.0]),
        np.array([1.0, 4.0]),
        window=0,
    ) == pytest.approx(2.0)


@pytest.mark.parametrize(
    "algorithm",
    ["dtw_kmedoids", "ahc_dtw"],
)
def test_dtw_algorithms(load_matrix, algorithm):
    arr = load_matrix[::3, :12]

    curves, meta = fit.compute_fitted_curves(
        arr,
        algorithm=algorithm,
        fit_n_clusters=2,
    )

    assert curves
    assert len(curves) <= 2
    assert meta["best_k"] is None
    assert meta["silhouette"] is None
    assert meta["dbi"] is None
    assert sum(meta["weights"]) == pytest.approx(1.0)


def test_ahc_nan_does_not_mutate_input(load_matrix):
    arr = load_matrix[:10, :8].copy()
    arr[0, 2] = np.nan
    original = arr.copy()

    result = fit._fit_ahc_dtw(arr, k=2)

    assert result

    np.testing.assert_allclose(
        arr,
        original,
        equal_nan=True,
    )


@pytest.mark.parametrize(
    "n_days",
    [201, 250, 365, 399, 400, 401, 800],
)
def test_dtw_downsample_progress(n_days):
    step = fit._downsample_step(n_days)

    assert step > 1
    assert len(range(0, n_days, step)) < n_days


def test_dtw_201_days_recursion_regression(monkeypatch):
    arr = np.arange(201 * 2, dtype=float).reshape(201, 2)

    seen = []

    def fake_distance_matrix(sample, window):
        seen.append(len(sample))
        return fit._euclidean_distance_matrix(sample)

    monkeypatch.setattr(
        fit,
        "_dtw_distance_matrix",
        fake_distance_matrix,
    )

    curves = fit._fit_dtw_kmedoids(
        arr,
        k=2,
        max_iter=3,
    )

    assert curves
    assert seen == [101]
    assert all("降采样" in label for _, label in curves)


def test_greedy_ahc_fallback():
    arr = np.array(
        [[0.0], [1.0], [100.0], [101.0]]
    )

    distances = fit._euclidean_distance_matrix(arr)
    labels = fit._greedy_ahc_labels(distances, 2)

    assert labels[0] == labels[1]
    assert labels[2] == labels[3]
    assert labels[0] != labels[2]


def test_silhouette_known_values():
    arr = np.array(
        [[0.0], [1.0], [10.0], [11.0]]
    )

    labels = np.array([0, 0, 1, 1])

    expected = (
        (10.5 - 1) / 10.5
        + (9.5 - 1) / 9.5
        + (9.5 - 1) / 9.5
        + (10.5 - 1) / 10.5
    ) / 4

    assert fit._silhouette_score(
        arr,
        labels,
    ) == pytest.approx(expected)


def test_dbi_known_values():
    arr = np.array(
        [[0.0], [1.0], [10.0], [11.0]]
    )

    labels = np.array([0, 0, 1, 1])

    assert fit._davies_bouldin_index(
        arr,
        labels,
    ) == pytest.approx(0.1)


def test_one_cluster_metrics():
    arr = np.array([[0.0], [1.0], [2.0]])
    labels = np.array([0, 0, 0])

    assert fit._silhouette_score(arr, labels) == 0.0
    assert fit._davies_bouldin_index(arr, labels) == 0.0


@pytest.mark.parametrize("metric", ["silhouette", "dbi"])
def test_auto_select_k(load_matrix, metric):
    best_k, scores = fit._auto_select_k(
        load_matrix,
        max_k=5,
        algorithm="kmedoids",
        metric=metric,
    )

    assert set(scores) == {2, 3, 4, 5}
    assert 2 <= best_k <= 5

    if metric == "silhouette":
        assert scores[best_k] == max(scores.values())
    else:
        assert scores[best_k] == min(scores.values())


def test_auto_select_k_insufficient_data():
    arr = np.ones((2, 24))

    assert fit._auto_select_k(arr) == (2, {})


def test_compute_fits_independent_cubic():
    x = np.arange(12, dtype=float)
    y = np.tile(x ** 3, (3, 1))

    result = fit._compute_fits(x, y, ["poly3"])

    assert "poly3" in result
    assert "poly2" not in result
    assert "moving_avg" in result

    np.testing.assert_allclose(
        result["poly3"][0],
        x ** 3,
        atol=1e-8,
    )


def test_compute_fits_legacy_moving_avg_trigger():
    x = np.arange(12, dtype=float)
    y = np.tile(x, (3, 1))

    result = fit._compute_fits(x, y, ["moving_avg"])

    assert "moving_avg" not in result


def test_unknown_fit_algorithm(load_matrix):
    curves, meta = fit.compute_fitted_curves(
        load_matrix,
        algorithm="not_existing",
    )

    assert curves == []
    assert meta["algorithm"] == "not_existing"
    assert meta["n_days"] == len(load_matrix)


# ----------------------------------------------------------------------
# B3-04
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0001-01", "01"),
        ("1900-06", "06"),
        ("2025-03", "2025-03"),
        ("", ""),
    ],
)
def test_clean_fabricated_year(raw, expected):
    assert naming._clean_fabricated_year(raw) == expected


def test_default_title():
    ctx = {
        "table_no": "A01",
        "asset": "资产A",
        "year_month": "1900-06",
    }

    assert naming.generate_default_title(ctx) == (
        "表号A01_资产A_06"
    )


def test_title_template():
    ctx = {
        "table_no": "001",
        "asset": "A",
        "year_month": "2025-05",
        "sheet": "Sheet1",
    }

    result = naming.parse_title_template(
        "{year_month}_{table_no}_{asset}_{sheet}",
        ctx,
    )

    assert result == "2025-05_001_A_Sheet1"


def test_generate_filename():
    result = naming.generate_filename(
        "{asset}_{year_month}",
        {"asset": "A", "year_month": "2025-03"},
        ext=".svg",
    )

    assert result == "A_2025-03.svg"


# ----------------------------------------------------------------------
# B3-03
# ----------------------------------------------------------------------


def test_plot_options_roundtrip():
    from pro_max.analysis.curve_plot import PlotOptions

    opts = PlotOptions.from_dict(
        {
            "show_daily": False,
            "fit_algorithm": "gmm",
            "fit_n_clusters": 4,
            "unknown_future_field": True,
        }
    )

    data = opts.to_dict()

    assert data["show_daily"] is False
    assert data["fit_algorithm"] == "gmm"
    assert data["fit_n_clusters"] == 4
    assert data["fit_percentile"] == 90.0
    assert data["fit_n_components"] == 0.90
    assert "unknown_future_field" not in data


def test_plot_options_mutable_defaults():
    from pro_max.analysis.curve_plot import PlotOptions

    first = PlotOptions()
    second = PlotOptions()

    first.fit_types.append("poly2")

    assert second.fit_types == []


def test_existing_plot_backend_contract():
    from pro_max.analysis import curve_plot

    backend = curve_plot._plot_backend()

    assert callable(backend._draw_curves_core)
    assert callable(backend._plot_curves)


def test_plot_wrapper_passes_options(monkeypatch, load_matrix):
    from pro_max.analysis import curve_plot

    received = {}

    class Backend:
        @staticmethod
        def _draw_curves_core(*args, **kwargs):
            received.update(kwargs)
            return "drawn"

    monkeypatch.setattr(
        curve_plot,
        "_plot_backend",
        lambda: Backend,
    )

    result = curve_plot._draw_curves_core(
        None,
        ["2025-01-01"],
        load_matrix[:1],
        list(range(24)),
        "test",
        opts={"show_avg": False},
        periods=[(0, 8, "charge")],
    )

    assert result == "drawn"
    assert received["opts"] == {"show_avg": False}
    assert received["periods"] == [(0, 8, "charge")]


def test_plot_export_cancelled(tmp_path, load_matrix):
    import matplotlib

    matplotlib.use("Agg", force=True)

    from pro_max.analysis.curve_plot import _plot_curves

    cancel = threading.Event()
    cancel.set()

    outpath = tmp_path / "cancelled.png"

    result = _plot_curves(
        ["2025-01-01"],
        load_matrix[:1],
        [f"{h:02d}:00" for h in range(24)],
        "cancel test",
        str(outpath),
        cancel_event=cancel,
    )

    assert result is False
    assert not outpath.exists()


def test_plot_export_png(tmp_path, load_matrix):
    import matplotlib

    matplotlib.use("Agg", force=True)

    from pro_max.analysis.curve_plot import _plot_curves

    outpath = tmp_path / "load.png"

    result = _plot_curves(
        ["2025-01-01", "2025-01-02"],
        load_matrix[:2],
        [f"{h:02d}:00" for h in range(24)],
        "load",
        str(outpath),
        opts={
            "show_daily": True,
            "show_avg": True,
            "enable_fit_overlay": True,
            "fit_algorithm": "percentile",
        },
    )

    assert result is True
    assert outpath.is_file()
    assert outpath.stat().st_size > 100

    assert outpath.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
