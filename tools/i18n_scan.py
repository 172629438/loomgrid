# -*- coding: utf-8 -*-
"""i18n 基础扫描：统计 QML 中文字面量，以及其中被 qsTr(...) 包住的比例。

用法：
    python tools/i18n_scan.py              # 汇总（按未翻译条数排序）
    python tools/i18n_scan.py --top 30     # 只看前 30 个文件
    python tools/i18n_scan.py --json       # 机器可读

口径：
  · 只看字符串字面量（"..." / '...'），注释里的中文不算；
  · 字面量含 CJK 统一表意文字（\u4e00-\u9fff）才算「待翻译」；
  · 紧邻前面是 qsTr( 的算「已包」；允许 qsTr( "x" ) 里的空白。
"""
from __future__ import annotations

import argparse
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRS = ["qml_kit", os.path.join("pro", "qml"), os.path.join("pro_max", "qml")]
CJK = re.compile(r"[\u4e00-\u9fff]")
QS_TR = re.compile(r"qsTr\s*\(\s*$")


def _strings(text: str):
    """极简 QML 词法：跳过 // 与 /* */ 注释，产出 (start, end, content)。"""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j + 1
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif c in ("\"", "'"):
            q = c
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == q:
                    break
                j += 1
            out.append((i, j + 1, text[i + 1:j]))
            i = j + 1
        else:
            i += 1
    return out


def scan_file(path: str) -> dict:
    text = open(path, encoding="utf-8").read()
    total = 0
    wrapped = 0
    for s, _e, content in _strings(text):
        if not CJK.search(content):
            continue
        total += 1
        if QS_TR.search(text[max(0, s - 12):s]):
            wrapped += 1
    return {"total": total, "wrapped": wrapped, "missing": total - wrapped}


def scan(root: str = ROOT) -> list[dict]:
    rows = []
    for d in DIRS:
        base = os.path.join(root, d)
        if not os.path.isdir(base):
            continue
        for dp, dn, fn in os.walk(base):
            dn[:] = [x for x in dn if x not in ("__pycache__",)]
            for f in fn:
                if not f.endswith(".qml"):
                    continue
                p = os.path.join(dp, f)
                r = scan_file(p)
                r["file"] = os.path.relpath(p, root).replace(os.sep, "/")
                rows.append(r)
    rows.sort(key=lambda r: (-r["missing"], r["file"]))
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--top", type=int, default=15)
    args = ap.parse_args(argv)
    rows = scan()
    total = sum(r["total"] for r in rows)
    wrapped = sum(r["wrapped"] for r in rows)
    if args.json:
        print(json.dumps({"files": len(rows), "total": total, "wrapped": wrapped, "rows": rows},
                         ensure_ascii=False, indent=1))
        return 0
    print("QML 中文字面量: %d 条 / 已包 qsTr: %d 条 (%.1f%%) / 文件 %d 个" % (
        total, wrapped, (100.0 * wrapped / total if total else 0.0), len(rows)))
    print("未包 qsTr 最多的文件:")
    for r in rows[:args.top]:
        print("  %4d/%-4d %s" % (r["missing"], r["total"], r["file"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())