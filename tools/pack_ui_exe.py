# -*- coding: utf-8 -*-
"""打包 LoomGrid Pro / Pro Max（PyInstaller --onedir --windowed）。

用法:
    python tools/pack_ui_exe.py pro
    python tools/pack_ui_exe.py pro_max
    python tools/pack_ui_exe.py pro --with-e2e     # 本地冻结包 e2e 验证用的开发包

产物: build_release/ui_exe/<key>/dist/<NAME>/<NAME>.exe（onedir）
      + build_release/ui_exe/<key>/dist/<NAME>-<version>-win64.zip

打包后动作（任一失败返回非 0）：
  1) 把 assets/fonts（NotoSansSC-Regular.otf + OFL 许可）复制到产物根 fonts/
     —— plotting.fonts._font_dirs 在冻结包里只看 exe 所在目录与 fonts/，不看 _internal。
  2) 真启动冒烟：等主窗出现 → 停 10s → WM_CLOSE → 要求退出码 0（复用 exe_deep_test）。
  3) 生成发行 zip。

默认（发行包）不带 e2e 脚本（E2E_DATA）；只有显式 --with-e2e 才打进 _internal。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT_ROOT = os.path.join(REPO, 'build_release', 'ui_exe')
FONT_SRC = os.path.join(REPO, 'assets', 'fonts')

TARGETS = {
    'pro': {
        'name': 'LoomGrid-Pro',
        'entry': os.path.join(REPO, 'tools', 'entry_pro.py'),
        'data': [
            ('pro/qml', 'pro/qml'),
            ('qml_kit', 'qml_kit'),
            ('pro/resources', 'pro/resources'),
            ('translations', 'translations'),   # v3.2.31fix: 冻结包 i18n（原漏打 → 永远回退中文）
            ('LICENSE', '.'),
        ],
        'icon': os.path.join(REPO, 'pro', 'resources', 'icon.ico'),
    },
    'pro_max': {
        'name': 'LoomGrid-ProMax',
        'entry': os.path.join(REPO, 'tools', 'entry_pro_max.py'),
        'data': [
            ('pro_max/qml', 'pro_max/qml'),
            ('qml_kit', 'qml_kit'),
            ('pro_max/resources', 'pro_max/resources'),
            ('translations', 'translations'),   # v3.2.31fix: 冻结包 i18n
            # v3.2.31fix: 一键方案需要的 PPTX 母版与省级收益模型 xlsx（原漏打 → 冻结版报「母版不存在」）
            ('pro_max/solution/proposal/assets', 'pro_max/solution/proposal/assets'),
            ('pro_max/solution/province/templates', 'pro_max/solution/province/templates'),
            ('LICENSE', '.'),
        ],
        'icon': os.path.join(REPO, 'pro_max', 'resources', 'icon.ico'),
    },
}

# 冻结包端到端自测（lgui/e2e_hook.py）：exe 带 --e2e-pro / --e2e-promax 时跑这两个 e2e 脚本。
# 只进开发包（pack_ui_exe.py <key> --with-e2e），发行包默认不含。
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
        text = open(path, encoding="utf-8").read()
        m = re.search(r"__version__\s*=\s*[\"']([^\"']+)", text)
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


def build_command(key, with_e2e=False):
    """构造 PyInstaller 命令（独立出来便于单测检查 data 列表）。"""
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
    data = list(t['data']) + (E2E_DATA if with_e2e else [])
    for src, dest in data:
        cmd += ['--add-data', f'{os.path.join(REPO, src)}{os.pathsep}{dest}']
    for mod in HIDDEN:
        cmd += ['--hidden-import', mod]
    for mod in EXCLUDE:
        cmd += ['--exclude-module', mod]
    # 动态 import（importlib）的包：整包 collect-submodules（只收目标包，避免互相携带）
    for pkg in collect_packages(key):
        cmd += ['--collect-submodules', pkg]
    cmd.append(t['entry'])
    return cmd


def copy_bundled_fonts(dist_root, name):
    """把仓库自带字体复制到产物根 fonts/（冻结包 _font_dirs 找得到的位置）。"""
    if not os.path.isdir(FONT_SRC):
        raise FileNotFoundError(f'字体目录不存在: {FONT_SRC}')
    dst = os.path.join(dist_root, name, 'fonts')
    os.makedirs(dst, exist_ok=True)
    copied = 0
    for fn in sorted(os.listdir(FONT_SRC)):
        src = os.path.join(FONT_SRC, fn)
        if not os.path.isfile(src):
            continue
        shutil.copy2(src, os.path.join(dst, fn))
        copied += 1
    if not copied:
        raise FileNotFoundError(f'字体目录为空: {FONT_SRC}')
    return dst


def smoke_packaged_exe(exe_path):
    """打包后的冒烟：复用 exe_deep_test.launch_and_probe（启动/等窗/WM_CLOSE）。

    返回 (ok, probe_dict)。ok 要求：出窗 + 10s 存活 + WM_CLOSE 关闭 + 退出码 0。
    """
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import exe_deep_test as probe
    res = probe.launch_and_probe(exe_path)
    return probe.launch_ok(res), res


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
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    digest = digest.hexdigest()
    print(f'zip: {zip_path}')
    print(f'files={count} size={os.path.getsize(zip_path)} sha256={digest}')
    return zip_path, digest


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    args = [a for a in argv[1:] if not a.startswith('--')]
    with_e2e = '--with-e2e' in argv[1:]
    if not args or args[0] not in TARGETS:
        print('usage: python tools/pack_ui_exe.py [pro|pro_max] [--with-e2e]')
        return 2

    key = args[0]
    t = TARGETS[key]
    work = os.path.join(OUT_ROOT, key)

    cmd = build_command(key, with_e2e=with_e2e)
    print(' '.join(cmd))
    rc = subprocess.call(cmd)
    if rc != 0:
        return rc or 1

    dist_root = os.path.join(work, 'dist')
    try:
        font_dir = copy_bundled_fonts(dist_root, t['name'])
    except Exception as exc:
        print(f'字体复制失败: {exc}', file=sys.stderr)
        return 1
    print(f'fonts: {font_dir}')

    exe = os.path.join(dist_root, t['name'], t['name'] + '.exe')
    try:
        ok, probe = smoke_packaged_exe(exe)
    except Exception as exc:
        print(f'冒烟异常: {type(exc).__name__}: {exc}', file=sys.stderr)
        return 1
    print('smoke: ' + json.dumps(probe, ensure_ascii=False, default=str))
    if not ok:
        print('冒烟失败: 需要启动出窗 + 存活 + WM_CLOSE + 退出码 0', file=sys.stderr)
        return 1

    try:
        make_release_zip(key, t['name'], dist_root)
    except Exception as exc:
        print(f'zip 生成失败: {exc}', file=sys.stderr)
        return 1
    if not with_e2e:
        print('提示: 默认发行包不含 e2e 脚本；本地冻结包 e2e 需以 --with-e2e 重打后，'
              '再跑 python tools/exe_deep_test.py [pro|pro_max] --with-e2e')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
