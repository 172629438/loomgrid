# -*- coding: utf-8 -*-
"""一键方案 · 数据校核：电费单 vs 负荷数据对账 + 负荷质量摘要。"""
from __future__ import annotations

from typing import Any

__all__ = ["build_reconcile"]

_TOU_KEYS = ("sharp", "peak", "flat", "valley")
_TOU_LABELS = ("尖峰", "峰", "平", "谷")


def _pct(diff: float, base: float) -> float:
    return (diff / base * 100.0) if base else 0.0


def _bill_tou_shares(bill: Any) -> list[float] | None:
    totals = [0.0, 0.0, 0.0, 0.0]
    any_ratio = False
    for rec in getattr(bill, "bills", []) or []:
        ratios = list(getattr(rec, "ratios", []) or [])
        if len(ratios) < 4:
            continue
        any_ratio = True
        for i in range(4):
            totals[i] += float(rec.kwh) * float(ratios[i]) / 100.0
    total = sum(totals)
    if not any_ratio or total <= 0:
        return None
    return [round(v / total * 100.0, 2) for v in totals]


def _load_tou_shares(load: Any) -> list[float] | None:
    tou = getattr(load, "tou_kwh", {}) or {}
    vals = [float(tou.get(k, 0.0) or 0.0) for k in _TOU_KEYS]
    total = sum(vals)
    if total <= 0:
        return None
    return [round(v / total * 100.0, 2) for v in vals]


def build_reconcile(bill: Any, load: Any) -> dict[str, Any]:
    """对比账单口径与 15 分钟负荷口径；返回差额、偏差率、是否在容差内与说明。"""
    bill_kwh = float(bill.annual_kwh or 0.0)
    load_kwh = float(load.kwh_buy or 0.0)
    diff = load_kwh - bill_kwh
    pct = _pct(diff, bill_kwh)
    bill_demand = float(bill.max_demand_kw or 0.0)
    load_peak = float(load.peak_kw or 0.0)
    d_diff = load_peak - bill_demand
    d_pct = _pct(d_diff, bill_demand)
    sell = float(load.kwh_sell or 0.0)

    items = [
        {
            "key": "kwh", "label": "年电量 (kWh)",
            "bill": round(bill_kwh, 1), "load": round(load_kwh, 1),
            "diff": round(diff, 1), "diffPct": round(pct, 2),
            "ok": abs(pct) <= 2.0,
            "note": "负荷购电 = 正向功率积分；与账单差额在 ±2% 内视为一致",
        },
        {
            "key": "demand", "label": "最大需量 (kW)",
            "bill": round(bill_demand, 1), "load": round(load_peak, 1),
            "diff": round(d_diff, 1), "diffPct": round(d_pct, 2),
            "ok": abs(d_pct) <= 10.0,
            "note": "账单为月度需量最大值；负荷为 15 分钟峰值（可能略高于需量口径）",
        },
    ]

    bshares = _bill_tou_shares(bill)
    lshares = _load_tou_shares(load)
    tou: list[dict[str, Any]] = []
    if bshares is not None and lshares is not None:
        for i, key in enumerate(_TOU_KEYS):
            d = lshares[i] - bshares[i]
            tou.append({
                "key": key, "label": _TOU_LABELS[i],
                "billPct": bshares[i], "loadPct": lshares[i],
                "diffPct": round(d, 2), "ok": abs(d) <= 5.0,
            })

    arr = list(getattr(load, "load_array", []) or [])
    neg = sum(1 for v in arr if v < 0)
    points = int(load.points or 0)
    missing = int(load.missing_points or 0)
    missing_pct = (missing / points * 100.0) if points else 0.0
    quality: dict[str, Any] = {
        "points": points, "days": int(load.days or 0), "intervalMin": int(load.interval_min or 15),
        "missingPoints": missing, "missingPct": round(missing_pct, 3),
        "negativePoints": neg,
        "peakKw": round(load_peak, 1), "minKw": round(float(load.min_kw or 0.0), 1),
        "avgKw": round(float(load.avg_kw or 0.0), 1),
        "loadRatePct": round(float(load.load_rate or 0.0) * 100.0, 1),
        "kwhSell": round(sell, 1),
        "start": str(load.start or ""), "end": str(load.end or ""),
    }
    quality_issues: list[str] = []
    if missing_pct > 0.5:
        quality_issues.append(f"缺点 {missing} 个（{missing_pct:.2f}%）")
    if neg:
        quality_issues.append(f"存在 {neg} 个负功率点（反送 {sell:,.0f} kWh）")
    if quality["days"] < 28:
        quality_issues.append(f"负荷仅 {quality['days']} 天，不足一个完整月")
    quality["ok"] = not quality_issues
    quality["issues"] = quality_issues

    ok = all(i["ok"] for i in items) and (not tou or all(t["ok"] for t in tou))
    parts = [f"年电量差 {diff:+,.0f} kWh（{pct:+.2f}%）", f"最大需量差 {d_diff:+,.0f} kW（{d_pct:+.2f}%）"]
    if tou:
        worst = max(tou, key=lambda t: abs(t["diffPct"]))
        parts.append(f"分时占比最大偏差：{worst['label']} {worst['diffPct']:+.1f} 个百分点")
    return {
        "items": items, "tou": tou, "quality": quality,
        "ok": bool(ok), "summary": "；".join(parts),
    }
