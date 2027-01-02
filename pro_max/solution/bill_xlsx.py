# -*- coding: utf-8 -*-
"""电费汇总 xlsx 回落解析（「月度电费汇总」表）→ BillProfile。

当用户没有电费单 PDF、只有电费汇总 xlsx 时使用。口径与 PDF 版一致：
  - 逐张账单明细（「四、明细：按账单期逐张列示」）→ BillRecord；
  - 月需量 = 月内各张「计费需量」之和（与 PDF 版「计费最大需量值」求和一致）；
  - 月电量/月电费 = 各张之和；
  - 没有明细区时退化为月度合计行；
  - 月工商业电费/居民电费取「二、电费构成」的月度行。
"""
from __future__ import annotations

import re
from collections import OrderedDict

from .contracts import BillMonth, BillProfile, BillRecord

__all__ = ["parse_bill_xlsx", "BillXlsxError"]


class BillXlsxError(ValueError):
    """电费汇总 xlsx 无法解析时抛出。"""


def _s(v) -> str:
    return "" if v is None else str(v).strip()


def _f(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "")
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _month_key(s: str) -> str:
    """'2025年10月' / '2025-10' → '2025-10'。"""
    m = re.match(r"^\s*(\d{4})\s*[年\-/.]\s*(\d{1,2})\s*月?\s*$", s)
    if not m:
        return ""
    return f"{m.group(1)}-{int(m.group(2)):02d}"


def _split_province(address: str) -> tuple[str, str]:
    m = re.match(r"^(.{2,4}?)省(.*?市)?", address or "")
    if not m:
        return "", ""
    return (m.group(1) or "").strip(), (m.group(2) or "").strip().rstrip("市")


def _find_prefix(rows, prefix: str, start: int = 0):
    for i in range(start, len(rows)):
        if rows[i] and _s(rows[i][0]).startswith(prefix):
            return i
    return None







