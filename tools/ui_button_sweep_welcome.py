# -*- coding: utf-8 -*-
"""Pro Max 欢迎页 3 键 sweep（独立脚本；照 debug 脚本的顺序：QGuiApplication → _Bundle → pump 3s → 找 title）。

用法: python tools/ui_button_sweep_welcome.py [--one idx]
输出: build_release/ui_review/button_sweep_promax_welcome.json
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
            if o.property('visible') is not True or o.property('enabled') is False:
                continue
            out.append(o)
        except Exception:  # noqa: BLE001
            continue
    return out


def _info(o):
    try:
        return {'cls': _cls(o), 'text': str(o.property('text'))[:30]}
    except Exception:  # noqa: BLE001
        return {}


def _find_welcome(root):
    for o in root.findChildren(QObject):
        try:
            if o.property('visible') is True and str(o.property('title') or '').startswith('欢迎使用'):
                return o
        except Exception:  # noqa: BLE001
            continue
    return None


def main(argv=None):
    argv = sys.argv if argv is None else argv

    if len(argv) >= 2 and argv[1] == '--one':
        idx = int(argv[2])
        app = QGuiApplication([])
        import _e2e_fixtures as fx
        from ui_review_shots_promax import _Bundle

        tmp = tempfile.mkdtemp(prefix='lg_welcome_sweep_')
        config_path = os.path.join(tmp, 'pro_max_config.json')
        bundle = _Bundle(config_path, 'deep')
        b = bundle.bridge
        try:
            b.question.connect(lambda token, title, text, yes: b.respond(int(token), True))
        except Exception:  # noqa: BLE001
            pass
        for _ in range(60):
            app.processEvents()
            time.sleep(0.05)

        root = bundle.engine.rootObjects()[0]
        dlg = _find_welcome(root)
        if dlg is None:
            print('@@SWEEP@@' + json.dumps({'key': 'welcome', 'idx': idx, 'error': 'dialog not found'}))
            return 2
        btns = _buttons(dlg)
        rec = {'key': 'welcome', 'idx': idx, 'n_buttons': len(btns),
               'buttons': [_info(x) for x in btns]}
        if idx >= len(btns):
            rec['error'] = 'idx out of range'
            print('@@SWEEP@@' + json.dumps(rec, ensure_ascii=False))
            return 2
        rec['button'] = _info(btns[idx])
        before_state = b.state
        try:
            o = btns[idx]
            p = o.mapToScene(QPointF(o.width() / 2.0, o.height() / 2.0))
            QTest.mouseClick(o.window(), Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier, p.toPoint())
        except Exception as e:  # noqa: BLE001
            rec['error'] = repr(e)
        for _ in range(25):
            app.processEvents()
            time.sleep(0.05)
        rec['before_state'] = before_state
        rec['after_state'] = b.state
        try:
            rec['still_visible'] = bool(dlg.property('visible'))
        except Exception:  # noqa: BLE001
            rec['still_visible'] = None
        print('@@SWEEP@@' + json.dumps(rec, ensure_ascii=False))
        return 0

    # 批量：先跑 idx 0 拿按钮清单，再逐个
    out = []
    p = subprocess.run([sys.executable, os.path.abspath(__file__), '--one', '0'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    line = next((l for l in p.stdout.splitlines() if l.startswith('@@SWEEP@@')), None)
    if not line:
        print('no output from idx 0:', p.stderr[-400:])
        return 1
    first = json.loads(line[len('@@SWEEP@@'):])
    out.append(first)
    for i in range(1, first.get('n_buttons', 0)):
        p = subprocess.run([sys.executable, os.path.abspath(__file__), '--one', str(i)],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        line = next((l for l in p.stdout.splitlines() if l.startswith('@@SWEEP@@')), None)
        out.append(json.loads(line[len('@@SWEEP@@'):]) if line else {'idx': i, 'error': 'no output'})

    path = os.path.join(ROOT, 'build_release', 'ui_review', 'button_sweep_promax_welcome.json')
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('welcome sweep records', len(out), '->', path)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
