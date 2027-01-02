# -*- coding: utf-8 -*-
"""G-13 接线：把 SimulationConfigDialog 的「确认」结果（configs）应用到 ProfessionalModel。

Ultra `_execute_simulation(configs)` 的非 UI 版：
configs = {year: {month: {"src": "7月", "strategy": "平均曲线|最大需量日保留|循环复制"}}}
→ 生成目标月的模拟负荷（天数 = 该月真实天数），写回 model.monthly_data 对应月份。
"""
from __future__ import annotations

import calendar
from dataclasses import replace

import numpy as np


def _src_month_number(text) -> int | None:
    try:
        return int(str(text).replace("月", "").strip())
    except Exception:
        return None


def _simulate_month(src_load: np.ndarray, target_days: int, strategy: str,
                    time_labels=None, date_labels=None) -> np.ndarray:
    n_src_days = src_load.shape[0]

    if strategy == "平均曲线":
        avg = np.nanmean(src_load, axis=0)
        return np.tile(avg, (target_days, 1))

    if strategy == "最大需量日保留":
        # Ultra 用「每日滑窗需量」排序取前 target_days 天。
        peaks = None
        try:
            from pro_max.analysis.demand import calc_sliding_window, load_array_to_series

            s = load_array_to_series(src_load, list(time_labels or []), list(date_labels or []))
            sw = calc_sliding_window(s, 15)
            per_day = sw.groupby(sw.index.date).max()
            if len(per_day):
                peaks = per_day.to_numpy(dtype=float)
        except Exception:
            peaks = None

        if peaks is None or len(peaks) != n_src_days:
            peaks = np.nanmax(src_load, axis=1)

        order = np.argsort(peaks)[::-1]
        idx = [order[i % n_src_days] for i in range(target_days)]
        return np.asarray(src_load[idx], dtype=float)

    # 循环复制
    idx = [i % n_src_days for i in range(target_days)]
    return np.asarray(src_load[idx], dtype=float)


def apply_simulation_configs(model, configs) -> int:
    """把 configs 应用到 model.monthly_data；返回改动月份数。"""
    if not configs:
        return 0

    # 目标月 → (year, month)
    targets = {}
    for year, month_cfg in (configs or {}).items():
        try:
            y = int(year)
        except Exception:
            continue
        for month_int in month_cfg or {}:
            try:
                targets[(y, int(month_int))] = month_cfg[month_int]
            except Exception:
                continue

    changed = 0

    for key, item in list(model.monthly_data.items()):
        try:
            y = int(str(item.month)[:4])
            m = int(str(item.month)[5:7])
        except Exception:
            continue

        cfg = targets.get((y, m))
        if not cfg:
            continue

        src_month = _src_month_number(cfg.get("src"))
        if src_month is None:
            continue

        # v3.2.31fix: 源月优先取同一年（原只看月份序号，跨年数据会取错年份）；
        # 没有同年源月再回落第一个同月。
        src_item = None
        _fallback = None
        for k2, it2 in model.monthly_data.items():
            try:
                if int(str(it2.month)[5:7]) != src_month:
                    continue
                if str(it2.month)[:4] == f"{y:04d}":
                    src_item = it2
                    break
                if _fallback is None:
                    _fallback = it2
            except Exception:
                continue
        if src_item is None:
            src_item = _fallback

        if src_item is None or src_item is item:
            continue

        src_load = np.asarray(src_item.load_array, dtype=float)
        if src_load.ndim != 2 or src_load.size == 0:
            continue

        target_days = calendar.monthrange(y, m)[1]
        sim = _simulate_month(
            src_load, target_days, str(cfg.get("strategy", "")),
            time_labels=src_item.time_labels,
            date_labels=src_item.date_labels,
        )

        # v3.2.31fix: 不原地改共享 MonthData（fork 子模型会污染父模型）——复制一份替换。
        model.monthly_data[key] = replace(
            item,
            load_array=sim,
            date_labels=[
                "%04d-%02d-%02d" % (y, m, d + 1) for d in range(target_days)
            ],
            simulated=True,
        )
        changed += 1

    # v3.2.31fix: 改完月数据后让缓存失效（原由 bridge 侧手工调 invalidate）。
    if changed:
        _invalidate = getattr(model, "invalidate", None)
        if callable(_invalidate):
            _invalidate()

    return changed
