# -*- coding: utf-8 -*-
"""补测：pro_max/plot/ultra_plot.py 的 DesignTokens 主题/QSS 生成（2026-12-31 补回缺失的 _theme_lock/get_font_metrics）。"""
from __future__ import annotations

import os


def test_design_tokens_theme_and_generate_qss():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    import pro_max.plot.ultra_plot as up

    up.set_global_theme("dark")
    try:
        assert up.get_global_theme() == "dark"
        assert up.DesignTokens.current_tokens() is up.DesignTokens.DARK
        qss = up.DesignTokens.generate_qss(app)
        assert len(qss) > 8000 and "QMainWindow" in qss and "QPushButton" in qss
        assert "/* ── 主操作按钮 ── */" in qss and "#start_btn" in qss
        assert "QTreeWidget" in qss and "QScrollArea" in qss
        assert "\n        /* ── 主操作按钮 ── */" in qss   # 三段拼接边界无多余行
        assert up.DesignTokens.generate_qss(app) is qss  # 同主题+同 app → 缓存命中

        up.set_global_theme("light")
        assert up.DesignTokens.current_tokens() is up.DesignTokens.LIGHT
        light = up.DesignTokens.generate_qss(app)
        assert light != qss and len(light) > 8000
    finally:
        up.set_global_theme("light")


def test_design_tokens_qss_helpers_join_to_full_qss():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    import pro_max.plot.ultra_plot as up

    D = up.DesignTokens
    tok = D.current_tokens()
    bsize = up.base_size(app)
    joined = D._qss_base(tok, bsize) + D._qss_widgets(tok, bsize) + D._qss_components(tok, bsize)
    assert joined == D.generate_qss(app)
    assert up.base_size(app) >= 24 and "font-size" in joined
