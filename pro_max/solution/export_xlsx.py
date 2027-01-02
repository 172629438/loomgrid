# -*- coding: utf-8 -*-
"""导出收益测算 xlsx：候选对比 / 所选方案 10 年表 / 模型参数 / 现金流 / 敏感性 / 数据校核。"""
from __future__ import annotations

import os

from .contracts import Candidate, RevenueModel


def _bold(ws, row=1):
    from openpyxl.styles import Font
    for c in ws[row]:
        c.font = Font(bold=True)


def _widths(ws, widths):
    for col, w in widths.items():
        ws.column_dimensions[col].width = w


def _sheet_finance(wb, finance: dict):
    ws = wb.create_sheet("现金流")
    p = finance.get("params") or {}
    ws.append(["财务指标（税前，不含融资）"])
    _bold(ws, 1)
    rows = [
        ("总投资 EPC（元）", finance.get("capex")),
        ("折现率", p.get("discount_rate")),
        ("年运维费率", p.get("om_rate")),
        ("计算年限", finance.get("years")),
        ("期末残值率", p.get("residual_rate")),
        ("净现值 NPV（元）", finance.get("npv")),
        ("内部收益率 IRR（%）", finance.get("irr")),
        ("静态回收期（年）", finance.get("payback")),
        ("动态回收期（年）", finance.get("dynamic_payback")),
        ("度电成本 LCOS（元/kWh）", finance.get("lcos")),
        ("首年放电量（kWh）", finance.get("discharge_kwh_year1")),
        ("全周期净收益（元）", finance.get("total_net")),
        ("投资回报率 ROI", finance.get("roi")),
    ]
    for label, value in rows:
        ws.append([label, value])
    ws.append([])
    ws.append(["年份", "容量保持率", "年净现金流(元)", "累计净现金流(元)", "折现累计(元)"])
    header_row = ws.max_row
    _bold(ws, header_row)
    fade = finance.get("fade") or []
    yearly = finance.get("yearly") or []
    cum = finance.get("cumulative") or []
    disc = finance.get("discounted_cumulative") or []
    ws.append(["第0年", 1.0, -float(finance.get("capex") or 0.0), -float(finance.get("capex") or 0.0),
               -float(finance.get("capex") or 0.0)])
    for i in range(len(yearly)):
        ws.append([f"第{i + 1}年",
                   fade[i] if i < len(fade) else None,
                   yearly[i] if i < len(yearly) else None,
                   cum[i] if i < len(cum) else None,
                   disc[i] if i < len(disc) else None])
    _widths(ws, {"A": 26, "B": 14, "C": 18, "D": 20, "E": 18})
    return ws


def _sheet_sensitivity(wb, sens: dict, years: int = 10):
    ws = wb.create_sheet("敏感性")
    ws.append(["敏感性分析（单因素）"])
    _bold(ws, 1)
    ws.append(["因素", "情形", "首年收益(元)", f"{years}年收益(元)", "NPV(元)", "IRR(%)", "回本期(年)", "动态回收期(年)", "LCOS"])
    _bold(ws, 2)
    base = sens.get("base") or {}
    ws.append(["基准", "基准", base.get("year1"), base.get("total10y"), base.get("npv"),
               base.get("irr"), base.get("payback"), base.get("dynamic_payback"), base.get("lcos")])
    for f in sens.get("factors") or []:
        for side, label_key in (("low", "lowLabel"), ("high", "highLabel")):
            m = f.get(side) or {}
            ws.append([f.get("name"), f.get(label_key), m.get("year1"), m.get("total10y"),
                       m.get("npv"), m.get("irr"), m.get("payback"), m.get("dynamic_payback"), m.get("lcos")])
    ws.append([])
    ws.append(["情景", "电价系数", "天数系数", "EPC系数", "需量系数", "NPV(元)", "IRR(%)", "回本期(年)", f"{years}年收益(元)"])
    scen_header = ws.max_row
    _bold(ws, scen_header)
    for sc in sens.get("scenarios") or []:
        m = sc.get("metrics") or {}
        ws.append([sc.get("name"), sc.get("priceScale"), sc.get("daysScale"), sc.get("epcScale"),
                   sc.get("shaveScale"), m.get("npv"), m.get("irr"), m.get("payback"), m.get("total10y")])
    _widths(ws, {"A": 16, "B": 12, "C": 14, "D": 16, "E": 14, "F": 14, "G": 10, "H": 14, "I": 14})
    return ws


