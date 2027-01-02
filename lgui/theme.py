"""LoomGrid Fluent Workspace · Obsidian & Brass 双主题。

QML 通过 context property `theme` 读取 theme_map() 返回的 QVariantMap。
深色为暖石墨 + 黄铜强调，浅色为暖纸 + 深黄铜强调；保留旧版字号、间距和控件尺度 token。
"""

from __future__ import annotations

from typing import Any

import os
import sys


# ---------------------------------------------------------------------------
# Fluent 色板
# ---------------------------------------------------------------------------

LIGHT = {
    'name': 'light',

    # 暖纸工作区：不用纯白铺底，以层级和细描边替代大阴影。
    'bg': '#F2EEE6',
    'surface': '#FBF9F4',
    'surfaceRaised': '#FFFDF9',
    'surfaceSubtle': '#F6F2EA',
    'surfaceInput': '#FFFFFF',
    'surfaceHover': '#ECE6DA',
    'surfacePressed': '#E2D9C9',

    # 边框
    'border': '#D6CDBC',
    'borderSubtle': '#E8E0D2',
    'borderStrong': '#92856F',

    # 文本（#746B5C 在 surface 上对比度 4.99，满足小字 4.5）
    'textPrimary': '#201C16',
    'textSecondary': '#5B5448',
    'textTertiary': '#746B5C',
    'textDisabled': '#8A8173',

    # 强调色：深黄铜（白字对比度 5.2）
    'accent': '#8A6528',
    'accentHover': '#775520',
    'accentPressed': '#604418',
    'onAccent': '#FFFDF8',

    # 选中、焦点与禁用
    'selection': '#F1E2C4',
    'selectionHover': '#E9D6AF',
    'selectionInactive': '#ECE7DD',
    'focus': '#8A6528',
    'disabledBg': '#E8E2D7',

    # 语义色
    'danger': '#A63E2F',
    'dangerBg': '#F7E3DF',
    'dangerFill': '#A63E2F',
    'onDanger': '#FFFDF8',
    'warn': '#7E5C12',
    'warnBg': '#F7ECD0',
    'ok': '#2B6B4C',
    'okBg': '#E3F1E7',
    'info': '#366A8A',
    'infoBg': '#E3EFF5',

    # 图表色
    'chart': {
        'load': '#A77B2E',
        'average': '#26231D',
        'pv': '#C16A1F',
        'charge': '#1F7F70',
        'discharge': '#71559A',
        'anomaly': '#B1362A',
        'capacity': '#9A4B7B',
        'grid': '#E3DACB',
        'axis': '#5B5448',
    },
}

DEEP = {
    'name': 'deep',

    # 暖石墨工作区 + 黄铜强调：高密度下用层级与描边界定表面，不用蓝色科技渐变。
    'bg': '#0F1115',
    'surface': '#15181E',
    'surfaceRaised': '#1B1F27',
    'surfaceSubtle': '#181C23',
    'surfaceInput': '#111419',
    'surfaceHover': '#232832',
    'surfacePressed': '#2C323D',

    # 边框
    'border': '#313846',
    'borderSubtle': '#252C36',
    'borderStrong': '#7D725E',

    # 文本（暖象牙，避免纯白刺眼）
    'textPrimary': '#F3EFE6',
    'textSecondary': '#C7C2B7',
    'textTertiary': '#9C978D',
    'textDisabled': '#8E8A82',

    # 强调色：黄铜（深字对比度 7.9）
    'accent': '#C9A45C',
    'accentHover': '#D8B873',
    'accentPressed': '#B38E49',
    'onAccent': '#18130A',

    # 选中、焦点与禁用
    'selection': '#3A2F1D',
    'selectionHover': '#47391F',
    'selectionInactive': '#252A32',
    'focus': '#E2BE79',
    'disabledBg': '#23262D',

    # 语义色
    'danger': '#FF8C7A',
    'dangerBg': '#3A211E',
    'dangerFill': '#D96B5A',
    'onDanger': '#230F0C',
    'warn': '#E9B95C',
    'warnBg': '#352C1A',
    'ok': '#7FD3A3',
    'okBg': '#173226',
    'info': '#7FB5D9',
    'infoBg': '#182B39',

    # 图表色
    'chart': {
        'load': '#D9B46B',
        'average': '#EDE6D8',
        'pv': '#E7A052',
        'charge': '#58CDB5',
        'discharge': '#B99BE0',
        'anomaly': '#F07D6F',
        'capacity': '#D68FB6',
        'grid': '#2C333E',
        'axis': '#B8B2A6',
    },
}


