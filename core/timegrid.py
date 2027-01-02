# -*- coding: utf-8 -*-
"""时间网格：时间解析、日期解析、节假日判定、时段校验。

本模块从 Fusion v2.3.9 单文件原样搬出，**函数体一字未改**。
搬移依据：`tools/analyze_deps.py --group timegrid` 实测依赖闭包 24 个符号 /
302 行、零 Qt 引用。

依赖闭包说明（这解释了为什么这里还带着一个缓存类）
--------------------------------------------------
`_parse_min` 是热路径，每次解析结果进 `TIME_CACHE`；而 `TIME_CACHE` 是
`LRUCache` 实例。所以搬 `_parse_min` 必然带出 `LRUCache` 与 `TIME_CACHE_MAXSIZE`。
按入口函数行数估算会漏掉这一层——这是 `analyze_deps.py` 存在的理由。

可变全局的处理
--------------
`_HOLIDAY_AVAILABLE` 与 `_24H_BELONGS_TO_CURRENT_MONTH` 都是模块级可变状态。
主程序只通过 `_is_holiday_available()` / `_set_holiday_available()` 访问前者，
从不直接读变量；后者在主程序里没有任何读取（即 C7 记录的「配了个不生效的开关」），
所以搬走不会造成「两边各持一份状态」的失联。

铁律：core/ 不得 import 任何 UI 框架 / 绘图库 / Web 框架
（用 tools/check_layering.py 校验，那是 AST 级检查，不会误伤文档）。
本模块只用标准库 + pandas + chinese_calendar（可选），日志走 logging。
"""
from __future__ import annotations

import logging
import re
import threading
from collections import OrderedDict
from datetime import date, datetime, time as dt_time
from functools import lru_cache

import pandas as pd
log = logging.getLogger(__name__)

__all__ = [
    "INVALID_MINUTES",
    "TIME_CACHE_MAXSIZE",
    "TIME_CACHE",
    "LRUCache",
    "parse_flexible_time",
    "_parse_min",
    "_fmt_time",
    "_fmt_hour",
    "_fmt_date",
    "_get_day_type",
    "_set_24h_belong",
    "_set_holiday_available",
    "_is_holiday_available",
    "_expand_overnight",
    "_valid_periods",
    "_hour_x",
    "_parse_date_flexible",
    "_normalize_time_column_name",
    "_normalize_fullwidth_chars",
    "_clean_plot",
    "_clean_series",
    "invalidate_day_type_cache",
    "resolve_24h_month",
    "resolve_24h_ym",
]


# ── 常量 ──────────────────────────────────────────────────────
INVALID_MINUTES = 9999
TIME_CACHE_MAXSIZE = 5000


# ── 缓存 ──────────────────────────────────────────────────────
class LRUCache:
    def __init__(self, maxsize=5000):
        self.cache = OrderedDict()
        self.maxsize = maxsize
        self._lock = threading.RLock()

    def get(self, key):
        with self._lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key]
            return None

    def put(self, key, value):
        with self._lock:
            self.cache[key] = value
            while len(self.cache) > self.maxsize:
                self.cache.popitem(last=False)

    def clear(self):
        with self._lock:
            self.cache.clear()


TIME_CACHE = LRUCache(maxsize=TIME_CACHE_MAXSIZE)

# 预编译正则（性能优化）
_CLEAN_RE = re.compile(r'[\x00-\x1f\x7f]')
_TIME_HHMM_RE = re.compile(r'(\d{1,2}:\d{2})')
_TIME_T_SLOT_RE = re.compile(r'[TtPp](\d{1,2})')
_TIME_AMPM_RE = re.compile(r'(\d{1,2}):(\d{2})(?:\s*)(AM|PM|am|pm)', re.IGNORECASE)


def _clean_plot(s):
    """清理字符串中的控制字符，用于图表标签"""
    return _CLEAN_RE.sub('', str(s)) if isinstance(s, str) else str(s)


def _clean_series(s):
    """清理 pandas Series 中的控制字符

    原住在 plotting/naming.py，但 ingest 需要它——若它留在 plotting，
    core.ingest 就会反向依赖 plotting（而 plotting 允许 matplotlib），
    破坏分层单向性。它只用到 pandas + _CLEAN_RE，与绘图无关，归 core 才对。
    """
    if isinstance(s, pd.DataFrame):
        if s.shape[1] > 0:
            s = s.iloc[:, 0]
        else:
            return pd.Series(dtype=str)
    return s.astype(str).str.replace(_CLEAN_RE, '', regex=True).str.strip()


