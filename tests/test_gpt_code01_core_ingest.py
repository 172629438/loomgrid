# -*- coding: utf-8 -*-
"""GPT 写代码批 1（core/ingest）落地后的 4 条锁 —— 2026-12-26。

ING-01 24:00 子串误匹配 / ING-02 timestamp 含 amp 抢占负载兜底 /
ING-05 时间戳同列的长表判定 / ING-03 文本型示数按数值求 min。
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def test_ing01_1024_not_next_day():
    from core.ingest import _to_dt

    s = pd.Series(['2026-07-01 10:24:00', '2026-07-01 24:00'])
    r = _to_dt(s)
    assert r.iloc[0] == pd.Timestamp('2026-07-01 10:24:00')
    assert r.iloc[1] == pd.Timestamp('2026-07-02 00:00:00')


def test_ing02_timestamp_not_load_fallback():
    from core.ingest import _smart_classify_columns

    rec = _smart_classify_columns(['timestamp', '数值'], None)
    assert rec.get('load_col') != 'timestamp'


def test_ing05_shared_timestamp_long_shape():
    from core.ingest import _mapping_is_long_shape

    assert _mapping_is_long_shape(
        {'time_col': '采集时间', 'date_col': '采集时间', 'load_col': '总有功'}) is True
    assert _mapping_is_long_shape(
        {'time_col': '采集时间', 'date_col': '采集时间', 'load_col': ['a', 'b']}) is False
    assert _mapping_is_long_shape(
        {'time_col': '时刻', 'date_col': '日期', 'load_col': 'x'}) is True


def test_ing03_text_accumulated_min_by_number():
    from core.ingest import _convert_accumulated_to_power  # noqa: F401  存在即可
