# -*- coding: utf-8 -*-
"""时段模型：时间文本、跨夜展开、重叠校验、统计、模板、LoomGrid 互转。"""
from __future__ import annotations

import re

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from .constants import (
    MAX_NAME_LENGTH,
    MINUTES_PER_DAY,
    PRICE_TYPE_DISPLAY,
    PRICE_TYPES,
    STEP_MINUTES,
    STRATEGY_TEMPLATES,
    TYPE_LABELS,
    StudioError,
)

Period = dict[str, Any]

_DAY_SUFFIXES = ("(次日)", "（次日）", "(次日）", "（次日)")


# ---------------------------------------------------------------------------
# 时间文本
# ---------------------------------------------------------------------------

def minutes_to_text(minutes: float) -> str:
    """0..1440 分钟 → HH:MM（1440 显示为 24:00）。"""
    try:
        value = float(minutes)
    except (TypeError, ValueError):
        value = 0.0
    total = max(0, min(MINUTES_PER_DAY, int(round(value))))
    hour, minute = divmod(total, 60)
    return f"{hour:02d}:{minute:02d}"


def parse_time_text(text: str) -> int:
    """HH:MM / 830 / 8.5 小时 / 带「(次日)」后缀 → 分钟（0..1440）。"""
    raw = str(text).strip()
    for suffix in _DAY_SUFFIXES:
        if raw.endswith(suffix):
            raw = raw[: -len(suffix)].strip()
    raw = raw.replace("：", ":")
    if not raw:
        raise StudioError("时间不能为空")
    if ":" in raw:
        parts = raw.split(":")
        if len(parts) != 2:
            raise StudioError(f"无法识别时间：{text}")
        try:
            hour = int(parts[0])
            minute = int(parts[1])
        except ValueError as exc:
            raise StudioError(f"无法识别时间：{text}") from exc
        if not 0 <= hour <= 24 or not 0 <= minute < 60:
            raise StudioError(f"时间超出范围：{text}")
        total = hour * 60 + minute
        if total > MINUTES_PER_DAY:
            raise StudioError(f"时间超出范围：{text}")
        return total
    if re.fullmatch(r"[0-9]{3,4}", raw):
        hour = int(raw[:-2])
        minute = int(raw[-2:])
        if not 0 <= minute < 60 or hour > 24:
            raise StudioError(f"时间超出范围：{text}")
        total = hour * 60 + minute
        if total > MINUTES_PER_DAY:
            raise StudioError(f"时间超出范围：{text}")
        return total
    if re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", raw):
        hours = float(raw)
        if not 0.0 <= hours <= 24.0:
            raise StudioError(f"时间超出范围：{text}")
        return int(round(hours * 60))
    raise StudioError(f"无法识别时间：{text}")


# ---------------------------------------------------------------------------
# 类型 / 电价类型
# ---------------------------------------------------------------------------

def parse_type(value: Any) -> str:
    text = str(value).strip()
    if text in ("charge", "充电"):
        return "charge"
    if text in ("discharge", "放电"):
        return "discharge"
    raise StudioError(f"充放类型无效：{value}")


def normalize_price_type(value: Any, default: str = "flat") -> str:
    if value is None or value == "":
        return default
    text = str(value).strip()
    if text in PRICE_TYPES:
        return text
    for key, label in PRICE_TYPE_DISPLAY.items():
        if text == label:
            return key
    raise StudioError(f"电价时段类型无效：{value}")


def make_period(start: int, end: int, type_: str = "charge", price_type: str = "flat") -> Period:
    return {
        "start": int(start),
        "end": int(end),
        "type": parse_type(type_),
        "price_type": normalize_price_type(price_type),
    }


def clean_periods(periods: Iterable[Mapping[str, Any]]) -> list[Period]:
    """防御性拷贝 + 规范化；结构非法直接抛 StudioError。"""
    result: list[Period] = []
    for index, raw in enumerate(periods):
        if not isinstance(raw, Mapping):
            raise StudioError(f"第 {index + 1} 个时段格式错误")
        try:
            start = int(round(float(raw["start"])))
            end = int(round(float(raw["end"])))
        except (KeyError, TypeError, ValueError) as exc:
            raise StudioError(f"第 {index + 1} 个时段格式错误") from exc
        result.append({
            "start": start,
            "end": end,
            "type": parse_type(raw.get("type", "charge")),
            "price_type": normalize_price_type(raw.get("price_type", "flat")),
        })
    return result


# ---------------------------------------------------------------------------
# 跨夜 / 重叠 / 校验
# ---------------------------------------------------------------------------