# ---------------------------------------------------------------------------
# 旧颜色 token 兼容层
# ---------------------------------------------------------------------------

_LEGACY_COLORS = {
    'bgBase': 'bg',
    'bgPanel': 'surface',
    'bgRaised': 'surfaceSubtle',
    'lineSubtle': 'borderSubtle',
    'lineStrong': 'border',
    'accentGlow': 'accentHover',
    'accentInk': 'onAccent',
    'success': 'ok',
    'warning': 'warn',
}

_SERIES_ORDER = (
    'load',
    'pv',
    'charge',
    'discharge',
    'anomaly',
    'capacity',
)


def _complete_palette(palette: dict) -> None:
    """补齐旧接口，使直接读取 LIGHT / DEEP 的代码也能继续工作。"""
    for legacy_name, token_name in _LEGACY_COLORS.items():
        palette[legacy_name] = palette[token_name]

    palette['series'] = [
        palette['chart'][key]
        for key in _SERIES_ORDER
    ]

    # QML 中的透明背景也统一通过 token 引用。
    palette['transparent'] = '#00000000'


_complete_palette(LIGHT)
_complete_palette(DEEP)


THEMES = {
    'light': LIGHT,
    'deep': DEEP,
}


# ---------------------------------------------------------------------------
# 可选配色套件（2026-12-29）：每套都有 light / deep 两个完整主题。
# 名称用于配置与 QML 菜单，中文标签只用于展示。
# ---------------------------------------------------------------------------

PALETTE_LABELS = {
    'obsidian': '曜石黄铜',
    'jade': '墨玉青',
    'copper': '赤铜岩',
    'steel': '冷钢蓝',
}
DEFAULT_PALETTE = 'obsidian'


def _build_palette(theme_name, base, overrides):
    p = dict(base)
    p['name'] = theme_name
    p['chart'] = dict(base['chart'])
    for key, value in overrides.items():
        if key == 'chart':
            p['chart'].update(value)
        else:
            p[key] = value
    _complete_palette(p)
    return p


