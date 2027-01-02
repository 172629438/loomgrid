# -*- coding: utf-8 -*-
"""电价数据体检（D-06）：两套库的新鲜度、覆盖月份、省份差异。

用法:
    python tools/tariff_audit.py          # 打印报告
    python tools/tariff_audit.py --check  # 有硬过期/缺失月份 → exit 1
"""
from __future__ import annotations
import os
import sys
import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


_ALIAS = {
    "冀北": "河北", "河北南网": "河北",
    "内蒙古（蒙东）": "蒙东", "内蒙古（蒙西）": "蒙西",
    "内蒙古(蒙东)": "蒙东", "内蒙古(蒙西)": "蒙西",
}


def _norm(name: str) -> str:
    s = str(name).strip()
    for suf in ("省", "市", "自治区"):
        if s.endswith(suf):
            s = s[: -len(suf)]
    return _ALIAS.get(s, s)


def audit():
    from services.tou import PROVINCE_TOU
    from pro_max.analysis import tariff
    out = {"issues": []}
    today = datetime.date.today()
    # services/tou.py
    checked = sorted({v.get("checked", "") for v in PROVINCE_TOU.values() if v.get("checked")})
    out["tou_zones"] = len(PROVINCE_TOU)
    out["tou_checked"] = checked
    partial = []
    for name, v in PROVINCE_TOU.items():
        months = sorted(int(k) for k in (v.get("months") or {}))
        if len(months) < 12:
            partial.append((name, sorted(set(range(1, 13)) - set(months))))
    out["tou_partial"] = partial
    if partial:
        out["issues"].append(f"services/tou.py 有 {len(partial)} 个价区非全年可用: " + ", ".join(n for n, _ in partial))
    if checked:
        try:
            age = (today - datetime.date.fromisoformat(checked[-1][:10])).days
            out["tou_age_days"] = age
            if age > 90:
                out["issues"].append(f"services/tou.py 核验日期 {checked[-1]} 已 {age} 天（>90 天）")
        except ValueError:
            pass
    # pro_max tariff_data
    stale, hard, msg = tariff.check_tariff_db_freshness()
    out["pm_updated"] = tariff.TARIFF_DB_LAST_UPDATED
    out["pm_stale"] = stale
    out["pm_hard_stale"] = hard
    out["pm_check"] = msg.replace("\n", " ")
    if hard:
        out["issues"].append("pro_max 电价库处于硬过期（>180 天）")
    pm_provs = set(tariff.PROVINCE_TARIFF_DB)
    tou_norm = {_norm(k) for k in PROVINCE_TOU}
    out["pm_only"] = sorted(p for p in pm_provs if _norm(p) not in tou_norm)
    out["tou_only"] = sorted(k for k in PROVINCE_TOU if _norm(k) not in {_norm(p) for p in pm_provs})
    return out


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    out = audit()
    print("== 电价数据体检 ==")
    print(f"services/tou.py: {out['tou_zones']} 价区, checked={out['tou_checked']}, age={out.get('tou_age_days')} 天")
    if out["tou_partial"]:
        print("  非全年价区:", "; ".join(f"{n}(缺{m})" for n, m in out["tou_partial"]))
    print(f"pro_max tariff_data: last_updated={out['pm_updated']} hard_stale={out['pm_hard_stale']}")
    if out["pm_check"]:
        print("  ", out["pm_check"])
    print("pro_max 独有省名:", out["pm_only"])
    print("tou 独有省名:", out["tou_only"])
    if out["issues"]:
        print("ISSUES:")
        for i in out["issues"]:
            print("  -", i)
    else:
        print("无问题")
    return 1 if ("--check" in argv and out["issues"]) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
