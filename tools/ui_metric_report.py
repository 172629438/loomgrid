# -*- coding: utf-8 -*-
"""UI 审查：把 ui_review_shots 产出的 manifest（含每个窗口的控件几何）做汇总。

用法：
    python tools/ui_metric_report.py
输出：
    build_release/ui_review/metrics_summary.json   （每窗口：控件数、按钮高度分布、过大/过小清单）
"""
from __future__ import annotations

import glob
import json
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, 'build_release', 'ui_review')

# 判定阈值（2026-12-26 立）：按钮类控件
BTN_MIN = 28      # 低于这个 = 点击区偏小
BTN_MAX = 40      # 高于这个 = 明显过大
TOUCH_MIN = 32    # 主操作可点区下限（WCAG 2.5.8 target size 24px 是下限，我们取 32）


def _is_button(cls):
    c = cls.lower()
    return ('button' in c) or ('checkbox' in c) or ('radiobutton' in c)


def main():
    out = {}
    for mf in sorted(glob.glob(os.path.join(BASE, '*', 'manifest.json'))):
        key = os.path.basename(os.path.dirname(mf))
        try:
            data = json.load(open(mf, encoding='utf-8'))
        except Exception as e:  # noqa: BLE001
            out[key] = {'error': repr(e)}
            continue
        wins = []
        for rec in data:
            controls = rec.get('controls') or []
            if not controls:
                continue
            btns = [c for c in controls if _is_button(c['cls'])]
            hs = Counter(round(c['h']) for c in btns)
            big = [c for c in btns if c['h'] > BTN_MAX]
            small = [c for c in btns if c['h'] < BTN_MIN]
            wins.append({
                'file': rec['file'],
                'note': rec.get('note', ''),
                'win': rec.get('win'),
                'controls': len(controls),
                'buttons': len(btns),
                'btn_heights': dict(sorted(hs.items())),
                'too_big': sorted({(c['text'][:20], round(c['w']), round(c['h'])) for c in big}),
                'too_small': sorted({(c['text'][:20], round(c['w']), round(c['h'])) for c in small}),
            })
        out[key] = wins

    path = os.path.join(BASE, 'metrics_summary.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    for key, wins in out.items():
        if not isinstance(wins, list):
            print(key, wins)
            continue
        print('=' * 12, key)
        for w in wins:
            print('%-34s win=%s  btn=%d  h=%s' % (
                w['file'], w['win'], w['buttons'], w['btn_heights']))
            if w['too_big']:
                print('    too_big:', w['too_big'][:8])
            if w['too_small']:
                print('    too_small:', w['too_small'][:8])
    print('->', path)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
