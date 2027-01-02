# -*- coding: utf-8 -*-
"""静默异常审计：AST 扫描「except: pass / ...」处理器并按模块汇总。

用法：
    python tools/audit_silent_except.py             # 汇总 + 明细
    python tools/audit_silent_except.py --json      # 机器可读 JSON
    python tools/audit_silent_except.py --check 110 # 总数 > 110 时退出 1（防回潮）

口径：处理器体只有 pass 或 ...（或仅 docstring）才算「静默」；
带日志 / 返回值 / continue / raise 的不算。
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOTS = ["pro_max", "pro", "services", "lgui", "core", "algorithms", "api"]


def _is_silent(handler: ast.ExceptHandler) -> bool:
    body = handler.body
    if len(body) == 1:
        node = body[0]
        if isinstance(node, ast.Pass):
            return True
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            if node.value.value is Ellipsis:
                return True
            if isinstance(node.value.value, str):
                return True
    return False


def scan(root: str = ROOT, roots: list[str] | None = None) -> list[dict]:
    out: list[dict] = []
    for r in (roots or ROOTS):
        for dp, dn, fn in os.walk(os.path.join(root, r)):
            dn[:] = [d for d in dn if d not in ("__pycache__", "node_modules")]
            for f in fn:
                if not f.endswith(".py"):
                    continue
                p = os.path.join(dp, f)
                try:
                    src = open(p, encoding="utf-8").read()
                    tree = ast.parse(src)
                except (OSError, SyntaxError):
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, ast.ExceptHandler) and _is_silent(node):
                        out.append({
                            "file": os.path.relpath(p, root).replace(os.sep, "/"),
                            "line": node.lineno,
                            "type": ast.unparse(node.type) if node.type is not None else "bare",
                        })
    return sorted(out, key=lambda d: (d["file"], d["line"]))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", type=int, default=None, help="总数超过该值时退出 1")
    args = ap.parse_args(argv)
    rows = scan()
    if args.json:
        print(json.dumps({"total": len(rows), "items": rows}, ensure_ascii=False, indent=1))
    else:
        c = Counter(r["file"] for r in rows)
        print("pass-only except 总数:", len(rows))
        for k, v in c.most_common(20):
            print("  %3d %s" % (v, k))
        print("明细:")
        for r in rows:
            print("  %s:%d (%s)" % (r["file"], r["line"], r["type"]))
    if args.check is not None and len(rows) > args.check:
        print("FAIL: pass-only except %d > 上限 %d" % (len(rows), args.check), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())