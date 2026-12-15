# -*- coding: utf-8 -*-
"""
Charge / Discharge Space
========================

给定负荷曲线与时段策略，计算每个时段可充、可放的电量空间。

本文件由 LoomGrid 主程序剥离而来，保留原始逻辑，仅去除 GUI 依赖。
原始出处：负荷曲线批量生成Ultra.py v3.2

依赖：numpy
"""

from __future__ import annotations
import math
import numpy as np
import sys
import os
import re
import json
import copy
import time
import io
import logging
import atexit
import subprocess
import traceback
import gc
import random
import ctypes
from typing import List, Any
import urllib.request
import urllib.parse
import calendar
import logging.handlers
import multiprocessing as mp
import threading
import shutil
import tempfile
import csv
from datetime import datetime, time as dt_time, date, timedelta
from collections import OrderedDict, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
import threading as _threading
import hashlib, functools, threading
import json as _json
from contextlib import contextmanager, suppress
from enum import Enum
from loguru import logger as log
from functools import lru_cache
import types as _types
import sys as _sys
from dataclasses import dataclass
import pandas as pd
import sys as __sys
from enum import Enum
from collections import OrderedDict
import logging
import datetime

log = logging.getLogger(__name__)


BESS_EFF_CHARGE = 0.93


CHARGING_EFFICIENCY = BESS_EFF_CHARGE


BESS_EFF_DISCHARGE = 0.93


DISCHARGING_EFFICIENCY = BESS_EFF_DISCHARGE


INVALID_MINUTES = 9999


MINUTES_PER_HOUR = 60


MINUTES_PER_DAY = 1440


TIME_CACHE_MAXSIZE = 20000


class PeriodType(str, Enum):
    CHARGE = 'charge'
    DISCHARGE = 'discharge'
    CHARGE_LABEL = '充电(低谷)'
    DISCHARGE_LABEL = '放电(高峰)'


class LRUCache:
    """线程安全 LRU 缓存,含命中率统计"""
    __slots__ = ('cache', 'maxsize', '_lock', 'hits', 'misses', 'evictions')
    def __init__(self, maxsize=20000):
        self.cache = OrderedDict()
        self.maxsize = maxsize
        self._lock = threading.RLock()
        self.hits = 0
        self.misses = 0
        self.evictions = 0
    def get(self, key):
        with self._lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                self.hits += 1
                return self.cache[key]
            self.misses += 1
            return None
    def put(self, key, value):
        with self._lock:
            # v2.23: 重复key先更新热key顺序,防止高频热key被误驱逐
            if key in self.cache:
                self.cache.move_to_end(key)
            self.cache[key] = value
            while len(self.cache) > self.maxsize:
                self.cache.popitem(last=False)
                self.evictions += 1
    def clear(self):
        with self._lock:
            self.cache.clear()
    @property
    def hit_rate(self):
        total = self.hits + self.misses
        return self.hits / total if total else 0.0
    def stats(self):
        return {'size': len(self.cache), 'maxsize': self.maxsize,
                'hits': self.hits, 'misses': self.misses, 'evictions': self.evictions,
                'hit_rate': f'{self.hit_rate:.1%}'}


TIME_CACHE = LRUCache(maxsize=TIME_CACHE_MAXSIZE)


_TIME_HHMM_RE = re.compile(r'(\d{1,2}:\d{2})')


_TIME_T_SLOT_RE = re.compile(r'[TtPp](\d{1,2})')


_FULLWIDTH_TRANS_TABLE = str.maketrans(
    '０１２３４５６７８９：，　',
    '0123456789:, '
)


_RE_TIME_CN_COLON = re.compile(r'^(\d{1,2})\s*[时点](?:钟)?$')


_RE_TIME_CN_HM = re.compile(r'^(\d{1,2})\s*时\s*(\d{1,2})\s*分$')


_RE_TIME_COLON_SUFFIX = re.compile(r'^(\d{1,2})[:：](\d{2})(?:\s*[时分秒])?$')


