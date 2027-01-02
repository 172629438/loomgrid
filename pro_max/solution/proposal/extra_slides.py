
# -*- coding: utf-8 -*-
"""一键方案 · 追加动态页：财务/敏感性/商务/数据校核/接入校核/假设。

插在母版第 20 页（投资收益）之后，沿用母版版式：白底、深灰标题、方正兰亭字体、红色强调。
"""
from __future__ import annotations

import os
from typing import Any

from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Pt

__all__ = ["append_extra_slides"]

_FONT_T = "方正兰亭粗黑简体"
_FONT_B = "方正兰亭黑简体"
_DARK = RGBColor(0x33, 0x33, 0x33)
_GRAY = RGBColor(0x55, 0x55, 0x55)
_ACCENT = RGBColor(0xC0, 0x1F, 0x1F)
_LIGHT = RGBColor(0xF2, 0xEF, 0xE6)
_LINE = RGBColor(0xD8, 0xD2, 0xC2)

_LEFT = 508000
_TOP = 381000
_WIDTH = 11176000
_HEIGHT = 508000


def _fmt(value: Any, digits: int = 0, dash: str = "—") -> str:
    if value is None:
        return dash
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"{v:,.{digits}f}"


def _new_slide(prs):
    layout = prs.slide_layouts[6]
    for i, lay in enumerate(prs.slide_layouts):
        if lay.name == "空白":
            layout = lay
            break
    return prs.slides.add_slide(layout)


def _title(slide, text: str) -> None:
    box = slide.shapes.add_textbox(Emu(_LEFT), Emu(_TOP), Emu(_WIDTH), Emu(_HEIGHT))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text
    run.font.size = Pt(26)
    run.font.bold = True
    run.font.name = _FONT_T
    run.font.color.rgb = _DARK


def _textbox(slide, left: int, top: int, width: int, height: int, lines: list[str],
             size: float = 12, color: RGBColor = _GRAY, bold: bool = False,
             align: PP_ALIGN | None = None) -> None:
    box = slide.shapes.add_textbox(Emu(left), Emu(top), Emu(width), Emu(height))
    tf = box.text_frame
    tf.word_wrap = True
    first = True
    for line in lines:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        if align is not None:
            p.alignment = align
        run = p.add_run()
        run.text = str(line)
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.name = _FONT_B
        run.font.color.rgb = color


def _style_cell(cell, text: str, size: float, bold: bool, color: RGBColor, fill: RGBColor | None = None) -> None:
    cell.text = str(text)
    for para in cell.text_frame.paragraphs:
        for run in para.runs:
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.name = _FONT_B
            run.font.color.rgb = color
    if fill is not None:
        cell.fill.solid()
        cell.fill.fore_color.rgb = fill


def _table(slide, headers: list[str], rows: list[list[Any]], left: int, top: int, width: int,
           height: int, size: float = 10.0, header_size: float | None = None) -> None:
    n_rows = len(rows) + 1
    n_cols = max(1, len(headers))
    shape = slide.shapes.add_table(n_rows, n_cols, Emu(left), Emu(top), Emu(width), Emu(height))
    table = shape.table
    col_w = int(width / n_cols)
    for c in range(n_cols):
        table.columns[c].width = Emu(col_w)
    for c, h in enumerate(headers):
        _style_cell(table.cell(0, c), h, header_size or size, True, _DARK, _LIGHT)
    for r, row in enumerate(rows, start=1):
        for c in range(n_cols):
            val = row[c] if c < len(row) else ""
            _style_cell(table.cell(r, c), "" if val is None else str(val), size, False, _GRAY)
    for r in range(n_rows):
        table.rows[r].height = Emu(int(height / n_rows))


def _picture(slide, path: str, left: int, top: int, max_w: int, max_h: int) -> bool:
    if not path or not os.path.exists(path):
        return False
    w, h = max_w, max_h
    try:
        from PIL import Image
        with Image.open(path) as im:
            iw, ih = im.size
        if iw > 0 and ih > 0:
            scale = min(max_w / float(iw), max_h / float(ih))
            w, h = int(iw * scale), int(ih * scale)
    except Exception:
        pass
    slide.shapes.add_picture(path, Emu(left), Emu(top), Emu(w), Emu(h))
    return True


def _kpis(slide, top: int, items: list[tuple[str, str]]) -> None:
    n = max(1, len(items))
    gap = 60000
    total = _WIDTH - _LEFT
    width = int((total - gap * (n - 1)) / n)
    for i, (label, value) in enumerate(items):
        left = _LEFT + i * (width + gap)
        box = slide.shapes.add_textbox(Emu(left), Emu(top), Emu(width), Emu(640000))
        tf = box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r1 = p.add_run()
        r1.text = value
        r1.font.size = Pt(20)
        r1.font.bold = True
        r1.font.name = _FONT_T
        r1.font.color.rgb = _ACCENT if i in (1, 2, 3) else _DARK
        p2 = tf.add_paragraph()
        p2.alignment = PP_ALIGN.CENTER
        r2 = p2.add_run()
        r2.text = label
        r2.font.size = Pt(10.5)
        r2.font.name = _FONT_B
        r2.font.color.rgb = _GRAY