def _normalize_fullwidth_chars(s: str) -> str:
    """全角字符转半角，统一标点"""
    if not isinstance(s, str):
        return s
    s = s.strip()
    table = str.maketrans(
        '０１２３４５６７８９：，　',
        '0123456789:, '
    )
    s = s.translate(table)
    s = s.replace('：', ':').replace('，', ',').replace('　', ' ')
    return s


# ── 24:00 归属开关（C7：主程序无读取点，保留原行为）──────────────
_24H_BELONGS_TO_CURRENT_MONTH = False


def _set_24h_belong(flag: bool):
    global _24H_BELONGS_TO_CURRENT_MONTH
    _24H_BELONGS_TO_CURRENT_MONTH = flag


# ══════════════════ 节假日检测线程安全封装 ══════════════════
_HOLIDAY_AVAILABLE = False
_HOLIDAY_LOCK = threading.Lock()
try:
    from chinese_calendar import is_holiday, is_workday
    with _HOLIDAY_LOCK:
        _HOLIDAY_AVAILABLE = True
except ImportError:
    log.debug("chinese_calendar 未安装，节假日识别不可用。", exc_info=True)


def _is_holiday_available():
    with _HOLIDAY_LOCK:
        return _HOLIDAY_AVAILABLE


# v2.3.37：chinese_calendar 的覆盖范围是一次性探测的，
# 记下来避免每张图都重复试。
_HOLIDAY_YEAR_RANGE = None      # (min_year, max_year) 或 None（尚未探测）
_HOLIDAY_RANGE_WARNED: set = set()
_HOLIDAY_RANGE_LOCK = threading.Lock()


def _ensure_holiday_year_range():
    """探测 chinese_calendar 支持的年份范围，只跑一次。"""
    global _HOLIDAY_YEAR_RANGE
    with _HOLIDAY_RANGE_LOCK:
        if _HOLIDAY_YEAR_RANGE is not None:
            return _HOLIDAY_YEAR_RANGE
        lo = hi = None
        try:
            import datetime as _dt
            for y in range(1990, 2100):
                try:
                    is_holiday(_dt.date(y, 1, 1))
                    lo = y if lo is None else lo
                    hi = y
                except NotImplementedError:
                    continue
                except Exception:
                    continue
        except Exception:
            pass
        _HOLIDAY_YEAR_RANGE = (lo, hi) if lo is not None else (None, None)
        return _HOLIDAY_YEAR_RANGE


def _warn_holiday_out_of_range(year):
    """越界年份只警告一次，带清楚的原因与影响。"""
    global _HOLIDAY_RANGE_WARNED
    with _HOLIDAY_RANGE_LOCK:
        if year in _HOLIDAY_RANGE_WARNED:
            return
        _HOLIDAY_RANGE_WARNED.add(year)
    lo, hi = _ensure_holiday_year_range()
    span = f"{lo}–{hi}" if lo and hi else "未知"
    log.warning(
        "节假日数据不包含 %s 年（内置日历覆盖 %s）。该年日期将按「普通周末」判断，"
        "调休与法定假日不会识别——图上节假日底色与统计会与真实安排不符。"
        "国务院通常在前一年 11 月公布次年安排，届时升级 chinese_calendar 即可。",
        year, span)


def _set_holiday_available(flag: bool):
    global _HOLIDAY_AVAILABLE
    with _HOLIDAY_LOCK:
        _HOLIDAY_AVAILABLE = flag
    # 无论开/关都要清缓存：关闭节日时旧的 holiday 判定会留在 cache 里。
    _get_day_type.cache_clear()


