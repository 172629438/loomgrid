# -*- coding: utf-8 -*-
"""15 分钟负荷序列 → LoadProfile 摘要（月度/24h/分时/负荷率）。"""
from __future__ import annotations

from collections import OrderedDict, defaultdict
from datetime import datetime, timedelta

from .contracts import LoadMonth, LoadProfile


def _interval_minutes(times: list[datetime]) -> int:
    if len(times) < 2:
        return 15
    ds = []
    for i in range(1, min(len(times), 500)):
        d = (times[i] - times[i - 1]).total_seconds() / 60.0
        if d > 0:
            ds.append(round(d))
    if not ds:
        return 15
    ds.sort()
    return int(ds[len(ds) // 2]) or 15


def _tou_months(province):
    """按省取 services.tou 的「按月分时」字典（sharp/peak/flat/valley）；取不到 → None。"""
    if not province:
        return None
    try:
        from services import tou as _tou
    except Exception:
        return None
    names = [str(province)]
    _p = str(province).strip()
    if _p.endswith("省"):
        names.append(_p[:-1])
    else:
        names.append(_p + "省")
    try:
        from pro_max.analysis.province_names import canonical_tariff_name
        names.append(canonical_tariff_name(str(province)))
    except Exception:
        canonical_tariff_name = None  # 无别名映射时保持原候选列表
    for name in names:
        try:
            entry = _tou.effective_entry(name)
        except Exception:
            entry = None
        if entry and entry.get("months"):
            return entry["months"]
    return None


def _bucket_of(months_tou, month: int, hour: float):
    """某月某小时（0~24 浮点，左闭右开）落在哪个分时桶；查不到 → None。"""
    if not months_tou:
        return None
    tou = months_tou.get(str(month)) or months_tou.get(month)
    if not isinstance(tou, dict):
        return None
    for bucket in ("sharp", "peak", "flat", "valley"):
        for seg in (tou.get(bucket) or []):
            try:
                s0, e0 = float(seg[0]), float(seg[1])
            except Exception:
                continue
            if s0 <= e0:
                if s0 <= hour < e0:
                    return bucket
            elif hour >= s0 or hour < e0:   # 跨夜段
                return bucket
    return None


def build_profile(times, power, *, source: str = "", meter_no: str = "",
                  sharp_all_year: bool = True, province: str | None = None) -> LoadProfile:
    from .province.fujian import tou_of
    # 福建沿用「全年尖峰」的账单口径（与电费单分项占比同源）；其它省走 services.tou。
    _prov_key = (province or "").strip().rstrip("省")
    months_tou = None if _prov_key == "福建" else _tou_months(province)

    if len(times) != len(power) or not times:
        raise ValueError("负荷序列为空或长度不一致")

    interval = _interval_minutes(times)
    dt_h = interval / 60.0

    # 以「区间起点」归属（时间戳是区间终点）：2026-10-01 00:00 → 2026-09-30 23:45
    starts = [t - timedelta(minutes=interval) for t in times]

    prof = LoadProfile(
        source=source, meter_no=meter_no, interval_min=interval,
        start=starts[0].strftime("%Y-%m-%d %H:%M"),
        end=starts[-1].strftime("%Y-%m-%d %H:%M"),
        points=len(times),
    )
    prof.kwh_buy = sum(p for p in power if p > 0) * dt_h
    prof.kwh_sell = sum(-p for p in power if p < 0) * dt_h
    prof.kwh_net = prof.kwh_buy - prof.kwh_sell
    prof.peak_kw = max(power)
    prof.min_kw = min(power)
    prof.avg_kw = sum(power) / len(power)
    prof.load_rate = (prof.avg_kw / prof.peak_kw) if prof.peak_kw else 0.0

    day_set = sorted({s.date() for s in starts})
    prof.days = len(day_set)
    per_day = int(round(24 * 60 / interval))
    prof.missing_points = max(0, prof.days * per_day - prof.points)

    # 月度
    mon: "OrderedDict[str, dict]" = OrderedDict()
    for s, p in zip(starts, power):
        k = s.strftime("%Y-%m")
        d = mon.setdefault(k, {"buy": 0.0, "sell": 0.0, "pk": p, "mn": p, "sum": 0.0,
                               "n": 0, "days": set()})
        if p > 0:
            d["buy"] += p * dt_h
        else:
            d["sell"] += -p * dt_h
        d["pk"] = max(d["pk"], p); d["mn"] = min(d["mn"], p)
        d["sum"] += p; d["n"] += 1; d["days"].add(s.date())

    prof.months = [
        LoadMonth(month=k, kwh_buy=round(v["buy"], 2), kwh_sell=round(v["sell"], 2),
                  kwh_net=round(v["buy"] - v["sell"], 2), peak_kw=round(v["pk"], 1),
                  min_kw=round(v["mn"], 1), avg_kw=round(v["sum"] / max(1, v["n"]), 1),
                  days=len(v["days"]))
        for k, v in mon.items()
    ]

    # 24h 特征（按月）
    hm: dict[str, list[list[float]]] = defaultdict(lambda: [[] for _ in range(24)])
    for s, p in zip(starts, power):
        hm[s.strftime("%Y-%m")][s.hour].append(p)
    prof.hourly24 = {
        k: [round(sum(v[h]) / len(v[h]), 1) if v[h] else 0.0 for h in range(24)]
        for k, v in hm.items()
    }

    # 分时电量。v3.2.31fix: 有 province 且 services.tou 有该省时按该省 TOU 分桶
    # （原一律用福建分时窗口 → 跨省 tou_kwh / 对账分时占比不可比）；否则回落福建 tou_of。
    tou: dict[str, float] = {"sharp": 0.0, "peak": 0.0, "flat": 0.0, "valley": 0.0}
    for s, p in zip(starts, power):
        bucket = None
        if months_tou is not None:
            bucket = _bucket_of(months_tou, s.month, s.hour + s.minute / 60.0)
        if bucket is None:
            bucket = tou_of(s, sharp_all_year)
        tou[bucket] += p * dt_h
    prof.tou_kwh = {k: round(v, 1) for k, v in tou.items()}

    if not prof.meter_no:
        import re
        m = re.search(r"(\d{10,})", source)
        if m:
            prof.meter_no = m.group(1)

    prof.time_labels = [t.strftime("%Y-%m-%d %H:%M") for t in times]
    prof.load_array = [round(float(p), 3) for p in power]
    return prof


def to_summary_dict(prof: LoadProfile) -> dict:
    d = prof.to_dict(include_series=False)
    return d
