# -*- coding: utf-8 -*-
"""QML 无障碍 / 键盘盘点：可交互控件数、Accessible.name、focusPolicy、Keys/Shortcut。

用法：
    python tools/qml_a11y_scan.py            # 汇总 + 快捷键清单
    python tools/qml_a11y_scan.py --json     # 机器可读
"""
from __future__ import annotations

import argparse
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRS = ["qml_kit", os.path.join("pro", "qml"), os.path.join("pro_max", "qml")]
CONTROLS = (
    "LgButton", "LgTextField", "LgCheck", "LgRadio", "LgCombo", "LgSlider", "LgSpin", "LgMenuItem",
    "Button", "TextField", "TextArea", "CheckBox", "RadioButton", "ComboBox", "Slider", "SpinBox",
    "ToolButton", "MenuItem", "TabButton", "Switch",
)
CTRL_RE = re.compile(r"^\s*(" + "|".join(CONTROLS) + r")\s*\{")
SEQ_RE = re.compile(r"sequence:\s*\"([^\"]+)\"")


def scan_file(path: str) -> dict:
    lines = open(path, encoding="utf-8").read().splitlines()
    controls = sum(1 for ln in lines if CTRL_RE.match(ln))
    a11y = sum(1 for ln in lines if "Accessible.name:" in ln)
    focus = sum(1 for ln in lines if "focusPolicy:" in ln)
    keys = sum(1 for ln in lines if "Keys.on" in ln)
    shortcuts = []
    for i, ln in enumerate(lines, 1):
        m = SEQ_RE.search(ln)
        if m and "Shortcut" not in ln:
            shortcuts.append({"line": i, "sequence": m.group(1)})
    return {"controls": controls, "accessible": a11y, "focus_policy": focus,
            "keys_handlers": keys, "shortcuts": shortcuts}


def scan(root: str = ROOT) -> list[dict]:
    rows = []
    for d in DIRS:
        base = os.path.join(root, d)
        if not os.path.isdir(base):
            continue
        for dp, dn, fn in os.walk(base):
            dn[:] = [x for x in dn if x != "__pycache__"]
            for f in fn:
                if not f.endswith(".qml"):
                    continue
                p = os.path.join(dp, f)
                r = scan_file(p)
                r["file"] = os.path.relpath(p, root).replace(os.sep, "/")
                rows.append(r)
    rows.sort(key=lambda r: (-r["controls"], r["file"]))
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    rows = scan()
    total = {k: sum(r[k] for r in rows) for k in ("controls", "accessible", "focus_policy", "keys_handlers")}
    total["shortcuts"] = sum(len(r["shortcuts"]) for r in rows)
    if args.json:
        print(json.dumps({"total": total, "rows": rows}, ensure_ascii=False, indent=1))
        return 0
    print("QML 交互控件 %d 个 | Accessible.name %d 处 | focusPolicy %d 处 | Keys 处理 %d 处 | Shortcut %d 条" % (
        total["controls"], total["accessible"], total["focus_policy"], total["keys_handlers"], total["shortcuts"]))
    print("--- 快捷键清单")
    for r in rows:
        for s in r["shortcuts"]:
            print("  %-22s %s:%d" % (s["sequence"], r["file"], s["line"]))
    print("--- 控件最多的 12 个文件（控件/无障碍名/focusPolicy）")
    for r in rows[:12]:
        print("  %3d  a11y=%-3d focus=%-2d %s" % (r["controls"], r["accessible"], r["focus_policy"], r["file"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())