def parse_bill_xlsx(path: str) -> BillProfile:
    """电费汇总 xlsx → BillProfile（35 张账单 → 12 个月，与 PDF 版同口径）。"""
    try:
        import openpyxl
    except Exception as exc:  # pragma: no cover
        raise BillXlsxError("缺少 openpyxl，无法读取电费汇总 xlsx") from exc

    wb = openpyxl.load_workbook(path, data_only=True)
    try:
        names = list(wb.sheetnames)
        pick = next((n for n in names if "月度" in n or "汇总" in n), names[0])
        ws = wb[pick]
        rows = [[ws.cell(r, c).value for c in range(1, ws.max_column + 1)]
                for r in range(1, ws.max_row + 1)]
    finally:
        wb.close()

    # 1) 表头：找月份列（>=3 个 "YYYY年M月" 或 "YYYY-MM"）
    header_idx = -1
    month_cols: dict[int, str] = {}
    for i, row in enumerate(rows[:30]):
        mc = {}
        for c, v in enumerate(row):
            key = _month_key(_s(v))
            if key:
                mc[c] = key
        if len(mc) >= 3:
            header_idx = i
            month_cols = mc
            break
    if header_idx < 0:
        raise BillXlsxError("电费汇总 xlsx 里找不到月份表头（如「2025年10月」）")

    def month_vals(row_i):
        return {month_cols[c]: (_f(rows[row_i][c]) if c < len(rows[row_i]) else None)
                for c in month_cols}

    # 2) 元信息：标题行
    title = " ".join(_s(r[0]) for r in rows[:header_idx] if r)
    acct = ""
    name = ""
    if "电费账单汇总" in title:
        name = title.split("电费账单汇总")[0].strip(" \u3000")
    m = re.search(r"户号\s*(\d{6,})", title)
    if m:
        acct = m.group(1)
    category = voltage = market = provider = address = ""
    line2 = next((_s(r[0]) for r in rows[:header_idx] if "户号" in _s(r[0])), "")
    parts = [p.strip() for p in re.split(r"[|｜]", line2) if p.strip()]
    if len(parts) >= 2:
        seg = parts[1].replace("／", "/").split("/")
        category = seg[0].strip()
        if len(seg) > 1:
            voltage = seg[1].strip()
    if len(parts) >= 3:
        market = parts[2]
    if len(parts) >= 4:
        provider = parts[3]
    if len(parts) >= 5:
        address = parts[4]
    if not name and category == "":
        # 标题行可能写的是「户名  XXX」
        mm = re.search(r"户名[:：\s]*(\S+)", title)
        if mm:
            name = mm.group(1)

    # 3) 逐张明细
    records: list[BillRecord] = []
    dh = None
    for i in range(header_idx + 1, len(rows)):
        if rows[i] and _s(rows[i][0]) == "序号" and any("账单期起" in _s(c) for c in rows[i]):
            dh = i
            break
    if dh is not None:
        hrow = rows[dh]
        cmap: dict[str, int] = {}
        for c, v in enumerate(hrow):
            t = _s(v)
            if "账单期起" in t:
                cmap["start"] = c
            elif "账单期止" in t:
                cmap["end"] = c
            elif t == "合计电量":
                cmap["kwh"] = c
            elif t == "电费合计":
                cmap["amount"] = c
            elif t == "平均电价":
                cmap["avg"] = c
            elif t.startswith("计费需量") or t.startswith("计费最大需量"):
                cmap["demand"] = c
        for i in range(dh + 1, len(rows)):
            row = rows[i]
            if not row or _f(row[0]) is None:
                continue
            if "start" not in cmap or "end" not in cmap:
                continue
            st = _s(row[cmap["start"]])[:10]
            en = _s(row[cmap["end"]])[:10]
            if not st or not en:
                continue
            rec = BillRecord(period=f"{st} ~ {en}", start=st, end=en)
            if "kwh" in cmap:
                rec.kwh = _f(row[cmap["kwh"]]) or 0.0
            if "amount" in cmap:
                rec.amount = _f(row[cmap["amount"]]) or 0.0
            if "avg" in cmap:
                rec.avg_price = _f(row[cmap["avg"]]) or 0.0
            if "demand" in cmap:
                rec.demand_kw = _f(row[cmap["demand"]]) or 0.0
            records.append(rec)

    # 4) 月度汇总（先由明细聚合；无明细则用月度行）
    months: "OrderedDict[str, BillMonth]" = OrderedDict()
    if records:
        for rec in records:
            key = rec.start[:7]
            mo = months.get(key)
            if mo is None:
                mo = BillMonth(month=key)
                months[key] = mo
            mo.kwh += rec.kwh
            mo.amount += rec.amount
            mo.demand_kw += rec.demand_kw
    else:
        r_kwh = _find_prefix(rows, "合计电量", header_idx + 1)
        r_amt = _find_prefix(rows, "电费合计", header_idx + 1)
        r_dem = _find_prefix(rows, "计费最大需量", header_idx + 1)
        if r_kwh is None or r_amt is None:
            raise BillXlsxError("电费汇总 xlsx 里找不到「合计电量 / 电费合计」月度行")
        kv = month_vals(r_kwh)
        av = month_vals(r_amt)
        dv = month_vals(r_dem) if r_dem is not None else {}
        for key in sorted(month_cols.values()):
            mo = BillMonth(month=key, kwh=kv.get(key) or 0.0, amount=av.get(key) or 0.0,
                           demand_kw=dv.get(key) or 0.0)
            months[key] = mo

    for mo in months.values():
        mo.avg_price = (mo.amount / mo.kwh) if mo.kwh else 0.0

    # 5) 月工商业电费 / 居民电费（「二、电费构成」）
    rb = _find_prefix(rows, "工商业电费", header_idx + 1)
    rr = _find_prefix(rows, "居民电费", header_idx + 1)
    biz = month_vals(rb) if rb is not None else {}
    res = month_vals(rr) if rr is not None else {}
    for mo in months.values():
        mo.biz_amount = biz.get(mo.month) or 0.0
        mo.res_amount = res.get(mo.month) or 0.0

    if not months:
        raise BillXlsxError("电费汇总 xlsx 里找不到任何月度电量数据")

    bill_count = len(records)
    if bill_count == 0:
        rc = _find_prefix(rows, "账单张数", header_idx + 1)
        if rc is not None:
            bill_count = int(sum(v for v in month_vals(rc).values() if v))

    province, city = _split_province(address)
    mlist = list(months.values())
    prof = BillProfile(
        source=str(path), account_no=acct, account_name=name, category=category,
        voltage=voltage, provider=provider, address=address, market_attr=market,
        province=province, city=city, bill_count=bill_count, months=mlist,
        annual_kwh=sum(x.kwh for x in mlist),
        annual_amount=sum(x.amount for x in mlist),
        max_demand_kw=max((x.demand_kw for x in mlist), default=0.0),
        bills=records,
    )
    prof.avg_price = (prof.annual_amount / prof.annual_kwh) if prof.annual_kwh else 0.0
    return prof
