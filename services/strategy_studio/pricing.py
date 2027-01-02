# -*- coding: utf-8 -*-
"""电价：默认值推导（按省分时电价浮比）与由省政策直接推导充放策略。"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from .constants import (
    DEFAULT_PRICES,
    PRICE_TYPE_DISPLAY,
    PRICE_TYPES,
    StudioError,
)


def normalize_prices(prices: Mapping[str, Any] | None) -> dict[str, float]:
    from .battery import _as_float

    result = dict(DEFAULT_PRICES)
    if prices:
        for key in PRICE_TYPES:
            if key in prices and prices[key] is not None:
                value = _as_float(prices[key], f"{PRICE_TYPE_DISPLAY[key]}电价")
                if not 0.0 <= value <= 10.0:
                    raise StudioError(f"{PRICE_TYPE_DISPLAY[key]}电价必须在 0~10 元/kWh")
                result[key] = value
    return result


def price_map_from_tou(province: str, month: int | None = None, flat_price: float = 0.7) -> dict[str, float]:
    """按省分时电价政策的浮比推一套电价假设（平段价 × 各段比例）。

    无深谷政策时深谷按谷价；无尖峰政策时尖峰按峰价（与 services.tou 的「尖峰按峰」口径一致）。
    找不到该省政策时返回默认值。
    """
    try:
        from services.tou import PROVINCE_TOU
    except Exception:
        return dict(DEFAULT_PRICES)
    spec = PROVINCE_TOU.get(province) or {}
    months = spec.get("months") or {}
    entry = None
    if month is not None:
        entry = months.get(str(int(month)))
        if entry is None:
            # 该月没有政策数据 → 默认五段电价（不借用别的月份，与界面「按默认五段电价估算」一致）
            return dict(DEFAULT_PRICES)
    elif months:
        entry = next(iter(months.values()))
    ratios = (entry or {}).get("ratios") or {}
    if not ratios:
        return dict(DEFAULT_PRICES)
    flat = float(flat_price)
    peak_ratio = float(ratios.get("peak", 1.0) or 1.0)
    sharp_ratio = float(ratios.get("sharp", peak_ratio) or peak_ratio)
    valley_ratio = float(ratios.get("valley", DEFAULT_PRICES["valley"] / flat))
    deep_ratio = float(ratios.get("deep", valley_ratio) or valley_ratio)
    return {
        "spike": round(flat * sharp_ratio, 4),
        "peak": round(flat * peak_ratio, 4),
        "flat": round(flat, 4),
        "valley": round(flat * valley_ratio, 4),
        "deep_valley": round(flat * deep_ratio, 4),
    }


def _split_hour_interval(start: float, end: float) -> list[tuple[float, float]]:
    if end > start:
        return [(start, end)]
    parts: list[tuple[float, float]] = []
    if start < 24.0:
        parts.append((start, 24.0))
    if end > 0.0:
        parts.append((0.0, end))
    return parts


def _overlaps(intervals: Sequence[Sequence[float]] | None, start: float, end: float) -> bool:
    if not intervals:
        return False
    pieces = _split_hour_interval(start, end)
    for raw in intervals:
        try:
            a, b = float(raw[0]), float(raw[1])
        except (TypeError, ValueError, IndexError):
            continue
        for s, e in pieces:
            for p, q in _split_hour_interval(a, b):
                if p < e and s < q:
                    return True
    return False


def derive_from_tou(province: str, month: int | None = None) -> list[dict[str, Any]]:
    """用 services.tou 的省电价政策推导一份分钟制策略（含 price_type）。"""
    try:
        from services import tou as tou_service
    except Exception:
        return []
    entry = tou_service.effective_entry(province)
    if not entry:
        return []
    months = entry.get("months") or {}
    tou = None
    if month is not None:
        tou = months.get(str(int(month)))
    if tou is None:
        tou = months.get("1") or next(iter(months.values()), None)
    if not tou:
        return []
    try:
        derived = tou_service.derive_periods(tou)
    except Exception:
        return []
    result: list[dict[str, Any]] = []
    for p in derived:
        try:
            start_h = float(p["start"])
            end_h = float(p["end"])
        except (KeyError, TypeError, ValueError):
            continue
        start = int(round(start_h * 60))
        end = int(round(end_h * 60))
        type_ = "charge" if str(p.get("type")) == "charge" else "discharge"
        if type_ == "charge":
            price_type = "deep_valley" if _overlaps(tou.get("deep"), start_h, end_h) else "valley"
        else:
            price_type = "spike" if _overlaps(tou.get("sharp"), start_h, end_h) else "peak"
        result.append({"start": start, "end": end, "type": type_, "price_type": price_type})
    result.sort(key=lambda item: (item["start"], item["end"]))
    return result


__all__ = [
    "normalize_prices",
    "price_map_from_tou",
    "derive_from_tou",
]
