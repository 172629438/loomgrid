
# -*- coding: utf-8 -*-
"""一键方案 · 文档包：Word 技术协议（模板）+ 独立 HTML 方案报告。"""
from __future__ import annotations

import base64
import html
import os
import time
from typing import Any

__all__ = ["write_technical_agreement", "write_html_report"]

_UNIT_KW = 125.0
_UNIT_KWH = 261.248


def _fmt_money(v: Any) -> str:
    try:
        return f"{float(v):,.2f}"
    except (TypeError, ValueError):
        return "-"


def _fmt_int(v: Any) -> str:
    try:
        return f"{float(v):,.0f}"
    except (TypeError, ValueError):
        return "-"


def write_technical_agreement(path: str, data: dict[str, Any]) -> str:
    """生成《储能系统技术协议（模板）》docx：参数/范围/验收/质保等条款占位待商务填写。"""
    from docx import Document
    from docx.shared import Pt

    project = str(data.get("project_name") or "储能项目")
    units = int(data.get("units") or 0)
    kw = float(data.get("kw") or 0.0)
    kwh = float(data.get("kwh") or 0.0)
    province = str(data.get("province") or "")
    account = str(data.get("account_name") or "")
    model_name = str(data.get("model_name") or "")
    fin = data.get("finance") or {}

    doc = Document()
    title = doc.add_heading("储能系统技术协议（模板）", level=0)
    title.alignment = 1
    doc.add_paragraph(f"项目名称：{project}")
    doc.add_paragraph("甲方（业主）：____________________")
    doc.add_paragraph("乙方（承包方）：____________________")
    doc.add_paragraph(f"编制日期：{time.strftime('%Y-%m-%d')}")
    doc.add_paragraph("说明：本文件由 LoomGrid「一键方案」自动生成，为技术条款模板；带【】的条款与最终参数由甲乙双方商务确认。")

    doc.add_heading("1. 项目范围", level=1)
    doc.add_paragraph(
        f"本协议就 {project}（{province}，用电户名：{account or '—'}）的 "
        f"{kw:g} kW / {kwh:g} kWh 用户侧储能系统，约定设备供货、运输、安装、调试、并网验收与质保服务。"
        f"系统由 {units} 台 {_UNIT_KW:g}kW/{_UNIT_KWH:g}kWh 储能一体柜组成，采用「{model_name}」运行策略。"
    )

    doc.add_heading("2. 设备清单", level=1)
    table = doc.add_table(rows=3, cols=5)
    table.style = "Table Grid"
    headers = ["序号", "设备名称", "规格参数", "数量", "单位"]
    for i, h in enumerate(headers):
        table.cell(0, i).text = h
    table.cell(1, 0).text = "1"
    table.cell(1, 1).text = "储能一体柜"
    table.cell(1, 2).text = "125kW / 261.248kWh 液冷一体柜（含电池簇、PCS、BMS、消防、空调）"
    table.cell(1, 3).text = str(units)
    table.cell(1, 4).text = "台"
    table.cell(2, 0).text = "2"
    table.cell(2, 1).text = "EMS 能量管理系统"
    table.cell(2, 2).text = "本地 EMS + 云端平台接入（含监控、策略下发、报表）"
    table.cell(2, 3).text = "1"
    table.cell(2, 4).text = "套"

    doc.add_heading("3. 主要技术参数", level=1)
    for line in (
        "电池类型：LFP 磷酸铁锂；单柜标称电量 261.248 kWh；单柜额定功率 125 kW；",
        "循环寿命：≥8000 次（厂家数据，以质保函为准）；",
        "工作温度、防护等级（IP55）、防腐等级等以设备规格书为准；",
        "并网电压：0.4 kV 低压侧并网（具体接入点见《接入条件校核》）。",
    ):
        doc.add_paragraph(line, style="List Bullet")

    doc.add_heading("4. 性能保证与质保", level=1)
    doc.add_paragraph(f"4.1 系统容量保持率：按省收益模型给出的保持率曲线（详见《收益测算.xlsx》）；EPC 总投资 {_fmt_int(fin.get('capex'))} 元。")
    doc.add_paragraph("4.2 质保期：【商务填写】年；质保期内免费维修/更换（人为及不可抗力除外）。")
    doc.add_paragraph("4.3 响应时效：【商务填写】（建议 2 小时响应 / 24 小时到场）。")
    doc.add_paragraph("4.4 容量保持率承诺：【商务填写】（可参考：第 10 年 ≥ 70%）。")

    doc.add_heading("5. 工期与进度", level=1)
    doc.add_paragraph("合同生效并收到预付款后【商务填写】日内完成供货；现场具备条件后【商务填写】日内完成安装调试。")

    doc.add_heading("6. 验收", level=1)
    for line in (
        "到货验收：型号、数量、外观、随机资料（合格证、检测报告、说明书）齐全；",
        "安装调试验收：绝缘、接地、保护定值、通信、充放电功能正常；",
        "试运行验收：连续试运行 30 天（或按合同约定），系统可用率 ≥ 【商务填写】%。",
    ):
        doc.add_paragraph(line, style="List Bullet")

    doc.add_heading("7. 付款方式", level=1)
    doc.add_paragraph("【商务填写】例如：预付 30% / 到货 40% / 验收 20% / 质保金 10%。")

    doc.add_heading("8. 甲乙双方责任边界", level=1)
    for line in (
        "甲方：提供设备安装场地、市电接入点、并网条件，配合办理接入/备案手续，提供现场施工条件；",
        "乙方：设备供货、运输、安装、调试、并网验收及质保期服务，提供竣工资料与操作培训。",
    ):
        doc.add_paragraph(line, style="List Bullet")

    checklist = data.get("checklist") or {}
    if checklist.get("items"):
        doc.add_heading("9. 接入条件校核（生成时点）", level=1)
        for it in checklist["items"]:
            doc.add_paragraph(f"{it.get('label')}：{it.get('status')}（{it.get('value')}；{it.get('note')}）",
                              style="List Bullet")

    doc.add_heading("10. 附则", level=1)
    doc.add_paragraph("本协议未尽事宜，双方另行协商；附件包括《收益测算.xlsx》《工程量清单.xlsx》《方案报告.html》。")
    doc.add_paragraph("本模板不构成法律意见；正式签约前请由法务/商务复核参数与条款。")

    for para in doc.paragraphs:
        for run in para.runs:
            if run.font.size is None:
                run.font.size = Pt(10.5)

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    doc.save(path)
    return path