def _sheet_reconcile(wb, rec: dict):
    ws = wb.create_sheet("数据校核")
    ws.append(["电费单 vs 负荷数据 对账"])
    _bold(ws, 1)
    ws.append(["项目", "电费单口径", "负荷口径", "差额", "偏差%", "是否一致", "说明"])
    _bold(ws, 2)
    for it in rec.get("items") or []:
        ws.append([it.get("label"), it.get("bill"), it.get("load"), it.get("diff"),
                   it.get("diffPct"), "是" if it.get("ok") else "否", it.get("note")])
    if rec.get("tou"):
        ws.append([])
        ws.append(["分时占比", "账单占比%", "负荷占比%", "偏差(百分点)", "是否一致"])
        _bold(ws, ws.max_row)
        for t in rec.get("tou") or []:
            ws.append([t.get("label"), t.get("billPct"), t.get("loadPct"), t.get("diffPct"),
                       "是" if t.get("ok") else "否"])
    q = rec.get("quality") or {}
    ws.append([])
    ws.append(["负荷数据质量"])
    _bold(ws, ws.max_row)
    for label, key in (("数据点", "points"), ("天数", "days"), ("间隔(分钟)", "intervalMin"),
                       ("缺点数", "missingPoints"), ("缺点占比%", "missingPct"),
                       ("负功率点数", "negativePoints"), ("峰值(kW)", "peakKw"),
                       ("谷值(kW)", "minKw"), ("均值(kW)", "avgKw"), ("负荷率%", "loadRatePct"),
                       ("反送电量(kWh)", "kwhSell"), ("开始", "start"), ("结束", "end")):
        ws.append([label, q.get(key)])
    ws.append(["结论", rec.get("summary")])
    _widths(ws, {"A": 20, "B": 18, "C": 18, "D": 16, "E": 12, "F": 12, "G": 42})
    return ws


def _sheet_business(wb, biz: dict) -> None:
    ws = wb.create_sheet("商务模式")
    ws.append(["商务模式对比（业主 / 投资方）"])
    _bold(ws, 1)
    ws.append(["模式", "业主投入(元)", "业主首年(元)", "业主回本(年)", "业主 IRR(%)", "业主 周期累计(元)", "投资方投入(元)", "投资方首年(元)", "投资方回本(年)", "投资方 IRR(%)"])
    _bold(ws, 2)
    for m in biz.get("modes") or []:
        ow = m.get("owner") or {}
        iv = m.get("investor") or {}
        ws.append([m.get("name"), ow.get("invest"), ow.get("year1"), ow.get("payback"),
                   ow.get("irr"), ow.get("total"), iv.get("invest") if iv else None,
                   iv.get("year1") if iv else None, iv.get("payback") if iv else None,
                   iv.get("irr") if iv else None])
    ws.append([])
    for m in biz.get("modes") or []:
        ws.append(["说明", m.get("name"), m.get("note")])
    _widths(ws, {"A": 34, "B": 14, "C": 14, "D": 12, "E": 12, "F": 16, "G": 14, "H": 14, "I": 14, "J": 12})
    return ws


def _sheet_checklist(wb, chk: dict) -> None:
    ws = wb.create_sheet("接入校核")
    ws.append(["接入条件校核（生成时点）"])
    _bold(ws, 1)
    ws.append(["项目", "状态", "当前值", "要求", "说明"])
    _bold(ws, 2)
    for it in chk.get("items") or []:
        ws.append([it.get("label"), it.get("status"), str(it.get("value") or ""),
                   it.get("required"), it.get("note")])
    ws.append(["汇总", chk.get("summary")])
    ws.append(["是否通过", "是" if chk.get("ok") else "否"])
    _widths(ws, {"A": 18, "B": 10, "C": 22, "D": 40, "E": 44})
    return ws


def _sheet_demand(wb, sim: dict) -> None:
    ws = wb.create_sheet("需量仿真")
    ws.append(["需量控制仿真（真实负荷，规则策略）"])
    _bold(ws, 1)
    if not sim.get("ok"):
        ws.append(["状态", sim.get("reason") or "无数据"])
        _widths(ws, {"A": 20, "B": 60})
        return ws
    ws.append(["目标每月削峰(kW)", sim.get("targetKw"), "平均实际(kW)", sim.get("avgShaveKw"),
               "最小月实际(kW)", sim.get("minShaveKw"), "达成率", sim.get("coverage"),
               "是否达标", "是" if sim.get("covered") else "否"])
    ws.append(["放电量(kWh)", sim.get("energyKwh"), "等效循环", sim.get("cycles"),
               "年需量节省(元)", sim.get("achievableSavingYuan")])
    ws.append([])
    ws.append(["月份", "实施前峰值(kW)", "实施后峰值(kW)", "实际削峰(kW)"])
    _bold(ws, ws.max_row)
    for m in sim.get("months") or []:
        ws.append([m.get("month"), m.get("beforeKw"), m.get("afterKw"), m.get("shaveKw")])
    ws.append(["说明", sim.get("note")])
    _widths(ws, {"A": 22, "B": 16, "C": 16, "D": 16})
    return ws

