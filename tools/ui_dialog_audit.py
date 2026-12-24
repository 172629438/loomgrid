# -*- coding: utf-8 -*-
"""Pro 的 UI 对话框逐按钮点击审计（离屏 QML + QTest.mouseClick）。

思路：跑一遍真实流程（addFiles → mapping → preview → confirm → done），
每个对话框出现时：
  - 枚举它的可见按钮（文本 / enabled）
  - 用 QTest.mouseClick 真点主按钮（MappingDialog「确认」、PreviewDialog「确定」、
    ExportConfirmDialog「确定生成」）并记录状态迁移
  - 结束时再打开「时段策略」管理器，枚举其按钮

输出：build_release/ui_dialog_audit.json + 控制台摘要。
"""
from __future__ import annotations

import json
import os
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


def _button_list(dlg):
    """对话框里可见的、带文本的按钮。"""
    out = []
    for o in dlg.findChildren(QObject):
        try:
            t = o.property('text')
            if not t:
                continue
            vis = o.property('visible')
            en = o.property('enabled')
            if vis:
                out.append({'text': str(t)[:30], 'enabled': bool(en),
                            'cls': o.metaObject().className().split('_')[0]})
        except Exception:
            pass
    return out


def _click(dlg, text):
    """在 dlg 里找 text 的可见可用按钮并 QTest 真点。"""
    for o in dlg.findChildren(QObject):
        try:
            if (o.property('text') == text and o.property('visible') is True
                    and o.property('enabled') is not False):
                p = o.mapToScene(QPointF(o.width() / 2.0, o.height() / 2.0))
                QTest.mouseClick(dlg, Qt.MouseButton.LeftButton,
                                 Qt.KeyboardModifier.NoModifier, p.toPoint())
                return True
        except Exception:
            continue
    return False


def find_dlg(root, prefix):
    for o in root.findChildren(QObject):
        try:
            if prefix in o.metaObject().className() and o.property('visible') is True:
                return o
        except Exception:
            pass
    return None


def main():
    app = QGuiApplication([])
    from e2e_pro import EngineBundle
    import _e2e_fixtures as fx

    tmp = tempfile.mkdtemp(prefix='lg_ui_dlg_audit_')
    from services import config as _cfgmod
    _cfgmod.Config.FILE = os.path.join(tmp, 'column_mapping_config.json')
    _cfgmod.Config.BACKUP_DIR = os.path.join(tmp, 'config_backups')

    case = fx.make_wide(tmp)
    outdir = os.path.join(tmp, 'out')
    os.makedirs(outdir, exist_ok=True)

    bundle = EngineBundle()
    bridge = bundle.bridge
    root = bundle.engine.rootObjects()[0]
    bridge.addFiles([case['path']])
    bridge.startWithOutput(outdir)

    records = []
    done = set()
    t0 = time.time()
    while time.time() - t0 < 90:
        app.processEvents()
        st = bridge.state
        if st == 'mapping' and 'mapping' not in done:
            dlg = find_dlg(root, 'MappingDialog')
            if dlg is not None:
                btns = _button_list(dlg)
                # 等 ready（自动识别完成 → 「确认」可点）
                if any(b['text'] == '确认' and b['enabled'] for b in btns):
                    ok = _click(dlg, '确认')
                    records.append({'dialog': 'MappingDialog', 'buttons': btns,
                                    'clicked': '确认', 'ok': ok,
                                    'state_after': bridge.state})
                    done.add('mapping')
        elif st == 'preview' and 'preview' not in done:
            dlg = find_dlg(root, 'PreviewDialog')
            if dlg is not None and bridge.preview.active:
                btns = _button_list(dlg)
                ok = _click(dlg, '确定')
                if ok:
                    records.append({'dialog': 'PreviewDialog', 'buttons': btns,
                                    'clicked': '确定', 'ok': ok})
                    done.add('preview')
        elif st == 'confirm' and 'confirm' not in done:
            dlg = find_dlg(root, 'ExportConfirmDialog')
            if dlg is not None and bundle.export_confirm.totalCount > 0:
                btns = _button_list(dlg)
                ok = _click(dlg, '确定生成')
                if ok:
                    records.append({'dialog': 'ExportConfirmDialog', 'buttons': btns,
                                    'clicked': '确定生成', 'ok': ok})
                    done.add('confirm')
        if st in ('done', 'failed', 'cancelled'):
            break
        time.sleep(0.05)

    final_state = bridge.state

    # 时段策略管理器（从主窗按钮点开）
    try:
        btn = None
        for o in root.findChildren(QObject):
            try:
                if (o.property('text') == '时段策略' and o.property('visible') is True):
                    btn = o
                    break
            except Exception:
                pass
        if btn is not None:
            p = btn.mapToScene(QPointF(btn.width() / 2.0, btn.height() / 2.0))
            QTest.mouseClick(root, Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier, p.toPoint())
            for _ in range(30):
                app.processEvents()
            sm = find_dlg(root, 'StrategyManager')
            if sm is not None:
                btns = _button_list(sm)
                records.append({'dialog': 'StrategyManager', 'buttons': btns,
                                'clicked': None, 'ok': True})
    except Exception as e:
        records.append({'dialog': 'StrategyManager', 'error': repr(e)})

    report = {'final_state': final_state, 'records': records}
    path = os.path.join(ROOT, 'build_release', 'ui_dialog_audit.json')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print('final_state', final_state)
    for r in records:
        btns = r.get('buttons') or []
        print('==', r.get('dialog'), 'buttons', len(btns),
              'clicked', r.get('clicked'), 'ok', r.get('ok'))
        print('   enabled:', [b['text'] for b in btns if b['enabled']][:20])
        print('   disabled:', [b['text'] for b in btns if not b['enabled']][:20])
    print('report', path)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
