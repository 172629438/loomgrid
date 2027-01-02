# -*- coding: utf-8 -*-
"""把方案数据填进 1211 母版 PPTX（python-pptx），输出完整售前方案。

只改动态页：p1 封面 / p4 电价 / p6 分析 / p7–12 负荷曲线 / p13 容量测算 /
p15 设备清单 / p18 运行策略 / p20 投资收益。其余页原样不动。
"""
from __future__ import annotations

import os

__all__ = ["fill_proposal", "DEFAULT_TEMPLATE", "PptxWriteError"]


class PptxWriteError(RuntimeError):
    pass


def _template_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "1211_master.pptx")


DEFAULT_TEMPLATE = _template_path()


def _pct(v: float) -> str:
    return f"{v}"


def _num(v) -> str:
    """把数字写成 pptx 里用的紧凑字符串：0.8519 / 0.615 / 0.3577。"""
    return f"{float(v):.4f}".rstrip("0").rstrip(".")


def _set_text(shape, text: str) -> bool:
    """保留段落/首个 run 的格式，替换整段文本（多行用 \n）。"""
    try:
        tf = shape.text_frame
    except Exception:
        return False
    paras = list(tf.paragraphs)
    if not paras:
        return False
    p0 = paras[0]
    runs = list(p0.runs)
    if runs:
        runs[0].text = text
        for r in runs[1:]:
            r._r.getparent().remove(r._r)
    else:
        p0.text = text
    for p in paras[1:]:
        p._p.getparent().remove(p._p)
    return True


def _find(slide, needle: str):
    for sh in slide.shapes:
        try:
            if sh.has_text_frame and needle in sh.text_frame.text:
                return sh
        except Exception:
            continue
    return None


def _set_by_needle(slide, needle: str, text: str) -> bool:
    sh = _find(slide, needle)
    if sh is None:
        return False
    return _set_text(sh, text)


def _replace_in_shape(slide, needle: str, old: str, new: str) -> bool:
    sh = _find(slide, needle)
    if sh is None:
        return False
    t = sh.text_frame.text
    if old not in t:
        # 允许整个替换成 new（若 shape 全是 old）
        if t.strip() == old.strip():
            return _set_text(sh, new)
        return False
    return _set_text(sh, t.replace(old, new))


def _table(slide):
    for sh in slide.shapes:
        if getattr(sh, "has_table", False):
            return sh.table
    return None


def _biggest_picture(slide):
    best = None
    best_area = 0
    for sh in slide.shapes:
        if sh.shape_type == 13:  # PICTURE
            area = int(sh.width or 0) * int(sh.height or 0)
            if area > best_area:
                best_area = area
                best = sh
    return best


def _replace_picture(slide, old_shape, new_png: str) -> bool:
    if old_shape is None or not os.path.exists(new_png):
        return False
    left, top, width, height = old_shape.left, old_shape.top, old_shape.width, old_shape.height
    el = old_shape._element
    el.getparent().remove(el)
    slide.shapes.add_picture(new_png, left, top, width, height)
    return True


def _size_text(kw: float, kwh: float) -> str:
    mw = kw / 1000.0
    mwh = kwh / 1000.0
    return f"{mw:g}MW/{mwh:g}MWh"


