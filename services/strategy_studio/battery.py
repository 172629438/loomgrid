# -*- coding: utf-8 -*-
"""电池参数：校验、规范化、预设与逐分钟 SOC / 经济仿真。"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .constants import (
    DEFAULT_BATTERY,
    MINUTES_PER_DAY,
    MAX_PRICE,
    MAX_SIM_DAYS,
    PRICE_TYPES,
    DEFAULT_PRICES,
    StudioError,
)


def _as_float(value: Any, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise StudioError(f"{label} 必须是数字") from exc
    if number != number or number in (float("inf"), float("-inf")):
        raise StudioError(f"{label} 必须是有限数字")
    return number


def normalize_battery(params: Mapping[str, Any] | None) -> dict[str, float]:
    """校验并补齐 7 个电池参数；初始 SOC 会夹到 [soc_min, soc_max]。"""
    source: dict[str, Any] = dict(DEFAULT_BATTERY)
    if params:
        for key in DEFAULT_BATTERY:
            if key in params and params[key] is not None:
                source[key] = params[key]
    capacity = _as_float(source["capacity"], "电池容量")
    if capacity <= 0:
        raise StudioError("电池容量必须大于 0")
    charge_power = max(0.0, _as_float(source["charge_power"], "充电功率"))
    discharge_power = max(0.0, _as_float(source["discharge_power"], "放电功率"))
    efficiency = _as_float(source["efficiency"], "效率")
    if not 0.01 <= efficiency <= 1.0:
        raise StudioError("效率必须在 0.01~1.0 之间")
    soc_min = max(0.0, min(100.0, _as_float(source["soc_min"], "SOC 下限")))
    soc_max = max(0.0, min(100.0, _as_float(source["soc_max"], "SOC 上限")))
    if soc_max <= soc_min:
        raise StudioError("SOC 上限必须大于下限")
    initial_soc = _as_float(source["initial_soc"], "初始 SOC")
    initial_soc = max(soc_min, min(soc_max, initial_soc))
    return {
        "capacity": capacity,
        "initial_soc": initial_soc,
        "charge_power": charge_power,
        "discharge_power": discharge_power,
        "efficiency": efficiency,
        "soc_min": soc_min,
        "soc_max": soc_max,
    }


def normalize_prices(prices: Mapping[str, Any] | None) -> dict[str, float]:
    result = dict(DEFAULT_PRICES)
    if prices:
        for key in PRICE_TYPES:
            if key in prices and prices[key] is not None:
                value = _as_float(prices[key], f"{key} 电价")
                if not 0.0 <= value <= MAX_PRICE:
                    raise StudioError(f"{key} 电价必须在 0~{MAX_PRICE:g} 元/kWh")
                result[key] = value
    return result


def _minute_maps(periods: Any) -> tuple[list[int], list[str], list[int]]:
    from .periods import expand_overnight

    states = [0] * MINUTES_PER_DAY
    price_types = ["flat"] * MINUTES_PER_DAY
    owners = [-1] * MINUTES_PER_DAY
    for item in expand_overnight(periods):
        start = max(0, min(MINUTES_PER_DAY, int(item["start"])))
        end = max(0, min(MINUTES_PER_DAY, int(item["end"])))
        state = 1 if item["type"] == "charge" else -1
        price_type = str(item.get("price_type", "flat"))
        if price_type not in PRICE_TYPES:
            price_type = "flat"
        owner = int(item.get("index", -1))
        for minute in range(start, end):
            states[minute] = state
            price_types[minute] = price_type
            owners[minute] = owner
    return states, price_types, owners


def _price_bands(price_types: list[str]) -> list[dict[str, Any]]:
    bands: list[dict[str, Any]] = []
    start = 0
    for minute in range(1, MINUTES_PER_DAY + 1):
        if minute == MINUTES_PER_DAY or price_types[minute] != price_types[start]:
            bands.append({"start": start, "end": minute, "priceType": price_types[start]})
            start = minute
    return bands


def _merge_warnings(raw: list[tuple[int, str]]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    for minute, kind in raw:
        if merged and merged[-1]["kind"] == kind and merged[-1]["end"] == minute:
            merged[-1]["end"] = minute + 1
        else:
            merged.append({"start": minute, "end": minute + 1, "kind": kind})
    return merged


def simulate(
    periods: Any,
    battery: Mapping[str, Any] | None = None,
    prices: Mapping[str, Any] | None = None,
    days: int = 1,
) -> dict[str, Any]:
    """逐分钟 SOC 仿真（可跨多日，日间 SOC 连续）+ 经济估算。

    充电：从电网取电 P·dt，储能接受 P·dt·η；放电：向负载送电 P·dt，电池取出 P·dt/η。
    充电撞 soc_max / 放电撞 soc_min 时只接受可行部分，其余记为截断电量并生成告警区间。
    现金流按实际接受/送出的电量 × 对应分钟的电价类型单价累加，不再重复除效率。
    `owners[minute]` 记录该分钟归属的原始时段下标（-1=待机），供画布命中测试使用。
    """
    from .periods import period_stats, validate_periods

    try:
        battery_n = normalize_battery(battery)
    except StudioError:
        battery_n = dict(DEFAULT_BATTERY)
    prices_n = normalize_prices(prices)
    errors = validate_periods(periods)
    days = max(1, min(MAX_SIM_DAYS, int(days or 1)))

    states, price_types, owners = _minute_maps(periods)
    capacity = battery_n["capacity"]
    efficiency = battery_n["efficiency"]
    charge_power = battery_n["charge_power"]
    discharge_power = battery_n["discharge_power"]
    soc_min = battery_n["soc_min"]
    soc_max = battery_n["soc_max"]
    soc = battery_n["initial_soc"]

    soc_series: list[float] = [round(soc, 3)]
    raw_warnings: list[tuple[int, str]] = []
    day_rows: list[dict[str, Any]] = []
    total_charge = 0.0
    total_discharge = 0.0
    total_curtailed_charge = 0.0
    total_curtailed_discharge = 0.0
    total_cost = 0.0
    total_income = 0.0

    for day in range(days):
        start_soc = soc
        charge_kwh = 0.0
        discharge_kwh = 0.0
        curtailed_charge = 0.0
        curtailed_discharge = 0.0
        cost = 0.0
        income = 0.0
        for minute in range(MINUTES_PER_DAY):
            state = states[minute]
            price = prices_n[price_types[minute]]
            if state == 1 and charge_power > 0:
                grid_kwh = charge_power / 60.0
                gain = grid_kwh * efficiency / capacity * 100.0
                room = soc_max - soc
                if gain > 1e-12 and room < gain:
                    fraction = max(0.0, room / gain)
                    accepted = grid_kwh * fraction
                    soc = min(soc_max, soc + gain * fraction)
                    charge_kwh += accepted
                    cost += accepted * price
                    curtailed_charge += grid_kwh - accepted
                    if day == 0:
                        raw_warnings.append((minute, "soc_max"))
                else:
                    soc = min(soc_max, soc + gain)
                    charge_kwh += grid_kwh
                    cost += grid_kwh * price
            elif state == -1 and discharge_power > 0:
                out_kwh = discharge_power / 60.0
                draw = out_kwh / efficiency / capacity * 100.0
                room = soc - soc_min
                if draw > 1e-12 and room < draw:
                    fraction = max(0.0, room / draw)
                    delivered = out_kwh * fraction
                    soc = max(soc_min, soc - draw * fraction)
                    discharge_kwh += delivered
                    income += delivered * price
                    curtailed_discharge += out_kwh - delivered
                    if day == 0:
                        raw_warnings.append((minute, "soc_min"))
                else:
                    soc = max(soc_min, soc - draw)
                    discharge_kwh += out_kwh
                    income += out_kwh * price
            if day == 0:
                soc_series.append(round(soc, 3))
        day_rows.append({
            "day": day + 1,
            "startSoc": round(start_soc, 2),
            "endSoc": round(soc, 2),
            "chargeKwh": round(charge_kwh, 3),
            "dischargeKwh": round(discharge_kwh, 3),
            "curtailedChargeKwh": round(curtailed_charge, 3),
            "curtailedDischargeKwh": round(curtailed_discharge, 3),
            "chargeCost": round(cost, 3),
            "dischargeIncome": round(income, 3),
            "netProfit": round(income - cost, 3),
        })
        total_charge += charge_kwh
        total_discharge += discharge_kwh
        total_curtailed_charge += curtailed_charge
        total_curtailed_discharge += curtailed_discharge
        total_cost += cost
        total_income += income

    usable_kwh = capacity * (soc_max - soc_min) / 100.0
    cycles = total_discharge / usable_kwh if usable_kwh > 0 else 0.0
    net_profit = total_income - total_cost
    profit_per_kwh = net_profit / total_discharge if total_discharge > 0 else 0.0

    return {
        "errors": errors,
        "valid": not errors,
        "warnings": _merge_warnings(raw_warnings),
        "soc": soc_series,
        "states": states,
        "owners": owners,
        "priceBands": _price_bands(price_types),
        "days": day_rows,
        "totals": {
            "chargeKwh": round(total_charge, 3),
            "dischargeKwh": round(total_discharge, 3),
            "curtailedChargeKwh": round(total_curtailed_charge, 3),
            "curtailedDischargeKwh": round(total_curtailed_discharge, 3),
            "curtailedKwh": round(total_curtailed_charge + total_curtailed_discharge, 3),
            "cycles": round(cycles, 3),
        },
        "economics": {
            "chargeCost": round(total_cost, 3),
            "dischargeIncome": round(total_income, 3),
            "netProfit": round(net_profit, 3),
            "profitPerKwh": round(profit_per_kwh, 4),
            "spread": round(max(prices_n.values()) - min(prices_n.values()), 4),
        },
        "stats": period_stats(periods),
        "battery": battery_n,
        "prices": prices_n,
        "daysRequested": days,
    }


__all__ = [
    "_as_float",
    "normalize_battery",
    "normalize_prices",
    "simulate",
]
