# -*- coding: utf-8 -*-
"""超越原版：策略最优求解（复用 LoomGrid MILP 调度器）与按省电价的年度收益预测。"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from .battery import normalize_battery, normalize_prices, simulate
from .constants import MINUTES_PER_DAY, PRICE_TYPES, StudioError
from .periods import expand_overnight
from .pricing import price_map_from_tou

_MONTH_DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
_SLOT_CHOICES = (5, 10, 15, 30, 60)


def _minute_price_types(periods: Sequence[dict[str, Any]]) -> list[str]:
    types = ["flat"] * MINUTES_PER_DAY
    for item in expand_overnight(periods):
        start = max(0, min(MINUTES_PER_DAY, int(item["start"])))
        end = max(0, min(MINUTES_PER_DAY, int(item["end"])))
        price_type = str(item.get("price_type", "flat"))
        if price_type not in PRICE_TYPES:
            price_type = "flat"
        for minute in range(start, end):
            types[minute] = price_type
    return types


def optimize_schedule(
    periods: Sequence[dict[str, Any]],
    battery: Any = None,
    prices: Any = None,
    slot_minutes: int = 30,
) -> dict[str, Any]:
    """以当前草稿的「电价时段标注」为价格版图，用 MILP 求 24h 最优充放（日循环闭环）。

    - 把 1440 分钟按 slot_minutes 切成等长槽；槽价 = 槽内分钟电价均值；
    - 调 algorithms.dispatch.optimal_dispatch_lp（零负荷、购售价相同、期末 SOC=期初）；
    - 把 LP 的连续功率量化为槽内整分钟满功率时段（保持每分钟只属于一个时段）：
      部分功率按槽内逐分钟电价挑「充电最便宜 / 放电最贵」的分钟，同价取靠前的；
    - 合并连续分钟时「状态或电价类型变化」就拆段 —— 结果里的 price_type 覆盖到分钟级后
      与求解用的逐分钟电价版图完全一致（simulate 复算不会因合并而改价）；
    - 再用本项目 simulate 复核（SOC 上下限、效率、截断）并返回实际净收益。
    """
    battery_n = normalize_battery(battery)
    prices_n = normalize_prices(prices)
    slot = int(slot_minutes)
    if slot not in _SLOT_CHOICES or MINUTES_PER_DAY % slot:
        slot = 30
    count = MINUTES_PER_DAY // slot

    types = _minute_price_types(periods)
    slot_prices: list[float] = []
    for index in range(count):
        chunk = types[index * slot:(index + 1) * slot]
        slot_prices.append(sum(prices_n[pt] for pt in chunk) / float(len(chunk)))
    if max(slot_prices) - min(slot_prices) < 1e-9:
        raise StudioError("当前电价时段没有价差（全部同价），无法优化；请先设置尖/峰/平/谷/深谷")

    power = max(battery_n["charge_power"], battery_n["discharge_power"])
    if power <= 0:
        raise StudioError("充放功率必须大于 0 才能求解")
    if battery_n["soc_max"] <= battery_n["soc_min"]:
        raise StudioError("SOC 上下限无效")

    try:
        import numpy as np
        from algorithms.dispatch import optimal_dispatch_lp
    except Exception as exc:  # scipy/numpy 缺失：给出可读错误而不是崩溃
        raise StudioError(f"最优求解不可用（需要 numpy + scipy>=1.9）：{exc}") from exc

    try:
        result = optimal_dispatch_lp(
            np.zeros(count, dtype=float),
            np.asarray(slot_prices, dtype=float),
            np.asarray(slot_prices, dtype=float),
            batt_kwh=battery_n["capacity"],
            Pmax=power,
            eta_c=battery_n["efficiency"],
            eta_d=battery_n["efficiency"],
            soc_min=battery_n["soc_min"] / 100.0,
            soc_max=battery_n["soc_max"] / 100.0,
            soc_init=battery_n["initial_soc"] / 100.0,
            dt=slot / 60.0,
            pmax_charge=battery_n["charge_power"],
            pmax_discharge=battery_n["discharge_power"],
        )
    except Exception as exc:
        raise StudioError(f"求解失败：{exc}") from exc
    if not result.get("feasible"):
        raise StudioError("最优求解不可行：" + str(result.get("message") or "未知原因"))

    states = [0] * MINUTES_PER_DAY
    charge_kw = float(battery_n["charge_power"])
    discharge_kw = float(battery_n["discharge_power"])
    minute_price = [prices_n[types[m]] for m in range(MINUTES_PER_DAY)]

    def pick_minutes(base_minute: int, count_minutes: int, highest: bool) -> list[int]:
        """槽内按逐分钟电价选 count_minutes 分钟：放电取最贵、充电取最便宜，同价取靠前。"""
        slot_minutes = range(base_minute, min(MINUTES_PER_DAY, base_minute + slot))
        order = sorted(slot_minutes,
                       key=lambda m: ((-minute_price[m]) if highest else minute_price[m], m))
        return order[:max(0, count_minutes)]

    ch_values = result.get("ch")
    dis_values = result.get("dis")
    if ch_values is None:
        ch_values = []
    if dis_values is None:
        dis_values = []
    for index in range(min(count, len(ch_values), len(dis_values))):
        ch = float(ch_values[index])
        dis = float(dis_values[index])
        base = index * slot
        if ch >= dis and ch > 1e-6 and charge_kw > 0:
            share = min(1.0, ch / charge_kw)
            minutes = int(round(share * slot))
            for minute in pick_minutes(base, minutes, False):
                states[minute] = 1
        elif dis > ch and dis > 1e-6 and discharge_kw > 0:
            share = min(1.0, dis / discharge_kw)
            minutes = int(round(share * slot))
            for minute in pick_minutes(base, minutes, True):
                states[minute] = -1

    optimized: list[dict[str, Any]] = []
    minute = 0
    while minute < MINUTES_PER_DAY:
        state = states[minute]
        if state == 0:
            minute += 1
            continue
        start = minute
        price_type = types[start]
        while (minute < MINUTES_PER_DAY and states[minute] == state
               and types[minute] == price_type):
            minute += 1
        optimized.append({
            "start": start,
            "end": minute,
            "type": "charge" if state > 0 else "discharge",
            "price_type": price_type,
        })
    if not optimized:
        raise StudioError("当前电价与电池参数下最优解为全天待机（无套利空间）")

    sim = simulate(optimized, battery_n, prices_n)
    return {
        "periods": optimized,
        "profit": sim["economics"]["netProfit"],
        "chargeKwh": sim["totals"]["chargeKwh"],
        "dischargeKwh": sim["totals"]["dischargeKwh"],
        "curtailedKwh": sim["totals"]["curtailedKwh"],
        "lpRevenue": round(float(result.get("revenue") or 0.0), 3),
        "optimal": bool(result.get("optimal")),
        "method": "milp",
    }


def estimate_year(
    periods: Sequence[dict[str, Any]],
    battery: Any = None,
    province: str = "",
    flat_price: float = 0.7,
) -> dict[str, Any]:
    """按省分时电价 12 个月浮比 × 当前电池/策略，预测逐月与全年收益（每月按自然日数）。

    无该省政策时 12 个月都用默认五段电价；hasPolicy=False 会标出。
    """
    battery_n = normalize_battery(battery)
    has_policy = False
    months_data: dict[str, Any] = {}
    try:
        from services.tou import PROVINCE_TOU

        spec = PROVINCE_TOU.get(province) or {}
        months_data = spec.get("months") or {}
        # 有月份条目但缺 ratios 时无法按浮比推价（如西藏）：按「无政策」处理
        has_policy = any(isinstance(e, dict) and bool(e.get("ratios")) for e in months_data.values())
    except Exception:
        months_data = {}
        has_policy = False

    rows: list[dict[str, Any]] = []
    year_profit = 0.0
    months_with_policy = 0
    for month in range(1, 13):
        price_map = price_map_from_tou(province, month, flat_price)
        entry = months_data.get(str(month))
        ratios = entry.get("ratios") if isinstance(entry, dict) else None
        month_policy = bool(ratios)
        if month_policy:
            months_with_policy += 1
        sim = simulate(periods, battery_n, price_map, 1)
        net = float(sim["economics"]["netProfit"])
        days = _MONTH_DAYS[month - 1]
        month_profit = net * days
        year_profit += month_profit
        rows.append({
            "month": month,
            "days": days,
            "spread": sim["economics"]["spread"],
            "chargeKwh": sim["totals"]["chargeKwh"],
            "dischargeKwh": sim["totals"]["dischargeKwh"],
            "curtailedKwh": sim["totals"]["curtailedKwh"],
            "netProfit": round(net, 2),
            "monthProfit": round(month_profit, 2),
            "hasPolicy": month_policy,
        })
    return {
        "province": province,
        "hasPolicy": has_policy,
        "flatPrice": flat_price,
        "months": rows,
        "totals": {
            "yearProfit": round(year_profit, 2),
            "avgDaily": round(year_profit / 365.0, 2),
            "bestMonth": max(rows, key=lambda r: r["monthProfit"])["month"] if rows else 0,
            "worstMonth": min(rows, key=lambda r: r["monthProfit"])["month"] if rows else 0,
            "monthsWithPolicy": months_with_policy,
        },
    }


__all__ = ["estimate_year", "optimize_schedule"]
