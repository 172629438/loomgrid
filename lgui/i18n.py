# -*- coding: utf-8 -*-
"""界面翻译加载（Pro / Pro Max 共用）。

`translations/loomgrid_<lang>.qm` 由 `tools/i18n_build.py` 从 qsTr 化后的 QML 生成；
没有对应 .qm 时自动退回 qsTr 源文（中文），不影响启动。

v3.2.31fix（F-I18N-01）：locale 回退链 —— 完整 locale（en_GB）→ 语言别名（en→en_US、
zh→zh_CN）→ 同语言前缀的已装 .qm → zh_CN；不再只认完整 locale 名。
"""
from __future__ import annotations

import os


def translations_dir() -> str:
    """仓库根下的 translations/（冻结包时相对 exe 目录）。"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "translations")


def _candidate_qms(lang: str) -> list[str]:
    """按优先级给候选 .qm 的绝对路径：完整 locale → 别名 → 同语言前缀 → zh_CN。"""
    try:
        names = [f for f in os.listdir(translations_dir())
                 if f.startswith("loomgrid_") and f.endswith(".qm")]
    except OSError:
        names = []
    out: list[str] = []

    def _add(tag: str) -> None:
        fname = f"loomgrid_{tag}.qm"
        if fname in names and fname not in out:
            out.append(fname)

    text = str(lang or "")
    _add(text)
    base = text.replace("-", "_").split("_")[0].lower()
    if base:
        _add({"en": "en_US", "zh": "zh_CN"}.get(base, base))
        _add(base)
        for f in sorted(names):
            tail = f[len("loomgrid_"):-len(".qm")].lower()
            if tail == base or tail.startswith(base + "_"):
                if f not in out:
                    out.append(f)
    _add("zh_CN")
    return [os.path.join(translations_dir(), f) for f in out]


def install_translator(app, lang: str | None = None) -> bool:
    """按系统语言（或指定 lang）给 app 装 QTranslator；装上了返回 True。"""
    try:
        from PySide6.QtCore import QLocale, QTranslator

        if lang is None:
            lang = QLocale.system().name()
        for qm in _candidate_qms(lang):
            if not os.path.isfile(qm):
                continue
            tr = QTranslator(app)
            if tr.load(qm):
                app.installTranslator(tr)
                return True
        return False
    except Exception:  # 翻译失败不阻断启动
        return False
