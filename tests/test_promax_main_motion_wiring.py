# -*- coding: utf-8 -*-
"""B8-08 主窗动效接线（2026-12-26）。

v0.7 动效 2.0 后只保留 Motion / Effects（WindowAnimator + ToastManager）。
这里做文本级回归：Motion 根 + Effects 叠层必须留在 Main.qml，且动效开关、
入场缩放与 Toast 都经过 Effects，不能再出现旧粒子转场。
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


def test_main_qml_animator_drives_content_opacity_and_scale():
    text = _text()
    assert "fx.animator.surfaceOpacity" in text
    assert "fx.animator.surfaceScale" in text
    assert "fx.animator.enterWindow()" in text


def test_main_qml_motion_settings_are_wired():
    text = _text()
    assert "enabled: app.settings.enable_particles !== false" in text
    assert "skipIntro: app.settings.skip_animation === true" in text
    assert "allowParticles" not in text
    assert "particleLimit" not in text


def test_main_qml_toast_goes_through_effects():
    text = _text()
    assert "fx.toast(" in text
    # 旧的 toastPopup 队列已交给 ToastManager，不应再留一个自建的
    assert "toastPopup" not in text