_JADE_DEEP = {
    'bg': '#0B1211', 'surface': '#111A18', 'surfaceRaised': '#17221F',
    'surfaceSubtle': '#141D1B', 'surfaceInput': '#0E1614',
    'surfaceHover': '#1D2A26', 'surfacePressed': '#263630',
    'border': '#2A3A35', 'borderSubtle': '#1F2D29', 'borderStrong': '#6E8F85',
    'textPrimary': '#EEF3ED', 'textSecondary': '#BECBC5',
    'textTertiary': '#8FA49C', 'textDisabled': '#758981',
    'accent': '#6FC7AD', 'accentHover': '#89D8C1', 'accentPressed': '#57AE95',
    'onAccent': '#071310', 'selection': '#183B32', 'selectionHover': '#214B40',
    'selectionInactive': '#1B2824', 'focus': '#9FE2CE', 'disabledBg': '#1A2522',
    'danger': '#FF8B85', 'dangerBg': '#3A211F', 'dangerFill': '#D86A65',
    'onDanger': '#210B0A', 'warn': '#E6C56D', 'warnBg': '#332D1C',
    'ok': '#86D6A2', 'okBg': '#173225', 'info': '#89C2D8', 'infoBg': '#172B34',
    'chart': {
        'load': '#72C9B4', 'average': '#E8F0EA', 'pv': '#E1B75C',
        'charge': '#5CC7A8', 'discharge': '#B09BE6', 'anomaly': '#F27F79',
        'capacity': '#D39BC2', 'grid': '#263631', 'axis': '#B0BDB7',
    },
}
_JADE_LIGHT = {
    'bg': '#EEF2ED', 'surface': '#F8FAF6', 'surfaceRaised': '#FCFEFA',
    'surfaceSubtle': '#F1F5EF', 'surfaceInput': '#FFFFFF',
    'surfaceHover': '#E4ECE5', 'surfacePressed': '#D7E2D8',
    'border': '#C9D5CB', 'borderSubtle': '#DFE8E0', 'borderStrong': '#81978B',
    'textPrimary': '#13201B', 'textSecondary': '#46564F',
    'textTertiary': '#5F746A', 'textDisabled': '#8A9D93',
    'accent': '#247C66', 'accentHover': '#1D6B58', 'accentPressed': '#165746',
    'onAccent': '#F7FFFB', 'selection': '#D7ECE3', 'selectionHover': '#C6E3D7',
    'selectionInactive': '#E2EAE3', 'focus': '#247C66', 'disabledBg': '#E2EBE3',
    'danger': '#A63E35', 'dangerBg': '#F7E5E2', 'dangerFill': '#A63E35',
    'onDanger': '#FFF9F7', 'warn': '#7C5F13', 'warnBg': '#F5EDD2',
    'ok': '#1E6B49', 'okBg': '#DEF0E5', 'info': '#2F6882', 'infoBg': '#DFEEF4',
    'chart': {
        'load': '#2F806C', 'average': '#1F2B26', 'pv': '#B17A1A',
        'charge': '#1F7F70', 'discharge': '#6F5AA0', 'anomaly': '#B1362A',
        'capacity': '#9A4B7B', 'grid': '#D8E2D9', 'axis': '#46564F',
    },
}

_COPPER_DEEP = {
    'bg': '#12100E', 'surface': '#1A1714', 'surfaceRaised': '#221D19',
    'surfaceSubtle': '#1E1A16', 'surfaceInput': '#15120F',
    'surfaceHover': '#2C2520', 'surfacePressed': '#382F28',
    'border': '#41372F', 'borderSubtle': '#2D2621', 'borderStrong': '#927A66',
    'textPrimary': '#F4EEE7', 'textSecondary': '#CCBFB2',
    'textTertiary': '#A29182', 'textDisabled': '#877A6F',
    'accent': '#D58A57', 'accentHover': '#E2A073', 'accentPressed': '#BF7544',
    'onAccent': '#1B0F08', 'selection': '#3D2A1D', 'selectionHover': '#4A3324',
    'selectionInactive': '#28221D', 'focus': '#EDAD80', 'disabledBg': '#27211C',
    'danger': '#FF8B7A', 'dangerBg': '#3A211D', 'dangerFill': '#D66B5B',
    'onDanger': '#230E0B', 'warn': '#E9BD70', 'warnBg': '#352C1B',
    'ok': '#8ACDA1', 'okBg': '#183025', 'info': '#8DB7D0', 'infoBg': '#1A2A34',
    'chart': {
        'load': '#DBA06A', 'average': '#F0E8DF', 'pv': '#E8A050',
        'charge': '#5BC7AE', 'discharge': '#B79ADF', 'anomaly': '#F07E70',
        'capacity': '#D28FB6', 'grid': '#342C26', 'axis': '#C1B5A8',
    },
}
_COPPER_LIGHT = {
    'bg': '#F4EFE8', 'surface': '#FCF9F4', 'surfaceRaised': '#FFFDF9',
    'surfaceSubtle': '#F7F2EA', 'surfaceInput': '#FFFFFF',
    'surfaceHover': '#EEE5DA', 'surfacePressed': '#E3D5C5',
    'border': '#D7C8B7', 'borderSubtle': '#E9DED0', 'borderStrong': '#9A8370',
    'textPrimary': '#241B14', 'textSecondary': '#5D4E42',
    'textTertiary': '#796858', 'textDisabled': '#A09080',
    'accent': '#9A532B', 'accentHover': '#844622', 'accentPressed': '#6E391A',
    'onAccent': '#FFF9F3', 'selection': '#F2E1D2', 'selectionHover': '#EAD3BF',
    'selectionInactive': '#EDE6DD', 'focus': '#9A532B', 'disabledBg': '#EBE2D8',
    'danger': '#A63E2F', 'dangerBg': '#F8E4DF', 'dangerFill': '#A63E2F',
    'onDanger': '#FFF9F7', 'warn': '#7C5A13', 'warnBg': '#F7EBD0',
    'ok': '#2B6B4C', 'okBg': '#E2F0E6', 'info': '#356A86', 'infoBg': '#E4EFF5',
    'chart': {
        'load': '#A66530', 'average': '#262019', 'pv': '#C37720',
        'charge': '#1F7F70', 'discharge': '#70579B', 'anomaly': '#B1362A',
        'capacity': '#9A4B7B', 'grid': '#E5DACD', 'axis': '#5D4E42',
    },
}