def _slide_finance(prs, data: dict):
    s = _new_slide(prs)
    fin = data.get("finance") or {}
    p = fin.get("params") or {}
    _title(s, "2.7 财务指标与现金流")
    _kpis(s, 1080000, [
        ("总投资 EPC（元）", _fmt(fin.get("capex"))),
        ("净现值 NPV（元）", _fmt(fin.get("npv"))),
        ("内部收益率 IRR", (_fmt(fin.get("irr"), 1) + " %") if fin.get("irr") is not None else "—"),
        ("静态回收期（年）", _fmt(fin.get("payback"), 2)),
        ("动态回收期（年）", _fmt(fin.get("dynamic_payback"), 2)),
        ("度电成本 LCOS（元/kWh）", _fmt(fin.get("lcos"), 3)),
    ])
    chart = ""
    for c in data.get("charts") or []:
        if "现金流" in os.path.basename(str(c)):
            chart = str(c)
    if not _picture(s, chart, _LEFT, 1850000, _WIDTH - _LEFT, 3300000):
        _textbox(s, _LEFT, 2000000, _WIDTH - _LEFT, 400000,
                 ["（未生成现金流图：缺少 matplotlib 或无现金流数据）"], size=12)
    _textbox(s, _LEFT, 5450000, _WIDTH - _LEFT, 900000, [
        f"口径：税前、不含融资；折现率 {_fmt(float(p['discount_rate']) * 100, 1) if p.get('discount_rate') is not None else '—'}%"
        f" · 运维费率 {_fmt((p.get('om_rate') or 0) * 100, 2)}%/年（EPC 基数） · 计算年限 {fin.get('years', '—')} 年"
        f" · 残值率 {_fmt((p.get('residual_rate') or 0) * 100, 0)}%",
        "第 0 年 −EPC；第 i 年 = 循环收益（首年×保持率）+ 需量节省 − 运维；"
        "10 年后（若年限>10）保持率按第 10 年持平、未计电池更换。",
    ], size=10.5)
    return s


def _slide_sensitivity(prs, data: dict):
    s = _new_slide(prs)
    sens = data.get("sensitivity") or {}
    _title(s, "2.8 敏感性分析与情景对比")
    chart = ""
    for c in data.get("charts") or []:
        if "敏感" in os.path.basename(str(c)):
            chart = str(c)
    if not _picture(s, chart, _LEFT, 1050000, _WIDTH - _LEFT, 2650000):
        _textbox(s, _LEFT, 1100000, _WIDTH - _LEFT, 300000, ["（未生成敏感性图）"], size=12)
    rows = []
    for sc in sens.get("scenarios") or []:
        m = sc.get("metrics") or {}
        rows.append([sc.get("name"), _fmt(m.get("npv")), _fmt(m.get("irr"), 1), _fmt(m.get("payback"), 2),
                     _fmt(m.get("total10y"))])
    _table(s, ["情景", "NPV（元）", "IRR（%）", "回本期（年）", "10 年收益（元）"], rows,
           _LEFT, 3820000, _WIDTH - _LEFT, 1250000, size=10)
    frows = []
    for f in sens.get("factors") or []:
        lo, hi = f.get("low") or {}, f.get("high") or {}
        frows.append([f.get("name"), f.get("lowLabel"), _fmt(lo.get("npv")), f.get("highLabel"), _fmt(hi.get("npv"))])
    _table(s, ["因素", "低情形", "低情形 NPV（元）", "高情形", "高情形 NPV（元）"], frows,
           _LEFT, 5200000, _WIDTH - _LEFT, 1350000, size=9.5)
    return s


def _slide_reconcile(prs, data: dict):
    s = _new_slide(prs)
    rec = data.get("reconcile") or {}
    _title(s, "1.11 数据校核：电费单 vs 负荷")
    rows = []
    for it in rec.get("items") or []:
        rows.append([it.get("label"), _fmt(it.get("bill"), 1), _fmt(it.get("load"), 1),
                     _fmt(it.get("diff"), 1), f"{it.get('diffPct')}%", "一致" if it.get("ok") else "偏差"])
    _table(s, ["项目", "电费单口径", "负荷口径", "差额", "偏差", "结论"], rows,
           _LEFT, 1050000, 6900000, 1100000, size=10)
    trows = []
    for t in rec.get("tou") or []:
        trows.append([t.get("label"), f"{t.get('billPct')}%", f"{t.get('loadPct')}%",
                      f"{t.get('diffPct')} 个百分点", "一致" if t.get("ok") else "偏差"])
    _table(s, ["分时", "账单占比", "负荷占比", "偏差", "结论"], trows,
           _LEFT, 2320000, 6900000, 1300000, size=10)
    q = rec.get("quality") or {}
    lines = [
        f"年电量差 {_fmt((rec.get('items') or [{}])[0].get('diff'), 0)} kWh；结论：{rec.get('summary', '')}",
        "",
        "负荷数据质量：",
        f"· 数据点 {q.get('points', '—')} 个 / {q.get('days', '—')} 天 / 间隔 {q.get('intervalMin', '—')} 分钟",
        f"· 缺点 {q.get('missingPoints', '—')} 个（{q.get('missingPct', '—')}%）",
        f"· 峰值 {q.get('peakKw', '—')} kW / 谷值 {q.get('minKw', '—')} kW / 均值 {q.get('avgKw', '—')} kW",
        f"· 负荷率 {q.get('loadRatePct', '—')}% / 负功率点 {q.get('negativePoints', '—')} 个",
        f"· 反送电量 {_fmt(q.get('kwhSell'))} kWh",
        f"· 质量问题：{'；'.join(q.get('issues') or []) or '无'}",
    ]
    _textbox(s, 7600000, 1080000, 4100000, 4000000, lines, size=11)
    return s


