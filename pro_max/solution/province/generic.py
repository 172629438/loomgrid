# -*- coding: utf-8 -*-
"""按省分时电价政策（services.tou）推导的通用收益模型 —— 没有省 xlsx 模板时的兜底。

做法：取该省某月的分时时段（derive_periods），按「峰段放电 / 谷段充电（含深谷、尖峰）」计算：
  等效循环次数 n = min(放电小时×125kW / (261.248×eff), 充电小时×125kW×eff / 261.248)
  充电均价 / 放电均价 = 各时段小时数加权的电价（元/kWh）
  普通月用非 7–9 月的代表月；7–9 月如与普通月不同则单独一条（summer_days = 92）。
其余假设（可被参数覆盖）：DOD 0.95、效率 0.94、年运行 330 天、EPC 0.71 元/Wh、需量电价 40 元/kW·月。
"""
from __future__ import annotations

from typing import Any

from ..contracts import CycleRule, RevenueModel

__all__ = ["build_generic_models", "generic_province_supported"]

UNIT_KW = 125.0
UNIT_KWH = 261.248
DEFAULT_EFF = 0.94
DEFAULT_DOD = 0.95
DEFAULT_RUN_DAYS = 300.0
MAX_DAILY_CYCLES = 2.0  # 通用兜底模型：每日等效循环封顶 2.0（两充两放）
SUMMER_DAYS = 92.0
DEFAULT_FADE = [0.95, 0.9, 0.865, 0.835, 0.81, 0.79, 0.77, 0.75, 0.73, 0.71]
FLAT_PRICE = 0.7

_TYPE_WORD = {"valley": "谷", "deep_valley": "深谷", "flat": "平", "peak": "峰", "spike": "尖"}


def _split(a: float, b: float) -> list[tuple[float, float]]:
    if b > a:
        return [(a, b)]
    parts = []
    if a < 24.0:
        parts.append((a, 24.0))
    if b > 0.0:
        parts.append((0.0, b))
    return parts


def _overlaps(intervals: Any, start: float, end: float) -> bool:
    if not intervals:
        return False
    pieces = _split(start, end)
    for raw in intervals:
        try:
            a, b = float(raw[0]), float(raw[1])
        except (TypeError, ValueError, IndexError):
            continue
        for s, e in pieces:
            for p, q in _split(a, b):
                if p < e and s < q:
                    return True
    return False


def _price_map(ratios: dict[str, Any]) -> dict[str, float]:
    flat = FLAT_PRICE
    peak_ratio = float(ratios.get("peak", 1.0) or 1.0)
    sharp_ratio = float(ratios.get("sharp", peak_ratio) or peak_ratio)
    valley_ratio = float(ratios.get("valley", 0.4 / flat) or 0.4 / flat)
    deep_ratio = float(ratios.get("deep", valley_ratio) or valley_ratio)
    return {
        "spike": round(flat * sharp_ratio, 4),
        "peak": round(flat * peak_ratio, 4),
        "flat": round(flat, 4),
        "valley": round(flat * valley_ratio, 4),
        "deep_valley": round(flat * deep_ratio, 4),
    }


def _minute_types(tou: dict[str, Any]) -> list[str]:
    """把某月的峰平谷（含深谷/尖峰）摊到 1440 分钟 → 每分钟的电价类别。"""
    types = ["flat"] * 1440

    def paint(key: str, word: str) -> None:
        for raw in tou.get(key) or []:
            try:
                a, b = float(raw[0]), float(raw[1])
            except (TypeError, ValueError, IndexError):
                continue
            for s, e in _split(a, b):
                for m in range(max(0, int(round(s * 60))), min(1440, int(round(e * 60)))):
                    types[m] = word

    paint("valley", "valley")
    paint("deep", "deep_valley")
    paint("flat", "flat")
    paint("peak", "peak")
    paint("sharp", "spike")
    return types


