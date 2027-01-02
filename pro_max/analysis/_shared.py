"""Ultra 分析层共享常量和时间/时段工具的衔接。"""

from __future__ import annotations

from typing import Any

import numpy as np

from . import _source


_BINDINGS: dict[str, Any] = {}
_MISSING = object()

# source() 允许 fallback 到 DEFAULT_API 的符号白名单（见 source()）。
_SOURCE_FALLBACK = frozenset({
    "_parse_min",
    "_normalize_time_column_name",
    "_expand_overnight",
    "PeriodType",
    "BESS_SOC_MIN",
    "BESS_SOC_MAX",
})


def bind_source(**symbols: Any) -> None:
    """启动阶段绑定上一单已迁移的共享符号；不应在计算过程中切换。"""
    _BINDINGS.update(symbols)


def source(name: str, default: Any = _MISSING) -> Any:
    if name in _BINDINGS:
        return _BINDINGS[name]

    if hasattr(_source, name):
        return getattr(_source, name)

    # 运行时不调 bind_source → 之前这里直接 RuntimeError。补一条 UltraAPI（DEFAULT_API）
    # 兜底（GPT 复审：限定允许回退的符号，保留旧日抛错契约）。
    # 只放 extensions / 模拟器需要的那几个；其余未绑符号仍然抛。
    api = getattr(_source, "DEFAULT_API", None)
    if api is not None and name in _SOURCE_FALLBACK:
        value = api.get(name, _MISSING)
        if value is not _MISSING and value is not None:
            return value

    if default is not _MISSING:
        return default

    raise RuntimeError(
        f"分析层缺少共享符号 {name!r}；"
        f"请从上一单对应模块通过 bind_source({name}=...) 绑定"
    )


def soc_limits() -> tuple[float, float]:
    return float(source("BESS_SOC_MIN")), float(source("BESS_SOC_MAX"))


def parse_min(value) -> float:
    return source("_parse_min")(value)


def normalized_hours(time_labels) -> np.ndarray:
    normalize = source("_normalize_time_column_name")
    parse = source("_parse_min")
    return np.asarray(
        [parse(normalize(t)) / 60.0 for t in time_labels],
        dtype=np.float64,
    )


def raw_hours(time_labels, n_points: int) -> np.ndarray:
    parse = source("_parse_min")
    return np.asarray(
        [
            parse(t) / 60.0 if isinstance(t, str)
            else i / n_points * 24
            for i, t in enumerate(time_labels)
        ],
        dtype=np.float64,
    )


def expand_periods(periods):
    return source("_expand_overnight")(periods) if periods else []


def period_kind(value, *, extended: bool = False) -> int:
    """0=其他，1=充电，2=放电。"""
    period_type = source("PeriodType")

    charge: tuple[str, ...] = (period_type.CHARGE, period_type.CHARGE_LABEL)
    discharge: tuple[str, ...] = (period_type.DISCHARGE, period_type.DISCHARGE_LABEL)

    if extended:
        charge += ("charge", "valley", "充电")
        discharge += ("discharge", "peak", "放电")

    if value in charge:
        return 1
    if value in discharge:
        return 2
    return 0


def normalize_extension_periods(periods):
    """保留旧扩展入口对三元组时段的转换规则。"""
    if not periods:
        return periods

    first = periods[0]
    if not isinstance(first, (tuple, list)) or len(first) != 3:
        return periods

    period_type = source("PeriodType")
    return [
        {
            "start": float(start),
            "end": float(end),
            "type": (
                period_type.CHARGE
                if str(kind) in ("charge", "valley", "充电")
                else period_type.DISCHARGE
            ),
        }
        for start, end, kind in periods
    ]


def segment_codes(hours, periods, *, extended=False) -> np.ndarray:
    """第一命中段优先；包括未知类型占位段。"""
    hours = np.asarray(hours, dtype=np.float64)
    assigned = np.zeros(hours.size, dtype=bool)
    codes = np.zeros(hours.size, dtype=np.int8)

    for period in expand_periods(periods):
        start = period["start"]
        end = period["end"]

        if start <= end:
            hit = (hours >= start) & (hours < end)
        else:
            hit = (hours >= start) | (hours < end)

        hit &= ~assigned
        if not hit.any():
            continue

        assigned |= hit
        codes[hit] = period_kind(period["type"], extended=extended)

    return codes