def fill_proposal(template: str | None, out_path: str, data: dict) -> str:
    """用 data 填母版 → out_path。返回 out_path。"""
    try:
        from pptx import Presentation
    except Exception as exc:  # pragma: no cover
        raise PptxWriteError("缺少 python-pptx") from exc

    tpl = template or DEFAULT_TEMPLATE
    if not os.path.exists(tpl):
        raise PptxWriteError(f"母版不存在: {tpl}")

    prs = Presentation(tpl)
    slides = list(prs.slides)
    if len(slides) < 29:
        raise PptxWriteError(f"母版页数异常（{len(slides)} 页，预期 29 页）")

    size_txt = _size_text(data["kw"], data["kwh"])
    prices = data["prices"]

    # ---------- p1 封面 ----------
    s = slides[0]
    if data.get("project_name"):
        _set_by_needle(s, "储能系统方案", _size_text(data["kw"], data["kwh"]) + "储能系统方案")
        # 项目名（含「工业园」那行）
        for sh in s.shapes:
            if sh.has_text_frame and ("工业园" in sh.text_frame.text or "园区" in sh.text_frame.text):
                _set_text(sh, data["project_name"])
                break

    # ---------- p4 电价 ----------
    s = slides[3]
    _set_by_needle(s, "高峰电价", "高峰电价\n储能放电收益最佳时段")
    for sh in s.shapes:
        if not sh.has_text_frame:
            continue
        t = sh.text_frame.text
        if "元 / kWh" in t and "0.8519" in t.replace("\n", " "):
            _set_text(sh, f"{_num(prices['peak'])}\n元 / kWh")
        elif "平时段电价" in t:
            _set_text(sh, f"平时段电价\n{_num(prices['flat'])}\n储能灵活调度时段")
        elif "低谷段电价" in t:
            _set_text(sh, f"低谷段电价\n{_num(prices['valley'])}\n储能充电成本最佳时段")
        elif "尖谷价差收益" in t:
            _set_text(sh, f"尖谷价差收益\n{_num(prices['sharp'] - prices['valley'])}元/kWh")
        elif "峰谷价差收益" in t:
            _set_text(sh, f"峰谷价差收益\n{_num(prices['peak'] - prices['valley'])}元/kWh")
    if data.get("price_description"):
        _set_by_needle(s, "项目位于", data["price_description"])
    tb = _table(s)
    if tb is not None and len(tb.rows) >= 5 and len(tb.columns) >= 4:
        rows = data.get("price_rows") or []
        if not rows:
            rows = [
                ("高峰时段", prices["peak"], None, None),
                ("平时时段", prices["flat"], None, None),
                ("低谷时段", prices["valley"], None, None),
                ("尖峰时段", prices["sharp"], None, None),
            ]
        for i, r in enumerate(rows[:4], start=1):
            name, price, period, hours = (list(r) + [None, None, None])[:4]
            tb.cell(i, 1).text = _num(price)
            tb.cell(i, 2).text = period if period is not None else "—"
            tb.cell(i, 3).text = str(hours) if hours is not None else "—"

    # ---------- p5 价差收益（随模型价格联动） ----------
    s = slides[4]
    if data.get("spread_normal"):
        _replace_in_shape(s, "价差收益空间可观", "0.7311", data["spread_normal"])
        _replace_in_shape(s, "价差收益空间可观", "0.9108", data.get("spread_summer", "0.9108"))

    # ---------- p6 分析段落 ----------
    if data.get("bill_analysis"):
        _set_by_needle(slides[5], "分析：根据该户号", data["bill_analysis"])

    # ---------- p7–p12 负荷曲线（每页 2 个月，共 6 页） ----------
    images = data.get("curve_images") or []
    meter_no = str(data.get("meter_no") or "").strip()
    for k, page in enumerate(range(6, 12)):
        s = slides[page]
        if k < len(images):
            _replace_picture(s, _biggest_picture(s), images[k])
        if data.get("max_demand_kw") is not None:
            _replace_in_shape(s, "备注：容量线", "1948", f"{data['max_demand_kw']:.0f}")
        if meter_no:
            _replace_in_shape(s, "表号", "010152081371", meter_no)

    # ---------- p13 容量测算 ----------
    s = slides[12]
    if data.get("account_no"):
        for sh in s.shapes:
            if sh.has_text_frame and sh.text_frame.text.strip().isdigit() and len(sh.text_frame.text.strip()) >= 8:
                _set_text(sh, str(data["account_no"]))
                break
    for needle, key in (("厂区变压器", "capacity_notes"), ("该表号第一个峰时段", "load_analysis"),
                        ("初步配置", "prelim"), ("最终测算结论", "conclusion")):
        if data.get(key):
            _set_by_needle(s, needle, data[key])

    # ---------- p15 设备清单 ----------
    s = slides[14]
    tb = _table(s)
    if tb is not None and len(tb.rows) >= 2 and len(tb.columns) >= 5:
        tb.cell(1, 3).text = str(int(data["units"]))
    if data.get("equipment_intro"):
        _set_by_needle(s, "本项目共配置", data["equipment_intro"])

    # ---------- p18 运行策略 ----------
    s = slides[17]
    try:
        cyc = str(data["model_name"]).replace("充放", "")
        _replace_in_shape(s, "储能系统每天进行", "2.5", cyc)
    except Exception:
        pass
    lines = data.get("strategy_lines")
    if lines:
        _apply_strategy_lines(s, lines)
    if data.get("strategy_note"):
        _set_by_needle(s, "由于第三轮充电", data["strategy_note"])

    # ---------- p20 投资收益 ----------
    s = slides[19]
    cand = data["candidate"]
    total = float(cand["total10y"])
    yr1 = float(cand.get("year1", 0.0))
    yearly = list(cand.get("yearly") or [])
    cum = list(cand.get("cumulative") or [])
    if data.get("total_text") is None:
        _replace_in_shape(s, "10年总收益预估", "", "")  # no-op guard
    _set_if_contains(s, "万元", f"{total / 10000:.2f}万元", exclude="年均")
    _set_if_contains(s, "万元/年", f"{total / 10 / 10000:.2f}万元/年")
    for sh in s.shapes:
        if sh.has_text_frame and "配置系统规模" in sh.text_frame.text:
            continue
        if sh.has_text_frame and "MW/" in sh.text_frame.text and "方案" not in sh.text_frame.text:
            _set_text(sh, size_txt)
            break
    fade = data.get("fade") or []
    tb = _table(s)
    if tb is not None and len(tb.rows) >= 12 and len(tb.columns) >= 6:
        for i in range(1, 11):
            f = float(fade[i - 1]) if i - 1 < len(fade) else 0.0
            y = float(yearly[i - 1]) if i - 1 < len(yearly) else 0.0
            c = float(cum[i - 1]) if i - 1 < len(cum) else 0.0
            ds = float(cand.get("demand_saving", 0.0))
            arb = y - ds
            if i == 1 and yr1:
                arb = yr1 * f
            tb.cell(i, 1).text = _fmt_f(fade[i - 1] if i - 1 < len(fade) else 0.0)
            tb.cell(i, 2).text = f"{arb:.0f}"
            tb.cell(i, 3).text = f"{ds:.0f}"
            tb.cell(i, 4).text = f"{y:.0f}"
            tb.cell(i, 5).text = f"{c:.0f}"
        tb.cell(11, 2).text = f"{total:.0f}"
        tb.cell(12, 2).text = f"{total / 10:.0f}"
    if data.get("invest_note"):
        _set_by_needle(s, "注：1、", data["invest_note"])

    # ---------- 追加 6 张动态页（财务 / 敏感性 / 数据校核 / 商务 / 接入校核 / 假设） ----------
    if data.get("finance") or data.get("sensitivity"):
        from .extra_slides import append_extra_slides
        append_extra_slides(prs, data, insert_at=20)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    prs.save(out_path)
    return out_path


