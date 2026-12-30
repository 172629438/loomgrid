# -*- coding: utf-8 -*-
"""四套界面配色（2026-12-29）：theme_map 套件、bridge 持久化、菜单/设置接线。"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _pro_cfg(tmp_path):
    from services.config import Config

    class TmpConfig(Config):
        FILE = str(tmp_path / "column_mapping_config.json")
        BACKUP_DIR = str(tmp_path / "config_backups")

    return TmpConfig()


def test_theme_map_offers_four_palettes_and_defaults_obsidian():
    from lgui.theme import (
        PALETTE_LABELS, PALETTE_NAMES, PALETTES, normalize_palette, theme_map,
    )

    assert PALETTE_NAMES == ("obsidian", "jade", "copper", "steel")
    assert PALETTE_LABELS["obsidian"] == "曜石黄铜"

    base_chart = set(theme_map("deep")["chart"])
    base_series = len(theme_map("deep")["series"])
    for key in PALETTE_NAMES:
        assert key in PALETTE_LABELS
        assert set(PALETTES[key]) == {"light", "deep"}
        for tone in ("light", "deep"):
            t = theme_map(tone, False, key)
            assert t["palette"] == key
            assert t["paletteLabel"] == PALETTE_LABELS[key]
            assert t["name"] == tone
            assert set(t["chart"]) == base_chart
            assert len(t["series"]) == base_series
            assert set(t["series"]) <= set(t["chart"].values())

    # 四套强调色必须互不相同；默认与旧两参调用等价。
    for tone in ("light", "deep"):
        accents = {theme_map(tone, False, k)["accent"] for k in PALETTE_NAMES}
        assert len(accents) == 4
    assert theme_map("deep") == theme_map("deep", False, "obsidian")
    assert theme_map("light", False, "nope")["palette"] == "obsidian"
    assert normalize_palette("bad") == "obsidian"
    assert normalize_palette(" JADE ") == "jade"


def test_promax_settings_validates_palette():
    from pro_max.model.ui_logic import defaults, validated_settings

    assert defaults()["ui_palette"] == "obsidian"
    for key in ("obsidian", "jade", "copper", "steel"):
        assert validated_settings({"ui_palette": key})["ui_palette"] == key
    # 非法值回退默认，不让整份配置校验失败。
    assert validated_settings({"ui_palette": "weird"})["ui_palette"] == "obsidian"


def test_pro_bridge_palette_persists_and_preserves_system_theme(tmp_path):
    from pro.bridge.app import AppBridge

    cfg = _pro_cfg(tmp_path)
    first = AppBridge(strategy_cfg=cfg)
    assert first.paletteName == "obsidian"

    first.followSystemTheme()
    assert cfg.app_set("ui_theme") == "system"

    first.setPalette("jade")
    assert first.paletteName == "jade"
    assert cfg.app_set("ui_palette") == "jade"
    # 换配色不覆盖「跟随系统」主题偏好。
    assert cfg.app_set("ui_theme") == "system"

    second = AppBridge(strategy_cfg=cfg)
    assert second.paletteName == "jade"
    second.setPalette("bogus")
    assert second.paletteName == "obsidian"
    assert cfg.app_set("ui_palette") == "obsidian"


def test_pro_max_bridge_palette_persists_and_settings_dialog_path(tmp_path):
    from pro_max.bridge.app import AppBridge

    path = tmp_path / "workbench.json"
    first = AppBridge(config_path=str(path))
    assert first.paletteName == "obsidian"
    assert first._theme_tokens()["palette"] == "obsidian"

    first.setPalette("copper")
    assert first.paletteName == "copper"
    assert json.loads(path.read_text(encoding="utf-8"))["ui_palette"] == "copper"
    assert first._theme_tokens()["palette"] == "copper"

    second = AppBridge(config_path=str(path))
    assert second.paletteName == "copper"
    second.saveSettings({"ui_palette": "steel"})
    assert second.paletteName == "steel"
    assert json.loads(path.read_text(encoding="utf-8"))["ui_palette"] == "steel"

    second.setPalette("nope")
    assert second.paletteName == "obsidian"


def test_palette_selector_wired_in_both_apps():
    pro_bar = (ROOT / "pro" / "qml" / "MainMenuBar.qml").read_text(encoding="utf-8")
    pro_main = (ROOT / "pro" / "qml" / "Main.qml").read_text(encoding="utf-8")
    pro_bridge = (ROOT / "pro" / "bridge" / "app.py").read_text(encoding="utf-8")
    for label in ("曜石黄铜", "墨玉青", "赤铜岩", "冷钢蓝"):
        assert label in pro_bar
    assert "paletteRequested" in pro_bar
    assert "paletteName: app.paletteName" in pro_main
    assert "app.setPalette(key)" in pro_main
    assert "theme_map(name, self._compact, self._palette_name)" in pro_bridge

    pm_main = (ROOT / "pro_max" / "qml" / "Main.qml").read_text(encoding="utf-8")
    pm_dialogs = (ROOT / "pro_max" / "qml" / "WorkbenchDialogs.qml").read_text(encoding="utf-8")
    pm_bridge = (ROOT / "pro_max" / "bridge" / "app.py").read_text(encoding="utf-8")
    for key in ("obsidian", "jade", "copper", "steel"):
        assert f'app.setPalette("{key}")' in pm_main
    assert '"ui_palette": paletteBox.paletteKeys[paletteBox.currentIndex]' in pm_dialogs
    assert "paletteBox.paletteKeys.indexOf(app.paletteName)" in pm_dialogs
    assert "def setPalette" in pm_bridge
    assert "self._density_compact()," in pm_bridge
    assert "            self._palette_name," in pm_bridge



def _contrast(a, b):
    def lum(h):
        h = h.lstrip('#')
        parts = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        conv = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        r, g, bl = (conv(c) for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * bl
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_palette_styles_are_designed_not_just_recolored():
    from lgui.theme import PALETTE_NAMES, theme_map

    moods = set()
    signatures = set()
    for key in PALETTE_NAMES:
        for tone in ('deep', 'light'):
            t = theme_map(tone, False, key)
            for k in (
                'accentTop', 'accentBottom', 'accentEdge', 'accentGlow',
                'bgTop', 'bgBottom', 'surfaceTop', 'edgeLight',
                'selectionRail', 'selectionRailWidth', 'indicatorHeight',
                'indicatorRadius', 'accentHoverAlpha', 'accentPressAlpha',
                'paletteMood',
            ):
                assert k in t, (key, tone, k)
            for k in ('accentTop', 'accentBottom'):
                assert _contrast(t[k], t['onAccent']) >= 4.5, (key, tone, k)
            assert t['accentTop'] != t['accentBottom'], (key, tone)
            if tone == 'deep':
                moods.add(t['paletteMood'])
                signatures.add(
                    (t['radiusCtl'], t['indicatorHeight'],
                     t['motionState'], t['selectionRailWidth'])
                )
                assert 4 <= t['radiusCtl'] <= t['radiusMenu'] <= t['radiusPanel'] <= 14
                assert 0 < t['motionHover'] < t['motionState'] < t['motionEnter']
                assert t['motionExit'] < t['motionEnter']
                assert t['selectionRailWidth'] in (2, 3)
                assert t['indicatorHeight'] in (2, 3)
    assert len(moods) == 4
    assert len(signatures) == 4


def test_palette_design_language_wired_in_qml():
    def read(*parts):
        return (ROOT.joinpath(*parts)).read_text(encoding='utf-8')

    def read_surface(*parts):
        text = read(*parts)
        if str(parts[-1]).endswith('.qml'):
            root_dir = ROOT.joinpath(*parts[:-1])
            for parts_dir in sorted(root_dir.glob('*_parts')):
                if parts_dir.is_dir():
                    text += '\n' + '\n'.join(p.read_text(encoding='utf-8') for p in sorted(parts_dir.glob('*.qml')))
        return text

    material = (
        'theme.accentTop', 'theme.accentBottom', 'theme.accentEdge',
        'theme.accentHoverAlpha', 'theme.accentPressAlpha', 'theme.edgeLight',
    )
    for parts in (
        ('qml_kit', 'LgButton.qml'),
        ('pro', 'qml', 'PreviewDialog.qml'),
        ('pro_max', 'qml', 'Main.qml'),
    ):
        text = read_surface(*parts)
        for key in material:
            assert key in text, (parts, key)

    for parts in (('pro', 'qml', 'Main.qml'), ('pro_max', 'qml', 'Main.qml')):
        text = read(*parts)
        assert 'theme.bgTop' in text and 'theme.bgBottom' in text, parts

    for parts in (
        ('pro', 'qml', 'FileListPanel.qml'),
        ('pro_max', 'qml', 'FilePanel.qml'),
        ('pro_max', 'qml', 'MonitorPanel.qml'),
    ):
        text = read(*parts)
        assert 'theme.surfaceTop' in text, parts

    for parts in (('pro', 'qml', 'FileListPanel.qml'), ('pro_max', 'qml', 'FilePanel.qml')):
        text = read(*parts)
        assert 'theme.selectionRail' in text and 'theme.selectionRailWidth' in text, parts

    for parts in (
        ('pro', 'qml', 'PreviewDialog.qml'),
        ('pro_max', 'qml', 'PreviewDialog.qml'),
        ('pro_max', 'qml', 'ProfessionalWindow.qml'),
        ('pro_max', 'qml', 'MappingDialog.qml'),
    ):
        text = read_surface(*parts)
        assert 'theme.indicatorHeight' in text and 'theme.indicatorRadius' in text, parts

    assert 'theme.paletteMood' in read('pro_max', 'qml', 'WorkbenchDialogs.qml')
    anim = read('pro_max', 'qml', 'motion', 'WindowAnimator.qml')
    assert 'root.tk.accentGlow' in anim and 'root.tk.accentTop' in anim
    fade = read('qml_kit', 'LgWindowFade.qml')
    assert 'theme.motionEnter' in fade and 'theme.motionExit' in fade
    for parts in (('pro', 'qml', 'Main.qml'), ('pro_max', 'qml', 'MonitorPanel.qml')):
        assert 'theme.accentBottom' in read(*parts), parts