_STEEL_DEEP = {
    'bg': '#0D1117', 'surface': '#141A21', 'surfaceRaised': '#1B222B',
    'surfaceSubtle': '#171E26', 'surfaceInput': '#10151B',
    'surfaceHover': '#222C38', 'surfacePressed': '#2C3846',
    'border': '#303C4A', 'borderSubtle': '#232D38', 'borderStrong': '#75879B',
    'textPrimary': '#EEF2F6', 'textSecondary': '#BCC8D5',
    'textTertiary': '#8E9DB0', 'textDisabled': '#758394',
    'accent': '#77A9D9', 'accentHover': '#8EBDE8', 'accentPressed': '#6292C2',
    'onAccent': '#08111A', 'selection': '#1C3348', 'selectionHover': '#254158',
    'selectionInactive': '#1E2833', 'focus': '#A7CEF0', 'disabledBg': '#1B232D',
    'danger': '#FF8C86', 'dangerBg': '#3A211F', 'dangerFill': '#D96B5A',
    'onDanger': '#230E0B', 'warn': '#E8BE6A', 'warnBg': '#342C1C',
    'ok': '#7FD3A3', 'okBg': '#173127', 'info': '#8EC4E8', 'infoBg': '#182C3A',
    'chart': {
        'load': '#85B7E5', 'average': '#ECF1F5', 'pv': '#E5AE5B',
        'charge': '#54C9B2', 'discharge': '#B19CE2', 'anomaly': '#F07F78',
        'capacity': '#D18FB9', 'grid': '#28313C', 'axis': '#BAC6D3',
    },
}
_STEEL_LIGHT = {
    'bg': '#EDF1F5', 'surface': '#F8FAFC', 'surfaceRaised': '#FFFFFF',
    'surfaceSubtle': '#F2F5F8', 'surfaceInput': '#FFFFFF',
    'surfaceHover': '#E4EAF0', 'surfacePressed': '#D6DFE8',
    'border': '#C8D2DD', 'borderSubtle': '#DFE6ED', 'borderStrong': '#8292A3',
    'textPrimary': '#17212B', 'textSecondary': '#4A5867',
    'textTertiary': '#627283', 'textDisabled': '#96A3B1',
    'accent': '#366A9C', 'accentHover': '#2C5A86', 'accentPressed': '#23496E',
    'onAccent': '#F7FBFF', 'selection': '#D9E7F4', 'selectionHover': '#C8DDEF',
    'selectionInactive': '#E4EAF0', 'focus': '#366A9C', 'disabledBg': '#E3E9EF',
    'danger': '#A63E35', 'dangerBg': '#F7E4E1', 'dangerFill': '#A63E35',
    'onDanger': '#FFF9F7', 'warn': '#7C5C14', 'warnBg': '#F6ECD1',
    'ok': '#2B6B4C', 'okBg': '#E2F0E6', 'info': '#2F6688', 'infoBg': '#E1EEF6',
    'chart': {
        'load': '#3B73A6', 'average': '#1D2833', 'pv': '#B77A1F',
        'charge': '#1F7F70', 'discharge': '#6B5A9C', 'anomaly': '#B1362A',
        'capacity': '#9A4B7B', 'grid': '#DCE5ED', 'axis': '#4A5867',
    },
}

