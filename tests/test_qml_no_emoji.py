# -*- coding: utf-8 -*-
"""QML 里不许出现彩色 Emoji（GPT 终审 P0：Emoji 是全产品最廉价的部分）。

只禁 Emoji 区块（1F000–1FAFF）与 FE0F；✓ ✕ ⚠ ● ☰ ▶ ▸ ▾ ↑ ↓ → 等排版符号允许。
"""
from __future__ import annotations

import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EMOJI = re.compile('[\U0001F000-\U0001FAFF\uFE0F]')


def test_qml_has_no_emoji():
    bad = []
    for app in ('pro', 'pro_max'):
        for dp, _dn, fns in os.walk(os.path.join(ROOT, app, 'qml')):
            for fn in fns:
                if not fn.endswith('.qml'):
                    continue
                p = os.path.join(dp, fn)
                for i, ln in enumerate(io.open(p, encoding='utf-8').read().splitlines(), 1):
                    if EMOJI.search(ln):
                        bad.append('%s:%d' % (os.path.relpath(p, ROOT), i))
    assert bad == [], 'QML 里还有 Emoji: %s' % bad[:20]
