# -*- coding: utf-8 -*-
"""界面翻译加载（Pro / Pro Max 共用）。

`translations/loomgrid_<lang>.qm` 由 `tools/i18n_build.py` 从 qsTr 化后的 QML 生成；
没有对应 .qm 时自动退回 qsTr 源文（中文），不影响启动。
"""
from __future__ import annotations

import os


def translations_dir() -> str:
    """仓库根下的 translations/（冻结包时相对 exe 目录）。"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "translations")


def install_translator(app, lang: str | None = None) -> bool:
    """按系统语言（或指定 lang）给 app 装 QTranslator；装上了返回 True。"""
    try:
        from PySide6.QtCore import QLocale, QTranslator

        if lang is None:
            lang = QLocale.system().name()
        qm = os.path.join(translations_dir(), f"loomgrid_{lang}.qm")
        if not os.path.isfile(qm):
            qm = os.path.join(translations_dir(), "loomgrid_zh_CN.qm")
        if not os.path.isfile(qm):
            return False
        tr = QTranslator(app)
        if not tr.load(qm):
            return False
        app.installTranslator(tr)
        return True
    except Exception:  # 翻译失败不阻断启动
        return False