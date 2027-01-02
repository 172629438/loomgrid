# -*- coding: utf-8 -*-
"""一键方案 · 敏感性分析与三情景（保守/基准/乐观）+ Tornado 图。"""
from __future__ import annotations

import copy
import os
from typing import Any

from .contracts import Candidate, RevenueModel
from .finance_model import financial_summary
from .revenue import calc_candidate

__all__ = ["build_sensitivity", "tornado_chart", "cashflow_chart", "SCENARIOS"]

# 三情景：按相对系数组合（电价 / 运行天数 / EPC / 需量节省）
SCENARIOS: list[dict[str, Any]] = [
    {"key": "conservative", "name": "保守", "priceScale": 0.90, "daysScale": 0.90, "epcScale": 1.05, "shaveScale": 0.90},
    {"key": "base", "name": "基准", "priceScale": 1.00, "daysScale": 1.00, "epcScale": 1.00, "shaveScale": 1.00},
    {"key": "optimistic", "name": "乐观", "priceScale": 1.10, "daysScale": 1.05, "epcScale": 0.97, "shaveScale": 1.05},
]

# 单因素敏感性：名称 + 相对系数（低 / 高）
_FACTORS = [
    ("price", "电价水平", "价格 -20%", "价格 +20%", 0.80, 1.20, "price"),
    ("epc", "EPC 单价", "EPC -15%", "EPC +15%", 0.85, 1.15, "epc"),
    ("days", "年运行天数", "天数 -10%", "天数 +10%", 0.90, 1.10, "days"),
    ("shave", "需量节省", "需量 -20%", "需量 +20%", 0.80, 1.20, "shave"),
]


def _scaled_candidate(model: RevenueModel, chosen: Candidate, *, price_scale: float = 1.0,
                      epc_scale: float = 1.0, days_scale: float = 1.0,
                      shave_scale: float = 1.0, params: dict | None = None,
                      ) -> tuple[Candidate, RevenueModel]:
    """按相对系数缩放省模型 / EPC / 运行天数 / 需量节省，重新算一个候选。"""
    m = copy.deepcopy(model)
    if price_scale != 1.0:
        m.price_sharp *= price_scale
        m.price_peak *= price_scale
        m.price_flat *= price_scale
        m.price_valley *= price_scale
        m.price_pv *= price_scale
    if epc_scale != 1.0:
        m.epc_per_wh *= epc_scale
    if days_scale != 1.0:
        m.run_days = max(0.0, min(365.0, m.run_days * days_scale))
    ds = float(chosen.demand_saving) * shave_scale
    cand = calc_candidate(m, chosen.units, demand_saving=ds, params=params)
    return cand, m


def _metrics(cand: Candidate, model: RevenueModel, params: dict[str, Any]) -> dict[str, Any]:
    fin = financial_summary(cand, model, params)
    return {
        "total10y": round(float(cand.total10y), 2),
        "year1": round(float(cand.year1), 2),
        "epc": round(float(cand.epc), 2),
        "payback": round(float(cand.payback), 2),
        "npv": fin["npv"],
        "irr": fin["irr"],
        "dynamic_payback": fin["dynamic_payback"],
        "lcos": fin["lcos"],
    }


def build_sensitivity(ctx: dict, chosen: Candidate, model: RevenueModel) -> dict[str, Any]:
    """基准指标 + 4 个单因素（低/高）+ 三情景。"""
    params = ctx.get("params") or {}
    base = _metrics(chosen, model, params)
    factors: list[dict[str, Any]] = []
    for key, name, low_label, high_label, low_f, high_f, kind in _FACTORS:
        low_c, low_m = _scaled_candidate(model, chosen, params=params, **{f"{kind}_scale": low_f})
        high_c, high_m = _scaled_candidate(model, chosen, params=params, **{f"{kind}_scale": high_f})
        factors.append({
            "key": key, "name": name,
            "lowLabel": low_label, "highLabel": high_label,
            "low": _metrics(low_c, low_m, params),
            "high": _metrics(high_c, high_m, params),
            "lowDeltaNpv": round(_metrics(low_c, low_m, params)["npv"] - base["npv"], 2),
            "highDeltaNpv": round(_metrics(high_c, high_m, params)["npv"] - base["npv"], 2),
        })
    scenarios: list[dict[str, Any]] = []
    for sc in SCENARIOS:
        if sc["key"] == "base":
            scenarios.append({"key": "base", "name": "基准", **{k: sc[k] for k in ("priceScale", "daysScale", "epcScale", "shaveScale")}, "metrics": base})
            continue
        cand, m = _scaled_candidate(
            model, chosen, price_scale=sc["priceScale"], epc_scale=sc["epcScale"],
            days_scale=sc["daysScale"], shave_scale=sc["shaveScale"], params=params,
        )
        scenarios.append({"key": sc["key"], "name": sc["name"],
                          **{k: sc[k] for k in ("priceScale", "daysScale", "epcScale", "shaveScale")},
                          "metrics": _metrics(cand, m, params)})
    return {"base": base, "factors": factors, "scenarios": scenarios}


