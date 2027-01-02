
# -*- coding: utf-8 -*-
"""一键方案 · 商务模式对比：业主自投 / EMC 分享 / 融资租赁。"""
from __future__ import annotations

from typing import Any

from .contracts import Candidate, RevenueModel
from .finance_model import _fade_for, _irr, _payback_from, financial_summary, normalize_params

__all__ = ["DEFAULT_BIZ", "build_business"]

DEFAULT_BIZ: dict[str, float] = {
    "emc_share_owner": 0.15,   # EMC：业主分成（占毛收益）
    "lease_down_rate": 0.15,   # 融资租赁：首付占 EPC
    "lease_rate": 0.09,        # 融资租赁：年租金占 EPC
    "lease_years": 8,          # 融资租赁：租期（年）
}


def _norm_biz(biz: dict[str, Any] | None) -> dict[str, float]:
    out = dict(DEFAULT_BIZ)
    src = biz if isinstance(biz, dict) else {}

    def num(key: str, lo: float, hi: float) -> None:
        v = src.get(key, out[key])
        try:
            v = float(v)
        except (TypeError, ValueError):
            v = out[key]
        out[key] = max(lo, min(hi, v))

    num("emc_share_owner", 0.0, 0.9)
    num("lease_down_rate", 0.0, 0.9)
    num("lease_rate", 0.0, 0.5)
    num("lease_years", 1, 15)
    out["lease_years"] = int(round(out["lease_years"]))
    return out


def _summary(cf: list[float], rate: float = 0.06) -> dict[str, Any]:
    """现金流（含第 0 年）→ 首年净额 / 回本 / IRR / NPV（按 params 的折现率）。"""
    invest = max(0.0, -cf[0]) if cf else 0.0
    flows = cf[1:]
    irr = _irr(list(cf)) if invest > 0 else None
    payback = _payback_from([float(x) for x in flows], invest) if invest > 0 else None
    npv = sum(v / ((1.0 + rate) ** i) for i, v in enumerate(cf))
    return {
        "invest": round(invest, 2),
        "year1": round(float(flows[0]), 2) if flows else 0.0,
        "total": round(float(sum(flows)), 2),
        "payback": payback,
        "irr": round(irr * 100.0, 2) if irr is not None else None,
        "npv": round(npv, 2),
    }


def build_business(chosen: Candidate, model: RevenueModel,
                   params: dict[str, Any] | None = None,
                   biz: dict[str, Any] | None = None) -> dict[str, Any]:
    """三种商务模式下「业主 / 投资方」各自的口径。

    毛收益 = 循环收益（首年 year1 × 保持率）+ 需量节省；运维 = EPC × om_rate。
    自投：业主出 EPC；EMC：投资方出 EPC，业主按毛收益分成；
    租赁：业主首付 down×EPC，租期每年付 lease_rate×EPC，租期后收益全归业主。
    """
    p = normalize_params(params)
    # 商务假设默认读 params（normalize_params 已收敛范围）；显式 biz 仍优先（兼容旧调用）。
    b = _norm_biz(biz if isinstance(biz, dict) else p)
    fin = financial_summary(chosen, model, p)
    years = int(fin["years"])
    fade = _fade_for(model, years)
    capex = float(chosen.epc)
    cycle1 = float(chosen.year1)
    ds = float(chosen.demand_saving)
    om = capex * float(p["om_rate"])
    gross = [cycle1 * fade[i] + ds for i in range(years)]
    net_after_om = [g - om for g in gross]
    # v3.2.31fix: 期末残值（EPC×residual_rate）与 financial_summary 同口径计入末年。
    # 原三模式全漏 → 同一 Excel 里「现金流」NPV 与「商务模式-自投」NPV 差 10 万。
    residual = capex * float(p.get("residual_rate") or 0.0)
    if net_after_om:
        net_after_om[-1] += residual
    rate = float(p["discount_rate"])

    modes: list[dict[str, Any]] = []

    # 1) 业主自投
    self_cf = [-capex] + net_after_om
    modes.append({
        "key": "self", "name": "业主自投",
        "owner": _summary(self_cf, rate), "investor": None,
        "note": "业主全额出资，独享全部收益（循环 + 需量节省）并承担运维；IRR 为全投资税前 IRR。",
    })

    # 2) EMC 分享
    share = float(b["emc_share_owner"])
    owner_cf = [0.0] + [g * share for g in gross]
    inv_net = [g * (1.0 - share) - om for g in gross]
    if inv_net:
        inv_net[-1] += residual  # 残值归出资方
    inv_cf = [-capex] + inv_net
    owner_sum = _summary(owner_cf, rate)
    owner_sum["payback"] = None  # 无投入，不适用
    modes.append({
        "key": "emc", "name": f"EMC 分享（业主分成 {share * 100:.0f}%）",
        "owner": owner_sum, "investor": _summary(inv_cf, rate),
        "note": "投资方出资建设并运维，业主零投入按毛收益分成；投资方收益 = 毛收益×(1−分成)−运维。",
    })

    # 3) 融资租赁
    down = capex * float(b["lease_down_rate"])
    rent = capex * float(b["lease_rate"])
    lease_years = int(b["lease_years"])
    # v3.2.31fix: 租期长于计算年限时延展到租期结束（原只到 years，剩余租金被截断）；
    # 残值归期满后的业主。
    horizon = max(years, lease_years)
    fade_ext = list(fade) + ([fade[-1]] if fade else [1.0]) * (horizon - len(fade))
    lease_net = [cycle1 * fade_ext[i] + ds - om for i in range(horizon)]
    if lease_net:
        lease_net[-1] += residual
    owner_lease = [-down] + [lease_net[i] - (rent if i < lease_years else 0.0) for i in range(horizon)]
    lessor = [-capex + down] + [rent if i < lease_years else 0.0 for i in range(horizon)]
    modes.append({
        "key": "lease",
        "name": (f"融资租赁（首付 {down / capex * 100:.0f}%，年租金 {rent / capex * 100:.0f}%×{lease_years} 年）"
                 if capex else "融资租赁"),
        "owner": _summary(owner_lease, rate), "investor": _summary(lessor, rate),
        "note": "业主首付后按年付租金，租期内承担运维、享受收益；出租方投入 EPC−首付、收租金（期满无残值）。",
    })

    return {"biz": b, "params": p, "capex": round(capex, 2), "years": years,
            "grossYear1": round(gross[0], 2) if gross else 0.0, "omYear": round(om, 2),
            "modes": modes}
