# -*- coding: utf-8 -*-
"""打包产物闸门（v0.7 Pro / Pro Max）。

旧版只认 Fusion（apps/…FUSION_VERSION、dist/LoomGrid-Fusion-v…）；v0.7 起产物在
build_release/ui_exe/<key>/dist/<NAME>/<NAME>.exe，旧 Fusion 入口已不在主线上。
本脚本现在只负责定位产物并转发给 tools/exe_deep_test.py 的硬闸门：
存在 / 启动出窗 / 存活 / WM_CLOSE / 退出码 0，带 --with-e2e 时再要求冻结包 e2e 全过。

用法：
  python tests/verify_packaged_exe.py                 # 自动找已存在的产物
  python tests/verify_packaged_exe.py pro|pro_max|all [--with-e2e]

未找到任何产物时 SKIP 退出 0（源码阶段正常）；找到后任一检查失败退出 1。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from tools import exe_deep_test as probe  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="v0.7 Pro / Pro Max 打包产物闸门")
    ap.add_argument("target", nargs="?", default="all", choices=["pro", "pro_max", "all"])
    ap.add_argument("--with-e2e", action="store_true", help="同时要求冻结包 e2e 全过")
    args = ap.parse_args(argv)

    keys = list(probe.APPS) if args.target == "all" else [args.target]
    found = [k for k in keys if os.path.exists(probe.find_exe(k))]
    for k in keys:
        if k not in found:
            print(f"[SKIP] {k}: 未找到产物 {probe.find_exe(k)}")
    if not found:
        print("[SKIP] 未找到打包产物（先跑 tools/pack_ui_exe.py pro / pro_max）")
        return 0

    cmd = [sys.executable, os.path.join(REPO, "tools", "exe_deep_test.py"), *found]
    if args.with_e2e:
        cmd.append("--with-e2e")
    print("运行产物闸门: " + " ".join(cmd))
    return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main())
