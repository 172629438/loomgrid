
# -*- coding: utf-8 -*-
"""一键方案 · BOQ 工程量清单 / 概算（按 EPC 总价拆分，可导出 Excel）。"""
from __future__ import annotations

import os
from typing import Any

__all__ = ["build_boq", "export_boq_xlsx"]

# (项目名称, 规格说明, 分享比例) —— 比例合计 1.0
_LINES = [
    ("储能一体柜", "125kW/261.248kWh 液冷一体柜（含电池簇/PCS/BMS/消防/空调/箱体）", 0.70),
    ("EMS 能量管理系统", "含本地 EMS 与云端平台接入", 0.02),
    ("并网/汇流柜及配电改造", "并网柜、汇流、计量改造", 0.05),
    ("电缆、桥架及辅材", "直流/交流电缆、桥架、辅材", 0.05),
    ("基础、防雷接地及土建", "设备基础、接地网、土建恢复", 0.05),
    ("运输、吊装及保险", "设备运输、吊装、运输保险", 0.03),
    ("安装、调试及并网验收", "安装、调试、并网验收", 0.07),
    ("设计、项目管理及资料", "设计、项目管理、竣工资料", 0.03),
]


def build_boq(chosen: Any, model: Any = None, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """按 EPC 总价拆分工程量清单（概算口径）。"""
    units = int(chosen.units)
    epc = float(chosen.epc)
    items: list[dict[str, Any]] = []
    for index, (name, spec, share) in enumerate(_LINES, start=1):
        amount = epc * share
        is_cabinet = name.startswith("储能一体柜")
        qty = units if is_cabinet else 1
        unit = "台" if is_cabinet else "项"
        items.append({
            "no": index, "name": name, "spec": spec,
            "qty": qty, "unit": unit,
            "unitPrice": round(amount / qty, 2) if qty else 0.0,
            "amount": round(amount, 0), "share": share,
        })
    total = round(sum(i["amount"] for i in items), 0)
    return {
        "items": items, "total": total,
        "units": units, "epc": round(epc, 2),
        "epcPerKwh": round(epc / float(chosen.kwh), 4) if chosen.kwh else None,
        "epcPerW": round(epc / (float(chosen.kw) * 1000.0), 4) if chosen.kw else None,
        "note": "概算按 EPC 总价的比例拆分（设备 70% / EMS 2% / 电气 5% / 电缆辅材 5% / 土建基础 5% / "
                "运输 3% / 安装调试 7% / 设计管理 3%），非供应商报价。",
    }


def export_boq_xlsx(path: str, boq: dict[str, Any], project_name: str = "") -> str:
    import openpyxl
    from openpyxl.styles import Font

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "工程量清单"
    ws.append(["工程量清单（概算）" + (" · " + project_name if project_name else "")])
    ws.cell(1, 1).font = Font(bold=True, size=13)
    ws.append(["序号", "项目名称", "规格说明", "数量", "单位", "单价(元)", "合价(元)", "占比"])
    for c in ws[2]:
        c.font = Font(bold=True)
    for it in boq["items"]:
        ws.append([it["no"], it["name"], it["spec"], it["qty"], it["unit"],
                   it["unitPrice"], it["amount"], it["share"]])
    ws.append(["", "合计", "", "", "", "", boq["total"], 1.0])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    ws.append([])
    ws.append(["说明", boq["note"]])
    ws.append(["系统规模", f"{boq['units']} 台 · {boq['epcPerW']} 元/W · {boq['epcPerKwh']} 元/Wh"])
    for col, w in (("A", 6), ("B", 26), ("C", 56), ("D", 7), ("E", 6),
                   ("F", 12), ("G", 12), ("H", 8)):
        ws.column_dimensions[col].width = w
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path
