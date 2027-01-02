# -*- coding: utf-8 -*-
"""电费单 PDF 解析（国网电费账单，文本层 + 书签目录）→ BillProfile。

口径：
  - 书签（get_toc）每条 = 一张账单；标题是账单周期 "YYYY-MM-DD ~ YYYY-MM-DD"；
  - 每张第 1 页取 户号/户名/用电类别/电压等级/供电单位/地址/市场化属性/本期电量/本期电费/
    平均电价/峰谷比例/工商业电费/居民电费/计费最大需量值；
  - 月需量 = 月内各张「计费最大需量值」之和（与账单口径一致：实测 2026-07 = 1948 kW）；
  - 按月（账单周期起始日所在月）汇总。

只依赖 PyMuPDF（fitz）。不依赖 Qt；在 pro_max.solution 里独立使用。
"""
from __future__ import annotations

from typing import Any

import re
from collections import OrderedDict

from .contracts import BillMonth, BillProfile, BillRecord

__all__ = ["parse_bill_pdf", "parse_period", "BillPdfError"]


class BillPdfError(ValueError):
    """电费单 PDF 无法解析时抛出（带页码/字段定位）。"""


def _flat(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def _num(s: str) -> float:
    return float(str(s).replace(",", "").replace(" ", ""))


def parse_period(title: str) -> tuple[str, str]:
    """'2025-10-01 ~ 2025-10-14' → ('2025-10-01', '2025-10-14')。"""
    m = re.search(r"(\d{4}-\d{2}-\d{2})\s*[~～至-]\s*(\d{4}-\d{2}-\d{2})", title)
    if not m:
        raise BillPdfError(f"无法解析账单周期: {title!r}")
    return m.group(1), m.group(2)


def _next_amount(raw_lines: list[str], label: str) -> float | None:
    """原始行里的金额：'工商业电费：' 后第一行是电量、第二行是金额（数字被空格拆开）。"""
    for k, line in enumerate(raw_lines):
        if line.strip() == label:
            for j in range(k + 1, min(k + 4, len(raw_lines))):
                v = raw_lines[j].replace(" ", "").strip()
                if re.fullmatch(r"\d+(?:\.\d+)?", v) and "." in v:
                    return float(v)
    return None


def _split_province(address: str) -> tuple[str, str]:
    m = re.match(r"^(.{2,4}?)省(.*?市)?", address or "")
    if not m:
        return "", ""
    province = (m.group(1) or "").strip()
    city = (m.group(2) or "").strip().rstrip("市")
    return province, city


def _main_meter(text: str) -> str:
    """账单详情页里找「大工业/两部制」表中正向有功（总）电量最大的那只 = 主表号。"""
    matches = list(re.finditer(r"电能表编号：(\d+)，电价：[^\n]*", text or ""))
    best, best_val = "", -1.0
    for idx, m in enumerate(matches):
        line = m.group(0)
        if "大工业" not in line and "两部制" not in line:
            continue
        seg = text[m.end(): matches[idx + 1].start() if idx + 1 < len(matches) else len(text)]
        k = seg.find("正向有功（总）")
        val = 0.0
        if k >= 0:
            nums = re.findall(r"-?\d+(?:\.\d+)?", seg[k:k + 500])
            if nums:
                val = max(abs(float(x)) for x in nums[:12])
        if val > best_val:
            best_val = val
            best = m.group(1)
    return best


def to_dict(obj):
    return obj.to_dict() if hasattr(obj, "to_dict") else obj


def parse_bill_pdf(path: str) -> BillProfile:
    """解析电费单 PDF → BillProfile（35 张账单 → 12 个月）。"""
    try:
        import fitz  # PyMuPDF
    except Exception as exc:  # pragma: no cover
        raise BillPdfError("缺少 PyMuPDF（fitz），无法解析电费单 PDF") from exc

    doc = fitz.open(path)
    try:
        toc = doc.get_toc() or []
        if not toc:
            raise BillPdfError("电费单 PDF 没有书签目录，无法识别账单分段")
        toc = [t for t in toc if t[2] >= 1]
        toc.sort(key=lambda t: t[2])

        bills: list[BillRecord] = []
        meta: dict[str, Any] = {}
        for i, (_lvl, title, pg) in enumerate(toc):
            start = pg - 1
            if start < 0 or start >= doc.page_count:
                continue
            text = doc[start].get_text() or ""
            flat = _flat(text)
            raw = [x.strip() for x in text.split("\n")]
            try:
                start_d, end_d = parse_period(str(title))
            except BillPdfError:
                continue

            rec = BillRecord(period=str(title), start=start_d, end=end_d)

            def grab(pattern: str, group: int = 1, default: str = "") -> str:
                mm = re.search(pattern, flat)
                return mm.group(group) if mm else default

            acct = grab(r"户号(\d+)")
            name = grab(r"户名(.+?)电压等级")
            cat = grab(r"用电类别(.+?)户名")
            cat = re.sub(r"\d{4}-\d{1,2}-\d{1,2}$", "", cat)
            volt = grab(r"电压等级(.+?)至")
            addr = grab(r"用电地址(.+?)市场化属性")
            prov = grab(r"供电服务单位(.+?)\d{4}-\d{1,2}-\d{1,2}")
            mkt = grab(r"市场化属性(.+?)账单打印日期")

            m = re.search(r"本期电量(\d+)千瓦时", flat)
            if m:
                rec.kwh = float(m.group(1))
            m = re.search(r"本期电费([\d.]+)元", flat)
            if m:
                rec.amount = _num(m.group(1))
            m = re.search(r"计费最大需量值为([\d.]+)千瓦", flat)
            if m:
                rec.demand_kw = _num(m.group(1))
            m = re.search(r"平均电价([\d.]+)元/千瓦时", flat)
            if m:
                rec.avg_price = _num(m.group(1))
            m = re.search(r"峰谷分时比例为((?:[\d.]+%、?)+)", flat)
            if m:
                rec.ratios = [float(x) for x in re.findall(r"[\d.]+", m.group(1))]
            biz = _next_amount(raw, "工商业电费：")
            res = _next_amount(raw, "居民电费：")
            rec.biz_amount = float(biz or 0.0)
            rec.res_amount = float(res or 0.0)
            if rec.avg_price == 0.0 and rec.kwh:
                rec.avg_price = rec.amount / rec.kwh if rec.kwh else 0.0

            if not meta:
                meta = {
                    "account_no": acct, "account_name": name, "category": cat,
                    "voltage": volt, "address": addr, "provider": prov,
                    "market_attr": mkt,
                }
            bills.append(rec)

        if not bills:
            raise BillPdfError("电费单 PDF 中未解析到任何账单（书签里没有可用的账单周期）")

        # 按月聚合
        months: "OrderedDict[str, BillMonth]" = OrderedDict()
        for b in bills:
            key = b.start[:7]
            mo = months.get(key)
            if mo is None:
                mo = BillMonth(month=key)
                months[key] = mo
            mo.kwh += b.kwh
            mo.amount += b.amount
            mo.biz_amount += b.biz_amount
            mo.res_amount += b.res_amount
            mo.demand_kw += b.demand_kw
        for mo in months.values():
            mo.avg_price = (mo.amount / mo.kwh) if mo.kwh else 0.0

        province, city = _split_province(meta.get("address", ""))
        meter_no = ""
        try:
            p0 = toc[0][2] - 1
            p1 = (toc[1][2] - 1) if len(toc) > 1 else doc.page_count
            meter_no = _main_meter("".join(doc[k].get_text() or "" for k in range(p0, p1)))
        except Exception:
            meter_no = ""
        prof = BillProfile(
            source=str(path), **meta, meter_no=meter_no, province=province, city=city,
            bill_count=len(bills), months=list(months.values()),
            annual_kwh=sum(m.kwh for m in months.values()),
            annual_amount=sum(m.amount for m in months.values()),
            max_demand_kw=max((m.demand_kw for m in months.values()), default=0.0),
            bills=bills,
        )
        prof.avg_price = (prof.annual_amount / prof.annual_kwh) if prof.annual_kwh else 0.0
        return prof
    finally:
        doc.close()
