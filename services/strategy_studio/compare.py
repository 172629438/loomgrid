# -*- coding: utf-8 -*-
"""多策略对比：同一电池/电价假设下的 SOC 曲线采样与经济摘要（供合并对比图）。"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from .battery import simulate
from .constants import StudioError

_SAMPLE_STEP = 15  # 15 分钟采样 → 97 个点（0..1440）


def compare_strategies(
    entries: Sequence[Mapping[str, Any]],
    battery: Mapping[str, Any] | None = None,
    prices: Mapping[str, Any] | None = None,
    days: int = 1,
) -> list[dict[str, Any]]:
    """对多条策略跑同一套电池/电价假设，返回可叠图的摘要。

    entries: [{"name": str, "periods": [分钟制时段]}]
    返回每条：name / soc（15 分钟采样）/ valid / errors / totals / economics / warnings。
    """
    results: list[dict[str, Any]] = []
    for entry in entries:
        name = str(entry.get("name", ""))
        periods = entry.get("periods") or []
        try:
            sim = simulate(periods, battery, prices, days)
        except StudioError as exc:
            results.append({"name": name, "soc": [0.0], "valid": False, "errors": [str(exc)],
                            "totals": {}, "economics": {}, "warnings": 0})
            continue
        soc = sim["soc"]
        sampled = [round(soc[i], 2) for i in range(0, len(soc), _SAMPLE_STEP)]
        if soc and (len(soc) - 1) % _SAMPLE_STEP:
            sampled.append(round(soc[-1], 2))
        results.append({
            "name": name,
            "soc": sampled,
            "valid": sim["valid"],
            "errors": sim["errors"][:3],
            "totals": sim["totals"],
            "economics": sim["economics"],
            "warnings": len(sim["warnings"]),
        })
    return results


__all__ = ["compare_strategies"]
