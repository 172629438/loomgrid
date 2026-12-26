# -*- coding: utf-8 -*-
"""GPT 写代码批 5/6 里性能类条目的轻量对照 bench —— 2026-12-26。

对比「旧写法（回执里回的旧代码）」vs「落地后的现行实现」，只量这几条：
  SRV-15  export_csv 表头并集：list 成员查重 O(n·m) vs dict.fromkeys
  SRV-11  TaskStore.events_since：全表推导式 vs 切片
  SRV-14  MemoryLimitedCache：每次都 _sizeof(old_val) 深扫 vs _sizes 记账
  PLT-08  每日曲线降采样索引：循环里 linspace vs 共享索引

跑法：python tools/bench_gpt_code56.py
"""
from __future__ import annotations

import os
import sys
import time
from collections import OrderedDict

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _time(fn, repeat=3):
    best = float('inf')
    for _ in range(repeat):
        t0 = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t0)
    return best


# ── SRV-15 export_csv 表头并集 ───────────────────────────────
def bench_srv15():
    keys = ['c%02d' % i for i in range(30)]
    rows = [dict.fromkeys(keys, i) for i in range(3000)]

    def old():
        fields = []
        for r in rows:
            for k in r:
                if k not in fields:
                    fields.append(k)
        return fields

    def new():
        return list(dict.fromkeys(k for row in rows for k in row))

    return _time(old), _time(new)


# ── SRV-11 TaskStore.events_since ────────────────────────────
def bench_srv11():
    from services.tasks import TaskStore

    s = TaskStore()
    tid = s.create('bench')
    for i in range(5000):
        s.emit(tid, 'stage', {'i': i})
    t = s.get(tid)

    def old():
        return [e for e in t['events'] if e['seq'] > 4970]

    def new():
        return t['events'][4970:]

    return _time(old), _time(new)


# ── SRV-14 MemoryLimitedCache evict 扫描 ─────────────────────
class _OldCache:
    def __init__(self, max_memory_bytes):
        self.cache = OrderedDict()
        self.max_memory = max_memory_bytes
        self.current_memory = 0

    @staticmethod
    def _sizeof(obj):
        if isinstance(obj, pd.DataFrame):
            return obj.memory_usage(deep=True).sum()
        return sys.getsizeof(obj)

    def put(self, key, value):
        size = self._sizeof(value)
        while self.current_memory + size > self.max_memory and self.cache:
            oldest_key = next(iter(self.cache))
            old_val = self.cache.pop(oldest_key)
            self.current_memory -= self._sizeof(old_val)
        self.cache[key] = value
        self.current_memory += size


def bench_srv14():
    from services.provider import MemoryLimitedCache

    dfs = [pd.DataFrame({'a': np.arange(2000, dtype=float)}) for _ in range(60)]
    one_size = int(dfs[0].memory_usage(deep=True).sum())
    budget = one_size * 5

    def old():
        c = _OldCache(budget)
        for i, d in enumerate(dfs):
            c.put(i, d)

    def new():
        c = MemoryLimitedCache(max_memory_bytes=budget)
        for i, d in enumerate(dfs):
            c.put(i, d)

    return _time(old), _time(new)


# ── PLT-08 降采样索引共享 ────────────────────────────────────
def bench_plt08():
    n_days = 365
    n = 2880
    thresh = 500

    def old():
        for _ in range(n_days):
            np.linspace(0, n - 1, thresh, dtype=int)

    def new():
        from plotting.curves import _downsample_indices
        _downsample_indices(n, thresh)

    return _time(old), _time(new)


def main():
    rows = []
    for name, fn in [
        ('SRV-15 export_csv 表头并集（3000 行 × 30 列）', bench_srv15),
        ('SRV-11 events_since（5000 条事件，取尾部 30）', bench_srv11),
        ('SRV-14 MemoryLimitedCache（60 次 put，预算 5 个 DF）', bench_srv14),
        ('PLT-08 降采样索引（365 日 × 2880 点）', bench_plt08),
    ]:
        old_s, new_s = fn()
        speed = old_s / new_s if new_s > 0 else float('inf')
        rows.append((name, old_s, new_s, speed))
        print('%-46s old %8.2f ms  new %8.2f ms  x%.1f' % (
            name, old_s * 1000, new_s * 1000, speed))
    return rows


if __name__ == '__main__':
    main()
