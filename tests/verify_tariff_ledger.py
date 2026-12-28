# -*- coding: utf-8 -*-
"""电价政策台账（services/tariff_ledger.py）验证（v3.2.12）。

覆盖：33 条台账、usable 标记、按年月 lookup、缺失省份/月份、stale 判断。
跑法：python tests/verify_tariff_ledger.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.stdout.reconfigure(encoding="utf-8")

from services.tariff_ledger import ledger, ledger_rows, lookup, stale  # noqa: E402

PASS = FAIL = 0
FAILS = []


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[PASS] {name}  {detail}")
    else:
        FAIL += 1
        FAILS.append(name)
        print(f"[FAIL] {name}  {detail}")


rows = ledger_rows()
check("ledger_rows() == 33 个价区", len(rows) == 33, str(len(rows)))
check("每行有 source 文本", all(isinstance(r.get("source"), str) and r["source"].strip() for r in rows))
check("每行有 checked 日期", all(isinstance(r.get("checked"), str) and len(r["checked"]) >= 8 for r in rows))

zj = ledger("浙江省")
check("ledger('浙江省') 存在且 usable", bool(zj) and zj["usable"] is True, str(zj and zj.get("usable")))
check("浙江省 months 含 7 月", 7 in (zj.get("months") or []))

hit = lookup("浙江省", 2026, 7)
check("lookup('浙江省',2026,7) has_periods", bool(hit) and hit["has_periods"] is True,
      str(hit and len(hit["periods"])))
check("lookup 带 source/checked", bool(hit) and bool(hit["source"]) and bool(hit["checked"]))

gz = lookup("贵州", 2026, 7)
check("贵州已按 481 号原文补全 → has_periods True", bool(gz) and gz["has_periods"] is True,
      str(gz and len(gz.get("periods") or [])))

check("未知省份 lookup → None", lookup("火星省", 2026, 1) is None)
check("ledger('火星省') → None", ledger("火星省") is None)

check("stale: 2026-12-15 对 checked 2026-11-04 → False",
      stale("浙江省", today="2026-12-15", max_age_days=365) is False)
check("stale: 2028-01-01 → True", stale("浙江省", today="2028-01-01", max_age_days=365) is True)

print("=" * 70)
print(f"结果：PASS {PASS}   FAIL {FAIL}")
if FAILS:
    print("失败：", ", ".join(FAILS))
sys.exit(1 if FAIL else 0)
