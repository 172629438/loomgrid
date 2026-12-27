# -*- coding: utf-8 -*-
"""打包 LoomGrid Pro / Pro Max（PyInstaller --onedir --windowed）。

用法:
    python tools/pack_ui_exe.py pro
    python tools/pack_ui_exe.py pro_max

产物: build_release/ui_exe/<key>/dist/<NAME>/<NAME>.exe（onedir）
      + build_release/ui_exe/<key>/dist/<NAME>-<version>-win64.zip
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_ROOT = os.path.join(REPO, 'build_release', 'ui_exe')

TARGETS = {
    'pro': {
        'name': 'LoomGrid-Pro',
        'entry': os.path.join(REPO, 'tools', 'entry_pro.py'),
        'data': [
            ('pro/qml', 'pro/qml'),
            ('pro/resources', 'pro/resources'),
            ('LICENSE', '.'),
        ],
        'icon': os.path.join(REPO, 'pro', 'resources', 'icon.ico'),
    },
    'pro_max': {
        'name': 'LoomGrid-ProMax',
        'entry': os.path.join(REPO, 'tools', 'entry_pro_max.py'),
        'data': [
            ('pro_max/qml', 'pro_max/qml'),
            ('pro_max/resources', 'pro_max/resources'),
            ('LICENSE', '.'),
        ],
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

SHARED_PACKAGES = ('algorithms', 'services', 'core', 'plotting', 'lgui')

# 运行时产物不能进发布 zip；LICENSE 必须随包分发。
_ZIP_EXCLUDE = {
    'column_mapping_config.json',
    'config_backups',
    'e2e_pro_report.json',
    'e2e_promax_report.json',
}
_ZIP_EXCLUDE_SUFFIX = ('.log',)


def collect_packages(key):
    """只收共享层与目标产品自己的包，避免两个 exe 互相携带另一条线。"""
    return (*SHARED_PACKAGES, key)


def release_version(key):
    """从 __init__.py 读版本并转成 Release 资产名里的短版本（如 v0.4-beta）。"""
    path = os.path.join(REPO, key, '__init__.py')
    try:
        text = open(path, encoding='utf-8').read()
        m = re.search(r'__version__\s*=\s*["\']([^"\']+)', text)
        if not m:
            return 'dev'
        raw = m.group(1)
        parts = raw.split('.')
        base = '.'.join(parts[:2]) if len(parts) >= 2 else raw
        return f'v{base}-beta' if raw.endswith('-beta') else f'v{raw}'
    except OSError:
        return 'dev'


def _should_skip(rel):
    parts = rel.replace('\\', '/').split('/')
    if any(part in _ZIP_EXCLUDE for part in parts):
        return True
    return rel.endswith(_ZIP_EXCLUDE_SUFFIX)


def make_release_zip(key, name, dist_root):
    """把 onedir 产物压缩为顶层带目录名的 zip，并打印/返回 SHA-256。"""
    src = os.path.join(dist_root, name)
    if not os.path.isdir(src):
        raise FileNotFoundError(f'打包产物目录不存在: {src}')

    zip_name = f'{name}-{release_version(key)}-win64.zip'
    zip_path = os.path.join(dist_root, zip_name)
    if os.path.exists(zip_path):
        os.remove(zip_path)

    count = 0
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6) as zf:
        for root, dirs, files in os.walk(src):
            dirs[:] = sorted(d for d in dirs if d not in _ZIP_EXCLUDE)
            for filename in sorted(files):
                full = os.path.join(root, filename)
                rel = os.path.relpath(full, src)
                if _should_skip(rel):
                    continue
                zf.write(full, os.path.join(name, rel))
                count += 1

    digest = hashlib.sha256()
    with open(zip_path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b''):
            digest.update(chunk)
    digest = digest.hexdigest()
    print(f'zip: {zip_path}')
    print(f'files={count} size={os.path.getsize(zip_path)} sha256={digest}')
    return zip_path, digest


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
    # 动态 import（importlib）的包：整包 collect-submodules（只收目标包，避免互相携带）
    for pkg in collect_packages(key):
        cmd += ['--collect-submodules', pkg]
    cmd.append(t['entry'])

    print(' '.join(cmd))
    rc = subprocess.call(cmd)
    if rc != 0:
        return rc

    dist_root = os.path.join(work, 'dist')
    try:
        make_release_zip(key, t['name'], dist_root)
    except Exception as exc:
        print(f'zip 生成失败: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