def _normalize_time_key(key: str) -> str:
    """合并全角转换+时间列规范化,一次字符串遍历 (OPT: 1.2 times faster than two-pass)"""
    k = key.strip()
    k = k.translate(_FULLWIDTH_TRANS_TABLE)
    m = _RE_TIME_CN_COLON.match(k)
    if m:
        return f"{int(m.group(1))}:00"
    m = _RE_TIME_CN_HM.match(k)
    if m:
        return f"{int(m.group(1))}:{int(m.group(2)):02d}"
    # v2.23: 补充"X点Y分"格式匹配
    _pt_match = re.match(r'^(\d{1,2})\s*点\s*(\d{1,2})\s*分$', k)
    if _pt_match:
        return f"{int(_pt_match.group(1))}:{int(_pt_match.group(2)):02d}"
    m = _RE_TIME_COLON_SUFFIX.match(k)
    if m:
        return f"{m.group(1)}:{m.group(2)}"
    return k


_HHMM_RE_CACHED = re.compile(r'^(\d{1,2}):(\d{2})$')


_RE_AMPM = re.compile(r'(\d{1,2}):(\d{2})(?:\s*)(AM|PM|am|pm)', re.IGNORECASE)


def _parse_min(t) -> int:
    """解析时间点为分钟数。
    解析优先级(6条路径,由上至下):
      PATH-1 datetime.time 对象 → 直接取 hour*60+minute
      PATH-2 ASCII HH:MM → str.split(':') 快速路径(覆盖95%+)
      PATH-3 全角/中文格式 → _normalize_time_key 归一化后 regex
      PATH-4 浮点数(0~24) → 小数转分钟
      PATH-5 AM/PM 格式 → 正则+12h制转换
      PATH-6 T/P 槽位格式 → T1=00:00, T96=23:45
    
    注意: Settlement模块有独立的 _parse_min_stl() 简化版,仅支持 HH:MM.
    如需修改时间解析逻辑,请确保两处保持行为一致."""
    # ═══ PATH-1: datetime.time 对象 ═══
    if isinstance(t, dt_time):
        minutes = t.hour * MINUTES_PER_HOUR + t.minute
        TIME_CACHE.put(str(t), (minutes, f"{t.hour:02d}:{t.minute:02d}"))
        return minutes
    key = str(t).strip()
    # ═══ PATH-2: ASCII HH:MM 纯 Python str.split(覆盖95%+调用) ═══
    if key.isascii():
        parts = key.split(':')
        if len(parts) == 2:
            try:
                h, minute = int(parts[0]), int(parts[1])
                if h == 24 and minute == 0:
                    return MINUTES_PER_DAY
                if 0 <= h < 24 and 0 <= minute < 60:
                    return h * MINUTES_PER_HOUR + minute
            except ValueError:
                pass
    # ═══ PATH-3: SLOW PATH 全角转半角+时间列规范化 ═══
    key = _normalize_time_key(key)
    # 快速路径:标准 HH:MM 格式直接解析
    m = _HHMM_RE_CACHED.match(key)
    if m:
        h, minute = int(m.group(1)), int(m.group(2))
        if h == 24 and minute == 0:
            minutes, lbl = MINUTES_PER_DAY, '24:00'
        elif 0 <= h < 24 and 0 <= minute < 60:
            minutes, lbl = h * MINUTES_PER_HOUR + minute, key
        else:
            minutes, lbl = INVALID_MINUTES, key
        TIME_CACHE.put(key, (minutes, lbl))
        return minutes
    # 缓存查询
    cached = TIME_CACHE.get(key)
    if cached is not None:
        return cached[0]
    if key == '24:00':
        TIME_CACHE.put(key, (MINUTES_PER_DAY, '24:00'))
        return MINUTES_PER_DAY
    # ═══ PATH-4: 浮点数格式(如14.5=14:30) ═══
    try:
        val = float(key)
        if 0 <= val <= 24:
            h = int(val)
            m = int(round((val - h) * 60))
            if h == 24:
                minutes, lbl = MINUTES_PER_DAY, '24:00'
            else:
                minutes, lbl = h * MINUTES_PER_HOUR + m, f"{h:02d}:{m:02d}"
            TIME_CACHE.put(key, (minutes, lbl))
            return minutes
        TIME_CACHE.put(key, (INVALID_MINUTES, key))
        return INVALID_MINUTES
    except ValueError:
        pass
    # ═══ PATH-5: AM/PM 格式 ═══
    amp_match = _RE_AMPM.search(key)
    if amp_match:
        h = int(amp_match.group(1))
        m_val = int(amp_match.group(2))
        is_pm = amp_match.group(3).upper() == 'PM'
        if is_pm and h != 12:
            h += 12
        elif not is_pm and h == 12:
            h = 0
        if 0 <= h < 24 and 0 <= m_val < 60:
            minutes = h * MINUTES_PER_HOUR + m_val
            TIME_CACHE.put(key, (minutes, f"{h:02d}:{m_val:02d}"))
            return minutes
    # v2.28fix: 负号前缀保护——防止"-1:00"被_TiME_HHMM_RE误匹配为"1:00"
    if key.startswith('-'):
        TIME_CACHE.put(key, (INVALID_MINUTES, key))
        return INVALID_MINUTES
    # HH:MM 含其他字符
    time_match = _TIME_HHMM_RE.search(key)
    if time_match:
        parts = time_match.group(1).split(':')
        try:
            h, m_val = int(parts[0]), int(parts[1])
            if h == 24:
                minutes, lbl = MINUTES_PER_DAY, '24:00'
            else:
                minutes, lbl = h * MINUTES_PER_HOUR + m_val, f"{h:02d}:{m_val:02d}"
            TIME_CACHE.put(key, (minutes, lbl))
            return minutes
        except (ValueError, IndexError):
            pass
    # T/P 槽位格式
    # ═══ PATH-6: T/P 槽位格式(T1=00:00..T96=23:45) ═══
    slot_match = _TIME_T_SLOT_RE.fullmatch(key)
    if slot_match:
        try:
            slot = int(slot_match.group(1))
            if 1 <= slot <= 96:
                minutes = (slot - 1) * 15
                lbl = f"{minutes // MINUTES_PER_HOUR:02d}:{minutes % MINUTES_PER_HOUR:02d}"
                TIME_CACHE.put(key, (minutes, lbl))
                return minutes
        except ValueError:
            pass
    TIME_CACHE.put(key, (INVALID_MINUTES, key))
    return INVALID_MINUTES


