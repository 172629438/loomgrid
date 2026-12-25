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
    """在 dlg 里找 text 的可见可用按钮并 QTest 真点。

    QTest.mouseClick 只接受 QWindow/QWidget；QML 控件是 QQuickItem，
    所以用它的 window() 发事件（场景坐标）。传 dlg 本身会直接 TypeError
    并被外层的 except 吃掉——之前「点不成」的根因。
    """
    for o in dlg.findChildren(QObject):
        try:
            if (o.property('text') == text and o.property('visible') is True
                    and o.property('enabled') is not False):
                p = o.mapToScene(QPointF(o.width() / 2.0, o.height() / 2.0))
                window = o.window() if hasattr(o, 'window') else None
                if window is None:
                    continue
                QTest.mouseClick(window, Qt.MouseButton.LeftButton,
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
    notice_log = []
    try:
        bridge.preview.notice.connect(lambda t, m: notice_log.append((str(t), str(m))))
    except Exception:
        pass
    bridge.addFiles([case['path']])
    bridge.startWithOutput(outdir)

    records = []
    done = set()

    def _win_title(w):
        try:
            return str(w.title() or '')
        except Exception:
            return ''

    def _titled_windows(prefix):
        out = []
        for w in app.topLevelWindows():
            try:
                if w.property('visible') and _win_title(w).startswith(prefix):
                    out.append(w)
            except Exception:
                pass
        return out

    def _handle_pro_mode():
        """PreviewDialog 点「专业模式」后进入 choose() 的嵌套事件循环，由本回调在循环内操作。"""
        wins = _titled_windows('选择专业分析模式')
        if not wins:
            titles = []
            for w in app.topLevelWindows():
                try:
                    titles.append((_win_title(w), bool(w.property('visible'))))
                except Exception:
                    pass
            records.append({'dialog': 'ProfessionalModeDialog', 'error': 'window not found',
                            'top_level': titles})
            return
        win = wins[0]
        btns = _button_list(win)
        # 夹具没有省份策略与容量线，模式 A 会被 mode_errors 拦住；点选项 B（纯光伏消纳）
        ok_opt = _click(win, '纯光伏消纳')
        if not ok_opt:
            # Repeater 的 delegate Text 没被 _button_list 枚举到（visible 读取异常），
            # 直接用窗口的 selected 属性选 B。
            try:
                win.setProperty('selected', 'B')
                ok_opt = str(win.property('selected')) == 'B'
            except Exception:
                ok_opt = False
        for _ in range(10):
            app.processEvents()
        ok_enter = _click(win, '进入分析')
        records.append({'dialog': 'ProfessionalModeDialog', 'buttons': btns,
                        'clicked': '纯光伏消纳 → 进入分析', 'ok': ok_enter,
                        'option_ok': ok_opt})
        if not ok_enter:
            still = _titled_windows('选择专业分析模式')
            if still:
                _click(still[0], '取消')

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
                if 'preview_pro' not in done and 'pro' not in os.environ.get('LG_AUDIT_SKIP', ''):
                    done.add('preview_pro')
                    from PySide6.QtCore import QTimer
                    QTimer.singleShot(800, _handle_pro_mode)
                    # PreviewDialog 的「专业模式」按钮在离屏窗口下 QTest 命中不到（在滚动区外），
                    # 走它 onClicked 调的同一入口 bridge.command('professional') 打开 chooser。
                    ok_pro = False
                    try:
                        bridge.preview.command('professional', {})
                        ok_pro = True
                    except Exception as exc:
                        records.append({'dialog': 'ProfessionalModeDialog', 'error': repr(exc)})
                    records.append({'dialog': 'PreviewDialog',
                                    'clicked': "command('professional')", 'ok': ok_pro})
                    # command 返回时 chooser 已关、ProfessionalWindow 已创建（探针实测）；
                    # 要立即枚举并点「关闭」——再等下去点「确定」会把预览会话关掉，窗口也跟着没。
                    if ok_pro:
                        pws = _titled_windows('专业分析 - 模式')
                        if pws:
                            pwin = pws[0]
                            pbtns = _button_list(pwin)
                            ok_close = _click(pwin, '关闭')
                            records.append({'dialog': 'ProfessionalWindow', 'buttons': pbtns,
                                            'clicked': '关闭', 'ok': ok_close})
                            for _ in range(30):
                                app.processEvents()
                        else:
                            records.append({'dialog': 'ProfessionalWindow',
                                            'error': 'not created',
                                            'notices': notice_log[-4:]})
                    for _ in range(20):
                        app.processEvents()
                ok = _click(dlg, '生成图表')
                if ok:
                    records.append({'dialog': 'PreviewDialog', 'buttons': btns,
                                    'clicked': '生成图表', 'ok': ok})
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

    # 2026-12-26 G-06：tools 接线修好后（pro/qml/Main.qml 的 toolsBridge），生成完成会真的
    # 弹出通知窗（noticeDialog，模态，title「生成完成」）。不关掉它，后面「时段策略」的
    # 按钮点击会被模态层挡掉 → StrategyManager 记录不到 → walkthrough 的 dialog 数不足。
    try:
        notice_dlg = None
        for _ in range(40):
            app.processEvents()
            time.sleep(0.05)
            for o in root.findChildren(QObject):
                try:
                    if (o.property('visible') is True
                            and str(o.property('title') or '') == '生成完成'):
                        notice_dlg = o
                        break
                except Exception:
                    pass
            if notice_dlg is not None:
                break
        if notice_dlg is not None:
            nbtns = _button_list(notice_dlg)
            ok_notice_close = _click(notice_dlg, '关闭')
            for _ in range(30):
                app.processEvents()
            records.append({'dialog': 'NoticeDialog(生成完成)', 'buttons': nbtns,
                            'clicked': '关闭', 'ok': ok_notice_close})
    except Exception as e:
        records.append({'dialog': 'NoticeDialog(生成完成)', 'error': repr(e)})

    # 时段策略管理器（从主窗按钮点开）→ 添加策略组 → 新窗 → 取消 → 关闭
    try:
        if 'strat' in os.environ.get('LG_AUDIT_SKIP', ''):
            raise RuntimeError('skip strat (env)')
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
            QTest.mouseClick(btn.window() or root, Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier, p.toPoint())
            for _ in range(30):
                app.processEvents()
            sm = find_dlg(root, 'StrategyManager')
            if sm is not None:
                btns = _button_list(sm)

                # 先点第一个省份节点（不选省份直接点「添加策略组」-> beginGroup 报「省份已不存在」）
                try:
                    tree_list = bridge.strategy.property('tree') or []
                except Exception:
                    tree_list = []
                print('DEBUG tree', type(tree_list).__name__, len(tree_list),
                      repr(tree_list[:1])[:200])
                prov_name = ''
                if tree_list and isinstance(tree_list[0], dict):
                    prov_name = str(tree_list[0].get('name', ''))
                elif tree_list:
                    try:
                        prov_name = str(tree_list[0]['name'])
                    except Exception:
                        prov_name = ''
                ok_prov = _click(sm, prov_name) if prov_name else False
                for _ in range(20):
                    app.processEvents()

                # 真点「添加策略组」→ 等「新建策略组」子窗
                ok_add = _click(sm, '添加策略组')
                for _ in range(40):
                    app.processEvents()
                    time.sleep(0.02)
                records.append({'dialog': 'StrategyManager', 'buttons': btns,
                                'clicked_province': prov_name, 'province_ok': ok_prov,
                                'clicked': '添加策略组', 'ok': ok_add})

                grp = None
                for pool in (root, sm):
                    for o in pool.findChildren(QObject):
                        try:
                            if (o.property('title') == '新建策略组'
                                    and o.property('visible') is True):
                                grp = o
                                break
                        except Exception:
                            pass
                    if grp is not None:
                        break

                if grp is not None:
                    gbtns = _button_list(grp)
                    ok_cancel = _click(grp, '取消')
                    for _ in range(30):
                        app.processEvents()
                    records.append({'dialog': 'GroupEditor(新建策略组)',
                                    'buttons': gbtns, 'clicked': '取消', 'ok': ok_cancel})

                ok_close = _click(sm, '关闭')
                for _ in range(20):
                    app.processEvents()
                records.append({'dialog': 'StrategyManager', 'clicked': '关闭',
                                'ok': ok_close})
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

    # 离屏退出崩（0xC0000409/0xC0000005）已修：GPT 方案——
    # ProfessionalFlow._live 保活、window.destroyed→bridge.deleteLater、close() 里 sendPostedEvents(DeferredDelete) 排空。
    try:
        bundle.close()
    except Exception:
        pass

    return 0


if __name__ == '__main__':
    raise SystemExit(main())