PALETTES = {
    'obsidian': {'light': LIGHT, 'deep': DEEP},
    'jade': {
        'light': _build_palette('light', LIGHT, _JADE_LIGHT),
        'deep': _build_palette('deep', DEEP, _JADE_DEEP),
    },
    'copper': {
        'light': _build_palette('light', LIGHT, _COPPER_LIGHT),
        'deep': _build_palette('deep', DEEP, _COPPER_DEEP),
    },
    'steel': {
        'light': _build_palette('light', LIGHT, _STEEL_LIGHT),
        'deep': _build_palette('deep', DEEP, _STEEL_DEEP),
    },
}
PALETTE_NAMES = tuple(PALETTES)


def normalize_palette(name):
    """非法或旧的配色名回退到默认曜石黄铜，保证配置永不炸。"""
    key = str(name or '').strip().lower()
    return key if key in PALETTES else DEFAULT_PALETTE


def _mix_hex(a, b, t):
    """两个 #RRGGBB 颜色按比例 t（0→a，1→b）混合。"""
    a = a.lstrip('#')
    b = b.lstrip('#')
    rgb = []
    for i in (0, 2, 4):
        av = int(a[i:i + 2], 16)
        bv = int(b[i:i + 2], 16)
        rgb.append(round(av + (bv - av) * t))
    return '#%02X%02X%02X' % tuple(rgb)


def _rgba(hex_color, alpha):
    """#RRGGBB + alpha → QML 可用的 #AARRGGBB。"""
    h = hex_color.lstrip('#')
    a = round(max(0.0, min(1.0, alpha)) * 255)
    return '#%02X%s' % (a, h.upper())


# ---------------------------------------------------------------------------
# 每套配色的设计语言（2026-12-30）：不只换色，还决定材质明暗、圆角气质、
# 指示条形态与过渡节奏。数值都在 theme_map() 里展开成 QML token。
#
#   mood          材质方向（菜单/文档展示用）
#   radius        (radiusCtl, radiusMenu, radiusPanel)
#   motion        (motionHover, motionState, motionEnter, motionExit, motionLift)
#   accent_mix    tone → (顶部向白混合比, 底部向黑混合比)
#   railWidth     选中行左侧轨宽
#   indicator     页签指示条 (高度, 圆角)
#   hoverAlpha    主按钮悬停高光透明度
#   pressAlpha    主按钮按下压暗透明度
# ---------------------------------------------------------------------------

PALETTE_STYLES: dict[str, dict[str, Any]] = {
    'obsidian': {
        'mood': '黄铜刻线',
        'radius': (6, 8, 10),
        'motion': (90, 140, 220, 130, 6),
        'accent_mix': {'deep': (0.16, 0.10), 'light': (0.04, 0.12)},
        'railWidth': 3,
        'indicator': (3, 1.5),
        'hoverAlpha': 0.18,
        'pressAlpha': 0.55,
    },
    'jade': {
        'mood': '青瓷釉光',
        'radius': (8, 10, 14),
        'motion': (110, 180, 260, 150, 8),
        'accent_mix': {'deep': (0.10, 0.08), 'light': (0.04, 0.12)},
        'railWidth': 3,
        'indicator': (3, 1.5),
        'hoverAlpha': 0.22,
        'pressAlpha': 0.45,
    },
    'copper': {
        'mood': '锻铜岩理',
        'radius': (5, 7, 9),
        'motion': (85, 125, 195, 112, 5),
        'accent_mix': {'deep': (0.18, 0.14), 'light': (0.05, 0.14)},
        'railWidth': 2,
        'indicator': (2, 1.0),
        'hoverAlpha': 0.16,
        'pressAlpha': 0.62,
    },
    'steel': {
        'mood': '拉丝冷钢',
        'radius': (4, 6, 8),
        'motion': (75, 115, 170, 105, 4),
        'accent_mix': {'deep': (0.14, 0.10), 'light': (0.04, 0.12)},
        'railWidth': 2,
        'indicator': (2, 1.0),
        'hoverAlpha': 0.20,
        'pressAlpha': 0.50,
    },
}