def _slide_business(prs, data: dict):
    s = _new_slide(prs)
    biz = data.get("business") or {}
    _title(s, "2.9 商务模式对比（业主自投 / EMC / 融资租赁）")
    rows = []
    for m in biz.get("modes") or []:
        ow = m.get("owner") or {}
        iv = m.get("investor") or {}
        rows.append([m.get("name"), _fmt(ow.get("invest")), _fmt(ow.get("year1")),
                     _fmt(ow.get("payback"), 2), _fmt(ow.get("irr"), 1),
                     _fmt(iv.get("irr"), 1) if iv else "—", _fmt(iv.get("payback"), 2) if iv else "—"])
    _table(s, ["模式", "业主投入（元）", "业主首年（元）", "业主回本（年）", "业主 IRR（%）", "投资方 IRR（%）", "投资方回本（年）"],
           rows, _LEFT, 1080000, _WIDTH - _LEFT, 1500000, size=10)
    notes = []
    for m in biz.get("modes") or []:
        notes.append(f"· {m.get('name')}：{m.get('note')}")
    notes.append("单位：元；资本金 IRR 口径为税前、不含融资费用；折现参考 6%。")
    _textbox(s, _LEFT, 2900000, _WIDTH - _LEFT, 2500000, notes, size=11)
    return s


def _slide_checklist(prs, data: dict):
    s = _new_slide(prs)
    chk = data.get("checklist") or {}
    ds = data.get("demand_sim") or {}
    _title(s, "2.10 接入条件校核与需量控制验证")
    rows = []
    for it in chk.get("items") or []:
        rows.append([it.get("label"), it.get("status"), str(it.get("value") or ""),
                     str(it.get("required") or "")[:30], str(it.get("note") or "")[:28]])
    _table(s, ["项目", "状态", "当前值", "要求", "说明"], rows,
           _LEFT, 1050000, _WIDTH - _LEFT, 3950000, size=8.5, header_size=9.5)
    if ds.get("ok"):
        line = (f"需量控制仿真（真实负荷、规则策略）：目标每月削 {ds.get('targetKw')} kW → 平均 {ds.get('avgShaveKw')} kW、"
                f"最小 {ds.get('minShaveKw')} kW（达成率 {ds.get('coverage', 0) * 100:.0f}%），"
                f"{'达标' if ds.get('covered') else '未完全达标'}；年放电 {ds.get('energyKwh')} kWh。")
    else:
        line = "需量控制仿真：未运行（" + str(ds.get("reason") or "无数据") + "）"
    _textbox(s, _LEFT, 5250000, _WIDTH - _LEFT, 900000,
             [line, chk.get("summary", "")], size=10.5)
    return s


def _slide_assumptions(prs, data: dict):
    s = _new_slide(prs)
    _title(s, "附 计算假设与数据来源")
    lines = [f"· {x}" for x in (data.get("assumption_lines") or [])]
    if not lines:
        lines = ["· 无"]
    _textbox(s, _LEFT, 1080000, _WIDTH - _LEFT, 4400000, lines, size=12.5)
    _textbox(s, _LEFT, 5650000, _WIDTH - _LEFT, 600000,
             ["以上为本次测算的全部输入假设；数据与计算口径详见《收益测算.xlsx》《项目数据.json》。"], size=10.5)
    return s


def append_extra_slides(prs, data: dict, insert_at: int = 20) -> int:
    """在 insert_at（0 基，即母版第 insert_at 张之后）插入 6 张动态页；返回新增张数。"""
    builders = [_slide_finance, _slide_sensitivity, _slide_reconcile,
                _slide_business, _slide_checklist, _slide_assumptions]
    new_ids = []
    for builder in builders:
        try:
            s = builder(prs, data)
            new_ids.append(s.slide_id)
        except Exception:
            continue
    if not new_ids:
        return 0
    sld_lst = prs.slides._sldIdLst
    for offset, sid in enumerate(new_ids):
        target = None
        for el in list(sld_lst):
            if el.get("id") == str(sid) or int(el.id) == int(sid):
                target = el
                break
        if target is None:
            continue
        sld_lst.remove(target)
        sld_lst.insert(insert_at + offset, target)
    return len(new_ids)
