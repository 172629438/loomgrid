# -*- coding: utf-8 -*-
"""负荷数据 xlsx 识别。

优先级：
  1) 明细表：表头里有「时间」+「有功功率/功率(kW)」的「15分钟负荷明细」类 sheet；
  2) 通用长表：任意一张表里，某一列是可解析的日期时间、另一列是数值（表头含 功率/负荷/kW 优先）；
  3) 通用宽表：首列为日期，其余列为 00:00 / 00:15 … 时刻（一行一天）→ 展开成等间隔序列。

返回 (times: list[datetime], power: list[float], meta: dict)。
times 是区间终点（与明细表口径一致：00:15 代表 00:00–00:15 这个区间）。
"""
from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta

__all__ = ["parse_load_xlsx", "LoadXlsxError"]


class LoadXlsxError(ValueError):
    """负荷 xlsx 里找不到可识别的负荷明细表。"""


def _as_dt(v):
    if isinstance(v, datetime):
        return v
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day)
    if hasattr(v, "to_pydatetime"):
        return v.to_pydatetime()
    s = str(v).strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S",
                "%Y/%m/%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S.%f"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(s)
    except Exception:
        return None


def _looks_dt(v) -> bool:
    if isinstance(v, (datetime, date)):
        return True
    if isinstance(v, str):
        s = v.strip()
        if re.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}", s):
            return _as_dt(s) is not None
    return False


def _as_float(v):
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


def _as_minutes(v):
    """时刻表头 → 当日分钟数（datetime.time / '00:15' / 0.0104166 之类的 Excel 小数）。"""
    if isinstance(v, time):
        return v.hour * 60 + v.minute
    if isinstance(v, str):
        m = re.match(r"^\s*(\d{1,2})[:：](\d{2})(?::\d{2})?\s*$", v)
        if m:
            h, mi = int(m.group(1)), int(m.group(2))
            if 0 <= h < 24 and 0 <= mi < 60:
                return h * 60 + mi
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v < 1:
        return int(round(float(v) * 1440)) % 1440
    return None


def _header_columns(row) -> tuple[int, int] | None:
    """在一行表头里找 时间列 与 有功功率列 的下标。"""
    ti = pi = None
    for i, c in enumerate(row):
        s = str(c or "")
        if ti is None and ("时间" in s or "时刻" in s):
            ti = i
        if pi is None and ("有功功率" in s or ("功率" in s and "kW" in s.replace(" ", ""))):
            pi = i
    if ti is not None and pi is not None and ti != pi:
        return ti, pi
    return None


def _detail_scan(rows):
    """明细表：前 30 行里找「时间 + 有功功率」表头，其后取数据。"""
    for hi in range(min(len(rows), 30)):
        row = rows[hi]
        if not row:
            continue
        cols = _header_columns(row)
        if cols is None:
            continue
        ti, pi = cols
        times: list[datetime] = []
        power: list[float] = []
        for r in rows[hi + 1:]:
            if not r or ti >= len(r) or pi >= len(r):
                continue
            dt = _as_dt(r[ti])
            if dt is None:
                continue
            pf = _as_float(r[pi])
            if pf is None:
                continue
            times.append(dt)
            power.append(pf)
        if len(times) >= 2:
            return times, power, hi
    return None