# ---------------------------------------------------------------------------
# 旧版基础度量
# 以下 token 的名称和值保持不变，不受 compact 影响。
# ---------------------------------------------------------------------------

_FS = {
    'fs1': 10.5,
    'fs2': 12.5,
    'fs3': 14.5,
    'fs4': 16,
    'fs5': 18,
    'fs6': 22,
    'fs7': 28,
    'fs8': 34,
}

_SP = {
    'sp1': 4,
    'sp2': 8,
    'sp3': 12,
    'sp4': 16,
    'sp5': 24,
    'sp6': 32,
    'sp7': 48,
}

_RD = {
    'rad1': 4,
    'rad2': 8,
    'rad3': 12,
    'rad4': 16,
}

_DUR = {
    'dur1': 120,
    'dur2': 200,
    'dur3': 320,
    'dur4': 480,
}

# ---------------------------------------------------------------------------
# 交互 / 编排 token（v0.5 Beta 之后的 UI 打磨轮）
# 值取自 ADR-0002 §4/§6 与 ADR-0004 §2：按压位移、焦点环宽、列表 stagger。
# ---------------------------------------------------------------------------

_MOTION = {
    'pressShift': 1,       # 按下时内容下沉 1px（ADR-0002 §6「按压整体下移 1px」）
    'focusRingWidth': 2,   # focus-visible 环宽 2px
    'stagger1': 24,        # 列表项依次入场 24ms（ADR-0004 §2）
    'stagger2': 60,        # 首屏区块逐块落位 60ms
    # v0.7 交互/过渡重构：只表达状态变化，不做装饰性粒子。
    'motionHover': 90,     # 悬停/焦点等高频反馈
    'motionState': 140,    # 选中、展开、开关等状态切换
    'motionEnter': 220,    # 表面入场（窗口/面板/弹层）
    'motionExit': 130,     # 表面退场（永远快于入场）
    'motionLift': 6,       # 入场位移（px），只用于空间连续性
}


def system_animations_enabled() -> bool:
    """reduced-motion 探测（ADR-0004 §6）。

    Windows 读 SPI_GETCLIENTAREAANIMATION（系统设置 → 辅助功能 → 显示动画）；
    关掉动画时 QML 的时长统一归 0，但状态反馈（颜色/文字）保留。
    环境变量 LGM_MOTION=0/1 可覆盖（截图/测试用）。
    """
    override = os.environ.get('LGM_MOTION', '').strip()
    if override in ('0', '1'):
        return override == '1'
    try:
        if sys.platform == 'win32':
            import ctypes

            enabled = ctypes.c_int(1)
            ok = ctypes.windll.user32.SystemParametersInfoW(
                0x1042, 0, ctypes.byref(enabled), 0)
            if ok:
                return bool(enabled.value)
    except Exception:
        pass
    return True

_CTL = {
    'ctlXs': 26,
    'ctlSm2': 28,
    'ctlSm': 32,
    'ctlMd': 34,
    'ctlLg': 36,
    'ctlMin': 32,
}


# ---------------------------------------------------------------------------
# Fluent 字体阶梯
# 单位：逻辑像素，供 QML font.pixelSize 使用。
# ---------------------------------------------------------------------------

_FONT = {
    'fDisplay': 26,
    'fPageTitle': 20,
    'fDialogTitle': 18,
    'fSectionTitle': 15,
    'fBody': 14,
    'fBodyStrong': 14,
    'fControl': 13,
    'fTable': 13,
    'fTableHeader': 13,
    'fCaption': 12,
    'fMetric': 22,
    'fMono': 13,
    'fStatus': 12,
}


# ---------------------------------------------------------------------------
# Fluent 圆角
# ---------------------------------------------------------------------------

_RADIUS = {
    'radiusWork': 0,
    'radiusCtl': 6,
    'radiusMenu': 8,
    'radiusPanel': 10,
}


# ---------------------------------------------------------------------------
# Fluent 密度度量
# ---------------------------------------------------------------------------

