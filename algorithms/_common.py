# -*- coding: utf-8 -*-
"""algorithms 共用 helper —— 从 spaces / dispatch / diagnostics / periods 的重复副本合并。

v3.2.11: 这些时间/时段解析函数（LRUCache / _parse_min / _to_hour / _normalize_periods …）
原来在 spaces / dispatch / diagnostics 里各抄了一份（3 × ~250 行）。现在只留一份，
各模块 `from ._common import …`；直接 `import spaces`（examples 的 sys.path 用法）时
走 except 分支的绝对导入。

注意：_to_hour 取的是 spaces 的扩展版（中文时段/全角冒号/上午下午），与 periods/dispatch 的
旧短版行为兼容（旧版能解析的它都能）；此前 verify_alg_parity 已把 _to_hour 登记为 KNOWN_DRIFT。
"""
from __future__ import annotations

import re
import threading
from collections import OrderedDict
from datetime import time as dt_time
from enum import Enum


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


INVALID_MINUTES = 9999


MINUTES_PER_HOUR = 60


MINUTES_PER_DAY = 1440


TIME_CACHE_MAXSIZE = 20000


_TIME_HHMM_RE = re.compile(r'(\d{1,2}:\d{2})')


_TIME_T_SLOT_RE = re.compile(r'[TtPp](\d{1,2})')


_FULLWIDTH_TRANS_TABLE = str.maketrans(
    '０１２３４５６７８９：，　',
    '0123456789:, '
)


_RE_TIME_CN_COLON = re.compile(r'^(\d{1,2})\s*[时点](?:钟)?$')


_RE_TIME_CN_HM = re.compile(r'^(\d{1,2})\s*时\s*(\d{1,2})\s*分$')


_RE_TIME_COLON_SUFFIX = re.compile(r'^(\d{1,2})[:：](\d{2})(?:\s*[时分秒])?$')


_HHMM_RE_CACHED = re.compile(r'^(\d{1,2}):(\d{2})$')


_RE_AMPM = re.compile(r'(\d{1,2}):(\d{2})(?:\s*)(AM|PM|am|pm)', re.IGNORECASE)


TIME_CACHE = LRUCache(maxsize=TIME_CACHE_MAXSIZE)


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
    # v0.6.1（A-13）：与 core.timegrid 对齐 —— 四位纯数字 HHMM 与「X点Y分」（可省「分」）
    _hm4 = re.fullmatch(r'(\d{2})(\d{2})', k)
    if _hm4:
        _hh, _mm = int(_hm4.group(1)), int(_hm4.group(2))
        if (0 <= _hh < 24 and 0 <= _mm < 60) or (_hh == 24 and _mm == 0):
            return f"{_hh}:{_mm:02d}"
    _cn = re.match(r'^(\d{1,2})\s*点\s*(\d{1,2})?\s*分?$', k)
    if _cn:
        _hh = int(_cn.group(1))
        _mm = int(_cn.group(2) or 0)
        if (0 <= _hh < 24 and 0 <= _mm < 60) or (_hh == 24 and _mm == 0):
            return f"{_hh}:{_mm:02d}"
    # v3.2.31fix: 与 core.timegrid 对齐——「零点/零时」与三位纯数字 HMM（800 → 8:00）
    if k in ('零点', '零点钟', '零时'):
        return "0:00"
    _hm3 = re.fullmatch(r'(\d)(\d{2})', k)
    if _hm3 and int(_hm3.group(2)) < 60:
        return f"{int(_hm3.group(1))}:{_hm3.group(2)}"
    return k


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
            mm = int(round((val - h) * 60))
            if mm == 60:
                h += 1
                mm = 0
            if h >= 24:
                minutes, lbl = MINUTES_PER_DAY, '24:00'
            else:
                minutes, lbl = h * MINUTES_PER_HOUR + mm, f"{h:02d}:{mm:02d}"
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
    # v3.2.31fix: 中文时段前缀（下午/晚上/上午/凌晨…）——原被 _TIME_HHMM_RE.search
    # 抽成 8:00（下午8:00 → 480，应 1200）；复用 _to_hour(strict) 的同一个解析。
    if key[:2] in ('凌晨', '早上', '上午', '中午', '下午', '晚上', '白天', '夜里'):
        try:
            _cn_h = _to_hour(key, strict=True)
        except ValueError:
            _cn_h = None
        if _cn_h is not None:
            _mins = int(round(_cn_h * 60))
            TIME_CACHE.put(key, (_mins, f"{_mins // 60:02d}:{_mins % 60:02d}"))
            return _mins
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