# ══════════════════ 时刻解析 ══════════════════
def _parse_min(t) -> int:
    if isinstance(t, dt_time):
        minutes = t.hour * 60 + t.minute
        TIME_CACHE.put(str(t), (minutes, f"{minutes//60:02d}:{minutes%60:02d}"))
        return minutes

    key = str(t).strip()
    key = _normalize_time_column_name(key)
    key = _normalize_fullwidth_chars(key)

    cached = TIME_CACHE.get(key)
    if cached is not None:
        return cached[0]

    # CORE-P2-3: 12 小时制 AM/PM 与 algorithms/_common._parse_min 同口径。
    # 旧实现落到下面的 HH:MM.search：'8:00 PM' 被读成 480、'12:00 AM' 读成 720。
    amp_match = _TIME_AMPM_RE.search(key)
    if amp_match:
        h = int(amp_match.group(1))
        m_val = int(amp_match.group(2))
        is_pm = amp_match.group(3).upper() == 'PM'
        if is_pm and h != 12:
            h += 12
        elif not is_pm and h == 12:
            h = 0
        if 0 <= h < 24 and 0 <= m_val < 60:
            minutes = h * 60 + m_val
            lbl = f"{h:02d}:{m_val:02d}"
            TIME_CACHE.put(key, (minutes, lbl))
            return minutes

    # v3.2.31fix: 中文时段前缀（下午/晚上/凌晨…）——原落到 _TIME_HHMM_RE.search
    # 把「下午8:00」读成 08:00。与 algorithms._common._to_hour 的中文分支同口径。
    for _pre in ('凌晨', '早上', '上午', '中午', '下午', '晚上', '白天', '夜里'):
        if key.startswith(_pre):
            _rest = key[len(_pre):].strip()
            _pm_m = re.match(
                r'^(\d{1,2})(?:\s*[:时点]\s*(半|\d{1,2})?\s*分?)?$',
                _rest,
            )
            if _pm_m:
                _hh = int(_pm_m.group(1))
                _tail = _pm_m.group(2)
                _mm = 30 if _tail == '半' else int(_tail or 0)
                if _pre in ('下午', '晚上') and _hh < 12:
                    _hh += 12
                if 0 <= _hh < 24 and 0 <= _mm < 60:
                    minutes = _hh * 60 + _mm
                    lbl = f"{_hh:02d}:{_mm:02d}"
                    TIME_CACHE.put(key, (minutes, lbl))
                    return minutes
            break

    if re.fullmatch(r'\d{1,2}:\d{2}', key):
        parts = key.split(':')
        h, m = int(parts[0]), int(parts[1])
        # v3.2.5fix: 08:60 / 12:99 / 24:15 这些非法时刻以前都被当合法（540/819/1455）
        if not ((0 <= h < 24 and 0 <= m < 60) or (h == 24 and m == 0)):
            TIME_CACHE.put(key, (INVALID_MINUTES, key))
            return INVALID_MINUTES
        minutes = h * 60 + m
        lbl = f"{h:02d}:{m:02d}"
        TIME_CACHE.put(key, (minutes, lbl))
        return minutes

    time_match = _TIME_HHMM_RE.search(key)
    # v3.2.5fix: "-1:00" 不能从 search 里抓出 "1:00"（负号前导非法）
    if time_match and time_match.start() > 0 and key[time_match.start() - 1] == '-':
        time_match = None
    if time_match:
        key = time_match.group(1)
        if ':' in key:
            parts = key.split(':')
            try:
                h, m = int(parts[0]), int(parts[1]) if len(parts) >= 2 else 0
                if not ((0 <= h < 24 and 0 <= m < 60) or (h == 24 and m == 0)):
                    TIME_CACHE.put(key, (INVALID_MINUTES, key))
                    return INVALID_MINUTES
                minutes = h * 60 + m
                lbl = f"{h:02d}:{m:02d}"
                TIME_CACHE.put(key, (minutes, lbl))
                return minutes
            except Exception:
                minutes = INVALID_MINUTES
                lbl = key
                TIME_CACHE.put(key, (minutes, lbl))
                return minutes

    if ':' in key:
        parts = key.split(':')
        try:
            h, m = int(parts[0]), int(parts[1]) if len(parts) >= 2 else 0
            if not ((0 <= h < 24 and 0 <= m < 60) or (h == 24 and m == 0)):
                TIME_CACHE.put(key, (INVALID_MINUTES, key))
                return INVALID_MINUTES
            minutes = h * 60 + m
            lbl = f"{h:02d}:{m:02d}"
            TIME_CACHE.put(key, (minutes, lbl))
            return minutes
        except Exception:
            minutes = INVALID_MINUTES
            lbl = key
            TIME_CACHE.put(key, (minutes, lbl))
            return minutes

    try:
        val = float(key)
        if 0 <= val <= 24:
            h = int(val)
            m = int(round((val - h) * 60))
            # v2.3.9fix(P2-4): 23.999 → h=23, m=round(59.94)=60，原实现不处理进位，
            # 得到 1440 分钟与 "23:60" 标签。补进位，与 datetime 语义一致。
            if m == 60:
                h += 1
                m = 0
            minutes = h * 60 + m
            lbl = f"{h:02d}:{m:02d}"
            TIME_CACHE.put(key, (minutes, lbl))
            return minutes
        else:
            minutes = INVALID_MINUTES
            lbl = key
            TIME_CACHE.put(key, (minutes, lbl))
            return minutes
    except Exception:
        pass

    pattern_match = _TIME_T_SLOT_RE.fullmatch(key)
    if pattern_match:
        try:
            slot = int(pattern_match.group(1))
            if 1 <= slot <= 96:
                minutes = (slot - 1) * 15
                lbl = f"{minutes//60:02d}:{minutes%60:02d}"
                TIME_CACHE.put(key, (minutes, lbl))
                return minutes
        except Exception:
            pass

    minutes = INVALID_MINUTES
    lbl = key
    TIME_CACHE.put(key, (minutes, lbl))
    return minutes


