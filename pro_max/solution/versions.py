
# -*- coding: utf-8 -*-
"""一键方案 · 方案版本：保存快照、列出、两份方案差异表。"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any

__all__ = ["build_snapshot", "save_version", "list_versions", "load_version", "diff_versions"]

_FIELDS = [
    ("项目名称", "projectName"), ("省份", "province"), ("台数", "units"), ("模型", "model"),
    ("功率 (kW)", "kw"), ("容量 (kWh)", "kwh"), ("EPC (元)", "epc"),
    ("首年收益 (元)", "year1"), ("计算期收益 (元)", "total10y"), ("回本 (年)", "payback"),
    ("NPV (元)", "npv"), ("IRR (%)", "irr"), ("动态回收期 (年)", "dynamicPayback"),
    ("LCOS (元/kWh)", "lcos"),
    ("折现率", "params.discount_rate"), ("运维费率", "params.om_rate"),
    ("年限", "params.years"), ("电价系数", "params.price_scale"),
    ("EPC 单价", "params.epc_per_wh"), ("DOD", "params.dod"),
    ("效率", "params.efficiency"), ("运行天数", "params.run_days"),
    ("需量电价", "params.demand_fee"), ("需量削减目标 (kW)", "shaveKw"),
]


def _safe(text: str) -> str:
    return re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", str(text or "")).strip(" .") or "方案"


def build_snapshot(project_name: str, province: str, chosen: Any, finance: dict[str, Any],
                   params: dict[str, Any] | None, shave_kw: float = 0.0) -> dict[str, Any]:
    return {
        "version": 1,
        "createdAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "projectName": project_name, "province": province,
        "units": int(chosen.units), "model": chosen.model_name,
        "kw": chosen.kw, "kwh": chosen.kwh, "epc": chosen.epc,
        "year1": chosen.year1, "total10y": chosen.total10y, "payback": chosen.payback,
        "npv": finance.get("npv"), "irr": finance.get("irr"), "lcos": finance.get("lcos"),
        "dynamicPayback": finance.get("dynamic_payback"),
        "params": dict(params or {}), "shaveKw": float(shave_kw),
    }


def save_version(out_dir: str, project_name: str, snapshot: dict[str, Any],
                 stamp: str | None = None) -> str:
    vdir = os.path.join(out_dir, "版本")
    os.makedirs(vdir, exist_ok=True)
    stamp = stamp or time.strftime("%Y%m%d-%H%M%S")
    base = _safe(project_name)
    path = os.path.join(vdir, f"{stamp}_{base}.json")
    suffix = 2
    while os.path.exists(path):
        path = os.path.join(vdir, f"{stamp}_{base}_{suffix}.json")
        suffix += 1
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(snapshot, fh, ensure_ascii=False, indent=1)
    return path


def load_version(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return data if isinstance(data, dict) else {}


def list_versions(out_dir: str) -> list[dict[str, Any]]:
    vdir = os.path.join(out_dir, "版本")
    rows: list[dict[str, Any]] = []
    if not os.path.isdir(vdir):
        return rows
    for name in sorted(os.listdir(vdir)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(vdir, name)
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        rows.append({"path": path, "name": name, "projectName": data.get("projectName", ""),
                     "createdAt": data.get("createdAt", ""), "units": data.get("units"),
                     "model": data.get("model"), "total10y": data.get("total10y"),
                     "npv": data.get("npv")})
    return rows


def _pick(data: dict[str, Any], dotted: str) -> Any:
    cur: Any = data
    for part in dotted.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def diff_versions(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    changed = 0
    for label, path in _FIELDS:
        va, vb = _pick(a, path), _pick(b, path)
        if va is None and vb is None:
            continue
        try:
            same = abs(float(va) - float(vb)) < 1e-9 if va is not None and vb is not None else va == vb
        except (TypeError, ValueError):
            same = va == vb
        if not same:
            changed += 1
        rows.append({"label": label, "a": va, "b": vb, "changed": not same})
    return {"rows": rows, "changed": changed,
            "a": {"projectName": a.get("projectName"), "createdAt": a.get("createdAt")},
            "b": {"projectName": b.get("projectName"), "createdAt": b.get("createdAt")}}
