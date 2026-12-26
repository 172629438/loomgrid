# -*- coding: utf-8 -*-
"""GPT 写代码批 3（pro：pipeline/runner、stages、model/mapping）落地后的锁测 —— 2026-12-26。

ALP-03 列名复用不重复读表头 / ALP-05 带空格列名不被 strip 截断 /
ALP-06 best_match 大小写无关精确命中 / ALP-08 已取消的扫描不得再起线程池。
"""
from __future__ import annotations

import os
import sys
import threading

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _write_csv(tmp_path):
    fp = tmp_path / 'load.csv'
    pd.DataFrame({
        '日期': ['2026-07-01', '2026-07-02'],
        '时间': ['00:00', '00:00'],
        '负荷': [10.0, 20.0],
    }).to_csv(fp, index=False, encoding='utf-8-sig')
    return str(fp)


def test_alp03_auto_mapping_from_columns_matches_auto_mapping(tmp_path):
    """复用已读列名的推荐入口，结果必须与 auto_mapping 一致。"""
    from pro.pipeline import stages

    fp = _write_csv(tmp_path)
    cols = stages.columns_of(fp, 'CSV文件')
    assert cols, '临时 CSV 应能读出列名'
    m1 = stages.auto_mapping(fp, 'CSV文件')
    m2 = stages._auto_mapping_from_columns(fp, 'CSV文件', cols)
    assert m1 is not None
    assert m1 == m2


def test_alp05_whitespace_column_name_kept():
    """真实表头带空格时，result() 必须保留精确列名而不是 strip 掉。"""
    from pro.model.mapping import MappingState

    st = MappingState(['日期', ' 负荷 ', '时间'])
    st.form['format_type'] = 'long'
    st.form['date_col'] = '日期'
    st.form['load_col'] = ' 负荷 '
    st.form['time_col'] = '时间'
    r = st.result()
    assert r['load_col'] == [' 负荷 ']
    assert r['date_col'] == '日期'
    assert r['time_col'] == '时间'


def test_alp06_best_match_case_insensitive_exact():
    from pro.model.mapping import best_match

    col, score = best_match('load', ['loading', 'LOAD', 'other'])
    assert col == 'LOAD'
    assert score == 1.0
    # 没有精确命中时，仍返回最相似且过阈值的列
    col2, score2 = best_match('负荷', ['总有功', '负荷值'])
    assert col2 == '负荷值'
    assert 0 < score2 < 1.0


def test_alp08_scan_all_respects_pre_cancelled():
    """cancel_event 已置位时，scan_all 不应起线程池做任何扫描。"""
    from pro.pipeline import stages

    ev = threading.Event()
    ev.set()
    mappings = {
        'not_exists_%s.csv' % os.getpid(): {
            'sheets': {
                'CSV文件': {
                    'date_col': '日期', 'time_col': '时间', 'load_col': ['负荷'],
                    'format_type': 'long', 'header_row': 0, 'delimiter': ',',
                }
            }
        }
    }
    summaries, notes = stages.scan_all(mappings, cancel_event=ev)
    assert summaries == []
    assert notes == []