def _fmt_time(t) -> str:
    # v2.3.9fix(P2-4): _parse_min 存缓存用的 key 是规范化之后的（"8时" → "8:00"），
    # 而 _fmt_time 查的是 str(t) 原样，永远查不到，直接返回原字符串。
    # 图表 X 轴于是显示 "8时" 而不是 "08:00"。这里用同一套规范化生成 key。
    raw = str(t).strip()
    key = _normalize_fullwidth_chars(_normalize_time_column_name(raw))
    cached = TIME_CACHE.get(key)
    if not cached:
        _parse_min(t)
        cached = TIME_CACHE.get(key)
    return _clean_plot(cached[1] if cached and cached[0] != INVALID_MINUTES else raw)


def _fmt_date(d):
    try:
        dt = pd.to_datetime(d, errors='coerce')
        if pd.notna(dt):
            return dt.strftime('%Y-%m-%d')
    except Exception:
        pass
    s = str(d).strip()
    m = re.search(r'(\d{4}-\d{2}-\d{2})', s)
    if m:
        return m.group(1)
    return s.split()[0] if ' ' in s else s


def parse_flexible_time(s):
    s = s.strip().replace('：', ':')
    if ':' in s:
        parts = s.split(':')
        try:
            h, m = int(parts[0]), int(parts[1]) if len(parts) >= 2 else 0
        except Exception:
            raise ValueError(f"无法解析 '{s}'")
        if (0 <= h < 24 and 0 <= m < 60) or (h == 24 and m == 0):
            return h + m / 60.0
    if ' ' in s:
        parts = s.split()
        if len(parts) == 2:
            try:
                h, m = int(parts[0]), int(parts[1])
            except Exception:
                pass
            else:
                if (0 <= h < 24 and 0 <= m < 60) or (h == 24 and m == 0):
                    return h + m / 60.0
    try:
        v = float(s)
        if 0 <= v <= 24:
            return v
    except Exception:
        pass
    if s.isdigit() and len(s) <= 4:
        val = int(s)
        h = val // 100
        m = val % 100
        if (0 <= h < 24 and 0 <= m < 60) or (h == 24 and m == 0):
            return h + m / 60.0
    raise ValueError(f"无法解析 '{s}'，请使用 HH:MM、8.5 或 8 30 格式")


def _fmt_hour(h):
    hh = int(h)
    mm = int(round((h - hh) * 60))
    if mm == 60:
        hh += 1
        mm = 0
    return f"{hh:02d}:{mm:02d}"


def _expand_overnight(periods):
    res = []
    for p in periods:
        s, e, t = p["start"], p["end"], p["type"]
        if e < s:
            res.append({"start": s, "end": 24.0, "type": t})
            res.append({"start": 0.0, "end": e, "type": t})
        else:
            res.append({"start": s, "end": e, "type": t})
    return res


def _valid_periods(periods):
    """校验时段列表。返回 (ok, msg, warnings)。

    v2.3.25：原来直接做 `0 <= p["start"] <= 24`，遇到字符串或 None
    就抛 TypeError / KeyError，调用方（界面的 _check_conflicts / _save）
    没有 try，于是打开策略编辑窗口就崩。
    现在先做类型体检，不合法就当成校验失败返回，而不是抛异常。
    """
    if not periods:
        return True, "", []
    # 先验结构：缺键、非 dict、非数值都在这里拦
    for i, p in enumerate(periods):
        if not isinstance(p, dict):
            return False, f"第 {i + 1} 个时段不是有效对象: {p!r}", []
        if not {"start", "end", "type"} <= set(p):
            return False, f"第 {i + 1} 个时段缺字段（需 start/end/type）: {p!r}", []
        for k in ("start", "end"):
            v = p[k]
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                return False, f"第 {i + 1} 个时段的 {k} 不是数字: {v!r}", []
            if not (0 <= v <= 24):
                return False, f"时段越界: {p}", []
    errors = []
    for p in periods:
        if p["start"] == p["end"]:
            errors.append(f"时段开始与结束相同: {p}")
    expanded = _expand_overnight(periods)
    expanded.sort(key=lambda x: x["start"])
    conflicts = []
    for i in range(len(expanded) - 1):
        if expanded[i]["end"] > expanded[i + 1]["start"]:
            conflicts.append((expanded[i], expanded[i + 1]))
    if conflicts:
        msg = "时段重叠:"
        for a, b in conflicts:
            msg += f"\n  {a['start']}-{a['end']} 与 {b['start']}-{b['end']}"
        return False, msg, conflicts
    if errors:
        return False, "; ".join(errors), []
    return True, "", []