_METRICS_STANDARD = {
    'controlHeight': 32,
    'primaryHeight': 36,
    'rowHeight': 32,
    'toolbarHeight': 44,
    'menuBarHeight': 30,
    'statusBarHeight': 26,
    'tabHeight': 38,
    'inputHeight': 32,
    # 以下 7 个是第 7 轮按设计规范 A5.1 补齐的（规范表逐项对照见 tests/test_density_round7.py）
    'headerRowHeight': 32,
    'logRowHeight': 24,
    'bottomBarHeight': 56,
    'workspacePadding': 16,
    'scrollbarWidth': 14,
    'checkBoxSize': 18,
    'iconButtonSize': 32,
    # A5.1「组内间距 8–12」是区间值 → 拆上下限两个 token（第 7 轮复核 P0）
    'groupGapMin': 8,
    'groupGapMax': 12,
}

_METRICS_COMPACT = {
    'controlHeight': 28,
    'primaryHeight': 32,
    'rowHeight': 26,
    'toolbarHeight': 36,
    'menuBarHeight': 26,
    'statusBarHeight': 22,
    'tabHeight': 32,
    'inputHeight': 28,   # 规范 A5.1：输入框高度 紧凑 28 / 标准 32（第 7 轮修正，原来误写 32）
    'headerRowHeight': 28,
    'logRowHeight': 21,
    'bottomBarHeight': 48,
    'workspacePadding': 12,
    'scrollbarWidth': 12,
    'checkBoxSize': 16,
    'iconButtonSize': 28,
    'groupGapMin': 6,
    'groupGapMax': 8,
}


# ---------------------------------------------------------------------------
# QML 公共入口
# ---------------------------------------------------------------------------

