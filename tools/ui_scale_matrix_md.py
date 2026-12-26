# -*- coding: utf-8 -*-
"""把 scale_matrix.json 渲染成一张 16 组合 × 窗口 的 ✓/✗ 表（markdown）。"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, 'build_release', 'ui_review')

d = json.load(open(os.path.join(BASE, 'scale_matrix.json'), encoding='utf-8'))
combos = d['combos']   # [[ '1280x720', 1.0 ], ...]
rows = d['rows']

order = []
for r in combos:
    order.append('%s@%g%%' % (r[0], r[1] * 100))

out = ['| 窗口 | ' + ' | '.join(order) + ' |', '|---|' + '---|' * len(order)]
for row in rows:
    fails = set()
    for f in row['fails']:
        fails.add(f.split('(')[0].strip())
    cells = []
    for a, b in combos:
        tag = '%s@%g%%' % (a, b * 100)
        cells.append('✗' if tag in fails else '✓')
    out.append('| %s · %s | %s |' % (row['app'], row['window'], ' | '.join(cells)))

txt = '\n'.join(out)
print(txt)
open(os.path.join(BASE, 'scale_matrix.md'), 'w', encoding='utf-8').write(txt + '\n')
