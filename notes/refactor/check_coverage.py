# -*- coding: utf-8 -*-
"""校验逐行理解账本的 line-range 覆盖是否 100%。

用法：python notes/refactor/check_coverage.py notes/refactor/fusion-understanding.md
     （并行：两个文件都传也行）
判据：区间并集 == 1..N；重叠或空缺都会报出来，退出 1。
"""
import re
import sys

ROW = re.compile(r"^\|\s*(\d+)\s*[-–]\s*(\d+)\s*\|")


def check(path):
    text = open(path, encoding="utf-8").read()
    rows = []
    for line in text.splitlines():
        m = ROW.match(line)
        if m:
            rows.append((int(m.group(1)), int(m.group(2))))
    if not rows:
        print(f"FAIL {path}: 没有 range 行")
        return 1
    rows.sort()
    n = max(e for _, e in rows)
    covered = [0] * (n + 2)
    for s, e in rows:
        if s < 1 or e > n or s > e:
            print(f"FAIL {path}: 非法区间 {s}-{e}")
            return 1
        for i in range(s, e + 1):
            covered[i] += 1
    gaps = [i for i in range(1, n + 1) if covered[i] == 0]
    overlap = [i for i in range(1, n + 1) if covered[i] > 1]
    if gaps:
        # 压成区间
        rr = []
        st = pv = gaps[0]
        for g in gaps[1:]:
            if g == pv + 1:
                pv = g
            else:
                rr.append((st, pv)); st = g
            pv = g
        rr.append((st, pv))
        print(f"FAIL {path}: 未覆盖 {len(gaps)} 行: {rr[:20]}")
        return 1
    if overlap:
        print(f"FAIL {path}: 重叠 {len(overlap)} 行 (e.g. {overlap[:5]})")
        return 1
    print(f"COVERAGE 100% ({n}/{n})  {path}")
    return 0


if __name__ == "__main__":
    rc = 0
    for p in sys.argv[1:]:
        rc |= check(p)
    sys.exit(rc)
