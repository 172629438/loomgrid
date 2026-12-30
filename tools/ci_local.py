# -*- coding: utf-8 -*-
"""本地一键门禁（v3.2.14）—— 交 PR / 改动前跑这一条。

    python tools/ci_local.py

依次跑：
  1. 7 套 verify 脚本（invariants / algorithms_math / alg_parity / algos_package /
     properties / accuracy / tariff_ledger）
  2. doc_numbers --check（README/站点的数字与实算一致）
  3. ruff check 8 个包（algorithms/core/services/api/plotting/lgui/pro/pro_max）
  4. mypy（algorithms/core/services/api 四包）
  5. pytest（tests 下 test_*.py 全量；Windows 本地，offscreen）

CI 的 algorithms job 另跑 3 个无 Qt verify（3.10/3.12 矩阵）+ wheel 构建；这一条是本地全量门。
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STEPS = [
    ("verify_invariants", [sys.executable, os.path.join("tests", "verify_invariants.py")]),
    ("verify_algorithms_math", [sys.executable, os.path.join("tests", "verify_algorithms_math.py")]),
    ("verify_alg_parity", [sys.executable, os.path.join("tests", "verify_alg_parity.py")]),
    ("verify_algos_package", [sys.executable, os.path.join("tests", "verify_algos_package.py")]),
    ("verify_properties", [sys.executable, os.path.join("tests", "verify_properties.py")]),
    ("verify_accuracy", [sys.executable, os.path.join("tests", "verify_accuracy.py")]),
    ("verify_tariff_ledger", [sys.executable, os.path.join("tests", "verify_tariff_ledger.py")]),
    # T-04（v0.6.1）：把 CI unit job 的同一道命令并进本地门（旧：只跑 7/121 个 verify）
    ("run_all_tests --core", [sys.executable, os.path.join("tools", "run_all_tests.py"), "--core"]),
    ("doc_numbers --check", [sys.executable, os.path.join("tools", "doc_numbers.py"), "--check"]),
    ("ruff", [sys.executable, "-m", "ruff", "check",
              "algorithms", "core", "services", "api",
              "plotting", "lgui", "pro", "pro_max"]),
    ("mypy", [sys.executable, "-m", "mypy"]),
    ("pytest", [sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"]),
]


def main():
    # 子进程和本进程都强制 UTF-8：中文 Windows 控制台默认 GBK，
    # verify_invariants / doc_numbers 会打印 −、Դ 等字符，否则直接编码崩溃。
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    child_env = os.environ.copy()
    child_env.setdefault("PYTHONIOENCODING", "utf-8")
    child_env.setdefault("PYTHONUTF8", "1")
    child_env.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    child_env.setdefault("QT_QPA_PLATFORM", "offscreen")

    bad = []
    t_all = time.time()
    for name, cmd in STEPS:
        t0 = time.time()
        try:
            p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                               encoding="utf-8", errors="replace",
                               env=child_env, timeout=420)
        except subprocess.TimeoutExpired:
            # 一步超时不再抛栈终止整个门禁（后续步骤照跑，汇总里记 FAIL；v0.6.1 T-05）
            bad.append(name)
            print(f"[TIMEOUT] {name:<24} {time.time() - t0:5.1f}s   >420s")
            continue
        sec = time.time() - t0
        status = "PASS" if p.returncode == 0 else "FAIL"
        if p.returncode != 0:
            bad.append(name)
            tail = (p.stdout or p.stderr or "").strip().splitlines()[-3:]
            print(f"[{status}] {name:<24} {sec:5.1f}s   {(' | '.join(tail))[:200]}")
        else:
            print(f"[{status}] {name:<24} {sec:5.1f}s")
    print(f"\n{len(STEPS) - len(bad)}/{len(STEPS)} passed  ({time.time() - t_all:.0f}s)")
    if bad:
        print("FAILED:", ", ".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