_STRATEGY_PREFIXES = (
    "在第一个谷段", "在第一个峰", "在第二个平段",
    "在第二个峰", "在第三个平段", "在第三个峰段",
)


def _apply_strategy_lines(slide, lines: list[str]) -> int:
    """把 p18 的 6 条固定策略要点按模型规则重写（多出的行清空）。"""
    shapes = []
    for sh in slide.shapes:
        try:
            if sh.has_text_frame and sh.text_frame.text.strip().startswith(_STRATEGY_PREFIXES):
                shapes.append(sh)
        except Exception:
            continue
    shapes.sort(key=lambda sh: (sh.top or 0, sh.left or 0))
    for i, sh in enumerate(shapes[:len(_STRATEGY_PREFIXES)]):
        _set_text(sh, lines[i] if i < len(lines) else "")
    return len(shapes)


def _fmt_f(v) -> str:
    s = f"{float(v):.4f}".rstrip("0").rstrip(".")
    return s or "0"


def _set_if_contains(slide, needle: str, new_text: str, exclude: str = "") -> bool:
    """把包含 needle 的（且不含 exclude 的）文本 shape 整体替换成 new_text。"""
    for sh in slide.shapes:
        try:
            if not sh.has_text_frame:
                continue
            t = sh.text_frame.text
            if needle in t and (not exclude or exclude not in t):
                _set_text(sh, new_text)
                return True
        except Exception:
            continue
    return False
