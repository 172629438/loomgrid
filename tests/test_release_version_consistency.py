# -*- coding: utf-8 -*-
"""发版版本号一致性（v0.4 Beta 起）：__version__ ↔ app.py 的 version 串 ↔ CHANGELOG ↔ README。

__version__ 是 '0.4.0-beta' 写成；app.py 给 bridge 的显示串是 '0.4 Beta' —— 两套写法由本测试钉住：
从 __version__ 推出显示串（major.minor + ' Beta'），必须与 app.py 字面一致。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _display_from_version(version: str) -> str:
    # '0.4.0-beta' -> '0.4 Beta'
    major, minor, *_ = version.split(".")
    suffix = "Beta" if version.endswith("-beta") else ""
    return f"{major}.{minor} {suffix}".strip()


def test_init_versions_match_display_strings():
    from pro import __version__ as pro_v
    from pro_max import __version__ as pmax_v

    assert pro_v == pmax_v, "Pro 与 Pro Max 版本应同步"
    disp = _display_from_version(pro_v)
    assert disp.endswith("Beta"), "Beta 期版本号必须带 Beta 后缀（2026-12-26 规则）"

    pro_app = (ROOT / "pro" / "app.py").read_text(encoding="utf-8")
    pmax_app = (ROOT / "pro_max" / "app.py").read_text(encoding="utf-8")
    assert f"version='{disp}'" in pro_app
    assert f"version='{disp}'" in pmax_app

    # CHANGELOG 顶部条目必须写这个版本
    ch = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")[:3000]
    assert f"v{disp}" in ch

    # README 头部版本行不能落后（读取前 40 行）
    readme = "\n".join((ROOT / "README.md").read_text(encoding="utf-8").splitlines()[:40])
    assert f"v{disp}" in readme
