# -*- coding: utf-8 -*-
"""lgui 主题 token —— 严格执行 ADR-0002 设计系统 v1。

- 颜色用 QML 可直读的串：`#RRGGBB` 或 `#AARRGGBB`（A 在最前，QML 的写法）。
- 所有数值来自 ADR-0002（含实测对比度）。
- 只允许引用 token，不允许在 QML 里内联生值。
"""

DEEP = {
    'name': 'deep',
    'bgBase': '#0A0C11',
    'bgPanel': '#11141C',
    # 2026-12-26 GPT 高级感：bgRaised 抬一点亮度、次级文字提亮一阶（层次更分）
    'bgRaised': '#181D28',
    'lineSubtle': '#14FFFFFF',   # white @ 8%
    'lineStrong': '#29FFFFFF',   # white @ 16%
    'textPrimary': '#F2F4F8',
    'textSecondary': '#ADB6C6',
    'textTertiary': '#8994A6',
    'accent': '#E3B341',
    'accentGlow': '#FFD98A',
    'accentInk': '#1A1408',
    'success': '#3FB984',
    'warning': '#E3A008',
    # 2026-12-26 对比度审计：原 #E5484D 在 bgRaised 上 4.44:1（AA 正文 4.5 差一丝）
    # → 提亮到 #EA5559：bgRaised 4.92:1 / bgPanel 5.21:1 / bgBase 5.53:1
    'danger': '#EA5559',
    'info': '#4C9AE8',
    'series': ['#E3B341', '#4C9AE8', '#3FB984', '#C66BE0', '#E5484D', '#5BC8D6'],
}

LIGHT = {
    'name': 'light',
    # 2026-12-26 GPT 高级感：浅色底一点灰（#EEF3F9 蓝灰偏重）→ #F3F5F8
    'bgBase': '#F3F5F8',
    'bgPanel': '#FFFFFF',
    'bgRaised': '#F7F9FC',
    # 2026-12-26 GPT 看图（浅色）：「背景/控件/边框三者过于接近，边框看不清」→
    # 浅色边框加深：subtle .10→.16（1.2→约1.45:1）、strong .18→.27。深色不变。
    'lineSubtle': '#290F233C',   # rgba(15,35,60,.16) → ARGB
    'lineStrong': '#450F233C',   # rgba(15,35,60,.27)
    'textPrimary': '#0E1624',
    'textSecondary': '#4A5A6E',
    'textTertiary': '#5F6F84',
    'accent': '#1F6FB2',
    'accentGlow': '#55A5E0',
    'accentInk': '#FFFFFF',
    'success': '#1F7A4D',
    'warning': '#8A5A00',
    'danger': '#C0392B',
    'info': '#1F6FB2',
    'series': ['#B97F0F', '#1F6FB2', '#1F7A4D', '#7B3FA0', '#C0392B', '#1E7F8C'],
}

# 字阶（ADR-0002 §2）
_FS = {'fs1': 10.5, 'fs2': 12.5, 'fs3': 14.5, 'fs4': 16, 'fs5': 18, 'fs6': 22, 'fs7': 28, 'fs8': 34}
# 间距（4 8 12 16 24 32 48）
_SP = {'sp1': 4, 'sp2': 8, 'sp3': 12, 'sp4': 16, 'sp5': 24, 'sp6': 32, 'sp7': 48}
# 圆角 4 / 8 / 12 / 16
_RD = {'rad1': 4, 'rad2': 8, 'rad3': 12, 'rad4': 16}
# 动效（ms）
_DUR = {'dur1': 120, 'dur2': 200, 'dur3': 320, 'dur4': 480}
# 控件尺度（2026-12-26 UI 审查增补）：逻辑 px——Qt 6 默认高 DPI，按系统缩放
# 自动放大（devicePixelRatio），不能再手乘缩放因子。
# 口径：按钮/复选框这类可点控件 32–36；最小可点区 ≥ 32×32。
_CTL = {
    'ctlXs': 26,    # 超紧凑：行内/卡片里的次要操作（GPT 看图：Compact 26）
    'ctlSm2': 28,   # 紧凑：普通辅助按钮（GPT：Normal 28）
    'ctlSm': 32,    # 紧凑按钮 / 复选框行 / 小控件
    'ctlMd': 34,    # 标准按钮 / 输入框
    'ctlLg': 36,    # 主操作按钮
    'ctlMin': 32,   # 最小可点区边长
}

THEMES = {'deep': DEEP, 'light': LIGHT}


def theme_map(name='deep'):
    """返回给 QML 的扁平 token 表（QVariantMap 直接读 theme.accent 这种）。"""
    base = dict(THEMES.get(name) or DEEP)
    base.update(_FS)
    base.update(_SP)
    base.update(_RD)
    base.update(_DUR)
    base.update(_CTL)
    return base
