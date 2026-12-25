# -*- coding: utf-8 -*-
"""Parity deep audit · 文案清点：前身程序中文字面量 vs 重构体（pro / pro_max / 共享包）语料。

产出 notes/refactor/parity-deep-audit-strings.md。
用法：python tools/parity_strings.py
"""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = {
    "fusion": os.path.join(ROOT, "apps", "负荷曲线批量生成工具 Pro 融合版 (v2.3).py"),
    "ultra": os.path.join(ROOT, "apps", "负荷曲线批量生成Ultra.py"),
}
NEW_DIRS = {
    "fusion": ["pro", "qml"],
    "ultra": ["pro_max"],
}
SHARED = ["algorithms", "services", "core", "plotting", "lgui"]

CJK = re.compile(r"[\u4e00-\u9fff]")


def cjk_literals(path):
    s = io.open(path, encoding="utf-8", errors="ignore").read()
    out = set()
    for m in re.finditer(r"(['\"])(.*?)(?<!\\)\1", s):
        t = m.group(2)
        if len(t) >= 4 and CJK.search(t):
            out.add(t)
    return out


def corpus(dirs):
    chunks = []
    for d in dirs:
        if not os.path.isdir(os.path.join(ROOT, d)):
            continue
        for dp, _, fs in os.walk(os.path.join(ROOT, d)):
            if "__pycache__" in dp:
                continue
            for f in fs:
                if f.endswith((".py", ".qml", ".js")):
                    chunks.append(io.open(os.path.join(dp, f), encoding="utf-8", errors="ignore").read())
    return "\n".join(chunks)


def main():
    lines = ["# Parity deep audit · CJK string inventory (2026-12-26)", ""]
    for key, old in OLD.items():
        old_s = cjk_literals(old)
        text = corpus(NEW_DIRS[key] + SHARED)
        miss = sorted(t for t in old_s if t not in text)
        lines.append("## %s" % key)
        lines.append("- old CJK literals (len>=4): %d ; not found verbatim in new corpus: %d (%.0f%%)"
                     % (len(old_s), len(miss), 100.0 * len(miss) / max(1, len(old_s))))
        lines.append("")
        lines.append("### top missing samples (first 120)")
        for t in miss[:120]:
            lines.append("- %s" % t.replace("\n", " "))
        lines.append("")
    out = os.path.join(ROOT, "notes", "refactor", "parity-deep-audit-strings.md")
    io.open(out, "w", encoding="utf-8").write("\n".join(lines))
    print("wrote", out)
    for ln in lines[:20]:
        if ln.startswith("## ") or ln.startswith("- old CJK"):
            print(ln)


if __name__ == "__main__":
    main()