def _month_profile(province: str, month: int) -> dict[str, Any] | None:
    """某个月的「等效循环次数 + 按分钟加权的充/放电价」。"""
    try:
        from services import tou as tou_service
    except Exception:
        return None
    entry = tou_service.effective_entry(province)
    if not isinstance(entry, dict):
        return None
    tou = (entry.get("months") or {}).get(str(int(month)))
    if not isinstance(tou, dict):
        return None
    ratios = tou.get("ratios") or {}
    if not ratios:
        return None
    try:
        derived = tou_service.derive_periods(tou)
    except Exception:
        return None
    pmap = _price_map(ratios)
    types = _minute_types(tou)
    charge_minutes: list[str] = []
    discharge_minutes: list[str] = []
    for p in derived or []:
        try:
            start, end = float(p["start"]), float(p["end"])
        except (KeyError, TypeError, ValueError):
            continue
        kind = str(p.get("type"))
        for s, e in _split(start, end):
            lo = max(0, int(round(s * 60)))
            hi = min(1440, int(round(e * 60)))
            if kind == "charge":
                charge_minutes.extend(types[lo:hi])
            elif kind == "discharge":
                discharge_minutes.extend(types[lo:hi])
    if not charge_minutes or not discharge_minutes:
        return None
    hc = len(charge_minutes) / 60.0
    hd = len(discharge_minutes) / 60.0
    avg_cp = sum(pmap.get(t, 0.0) for t in charge_minutes) / len(charge_minutes)
    avg_dp = sum(pmap.get(t, 0.0) for t in discharge_minutes) / len(discharge_minutes)
    n_dis = hd * UNIT_KW / (UNIT_KWH * DEFAULT_EFF)
    n_ch = hc * UNIT_KW * DEFAULT_EFF / UNIT_KWH
    n = round(min(n_dis, n_ch, MAX_DAILY_CYCLES), 2)
    if n <= 0:
        return None

    def _top(items: list[str]) -> str:
        acc: dict[str, float] = {}
        for t in items:
            acc[t] = acc.get(t, 0.0) + 1.0
        return max(acc, key=lambda k: acc[k]) if acc else "flat"

    return {
        "n": n, "avg_cp": round(avg_cp, 4), "avg_dp": round(avg_dp, 4),
        "charge_word": _TYPE_WORD.get(_top(charge_minutes), "平"),
        "discharge_word": _TYPE_WORD.get(_top(discharge_minutes), "峰"),
        "prices": pmap,
    }

def _resolve_province(province: str) -> str:
    """把「浙江」「浙江省」「上海市」这类写法对齐到 services.tou 的省名。"""
    try:
        from services import tou as tou_service
    except Exception:
        return province
    name = str(province or "").strip()
    for cand in (name, name + "省", name + "市"):
        if cand and tou_service.effective_entry(cand):
            return cand
    return name


def generic_province_supported(province: str) -> bool:
    try:
        from services import tou as tou_service
        return bool(tou_service.effective_entry(_resolve_province(province)))
    except Exception:
        return False


def build_generic_models(province: str) -> list[RevenueModel]:
    """按省分时电价推导 1 个通用收益模型；该省没有可用政策时返回空列表。"""
    try:
        from services import tou as tou_service
    except Exception:
        return []
    province = _resolve_province(province)
    entry = tou_service.effective_entry(province)
    if not isinstance(entry, dict):
        return []
    months = entry.get("months") or {}
    keys = sorted(int(k) for k in months if str(k).isdigit())
    if not keys:
        return []
    normal_month = next((m for m in keys if m not in (7, 8, 9)), keys[0])
    normal = _month_profile(province, normal_month)
    if normal is None:
        for m in keys:
            normal = _month_profile(province, m)
            if normal is not None:
                normal_month = m
                break
    if normal is None:
        return []
    summer_month = 7 if 7 in keys else None
    summer = _month_profile(province, summer_month) if summer_month is not None else None
    prices = normal["prices"]
    rules: list[CycleRule] = []
    sdays = 0.0
    if summer is not None and (
        abs(summer["n"] - normal["n"]) > 1e-9
        or abs(summer["avg_cp"] - normal["avg_cp"]) > 1e-9
        or abs(summer["avg_dp"] - normal["avg_dp"]) > 1e-9
    ):
        rules.append(CycleRule(label="分时套利", charge_price=normal["charge_word"],
                               discharge_price=normal["discharge_word"],
                               normal=normal["n"], summer=0.0,
                               charge_value=normal["avg_cp"], discharge_value=normal["avg_dp"]))
        rules.append(CycleRule(label="分时套利(夏)", charge_price=summer["charge_word"],
                               discharge_price=summer["discharge_word"],
                               normal=0.0, summer=summer["n"],
                               charge_value=summer["avg_cp"], discharge_value=summer["avg_dp"]))
        sdays = SUMMER_DAYS
        cyc = max(normal["n"], summer["n"])
    else:
        rules.append(CycleRule(label="分时套利", charge_price=normal["charge_word"],
                               discharge_price=normal["discharge_word"],
                               normal=normal["n"], summer=0.0,
                               charge_value=normal["avg_cp"], discharge_value=normal["avg_dp"]))
        cyc = normal["n"]
    model = RevenueModel(
        name=f"{cyc:g}充放", sheet="generic(TOU)",
        price_sharp=prices["spike"], price_peak=prices["peak"], price_flat=prices["flat"],
        price_valley=prices["valley"], price_pv=0.0,
        capacity_fee=25.0, demand_fee=40.0, dod=DEFAULT_DOD,
        run_days=DEFAULT_RUN_DAYS, summer_days=sdays,
        charge_eff=DEFAULT_EFF, discharge_eff=DEFAULT_EFF,
        kwh_per_unit=UNIT_KWH, base_units=0, fade=list(DEFAULT_FADE),
        demand_saving=0.0, epc_per_wh=0.71, owner_share=0.0, cycles=rules,
    )
    return [model]
