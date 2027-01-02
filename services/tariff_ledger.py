# -*- coding: utf-8 -*-
"""电价政策台账（v3.2.12）：把 PROVINCE_TOU 的 source / checked / note 变成可查询的台账。

`services/tou.py` 的 33 个价区每条记录自带：
  source  —— 政策文号 + 发文机关 + 日期
  checked —— 核验日期（版本标记）
  note    —— 备注 / 警示（哪些月缺、哪段不确定）
  months  —— 按月时段表

本模块把这些字段做成查询接口：
  ledger(province)              → 单省台账 {province, source, checked, note, months, usable}
  ledger_rows()                 → 全部价区的台账行（可导 CSV/JSON）
  lookup(province, year, month) → 按年月查：「这条时段出自哪份文、哪天核过」 + 时段是否可用
  stale(province, today, max_age_days) → checked 超过 max_age_days 天 → True（该核对了）

注意：台账只有「当前版」——每条 checked 是它的版本标记。按历史日期取旧版需另存历史
（ROADMAP: policy history ledger）。
"""
from __future__ import annotations

import datetime as _dt

try:
    from .tou import PROVINCE_TOU, periods_for
except ImportError:                     # 仓库根在 sys.path 时的用法（tests 的 sys.path.insert(0, ROOT)）
    from services.tou import PROVINCE_TOU, periods_for


def _as_date(s):
    try:
        return _dt.date.fromisoformat(str(s)[:10])
    except Exception:
        return None


def ledger(province: str):
    """单省台账；不存在返回 None。"""
    p = PROVINCE_TOU.get(province)
    if not p:
        return None
    months = sorted(int(k) for k in (p.get("months") or {}))
    return {
        "province": province,
        "source": p.get("source", ""),
        "checked": p.get("checked", ""),
        "note": p.get("note", ""),
        "months": months,
        "missing_months": [m for m in range(1, 13) if m not in months],
        # 全年 12 个月都有时段才算 usable（贵州已于 2026-12-28 按 481 号补全；西藏枯水期 6 个月不可直接用）
        "usable": len(months) == 12,
    }


def ledger_rows() -> list:
    """全部价区的台账行（按省名排序）。"""
    return [ledger(p) for p in sorted(PROVINCE_TOU)]


def lookup(province: str, year: int, month: int):
    """按省 + 年 + 月查。返回 {province, year, month, periods, source, checked} 或 None。"""
    lg = ledger(province)
    if lg is None:
        return None
    # v3.2.31fix: year 原来是装饰（periods_for 不带 as_of 永远返回现行政策）。
    per = periods_for(province, month, as_of=f"{int(year):04d}-{int(month):02d}-15")
    return {"province": province, "year": int(year), "month": int(month),
            "periods": per, "source": lg["source"], "checked": lg["checked"],
            "has_periods": bool(per)}


def stale(province: str, today=None, max_age_days: int = 365) -> bool:
    """checked 超过 max_age_days 天 → True（该核对了）。无 checked 也算 stale。"""
    p = PROVINCE_TOU.get(province)
    if not p:
        return True
    d = _as_date(p.get("checked", ""))
    if d is None:
        return True
    if today is None:
        today = _dt.date.today()
    elif isinstance(today, _dt.datetime):
        # datetime 是 date 的子类，必须先判断。
        today = today.date()
    elif isinstance(today, str):
        today = _as_date(today)

    if not isinstance(today, _dt.date):
        # 无法建立可靠的核验基准日，保守标记为待核验。
        return True

    return (today - d).days > max_age_days