def _hour_x(h, pp):
    return h * pp


# ══════════════════ 日期解析与日类型 ══════════════════
def _parse_date_flexible(date_str: str):
    try:
        return datetime.strptime(date_str, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        pass
    for sep in ['/', '.', ' ']:
        if sep in date_str:
            parts = date_str.split(sep)
            if len(parts) == 3:
                try:
                    y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
                    return date(y, m, d)
                except (ValueError, TypeError):
                    pass
            elif len(parts) == 2:
                # v3.2fix: 日期列无年份时默认今年（C8：业务决策，非缺陷）
                try:
                    m, d = int(parts[0]), int(parts[1])
                    if 1 <= m <= 12 and 1 <= d <= 31:
                        return date(datetime.now().year, m, d)
                except (ValueError, TypeError):
                    pass
    _s8 = str(date_str).strip()
    # v2.3.3fix(I2): 8 位纯数字日期（20261001）此前解析为 None。
    if len(_s8) == 8 and _s8.isdigit():
        try:
            _d = date(int(_s8[:4]), int(_s8[4:6]), int(_s8[6:8]))
            return _d
        except (ValueError, TypeError):
            pass
    nums = re.findall(r'\d+', date_str)
    if len(nums) >= 3:
        try:
            y, m, d = int(nums[0]), int(nums[1]), int(nums[2])
            if 1 <= m <= 12 and 1 <= d <= 31:
                return date(y, m, d)
        except Exception:
            pass
    if len(nums) == 2:
        # v3.2fix: 日期列无年份时默认今年
        try:
            m, d = int(nums[0]), int(nums[1])
            if 1 <= m <= 12 and 1 <= d <= 31:
                return date(datetime.now().year, m, d)
        except Exception:
            pass
    return None


@lru_cache(maxsize=2048)
def _get_day_type(date_str: str, enable_holiday: bool = False) -> str:
    dt = _parse_date_flexible(date_str)
    if dt is None:
        log.debug(f"日期解析失败，按工作日处理: '{date_str}'")
        return 'weekday'

    if enable_holiday and _is_holiday_available():
        try:
            if is_workday(dt):
                return 'weekday'
            if is_holiday(dt):
                return 'holiday'
        except NotImplementedError:
            # v2.3.37：chinese_calendar 只覆盖 2004–2026（实测 1.11.0）。
            # 越界年份原本被下面的 except Exception 吞成 debug，
            # 用户看到的是 2027-10-01（国庆，周五）被当成「工作日」——
            # 节假日底色不对、图例统计也不对，而且完全无提示。
            #
            # 这不能靠升级库解决：2027 年的节假日安排国务院还没发。
            # 所以只能「降级 + 明确告知」：按普通周末算，并警告一次。
            _warn_holiday_out_of_range(dt.year)
        except Exception:
            log.debug(f"节假日判断异常，按普通周末处理: {date_str}", exc_info=True)
            pass

    if dt.weekday() >= 5:
        return 'weekend'
    return 'weekday'


def invalidate_day_type_cache():
    _get_day_type.cache_clear()


def _normalize_time_column_name(col_name: str) -> str:
    # v2.3.15fix: 下面三条都是真实存在的表头写法，原实现认不全：
    #   ① “8点30分”—— 原正则只写了「时」，同一种写法漏一半
    #   ② “零点” —— [时点] 前要求数字，中文数字进不来
    #   ③ “0800”/“2400” —— 四位纯数字 HHMM，采集系统导出常见
    _s = str(col_name).strip()
    if _s in ('零点', '零点钟', '零时'):
        return '0:00'
    m = re.match(r'^(\d{1,2})\s*[时点](?:钟)?$', _s)
    if m:
        hour = int(m.group(1))
        return f"{hour}:00"
    # 关键修法：[时点] 而不是 时；末尾的「分」可省略（"8点30" 也常见）
    m = re.match(r'^(\d{1,2})\s*[时点]\s*(\d{1,2})\s*分?$', _s)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2))
        return f"{hour}:{minute:02d}"
    # 四位纯数字 HHMM：仅当 HH<=24 且 MM<60 才算时刻，否则原样返回
    m = re.fullmatch(r'(\d{2})(\d{2})', _s)
    if m:
        hh, mi = int(m.group(1)), int(m.group(2))
        if mi < 60 and hh < 24:
            return f"{hh}:{mi:02d}"
        if hh == 24 and mi == 0:
            return '24:00'
    # 三位纯数字 HMM（"800" → 08:00）。H 只能是个位数，否则歧义太大。
    m = re.fullmatch(r'(\d)(\d{2})', _s)
    if m:
        hh, mi = int(m.group(1)), int(m.group(2))
        if mi < 60:
            return f"{hh}:{mi:02d}"
    return col_name