def write_revenue_xlsx(path: str, models: list[RevenueModel], candidates: list[Candidate],
                       chosen: Candidate, extras: dict | None = None) -> str:
    import openpyxl

    extras = extras or {}
    _years = int((extras.get("finance") or {}).get("years") or 10)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "候选对比"
    head = ["模型", "柜数", "功率(kW)", "容量(kWh)", "EPC(元)", "首年收益(元)",
            f"{_years}年收益(元)", "回本期(年)", "需量节省(元/年)", "可行", "备注"]
    ws.append(head)
    _bold(ws)
    for c in candidates:
        ws.append([c.model_name, c.units, c.kw, c.kwh, round(c.epc, 0), round(c.year1, 0),
                   round(c.total10y, 0), c.payback, round(c.demand_saving, 0),
                   "是" if c.feasible else "否", c.note])
    _widths(ws, {"A": 12, "B": 7, "C": 10, "D": 11, "E": 12, "F": 14, "G": 15,
                 "H": 12, "I": 16, "J": 7, "K": 28})

    ws2 = wb.create_sheet("所选方案")
    ws2.append(["方案", f"{chosen.model_name} · {chosen.units} 台 · {chosen.kw:g}kW/{chosen.kwh:g}kWh"])
    ws2.append(["EPC(元)", round(chosen.epc, 0), "回本期(年)", chosen.payback])
    ws2.append([])
    ws2.append(["年份", "容量保持率", "峰谷套利收益(元)", "需量电费节省(元)", "年收益合计(元)", "累计收益(元)"])
    _bold(ws2, 4)
    fade = None
    for m in models:
        if m.name == chosen.model_name:
            fade = m.fade
            break
    fade = fade or []
    for i in range(len(chosen.yearly)):
        f = fade[i] if i < len(fade) else 0.0
        y = chosen.yearly[i] if i < len(chosen.yearly) else 0.0
        cs = chosen.cumulative[i] if i < len(chosen.cumulative) else 0.0
        ws2.append([i + 1, f, round(y - chosen.demand_saving, 0), round(chosen.demand_saving, 0),
                    round(y, 0), round(cs, 0)])
    ws2.append([f"{_years}年收益", "", "", "", "", round(chosen.total10y, 0)])
    ws2.append(["年平均收益", "", "", "", "", round(chosen.total10y / max(_years, 1), 0)])

    ws3 = wb.create_sheet("模型参数")
    ws3.append(["模型", "尖峰", "高峰", "平段", "低谷", "光伏上网价", "容量电费(元/kVA·月)",
                "需量电费(元/kW·月)", "DOD", "年运行天数", "7-9月天数", "充电效率", "放电效率",
                "每柜容量(kWh)", "EPC(元/Wh)", "需量节省(元/年)"])
    _bold(ws3)
    for m in models:
        ws3.append([m.name, m.price_sharp, m.price_peak, m.price_flat, m.price_valley,
                    m.price_pv, m.capacity_fee, m.demand_fee, m.dod, m.run_days, m.summer_days,
                    m.charge_eff, m.discharge_eff, m.kwh_per_unit, m.epc_per_wh, m.demand_saving])
    ws3.append([])
    ws3.append(["循环策略（普通月 / 7-9月）"])
    for m in models:
        ws3.append([m.name] + [f"{r.label}: {r.normal}/{r.summer}" for r in m.cycles])

    if extras.get("finance"):
        _sheet_finance(wb, extras["finance"])
    if extras.get("sensitivity"):
        _sheet_sensitivity(wb, extras["sensitivity"], _years)
    if extras.get("reconcile"):
        _sheet_reconcile(wb, extras["reconcile"])
    if extras.get("business"):
        _sheet_business(wb, extras["business"])
    if extras.get("checklist"):
        _sheet_checklist(wb, extras["checklist"])
    if extras.get("demandSim"):
        _sheet_demand(wb, extras["demandSim"])

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    return path
