# -*- coding: utf-8 -*-
"""打包 LoomGrid Pro / Pro Max（PyInstaller --onedir --windowed）。

用法:
    python tools/pack_ui_exe.py pro
    python tools/pack_ui_exe.py pro_max

产物: build_release/ui_exe/<NAME>/<NAME>.exe（onedir）
"""
from __future__ import annotations

import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_ROOT = os.path.join(REPO, 'build_release', 'ui_exe')

TARGETS = {
    'pro': {
        'name': 'LoomGrid-Pro',
        'entry': os.path.join(REPO, 'tools', 'entry_pro.py'),
        'data': [('pro/qml', 'pro/qml'), ('pro/resources', 'pro/resources')],
    },
    'pro_max': {
        'name': 'LoomGrid-ProMax',
        'entry': os.path.join(REPO, 'tools', 'entry_pro_max.py'),
        'data': [('pro_max/qml', 'pro_max/qml')],
    },
}

HIDDEN = [
    'PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtQuickControls2',
    'PySide6.QtQuickWidgets', 'PySide6.QtWidgets', 'PySide6.QtSvg',
    'matplotlib.backends.backend_agg',
    'openpyxl', 'xlrd', 'scipy',
]


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in TARGETS:
        print('usage: python tools/pack_ui_exe.py [pro|pro_max]')
        return 2

    key = sys.argv[1]
    t = TARGETS[key]
    work = os.path.join(OUT_ROOT, key)

    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--noconfirm', '--clean', '--onedir', '--windowed',
        '--name', t['name'],
        '--distpath', os.path.join(work, 'dist'),
        '--workpath', os.path.join(work, 'work'),
        '--specpath', work,
        '--paths', REPO,
    ]
    for src, dest in t['data']:
        cmd += ['--add-data', f'{os.path.join(REPO, src)}{os.pathsep}{dest}']
    for mod in HIDDEN:
        cmd += ['--hidden-import', mod]
    # 动态 import（importlib）的包：整包 collect-submodules
    for pkg in ('algorithms', 'services', 'core', 'plotting', 'lgui', 'pro', 'pro_max'):
        cmd += ['--collect-submodules', pkg]
    cmd.append(t['entry'])

    print(' '.join(cmd))
    return subprocess.call(cmd)


if __name__ == '__main__':
    raise SystemExit(main())
