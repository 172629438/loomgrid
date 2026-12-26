# -*- coding: utf-8 -*-
"""深浅主题文字对比度 WCAG 审计（AA：正文 4.5、大字 3.0）。

颜色来自 lgui.theme（DEEP/LIGHT），解析 #RRGGBB 或 #AARRGGBB。
用法： python tools/ui_contrast_audit.py
输出： build_release/ui_review/contrast_audit.txt + 控制台
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from lgui.theme import DEEP, LIGHT  # noqa: E402


def _rgba(s):
    s = s.lstrip('#')
    if len(s) == 8:  # AARRGGBB
        a = int(s[:2], 16) / 255.0
        r, g, b = int(s[2:4], 16), int(s[4:6], 16), int(s[6:8], 16)
    else:
        a = 1.0
        r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    return r, g, b, a


def _composite(fg, bg):
    """fg 带 alpha 时叠在 bg 上（舍入到 0-255）。"""
    fr, fg_, fb, fa = fg
    br, bg_, bb, _ = bg
    return (round(fr * fa + br * (1 - fa)), round(fg_ * fa + bg_ * (1 - fa)),
            round(fb * fa + bb * (1 - fa)), 1.0)


def _lum(rgb):
    def ch(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = rgb[:3]
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def ratio(fg_hex, bg_hex):
    fg = _rgba(fg_hex)
    bg = _rgba(bg_hex)
    if fg[3] < 1.0:
        fg = _composite(fg, bg)
    l1, l2 = _lum(fg), _lum(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


PAIRS = [
    ('textPrimary', 'bgBase', 4.5), ('textPrimary', 'bgPanel', 4.5), ('textPrimary', 'bgRaised', 4.5),
    ('textSecondary', 'bgBase', 4.5), ('textSecondary', 'bgPanel', 4.5), ('textSecondary', 'bgRaised', 4.5),
    ('textTertiary', 'bgBase', 4.5), ('textTertiary', 'bgPanel', 4.5), ('textTertiary', 'bgRaised', 4.5),
    ('accent', 'bgBase', 3.0), ('accent', 'bgPanel', 3.0), ('accent', 'bgRaised', 3.0),
    ('accentInk', 'accent', 4.5),
    ('success', 'bgPanel', 3.0), ('warning', 'bgPanel', 3.0), ('danger', 'bgPanel', 4.5),
    ('danger', 'bgRaised', 4.5),
]


def main():
    lines = []
    bad = 0
    for name, theme in (('deep', DEEP), ('light', LIGHT)):
        lines.append('== %s ==' % name)
        for fgk, bgk, need in PAIRS:
            fg, bg = theme.get(fgk), theme.get(bgk)
            if not fg or not bg:
                continue
            r = ratio(fg, bg)
            ok = r >= need
            if not ok:
                bad += 1
            lines.append('  %-14s on %-9s %.2f:1  need %.1f  %s' % (
                fgk, bgk, r, need, 'OK' if ok else 'FAIL'))
    text = '\n'.join(lines)
    print(text)
    out = os.path.join(ROOT, 'build_release', 'ui_review', 'contrast_audit.txt')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8').write(text + '\n')
    print('\nfails:', bad)
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
