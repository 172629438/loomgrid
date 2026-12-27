# -*- coding: utf-8 -*-
"""密度对比截图（第 7 轮）：标准 vs 紧凑，各一张主窗。

用法：
    python tools/density_compare_shots.py pro
    python tools/density_compare_shots.py promax

输出：
    build_release/ui_review/density/<app>_standard.png
    build_release/ui_review/density/<app>_compact.png
    build_release/ui_review/density/manifest.json（记录切换前后 QML 属性实测值）
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tests'))

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_CONTROLS_STYLE', 'Basic')

from PySide6.QtCore import Q_ARG, QMetaObject, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

OUT_DIR = os.path.join(ROOT, 'build_release', 'ui_review', 'density')


def _pump(app, n=30, ms=0):
    for _ in range(n):
        app.processEvents()
    if ms:
        import time
        end = time.time() + ms / 1000.0
        while time.time() < end:
            app.processEvents()
            time.sleep(0.01)


def _save(window, name):
    img = window.grabWindow()
    path = os.path.join(OUT_DIR, name)
    img.save(path)
    return path, [img.width(), img.height()]


def _call(qobj, method, arg_type, value):
    """调用 QML 函数（Pro 的 setCompactMode(QVariant compact)）。"""
    ok = QMetaObject.invokeMethod(
        qobj, method, Qt.ConnectionType.DirectConnection, Q_ARG(arg_type, value),
    )
    return bool(ok)


def run_pro(app, manifest):
    from e2e_pro import EngineBundle

    bundle = EngineBundle()
    root = bundle.engine.rootObjects()[0]
    _pump(app, 40, ms=700)

    p_std, px_std = _save(root, 'pro_standard.png')
    manifest.append({'app': 'pro', 'shot': 'standard', 'file': p_std, 'px': px_std,
                     'compactMode': bool(root.property('compactMode')),
                     'densityOverride': root.property('densityOverride')})

    assert _call(root, 'setCompactMode', 'QVariant', True), 'setCompactMode 调用失败'
    _pump(app, 40, ms=700)
    p_cmp, px_cmp = _save(root, 'pro_compact.png')
    manifest.append({'app': 'pro', 'shot': 'compact', 'file': p_cmp, 'px': px_cmp,
                     'compactMode': bool(root.property('compactMode')),
                     'densityOverride': root.property('densityOverride')})

    _call(root, 'setCompactMode', 'QVariant', False)
    _pump(app, 20, ms=300)
    manifest.append({'app': 'pro', 'shot': 'back_to_standard', 'file': None,
                     'compactMode': bool(root.property('compactMode')),
                     'densityOverride': root.property('densityOverride')})


def run_promax(app, manifest):
    from e2e_promax import EngineBundle

    tmp = tempfile.mkdtemp(prefix='lg_density_promax_')
    bundle = EngineBundle(os.path.join(tmp, 'workbench.json'))
    bridge = bundle.bridge
    root = bundle.engine.rootObjects()[0]
    try:
        bridge.setWelcomeVisible(False)   # 关掉首次引导遮罩，截到工作区本体
    except Exception:  # noqa: BLE001
        pass
    _pump(app, 40, ms=700)

    p_std, px_std = _save(root, 'promax_standard.png')
    manifest.append({'app': 'promax', 'shot': 'standard', 'file': p_std, 'px': px_std,
                     'dense': bool(root.property('dense')),
                     'densityMode': bridge.densityMode})

    bridge.setDensityMode(1)
    _pump(app, 40, ms=700)
    p_cmp, px_cmp = _save(root, 'promax_compact.png')
    manifest.append({'app': 'promax', 'shot': 'compact', 'file': p_cmp, 'px': px_cmp,
                     'dense': bool(root.property('dense')),
                     'densityMode': bridge.densityMode})

    bridge.setDensityMode(0)
    _pump(app, 20, ms=300)
    manifest.append({'app': 'promax', 'shot': 'back_to_standard', 'file': None,
                     'dense': bool(root.property('dense')),
                     'densityMode': bridge.densityMode})


def main(argv):
    which = (argv[1] if len(argv) > 1 else 'pro').lower()
    os.makedirs(OUT_DIR, exist_ok=True)
    app = QGuiApplication.instance() or QGuiApplication([])
    from ui_review_shots import _install_fonts   # 离屏平台没字体后端，不装就全是豆腐块
    _install_fonts(app)

    manifest = []
    if which == 'pro':
        run_pro(app, manifest)
    elif which == 'promax':
        run_promax(app, manifest)
    else:
        raise SystemExit('usage: density_compare_shots.py pro|promax')

    mpath = os.path.join(OUT_DIR, 'manifest.json')
    old = []
    if os.path.isfile(mpath):
        try:
            old = json.loads(open(mpath, encoding='utf-8').read())
        except Exception:  # noqa: BLE001
            old = []
    keep = [m for m in old if m.get('app') != which]
    with open(mpath, 'w', encoding='utf-8') as fh:
        json.dump(keep + manifest, fh, ensure_ascii=False, indent=1)

    for m in manifest:
        print(m)
    print('DENSITY SHOTS OK:', which)


if __name__ == '__main__':
    main(sys.argv)