def _to_hour(v):
    """将时段端点统一转为小时数(float)。

    支持 float/int、"HH:MM"、"HH:MM:SS"、datetime.time，以及中文写法
    （"8时" / "8点" / "8点30分" / "8时30分" / "零点"）与全角冒号（"8：00"）。

    v2.3.15fix: 中文与全角写法原本会被吞成 0.0，而 0.0 恰好是合法午夜——
    时段边界静默偏移到 00:00，不报错、不算错，只是结果错。桌面版走 core/
    已能识别这些写法，两边不一致会让同一个项目算出两个结果。
    本次只扩展可识别范围，解析失败仍返回 0.0（保持向后兼容）。
    """
    if isinstance(v, bool):
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        s = v.strip()
        # 全角字符归一（数字与冒号）
        try:
            s = s.replace('：', ':').replace('．', '.')
            s = ''.join(chr(ord(ch) - 0xFEE0) if 0xFF10 <= ord(ch) <= 0xFF19 else ch
                        for ch in s)
        except Exception:
            pass
        if s in ('零点', '零点钟', '零时'):
            return 0.0
        # 剥离中文时段前缀（上午/下午/晚上/中午/凌晨）+ 午后进位
        pm = False
        for _pre in ('凌晨', '早上', '上午', '中午', '下午', '晚上', '白天', '夜里'):
            if s.startswith(_pre):
                pm = _pre in ('下午', '晚上')
                s = s[len(_pre):].strip()
                break
        # 中文时间：8时 / 8点 / 8点30分 / 8点半 / 8时刻
        m = re.match(r'^(\d{1,2})\s*[时点]\s*(半|\d{1,2}\s*分?)?$', s)
        if m:
            hh = float(m.group(1))
            tail = m.group(2)
            if tail == '半':
                mm = 30.0
            elif tail:
                mm = float(re.sub(r'\D', '', tail) or 0)
            else:
                mm = 0.0
            if pm and hh < 12:
                hh += 12
            return hh + mm / 60.0
        if ':' in s:
            parts = s.split(':')
            try:
                hh = float(parts[0])
                mm = float(parts[1]) if len(parts) > 1 else 0.0
                ss = float(parts[2]) if len(parts) > 2 else 0.0
                if pm and hh < 12:
                    hh += 12
                return hh + mm / 60.0 + ss / 3600.0
            except (ValueError, IndexError):
                return 0.0
        try:
            return float(s)
        except ValueError:
            return 0.0
    if hasattr(v, 'hour'):
        return float(v.hour) + float(getattr(v, 'minute', 0) or 0) / 60.0
    return 0.0


