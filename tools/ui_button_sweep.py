# -*- coding: utf-8 -*-
"""按钮巡检（Pro）：对每个对话框窗口，把它里面 enabled 的「按钮类控件」逐个 QTest 真点，
记下每一次点击之后发生了什么（弹窗 / 状态变化 / 对话框关闭 / 无可见变化）。

每个 (窗口, 按钮序号) 用一个子进程（--one）跑，状态从零开始，避免互相污染。

用法：
    python tools/ui_button_sweep.py                  # 批量（子进程）
    python tools/ui_button_sweep.py --one mapping 3  # 单点

输出： build_release/ui_review/button_sweep_pro.json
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

from PySide6.QtCore import QObject, QPointF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

BUTTON_CLS = {'LgBtn', 'B', 'Act', 'ToolButton', 'TabButton', 'CheckBox',
              'RadioButton', 'StrategyButton', 'ActionButton'}

# PySide 会把「无 QObject 父对象的 QML Dialog」当成 Python 拥有 → wrapper 一没引用就被删。
# 这里全局保一下，否则 _survey 返回后对象就被回收（已踩：libshiboken Internal C++ object already deleted）。
_KEEP = []


def _cls(o):
    try:
        return o.metaObject().className().split('_')[0]
    except Exception:  # noqa: BLE001
        return ''


def _buttons(win):
    """win 里 enabled + visible + 有 text 的按钮类控件（保持 findChildren 顺序）。"""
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


def _find_dlg(root, cls_sub):
    for o in root.findChildren(QObject):
        try:
            if cls_sub in o.metaObject().className() and o.property('visible') is True:
                return o
        except Exception:  # noqa: BLE001
            continue
    return None


def _pump(app, n=20, dt=0.05):
    for _ in range(n):
        app.processEvents()
        time.sleep(dt)


def _probe(app, bridge, target, idx):
    """在 target 还活着的时候（同一个栈）读按钮清单 + 点第 idx 个 + 记结果。"""
    rec = {'key': getattr(_survey, 'key', ''), 'idx': idx}
    try:
        btns = _buttons(target)
    except Exception as e:  # noqa: BLE001
        rec['error'] = 'buttons: ' + repr(e)
        return rec
    info = [_button_info(b) for b in btns]
    rec['n_buttons'] = len(btns)
    rec['buttons'] = info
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
    after_titles = _titles(app)
    rec['button'] = info[idx]
    rec['before_state'] = before_state
    rec['after_state'] = bridge.state
    rec['new_windows'] = [t for t in after_titles if t not in before_titles]
    try:
        rec['still_visible'] = bool(target.property('visible'))
    except Exception:  # noqa: BLE001
        rec['still_visible'] = None
    return rec


def _probe_from_list(app, bridge, btns, idx, key):
    """和 _probe 同一套记法，但按钮清单由调用方给（主窗/弹层等 _buttons(win) 不适用时）。"""
    rec = {'key': key, 'idx': idx, 'n_buttons': len(btns),
           'buttons': [_button_info(b) for b in btns]}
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
    after_titles = _titles(app)
    rec['button'] = _button_info(btns[idx])
    rec['before_state'] = before_state
    rec['after_state'] = bridge.state
    rec['new_windows'] = [t for t in after_titles if t not in before_titles]
    return rec


def _main_buttons(root):
    """Pro 主窗自己的按钮（文本白名单 + 只 LgBtn/CheckBox + 取消只要 danger 那个）。

    2026-12-27 Fluent 重构：主窗的「时段策略」「切换主题」已移到菜单（工具 / 视图），
    新增的是「展开日志/收起日志」。
    """
    names = ('打开输出', '添加文件', '移除选中',
             '清空', '开始处理', '取消', '快速模式', '日志')
    out = []
    for o in root.findChildren(QObject):
        try:
            if _cls(o) not in ('LgBtn', 'CheckBox'):
                continue
            t = str(o.property('text') or '')
            if not any(t.startswith(n) for n in names):
                continue
            if t.startswith('取消') and str(o.property('variant') or '') != 'danger':
                continue
            if o.property('visible') is not True:
                continue
            out.append(o)
        except Exception:  # noqa: BLE001
            continue
    return out


def _click_text_item(win, text):
    """按 text 属性找可见项（含 Text 子项）并点它中心。"""
    for o in win.findChildren(QObject):
        try:
            if o.property('text') == text and o.property('visible') is True:
                p = o.mapToScene(QPointF(o.width() / 2.0, o.height() / 2.0))
                QTest.mouseClick(win, Qt.MouseButton.LeftButton,
                                 Qt.KeyboardModifier.NoModifier, p.toPoint())
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


def _pro_chooser_flow(app, bundle, preview_win):
    """预览窗 → 专业模式选择（嵌套事件循环）→ prowin: ProfessionalWindow | promode: chooser。"""
    from PySide6.QtCore import QTimer

    bridge = bundle.bridge
    key = _survey.key
    idx = _survey.idx
    state = {}

    def _handle():
        win = None
        for ww in app.topLevelWindows():
            try:
                if ww.isVisible() and '选择专业分析模式' in str(ww.title() or ''):
                    win = ww
                    break
            except Exception:  # noqa: BLE001
                pass
        if win is None:
            return
        if key == 'promode':
            state['rec'] = _probe(app, bridge, win, idx)
            try:
                bundle.professional_flow.cancel_chooser()
            except Exception:  # noqa: BLE001
                pass
            return
        # prowin: 选 B（夹具没省份策略，A 会被 mode_errors 拦）+ 进入分析
        if not _click_text_item(win, '纯光伏消纳'):
            try:
                win.setProperty('selected', 'B')
            except Exception:  # noqa: BLE001
                pass
        _pump(app, 10)
        _click_text_item(win, '进入分析')

    QTimer.singleShot(600, _handle)
    try:
        bridge.preview.command('professional', {})
    except Exception as e:  # noqa: BLE001
        return {'key': key, 'idx': idx, 'error': repr(e)}

    if key == 'promode':
        return state.get('rec', {'key': key, 'idx': idx, 'error': 'chooser not found'})

    for _ in range(200):
        app.processEvents()
        time.sleep(0.05)
        for ww in app.topLevelWindows():
            try:
                if ww.isVisible() and '专业分析 - 模式' in str(ww.title() or ''):
                    _pump(app, 40)
                    if key == 'prowin':
                        return _probe(app, bridge, ww, idx)
                    # sim / pvfb：点专业分析窗里的入口 → 弹在同窗口内的 Dialog
                    if key == 'sim':
                        _click_text_item(ww, '负荷模拟')
                    else:
                        _click_text_item(ww, '光伏返送详情')
                    _pump(app, 30)
                    want = 'SimulationConfigDialog' if key == 'sim' else 'PVFeedbackDialog'
                    dlg = None
                    for o in ww.findChildren(QObject):
                        try:
                            if want in o.metaObject().className() and o.property('visible') is True:
                                dlg = o
                                break
                        except Exception:  # noqa: BLE001
                            continue
                    if dlg is None:
                        return {'key': key, 'idx': idx, 'error': 'dialog not found'}
                    return _probe(app, bridge, dlg, idx)
            except Exception:  # noqa: BLE001
                pass
    return {'key': key, 'idx': idx, 'error': 'professional window not found'}


def _survey(app, bundle, case, outdir):
    """跑流程并把目标窗口找回来；返回目标窗口对象（或 None）。"""
    from e2e_pro import EngineBundle
    bridge = bundle.bridge
    root = bundle.engine.rootObjects()[0]

    req = {'token': None, 'kind': None, 'payload': None}

    def on_dialog(token, kind, payload):
        req['token'], req['kind'], req['payload'] = token, kind, payload

    bridge.dialogRequested.connect(on_dialog)

    key = getattr(_survey, 'key', None)

    if key == 'main':
        # 主窗（先加一个文件，让「开始处理」/「清空」等 enabled）
        bridge.addFiles([case['path']])
        _pump(app, 30)
        btns = _main_buttons(root)
        return _probe_from_list(app, bridge, btns, _survey.idx, 'main')

    if key == 'strategy':
        # 主窗空态 → 工具菜单 → 充放时段策略管理（直接调 StrategyManager.openManager）
        from PySide6.QtCore import QMetaObject
        sm = None
        for o in root.findChildren(QObject):
            try:
                if 'StrategyManager' in o.metaObject().className():
                    sm = o
                    break
            except Exception:  # noqa: BLE001
                continue
        if sm is None:
            return {'key': key, 'idx': _survey.idx, 'error': 'no StrategyManager object'}
        try:
            QMetaObject.invokeMethod(sm, 'openManager')
        except Exception as e:  # noqa: BLE001
            return {'key': key, 'idx': _survey.idx, 'error': 'openManager: %r' % (e,)}
        for _ in range(120):
            app.processEvents()
            time.sleep(0.05)
            for ww in app.topLevelWindows():
                try:
                    if ww.isVisible() and '充放时段策略管理' in str(ww.title() or ''):
                        _pump(app, 20)
                        return _probe(app, bridge, ww, _survey.idx)
                except Exception:  # noqa: BLE001
                    pass
        return {'key': key, 'idx': _survey.idx, 'error': 'strategy window not found'}

    bridge.addFiles([case['path']])
    bridge.startWithOutput(outdir)

    t0 = time.time()
    done_mapping = False
    while time.time() - t0 < 90:
        app.processEvents()
        st = bridge.state
        if key == 'mapping' and st == 'mapping':
            dlg = _find_dlg(root, 'MappingDialog')
            if dlg is not None:
                # 刚弹出时还在读列名（按钮禁着）——等它 ready（同截图流程 pump 20）
                _pump(app, 25)
                return _probe(app, bridge, dlg, _survey.idx)
        if key in ('export', 'notice', 'prowin', 'promode', 'preview', 'sim', 'pvfb'):
            if st == 'mapping' and not done_mapping and req['kind'] == 'mapping':
                dlg = _find_dlg(root, 'MappingDialog')
                if dlg is not None:
                    # 点确认（自动识别的映射已填好）
                    for o in _buttons(dlg):
                        if str(o.property('text')) == '确认':
                            _click(o)
                            done_mapping = True
                            break
        if key in ('export', 'notice', 'prowin', 'promode', 'preview', 'sim', 'pvfb') and st == 'preview':
            w = None
            for ww in app.topLevelWindows():
                try:
                    if ww.isVisible() and '负荷曲线预览与设置' in str(ww.title() or ''):
                        w = ww
                        break
                except Exception:  # noqa: BLE001
                    pass
            if w is not None and bridge.preview.active and not getattr(bridge.preview, 'busy', False):
                if key in ('export', 'notice'):
                    for o in _buttons(w):
                        if str(o.property('text')) == '生成图表':
                            _click(o)
                            break
                elif key in ('prowin', 'promode', 'sim', 'pvfb'):
                    return _pro_chooser_flow(app, bundle, w)
                elif key == 'preview':
                    _pump(app, 25)
                    return _probe(app, bridge, w, _survey.idx)
        if key in ('export', 'notice') and st == 'confirm' and bundle.export_confirm.totalCount > 0:
            w = None
            for ww in app.topLevelWindows():
                try:
                    if ww.isVisible() and '生成确认清单' in str(ww.title() or ''):
                        w = ww
                        break
                except Exception:  # noqa: BLE001
                    pass
            if w is not None:
                if key == 'export':
                    _pump(app, 10)
                    return _probe(app, bridge, w, _survey.idx)
                # notice: 点确定生成
                for o in _buttons(w):
                    if str(o.property('text')) == '确定生成':
                        _click(o)
                        break
        if key == 'notice' and st in ('done', 'failed', 'cancelled'):
            # 生成完成通知
            for o in root.findChildren(QObject):
                try:
                    if (o.property('visible') is True
                            and str(o.property('title') or '') == '生成完成'):
                        _pump(app, 8)
                        return _probe(app, bridge, o, _survey.idx)
                except Exception:  # noqa: BLE001
                    pass
            if time.time() - t0 > 60:
                break
        if key in ('prowin', 'promode') and st == 'preview':
            # 触发专业模式选择（嵌套事件循环）
            pass
        time.sleep(0.03)
    return None


def run_one(key, idx, out_file):
    app = QGuiApplication.instance() or QGuiApplication([])
    from e2e_pro import EngineBundle
    import _e2e_fixtures as fx

    tmp = tempfile.mkdtemp(prefix='lg_sweep_')
    outdir = os.path.join(tmp, 'out')
    os.makedirs(outdir, exist_ok=True)
    from services import config as _cfgmod
    _cfgmod.Config.FILE = os.path.join(tmp, 'column_mapping_config.json')
    _cfgmod.Config.BACKUP_DIR = os.path.join(tmp, 'config_backups')
    case = fx.make_wide(tmp)

    bundle = EngineBundle()
    _survey.key = key
    _survey.idx = idx
    bridge = bundle.bridge

    rec = None
    if key in ('mapping', 'export', 'notice', 'preview', 'prowin', 'promode',
               'strategy', 'main', 'sim', 'pvfb'):
        rec = _survey(app, bundle, case, outdir)
    else:
        rec = {'key': key, 'idx': idx, 'error': 'unsupported key'}

    if rec is None:
        rec = {'key': key, 'idx': idx, 'error': 'target not found'}
    print('@@SWEEP@@' + json.dumps(rec, ensure_ascii=False))
    return 0 if 'error' not in rec or rec.get('n_buttons') else 2


def main(argv=None):
    argv = sys.argv if argv is None else argv
    if len(argv) >= 4 and argv[1] == '--one':
        return run_one(argv[2], int(argv[3]), argv[4] if len(argv) > 4 else '')

    keys = ['mapping', 'export', 'notice', 'preview', 'prowin', 'promode', 'strategy',
            'main', 'sim', 'pvfb']
    subset = False
    if len(argv) > 1 and not argv[1].startswith('--'):
        keys = argv[1:]
        subset = True
    out = []
    if subset:
        path0 = os.path.join(ROOT, 'build_release', 'ui_review', 'button_sweep_pro.json')
        if os.path.exists(path0):
            old = json.load(open(path0, encoding='utf-8'))
            out = [r for r in old if r.get('key') not in keys]
    for key in keys:
        # 先跑 idx 0 拿按钮清单
        p = subprocess.run([sys.executable, os.path.abspath(__file__), '--one', key, '0'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        line = next((l for l in p.stdout.splitlines() if l.startswith('@@SWEEP@@')), None)
        if not line:
            out.append({'key': key, 'error': 'no output', 'stderr': p.stderr[-500:]})
            continue
        first = json.loads(line[len('@@SWEEP@@'):])
        n = first.get('n_buttons', 0)
        out.append(first)
        for i in range(1, n):
            p = subprocess.run([sys.executable, os.path.abspath(__file__), '--one', key, str(i)],
                               capture_output=True, text=True, encoding='utf-8', errors='replace')
            line = next((l for l in p.stdout.splitlines() if l.startswith('@@SWEEP@@')), None)
            if line:
                out.append(json.loads(line[len('@@SWEEP@@'):]))
            else:
                out.append({'key': key, 'idx': i, 'error': 'no output'})

    path = os.path.join(ROOT, 'build_release', 'ui_review', 'button_sweep_pro.json')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('sweep records:', len(out), '->', path)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
