# -*- coding: utf-8 -*-
# mypy: disable-error-code="no-redef"
# （上面这条：try/except 双向 import 是顶层直用模式的既定写法，不是真的重复定义）
"""
Tariff Periods & Price Series
=============================

分时电价时段的格式归一化、类型词表映射、分段合并、价格序列展开。

本文件由 LoomGrid 主程序剥离而来，保留原始逻辑，仅去除 GUI 依赖。
原始出处：负荷曲线批量生成Ultra.py v3.2

依赖：numpy / pandas
"""

from __future__ import annotations
try:  # v3.2.11: 重复 helper 已抽到 _common.py（3 份拷贝 → 1 份）
    from ._common import (  # noqa: F401
        PeriodType, LRUCache, TIME_CACHE, INVALID_MINUTES, MINUTES_PER_HOUR, MINUTES_PER_DAY,
        TIME_CACHE_MAXSIZE, _TIME_HHMM_RE, _TIME_T_SLOT_RE, _FULLWIDTH_TRANS_TABLE,
        _RE_TIME_CN_COLON, _RE_TIME_CN_HM, _RE_TIME_COLON_SUFFIX, _HHMM_RE_CACHED, _RE_AMPM,
        _normalize_time_key, _parse_min, _to_hour, _canon_period_type, _normalize_periods,
        _expand_overnight, _normalize_time_column_name,
    )
except ImportError:      # 顶层模块直用（examples / tests 的 sys.path 用法）
    from _common import (  # noqa: F401  # type: ignore[no-redef]
        PeriodType, LRUCache, TIME_CACHE, INVALID_MINUTES, MINUTES_PER_HOUR, MINUTES_PER_DAY,
        TIME_CACHE_MAXSIZE, _TIME_HHMM_RE, _TIME_T_SLOT_RE, _FULLWIDTH_TRANS_TABLE,
        _RE_TIME_CN_COLON, _RE_TIME_CN_HM, _RE_TIME_COLON_SUFFIX, _HHMM_RE_CACHED, _RE_AMPM,
        _normalize_time_key, _parse_min, _to_hour, _canon_period_type, _normalize_periods,
        _expand_overnight, _normalize_time_column_name,
    )
import numpy as np
import pandas as pd




def _validate_tariff_periods(periods) -> bool:
    """v2.28fix: 校验电价时段格式一致性.
    合法格式: (1) [(start, end, type), ...] 平铺 (2) [((months_tuple), [(s,e,t),...]), ...] 分层
    非法: 混合两种格式 或 空列表.

    注意: 分层格式是电价库（PROVINCE_TARIFF_DB）的数据结构；算法层 _normalize_periods
    不接受它（v3.2.10 起抛 ValueError，原实现静默返回 []），使用前需按月份选一套。"""
    if not periods or not isinstance(periods, list):
        return False
    first = periods[0]
    if isinstance(first, (tuple, list)) and len(first) >= 2:
        # 分层格式: 每个元素是 (months_tuple, periods_list)
        if isinstance(first[0], (tuple, list)) and isinstance(first[1], list):
            # v2.28fix: 递归验证内层时段列表
            return all(
                isinstance(p, (tuple, list)) and len(p) >= 2
                and isinstance(p[0], (tuple, list))
                and isinstance(p[1], list)
                and all(isinstance(ip, (tuple, list)) and len(ip) >= 2 for ip in p[1])
                for p in periods
            )
    # 平铺格式: 每个元素是 (start, end, type)
    return all(isinstance(p, (tuple, list)) and len(p) >= 2 for p in periods)










def _segment_periods(periods):
    """v2.27fix: 将时段列表合并为连续的充/放电段. 从备份恢复."""
    periods = _normalize_periods(periods)
    if not periods:
        return []
    expanded = _expand_overnight(periods)
    expanded.sort(key=lambda p: p['start'])
    segments = []
    current_type = None
    current_start = None
    current_end = None
    current_sub = []
    charge_idx = 0
    discharge_idx = 0
    for p in expanded:
        ptype = p['type']
        if current_type is None:
            current_type = ptype
            current_start = p['start']
            current_end = p['end']
            current_sub = [p]
        elif ptype == current_type and p['start'] <= current_end + 0.01:
            current_end = max(current_end, p['end'])
            current_sub.append(p)
        else:
            if p['start'] < current_end - 0.01:
                raise ValueError(
                    f"时段重叠且方向不同：{current_start}-{current_end} 与 "
                    f"{p['start']}-{p['end']}，请修改电价策略时段")
            label = ''
            if current_type in (PeriodType.CHARGE, PeriodType.CHARGE_LABEL):
                charge_idx += 1
                label = f'充电{charge_idx}'
            elif current_type in (PeriodType.DISCHARGE, PeriodType.DISCHARGE_LABEL):
                discharge_idx += 1
                label = f'放电{discharge_idx}'
            else:
                # v3.2fix(P-32): 平段单独命名，不再错标为放电场次
                label = '平段'
            segments.append({'type': current_type, 'start': current_start,
                           'end': current_end, 'label': label, 'sub_periods': current_sub})
            current_type = ptype
            current_start = p['start']
            current_end = p['end']
            current_sub = [p]
    if current_type is not None:
        label = ''
        if current_type in (PeriodType.CHARGE, PeriodType.CHARGE_LABEL):
            charge_idx += 1
            label = f'充电{charge_idx}'
        elif current_type in (PeriodType.DISCHARGE, PeriodType.DISCHARGE_LABEL):
            discharge_idx += 1
            label = f'放电{discharge_idx}'
        else:
            # v3.2fix(P-32): 平段单独命名
            label = '平段'
        segments.append({'type': current_type, 'start': current_start,
                       'end': current_end, 'label': label, 'sub_periods': current_sub})

    # 跨午夜合并：首尾同类型且存在原始跨天时段时，合并回一个段（对齐 core/periods）
    if len(segments) >= 2:
        first, last = segments[0], segments[-1]
        has_overnight = any(p['end'] < p['start'] for p in periods)
        if (has_overnight and
                first['type'] == last['type'] and
                abs(first['start'] - 0.0) < 0.01 and
                abs(last['end'] - 24.0) < 0.01):
            segments[0]['start'] = last['start']
            segments[0]['sub_periods'] = last['sub_periods'] + first['sub_periods']
            segments.pop()

    return segments


