"""Ultra 时间归一、日类型与 24:00 归属兼容层。"""

from __future__ import annotations

import re
import threading
from datetime import date, datetime
from functools import lru_cache
from importlib import import_module

from core import timegrid as _timegrid


_normalize_time_column_name = _timegrid._normalize_time_column_name
_parse_min = _timegrid._parse_min

_FULLWIDTH_TRANS_TABLE = str.maketrans(
    {
        **{chr(i): chr(i - 0xFEE0) for i in range(0xFF01, 0xFF5F)},
        "\u3000": " ",
    }
)

_RE_CN_HOUR = re.compile(r"^(\d{1,2})\s*[时点]\s*$")
_RE_CN_HM = re.compile(
    r"^(\d{1,2})\s*[时点]\s*(\d{1,2})\s*分?$"
)
_RE_COLON_SUFFIX = re.compile(
    r"^(\d{1,2}):(\d{2})(?::00)?(?:\s*(?:时|分))?$"
)
_RE_DIGITS_ALL = re.compile(r"\d+")

_24H_LOCK = threading.Lock()
_24H_BELONGS_TO_CURRENT_MONTH = False

_HOLIDAY_LOCK = threading.Lock()
_HOLIDAY_OVERRIDE = None


@lru_cache(maxsize=None)
def _find_existing(*names):
    """优先定位拥有完整读写接口的原始模块。"""
    for module_name in (
        "pro_max.plot.ultra_ingest",
        "core.timegrid",
        "core.ingest",
    ):
        try:
            module = import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name == module_name:
                continue
            raise

        if all(callable(getattr(module, name, None)) for name in names):
            return module

    return None


def _normalize_fullwidth_chars(s: str) -> str:
    if not isinstance(s, str):
        return s

    owner = _find_existing("_normalize_fullwidth_chars")

    if owner is not None:
        return owner._normalize_fullwidth_chars(s)

    return s.strip().translate(_FULLWIDTH_TRANS_TABLE)


def _normalize_time_key(key: str) -> str:
    owner = _find_existing("_normalize_time_key")

    if owner is not None:
        return owner._normalize_time_key(key)

    key = key.strip().translate(_FULLWIDTH_TRANS_TABLE)

    match = _RE_CN_HOUR.match(key)

    if match:
        return f"{int(match.group(1))}:00"

    match = _RE_CN_HM.match(key)

    if match:
        return f"{int(match.group(1))}:{int(match.group(2)):02d}"

    match = _RE_COLON_SUFFIX.match(key)

    if match:
        return f"{match.group(1)}:{match.group(2)}"

    return key


def _set_24h_belong(flag: bool):
    global _24H_BELONGS_TO_CURRENT_MONTH

    owner = _find_existing("_get_24h_belong", "_set_24h_belong")

    if owner is not None:
        owner._set_24h_belong(flag)
        return

    with _24H_LOCK:
        _24H_BELONGS_TO_CURRENT_MONTH = flag


def _get_24h_belong():
    owner = _find_existing("_get_24h_belong", "_set_24h_belong")

    if owner is not None:
        return owner._get_24h_belong()

    with _24H_LOCK:
        return _24H_BELONGS_TO_CURRENT_MONTH


def _is_holiday_available():
    with _HOLIDAY_LOCK:
        override = _HOLIDAY_OVERRIDE

    if override is not None:
        return override

    return _timegrid._is_holiday_available()


def _set_holiday_available(flag: bool):
    global _HOLIDAY_OVERRIDE

    setter = getattr(_timegrid, "_set_holiday_available", None)

    if callable(setter):
        setter(flag)

        with _HOLIDAY_LOCK:
            _HOLIDAY_OVERRIDE = None
    else:
        with _HOLIDAY_LOCK:
            _HOLIDAY_OVERRIDE = flag

    _get_day_type.cache_clear()  # type: ignore[attr-defined]

    clear = getattr(_timegrid._get_day_type, "cache_clear", None)

    if callable(clear):
        clear()


def _parse_date_flexible(date_str: str):
    """补齐 Ultra 的 YYYYMMDD 及无年份日期处理。"""
    if not isinstance(date_str, str):
        return None

    text = date_str.strip()

    if len(text) == 8 and text.isdigit():
        try:
            return date(
                int(text[:4]),
                int(text[4:6]),
                int(text[6:8]),
            )
        except (ValueError, TypeError):
            return None

    nums = _RE_DIGITS_ALL.findall(text)

    if len(nums) == 2:
        try:
            return date(
                datetime.now().year,
                int(nums[0]),
                int(nums[1]),
            )
        except (ValueError, TypeError):
            return None

    try:
        result = _timegrid._parse_date_flexible(text)
    except (TypeError, ValueError, OverflowError):
        result = None

    if result is not None:
        if isinstance(result, datetime):
            return result.date()
        return result

    if len(nums) >= 3:
        try:
            return date(
                int(nums[0]),
                int(nums[1]),
                int(nums[2]),
            )
        except (TypeError, ValueError):
            pass

    return None


@lru_cache(maxsize=2048)
def _cached_day_type(date_str, enable_holiday, current_year):
    dt = _parse_date_flexible(date_str)

    if dt is None:
        return "weekday"

    if enable_holiday and _is_holiday_available():
        return _timegrid._get_day_type(
            dt.isoformat(),
            enable_holiday=True,
        )

    return "weekend" if dt.weekday() >= 5 else "weekday"


def _get_day_type(date_str: str, enable_holiday: bool = False) -> str:
    return _cached_day_type(
        date_str,
        enable_holiday,
        datetime.now().year,
    )


_get_day_type.cache_clear = _cached_day_type.cache_clear  # type: ignore[attr-defined]
_get_day_type.cache_info = _cached_day_type.cache_info  # type: ignore[attr-defined]
