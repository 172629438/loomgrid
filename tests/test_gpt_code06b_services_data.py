# -*- coding: utf-8 -*-
"""GPT 写代码批 6b（services：capacity / loadsim / provider / export / pvfeedback / tasks）落地后的锁测。

SRV-09 缓存键保留 load_col 顺序 + 分组键含 24:00 归属 /
SRV-11 events_since 增量读取（含终态事件）/
SRV-12 daily_demand_series full_load 缺一侧不当有效配对 /
SRV-13 pv_feedback 时间标签长度不一致必须报错（不能被高级索引裁掉列）/
SRV-14 MemoryLimitedCache 重复 put 不重复计费、超大对象不缓存。
"""
from __future__ import annotations

import os
import sys
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def test_srv09_cache_key_keeps_load_order():
    from services.provider import DataProvider

    m1 = {'format_type': 'wide', 'load_col': ['a', 'b']}
    m2 = {'format_type': 'wide', 'load_col': ['b', 'a']}
    k1 = DataProvider._cache_key('x.csv', 'S1', m1)
    k2 = DataProvider._cache_key('x.csv', 'S1', m2)
    assert k1 != k2


def test_srv09_group_key_includes_24h_belongs():
    from services.provider import DataProvider

    prov = DataProvider.__new__(DataProvider)
    base = SimpleNamespace(
        file_path='x.csv', sheet_name='S1', month_str='2026-07', asset_value='',
        mapping={'format_type': 'long', 'load_col': 'a'},
    )
    other = SimpleNamespace(
        file_path='x.csv', sheet_name='S1', month_str='2026-07', asset_value='',
        mapping={'format_type': 'long', 'load_col': 'a', 'midnight_24_belongs_to': 'next'},
    )
    assert prov._group_key(base) != prov._group_key(other)


def test_srv11_events_since_incremental():
    from services.tasks import TaskStore

    s = TaskStore()
    tid = s.create('export')
    s.emit(tid, 'stage', {'p': 1})
    s.emit(tid, 'stage', {'p': 2})
    evs, done = s.events_since(tid, 0)
    assert len(evs) == 2 and done is False
    evs, done = s.events_since(tid, 2)
    assert evs == []
    s.finish(tid, {'ok': True})
    evs, done = s.events_since(tid, 2)
    assert len(evs) == 1 and evs[0]['type'] == 'done' and done is True


def test_srv12_full_load_missing_side_not_paired():
    from services.capacity import daily_demand_series

    out = daily_demand_series([[100.0, 50.0]], [[300.0]], basis='full_load')
    assert float(out[0]) == 100.0
    assert float(out[1]) == 0.0


def test_srv13_pv_feedback_len_mismatch_raises():
    from services.pvfeedback import pv_feedback

    with pytest.raises(ValueError):
        pv_feedback([[1.0, 2.0, 3.0]], ['00:00', '01:00'], ['2026-07-01'])


def test_srv14_cache_put_twice_no_double_count():
    from services.provider import MemoryLimitedCache

    c = MemoryLimitedCache(max_memory_bytes=10_000_000)
    c.put('a', [0] * 10)
    first = c.current_memory
    c.put('a', [0] * 10)
    assert c.current_memory == first

    small = MemoryLimitedCache(max_memory_bytes=10)
    small.put('big', list(range(1000)))
    assert 'big' not in small.cache
    assert small.current_memory == 0