def _parse_time_min(t: str) -> int:
    """将时间字符串转为从 00:00 开始的分钟数."""
    parts = t.strip().split(":")
    return int(parts[0]) * 60 + int(parts[1])


def periods_to_price_series(
    time_labels: list[str],
    periods: dict[str, list[tuple[str, str]]],
    price_map: dict[str, float] | None = None,
    default_price: float = 0.0,
    date_str: str = "2025-01-01",
) -> tuple[pd.Series, pd.Series]:
    """将时段策略转换为价格序列.

    periods 格式: {"充电": [("08:00", "11:00"), ...], "放电": [("18:00", "21:00"), ...]}
    price_map: {"充电": 0.3, "放电": 1.2, "平时": 0.7}

    Returns:
        (buy_price: pd.Series, price_type: pd.Series)
    """
    if price_map is None:
        price_map = {"充电": 0.3, "平时": 0.7, "放电": 1.2}

    n_labels = len(time_labels)  # v2.28fix: 原为独立表达式,未赋值
    # 24:00 是合法标签（当天结束）；pd.Timestamp('YYYY-MM-DD 24:00') 会抛 DateParseError。
    # 统一按分钟偏移构造：date 00:00 + minutes。
    cur_mins = np.array([_parse_time_min(t) for t in time_labels], dtype=int)
    _base_ts = pd.Timestamp(date_str)
    # 2026-12-30: 整列一次转 TimedeltaIndex（原为 8760 次 Python Timedelta 构造，
    # 实测 28ms/次，占本函数 8 成耗时）；输出索引与逐点构造逐项相同。
    timestamps = _base_ts + pd.to_timedelta(cur_mins, unit='m')

    # v3.2.11: 向量化 —— 原实现是 O(点数 × 时段数) 的 Python 双层循环
    # （8760 个标签 × 6 段 ≈ 11 万次 _parse_time_min，实测 ~111 ms）。
    # 现在分钟数只算一次，时段命中用布尔掩码；语义（后写的覆盖先写的）不变。
    price_arr: np.ndarray = np.full(n_labels, default_price, dtype=float)
    type_arr: np.ndarray = np.full(n_labels, "flat", dtype=object)

    # 对每个时段的每个区间,设置价格
    for ptype, intervals in periods.items():
        p_price = price_map.get(ptype, default_price)
        for start_str, end_str in intervals:
            start_min = _parse_time_min(start_str)
            end_min = _parse_time_min(end_str)
            # 处理跨午夜时段
            if start_min <= end_min:
                in_range = (cur_mins >= start_min) & (cur_mins < end_min)
            else:
                in_range = (cur_mins >= start_min) | (cur_mins < end_min)
            if in_range.any():
                price_arr[in_range] = p_price
                type_arr[in_range] = ptype

    buy_price = pd.Series(price_arr, index=timestamps, dtype=float)
    price_type = pd.Series(type_arr, index=timestamps)
    return buy_price, price_type


def expand_month_periods(seasonal_periods, month: int) -> list:
    """v3.2.11: 把「按月/季分组」的时段表展开成当月平铺的 [(start, end, type), ...]。

    PROVINCE_TARIFF_DB 里那种格式：
        [((2,3,4,5,6,9,10,11), [(0,8,'valley'), ...]), ((1,7,8,12), [...])]
    给定月份（1-12）→ 选出包含它的那一套返回（可直接喂 _normalize_periods）。
    若传入的本来就是平铺格式 → 原样返回。找不到该月份 → ValueError。
    """
    if not seasonal_periods:
        return []
    first = seasonal_periods[0]
    layered = (isinstance(first, (tuple, list)) and len(first) >= 2
               and isinstance(first[0], (tuple, list))
               and isinstance(first[1], list))
    if not layered:
        return list(seasonal_periods)
    for months, items in seasonal_periods:
        try:
            if int(month) in tuple(int(x) for x in months):
                return list(items)
        except (TypeError, ValueError):
            continue
    raise ValueError(f"月份 {month} 不在任何一套季节时段里")
