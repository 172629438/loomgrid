# -*- coding: utf-8 -*-
"""Apple 式毛玻璃材质（2026-12-30）：玻璃 token + 浮层/菜单/弹层接线回归。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(app: str, *parts: str) -> str:
    return (ROOT / app / 'qml').joinpath(*parts).read_text(encoding='utf-8')


def _kit(name: str) -> str:
    return (ROOT / 'qml_kit' / name).read_text(encoding='utf-8')


def _alpha(qml_color: str) -> float:
    h = qml_color.lstrip('#')
    assert len(h) == 8, qml_color
    return int(h[:2], 16) / 255.0


def test_glass_tokens_complete_for_every_palette_and_tone():
    from lgui.theme import PALETTE_NAMES, theme_map

    keys = ('glassTop', 'glassBottom', 'glassPaneTop', 'glassPaneBottom',
            'glassBorder', 'glassHighlight', 'glassShadow', 'glassScrim',
            'glassBlur')
    for key in PALETTE_NAMES:
        for tone in ('deep', 'light'):
            t = theme_map(tone, False, key)
            for k in keys:
                assert k in t, (key, tone, k)
            assert 0.9 <= _alpha(t['glassTop']) < 1.0, (key, tone, t['glassTop'])
            assert 0.9 <= _alpha(t['glassBottom']) < 1.0, (key, tone, t['glassBottom'])
            assert _alpha(t['glassBottom']) >= _alpha(t['glassTop'])
            assert len(t['glassPaneTop'].lstrip('#')) == 6
            assert len(t['glassPaneBottom'].lstrip('#')) == 6
            assert 0 < t['glassBlur'] <= 1.0


def test_glass_layers_wired_in_qml():
    menu = _kit('LgMenu.qml')
    assert 'theme.glassPaneTop' in menu and 'theme.glassPaneBottom' in menu
    assert 'theme.glassBorder' in menu and 'theme.glassHighlight' in menu
    combo = _kit('LgCombo.qml')
    assert 'theme.glassPaneTop' in combo and 'theme.glassBorder' in combo

    wd = _read('pro_max', 'WorkbenchDialogs.qml')
    assert 'import QtQuick.Effects' in wd
    assert 'property Item backdropSource: null' in wd
    assert 'component GlassBackground: Item' in wd
    assert 'ShaderEffectSource' in wd and 'MultiEffect' in wd
    assert 'blurEnabled: true' in wd and 'blurMax: 64' in wd
    assert 'theme.glassTop' in wd and 'theme.glassBottom' in wd
    assert 'backdropShot.scheduleUpdate()' in wd
    assert 'Overlay.modal: Rectangle { color: theme.glassScrim }' in wd

    rd = _read('pro_max', 'RunDialogs.qml')
    assert 'import QtQuick.Effects' in rd
    assert 'property Item backdropSource: null' in rd
    assert 'ShaderEffectSource' in rd and 'MultiEffect' in rd
    assert 'blurEnabled: true' in rd and 'theme.glassTop' in rd

    main = _read('pro_max', 'Main.qml')
    assert 'id: workspaceRoot' in main
    assert 'backdropSource: workspaceRoot' in main
    assert main.count('backdropSource: workspaceRoot') == 2

    toast = _read('pro_max', 'motion', 'Toast.qml')
    assert 'root.tk.glassPaneTop || root.tk.surfaceRaised' in toast
    assert 'root.tk.glassHighlight || root.tk.edgeLight || root.tk.transparent' in toast
    popups = _read('pro_max', 'PreviewPopups.qml')
    assert 'theme.glassPaneTop' in popups and 'theme.glassHighlight' in popups
    preview = _read('pro_max', 'PreviewDialog.qml')
    assert 'theme.glassPaneTop' in preview and 'theme.glassPaneBottom' in preview