def _img_tag(path: str, alt: str) -> str:
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        b64 = base64.b64encode(raw).decode("ascii")
        return (f'<figure><img alt="{html.escape(alt)}" src="data:image/png;base64,{b64}"/>'
                f'<figcaption>{html.escape(alt)}</figcaption></figure>')
    except OSError:
        return ""


def _table(headers: list[str], rows: list[list[Any]], numeric_from: int = 99) -> str:
    out = ['<table><thead><tr>']
    for h in headers:
        out.append(f"<th>{html.escape(str(h))}</th>")
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>")
        for i, cell in enumerate(row):
            cls = ' class="num"' if i >= numeric_from else ""
            out.append(f"<td{cls}>{html.escape('' if cell is None else str(cell))}</td>")
        out.append("</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def write_html_report(path: str, data: dict[str, Any]) -> str:
    """独立 HTML 方案报告（内嵌样式与图表，无需外部依赖即可打开）。"""
    project = str(data.get("project_name") or "储能项目")
    fin = data.get("finance") or {}
    rec = data.get("reconcile") or {}
    sens = data.get("sensitivity") or {}
    biz = data.get("business") or {}
    boq = data.get("boq") or {}
    chk = data.get("checklist") or {}
    cand = data.get("candidate") or {}
    bill = data.get("bill") or {}
    load = data.get("load") or {}
    _years = int(fin.get("years") or 10)

    parts: list[str] = []
    parts.append("<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\"/>")
    parts.append(f"<title>{html.escape(project)} · 储能系统方案报告</title>")
    parts.append("<style>"
                 "body{font-family:'Microsoft YaHei',Arial,sans-serif;margin:0;background:#f5f4ef;color:#222}"
                 "header{background:#1f2937;color:#fff;padding:26px 36px}"
                 "header h1{margin:0 0 6px;font-size:24px}header p{margin:0;color:#c7cbd1;font-size:13px}"
                 "main{max-width:1080px;margin:0 auto;padding:22px 30px 40px}"
                 "section{background:#fff;border:1px solid #e3e0d6;border-radius:8px;padding:16px 20px;margin:14px 0}"
                 "h2{font-size:17px;margin:2px 0 10px;border-left:4px solid #b08a3e;padding-left:8px}"
                 "table{border-collapse:collapse;width:100%;font-size:12.5px;margin:6px 0}"
                 "th,td{border:1px solid #d8d4c8;padding:5px 7px;text-align:left}"
                 "th{background:#f0ede3}td.num{text-align:right;font-variant-numeric:tabular-nums}"
                 ".kpi{display:flex;flex-wrap:wrap;gap:10px}"
                 ".kpi div{flex:1 1 130px;background:#faf8f1;border:1px solid #e4dfcf;border-radius:6px;padding:10px}"
                 ".kpi b{display:block;font-size:19px;color:#8a5a12}.kpi span{font-size:12px;color:#666}"
                 "figure{margin:8px 0}figure img{max-width:100%;border:1px solid #ddd}figcaption{font-size:12px;color:#777}"
                 "footer{font-size:12px;color:#888;text-align:center;padding:14px}"
                 ".ok{color:#1c7c4a}.warn{color:#a86b00}.fail{color:#b3261e}"
                 "</style></head><body>")
    parts.append(f"<header><h1>{html.escape(project)} · 储能系统方案报告</h1>")
    parts.append(f"<p>{html.escape(str(data.get('province') or ''))} · {html.escape(str(data.get('model_name') or ''))}"
                 f" · {int(data.get('units') or 0)} 台 · {float(data.get('kw') or 0):g} kW / {float(data.get('kwh') or 0):g} kWh"
                 f" · 生成于 {html.escape(time.strftime('%Y-%m-%d %H:%M'))}</p></header><main>")

    parts.append("<section><h2>核心指标</h2><div class=\"kpi\">")
    for label, value in (
        ("总投资 EPC", f"{_fmt_money(fin.get('capex'))} 元"),
        ("首年收益", f"{_fmt_money(float(cand.get('year1') or 0))} 元"),
        ("NPV", f"{_fmt_money(fin.get('npv'))} 元"),
        ("IRR", f"{fin.get('irr') if fin.get('irr') is not None else '—'} %"),
        ("静态回收期", f"{fin.get('payback') if fin.get('payback') is not None else '—'} 年"),
        ("动态回收期", f"{fin.get('dynamic_payback') if fin.get('dynamic_payback') is not None else '—'} 年"),
        ("LCOS", f"{fin.get('lcos') if fin.get('lcos') is not None else '—'} 元/kWh"),
    ):
        parts.append(f"<div><b>{html.escape(value)}</b><span>{html.escape(label)}</span></div>")
    parts.append("</div></section>")

    parts.append("<section><h2>项目概况</h2>")
    parts.append(_table(["项目", "值"], [
        ["户号", bill.get("account_no", "")], ["户名", bill.get("account_name", "")],
        ["用电类别", bill.get("category", "")], ["电压等级", bill.get("voltage", "")],
        ["年电量 (kWh)", _fmt_int(bill.get("annual_kwh"))], ["年电费 (元)", _fmt_money(bill.get("annual_amount"))],
        ["平均电价 (元/kWh)", f"{float(bill.get('avg_price') or 0):.4f}"],
        ["最大需量 (kW)", _fmt_int(bill.get("max_demand_kw"))],
        ["负荷点数 / 天数", f"{int(load.get('points') or 0)} / {int(load.get('days') or 0)}"],
        ["峰值 (kW)", f"{float(load.get('peak_kw') or 0):g}"],
        ["年均负荷 (kW)", f"{float(load.get('avg_kw') or 0):g}"],
        ["负荷率", f"{float(load.get('load_rate') or 0) * 100:.1f}%"],
    ], numeric_from=1))
    parts.append("</section>")

    if rec:
        parts.append("<section><h2>数据校核（电费单 vs 负荷）</h2>")
        rows = [[i.get("label"), _fmt_money(i.get("bill")), _fmt_money(i.get("load")),
                 _fmt_money(i.get("diff")), f"{i.get('diffPct')}%", "一致" if i.get("ok") else "偏差"] for i in rec.get("items", [])]
        parts.append(_table(["项目", "电费单口径", "负荷口径", "差额", "偏差", "结论"], rows, numeric_from=1))
        parts.append(f"<p>{html.escape(str(rec.get('summary') or ''))}</p></section>")

    parts.append("<section><h2>配置方案</h2>")
    parts.append(_table(["模型", "台数", "功率 (kW)", "容量 (kWh)", "EPC (元)", "首年收益 (元)", f"{_years} 年收益 (元)", "回本 (年)"], [
        [cand.get("model_name"), cand.get("units"), f"{float(cand.get('kw') or 0):g}",
         f"{float(cand.get('kwh') or 0):g}", _fmt_money(cand.get("epc")), _fmt_money(cand.get("year1")),
         _fmt_money(cand.get("total10y")), cand.get("payback")]], numeric_from=1))
    parts.append("</section>")

    if fin:
        parts.append("<section><h2>财务分析（现金流）</h2>")
        rows = []
        fade = fin.get("fade") or []
        yearly = fin.get("yearly") or []
        cum = fin.get("cumulative") or []
        for i in range(len(yearly)):
            rows.append([f"第 {i + 1} 年", f"{float(fade[i]):g}" if i < len(fade) else "",
                         _fmt_money(yearly[i]), _fmt_money(cum[i]) if i < len(cum) else ""])
        parts.append(_table(["年份", "容量保持率", "年净现金流 (元)", "累计净现金流 (元)"], rows, numeric_from=1))
        parts.append(f"<p>折现率 {fin.get('discount_rate')} · 运维 {fin.get('om_annual')} 元/年 · "
                     f"年限 {fin.get('years')} 年 · 说明：税前、不含融资。</p></section>")

    charts = data.get("charts") or []
    if charts:
        parts.append("<section><h2>图表</h2>")
        for ch in charts:
            parts.append(_img_tag(str(ch), os.path.splitext(os.path.basename(str(ch)))[0]))
        parts.append("</section>")

    if sens:
        parts.append("<section><h2>敏感性分析 & 三情景</h2>")
        rows = []
        for sc in sens.get("scenarios") or []:
            m = sc.get("metrics") or {}
            rows.append([sc.get("name"), _fmt_money(m.get("npv")), m.get("irr"), m.get("payback"), _fmt_money(m.get("total10y"))])
        parts.append(_table(["情景", "NPV (元)", "IRR (%)", "回本期 (年)", f"{_years} 年收益 (元)"], rows, numeric_from=1))
        rows = []
        for f in sens.get("factors") or []:
            lo, hi = f.get("low") or {}, f.get("high") or {}
            rows.append([f.get("name"), _fmt_money(lo.get("npv")), _fmt_money(hi.get("npv")), f"{f.get('lowDeltaNpv')}", f"{f.get('highDeltaNpv')}"])
        parts.append(_table(["因素", "低情形 NPV", "高情形 NPV", "低ΔNPV", "高ΔNPV"], rows, numeric_from=1))
        parts.append("</section>")

    if biz:
        parts.append("<section><h2>商务模式对比</h2>")
        rows = []
        for m in biz.get("modes") or []:
            ow = m.get("owner") or {}
            iv = m.get("investor") or {}
            rows.append([m.get("name"), _fmt_money(ow.get("invest")), _fmt_money(ow.get("year1")),
                         ow.get("payback"), ow.get("irr"), iv.get("irr") if iv else "—", iv.get("payback") if iv else "—"])
        parts.append(_table(["模式", "业主投入", "业主首年收益", "业主回本", "业主 IRR%", "投资方 IRR%", "投资方回本"], rows, numeric_from=1))
        parts.append("</section>")

    if boq:
        parts.append("<section><h2>工程量清单（概算）</h2>")
        rows = [[i.get("no"), i.get("name"), i.get("spec"), i.get("qty"), i.get("unit"),
                 _fmt_money(i.get("unitPrice")), _fmt_money(i.get("amount"))] for i in boq.get("items", [])]
        rows.append(["", "合计", "", "", "", "", _fmt_money(boq.get("total"))])
        parts.append(_table(["序号", "项目", "规格", "数量", "单位", "单价 (元)", "合价 (元)"], rows, numeric_from=3))
        parts.append(f"<p>{html.escape(str(boq.get('note') or ''))}</p></section>")

    if chk:
        parts.append("<section><h2>接入条件校核</h2>")
        rows = [[i.get("label"), i.get("status"), str(i.get("value")), i.get("required"), i.get("note")] for i in chk.get("items", [])]
        parts.append(_table(["项目", "状态", "当前", "要求", "说明"], rows))
        parts.append(f"<p>{html.escape(str(chk.get('summary') or ''))}</p></section>")

    parts.append("<section><h2>计算假设与数据来源</h2><ul>")
    for line in data.get("assumption_lines") or []:
        parts.append(f"<li>{html.escape(str(line))}</li>")
    parts.append("</ul></section>")
    parts.append(f"<footer>LoomGrid Pro Max · 一键方案 · {html.escape(project)} · 本报告为测算参考，以实际合同与运行数据为准</footer>")
    parts.append("</main></body></html>")

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("".join(parts))
    return path
