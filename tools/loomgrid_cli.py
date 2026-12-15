# -*- coding: utf-8 -*-
"""LoomGrid 命令行（v3.2.12）。

    python tools/loomgrid_cli.py demo [case.json]     # 写一份 96 点示例 case
    python tools/loomgrid_cli.py run  <case.json>     # 跑 case → 摘要（JSON）
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "algorithms"))

from casefile import make_demo_case, save_case, load_case, run_case  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(prog="loomgrid", description="LoomGrid CLI（中国工商业储能测算）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_demo = sub.add_parser("demo", help="写一份 96 点示例 case（JSON）")
    p_demo.add_argument("path", nargs="?", default="case_demo.json")

    p_run = sub.add_parser("run", help="跑 case.json → 摘要")
    p_run.add_argument("path")

    a = ap.parse_args(argv)
    if a.cmd == "demo":
        c = make_demo_case()
        save_case(a.path, c)
        print(f"written {a.path}（{len(c['load_kw'])} 点）")
        return 0
    if a.cmd == "run":
        out = run_case(load_case(a.path))
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out.get("feasible") else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
