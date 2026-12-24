"""Ultra 电价时段归一化、跨夜拆分与合法性检查。"""

from __future__ import annotations

from enum import Enum


CHARGE = "charge"
DISCHARGE = "discharge"

_CHARGE_EN = frozenset(("charge", "valley", "deep_valley"))
_DISCHARGE_EN = frozenset(("discharge", "peak", "sharp_peak"))

_CHARGE_CN = frozenset(("低谷", "深谷", "充电", "充电(低谷)"))
_DISCHARGE_CN = frozenset(("高峰", "尖峰", "放电", "放电(高峰)"))


def _to_hour(value):
    """数值小时或 HH:MM[:SS] 转换为十进制小时。"""
    if isinstance(value, str):
        text = value.strip().replace("：", ":")

        if ":" in text:
            parts = text.split(":")

            if len(parts) not in (2, 3):
                raise ValueError(f"无效时间端点: {value!r}")

            hour = float(parts[0])
            minute = float(parts[1])
            second = float(parts[2]) if len(parts) == 3 else 0.0

            if not 0 <= minute < 60 or not 0 <= second < 60:
                raise ValueError(f"无效时间端点: {value!r}")

            return hour + minute / 60.0 + second / 3600.0

        return float(text)

    return float(value)


def _canon_period_type(t):
    if t is None:
        return None

    raw = t.value if isinstance(t, Enum) else t
    s = str(raw).strip()
    lower = s.lower()

    if lower in _CHARGE_EN or s in _CHARGE_CN:
        return CHARGE

    if lower in _DISCHARGE_EN or s in _DISCHARGE_CN:
        return DISCHARGE

    return t


def _is_seasonal_periods(periods):
    return bool(
        isinstance(periods, (tuple, list))
        and periods
        and isinstance(periods[0], (tuple, list))
        and len(periods[0]) >= 2
        and isinstance(periods[0][0], (tuple, list))
        and isinstance(periods[0][1], list)
    )


def _normalize_periods(periods):
    """统一字典/三元组/字符串端点，并拒绝未展平的季节结构。"""
    if not periods:
        return []

    if _is_seasonal_periods(periods):
        raise ValueError(
            "分层(按月份分组)的时段格式不能直接传给算法层；"
            "请先按月份选出一套时段再展平为 [(start, end, type), ...]"
        )

    out = []

    for p in periods:
        if isinstance(p, dict):
            start = p.get("start")
            end = p.get("end")
            ptype = p.get("type")
        elif isinstance(p, (tuple, list)) and len(p) >= 3:
            start, end, ptype = p[:3]
        else:
            continue

        if ptype is None:
            continue

        out.append(
            {
                "start": _to_hour(start),
                "end": _to_hour(end),
                "type": _canon_period_type(ptype),
            }
        )

    return out


def _expand_overnight(periods):
    result = []

    for period in _normalize_periods(periods):
        start = period["start"]
        end = period["end"]
        ptype = period["type"]

        if end < start:
            result.append(
                {"start": start, "end": 24.0, "type": ptype}
            )
            result.append(
                {"start": 0.0, "end": end, "type": ptype}
            )
        else:
            result.append(
                {"start": start, "end": end, "type": ptype}
            )

    return result


def _valid_periods(periods):
    """返回 (valid, message, conflicts)。相邻端点允许相等。"""
    periods = _normalize_periods(periods)

    if not periods:
        return True, "", []

    errors = []

    for period in periods:
        start = period["start"]
        end = period["end"]

        if not (0 <= start <= 24 and 0 <= end <= 24):
            errors.append(f"时段越界: {period}")

        if start == end:
            errors.append(f"时段开始与结束相同: {period}")

    expanded = _expand_overnight(periods)
    expanded.sort(key=lambda item: item["start"])

    conflicts = []

    for prev, curr in zip(expanded, expanded[1:], strict=False):
        if prev["end"] > curr["start"]:
            conflicts.append((prev, curr))

    if conflicts:
        message = "时段重叠:"

        for a, b in conflicts:
            message += (
                f"\n  {a['start']}-{a['end']} 与 "
                f"{b['start']}-{b['end']}"
            )

        return False, message, conflicts

    for seg in expanded:
        if abs(seg["start"] - seg["end"]) < 0.001:
            errors.append(
                f"零时长时段: start={seg['start']}, end={seg['end']}"
            )

    if errors:
        return False, "; ".join(errors), []

    return True, "", []
