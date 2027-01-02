
# -*- coding: utf-8 -*-
"""一键方案 · 接入条件校核（现场条件 / 并网 / 反送）+ 收资清单 checklist。"""
from __future__ import annotations

from typing import Any

__all__ = ["build_checklist"]

AREA_PER_UNIT_M2 = 2.0
FIRE_DISTANCE_M = 3.0
GROUND_RESISTANCE_OHM = 4.0
TRANSFORMER_LOAD_RATIO = 0.9


def _num(value: Any):
    if value is None or value == "":
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def _item(key: str, label: str, required: str, value: Any, status: str, note: str) -> dict[str, Any]:
    return {"key": key, "label": label, "required": required,
            "value": value, "status": status, "note": note}


def build_checklist(ctx: dict, chosen: Any, site: dict[str, Any] | None = None) -> dict[str, Any]:
    """按现场数据自动校核 6 项 + 人工确认 4 项；未填写的记 unfilled。"""
    site = site if isinstance(site, dict) else {}
    bill = ctx["bill"]
    max_demand = float(getattr(bill, "max_demand_kw", 0.0) or 0.0)
    units = int(getattr(chosen, "units", 0) or 0)
    need_area = units * AREA_PER_UNIT_M2
    items: list[dict[str, Any]] = []

    cap = _num(site.get("transformer_capacity_kva"))
    # v3.2.31fix: kVA→kW 要乘功率因数（原直接把 kW 需量与 kVA×0.9 比，系统性偏宽松）；
    # 功率因数缺省 0.9，site 可用 power_factor 覆盖。
    pf = _num(site.get("power_factor"))
    if pf is None or pf <= 0 or pf > 1:
        pf = 0.9
    if cap is None or cap <= 0:
        items.append(_item("transformer", "变压器容量",
                           f"最大需量 ≤ 功率因数×90% × 容量（当前需量 {max_demand:.0f} kW）",
                           "未填", "unfilled", "填变压器额定容量（kVA）后自动校核"))
    else:
        limit = cap * pf * TRANSFORMER_LOAD_RATIO
        ok = max_demand <= limit
        items.append(_item("transformer", "变压器容量",
                           f"最大需量 ≤ {limit:.0f} kW（{cap:g} kVA × 功率因数 {pf:g} × 90%）",
                           f"容量 {cap:g} kVA / 需量 {max_demand:.0f} kW",
                           "ok" if ok else "fail",
                           "需量在容量 90%（按功率因数折算）以内；储能充电不增加最大需量时可由现有容量覆盖" if ok
                           else "最大需量已超过容量 90%（按功率因数折算），需先扩容或限功率运行"))

    area = _num(site.get("area_m2"))
    if area is None:
        items.append(_item("area", "可用场地面积",
                           f"≥ {need_area:.1f} ㎡（{units} 台 × {AREA_PER_UNIT_M2:g} ㎡/台）",
                           "未填", "unfilled", "按柜体占地 + 柜间通道估算，实际以现场为准"))
    else:
        ok = area >= need_area
        items.append(_item("area", "可用场地面积",
                           f"≥ {need_area:.1f} ㎡（{units} 台 × {AREA_PER_UNIT_M2:g} ㎡/台）",
                           f"{area:g} ㎡", "ok" if ok else "fail",
                           "面积满足" if ok else f"面积不足（差 {need_area - area:.1f} ㎡）"))

    fire = _num(site.get("fire_distance_m"))
    if fire is None:
        items.append(_item("fire_distance", "储能系统防火间距", f"≥ {FIRE_DISTANCE_M:g} m（或设防火墙）",
                           "未填", "unfilled", "设防火墙时距离不限，具体以当地消防意见为准"))
    else:
        ok = fire >= FIRE_DISTANCE_M
        items.append(_item("fire_distance", "储能系统防火间距", f"≥ {FIRE_DISTANCE_M:g} m（或设防火墙）",
                           f"{fire:g} m", "ok" if ok else "warn",
                           "间距满足" if ok else "间距不足，需设防火墙或调整布置（以当地消防意见为准）"))

    export_allowed = site.get("export_allowed")
    if export_allowed is None:
        items.append(_item("export", "是否允许反送", "允许 / 不允许（不允许需配防逆流）",
                           "未填", "unfilled", "不允许反送时需配置防逆流（CT 监测 + 限功率）"))
    else:
        ok = bool(export_allowed)
        items.append(_item("export", "是否允许反送", "允许 / 不允许（不允许需配防逆流）",
                           "允许" if ok else "不允许",
                           "ok" if ok else "warn",
                           "可直接并网" if ok else "需配置防逆流，防止光伏/储能反送被罚"))

    spare = site.get("breaker_spare")
    if spare is None:
        items.append(_item("breaker", "并网开关余量", "并网柜/配电柜有可用开关间隔", "未填", "unfilled",
                           "现场确认并网点点位与开关间隔"))
    else:
        ok = bool(spare)
        items.append(_item("breaker", "并网开关余量", "并网柜/配电柜有可用开关间隔",
                           "有" if ok else "无", "ok" if ok else "warn",
                           "可直接并网" if ok else "需新增并网柜或改造配电柜"))

    ground = _num(site.get("ground_resistance"))
    if ground is None:
        items.append(_item("grounding", "接地电阻", f"≤ {GROUND_RESISTANCE_OHM:g} Ω",
                           "未填", "unfilled", "现场实测或预留接地网改造"))
    else:
        ok = ground <= GROUND_RESISTANCE_OHM
        items.append(_item("grounding", "接地电阻", f"≤ {GROUND_RESISTANCE_OHM:g} Ω",
                           f"{ground:g} Ω", "ok" if ok else "warn",
                           "满足" if ok else "偏高，需增加接地极或改造接地网"))

    for key, label, req, note in (
        ("foundation", "基础与承重", "基础水平、承重满足设备重量（现场确认）", "柜体约 2.5 吨/台，需按厂家基础图施工"),
        ("cable", "电缆路径", "电缆路径 / 长度 / 桥架已确认（现场确认）", "长距离需核算压降与损耗"),
        ("permit", "备案与并网手续", "接入申请 / 消防备案 / 验收资料清单已交底", "按当地供电公司与消防要求办理"),
        ("om", "运维与质保", "运维边界 / 响应时效 / 质保年限已确认（商务确认）", "含巡检、备品备件、远程监控"),
    ):
        items.append(_item(key, label, req, "待确认", "unfilled", note))

    counts = {"ok": 0, "warn": 0, "fail": 0, "unfilled": 0}
    for it in items:
        counts[it["status"]] = counts.get(it["status"], 0) + 1
    summary = (f"自动校核：通过 {counts['ok']} / 预警 {counts['warn']} / 不通过 {counts['fail']}；"
               f"待现场确认 {counts['unfilled']} 项")
    return {"items": items, "counts": counts, "site": site, "summary": summary,
            "ok": counts["fail"] == 0}
