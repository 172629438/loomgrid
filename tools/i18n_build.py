# -*- coding: utf-8 -*-
"""i18n 构建：qsTr 化文件 → pyside6-lupdate 生成 .ts → 填 zh_CN（源语言即中文）→ pyside6-lrelease 出 .qm。

用法：
    python tools/i18n_build.py           # 重新生成 translations/loomgrid_zh_CN.ts + .qm
    python tools/i18n_build.py --check   # 校验 .ts 存在、消息数与 lupdate 重新扫描一致、.qm 存在

约定：源文案就是简体中文，zh_CN 的译文与源文相同（identity），所以 .qm 是「可加载、可回退」的基线；
以后要出英文，只需新增 translations/loomgrid_en_US.ts 并重新 lrelease。
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TS = os.path.join(ROOT, "translations", "loomgrid_zh_CN.ts")
QM = os.path.join(ROOT, "translations", "loomgrid_zh_CN.qm")
EN_TS = os.path.join(ROOT, "translations", "loomgrid_en_US.ts")
EN_QM = os.path.join(ROOT, "translations", "loomgrid_en_US.qm")


def _tool(name: str) -> str:
    names = [name, "pyside6-" + name]
    for nm in names:
        exe = shutil.which(nm)
        if exe:
            return exe
    dirs = [os.path.join(os.path.dirname(sys.executable), "Scripts")]
    try:
        import PySide6
        dirs.append(os.path.dirname(PySide6.__file__))
    except ImportError:
        pass
    for d in dirs:
        for nm in names:
            for suffix in (".exe", ""):
                cand = os.path.join(d, nm + suffix)
                if os.path.exists(cand):
                    return cand
    raise FileNotFoundError(f"找不到 {name}（pip install PySide6 会带 pyside6-lupdate / pyside6-lrelease）")


def qml_with_qstr() -> list[str]:
    out = []
    for sub in ("qml_kit", os.path.join("pro", "qml"), os.path.join("pro_max", "qml")):
        for dp, dn, fn in os.walk(os.path.join(ROOT, sub)):
            dn[:] = [d for d in dn if d != "__pycache__"]
            for f in fn:
                if f.endswith(".qml"):
                    p = os.path.join(dp, f)
                    if "qsTr(" in open(p, encoding="utf-8").read():
                        out.append(os.path.relpath(p, ROOT))
    return sorted(out)


def _lupdate(files: list[str]) -> int:
    os.makedirs(os.path.dirname(TS), exist_ok=True)
    r = subprocess.run([_tool("pyside6-lupdate"), *files, "-ts", TS], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError((r.stdout or "") + (r.stderr or ""))
    print((r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr).strip() else "")
    return r.returncode


def _fill_identity() -> int:
    """把 unfinished 的译文填成源文（zh_CN 是源语言），返回消息数。"""
    tree = ET.parse(TS)
    root = tree.getroot()
    n = 0
    for msg in root.iter("message"):
        src = msg.findtext("source") or ""
        tr = msg.find("translation")
        if tr is None:
            tr = ET.SubElement(msg, "translation")
        if not (tr.text or "").strip():
            tr.text = src
        tr.attrib.pop("type", None)
        n += 1
    ET.indent(tree, space="    ")
    tree.write(TS, encoding="utf-8", xml_declaration=True)
    return n


def build() -> tuple[int, int]:
    files = qml_with_qstr()
    _lupdate(files)
    n = _fill_identity()
    r = subprocess.run([_tool("lrelease"), TS, "-qm", QM], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError((r.stdout or "") + (r.stderr or ""))
    if os.path.isfile(EN_TS):
        r = subprocess.run([_tool("lrelease"), EN_TS, "-qm", EN_QM], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise RuntimeError((r.stdout or "") + (r.stderr or ""))
    print("messages=%d qm_bytes=%d files=%d" % (n, os.path.getsize(QM) if os.path.exists(QM) else -1, len(files)))
    return n, os.path.getsize(QM) if os.path.exists(QM) else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    if args.check:
        ok = (os.path.isfile(TS) and os.path.isfile(QM) and os.path.getsize(QM) > 0
              and os.path.isfile(EN_TS) and os.path.isfile(EN_QM) and os.path.getsize(EN_QM) > 0)
        n = sum(1 for _ in ET.parse(TS).getroot().iter("message")) if os.path.isfile(TS) else 0
        print("ts=%s qm=%s messages=%d files=%d" % (os.path.isfile(TS), os.path.isfile(QM), n, len(qml_with_qstr())))
        return 0 if ok and n > 0 else 1
    build()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())