# -*- coding: utf-8 -*-
"""福建分时时段（依据 闽发改规〔2023〕8号 + 联星 12 个月账单反算）。

谷 00:00-08:00；峰 10:00-12:00 / 15:00-20:00 / 21:00-22:00；
尖峰 11:00-12:00 / 17:00-18:00（政策为 7-9 月；账单反算为全年执行 → sharp_all_year=True 默认）；
其余为平。
"""
from __future__ import annotations

from datetime import datetime


def tou_of(dt: datetime, sharp_all_year: bool = True) -> str:
    h = dt.hour
    if h == 11 or h == 17:
        if sharp_all_year or dt.month in (7, 8, 9):
            return "sharp"
    if h < 8:
        return "valley"
    if (10 <= h < 12) or (15 <= h < 20) or (21 <= h < 22):
        return "peak"
    return "flat"
