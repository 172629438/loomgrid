# -*- coding: utf-8 -*-
"""按钮巡检（Pro Max）：对每个窗口把 enabled 的按钮类控件逐个 QTest 真点。

每个 (窗口, 按钮序号) 一个子进程从零跑（复刻截图流程的驱动：addFiles → mapping 确认 →
preview → …）。用法：
    python tools/ui_button_sweep_promax.py                # 批量
    python tools/ui_button_sweep_promax.py --one mapping 3
输出： build_release/ui_review/button_sweep_promax.json
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tests'))

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_CONTROLS_STYLE', 'Basic')

from PySide6.QtCore import QObject, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

BUTTON_CLS = {'Button', 'ToolButton', 'CheckBox', 'RadioButton', 'TabButton',
              'StrategyButton', 'ActionButton'}


def _cls(o):
    try:
        return o.metaObject().className().split('_')[0]
    except Exception:  # noqa: BLE001
        return ''


def _buttons(win):
    out = []
    for o in win.findChildren(QObject):
        try:
            if _cls(o) not in BUTTON_CLS:
                continue
            t = o.property('text')
            if t is None or not str(t).strip():
                continue
            if o.property('visible') is not True:
                continue
            if o.property('enabled') is False:
                continue
            out.append(o)
        except Exception:  # noqa: BLE001
            continue
    return out


def _button_info(o):
    try:
        return {'cls': _cls(o), 'text': str(o.property('text'))[:30],
                'w': round(float(o.property('width') or 0), 1),
                'h': round(float(o.property('height') or 0), 1)}
    except Exception:  # noqa: BLE001
        return {'cls': '', 'text': '?', 'w': 0, 'h': 0}


def _click(o):
    p = o.mapToScene(QPointF(o.width() / 2.0, o.height() / 2.0))
    w = o.window() if hasattr(o, 'window') else None
    QTest.mouseClick(w, Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.NoModifier, p.toPoint())


def _titles(app):
    out = []
    for w in app.topLevelWindows():
        try:
            if w.isVisible():
                out.append(str(w.title() or ''))
        except Exception:  # noqa: BLE001
            pass
    return out


def _top(app, sub):
    for w in app.topLevelWindows():
        try:
            if w.isVisible() and sub in str(w.title() or ''):
                return w
        except Exception:  # noqa: BLE001
            pass
    return None


def _pump(app, n=20, dt=0.05):
    for _ in range(n):
        app.processEvents()
        time.sleep(dt)


def _click_text(win, text):
    for o in win.findChildren(QObject):
        try:
            if str(o.property('text') or '') == text and o.property('visible') is True \
                    and o.property('enabled') is not False:
                p = o.mapToScene(QPointF(o.width() / 2.0, o.height() / 2.0))
                QTest.mouseClick(win, Qt.MouseButton.LeftButton,
                                 Qt.KeyboardModifier.NoModifier, p.toPoint())
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


def _probe(app, bridge, target, idx, key):
    rec = {'key': key, 'idx': idx}
    try:
        btns = _buttons(target)
    except Exception as e:  # noqa: BLE001
        rec['error'] = 'buttons: ' + repr(e)
        return rec
    rec['n_buttons'] = len(btns)
    rec['buttons'] = [_button_info(b) for b in btns]
    if idx >= len(btns):
        rec['error'] = 'idx out of range'
        return rec
    before_titles = _titles(app)
    before_state = bridge.state
    try:
        _click(btns[idx])
    except Exception as e:  # noqa: BLE001
        rec['error'] = repr(e)
        return rec
    _pump(app, 25)
    rec['button'] = rec['buttons'][idx]
    rec['before_state'] = before_state
    rec['after_state'] = bridge.state
    rec['new_windows'] = [t for t in _titles(app) if t not in before_titles]
    try:
        rec['still_visible'] = bool(target.property('visible'))
    except Exception:  # noqa: BLE001
        rec['still_visible'] = None
    return rec


def _drive_to(app, bundle, case, outdir, key):
    """走 promax 流程到 key 的窗口；返回该窗口（或 None）。"""
    from ui_review_shots_promax import _apply_mapping_truth

    b = bundle.bridge
    if key == 'welcome':
        # 欢迎 Dialog 出现得晚（前面还有启动动画）——轮询等，最多 8s
        hits = []
        for _ in range(160):
            app.processEvents()
            for o in bundle.engine.rootObjects()[0].findChildren(QObject):
                try:
                    t = str(o.property('title') or '')
                    if '欢迎' in t and len(hits) < 4:
                        hits.append((t[:24], o.property('visible'), type(o.property('visible')).__name__))
                    if o.property('visible') is True and t.startswith('欢迎使用'):
                        return o
                except Exception:  # noqa: BLE001
                    continue
            time.sleep(0.05)
        print('DBG welcome hits', hits, flush=True)
        return None

    b.addFiles([case['path']])
    t0 = time.time()
    while time.time() - t0 < 25:
        app.processEvents()
        if len(b.files or []) >= 1 and not b.busy:
            break
        time.sleep(0.05)
    b.startWithOutput(outdir)

    mapping_done = False
    preview_done = False
    t0 = time.time()
    while time.time() - t0 < 120:
        app.processEvents()
        pd = getattr(b, '_pending_dialog', None) or {}
        kind = pd.get('kind') if isinstance(pd, dict) else None
        st = b.state

        if kind == 'mapping':
            mp = b.runDialogs.mappingPanel
            try:
                ready = bool(mp.state.get('ready'))
            except Exception:  # noqa: BLE001
                ready = False
            if ready:
                w = _top(app, '配置字段映射')
                if w is not None and key == 'mapping':
                    _pump(app, 20)
                    return w
                if not mapping_done:
                    mapping_done = True
                    _apply_mapping_truth(mp, case['mapping'])
                    _pump(app, 10)
                    if w is not None:
                        if not _click_text(w, '✔ 确认'):
                            mp.confirm()
                    else:
                        mp.confirm()
                    continue

        if st == 'preview':
            w = _top(app, '负荷曲线预览与设置')
            if w is not None and b.preview.active and not getattr(b.preview, 'busy', True):
                if key == 'preview':
                    _pump(app, 25)
                    return w
                if not preview_done:
                    preview_done = True
                    if key == 'pro':
                        try:
                            b.preview.openProfessional('B')
                        except Exception:  # noqa: BLE001
                            return None
                        for _ in range(200):
                            app.processEvents()
                            time.sleep(0.05)
                            pw = _top(app, '专业分析')
                            if pw is not None:
                                _pump(app, 40)
                                return pw
                        return None
                    if not _click_text(w, '生成图表'):
                        b.preview.finish()
                    continue

        if kind == 'export_confirm' and key == 'export':
            w = _top(app, '生成确认清单')
            if w is not None:
                _pump(app, 15)
                return w

        time.sleep(0.03)
    return None


KEYS = ['mapping', 'preview', 'pro', 'export']


def run_one(key, idx):
    app = QGuiApplication.instance() or QGuiApplication([])
    import _e2e_fixtures as fx
    from ui_review_shots_promax import _Bundle

    tmp = tempfile.mkdtemp(prefix='lg_sweep_pmax_')
    outdir = os.path.join(tmp, 'out')
    os.makedirs(outdir, exist_ok=True)
    config_path = os.path.join(tmp, 'pro_max_config.json')
    case = fx.make_wide(tmp)

    bundle = _Bundle(config_path, 'deep')
    b = bundle.bridge
    try:
        b.question.connect(lambda token, title, text, yes: b.respond(int(token), True))
    except Exception:  # noqa: BLE001
        pass

    target = _drive_to(app, bundle, case, outdir, key)
    if target is None:
        rec = {'key': key, 'idx': idx, 'error': 'target not found'}
    else:
        rec = _probe(app, b, target, idx, key)
    print('@@SWEEP@@' + json.dumps(rec, ensure_ascii=False))
    try:
        bundle.close()
    except Exception:  # noqa: BLE001
        pass
    return 0 if rec.get('n_buttons') else 2


def main(argv=None):
    argv = sys.argv if argv is None else argv
    if len(argv) >= 4 and argv[1] == '--one':
        return run_one(argv[2], int(argv[3]))

    keys = KEYS
    subset = False
    if len(argv) > 1 and not argv[1].startswith('--'):
        keys = argv[1:]
        subset = True

    out = []
    path = os.path.join(ROOT, 'build_release', 'ui_review', 'button_sweep_promax.json')
    if subset and os.path.exists(path):
        try:
            old = json.load(open(path, encoding='utf-8'))
            out = [r for r in old if r.get('key') not in keys]
        except Exception:  # noqa: BLE001
            out = []

    for key in keys:
        p = subprocess.run([sys.executable, os.path.abspath(__file__), '--one', key, '0'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        line = next((l for l in p.stdout.splitlines() if l.startswith('@@SWEEP@@')), None)
        if not line:
            out.append({'key': key, 'error': 'no output', 'stderr': p.stderr[-400:]})
            continue
        first = json.loads(line[len('@@SWEEP@@'):])
        out.append(first)
        n = first.get('n_buttons', 0)
        for i in range(1, n):
            p = subprocess.run([sys.executable, os.path.abspath(__file__), '--one', key, str(i)],
                               capture_output=True, text=True, encoding='utf-8', errors='replace')
            line = next((l for l in p.stdout.splitlines() if l.startswith('@@SWEEP@@')), None)
            out.append(json.loads(line[len('@@SWEEP@@'):]) if line else
                       {'key': key, 'idx': i, 'error': 'no output'})

    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('promax sweep records:', len(out), '->', path)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
