# -*- coding: utf-8 -*-
"""UI 控件统一精修（2026-12-30 第三轮）：Lg* 控件库与全量替换回归。"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

COMPONENTS = ("LgCheck", "LgRadio", "LgCombo", "LgSpin", "LgSlider",
              "LgTextField", "LgMenu", "LgMenuItem")


def _read(app: str, name: str) -> str:
    return (ROOT / app / 'qml' / name).read_text(encoding='utf-8')


def _kit(name: str) -> str:
    return (ROOT / 'qml_kit' / name).read_text(encoding='utf-8')


def _surface(app: str, name: str) -> str:
    """主文件 + 该 app 的 qml 树下所有 *_parts 拆出组件，算同一界面源。"""
    text = _read(app, name)
    for parts in sorted((ROOT / app / 'qml').glob('**/*_parts')):
        if parts.is_dir():
            text += '\n' + '\n'.join(p.read_text(encoding='utf-8') for p in sorted(parts.glob('*.qml')))
    return text


def test_unified_controls_exist_in_shared_kit():
    """Lg* 统一控件只在 qml_kit 存一份，两端的 qml 目录不再各自留副本。"""
    for name in COMPONENTS:
        assert (ROOT / 'qml_kit' / (name + '.qml')).is_file(), name
        for app in ('pro', 'pro_max'):
            assert not (ROOT / app / 'qml' / (name + '.qml')).exists(), (app, name)


def test_controls_are_theme_driven_and_keep_native_logic():
    check = _kit('LgCheck.qml')
    assert 'theme.checkBoxSize' in check and 'theme.onAccent' in check
    assert 'checkState === Qt.Checked' in check
    assert 'checkState === Qt.PartiallyChecked' in check
    assert 'control.visualFocus' in check and 'theme.focusRingWidth' in check

    radio = _kit('LgRadio.qml')
    assert 'radius: width / 2' in radio and 'control.checked' in radio
    assert 'theme.focusRingWidth' in radio

    combo = _kit('LgCombo.qml')
    assert 'control.displayText' in combo
    assert 'control.popup.visible ? 180 : 0' in combo
    assert 'rotation: 45' in combo and 'rotation: -45' in combo
    assert 'theme.focus' in combo
    assert 'popup: Popup {' in combo and 'control.textAt(index)' in combo
    assert 'control.delegateModel' in combo
    assert 'option.highlighted ? theme.accent' not in combo

    spin = _kit('LgSpin.qml')
    assert 'up.indicator' in spin and 'down.indicator' in spin
    assert 'theme.inputHeight' in spin

    slider = _kit('LgSlider.qml')
    assert 'control.visualPosition' in slider and 'theme.accent' in slider

    text_field = _kit('LgTextField.qml')
    assert 'control.activeFocus' in text_field and 'theme.focus' in text_field
    assert 'placeholderTextColor: theme.textTertiary' in text_field

    menu = _kit('LgMenu.qml')
    assert 'theme.radiusMenu' in menu
    assert 'theme.glassPaneTop' in menu or 'theme.surfaceRaised' in menu
    item = _kit('LgMenuItem.qml')
    assert 'theme.accent' in item and 'control.checkable' in item
    assert 'control.subMenu' in item and 'control.arrow' in item


def test_no_legacy_basic_controls_left_except_custom_indicator():
    """全量 QML 不再直接实例化裸 Qt Quick 控件（自绘指示器的既有组件除外）。"""
    pattern = re.compile(r'\b(CheckBox|ComboBox|RadioButton|SpinBox|Slider|TextField|Menu|MenuItem)\s*\{')
    allowed = {
        ('pro_max', 'strategy/GroupPeriodEditDialog.qml'): {'CheckBox'},
        ('pro_max', 'strategy/group_period_parts/MonthCheck.qml'): {'CheckBox'},  # 2026-12-31 抽自 GroupPeriodEditDialog
    }
    for app, qml_root in (
        ('pro', ROOT / 'pro' / 'qml'),
        ('pro_max', ROOT / 'pro_max' / 'qml'),
        ('shared', ROOT / 'qml_kit'),
    ):
        for path in sorted(qml_root.rglob('*.qml')):
            rel = path.relative_to(qml_root).as_posix()
            if path.name.startswith('Lg') or path.name == 'DesignGallery.qml':
                continue
            text = path.read_text(encoding='utf-8')
            for i, line in enumerate(text.splitlines(), 1):
                if line.lstrip().startswith('//') or 'Basic.' in line:
                    continue
                m = pattern.search(line)
                if not m:
                    continue
                if m.group(1) in allowed.get((app, rel), set()):
                    continue
                raise AssertionError(f'{app}/{rel}:{i}: 仍有裸控件 {m.group(1)}')


def test_key_surfaces_use_unified_controls():
    for app in ('pro', 'pro_max'):
        main = _read(app, 'Main.qml')
        assert 'LgCheck' in main or app == 'pro'
    assert 'LgMenu {' in _read('pro', 'MainMenuBar.qml')
    assert 'LgMenuItem {' in _read('pro', 'MainMenuBar.qml')
    assert 'LgMenu {' in _read('pro_max', 'Main.qml')
    wd = _read('pro_max', 'WorkbenchDialogs.qml')
    assert 'LgCheck {' in wd and 'LgCombo {' in wd and 'LgSpin {' in wd
    assert 'LgTextField {' in wd
    for app in ('pro', 'pro_max'):
        assert 'LgTextField {' in _surface(app, 'PreviewDialog.qml')
        assert 'LgCombo {' in _surface(app, 'MappingDialog.qml')
        assert 'LgCombo {' in _surface(app, 'ProfessionalWindow.qml')


def test_radius_tokens_are_palette_driven():
    assert 'theme.rad3' not in _read('pro_max', 'WorkbenchDialogs.qml')
    assert 'theme.rad3' not in _read('pro_max', 'RunDialogs.qml')
    assert 'theme.rad2' not in _read('pro_max', 'RunDialogs.qml')
    for name in ('ProfessionalTable.qml', 'ProfessionalNumber.qml', 'MappingField.qml', 'PreviewNumber.qml'):
        assert 'theme.rad2' not in _read('pro', name), name
    for app in ('pro', 'pro_max'):
        pv_src = _surface(app, 'PreviewDialog.qml')   # 主文件 + *_parts（KeySurface 已抽到 preview_parts）
        assert 'theme.radiusPanel' in pv_src or 'theme.radiusMenu' in pv_src