def expand_overnight(periods: Sequence[Mapping[str, Any]]) -> list[Period]:
    """把 end <= start 的跨夜时段拆成 [start,1440] 与 [0,end]；不修改输入。"""
    result: list[Period] = []
    for index, p in enumerate(periods):
        start = int(p.get("start", 0))
        end = int(p.get("end", 0))
        type_ = str(p.get("type", "charge"))
        price_type = str(p.get("price_type", "flat"))
        if end <= start:
            if start < MINUTES_PER_DAY:
                result.append({
                    "start": start, "end": MINUTES_PER_DAY, "type": type_,
                    "orig_start": start, "orig_end": end, "split": "first",
                    "price_type": price_type, "index": index,
                })
            if end > 0:
                result.append({
                    "start": 0, "end": end, "type": type_,
                    "orig_start": start, "orig_end": end, "split": "second",
                    "price_type": price_type, "index": index,
                })
        else:
            result.append({
                "start": start, "end": end, "type": type_,
                "orig_start": start, "orig_end": end, "split": None,
                "price_type": price_type, "index": index,
            })
    return result


def _expanded_intervals(periods: Sequence[Mapping[str, Any]]) -> list[tuple[int, int, int]]:
    """展开跨夜 → [(start, end, index)]，按 (start, end) 升序。"""
    indexed: list[tuple[int, int, int]] = []
    for index, p in enumerate(periods):
        start = int(p.get("start", 0))
        end = int(p.get("end", 0))
        if end <= start:
            if start < MINUTES_PER_DAY:
                indexed.append((start, MINUTES_PER_DAY, index))
            if end > 0:
                indexed.append((0, end, index))
        else:
            indexed.append((start, end, index))
    indexed.sort(key=lambda item: (item[0], item[1]))
    return indexed


def _overlap_pairs(periods: Sequence[Mapping[str, Any]]) -> list[tuple[tuple[int, int, int], tuple[int, int, int]]]:
    """所有重叠区间对（扫描线：维护「当前最远右端点」的区间，不只比较相邻两段）。

    嵌套/多重叠（A 跨住 B、C 两段）时，只比较相邻两段会漏掉 C；这里按最大 end 扫一遍。
    """
    pairs: list[tuple[tuple[int, int, int], tuple[int, int, int]]] = []
    best: tuple[int, int, int] | None = None
    for item in _expanded_intervals(periods):
        if best is not None and item[0] < best[1]:
            pairs.append((best, item))
        if best is None or item[1] > best[1]:
            best = item
    return pairs


def detect_overlap(periods: Sequence[Mapping[str, Any]]) -> list[int]:
    """返回参与重叠的行下标（展开跨夜后扫描线；嵌套/多重叠的每一行都标出）。"""
    rows: set[int] = set()
    for first, second in _overlap_pairs(periods):
        rows.add(first[2])
        rows.add(second[2])
    return sorted(rows)


def validate_periods(periods: Sequence[Mapping[str, Any]]) -> list[str]:
    """返回中文错误列表；空列表 = 合法。"""
    errors: list[str] = []
    for index, p in enumerate(periods):
        try:
            start = int(p.get("start", -1))
            end = int(p.get("end", -1))
        except (TypeError, ValueError):
            errors.append(f"第 {index + 1} 行：时间格式无效")
            continue
        row = index + 1
        if not 0 <= start <= MINUTES_PER_DAY:
            errors.append(f"第 {row} 行：开始时间 {minutes_to_text(start)} 超出范围")
        if not 0 <= end <= MINUTES_PER_DAY:
            errors.append(f"第 {row} 行：结束时间 {minutes_to_text(end)} 超出范围")
        if start == end:
            errors.append(f"第 {row} 行：开始时间与结束时间相同")
        if p.get("type") not in ("charge", "discharge"):
            errors.append(f"第 {row} 行：充放类型无效（需为充电或放电）")
        price_type = p.get("price_type", "flat")
        if price_type not in PRICE_TYPES:
            errors.append(f"第 {row} 行：电价类型无效（需为尖峰/峰/平/谷/深谷）")
    seen_pairs: set[tuple[int, int]] = set()
    overlap_msgs: list[str] = []
    for first, second in _overlap_pairs(periods):
        key = (min(first[2], second[2]), max(first[2], second[2]))
        if key in seen_pairs:
            continue
        seen_pairs.add(key)
        overlap_msgs.append(
            "时段重叠："
            f"{minutes_to_text(first[0])}-{minutes_to_text(first[1])}"
            " 与 "
            f"{minutes_to_text(second[0])}-{minutes_to_text(second[1])}"
        )
        if len(overlap_msgs) >= 6:
            break
    errors.extend(overlap_msgs)
    return errors


def period_duration(period: Mapping[str, Any]) -> int:
    start = int(period.get("start", 0))
    end = int(period.get("end", 0))
    if end <= start:
        return max(0, MINUTES_PER_DAY - start + end)
    return max(0, end - start)