def _canon_period_type(t):
    """v3.2fix(P-32): 把一个时段类型词归一化到 PeriodType 词汇表。

    charge 系：charge / valley / deep_valley / 低谷 / 深谷 / 充电(低谷) / 充电
    discharge 系：discharge / peak / sharp_peak / 高峰 / 尖峰 / 放电(高峰) / 放电
    flat 及其他：保留原值（平段不参与充放，由下游跳过）
    """
    if t is None:
        return None
    s = str(t).strip()
    low = s.lower()
    if low in ('charge', 'valley', 'deep_valley') or s in ('低谷', '深谷', '充电', '充电(低谷)'):
        return PeriodType.CHARGE.value
    if low in ('discharge', 'peak', 'sharp_peak') or s in ('高峰', '尖峰', '放电', '放电(高峰)'):
        return PeriodType.DISCHARGE.value
    return t


def _normalize_periods(periods):
    """v3.2fix(P-30/P-32): 时段格式与类型词汇表归一化。

    格式三态（系统内并存）：
      ① dict  [{'start':8,'end':11,'type':'flat'}, ...]   ← 核心函数原本只吃这种
      ② 元组  [(8, 11, 'flat'), ...]
      ③ 字符串端点 [('08:00','11:00','flat'), ...]

    类型词表两套（同一个字段两种语义）：
      A. 充放电策略词表：charge / discharge / 充电(低谷) / 放电(高峰)
      B. 电价时段词表：valley / flat / peak / 低谷 / 高峰
    核心函数（_segment_periods / compute_*_spaces）只认 A，而省份电价库存 B。
    传 B 进去时充放判断恒假 → 充电空间和放电空间都是 0，不报错、静默算零。
    这里把 B 统一翻成 A（valley→charge, peak→discharge），flat 保留原样
    （平段既不属于充也不属于放，由下游显式跳过）。
    """
    if not periods:
        return []
    # v3.2.10: 分层季节格式 [((1,2,3), [(0,8,'valley'), ...]), ...] 是电价库的数据
    # 结构，本函数吃不了（原实现会静默 return [] → 静默算零）。现在明确报错。
    if (isinstance(periods, (tuple, list))
            and isinstance(periods[0], (tuple, list)) and len(periods[0]) >= 2
            and isinstance(periods[0][0], (tuple, list))
            and isinstance(periods[0][1], list)):
        raise ValueError(
            "分层(按月份分组)的时段格式不能直接传给算法层；"
            "请先按月份选出一套时段再展平为 [(start, end, type), ...]")
    out = []
    for p in periods:
        if isinstance(p, dict):
            s, e, t = p.get('start'), p.get('end'), p.get('type')
        elif isinstance(p, (list, tuple)) and len(p) >= 3:
            s, e, t = p[0], p[1], p[2]
        else:
            continue
        if t is None:
            continue
        out.append({'start': _to_hour(s), 'end': _to_hour(e), 'type': _canon_period_type(t)})
    return out


def _expand_overnight(periods):
    periods = _normalize_periods(periods)
    res = []
    for p in periods:
        s, e, t = p["start"], p["end"], p["type"]
        if e < s:
            res.append({"start":s, "end":24.0, "type":t})
            res.append({"start":0.0, "end":e, "type":t})
        else:
            res.append({"start":s, "end":e, "type":t})
    return res


