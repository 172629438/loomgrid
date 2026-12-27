"""LoomGrid Fluent Workspace 1.0 设计系统。

QML 通过 context property `theme` 读取 theme_map() 返回的 QVariantMap。
默认使用浅色主题；保留旧版颜色、字号、间距和控件尺度 token。
"""

from __future__ import annotations

import os
import sys


# ---------------------------------------------------------------------------
# Fluent 色板
# ---------------------------------------------------------------------------

LIGHT = {
    'name': 'light',

    # 工作区与表面
    'bg': '#F3F4F6',
    'surface': '#FFFFFF',
    'surfaceRaised': '#FFFFFF',
    'surfaceSubtle': '#F7F8FA',
    'surfaceInput': '#FFFFFF',
    'surfaceHover': '#E9EDF2',
    'surfacePressed': '#DFE5EB',

    # 边框
    'border': '#D8DCE2',
    'borderSubtle': '#E8EBEF',
    'borderStrong': '#838B95',

    # 文本
    'textPrimary': '#1B1B1B',
    'textSecondary': '#4D5661',
    'textTertiary': '#606975',
    'textDisabled': '#9299A3',

    # 强调色
    'accent': '#0067B8',
    'accentHover': '#005DA6',
    'accentPressed': '#004C87',
    'onAccent': '#FFFFFF',

    # 选中、焦点与禁用
    'selection': '#DCEEFF',
    'selectionHover': '#CDE6FC',
    'selectionInactive': '#E8EBEF',
    'focus': '#005FB8',
    'disabledBg': '#ECEEF1',

    # 语义色
    'danger': '#B42318',
    'dangerBg': '#FDECEB',
    'dangerFill': '#B42318',
    'onDanger': '#FFFFFF',
    'warn': '#875500',
    'warnBg': '#FFF4D6',
    'ok': '#176B35',
    'okBg': '#E6F5EB',
    'info': '#005FA3',
    'infoBg': '#EAF4FF',

    # 图表色
    'chart': {
        'load': '#1976C9',
        'average': '#252525',
        'pv': '#B86700',
        'charge': '#007F72',
        'discharge': '#7553BD',
        'anomaly': '#C3352B',
        'capacity': '#A64B82',
        'grid': '#E1E5EA',
        'axis': '#4D5661',
    },
}

DEEP = {
    'name': 'deep',

    # 工作区与表面
    'bg': '#1B1B1B',
    'surface': '#232323',
    'surfaceRaised': '#2D2D2D',
    'surfaceSubtle': '#282828',
    'surfaceInput': '#1E1E1E',
    'surfaceHover': '#343434',
    'surfacePressed': '#3E3E3E',

    # 边框
    'border': '#404040',
    'borderSubtle': '#333333',
    'borderStrong': '#858585',

    # 文本
    'textPrimary': '#F2F2F2',
    'textSecondary': '#C5C5C5',
    'textTertiary': '#A6A6A6',
    'textDisabled': '#797979',

    # 强调色
    'accent': '#60B6FF',
    'accentHover': '#80C5FF',
    'accentPressed': '#42A5F5',
    'onAccent': '#101820',

    # 选中、焦点与禁用
    'selection': '#153C58',
    'selectionHover': '#1B4C6C',
    'selectionInactive': '#353535',
    'focus': '#8ACBFF',
    'disabledBg': '#303030',

    # 语义色
    'danger': '#FF9991',
    'dangerBg': '#412523',
    'dangerFill': '#FF9991',
    'onDanger': '#27100E',
    'warn': '#FFD078',
    'warnBg': '#3B301D',
    'ok': '#79D99A',
    'okBg': '#193725',
    'info': '#8ACBFF',
    'infoBg': '#193449',

    # 图表色
    'chart': {
        'load': '#67B7FF',
        'average': '#F0F0F0',
        'pv': '#FFB457',
        'charge': '#47D5BC',
        'discharge': '#B49BFF',
        'anomaly': '#FF827A',
        'capacity': '#EE94C6',
        'grid': '#3B3B3B',
        'axis': '#C5C5C5',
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
    'radiusCtl': 2,
    'radiusMenu': 3,
    'radiusPanel': 4,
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

def theme_map(name='light', compact=False) -> dict:
    """返回可直接传递给 QQmlContext.setContextProperty 的主题字典。

    Args:
        name: 'light' 或 'deep'，未知名称回落到 'light'。
        compact: 是否启用紧凑密度。

    每次调用均返回独立字典，包括独立的 chart 和 series 容器。
    """
    palette = THEMES.get(name, LIGHT)
    compact = bool(compact)

    metrics = (
        _METRICS_COMPACT
        if compact
        else _METRICS_STANDARD
    )

    return {
        **palette,
        **_FS,
        **_SP,
        **_RD,
        **_DUR,
        **_CTL,
        **_FONT,
        **_RADIUS,
        **_MOTION,
        **metrics,

        'compact': compact,
        'motionOn': system_animations_enabled(),
        'chart': dict(palette['chart']),
        'series': list(palette['series']),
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
