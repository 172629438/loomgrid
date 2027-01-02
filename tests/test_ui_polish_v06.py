# -*- coding: utf-8 -*-
"""v0.6 Beta 界面打磨回归：动效 token、按钮反馈、弹层过渡、窗口进出场。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(*parts: str) -> str:
    return (ROOT.joinpath(*parts)).read_text(encoding='utf-8')


def _surface(*parts: str) -> str:
    """主文件 + 同目录所有 *_parts/*.qml（ProfessionalWindow / PreviewDialog 拆出的组件）。"""
    text = _read(*parts)
    if parts and str(parts[-1]).endswith('.qml'):
        root = ROOT.joinpath(*parts[:-1])
        for parts_dir in sorted(root.glob('*_parts')):
            text += '\n' + '\n'.join(p.read_text(encoding='utf-8') for p in sorted(parts_dir.glob('*.qml')))
    return text


def test_motion_tokens_exist():
    from lgui.theme import theme_map

    for name in ('deep', 'light'):
        t = theme_map(name)
        for key in ('motionOn', 'pressShift', 'focusRingWidth', 'stagger1', 'stagger2'):
            assert key in t, f'{name} 缺 {key}'
        assert t['pressShift'] == 1
        assert t['focusRingWidth'] == 2
        assert t['stagger1'] == 24 and t['stagger2'] == 60


def test_motion_v2_tokens_exist():
    from lgui.theme import theme_map
    for name in ('deep', 'light'):
        t = theme_map(name)
        for key in ('motionHover', 'motionState', 'motionEnter',
                    'motionExit', 'motionLift'):
            assert key in t, f'{name} 缺 {key}'
        assert t['motionExit'] < t['motionEnter']
        assert t['motionHover'] < t['motionState']


def _contrast(a, b):
    def lum(h):
        h = h.lstrip('#')
        parts = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
        conv = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        r, g, bl = (conv(c) for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * bl
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_palette_keeps_text_contrast():
    from lgui.theme import PALETTE_NAMES, theme_map
    for key in PALETTE_NAMES:
        for name in ('deep', 'light'):
            t = theme_map(name, palette=key)
            for fg in ('textPrimary', 'textSecondary', 'textTertiary'):
                assert _contrast(t[fg], t['surface']) >= 4.5, (key, name, fg)
            assert _contrast(t['onAccent'], t['accent']) >= 4.5, (key, name)
            assert _contrast(t['textPrimary'], t['selection']) >= 4.5, (key, name)


def test_motion_env_override(monkeypatch):
    from lgui.theme import system_animations_enabled

    monkeypatch.setenv('LGM_MOTION', '0')
    assert system_animations_enabled() is False
    monkeypatch.setenv('LGM_MOTION', '1')
    assert system_animations_enabled() is True


def test_motion_tokens_consumed_in_qml():
    lgbtn = _read('qml_kit', 'LgButton.qml')
    for key in ('theme.motionOn', 'theme.pressShift', 'theme.focusRingWidth'):
        assert key in lgbtn, 'LgBtn.qml 未消费 ' + key
    fade = _read('qml_kit', 'LgWindowFade.qml')
    assert 'theme.motionOn' in fade
    for name in ('LgPopupIn', 'LgPopupOut'):
        assert 'theme.motionOn' in _read('qml_kit', name + '.qml')


def test_popup_transitions_wired():
    pro = {
        'MappingDialog.qml': 3,
        'PVFeedbackDialog.qml': 1,
        'SimulationConfigDialog.qml': 1,
        'Main.qml': 1,
        'HelpIcon.qml': 1,
        'FileListPanel.qml': 2,
        'ExportConfirmDialog.qml': 1,
        'PreviewDialog.qml': 5,
    }
    for fn, n in pro.items():
        text = _surface('pro', 'qml', fn)
        assert text.count('enter: LgPopupIn {}') >= n, fn
        assert text.count('exit: LgPopupOut {}') >= n, fn
    pmax = {
        'WorkbenchDialogs.qml': 1,
        'MappingSampleDialog.qml': 1,
        'RunDialogs.qml': 1,
        'RunPanelWindow.qml': 1,
        'ExportConfirmDialog.qml': 3,
        'MappingDialog.qml': 1,
        'ProfessionalWindow.qml': 4,
        'PreviewPopups.qml': 1,
        'strategy/StrategyWindow.qml': 1,
    }
    for fn, n in pmax.items():
        text = _surface('pro_max', 'qml', fn)
        assert text.count('enter: LgPopupIn {}') >= n, fn
        assert text.count('exit: LgPopupOut {}') >= n, fn


def test_window_fade_wiring():
    main = _read('pro', 'qml', 'Main.qml')
    for key in ('LgWindowFade', 'windowFade.enter()', 'windowFade.leave()',
                'app.quitRequested', 'property bool allowClose'):
        assert key in main, 'pro Main.qml 缺 ' + key
    prev = _read('pro', 'qml', 'PreviewDialog.qml')
    assert 'LgWindowFade' in prev and 'onVisibleChanged' in prev
    exp = _read('pro', 'qml', 'ExportConfirmDialog.qml')
    assert 'LgWindowFade' in exp and 'function hideAnimated()' in exp
    for fn in ('ProfessionalWindow.qml', 'ProfessionalModeDialog.qml'):
        assert 'LgWindowFade' in _read('pro', 'qml', fn), fn
    rp = _read('pro_max', 'qml', 'RunPanelWindow.qml')
    assert 'LgWindowFade' in rp and 'windowFade.enter()' in rp and 'windowFade.leave()' in rp
    aux = _read('pro_max', 'qml', 'auxiliary', 'AuxiliaryWindow.qml')
    assert 'LgWindowFade' in aux and 'windowFade.enter()' in aux
    pmax_main = _read('pro_max', 'qml', 'Main.qml')
    assert 'reduceMotion: !theme.motionOn' in pmax_main
    pmax_prev = _read('pro_max', 'qml', 'PreviewDialog.qml')
    assert 'LgWindowFade' in pmax_prev and 'finishCloseFromBridge()' in pmax_prev


def test_button_feedback_contract():
    lgbtn = _read('qml_kit', 'LgButton.qml')
    for key in ('property bool busy', 'RotationAnimator',
                'visualFocus', 'theme.focusRingWidth', 'theme.pressShift'):
        assert key in lgbtn, 'LgBtn.qml 缺 ' + key
    assert 'scale: enabled && down' not in lgbtn
    assert (ROOT / 'qml_kit' / 'LgWindowFade.qml').is_file()
    lgbutton = _read('qml_kit', 'LgButton.qml')
    assert 'theme.pressShift' in lgbutton and 'focusRingWidth' in lgbutton
    assert 'scale: enabled && down' not in lgbutton
    wb = _read('pro_max', 'qml', 'main_parts', 'WorkButton.qml')   # 2026-12-31 抽到 main_parts/
    assert 'theme.pressShift' in wb and 'scale: enabled && down' not in wb
    assert 'import "main_parts"' in _read('pro_max', 'qml', 'Main.qml')
    aux = _read('pro_max', 'qml', 'auxiliary', 'AuxiliaryWindow.qml')
    assert 'theme.pressShift' in aux and 'scale: enabled && down' not in aux
    pv = _surface('pro', 'qml', 'PreviewDialog.qml')
    assert 'readonly property int motionDur' in pv and 'theme.pressShift' in pv
    pt = _read('pro_max', 'qml', 'PreviewDialog.qml')
    # 设置页签改单一滑动指示条（settingsTabInk），不再每个按钮各画一条下划线。
    assert 'id: settingsTabInk' in pt and 'Behavior on x' in pt
    assert 'currentItem.width - 16' in pt


def test_promax_dialog_buttons_use_lgbutton():
    for fn, n in (('WorkbenchDialogs.qml', 15), ('RunDialogs.qml', 7)):
        text = _read('pro_max', 'qml', fn)
        assert text.count('LgButton {') >= n, fn
    sample = _read('pro_max', 'qml', 'MappingSampleDialog.qml')
    assert sample.count('LgButton {') >= 6
    assert sample.count('checkable: true') >= 4, '可勾选按钮保留原生 Button'


def test_page_and_tab_switches_are_tweened():
    pw = _read('pro_max', 'qml', 'ProfessionalWindow.qml')
    pw += '\n' + '\n'.join(p.read_text(encoding='utf-8') for p in sorted((ROOT / 'pro_max' / 'qml' / 'professional_parts').glob('*.qml')))
    assert 'id: pageStack' in pw and 'pageReveal' in pw
    assert 'id: mainTabStack' in pw and 'mainTabReveal' in pw
    assert 'opacity: tab.checked ? 1 : 0' in pw
    mp = _read('pro_max', 'qml', 'MappingDialog.qml')
    assert 'workspaceReveal' in mp
    pv = _surface('pro', 'qml', 'PreviewDialog.qml')   # 含 preview_parts（KeySurface）
    assert 'inspectionTabs.currentIndex' in pv and 'visible: opacity > 0.01' in pv


def test_list_rows_have_color_transition():
    pro = _read('pro', 'qml', 'FileListPanel.qml')
    assert 'Behavior on color' in pro
    pmax = _read('pro_max', 'qml', 'FilePanel.qml')
    assert 'Behavior on color' in pmax