def _normalize_time_column_name(col_name: str) -> str:
    """v2.23: 增强列名识别------补全X点Y分/HH:MM:SS/T槽位等格式"""
    m = _RE_TIME_CN_COLON.match(col_name)
    if m:
        hour = int(m.group(1))
        return f"{hour}:00"
    m = _RE_TIME_CN_HM.match(col_name)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2))
        return f"{hour}:{minute:02d}"
    # v2.23: X点Y分格式
    _pt = re.match(r'^(\d{1,2})\s*点\s*(\d{1,2})\s*分$', col_name)
    if _pt:
        return f"{int(_pt.group(1))}:{int(_pt.group(2)):02d}"
    # v2.23: HH:MM:SS -> 取前两部分
    _hms = re.match(r'^(\d{1,2})[::](\d{2}):\d{2}$', col_name)
    if _hms:
        return f"{_hms.group(1)}:{_hms.group(2)}"
    m = _RE_TIME_COLON_SUFFIX.match(col_name)
    if m:
        return f"{m.group(1)}:{m.group(2)}"
    # v2.23: T/P槽位格式 (T0->00:00, T1->00:15, P48->12:00等)
    _slot = re.match(r'^[TtPp](\d{1,2})$', col_name)
    if _slot:
        slot = int(_slot.group(1))
        if 1 <= slot <= 96:
            minutes = (slot - 1) * 15
            return f"{minutes // 60}:{minutes % 60:02d}"
    return col_name


def _compute_time_dt(hours, start_hour=None, end_hour=None):
    """v2.9a: 统一的时间步长计算,供所有空间计算函数共用.
    对内部点使用中点法,对边界点(如果提供 start/end)使用段端点补偿."""
    n = len(hours)
    dt = np.zeros(n)
    if n == 1:
        span = (end_hour or 24.0) - (start_hour or 0.0)
        dt[0] = max(span, 0.0)
        return dt
    # 边界处理
    if start_hour is not None:
        dt[0] = max(0.0, hours[0] - start_hour + (hours[1] - hours[0]) / 2.0)
    else:
        dt[0] = max(0.0, hours[1] - hours[0])
    if end_hour is not None:
        dt[-1] = max(0.0, end_hour - hours[-1] + (hours[-1] - hours[-2]) / 2.0)
    else:
        dt[-1] = max(0.0, hours[-1] - hours[-2])
    # 内部点: 中点法
    for i in range(1, n - 1):
        dt[i] = (hours[i + 1] - hours[i - 1]) / 2.0
    return np.maximum(dt, 0.0)


def compute_daily_spaces(load_array, time_labels, periods, billing=None, mode='A',
                         rated_power=None, ignore_negative=False):
    """v3.2.10: Mode A/B/C 每日充放电空间（与 compute_segmented_spaces 完全一致）.

    旧实现自带一套 dt（前向差分）与 searchsorted(side='left') 的边界处理，
    与 compute_segmented_spaces 的中点法差 1.3%（充电）/0.6%（放电）——
    同一输入两个函数给出两个答案。现在直接复用分段实现求和，消除双实现。
    """
    n_days, n_points = load_array.shape
    if n_points < 2:
        return np.zeros(n_days), np.zeros(n_days)
    try:
        from .periods import _segment_periods
    except ImportError:          # 作为顶层模块直接 import（examples 的用法）
        from periods import _segment_periods
    segs = _segment_periods(periods) if periods else []
    if not segs:
        return np.zeros(n_days), np.zeros(n_days)
    cs, ds, _, _ = compute_segmented_spaces(load_array, time_labels, segs, billing=billing,
                                            mode=mode, rated_power=rated_power,
                                            ignore_negative=ignore_negative)
    charge = np.zeros(n_days)
    discharge = np.zeros(n_days)
    for arr in cs:
        charge += np.asarray(arr, dtype=float)
    for arr in ds:
        discharge += np.asarray(arr, dtype=float)
    return charge, discharge


def segment_weights(sub_hours, s_start, s_end):
    """段内各采样点的梯形积分权重（小时）。

    v2.3.17: 从 compute_segmented_spaces 里抽出来，供预览绘图共用。
    为什么必须共用：预览图上的填充面积积分，要能严格等于表格里的 kWh 值。
    如果预览另写一套权重，两边就会出现「面积看着对、数字对不上」这种
    最难查的不一致。

    首点吃半个间隔、末点吃半个间隔，中间取前后间隔均值——
    因此完整覆盖 [0,8] 的 33 个点加起来正好是 8.000 小时。
    """
    sub_hours = np.asarray(sub_hours, dtype=float)
    n = len(sub_hours)
    seg_dt = np.zeros(n, dtype=float)
    if n == 0:
        return seg_dt
    if n == 1:
        seg_dt[0] = s_end - s_start
    else:
        seg_dt[0] = (sub_hours[0] + sub_hours[1]) / 2.0 - s_start
        seg_dt[-1] = s_end - (sub_hours[-1] + sub_hours[-2]) / 2.0
        for i in range(1, n - 1):
            seg_dt[i] = (sub_hours[i + 1] - sub_hours[i - 1]) / 2.0
    return np.maximum(seg_dt, 0.0)


