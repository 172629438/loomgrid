
# -*- coding: utf-8 -*-
"""一键方案 · 投后跟踪：实际电费单 vs 基线电费单 vs 预测收益（逐月偏差）。"""
from __future__ import annotations

from typing import Any

__all__ = ["build_tracking"]


def build_tracking(baseline_bill: Any, actual_bill: Any, predicted_year1: float) -> dict[str, Any]:
    """按月份键（YYYY-MM）对齐两份账单；节省 = 基线电费 − 实际电费。

    注意：电费变化包含用电量变化的影响（不是全部来自储能），需结合电量变化解读。
    """
    bmonths = {str(m.month): m for m in (getattr(baseline_bill, "months", []) or [])}
    amonths = {str(m.month): m for m in (getattr(actual_bill, "months", []) or [])}
    keys = sorted(set(bmonths) | set(amonths))
    predicted_month = float(predicted_year1) / 12.0 if keys else 0.0
    rows: list[dict[str, Any]] = []
    for key in keys:
        b = bmonths.get(key)
        a = amonths.get(key)
        ba = float(b.amount) if b is not None else None
        aa = float(a.amount) if a is not None else None
        saving = (ba - aa) if (ba is not None and aa is not None) else None
        rows.append({
            "month": key,
            "baselineKwh": round(float(b.kwh), 0) if b is not None else None,
            "actualKwh": round(float(a.kwh), 0) if a is not None else None,
            "baselineAmount": round(ba, 2) if ba is not None else None,
            "actualAmount": round(aa, 2) if aa is not None else None,
            "saving": round(saving, 2) if saving is not None else None,
            "predicted": round(predicted_month, 2),
            "diff": round(saving - predicted_month, 2) if saving is not None else None,
        })
    pairs = [r for r in rows if r["saving"] is not None]
    base_amt = sum(r["baselineAmount"] for r in pairs)
    act_amt = sum(r["actualAmount"] for r in pairs)
    actual_saving = sum(r["saving"] for r in pairs)
    predicted = predicted_month * len(pairs)
    base_kwh = sum(r["baselineKwh"] for r in pairs)
    act_kwh = sum(r["actualKwh"] for r in pairs)
    achievement = (actual_saving / predicted) if predicted > 0 else None
    return {
        "rows": rows,
        "totals": {
            "months": len(pairs),
            "baselineAmount": round(base_amt, 2),
            "actualAmount": round(act_amt, 2),
            "actualSaving": round(actual_saving, 2),
            "predicted": round(predicted, 2),
            "achievement": round(achievement, 3) if achievement is not None else None,
            "baselineKwh": round(base_kwh, 0),
            "actualKwh": round(act_kwh, 0),
            "kwhDiffPct": round((act_kwh - base_kwh) / base_kwh * 100.0, 2) if base_kwh else None,
        },
        "note": "节省 = 基线电费 − 实际电费；电费变化含用电量变化，需结合电量变化解读，不等于储能收益。",
    }