def _long_scan(rows):
    """通用长表：某列日期时间 + 某列数值（表头含 功率/负荷/kW 优先）。"""
    for ri in range(min(len(rows), 60)):
        row = rows[ri]
        if not row:
            continue
        dts = [i for i, v in enumerate(row) if _looks_dt(v)]
        nums = [i for i, v in enumerate(row) if _as_float(v) is not None]
        if not dts or not nums:
            continue
        ti = dts[0]
        head = rows[ri - 1] if ri > 0 and rows[ri - 1] else ()
        pi = None
        for i in nums:
            h = str(head[i]) if i < len(head) else ""
            if "功率" in h or "负荷" in h or "kW" in h.replace(" ", ""):
                pi = i
                break
        if pi is None:
            rest = [i for i in nums if i != ti]
            if not rest:
                continue
            pi = rest[0]
        times: list[datetime] = []
        power: list[float] = []
        for r in rows[ri:]:
            if not r or ti >= len(r) or pi >= len(r):
                continue
            dt = _as_dt(r[ti])
            pf = _as_float(r[pi])
            if dt is None or pf is None:
                continue
            times.append(dt)
            power.append(pf)
        if len(times) >= 8:
            return times, power, ri
    return None


def _wide_scan(rows):
    """通用宽表：表头是时刻（>= 8 个），首列（或表头含 日期）是日期，一行一天。"""
    for hi in range(min(len(rows), 15)):
        row = rows[hi]
        if not row:
            continue
        tcols = {}
        for i, v in enumerate(row):
            m = _as_minutes(v)
            if m is not None:
                tcols[i] = m
        if len(tcols) < 8:
            continue
        first_t = min(tcols)
        di = None
        for i in range(first_t):
            if any(k in str(row[i] or "") for k in ("日期", "时间", "date", "Date")):
                di = i
                break
        if di is None:
            di = max(0, first_t - 1)
        mins = sorted(tcols.values())
        gaps = [b - a for a, b in zip(mins, mins[1:]) if b > a]
        step = min(gaps) if gaps else 15
        step = step if 0 < step <= 240 else 15
        pairs: list[tuple[datetime, float]] = []
        for r in rows[hi + 1:]:
            if not r or di >= len(r):
                continue
            d = _as_dt(r[di])
            if d is None:
                continue
            day = d.date()
            for ci, mi in tcols.items():
                if ci >= len(r):
                    continue
                pf = _as_float(r[ci])
                if pf is None:
                    continue
                start = datetime.combine(day, time(mi // 60, mi % 60))
                pairs.append((start + timedelta(minutes=step), pf))
        if len(pairs) >= 8:
            pairs.sort(key=lambda x: x[0])
            return [p[0] for p in pairs], [p[1] for p in pairs], hi
    return None


def _meter_no(sheet: str, path: str) -> str:
    mm = re.search(r"(\d{10,})", sheet) or re.search(r"(\d{10,})", str(path))
    return mm.group(1) if mm else ""


def parse_load_xlsx(path: str) -> tuple[list[datetime], list[float], dict]:
    """读负荷 xlsx → (times, power, meta)。"""
    try:
        import openpyxl
    except Exception as exc:  # pragma: no cover
        raise LoadXlsxError("缺少 openpyxl，无法读取负荷 xlsx") from exc

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        names = list(wb.sheetnames)
        preferred = [sn for sn in names
                     if "负荷明细" in sn or "15分钟" in sn or "15min" in sn.lower()]
        order = preferred + [sn for sn in names if sn not in preferred]

        for fmt, scan in (("detail", _detail_scan), ("long", _long_scan), ("wide", _wide_scan)):
            for sn in order:
                rows = list(wb[sn].iter_rows(values_only=True))
                res = scan(rows)
                if res is None:
                    continue
                times, power, hi = res
                meta = {"sheet": sn, "header_row": hi, "format": fmt}
                meter = _meter_no(sn, path)
                if meter:
                    meta["meter_no"] = meter
                return times, power, meta

        raise LoadXlsxError(
            "负荷 xlsx 里找不到可识别的负荷明细表（需要「时间+有功功率」明细、日期时间+负荷数值长表，或 日期 × 时刻 宽表）"
        )
    finally:
        wb.close()


def month_of(dt: datetime, interval_min: int = 15) -> str:
    """区间终点 → 区间起点所在月（2026-10-01 00:00 → 2026-09）。"""
    return (dt - timedelta(minutes=interval_min)).strftime("%Y-%m")