def segment_indices(hours, s_start, s_end):
    """时段在采样点数组中的切片区间 [left, right)。"""
    left = int(np.searchsorted(hours, s_start, side='left'))
    right = int(np.searchsorted(hours, s_end, side='right'))
    return left, right


def compute_segmented_spaces(load_array, time_labels, segments, billing=None, mode='A',
                             rated_power=None, ignore_negative=False):
    """v3.2fix: 分充放时段计算每日能量空间.
    ⚠️ 本函数 Pro(95行) 与 Ultra(200行) 独立实现, 修改任一侧需同步更新."""
    n_days, n_points = load_array.shape
    # v2.3.15fix: 全 NaN 输入必须报错，不能静默返回全 0。
    # 原实现下，整列选错 / 差分后全无效的数据会安静地算出「容量空间为 0」，
    # 用户看到的是「这个月没有充放空间」，而不是「数据有问题」。
    # 实测：2 天 96 点全 NaN → 四个返回列表全是 0，没有任何提示。
    if load_array.size and not np.isfinite(load_array).any():
        raise ValueError(
            "负荷数据全部无效（全为 NaN 或空），无法测算。"
            "请检查列映射是否选错、或该文件是否有有效数据")
    hours = np.array([_parse_min(_normalize_time_column_name(t)) / 60.0 for t in time_labels])
    # v2.3.5fix(C1): 无法识别的时间点原本会被静默丢弃。
    # _parse_min 解析失败返回 INVALID_MINUTES(9999)，/60 = 166.65；
    # 后面 np.diff 非单调触发 argsort 把它排到末尾，而所有时段都在 0~24 内，
    # searchsorted 永远找不到它 → 该点连同负荷数据一起静默消失，无任何提示。
    # 96 点里丢 1 点，曲线看不出缺口，但日均值已经偏了。
    # 改为：显式检出、计数、警告、从 hours 与 load_array 同步剔除。
    # ⚠️ Ultra 侧同名函数是独立实现（200 行），本次未同步，需人工对齐。
    invalid_mask = hours > 24.0
    if invalid_mask.any():
        n_invalid = int(invalid_mask.sum())
        log.warning(f"有 {n_invalid} 个时刻无法识别，这些点不参与测算（可能影响日均值）")
        keep_idx = np.where(~invalid_mask)[0]
        hours = hours[keep_idx]
        load_array = load_array[:, keep_idx]
        if hours.size == 0:
            log.error("所有时刻均无法识别，无法进行测算")
            empty = np.zeros(n_days)
            return [empty], [empty], [], []
    if not np.all(np.diff(hours) >= 0):
        sort_idx = np.argsort(hours)
        hours = hours[sort_idx]
        load_array = load_array[:, sort_idx]

    work_load = load_array.copy()
    if ignore_negative:
        work_load = np.maximum(work_load, 0.0)

    charge_segments = []
    discharge_segments = []
    charge_labels = []
    discharge_labels = []

    cap = billing.get('value') if billing and billing.get('value') else None

    for seg in segments:
        seg_start = seg['start']
        seg_end = seg['end']
        overnight = seg_start > seg_end
        sub_ranges = [(seg_start, 24.0), (0.0, seg_end)] if overnight else [(seg_start, seg_end)]
        space = np.zeros(n_days)

        for s_start, s_end in sub_ranges:
            left, right = segment_indices(hours, s_start, s_end)
            if left >= right:
                continue
            sub_hours = hours[left:right]
            sub_load = work_load[:, left:right]
            seg_dt = segment_weights(sub_hours, s_start, s_end)

            if seg['type'] in (PeriodType.CHARGE, PeriodType.CHARGE_LABEL):
                if mode == 'A':
                    if cap is None:
                        space += np.zeros(n_days)
                    else:
                        space += np.sum(np.maximum(cap - sub_load, 0) * seg_dt, axis=1)
                elif mode in ('B', 'C'):
                    if rated_power is None or rated_power <= 0:
                        space += np.zeros(n_days)
                    else:
                        neg_load = np.maximum(-sub_load, 0)
                        # v2.3.16fix: 空间不再乘效率。
                        # 业务口径：空间就是「负荷曲线里还剩多少能量可搬」——
                        # 纯物理量，能搬多少就显示多少。效率是另一层的事，
                        # 在专业模式窗口里以 DOD（可自定义 50%~100%）引入，
                        # 作用于容量（可用容量 = 安装容量 × DOD），不作用于空间。
                        charge_space = np.sum(np.minimum(rated_power, neg_load) * seg_dt, axis=1)
                        # v3.0fix: Mode B/C 充电同时受容量线约束
                        if cap and cap > 0:
                            cap_space = np.sum(np.maximum(cap - sub_load, 0) * seg_dt, axis=1)
                            charge_space = np.minimum(charge_space, cap_space)
                        space += charge_space
                else:
                    space += np.zeros(n_days)
            elif seg['type'] in (PeriodType.DISCHARGE, PeriodType.DISCHARGE_LABEL):
                pos_sub_load = np.maximum(sub_load, 0)
                if mode == 'A':
                    if cap is None:
                        # v2.3.40：口径由用户明确——
                        # 放电空间 = 放电时段内「负荷曲线与 X 轴围成的面积」，
                        # 不依赖容量线。但无容量线时 Mode A 本身不成立
                        # （充电侧也是 0），保持两侧同时为 0。
                        space += np.zeros(n_days)
                    else:
                        # 原来写的是 np.minimum(pos_sub_load, cap)，
                        # 等于把「向下到 X 轴」改成「向下到容量线」，多封了一层顶。
                        # 实测：峰段负荷 100/300/800，容量线 300——
                        # 旧写法恒得 1187.5 kWh，与负荷完全无关；
                        # 按几何定义应为 412.5 / 1187.5 / 2962.5。
                        space += np.sum(pos_sub_load * seg_dt, axis=1)
                elif mode in ('B', 'C'):
                    if rated_power is None or rated_power <= 0:
                        space += np.zeros(n_days)
                    else:
                        # 额定功率是物理功率上限，保留；
                        # 但容量线不限制放电——v2.3.40 去掉了原来的
                        # min(放电, Σ min(负荷, 容量线)) 那层约束。
                        discharge_space = np.sum(np.minimum(rated_power, pos_sub_load) * seg_dt, axis=1)
                        space += discharge_space
                else:
                    space += np.zeros(n_days)
            else:
                # v2.3.1fix: 原为 else，非充非放的类型被当成放电段统计。
                # 与 Ultra 的 P-32 修复对齐：它既不属于充电也不属于放电。
                #
                # v2.3.9fix: 这个分支在当前枚举下不会执行——PeriodType 只有
                # charge / discharge（+两个标签别名），没有 flat；
                # _segment_periods 也不会把未配置时段填成平段。
                # 保留它是为了满足 N4「四个返回列表必须同长」，不是因为它能跑到。
                # 之前叫它「平段」，导致 C4 那次修复被误记成「平段不再占列」——
                # 实际修的是「非本方向的占位零不该显示成列」。
                space += np.zeros(n_days)

        space = np.nan_to_num(space, nan=0.0)
        # v2.3.1fix(N4): 四个列表必须同长（segs 与 labels 一一对应），
        # 原实现只向单侧追加，导致 charge/discharge 列表不等长，下游按索引取值错位。
        if seg['type'] in (PeriodType.CHARGE, PeriodType.CHARGE_LABEL):
            charge_segments.append(space)
            charge_labels.append(seg['label'])
            discharge_segments.append(np.zeros(n_days))
            discharge_labels.append(seg['label'])
        elif seg['type'] in (PeriodType.DISCHARGE, PeriodType.DISCHARGE_LABEL):
            discharge_segments.append(space)
            discharge_labels.append(seg['label'])
            charge_segments.append(np.zeros(n_days))
            charge_labels.append(seg['label'])
        else:
            charge_segments.append(np.zeros(n_days))
            discharge_segments.append(np.zeros(n_days))
            charge_labels.append(seg['label'])
            discharge_labels.append(seg['label'])

    return charge_segments, discharge_segments, charge_labels, discharge_labels
