# -*- coding: utf-8 -*-
"""数据格式矩阵（2026-12-26）实测出的自动识别修复回归。

长表首列叫「采集时间」（2026-07-01 00:00 这种日期+时间合在一列）时，
_smart_classify_columns 的 date_kw 认不到（它只认 日期/date/时间戳/timestamp），
导致 auto_mapping 返回 None → 整文件跳过。修复：date_kw 补 采集时间/记录时间/数据时间。
"""
from __future__ import annotations

import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def test_collect_time_column_recognized_as_date():
    from core.ingest import _smart_classify_columns

    cols = ['采集时间', '赵钢1#线十总降213#总有功']
    rec = _smart_classify_columns(cols, None)
    assert rec.get('date_col') == '采集时间'
    assert rec.get('time_col') == '采集时间'
    assert rec.get('load_col') == '赵钢1#线十总降213#总有功'


def test_date_word_still_wins_when_both_present():
    """日期 与 采集时间 同时在 → date_col 取先出现的列（setdefault，不打架）。"""
    from core.ingest import _smart_classify_columns

    cols = ['日期', '采集时间', '总有功功率']
    rec = _smart_classify_columns(cols, None)
    assert rec.get('date_col') == '日期'


def test_auto_mapping_hits_long_with_collect_time(tmp_path):
    from pro.pipeline.stages import auto_mapping, file_sheets

    df = pd.DataFrame({
        '采集时间': ['2026-07-01 00:00', '2026-07-01 00:15', '2026-07-01 00:30'],
        '有功功率': [10.0, 11.0, 12.0],
    })
    p = tmp_path / 'long_collect_time.csv'
    df.to_csv(p, index=False, encoding='utf-8')
    sheets = file_sheets(str(p)) or ['CSV文件']
    m = auto_mapping(str(p), sheets[0])
    assert m is not None
    assert m['date_col'] == '采集时间'
    assert m['time_col'] == '采集时间'
    assert list(m['load_col']) == ['有功功率']
