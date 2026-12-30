# -*- coding: utf-8 -*-
"""UI 审查（v0.3 后 · 2026-12-26）回归：QML 主题 token 名、aux ProfessionalMode 模型。

两条都是在 UI 深查里实测撞出来的：
  1) pro_max/qml/PreviewDialog.qml 用的是 theme.bg / theme.bgCard / theme.bgSoft /
     theme.text / theme.line / theme.radM / theme.fsBody —— lgui.theme.theme_map 里没有
     这些键 → 全部走 palette.* 兜底 → 深色主题下预览窗口还是系统亮色。
  2) ProfessionalModeModel.has_billing 枚举 settings_model.summaries —— 预览侧传的是
     GroupSettings（没有 summaries 属性）→ openMode() 抛 AttributeError →
     auxiliary 的 ProfessionalModeDialog 打不开。
"""
from __future__ import annotations

import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _theme_keys():
    from lgui.theme import theme_map

    return set(theme_map('deep')) | set(theme_map('light'))


def _qml_files(sub):
    out = []
    base = os.path.join(ROOT, sub)
    for dirpath, _dirs, files in os.walk(base):
        for f in files:
            if f.endswith('.qml'):
                out.append(os.path.join(dirpath, f))
    return out


def _strip_line_comment(line):
    i = line.find('//')
    return line if i < 0 else line[:i]


def test_all_theme_token_references_exist():
    """QML 里 theme.<ident> 必须是 theme_map 里真有的键（注释不算）。"""
    keys = _theme_keys()
    bad = []
    for sub in ('pro/qml', 'pro_max/qml'):
        for path in _qml_files(sub):
            text = io.open(path, encoding='utf-8').read()
            for ln, line in enumerate(text.splitlines(), 1):
                code = _strip_line_comment(line)
                for m in re.finditer(r'\btheme\.([A-Za-z_]\w*)', code):
                    if m.group(1) not in keys:
                        bad.append('%s:%d theme.%s' % (
                            os.path.relpath(path, ROOT).replace('\\', '/'), ln, m.group(1)))
    assert not bad, 'QML 引用了 theme_map 里不存在的 token:\n' + '\n'.join(bad[:30])


def test_promax_preview_dialog_uses_theme_map_names():
    # 2026-12-27 Fluent 重构（批 16a）：PreviewDialog 改用新 token 名（surface / border / textPrimary…）。
    p = os.path.join(ROOT, 'pro_max', 'qml', 'PreviewDialog.qml')
    s = io.open(p, encoding='utf-8').read()
    for key in ('theme.bg', 'theme.surface', 'theme.surfaceRaised',
                'theme.textPrimary', 'theme.textSecondary', 'theme.border'):
        assert key in s, 'PreviewDialog.qml 应引用真 token ' + key
    # 旧写法已清掉（去掉注释再查）
    code = '\n'.join(_strip_line_comment(l) for l in s.splitlines())
    for old in ('theme.bgCard', 'theme.bgSoft', 'theme.radM', 'theme.fsBody'):
        assert old not in code, 'PreviewDialog.qml 还残留失效 token: ' + old


class _FakeCfg:
    def provinces(self):
        return ['河南', '山东']

    def get_province_groups(self, province):
        return [{'name': 'g1'}]


class _FakeSettingsIndex:
    """无 summaries 属性、只有 effective_billing(idx)（= 预览侧 GroupSettings）。"""

    def __init__(self, bills):
        self._bills = dict(bills)

    def effective_billing(self, idx):
        return self._bills.get(idx)


class _FakeSettingsWithSummaries:
    def __init__(self, summaries, bills):
        self.summaries = list(summaries)
        self._bills = dict(bills)

    def effective_billing(self, idx):
        return self._bills.get(idx)


def test_professional_mode_model_has_billing_with_group_settings():
    from pro_max.model.dialog_models import ProfessionalModeModel

    m = ProfessionalModeModel(
        config_manager=_FakeCfg(),
        settings_model=_FakeSettingsIndex({0: {'value': 500.0}}),
        summaries=['s0'],
        current_province='河南',
        current_idx=0,
    )
    assert m.has_billing() is True
    st = m.status()
    assert st['province'] == '河南'
    assert st['hasBilling'] is True

    m2 = ProfessionalModeModel(
        config_manager=_FakeCfg(),
        settings_model=_FakeSettingsIndex({}),
        summaries=['s0'],
        current_province='河南',
        current_idx=0,
    )
    assert m2.has_billing() is False
    assert m2.status()['hasBilling'] is False


def test_professional_mode_model_has_billing_old_path_still_works():
    from pro_max.model.dialog_models import ProfessionalModeModel

    s0 = object()
    m = ProfessionalModeModel(
        config_manager=_FakeCfg(),
        settings_model=_FakeSettingsWithSummaries([s0], {0: {'value': 1.0}}),
        summaries=[s0],
        current_province='河南',
        current_idx=0,
    )
    assert m.has_billing() is True


def test_lgbtn_uses_ctl_token_and_has_feedback():
    """LgBtn（Pro 统一按钮）：高度走 ctl 尺度 token + hover/按下反馈用 dur token。"""
    s = io.open(os.path.join(ROOT, 'qml_kit', 'LgButton.qml'), encoding='utf-8').read()
    for k in ('theme.ctlSm', 'Behavior on color', 'ColorAnimation',
              'HoverHandler', 'PointingHandCursor', 'theme.dur1'):
        assert k in s, 'LgBtn.qml 缺 ' + k


def test_ctl_tokens_in_theme_map():
    from lgui.theme import theme_map

    for name in ('deep', 'light'):
        t = theme_map(name)
        for k in ('ctlSm', 'ctlMd', 'ctlLg', 'ctlMin'):
            assert k in t, name + ' 缺 ' + k
        assert t['ctlMin'] >= 32, '最小可点区不能低于 32'
        assert 32 <= t['ctlSm'] <= 36 and 32 <= t['ctlMd'] <= 36 and 32 <= t['ctlLg'] <= 36

def test_lgbtn_size_tiers():
    """LgBtn 尺寸（2026-12-27 Fluent 重构）：sm/md → ctlSm2(28)，lg → controlHeight(32)，
    primary → primaryHeight(36)。旧 ctl 尺度 token 仍保留值不变。"""
    t = __import__('lgui.theme', fromlist=['theme_map']).theme_map('deep')
    assert t['ctlXs'] == 26 and t['ctlSm2'] == 28
    s = io.open(os.path.join(ROOT, 'qml_kit', 'LgButton.qml'), encoding='utf-8').read()
    assert 'property string size' in s
    assert 'theme.ctlSm2' in s
    assert 'theme.controlHeight' in s and 'theme.primaryHeight' in s


def test_compact_log_collapse():
    """Pro 主窗 compact：logExpanded 开关 + 「收起日志」按钮（窄窗自动折叠）。"""
    s = io.open(os.path.join(ROOT, 'pro', 'qml', 'Main.qml'), encoding='utf-8').read()
    assert 'property bool logExpanded' in s
    assert '收起日志' in s and '展开日志' in s
    assert 'width < 1000' in s
