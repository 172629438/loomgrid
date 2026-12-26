# -*- coding: utf-8 -*-
"""分辨率 × 系统缩放 适配矩阵（逻辑像素视角）。

逻辑可用区 = 分辨率 / 缩放。Qt 6 高 DPI 默认开启：QML 里的尺寸是逻辑 px，
系统缩放（devicePixelRatio）自动把它乘到物理像素，所以适配问题等价于
「窗口 minimum size 能不能放进逻辑可用区」。

用法： python tools/ui_scale_matrix.py
输出： build_release/ui_review/scale_matrix.json
"""
from __future__ import annotations

import io
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RES = [(1280, 720), (1366, 768), (1920, 1080), (2560, 1440)]
SCALES = [1.0, 1.25, 1.5, 2.0]

# (app, window, qml file, 读 minimum 的窗口根文件)
WINDOWS = [
    ('pro', 'main', 'pro/qml/Main.qml'),
    ('pro', 'mapping(dialog)', 'pro/qml/MappingDialog.qml'),
    ('pro', 'preview', 'pro/qml/PreviewDialog.qml'),
    ('pro', 'export_confirm', 'pro/qml/ExportConfirmDialog.qml'),
    ('pro', 'professional_mode', 'pro/qml/ProfessionalModeDialog.qml'),
    ('pro', 'professional_window', 'pro/qml/ProfessionalWindow.qml'),
    ('pro', 'strategy_manager', 'pro/qml/strategy/StrategyManager.qml'),
    ('pro_max', 'main', 'pro_max/qml/Main.qml'),
    ('pro_max', 'mapping', 'pro_max/qml/MappingDialog.qml'),
    ('pro_max', 'preview', 'pro_max/qml/PreviewDialog.qml'),
    ('pro_max', 'export_confirm', 'pro_max/qml/ExportConfirmDialog.qml'),
    ('pro_max', 'professional_window', 'pro_max/qml/ProfessionalWindow.qml'),
    ('pro_max', 'aux_simulation', 'pro_max/qml/auxiliary/SimulationConfigDialog.qml'),
    ('pro_max', 'aux_pvfeedback', 'pro_max/qml/auxiliary/PVFeedbackDialog.qml'),
    ('pro_max', 'aux_mode', 'pro_max/qml/auxiliary/ProfessionalModeDialog.qml'),
    ('pro_max', 'aux_match', 'pro_max/qml/auxiliary/PVMonthMatchDialog.qml'),
    ('pro_max', 'strategy_manager', 'pro_max/qml/strategy/StrategyManager.qml'),
]


def _read_size(path):
    s = io.open(os.path.join(ROOT, path), encoding='utf-8').read()

    def num(key):
        m = re.search(r'^\s*' + key + r'\s*:\s*([0-9]+)\s*$', s, re.M)
        return int(m.group(1)) if m else None

    # Math.min(...) 之类的自适应 dialog（如 pro SimulationConfigDialog）→ 记 None
    return {
        'w': num('width'), 'h': num('height'),
        'minw': num('minimumWidth'), 'minh': num('minimumHeight'),
    }


def main():
    combos = []
    for (rw, rh) in RES:
        for sc in SCALES:
            lw, lh = int(rw / sc), int(rh / sc)
            combos.append({'res': '%dx%d' % (rw, rh), 'scale': sc, 'logical': '%dx%d' % (lw, lh),
                           'lw': lw, 'lh': lh})

    rows = []
    for app, name, path in WINDOWS:
        sz = _read_size(path)
        minw = sz['minw'] or sz['w']
        minh = sz['minh'] or sz['h']
        if minw is None or minh is None:
            continue
        fails = []
        for c in combos:
            if c['lw'] < minw or c['lh'] < minh:
                fails.append('%s@%g%%(逻辑 %s)' % (c['res'], c['scale'] * 100, c['logical']))
        rows.append({
            'app': app, 'window': name, 'file': path,
            'design': ([sz['w'], sz['h']] if sz['w'] else None),
            'min': [minw, minh],
            'fails': fails,
            'fail_count': len(fails),
        })

    out = {'combos': [['%dx%d' % r, s] for r in RES for s in SCALES],
           'rows': rows}
    path = os.path.join(ROOT, 'build_release', 'ui_review', 'scale_matrix.json')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

    print('%-8s %-20s %-12s %s' % ('app', 'window', 'min', 'fails(16)'))
    for r in rows:
        print('%-8s %-20s %-12s %d  %s' % (
            r['app'], r['window'], '%dx%d' % tuple(r['min']), r['fail_count'],
            '; '.join(r['fails'][:3]) + (' ...' if len(r['fails']) > 3 else '')))
    print('->', path)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
