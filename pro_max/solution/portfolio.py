
# -*- coding: utf-8 -*-
"""一键方案 · 多项目台账 / 组合看板。"""
from __future__ import annotations

import json
import os
import time
from typing import Any

__all__ = ["load_ledger", "append_entry", "summarize"]


def load_ledger(path: str) -> list[dict[str, Any]]:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def append_entry(path: str, entry: dict[str, Any]) -> list[dict[str, Any]]:
    """按 key（默认 项目名|输出目录）更新或追加一条；写回 JSON 列表。"""
    entries = load_ledger(path)
    record = dict(entry)
    record.setdefault("key", f"{record.get('projectName', '')}|{record.get('outDir', '')}")
    record.setdefault("savedAt", time.strftime("%Y-%m-%d %H:%M:%S"))
    out: list[dict[str, Any]] = []
    replaced = False
    for item in entries:
        if item.get("key") == record["key"]:
            out.append(record)
            replaced = True
        else:
            out.append(item)
    if not replaced:
        out.append(record)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    return out


def summarize(entries: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(entries)
    def total(key: str) -> float:
        acc = 0.0
        for e in entries:
            try:
                acc += float(e.get(key) or 0.0)
            except (TypeError, ValueError):
                pass
        return acc

    paybacks = [float(e["payback"]) for e in entries
                if isinstance(e.get("payback"), (int, float)) and e["payback"] < 99]
    irrs = [float(e["irr"]) for e in entries if isinstance(e.get("irr"), (int, float))]
    return {
        "count": n,
        "totalKw": round(total("kw"), 1),
        "totalKwh": round(total("kwh"), 1),
        "totalEpc": round(total("epc"), 2),
        "totalYear1": round(total("year1"), 2),
        "total10y": round(total("total10y"), 2),
        "totalNpv": round(total("npv"), 2),
        "avgPayback": round(sum(paybacks) / len(paybacks), 2) if paybacks else None,
        "avgIrr": round(sum(irrs) / len(irrs), 2) if irrs else None,
        "weightedPayback": round(total("epc") / total("year1"), 2) if total("year1") > 0 else None,
    }
