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
        'icon': os.path.join(REPO, 'pro', 'resources', 'icon.ico'),
    },
    'pro_max': {
        'name': 'LoomGrid-ProMax',
        'entry': os.path.join(REPO, 'tools', 'entry_pro_max.py'),
        'data': [('pro_max/qml', 'pro_max/qml'), ('pro_max/resources', 'pro_max/resources')],
        'icon': os.path.join(REPO, 'pro_max', 'resources', 'icon.ico'),
    },
}

# 冻结包端到端自测（lgui/e2e_hook.py）：exe 带 --e2e-pro / --e2e-promax 时跑这两个 e2e 脚本
E2E_DATA = [
    ('tools/e2e_pro.py', 'tools'),
    ('tools/e2e_promax.py', 'tools'),
    ('tests/_e2e_fixtures.py', 'tests'),
]

HIDDEN = [
    'PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtQuickControls2',
    'PySide6.QtQuickWidgets', 'PySide6.QtWidgets', 'PySide6.QtSvg',
    'PySide6.QtTest',
    'matplotlib.backends.backend_agg',
    'openpyxl', 'xlrd', 'scipy',
]

# 环境里装着一堆与本程序无关的重依赖（torch / cv2 / transformers …），PyInstaller 的依赖图
# 会把它们整包拖进来：2026-12-26 构建 1.4 GB（解压后）。本程序 import 面里没有它们
# （grep 实测）→ 显式排除，产物回到正常体积。
EXCLUDE = [
    'torch', 'torchvision', 'torchaudio', 'cv2', 'transformers',
    'onnxruntime', 'llvmlite', 'numba', 'sklearn', 'jedi', 'pygame',
    'IPython', 'sympy',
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
    if t.get('icon') and os.path.exists(t['icon']):
        cmd += ['--icon', t['icon']]
    for src, dest in list(t['data']) + E2E_DATA:
        cmd += ['--add-data', f'{os.path.join(REPO, src)}{os.pathsep}{dest}']
    for mod in HIDDEN:
        cmd += ['--hidden-import', mod]
    for mod in EXCLUDE:
        cmd += ['--exclude-module', mod]
    # 动态 import（importlib）的包：整包 collect-submodules
    for pkg in ('algorithms', 'services', 'core', 'plotting', 'lgui', 'pro', 'pro_max'):
        cmd += ['--collect-submodules', pkg]
    cmd.append(t['entry'])

    print(' '.join(cmd))
    return subprocess.call(cmd)


if __name__ == '__main__':
    raise SystemExit(main())