def tornado_chart(sens: dict[str, Any], out_path: str) -> str:
    """以 NPV 变化量画 Tornado 图（万元）。返回路径；matplotlib 不可用时返回空串。"""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from .charts import _font
    except Exception:
        return ""
    factors = list(sens.get("factors") or [])
    if not factors:
        return ""
    base = float((sens.get("base") or {}).get("npv") or 0.0)
    labels = [f["name"] for f in factors][::-1]
    lows = [(float(f["low"]["npv"]) - base) / 10000.0 for f in factors][::-1]
    highs = [(float(f["high"]["npv"]) - base) / 10000.0 for f in factors][::-1]
    fig, ax = plt.subplots(figsize=(9.5, 3.4), dpi=110)
    ys = list(range(len(labels)))
    colors_low = ["#c0504d" if v < 0 else "#2f6f4f" for v in lows]
    colors_high = ["#2f6f4f" if v >= 0 else "#c0504d" for v in highs]
    ax.barh([y + 0.18 for y in ys], lows, height=0.34, color=colors_low)
    ax.barh([y - 0.18 for y in ys], highs, height=0.34, color=colors_high)
    ax.axvline(0, color="#888888", linewidth=1)
    for i, v in enumerate(lows):
        ax.text(v + (0.25 if v >= 0 else -0.25), i + 0.18, f"{v:+.1f}", va="center", ha="left" if v >= 0 else "right", fontsize=8)
    for i, v in enumerate(highs):
        ax.text(v + (0.25 if v >= 0 else -0.25), i - 0.18, f"{v:+.1f}", va="center", ha="left" if v >= 0 else "right", fontsize=8)
    ax.set_yticks(ys)
    ax.set_yticklabels(labels)
    ax.set_xlabel("NPV 变化（万元）")
    ax.set_title("敏感性分析（单因素对 NPV 的影响，基准 NPV = %.1f 万元）" % (base / 10000.0))
    ax.grid(True, axis="x", linestyle=":", alpha=0.5)
    plt.rcParams["font.sans-serif"] = [_font()]
    plt.rcParams["axes.unicode_minus"] = False
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)
    return out_path


def cashflow_chart(finance: dict[str, Any], out_path: str) -> str:
    """年净现金流柱 + 累计净现金流线（万元）。matplotlib 不可用时返回空串。"""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from .charts import _font
    except Exception:
        return ""
    yearly = list(finance.get("yearly") or [])
    cumulative = list(finance.get("cumulative") or [])
    if not yearly:
        return ""
    xs = list(range(1, len(yearly) + 1))
    fig, ax1 = plt.subplots(figsize=(9.5, 3.4), dpi=110)
    ax1.bar(xs, [y / 10000.0 for y in yearly], color="#4a7c59", label="年净现金流")
    ax1.set_xlabel("年份")
    ax1.set_ylabel("年净现金流（万元）")
    ax1.set_xticks(xs)
    ax2 = ax1.twinx()
    ax2.plot(xs, [c / 10000.0 for c in cumulative], color="#b5532a", marker="o", linewidth=1.5, label="累计")
    ax2.set_ylabel("累计净现金流（万元）")
    ax1.set_title("现金流：年净现金流与累计（EPC %.1f 万元，折现率 %.1f%%）" % (
        float(finance.get("capex") or 0.0) / 10000.0, float(finance.get("discount_rate") or 0.0) * 100.0))
    ax1.grid(True, axis="y", linestyle=":", alpha=0.4)
    plt.rcParams["font.sans-serif"] = [_font()]
    plt.rcParams["axes.unicode_minus"] = False
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)
    return out_path