
# -*- coding: utf-8 -*-
"""一键方案 · 需量控制仿真：用真实 15 分钟负荷验证「每月削 X kW」是否可达。"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

__all__ = ["simulate_demand_shaving"]

UNIT_KW = 125.0
UNIT_KWH = 261.248


def simulate_demand_shaving(load: Any, units: int, shave_kw: float = 300.0, *,
                            kw_per_unit: float = UNIT_KW, kwh_per_unit: float = UNIT_KWH,
                            eff: float = 0.94, dod: float = 0.95,
                            charge_start: int = 0, charge_end: int = 8,
                            demand_fee: float = 0.0) -> dict[str, Any]:
    """规则化需量控制仿真（逐 15 分钟）：

    - 每月目标线 = 该月原始峰值 − shave_kw；
    - 谷段（默认 00:00–08:00）给电池充电（不超过上限）；其余时间负荷超过目标线就放电顶到目标线；
    - SOC 跨日连续，记录每月「实施前峰值 / 实施后峰值 / 实际削峰」。
    这是可达性验证（规则策略），不等同于最优调度。
    """
    labels = list(getattr(load, "time_labels", []) or [])
    vals = list(getattr(load, "load_array", []) or [])
    target = max(0.0, float(shave_kw))
    if not labels or not vals or len(labels) != len(vals) or int(units) <= 0:
        return {"ok": False, "reason": "缺少负荷曲线或台数无效", "targetKw": target, "months": []}

    interval = int(getattr(load, "interval_min", 15) or 15)
    dt = interval / 60.0
    power = float(units) * float(kw_per_unit)
    usable = float(units) * float(kwh_per_unit) * float(dod)
    soc = usable * 0.5

    months: dict[str, dict[str, float]] = {}
    for lm in getattr(load, "months", []) or []:
        months[lm.month] = {"before": float(lm.peak_kw), "after": float("-inf")}
    if not months:
        return {"ok": False, "reason": "负荷摘要没有月度峰值", "targetKw": target, "months": []}

    total_out = 0.0
    for lab, raw_p in zip(labels, vals):
        try:
            p = float(raw_p)
            t = datetime.strptime(str(lab), "%Y-%m-%d %H:%M") - timedelta(minutes=interval)
        except (TypeError, ValueError):
            continue
        info = months.get(t.strftime("%Y-%m"))
        if info is None:
            continue
        limit = max(0.0, info["before"] - target)
        charge = 0.0
        discharge = 0.0
        if charge_start <= t.hour < charge_end and soc < usable - 1e-9:
            room = usable - soc
            stored = min(power * dt * eff, room)
            charge = stored / eff
            soc += stored
        grid = p + charge
        if grid > limit and soc > 1e-9:
            need = grid - limit
            out_power = min(power, need)
            deliver = min(out_power * dt, soc * eff)
            if deliver > 0:
                discharge = deliver / dt
                soc -= deliver / eff
                total_out += deliver
        after = grid - discharge
        if after > info["after"]:
            info["after"] = after

    rows: list[dict[str, Any]] = []
    for key in sorted(months):
        info = months[key]
        before = float(info["before"])
        after = float(info["after"]) if info["after"] != float("-inf") else before
        rows.append({
            "month": key,
            "beforeKw": round(before, 1),
            "afterKw": round(after, 1),
            "shaveKw": round(max(0.0, before - after), 1),
        })
    if not rows:
        return {"ok": False, "reason": "没有可用的月度数据", "targetKw": target, "months": []}

    shaves = [r["shaveKw"] for r in rows]
    min_shave = min(shaves)
    avg_shave = sum(shaves) / len(shaves)
    covered = all(s >= target * 0.9 for s in shaves) if target > 0 else True
    coverage = (avg_shave / target) if target > 0 else 1.0
    return {
        "ok": True,
        "targetKw": round(target, 1),
        "coverage": round(min(1.0, coverage), 3),
        "covered": bool(covered),
        "minShaveKw": round(min_shave, 1),
        "avgShaveKw": round(avg_shave, 1),
        "energyKwh": round(total_out, 1),
        "cycles": round(total_out / (float(units) * float(kwh_per_unit)), 1) if units else 0.0,
        "achievableSavingYuan": round(avg_shave * float(demand_fee) * 12.0, 0) if demand_fee else 0.0,
        "months": rows,
        "note": "规则策略仿真（谷段充电、超目标线放电）；可达性验证，不等同于最优调度。",
    }