def period_stats(periods: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    charge = 0
    discharge = 0
    for p in periods:
        duration = period_duration(p)
        if p.get("type") == "charge":
            charge += duration
        elif p.get("type") == "discharge":
            discharge += duration
    standby = max(0, MINUTES_PER_DAY - charge - discharge)
    return {
        "count": len(periods),
        "chargeMinutes": charge,
        "dischargeMinutes": discharge,
        "standbyMinutes": standby,
        "chargeHours": round(charge / 60.0, 2),
        "dischargeHours": round(discharge / 60.0, 2),
        "standbyHours": round(standby / 60.0, 2),
    }


def display_rows(periods: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """给 QML 表格用的只读行（文本、时长、跨夜、冲突标记）。"""
    overlap = set(detect_overlap(periods))
    invalid: set[int] = set()
    for index, p in enumerate(periods):
        start = p.get("start", -1)
        end = p.get("end", -1)
        in_range = (
            isinstance(start, int) and isinstance(end, int)
            and 0 <= start <= MINUTES_PER_DAY and 0 <= end <= MINUTES_PER_DAY
        )
        if not in_range or start == end:
            invalid.add(index)
        if p.get("type") not in ("charge", "discharge") or p.get("price_type", "flat") not in PRICE_TYPES:
            invalid.add(index)
    rows: list[dict[str, Any]] = []
    for index, p in enumerate(periods):
        start = int(p.get("start", 0))
        end = int(p.get("end", 0))
        type_ = str(p.get("type", "charge"))
        price_type = str(p.get("price_type", "flat"))
        duration = period_duration(p)
        hours, minutes = divmod(duration, 60)
        rows.append({
            "index": index,
            "start": start,
            "end": end,
            "startText": minutes_to_text(start),
            "endText": minutes_to_text(end),
            "endSuffix": "（次日）" if end <= start else "",
            "type": type_,
            "typeLabel": TYPE_LABELS.get(type_, type_),
            "priceType": price_type,
            "priceLabel": PRICE_TYPE_DISPLAY.get(price_type, price_type),
            "durationText": f"{hours}小时{minutes}分" if minutes else f"{hours}小时",
            "overnight": end <= start,
            "conflict": index in overlap,
            "invalid": index in invalid,
        })
    return rows


# ---------------------------------------------------------------------------
# 模板
# ---------------------------------------------------------------------------

def template_names() -> list[str]:
    return list(STRATEGY_TEMPLATES.keys())


def apply_template(name: str) -> list[Period]:
    if name not in STRATEGY_TEMPLATES:
        raise StudioError(f"未知策略模板：{name}")
    return [dict(p) for p in STRATEGY_TEMPLATES[name]]


# ---------------------------------------------------------------------------
# LoomGrid 小时制 ↔ 分钟制
# ---------------------------------------------------------------------------

def to_loomgrid_periods(periods: Sequence[Mapping[str, Any]]) -> list[Period]:
    """分钟制 → LoomGrid 既有小时制时段（保留 price_type 可选键）。"""
    result: list[Period] = []
    for p in periods:
        result.append({
            "start": round(int(p.get("start", 0)) / 60.0, 4),
            "end": round(int(p.get("end", 0)) / 60.0, 4),
            "type": str(p.get("type", "charge")),
            "price_type": normalize_price_type(p.get("price_type", "flat")),
        })
    return result


def from_loomgrid_periods(periods: Sequence[Mapping[str, Any]]) -> list[Period]:
    """LoomGrid 小时制 → 分钟制；缺 price_type 时按 flat。"""
    result: list[Period] = []
    for index, p in enumerate(periods):
        try:
            start = int(round(float(p.get("start", 0)) * 60))
            end = int(round(float(p.get("end", 0)) * 60))
        except (TypeError, ValueError) as exc:
            raise StudioError(f"第 {index + 1} 个时段时间无效") from exc
        start = max(0, min(MINUTES_PER_DAY, start))
        end = max(0, min(MINUTES_PER_DAY, end))
        result.append({
            "start": start,
            "end": end,
            "type": "charge" if str(p.get("type")) in ("charge", "充电") else "discharge",
            "price_type": normalize_price_type(p.get("price_type", "flat")),
        })
    return result


# ---------------------------------------------------------------------------
# 名称
# ---------------------------------------------------------------------------

_ILLEGAL_NAME_CHARS = set('/\\:*?"<>|')


def is_clean_name(name: str) -> bool:
    text = str(name).strip()
    return bool(text) and not any(ch in _ILLEGAL_NAME_CHARS for ch in text)


def sanitize_name(name: str) -> str:
    text = str(name).strip()[:MAX_NAME_LENGTH]
    for ch in _ILLEGAL_NAME_CHARS:
        text = text.replace(ch, "_")
    return text


__all__ = [
    "Period",
    "apply_template",
    "clean_periods",
    "detect_overlap",
    "display_rows",
    "expand_overnight",
    "from_loomgrid_periods",
    "is_clean_name",
    "make_period",
    "minutes_to_text",
    "normalize_price_type",
    "parse_time_text",
    "parse_type",
    "period_duration",
    "period_stats",
    "sanitize_name",
    "template_names",
    "to_loomgrid_periods",
    "validate_periods",
    "STEP_MINUTES",
]
