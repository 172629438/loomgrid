# -*- coding: utf-8 -*-
"""子进程探针：走完整流程后向 QGuiApplication 发 QEvent::Quit，看会不会被窗口否决。

Qt 6.11 的 quit 路径：QCoreApplication::quit() 给 application 对象发 QEvent::Quit →
QGuiApplication::event() 把「还持平台句柄的顶层窗口」逐个 close()；任一窗口 onClosing
写 close.accepted=false → e->ignore() → 整个退出请求被否决 → 主窗关了 app.exec() 也
不返回（进程驻留）。

用法：python tests/_quit_broadcast_probe.py pro|pro_max
输出：QUIT_ACCEPTED=1（没被否决）| 0（被某个窗口否决）
"""
from __future__ import annotations

import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ.setdefault('QT_QUICK_CONTROLS_STYLE', 'Basic')


def _send_quit(app):
    from PySide6.QtCore import QCoreApplication, QEvent

    ev = QEvent(QEvent.Type.Quit)
    QCoreApplication.sendEvent(app, ev)
    print('QUIT_ACCEPTED=%d' % (1 if ev.isAccepted() else 0), flush=True)


def run_pro(app):
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    sys.path.insert(0, os.path.join(ROOT, 'tests'))
    import e2e_pro as E

    tmp = tempfile.mkdtemp(prefix='lg_quit_probe_pro_')
    outdir = os.path.join(tmp, 'out')
    os.makedirs(outdir, exist_ok=True)

    from services import config as _cfgmod
    _cfgmod.Config.FILE = os.path.join(tmp, 'column_mapping_config.json')
    _cfgmod.Config.BACKUP_DIR = os.path.join(tmp, 'config_backups')

    p1, m1 = E._make_case(tmp, 'wide')
    sc = E.Scenario('normal', [p1], outdir, 'normal')
    sc.mapping_by_name = {os.path.basename(p1): m1}
    sc.notes = []
    sc.build()
    sc.start()

    t0 = time.time()
    while time.time() - t0 < 120:
        app.processEvents()
        sc.poll()
        if sc.bundle.bridge.state in ('done', 'failed', 'cancelled'):
            break
        time.sleep(0.05)
    for _ in range(20):
        app.processEvents()
        time.sleep(0.02)
    print('FINAL_STATE=%s' % sc.bundle.bridge.state, flush=True)
    return sc


def run_pro_max(app):
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    sys.path.insert(0, os.path.join(ROOT, 'tests'))
    import e2e_promax as E

    tmp = tempfile.mkdtemp(prefix='lg_quit_probe_promax_')
    outdir = os.path.join(tmp, 'out')
    os.makedirs(outdir, exist_ok=True)
    config_path = os.path.join(tmp, 'pro_max_config.json')

    p1, m1 = E._make_case(tmp, 'wide')
    sc = E.Scenario('normal', [p1], outdir, 'normal')
    sc.mapping_by_name = {os.path.basename(p1): m1}
    sc.build(config_path)
    sc.start()

    t0 = time.time()
    while time.time() - t0 < 120:
        app.processEvents()
        sc.poll()
        if sc.bundle.bridge.state in ('done', 'failed', 'cancelled'):
            break
        time.sleep(0.05)
    for _ in range(20):
        app.processEvents()
        time.sleep(0.02)
    print('FINAL_STATE=%s' % sc.bundle.bridge.state, flush=True)
    return sc


def main():
    kind = sys.argv[1] if len(sys.argv) > 1 else 'pro'
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance() or QGuiApplication([])
    app.setOrganizationName('LoomGrid')
    app.setApplicationName('LoomGrid Pro' if kind == 'pro' else 'LoomGrid Pro Max')

    if kind == 'pro_max':
        sc = run_pro_max(app)
        # 复刻 exitReady 的准备：allowClose = true → win.close()
        root = sc.bundle.engine.rootObjects()[0]
        root.setProperty('allowClose', True)
        root.close()
    else:
        run_pro(app)

    _send_quit(app)
    os._exit(0)


if __name__ == '__main__':
    main()
