# -*- coding: utf-8 -*-
"""Parity deep audit · 符号清点：前身程序（Fusion / Ultra）顶层符号 vs 重构体（pro / pro_max）。

产出 notes/refactor/parity-deep-audit-symbols.md。
用法：python tools/parity_symbols.py
"""
from __future__ import annotations

import ast
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = {
    "fusion": os.path.join(ROOT, "apps", "负荷曲线批量生成工具 Pro 融合版 (v2.3).py"),
    "ultra": os.path.join(ROOT, "apps", "负荷曲线批量生成Ultra.py"),
}
NEW_PKG = {"fusion": "pro", "ultra": "pro_max"}

OUT = os.path.join(ROOT, "notes", "refactor", "parity-deep-audit-symbols.md")


def topsyms(path):
    src = io.open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    funcs, classes = [], []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            funcs.append((node.name, node.lineno))
        elif isinstance(node, ast.ClassDef):
            methods = [n.name for n in node.body if isinstance(n, ast.FunctionDef)]
            classes.append((node.name, node.lineno, len(methods)))
    return funcs, classes


def new_names(pkgdir):
    names = set()
    files = []
    for dirpath, _d, fs in os.walk(pkgdir):
        if "__pycache__" in dirpath:
            continue
        for f in fs:
            if f.endswith(".py"):
                p = os.path.join(dirpath, f)
                files.append(p)
                try:
                    t = ast.parse(io.open(p, encoding="utf-8").read())
                except Exception:
                    continue
                for node in ast.walk(t):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        names.add(node.name)
    return names, files


def shared_names():
    names = set()
    for sub in ("algorithms", "services", "core", "plotting", "lgui"):
        n, _ = new_names(os.path.join(ROOT, sub))
        names |= n
    return names


def main():
    out = ["# Parity deep audit · symbol inventory (2026-12-26)", ""]
    shared = shared_names()
    for key, old in OLD.items():
        funcs, classes = topsyms(old)
        pkg = os.path.join(ROOT, NEW_PKG[key])
        names, files = new_names(pkg)
        names = names | shared
        out.append("## %s: %s" % (key, os.path.basename(old)))
        out.append("- old top-level funcs: %d; classes: %d; new pkg py files: %d; new symbols(+shared): %d"
                   % (len(funcs), len(classes), len(files), len(names)))
        miss_f = [(n, ln) for n, ln in funcs if n not in names]
        out.append("- top-level funcs not present by name anywhere: %d / %d" % (len(miss_f), len(funcs)))
        out.append("")
        out.append("### unmatched top-level functions (name-based, incl. shared packages)")
        out.append("")
        for n, ln in miss_f:
            out.append("- `%s` (L%d)" % (n, ln))
        out.append("")
        out.append("### old top-level classes (all)")
        out.append("")
        for n, ln, m in classes:
            hit = "yes" if n in names else "no"
            out.append("- %s (L%d, %d methods) → new has name: %s" % (n, ln, m, hit))
        out.append("")
    io.open(OUT, "w", encoding="utf-8").write("\n".join(out))
    print("wrote", OUT)
    for ln in out:
        if ln.startswith("## ") or ln.startswith("- old") or ln.startswith("- top-level"):
            print(ln)


if __name__ == "__main__":
    main()