def theme_map(name='light', compact=False, palette='obsidian') -> dict:
    """返回可直接传递给 QQmlContext.setContextProperty 的主题字典。

    Args:
        name: 'light' 或 'deep'，未知名称回落到 'light'。
        compact: 是否启用紧凑密度。
        palette: 配色套件：obsidian / jade / copper / steel；
                 未知值回落 obsidian。旧两参数调用保持兼容。

    每次调用均返回独立字典，包括独立的 chart 和 series 容器。
    """
    palette_key = normalize_palette(palette)
    theme_name = name if name in ('light', 'deep') else 'light'
    colors = PALETTES[palette_key][theme_name]
    style = PALETTE_STYLES[palette_key]
    compact = bool(compact)

    metrics = (
        _METRICS_COMPACT
        if compact
        else _METRICS_STANDARD
    )

    # 材质：强调色竖向渐变（上亮下暗），深色主题用暖光、浅色主题用深墨。
    top_mix, bottom_mix = style['accent_mix'][theme_name]
    accent_top = _mix_hex(colors['accent'], '#FFFFFF', top_mix)
    accent_bottom = _mix_hex(colors['accent'], '#000000', bottom_mix)
    if theme_name == 'deep':
        bg_top = _mix_hex(colors['bg'], '#FFFFFF', 0.025)
        bg_bottom = _mix_hex(colors['bg'], '#000000', 0.22)
        surface_top = _mix_hex(colors['surface'], '#FFFFFF', 0.035)
        edge_alpha = 0.07
        # 毛玻璃（Apple 式 vibrancy）：带真实背景模糊的浮层用半透明渐变；
        # 菜单/气泡等无法逐项模糊的浮层用不透明玻璃渐变 + 亮边。
        glass_top = _rgba(_mix_hex(colors['surfaceRaised'], '#FFFFFF', 0.05), 0.96)
        glass_bottom = _rgba(_mix_hex(colors['surface'], '#000000', 0.04), 0.985)
        glass_pane_top = _mix_hex(colors['surfaceRaised'], '#FFFFFF', 0.05)
        glass_pane_bottom = _mix_hex(colors['surface'], '#000000', 0.04)
        glass_border = _rgba('#FFFFFF', 0.18)
        glass_highlight = _rgba('#FFFFFF', 0.22)
        glass_shadow = _rgba('#000000', 0.45)
        glass_scrim = _rgba('#05070A', 0.45)
    else:
        bg_top = _mix_hex(colors['bg'], '#FFFFFF', 0.30)
        bg_bottom = _mix_hex(colors['bg'], '#000000', 0.05)
        surface_top = _mix_hex(colors['surface'], '#FFFFFF', 0.45)
        edge_alpha = 0.75
        glass_top = _rgba(_mix_hex(colors['surfaceRaised'], '#FFFFFF', 0.35), 0.96)
        glass_bottom = _rgba(_mix_hex(colors['surface'], '#FFFFFF', 0.15), 0.985)
        glass_pane_top = _mix_hex(colors['surfaceRaised'], '#FFFFFF', 0.35)
        glass_pane_bottom = _mix_hex(colors['surface'], '#FFFFFF', 0.15)
        glass_border = _rgba(_mix_hex(colors['border'], '#FFFFFF', 0.40), 0.90)
        glass_highlight = _rgba('#FFFFFF', 0.90)
        glass_shadow = _rgba('#000000', 0.22)
        glass_scrim = _rgba('#101010', 0.25)

    hover_ms, state_ms, enter_ms, exit_ms, lift_px = style['motion']
    ind_h, ind_r = style['indicator']

    return {
        **colors,
        **_FS,
        **_SP,
        **_RD,
        **_DUR,
        **_CTL,
        **_FONT,
        **_RADIUS,
        **_MOTION,
        **metrics,

        # 配色设计语言：覆盖全局圆角/动效节奏，并给出材质 token。
        'radiusCtl': style['radius'][0],
        'radiusMenu': style['radius'][1],
        'radiusPanel': style['radius'][2],
        'motionHover': hover_ms,
        'motionState': state_ms,
        'motionEnter': enter_ms,
        'motionExit': exit_ms,
        'motionLift': lift_px,
        'accentTop': accent_top,
        'accentBottom': accent_bottom,
        'accentEdge': _rgba(_mix_hex(accent_top, '#FFFFFF', 0.30), 0.55),
        'accentGlow': _rgba(accent_top, 0.55),
        'bgTop': bg_top,
        'bgBottom': bg_bottom,
        'surfaceTop': surface_top,
        'edgeLight': _rgba('#FFFFFF', edge_alpha),
        'selectionRail': colors['focus'],
        'selectionRailWidth': style['railWidth'],
        'indicatorHeight': ind_h,
        'indicatorRadius': ind_r,
        'accentHoverAlpha': style['hoverAlpha'],
        'accentPressAlpha': style['pressAlpha'],
        'paletteMood': style['mood'],

        # 毛玻璃材质（浮层/菜单/弹窗）：带模糊的浮层用 glassTop/Bottom，
        # 不能逐项取景的菜单/气泡用 glassPaneTop/Bottom（不透明渐变 + 亮边）。
        'glassTop': glass_top,
        'glassBottom': glass_bottom,
        'glassPaneTop': glass_pane_top,
        'glassPaneBottom': glass_pane_bottom,
        'glassBorder': glass_border,
        'glassHighlight': glass_highlight,
        'glassShadow': glass_shadow,
        'glassScrim': glass_scrim,
        'glassBlur': 1.0,

        'compact': compact,
        'palette': palette_key,
        'paletteLabel': PALETTE_LABELS[palette_key],
        'motionOn': system_animations_enabled(),
        'chart': dict(colors['chart']),
        'series': list(colors['series']),
    }


# ---------------------------------------------------------------------------
# 跟随系统主题（设计规范 A2.1：「默认跟随系统，取不到时回退浅色」）
# ---------------------------------------------------------------------------

def system_theme(default='light') -> str:
    """读 Windows 的深浅色偏好 → 'light' / 'deep'；读不到（非 Windows/注册表异常）→ default。

    Windows 10/11：HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize
    的 AppsUseLightTheme：1 = 浅色，0 = 深色。
    """
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize',
        ) as key:
            value, _ = winreg.QueryValueEx(key, 'AppsUseLightTheme')

        return 'light' if int(value) else 'deep'
    except Exception:
        return default