def _to_hour(v, *, strict=False):
    """时段端点转小时；strict=True 时拒绝非法值，不回退到午夜。"""
    if not strict:
        return _to_hour_legacy(v)

    import math
    from numbers import Real

    def fail():
        raise ValueError(f"非法时段端点: {v!r}")

    def checked(hh, mm=0, ss=0):
        if not all(math.isfinite(x) for x in (hh, mm, ss)):
            fail()
        if not (0 <= hh <= 24 and 0 <= mm < 60 and 0 <= ss < 60):
            fail()
        if hh == 24 and (mm != 0 or ss != 0):
            fail()
        return hh + mm / 60.0 + ss / 3600.0

    if isinstance(v, bool):
        fail()

    if isinstance(v, Real):
        return checked(float(v))

    if hasattr(v, 'hour'):
        try:
            return checked(
                float(v.hour),
                float(getattr(v, 'minute', 0)),
                float(getattr(v, 'second', 0)),
            )
        except (TypeError, ValueError, OverflowError):
            fail()

    if not isinstance(v, str):
        fail()

    s = v.strip().replace('：', ':').replace('．', '.')
    s = ''.join(
        chr(ord(ch) - 0xFEE0) if 0xFF10 <= ord(ch) <= 0xFF19 else ch
        for ch in s
    )

    if s in ('零点', '零点钟', '零时'):
        return 0.0

    pm = False
    for prefix in ('凌晨', '早上', '上午', '中午', '下午', '晚上', '白天', '夜里'):
        if s.startswith(prefix):
            pm = prefix in ('下午', '晚上')
            s = s[len(prefix):].strip()
            break

    m = re.fullmatch(
        r'(\d{1,2})\s*[时点]\s*(半|\d{1,2}\s*分?)?',
        s,
    )
    if m:
        hh = int(m.group(1))
        tail = m.group(2)
        mm = (30 if tail == '半'
              else int(re.sub(r'\D', '', tail)) if tail
              else 0)
        if pm and hh < 12:
            hh += 12
        return checked(hh, mm)

    m = re.fullmatch(r'(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?', s)
    if m:
        hh = int(m.group(1))
        mm = int(m.group(2))
        ss = int(m.group(3) or 0)
        if pm and hh < 12:
            hh += 12
        return checked(hh, mm, ss)

    if re.fullmatch(r'(?:\d+(?:\.\d*)?|\.\d+)', s):
        value = float(s)
        if pm and value < 12:
            value += 12
        return checked(value)

    fail()


def _to_hour_legacy(v):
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
        # v3.2.5fix: 算法内部用 strict 校验，非法端点直接报错（不再静默变 00:00）
        out.append({'start': _to_hour(s, strict=True), 'end': _to_hour(e, strict=True), 'type': _canon_period_type(t)})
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
    # v3.2.31fix: 与 core.timegrid._normalize_time_column_name 对齐
    _cs = str(col_name).strip()
    if _cs in ('零点', '零点钟', '零时'):
        return '0:00'
    _hm3 = re.fullmatch(r'(\d)(\d{2})', _cs)
    if _hm3 and int(_hm3.group(2)) < 60:
        return f"{int(_hm3.group(1))}:{_hm3.group(2)}"
    return col_name