def resolve_24h_month(date_text, midnight_24_belongs_to="auto"):
    """K5 24:00 归属：给定该日（YYYY-MM-DD）的 24:00 时间点，返回它应计入的月份（1-12）。

    'auto' 保留原行为（24:00 归次日）；'next_day' 同；'prev_day' 归当日。
    """
    if midnight_24_belongs_to not in ("auto", "next_day", "prev_day"):
        raise ValueError(
            "midnight_24_belongs_to 必须为 auto / next_day / prev_day"
        )
    s = str(date_text).strip()[:10].replace("/", "-").replace(".", "-")
    parts = s.split("-")
    if len(parts) < 3:
        raise ValueError(f"无法解析日期: {date_text!r}")
    y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
    if midnight_24_belongs_to == "prev_day":
        return m
    from datetime import date, timedelta

    return (date(y, m, d) + timedelta(days=1)).month


def resolve_24h_ym(dt, combined, mode="auto"):
    """K5 24:00 归月（Series 版）：__dt__ + 原始文本 -> __ym__（"YYYY-MM"）。

    auto / next_day：__ym__ 就是 __dt__ 的年-月（旧行为，24:00 已折成次日 00:00）。
    prev_day：原始文本是 24:00 且 __dt__ 落在月初（跨月的那一条）时，
    __ym__ 归回原始日期所在月；只改归属月，不改 __dt__ / __date__ / __t__。
    月内的 24:00（次日不是 1 号）两口径同月，无需改。
    """
    if mode not in ("auto", "next_day", "prev_day"):
        raise ValueError("midnight_24_belongs_to 必须为 auto / next_day / prev_day")
    ym = dt.dt.strftime("%Y-%m")
    if mode != "prev_day":
        return ym
    mask = (
        combined.astype(str).str.contains(r"(?<!\d)24:00(?::00)?\s*$", na=False)
        & dt.notna()
        & dt.dt.day.eq(1)
    )
    if mask.any():
        src = dt[mask] - pd.Timedelta(days=1)
        ym.loc[mask] = [
            f"{d.year:04d}-{resolve_24h_month(d.date(), mode):02d}" for d in src
        ]
    return ym


def normalize_samples(times, values, sample_semantics="interval_average",
                      timestamp_position="start", step_minutes=None):
    """K2 采样语义：把时间戳归一成「左闭右开区间的起点」。

    timestamp_position='end' → 每个时间戳回移一个采样周期（step_minutes，未给取相邻差中位数）；
    'start' 原样。sample_semantics 仅校验取值（'interval_average' 值=区间均值；'instantaneous' 瞬时值）。
    返回 (归一后的时间列表, 数值列表)。电量 = sum(values) * step_minutes / 60。
    """
    if sample_semantics not in ("interval_average", "instantaneous"):
        raise ValueError("sample_semantics 必须为 interval_average 或 instantaneous")
    if timestamp_position not in ("start", "end"):
        raise ValueError("timestamp_position 必须为 start 或 end")

    ts = [float(t) for t in times]
    vs = [float(v) for v in values]

    if timestamp_position == "end":
        if step_minutes is None:
            diffs = [b - a for a, b in zip(ts, ts[1:]) if b > a]
            if not diffs:
                raise ValueError("时间戳不足，无法推断采样周期；请显式给 step_minutes")
            diffs.sort()
            step_minutes = diffs[len(diffs) // 2]
        ts = [t - float(step_minutes) for t in ts]

    return ts, vs
