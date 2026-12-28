# -*- coding: utf-8 -*-
"""测试覆盖率审计（coverage.py 版，v0.6.1）。

旧版是「函数名有没有在 tests/ 里出现过」的字面审计（间接调用全误判、也不看行覆盖）。
现在改用 coverage.py 的真执行数据，统计八个包的语句覆盖率，并列出覆盖最低的文件：
    algorithms / core / services / api / plotting / pro / pro_max / lgui

用法：
    python tools/coverage_audit.py                 # 跑 coverage run -m pytest，再汇总
    python tools/coverage_audit.py --report-only   # 复用已有 .coverage（CI 里 pytest 已经带 coverage 跑过）
    python tools/coverage_audit.py --check 60      # 总覆盖率低于 60% 时退出 1
    python tools/coverage_audit.py --top 20        # 列出覆盖最低的 20 个文件（默认 15）

退出码：0 正常；1 --check 未达标；2 没装 coverage 或没有 .coverage 数据。
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKGS = ("algorithms", "core", "services", "api", "plotting", "pro", "pro_max", "lgui")


def _run(args):
    return subprocess.run([sys.executable, "-m", "coverage"] + args, cwd=ROOT).returncode


def run_coverage():
    rc = _run([
        "run", "--source=" + ",".join(PKGS), "-m", "pytest", "tests", "-q",
        "-p", "no:cacheprovider",
    ])
    return rc


def load_data():
    out = os.path.join(tempfile.gettempdir(), "loomgrid_coverage.json")
    rc = _run(["json", "-o", out, "-q"])
    if rc != 0 or not os.path.exists(out):
        return None
    with open(out, encoding="utf-8") as f:
        return json.load(f)


def summarize(data):
    files = data.get("files", {})
    totals = data.get("totals", {})
    print("== 覆盖审计（coverage.py）==")
    print(f"总计：{totals.get('percent_covered', 0):.1f}%  "
          f"（语句 {totals.get('num_statements', 0)}，缺失 {totals.get('missing_lines', 0)}）")
    print()
    for pkg in PKGS:
        st = miss = 0
        for path, info in files.items():
            if path.replace("\\", "/").startswith(pkg + "/"):
                st += info["summary"].get("num_statements", 0)
                miss += info["summary"].get("missing_lines", 0)
        pct = (st - miss) / st * 100 if st else 0.0
        print(f"  {pkg:<12} {pct:6.1f}%   语句 {st:<7} 缺失 {miss}")
    return files, totals


def main():
    ap = argparse.ArgumentParser(description="coverage.py 覆盖率审计")
    ap.add_argument("--report-only", action="store_true", help="不重跑 pytest，直接读 .coverage")
    ap.add_argument("--check", type=float, default=None, help="总覆盖率门槛（%%），低于它退出 1")
    ap.add_argument("--top", type=int, default=15, help="列出覆盖最低的 N 个文件")
    args = ap.parse_args()

    try:
        import coverage  # noqa: F401
    except ImportError:
        print("没装 coverage：pip install coverage", file=sys.stderr)
        return 2

    if not args.report_only:
        rc = run_coverage()
        if rc != 0:
            print(f"coverage run -m pytest 失败（rc={rc}）", file=sys.stderr)
            return rc or 1

    data = load_data()
    if data is None:
        print("没有 .coverage 数据：先跑一次不带 --report-only 的本脚本", file=sys.stderr)
        return 2

    files, totals = summarize(data)
    low = sorted(files.items(),
                 key=lambda kv: kv[1]["summary"].get("percent_covered", 100.0))
    print()
    print(f"== 覆盖最低的 {args.top} 个文件 ==")
    for path, info in low[: args.top]:
        print(f"  {info['summary'].get('percent_covered', 0):5.1f}%  {path}")

    if args.check is not None:
        pct = float(totals.get("percent_covered", 0.0))
        if pct < args.check:
            print(f"\nFAIL：总覆盖率 {pct:.1f}% < 门槛 {args.check:.1f}%", file=sys.stderr)
            return 1
        print(f"\nOK：总覆盖率 {pct:.1f}% ≥ 门槛 {args.check:.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
