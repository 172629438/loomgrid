# -*- coding: utf-8 -*-
"""UI 审查截图采集（离屏 QML 走真实流程，逐窗口 grabWindow 存 PNG）。

用法：
    python tools/ui_review_shots.py pro
    python tools/ui_review_shots.py promax
    python tools/ui_review_shots.py pro --width 1366 --height 768 --scale 1.25
    python tools/ui_review_shots.py pro --set-size 1366x768   # 只看主窗尺寸

输出：
    build_release/ui_review/<app>/<name>.png
    build_release/ui_review/<app>/manifest.json （每张：文件 / 像素 / 窗口尺寸 / 说明）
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


# ─────────────────────────── 通用小工具 ───────────────────────────
def _fixtures():
    import _e2e_fixtures as fx
    return fx


class Shooter:
    def __init__(self, app, out_dir, tag=''):
        self.app = app
        self.out_dir = out_dir
        os.makedirs(out_dir, exist_ok=True)
        self.manifest = []
        self.tag = tag

    def save_window(self, w, name, note=''):
        """grab 一个 QQuickWindow。"""
        try:
            img = w.grabWindow()
        except Exception as e:  # noqa: BLE001
            self.manifest.append({'file': name, 'error': repr(e), 'note': note})
            return None
        if img.isNull():
            self.manifest.append({'file': name, 'error': 'null image', 'note': note})
            return None
        path = os.path.join(self.out_dir, name)
        img.save(path)
        rec = {
            'file': name, 'note': note,
            'px': [img.width(), img.height()],
            'win': [w.width(), w.height()] if hasattr(w, 'width') else None,
        }
        ctrl = collect_controls(w)
        if ctrl:
            rec['controls'] = ctrl
        self.manifest.append(rec)
        return path

    def find_top(self, title_sub, visible_only=True):
        for w in self.app.topLevelWindows():
            try:
                if visible_only and not w.isVisible():
                    continue
                if title_sub in str(w.title() or ''):
                    return w
            except Exception:  # noqa: BLE001
                pass
        return None

    def pump(self, n=15, dt=0.03):
        for _ in range(n):
            self.app.processEvents()
            time.sleep(dt)

    def dump(self, name='manifest.json'):
        path = os.path.join(self.out_dir, name)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(self.manifest, f, ensure_ascii=False, indent=2)
        return path


def collect_controls(w):
    """窗口里可见的「带文本控件」几何：cls/text/w/h（逻辑像素）。"""
    out = []
    try:
        kids = w.findChildren(QObject)
    except Exception:  # noqa: BLE001
        return out
    for o in kids:
        try:
            t = o.property('text')
            if t is None:
                continue
            t = str(t).strip()
            if not t:
                continue
            if o.property('visible') is not True:
                continue
            if o.property('enabled') is False:
                continue
            # 未打开的对话框里的子项 property('visible') 仍为 True（离屏实测）。
            # QQuickItem.isVisible() 会连祖先一起算，用来剔掉那些。
            try:
                if hasattr(o, 'isVisible') and not o.isVisible():
                    continue
            except Exception:  # noqa: BLE001
                pass
            ww = float(o.property('width') or 0)
            hh = float(o.property('height') or 0)
            if ww <= 0 or hh <= 0:
                continue
            cls = o.metaObject().className().split('_')[0]
            out.append({'cls': cls, 'text': t[:30], 'w': round(ww, 1), 'h': round(hh, 1)})
        except Exception:  # noqa: BLE001
            continue
    return out


def _click_text(win, text, exact=True, cls_prefix=None):
    """在 QQuickWindow 的子项里找 text 的可见按钮，QTest 真点击（场景坐标）。"""
    for o in win.findChildren(QObject):
        try:
            t = o.property('text')
            if t is None:
                continue
            if (str(t) == text) if exact else (text in str(t)):
                if o.property('visible') is not True or o.property('enabled') is False:
                    continue
                if cls_prefix:
                    cn = o.metaObject().className()
                    if not cn.startswith(cls_prefix):
                        continue
                p = o.mapToScene(QPointF(o.width() / 2.0, o.height() / 2.0))
                QTest.mouseClick(win, Qt.MouseButton.LeftButton,
                                 Qt.KeyboardModifier.NoModifier, p.toPoint())
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


def _find_child_visible(root, cls_sub, title=None):
    for o in root.findChildren(QObject):
        try:
            if o.property('visible') is not True:
                continue
            if cls_sub not in o.metaObject().className():
                continue
            if title is not None and str(o.property('title') or '') != title:
                continue
            return o
        except Exception:  # noqa: BLE001
            continue
    return None


# ─────────────────────────── Pro ───────────────────────────
def run_pro(app, out_dir, theme='deep', compact=False, palette=None):
    from e2e_pro import EngineBundle

    sh = Shooter(app, out_dir)
    tmp = tempfile.mkdtemp(prefix='lg_ui_review_pro_')
    outdir = os.path.join(tmp, 'out')
    os.makedirs(outdir, exist_ok=True)

    from services import config as _cfgmod
    _cfgmod.Config.FILE = os.path.join(tmp, 'column_mapping_config.json')
    _cfgmod.Config.BACKUP_DIR = os.path.join(tmp, 'config_backups')

    fx = _fixtures()
    case = fx.make_wide(tmp)
    mapping = case['mapping']

    bundle = EngineBundle()
    bridge = bundle.bridge
    if compact:
        bridge.setCompact(True)
        sh.pump(20)
    root = bundle.engine.rootObjects()[0]
    if theme == 'light':
        try:
            bridge.setTheme('light')
            sh.pump(20)
        except Exception:  # noqa: BLE001
            pass
    if palette:
        try:
            bridge.setPalette(palette)
            sh.pump(20)
        except Exception:  # noqa: BLE001
            pass

    req = {'token': None, 'kind': None, 'payload': None}
    notices = []
    try:
        bridge.preview.notice.connect(lambda t, m: notices.append((str(t), str(m))))
    except Exception:  # noqa: BLE001
        pass

    def on_dialog(token, kind, payload):
        req['token'], req['kind'], req['payload'] = token, kind, payload

    bridge.dialogRequested.connect(on_dialog)

    sh.pump(40)
    sh.save_window(root, 'pro_01_main_empty.png', '主窗口（启动态，空列表）')

    bridge.addFiles([case['path']])
    bridge.startWithOutput(outdir)

    done_mapping = done_preview = done_confirm = False
    t0 = time.time()
    while time.time() - t0 < 150:
        app.processEvents()
        st = bridge.state
        if st == 'mapping' and not done_mapping and req['kind'] == 'mapping':
            dlg = _find_child_visible(root, 'MappingDialog')
            if dlg is not None:
                sh.pump(20)
                sh.save_window(root, 'pro_02_mapping.png', '映射对话框（自动识别结果）')
                sheets = req['payload'].get('sheets') or ['Sheet1']
                bridge.answer(req['token'], {
                    'mapping': dict(mapping), 'sheet': sheets[0],
                    'apply_all_sheets': True, 'apply_all_files': False,
                })
                done_mapping = True
        if st == 'preview' and not done_preview:
            w = sh.find_top('负荷曲线预览与设置')
            if w is not None and bridge.preview.active:
                sh.pump(30)
                sh.save_window(w, 'pro_03_preview.png', '预览对话框（默认设置）')
                done_preview = True
                _pro_professional_pass(sh, app, bridge, root, notices)
                sh.pump(10)
                ok = _click_text(w, '生成图表')
                if not ok:
                    bridge.preview.finish(True)
        if st == 'confirm' and not done_confirm and bundle.export_confirm.totalCount > 0:
            w = sh.find_top('生成确认清单')
            if w is not None:
                sh.pump(20)
                sh.save_window(w, 'pro_05_export_confirm.png', '导出确认清单')
                done_confirm = True
                if not _click_text(w, '确定生成'):
                    from PySide6.QtCore import QMetaObject
                    QMetaObject.invokeMethod(w, 'acceptGeneration')
        if st in ('done', 'failed', 'cancelled'):
            break
        time.sleep(0.03)

    sh.pump(30)
    # 生成完成通知（root 窗口内的 Dialog）
    nd = None
    for o in root.findChildren(QObject):
        try:
            if o.property('visible') is True and str(o.property('title') or '') == '生成完成':
                nd = o
                break
        except Exception:  # noqa: BLE001
            pass
    if nd is not None:
        sh.save_window(root, 'pro_06_notice_done.png', '生成完成通知窗')
        for o in nd.findChildren(QObject):
            try:
                if o.property('text') == '关闭' and o.property('visible') is True:
                    p = o.mapToScene(QPointF(o.width() / 2.0, o.height() / 2.0))
                    QTest.mouseClick(root, Qt.MouseButton.LeftButton,
                                     Qt.KeyboardModifier.NoModifier, p.toPoint())
                    break
            except Exception:  # noqa: BLE001
                pass
        sh.pump(20)

    # 时段策略管理器（2026-12-27 Fluent 重构：主窗按钮已移除，入口在 工具 菜单）
    # → 直接调 StrategyManager 的 openManager()（与菜单项同一条路径）
    from PySide6.QtCore import QMetaObject
    sm = None
    for o in root.findChildren(QObject):
        try:
            if 'StrategyManager' in o.metaObject().className():
                sm = o
                break
        except Exception:  # noqa: BLE001
            pass
    if sm is not None:
        try:
            QMetaObject.invokeMethod(sm, 'openManager')
        except Exception:  # noqa: BLE001
            pass
        sh.pump(30)
        w = sh.find_top('充放时段策略管理')
        if w is not None:
            sh.save_window(w, 'pro_07_strategy_manager.png', '充放时段策略管理')
            _click_text(w, '关闭')
            sh.pump(10)

    man = sh.dump()
    print('pro shots: %d -> %s  manifest %s' % (len(sh.manifest), out_dir, man))
    try:
        bundle.close()
    except Exception:  # noqa: BLE001
        pass
    return sh.manifest


def _pro_professional_pass(sh, app, bridge, root, notices=None):
    """预览态 → 专业模式 chooser → ProfessionalWindow → 负荷模拟 / 光伏返送详情对话框。

    注意时序：chooser 是嵌套 QEventLoop（ProfessionalFlow.choose 里 loop.exec()）。
    timer 回调里点「进入分析」只是 emit finished → loop.quit()，choose 要等回调返回后
    才继续 → create_window → show。所以 ProfessionalWindow 的抓图必须放在
    command() 返回之后，不能放在 timer 回调里。
    """
    from PySide6.QtCore import QTimer

    state = {'entered': False}

    def _handle():
        win = sh.find_top('选择专业分析模式')
        if win is None:
            sh.manifest.append({'file': 'pro_04a_professional_mode.png',
                                'error': 'chooser window not found'})
            return
        sh.pump(10)
        sh.save_window(win, 'pro_04a_professional_mode.png', '专业分析模式选择窗')
        # 选项 B（纯光伏消纳）——夹具没有省份策略，A 会被 mode_errors 拦
        ok_opt = _click_text(win, '纯光伏消纳')
        if not ok_opt or str(win.property('selected')) != 'B':
            try:
                win.setProperty('selected', 'B')
            except Exception:  # noqa: BLE001
                pass
        sh.pump(15)
        state['entered'] = _click_text(win, '进入分析')
        if not state['entered']:
            sh.manifest.append({'file': 'pro_04b_professional_window.png',
                                'error': 'enter analysis click failed'})

    QTimer.singleShot(600, _handle)
    try:
        bridge.preview.command('professional', {})
    except Exception as e:  # noqa: BLE001
        sh.manifest.append({'file': 'pro_04a_professional_mode.png', 'error': repr(e)})
        return
    if not state['entered']:
        return
    sh.pump(40)
    pw = sh.find_top('专业分析 - 模式')
    if pw is None:
        sh.manifest.append({'file': 'pro_04b_professional_window.png',
                            'error': 'ProfessionalWindow not created',
                            'notices': list(notices or [])[-5:]})
        return
    sh.pump(40)
    sh.save_window(pw, 'pro_04b_professional_window.png', '专业分析窗口（模式 B）')
    # Tab: 每日详情 / 空间预览
    if _click_text(pw, '每日详情'):
        sh.pump(30)
        sh.save_window(pw, 'pro_04c_professional_daily.png', '专业分析 每日详情 tab')
    if _click_text(pw, '空间预览'):
        sh.pump(30)
        sh.save_window(pw, 'pro_04d_professional_space.png', '专业分析 空间预览 tab')
    _click_text(pw, '月度汇总')
    sh.pump(10)
    # 负荷模拟对话框
    if _click_text(pw, '负荷模拟'):
        sh.pump(30)
        sh.save_window(pw, 'pro_04e_simulation_dialog.png', '负荷模拟配置对话框')
        _click_text(pw, '取消')
        sh.pump(15)
    # 光伏返送详情
    if _click_text(pw, '光伏返送详情'):
        sh.pump(30)
        sh.save_window(pw, 'pro_04f_pv_feedback_dialog.png', '光伏返送详情对话框')
        _click_text(pw, '确定')
        sh.pump(15)
    _click_text(pw, '关闭')
    sh.pump(30)


def _install_fonts(app):
    """离屏平台没有字体后端 → 中文全是豆腐块。注册系统字体 + 设默认族。"""
    from PySide6.QtGui import QFont, QFontDatabase
    for f in (r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\msyhbd.ttc',
              r'C:\Windows\Fonts\simhei.ttf', r'C:\Windows\Fonts\simsun.ttc',
              r'C:\Windows\Fonts\seguiemj.ttf'):
        if os.path.exists(f):
            try:
                QFontDatabase.addApplicationFont(f)
            except Exception:  # noqa: BLE001
                pass
    try:
        app.setFont(QFont('Microsoft YaHei', 10))
    except Exception:  # noqa: BLE001
        pass


# ─────────────────────────── 入口 ───────────────────────────
def main(argv):
    args = argv[1:]
    if not args:
        print(__doc__)
        return 2
    which = args[0]
    theme = 'deep'
    if '--theme' in args:
        theme = args[args.index('--theme') + 1]
    suffix = '' if theme == 'deep' else '_' + theme
    compact = '--compact' in args
    if compact:
        suffix += '_compact'
    palette = ''
    if '--palette' in args:
        palette = args[args.index('--palette') + 1]
    if palette and palette != 'obsidian':
        suffix += '_' + palette
    out_dir = os.path.join(ROOT, 'build_release', 'ui_review', which + suffix)
    if '--out' in args:
        out_dir = args[args.index('--out') + 1]

    app = QGuiApplication.instance() or QGuiApplication([])
    _install_fonts(app)

    if which == 'pro':
        m = run_pro(app, out_dir, theme, compact, palette)
    elif which == 'promax':
        import ui_review_shots_promax as pm
        m = pm.run(app, out_dir, theme, compact, palette)
    else:
        print('unknown app:', which)
        return 2

    ok = [x for x in m if 'error' not in x]
    bad = [x for x in m if 'error' in x]
    print('shots ok=%d err=%d' % (len(ok), len(bad)))
    for x in bad:
        print('  ERR', x.get('file'), x.get('error'))
    return 0 if not bad else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
