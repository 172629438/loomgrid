# -*- coding: utf-8 -*-
"""B8-08 主窗动效接线（2026-12-26）。

之前 pro_max/qml/motion/ 的 16 件一直在，但 Main.qml 没 import 也没有实例化 ——
WindowAnimator / ToastManager / MappingProgressTransition / BlueprintTransition / TourOverlay
全都没挂上主窗。这里做文本级回归：Motion 根 + Effects 叠层要留在 Main.qml 里。
"""
from __future__ import annotations

from pathlib import Path

MAIN_QML = Path(__file__).resolve().parents[1] / "pro_max" / "qml" / "Main.qml"


def _text() -> str:
    return MAIN_QML.read_text(encoding="utf-8")


def test_main_qml_imports_motion_namespace():
    assert 'import "motion" as Fx' in _text()


def test_main_qml_instantiates_motion_root_and_effects():
    text = _text()
    assert "Fx.Motion {" in text
    assert "Fx.Effects {" in text
    # Effects 要挂到 Overlay.overlay 上（盖住整个窗口），并拿到 motion
    assert "parent: win.Overlay.overlay" in text
    assert "motion: motion" in text


def test_main_qml_animator_drives_content_opacity():
    text = _text()
    assert "fx.animator.surfaceOpacity" in text
    assert "fx.animator.enterWindow()" in text


def test_main_qml_toast_goes_through_effects():
    text = _text()
    assert "fx.toast(" in text
    # 旧的 toastPopup 队列已交给 ToastManager，不应再留一个自建的
    assert "toastPopup" not in text
