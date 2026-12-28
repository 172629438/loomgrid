# -*- coding: utf-8 -*-
"""Case 文件（v3.2.12）：把「一组输入 + 参数」存成 JSON，可复现、可传递、可审计。

    from loomgrid_algos.casefile import make_demo_case, save_case, load_case, run_case

    c = make_demo_case()          # 96 点示例 case
    save_case("my_case.json", c)  # 写
    c2 = load_case("my_case.json")
    out = run_case(c2)            # 用 optimal_dispatch_lp 跑 → 摘要

文件就是普通 JSON：
    {"version": 1, "name": "...", "dt": 0.25,
     "load_kw": [...], "buy_price": [...], "sell_price": [...],
     "params": {"batt_kwh": 1000, "Pmax": 500, "eta_c": 0.95, ...}}
"""
from __future__ import annotations

import json

try:
    from . import dispatch as _dispatch
except ImportError:                 # 顶层 import（examples / CLI 的 sys.path 用法）
    import dispatch as _dispatch  # type: ignore[no-redef]

VERSION = 1
REQUIRED = ("load_kw", "buy_price", "sell_price")
PARAM_KEYS = ("batt_kwh", "Pmax", "eta_c", "eta_d", "soc_min", "soc_max", "soc_init", "dt")


def validate_case(case: dict) -> dict:
    """结构校验；缺字段 / 长度不一致 → ValueError。返回原 dict。"""
    if not isinstance(case, dict):
        raise ValueError("case 必须是 dict")
    for k in REQUIRED:
        if k not in case:
            raise ValueError(f"case 缺字段: {k}")
        if not isinstance(case[k], list) or not case[k]:
            raise ValueError(f"case.{k} 必须是非空列表")
    n = len(case["load_kw"])
    for k in ("buy_price", "sell_price"):
        if len(case[k]) != n:
            raise ValueError(f"case.{k} 长度 {len(case[k])} != load_kw {n}")
    p = case.get("params") or {}
    if not isinstance(p, dict):
        raise ValueError("case.params 必须是 dict")
    return case


def make_demo_case() -> dict:
    """96 点（15 分钟）示例 case：负荷 + 分时电价 + 电池参数。"""
    import numpy as np
    n = 96
    h = np.arange(n) * 0.25
    load = 500.0 + 250.0 * np.sin((h - 6) / 24 * 2 * np.pi) ** 2
    buy = np.where((h < 8) | (h >= 22), 0.30,
                   np.where(((h >= 11) & (h < 13)) | ((h >= 17) & (h < 22)), 1.10, 0.65))
    sell = (buy * 0.35)
    return {
        "version": VERSION, "name": "demo-96pt", "dt": 0.25,
        "load_kw": [round(float(x), 3) for x in load],
        "buy_price": [round(float(x), 3) for x in buy],
        "sell_price": [round(float(x), 3) for x in sell],
        "params": {"batt_kwh": 1000.0, "Pmax": 500.0, "eta_c": 0.95, "eta_d": 0.95,
                   "soc_min": 0.05, "soc_max": 0.95, "soc_init": 0.5, "dt": 0.25},
    }


def save_case(path: str, case: dict) -> str:
    """写 JSON（UTF-8，indent=1 便于 diff）。返回 path。"""
    validate_case(case)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(case, f, ensure_ascii=False, indent=1)
    return path


def load_case(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return validate_case(json.load(f))


def run_case(case: dict) -> dict:
    """跑 optimal_dispatch_lp，返回摘要（可行 / revenue / 充放量 / 期末 SOC）。"""
    validate_case(case)
    p = case.get("params") or {}
    kw = {k: float(p[k]) for k in PARAM_KEYS if k in p}
    dt = float(case.get("dt", kw.pop("dt", 0.25)))
    if "dt" in p:
        kw.pop("dt", None)
    r = _dispatch.optimal_dispatch_lp(case["load_kw"], case["buy_price"], case["sell_price"],
                                      dt=dt, **kw)
    if not r.get("feasible"):
        return {"feasible": False, "message": r.get("message", "")}
    import numpy as np
    ch = float(np.sum(r["ch"]) * dt)
    dis = float(np.sum(r["dis"]) * dt)
    return {"feasible": True, "revenue": r.get("revenue", 0.0),
            "charge_kwh": round(ch, 1), "discharge_kwh": round(dis, 1),
            "peak_demand": r.get("peak_demand")}
