# -*- coding: utf-8 -*-
"""v2.3.34 / v3.2.5fix(P1): 转置宽表检测误判回归。

原逻辑在「日期列 + 96 个 HH:MM 时间列」的普通宽表上会被判成 wide_transposed：
- 时间列 '00:00' 的整数负荷值 0 / 1000 / 2000 经 _normalize_time_column_name
  会变成 '0' / '10:00' / '20:00'，被 _parse_min 判为有效时刻（valid_ratio = 1.0）；
- pd.to_datetime('00:15') 能成功（自动补当天日期）→ 96 个时刻列名全被当成日期列。
修复：日期列候选扫描时，先排除纯时刻列名（re.fullmatch HH:MM[:SS]）。

两处实现都要覆盖：
- core.ingest._detect_transposed_wide（Pro 用 / Pro Max 的 MappingDialog 也走它）
- pro_max.analysis.ultra_ingest_extra._detect_transposed_wide（Ultra 原版）
"""
import pandas as pd
import pytest

from core.ingest import _detect_transposed_wide as _detect_core
from pro_max.analysis.ultra_ingest_extra import _detect_transposed_wide as _detect_ultra

_DETECTORS = [_detect_ultra, _detect_core]


def _time_points():
    return [
        f"{minute // 60:02d}:{minute % 60:02d}"
        for minute in range(0, 24 * 60, 15)
    ]


@pytest.mark.parametrize("detector", _DETECTORS)
def test_normal_wide_not_detected_as_transposed(detector):
    """T1：普通宽表（日期列 + 96 个 HH:MM 列，数值 0/1000/2000）不得误判转置。"""
    points = _time_points()
    df = pd.DataFrame(
        [
            [f"2026-07-{day + 1:02d}"] + [day * 1000 + point for point in range(96)]
            for day in range(3)
        ],
        columns=["日期"] + points,
    )
    assert df.shape == (3, 97)
    assert detector(df, list(df.columns), max_sample=100) is None


@pytest.mark.parametrize("detector", _DETECTORS)
def test_real_transposed_wide(detector):
    """T2：真正的转置宽表（第一列时刻、列名是日期）仍要识别出来。"""
    points = _time_points()
    dates = ["2026-07-01", "2026-07-02", "2026-07-03"]
    df = pd.DataFrame({
        "时刻": points,
        dates[0]: list(range(96)),
        dates[1]: list(range(1000, 1096)),
        dates[2]: list(range(2000, 2096)),
    })
    result = detector(df, list(df.columns), max_sample=100)
    assert result is not None
    assert result["transpose"] is True
    assert result["time_col"] == "时刻"
    assert result["date_cols"] == dates


@pytest.mark.parametrize("detector", _DETECTORS)
def test_transposed_wide_numeric_hhmm(detector):
    """T3：HHMM 纯数字时刻的转置宽表兼容性（防止修 T1 时把数字时刻一并毙了）。

    用整天的 96 点 HHMM（0000..2345）：core 版还有「跨度≥12小时」的硬门槛，
    只给 8 个点(1.75h) 会被挡——那是另一条正确的护栏，不是回归。
    """
    vals = [int("%02d%02d" % (h, m)) for h in range(24) for m in (0, 15, 30, 45)]
    dates = ["2026-07-01", "2026-07-02"]
    df = pd.DataFrame({
        "时刻": vals,
        dates[0]: list(range(96)),
        dates[1]: list(range(1000, 1096)),
    })
    result = detector(df, list(df.columns), max_sample=100)
    assert result is not None
    assert result["transpose"] is True
    assert result["time_col"] == "时刻"
    assert result["date_cols"] == dates


@pytest.mark.parametrize("detector", _DETECTORS)
def test_long_table_not_detected_as_transposed(detector):
    """T4：日期 + 时间 + 负荷 三列长表不得被判成转置宽表。"""
    points = _time_points()
    df = pd.DataFrame({
        "日期": ["2026-07-01"] * 96,
        "时间": points,
        "负荷": list(range(1000, 1096)),
    })
    assert detector(df, list(df.columns), max_sample=100) is None
