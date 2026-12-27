# -*- coding: utf-8 -*-
"""v0.6 Beta 界面打磨回归：动效 token、按钮反馈、弹层过渡、窗口进出场。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(*parts: str) -> str:
    return (ROOT.joinpath(*parts)).read_text(encoding='utf-8')


def test_motion_tokens_exist():
    from lgui.theme import theme_map

    for name in ('deep', 'light'):
        t = theme_map(name)
        for key in ('motionOn', 'pressShift', 'focusRingWidth', 'stagger1', 'stagger2'):
            assert key in t, f'{name} 缺 {key}'
        assert t['pressShift'] == 1
        assert t['focusRingWidth'] == 2
        assert t['stagger1'] == 24 and t['stagger2'] == 60


def test_motion_env_override(monkeypatch):
    from lgui.theme import system_animations_enabled

    monkeypatch.setenv('LGM_MOTION', '0')
    assert system_animations_enabled() is False
    monkeypatch.setenv('LGM_MOTION', '1')
    assert system_animations_enabled() is True


def test_motion_tokens_consumed_in_qml():
    lgbtn = _read('pro', 'qml', 'LgBtn.qml')
    for key in ('theme.motionOn', 'theme.pressShift', 'theme.focusRingWidth'):
        assert key in lgbtn, 'LgBtn.qml 未消费 ' + key
    for app in ('pro', 'pro_max'):
        fade = _read(app, 'qml', 'LgWindowFade.qml')
        assert 'theme.motionOn' in fade
        for name in ('LgPopupIn', 'LgPopupOut'):
            assert 'theme.motionOn' in _read(app, 'qml', name + '.qml')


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
        text = _read('pro', 'qml', fn)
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
        text = _read('pro_max', 'qml', fn)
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
    lgbtn = _read('pro', 'qml', 'LgBtn.qml')
    for key in ('property bool busy', 'Behavior on scale', 'RotationAnimator',
                'visualFocus', 'theme.focusRingWidth'):
        assert key in lgbtn, 'LgBtn.qml 缺 ' + key
    for app in ('pro', 'pro_max'):
        assert (ROOT / app / 'qml' / 'LgWindowFade.qml').is_file()
    assert (ROOT / 'pro_max' / 'qml' / 'LgButton.qml').is_file()
    wb = _read('pro_max', 'qml', 'Main.qml')
    assert 'component WorkButton: Button' in wb and 'Behavior on scale' in wb
    aux = _read('pro_max', 'qml', 'auxiliary', 'AuxiliaryWindow.qml')
    assert 'Behavior on scale' in aux and 'theme.pressShift' in aux
    pv = _read('pro', 'qml', 'PreviewDialog.qml')
    assert 'readonly property int motionDur' in pv and 'theme.pressShift' in pv
    pt = _read('pro_max', 'qml', 'PreviewDialog.qml')
    assert 'opacity: tabControl.selected ? 1 : 0' in pt


def test_promax_dialog_buttons_use_lgbutton():
    for fn, n in (('WorkbenchDialogs.qml', 15), ('RunDialogs.qml', 7)):
        text = _read('pro_max', 'qml', fn)
        assert text.count('LgButton {') >= n, fn
    sample = _read('pro_max', 'qml', 'MappingSampleDialog.qml')
    assert sample.count('LgButton {') >= 6
    assert sample.count('checkable: true') >= 4, '可勾选按钮保留原生 Button'


def test_list_rows_have_color_transition():
    pro = _read('pro', 'qml', 'FileListPanel.qml')
    assert 'Behavior on color' in pro
    pmax = _read('pro_max', 'qml', 'FilePanel.qml')
    assert 'Behavior on color' in pmax
