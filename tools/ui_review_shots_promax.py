# -*- coding: utf-8 -*-
"""Pro Max 的 UI 审查截图（离屏 QML，被 tools/ui_review_shots.py promax 调用）。

与 e2e_promax 同一套 EngineBundle。走一遍 normal 流程：
主窗 → 欢迎页 → 映射 → 预览（4 页签）→ 专业分析窗口 → 4 个 auxiliary → 生成确认 → 生成完成。

Pro Max 的窗口系统：MappingDialog / ExportConfirmDialog 是 RunPanelWindow（独立
ApplicationWindow，title 前缀「配置字段映射」「生成确认清单」）；PreviewDialog /
ProfessionalWindow 是 ApplicationWindow；auxiliary 4 件是 auxiliary/AuxiliaryWindow。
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

from PySide6.QtCore import QObject  # noqa: E402


def _apply_mapping_truth(mp, m):
    """把 fixture 真值映射填进 MappingBridge（同 e2e_promax.Scenario）。"""
    fmt = m.get('format_type', 'long')
    mp.setFormat(fmt)
    mp.setField('date', m.get('date_col') or '')
    if m.get('time_col'):
        mp.setField('time', m['time_col'])
    if m.get('asset_col'):
        mp.setField('asset', m['asset_col'])
    loads = m.get('load_col') or []
    if isinstance(loads, str):
        loads = [loads]
    if fmt == 'long':
        if loads:
            mp.setField('load', loads[0])
    else:
        for c in loads:
            mp.toggleLoad(c, True)


def _find_dialog_by_title(root, prefix):
    for o in root.findChildren(QObject):
        try:
            if o.property('visible') is True and str(o.property('title') or '').startswith(prefix):
                return o
        except Exception:  # noqa: BLE001
            continue
    return None


class _Bundle:
    """生产同款装配：AppBridge(services=build_app_services()) —— e2e_promax 的 EngineBundle
    没传 services，预览渲染会因 core.models.PlotOptions 没有 fit 参数而报「渲染错误」。
    截图要照生产真实状态，所以这里用 build_app_services()。"""

    def __init__(self, config_path, theme='deep', palette=None):
        from PySide6.QtCore import QUrl
        from PySide6.QtQml import QQmlApplicationEngine
        from lgui.theme import theme_map
        from pro_max.bridge.app import AppBridge
        from pro_max.app_services import build_app_services
        from pro_max.imaging.provider import PreviewImageProvider
        from pro_max.bridge.strategy_bridge import install_strategy_bridge
        from services.config import Config as _StrategyConfig
        from core.timegrid import parse_flexible_time, _fmt_hour, _valid_periods
        from core.models import PeriodType
        from pro_max.analysis.tariff_data import PROVINCE_TARIFF_DB

        self.bridge = AppBridge(services=build_app_services(), version='0.4 Beta',
                                config_path=config_path)
        self.engine = QQmlApplicationEngine()
        ctx = self.engine.rootContext()
        ctx.setContextProperty('app', self.bridge)
        ctx.setContextProperty('theme', theme_map(theme))
        self.engine.addImageProvider(PreviewImageProvider.NAME,
                                     self.bridge.image_provider())
        strategy_cfg = _StrategyConfig()
        install_strategy_bridge(
            self.engine, strategy_cfg,
            parse_flexible_time=parse_flexible_time, fmt_hour=_fmt_hour,
            valid_periods=_valid_periods, period_type=PeriodType,
            tariff_db=PROVINCE_TARIFF_DB)

        self.warnings = []
        self.engine.warnings.connect(
            lambda ws: [self.warnings.append(x.toString()) for x in ws])
        self.engine.load(QUrl.fromLocalFile(
            os.path.join(ROOT, 'pro_max', 'qml', 'Main.qml')))
        if not self.engine.rootObjects():
            raise RuntimeError('Main.qml 加载失败: ' + '; '.join(self.warnings[:3]))
        self.bridge.attach_engine(self.engine)
        try:
            self.bridge.setTheme(theme)
        except Exception:  # noqa: BLE001
            pass
        if palette:
            try:
                self.bridge.setPalette(palette)
            except Exception:  # noqa: BLE001
                pass

    def close(self):
        try:
            self.bridge.preview.stop()
        except Exception:  # noqa: BLE001
            pass
        del self.engine


def run(app, out_dir, theme='deep', compact=False, palette=None):
    from ui_review_shots import Shooter, _click_text, _fixtures

    sh = Shooter(app, out_dir)
    tmp = tempfile.mkdtemp(prefix='lg_ui_review_pmax_')
    outdir = os.path.join(tmp, 'out')
    os.makedirs(outdir, exist_ok=True)
    config_path = os.path.join(tmp, 'pro_max_config.json')

    fx = _fixtures()
    case = fx.make_wide(tmp)
    mapping = case['mapping']

    bundle = _Bundle(config_path, theme, palette)
    b = bundle.bridge
    if compact:
        b.setDensityMode(1)
    root = bundle.engine.rootObjects()[0]
    logs = []
    try:
        b.logLine.connect(logs.append)
    except Exception:  # noqa: BLE001
        pass
    try:
        b.preview.message.connect(lambda k, t: print('PREVIEW MSG', k, t, flush=True))
    except Exception:  # noqa: BLE001
        pass
    try:
        b.preview.notify.connect(lambda k, t: print('PREVIEW NOTIFY', k, t, flush=True))
    except Exception:  # noqa: BLE001
        pass
    try:
        b.question.connect(lambda token, title, text, yes: b.respond(int(token), True))
    except Exception:  # noqa: BLE001
        pass

    sh.pump(60)

    # 欢迎页（若显示）—— 2026-12-27 C9 后它是窗口内 Popup（不再是有 title 的独立窗），
    # 用欢迎标题文本找它。
    wd = _find_dialog_by_title(root, '欢迎使用')
    if wd is None:
        for o in root.findChildren(QObject):
            try:
                if (o.property('visible') is True
                        and str(o.property('text') or '') == '开始使用 LoomGrid Pro Max'):
                    wd = o
                    break
            except Exception:  # noqa: BLE001
                continue
    if wd is not None:
        sh.save_window(root, 'pro_max_00_welcome.png', '欢迎页')
        if not _click_text(root, '进入工作台'):
            _click_text(root, '关闭引导')
        sh.pump(30)

    sh.save_window(root, 'pro_max_01_main_empty.png', '主窗口（空列表）')

    b.addFiles([case['path']])
    t0 = time.time()
    while time.time() - t0 < 20:
        app.processEvents()
        if len(b.files or []) >= 1 and not b.busy:
            break
        time.sleep(0.05)
    b.startWithOutput(outdir)

    seen = set()
    sc_post_preview = None
    t0 = time.time()
    while time.time() - t0 < 200:
        app.processEvents()
        st = b.state
        pd = getattr(b, '_pending_dialog', None) or {}
        kind = pd.get('kind') if isinstance(pd, dict) else None
        if (sc_post_preview is not None and st == 'preview'
                and time.time() - sc_post_preview > 40):
            print('stuck at preview after pass; busy=%s active=%s' % (
                getattr(b.preview, 'busy', '?'), getattr(b.preview, 'active', '?')),
                flush=True)
            print('logs tail:', logs[-8:], flush=True)
            break

        if kind == 'mapping' and 'mapping' not in seen:
            mp = b.runDialogs.mappingPanel
            try:
                ready = bool(mp.state.get('ready'))
            except Exception:  # noqa: BLE001
                ready = False
            w = sh.find_top('配置字段映射')
            if ready and w is not None:
                seen.add('mapping')
                sh.pump(20)
                sh.save_window(w, 'pro_max_02_mapping.png', '字段映射对话框（自动识别）')
                _apply_mapping_truth(mp, mapping)
                sh.pump(10)
                if not _click_text(w, '确认'):
                    mp.confirm()
                sh.pump(10)

        if st == 'preview' and 'preview' not in seen:
            w = sh.find_top('负荷曲线预览与设置')
            if w is not None and b.preview.active and not b.preview.busy:
                seen.add('preview')
                _pmax_preview_pass(sh, app, b, w)
                sh.pump(20)
                try:
                    print('toplevel after pass:',
                          [(str(x.title() or '')[:24], bool(x.isVisible()),
                            bool(x.property('enabled')) if x.property('enabled') is not None else None)
                           for x in app.topLevelWindows()], flush=True)
                except Exception:  # noqa: BLE001
                    pass
                print('after preview pass: state=%s active=%s busy=%s' % (
                    b.state, getattr(b.preview, 'active', '?'),
                    getattr(b.preview, 'busy', '?')), flush=True)
                clicked = _click_text(w, '生成图表')
                print('clicked 生成图表 ->', clicked, flush=True)
                if clicked:
                    for _ in range(30):
                        app.processEvents()
                        time.sleep(0.05)
                        if b.state != 'preview':
                            break
                if b.state == 'preview':
                    print('click 后仍 preview → 直调 finish()', flush=True)
                    b.preview.finish()
                    sh.pump(40)
                    print('after finish: state=%s busy=%s active=%s' % (
                        b.state, b.preview.busy, b.preview.active), flush=True)
                sc_post_preview = time.time()

        if kind == 'export_confirm' and 'confirm' not in seen:
            w = sh.find_top('生成确认清单')
            if w is not None:
                seen.add('confirm')
                sh.pump(20)
                sh.save_window(w, 'pro_max_06_export_confirm.png', '生成确认清单')
                if not _click_text(w, '确定生成'):
                    b.runDialogs.exportPanel.confirm()

        if st in ('done', 'failed', 'cancelled'):
            break
        time.sleep(0.03)

    print('loop end: state=%s kind=%s seen=%s' % (st, kind, sorted(seen)), flush=True)
    sh.pump(30)
    # 生成完成 / 未生成结果对话框
    res = _find_dialog_by_title(root, '生成完成')
    if res is None:
        res = _find_dialog_by_title(root, '未生成图表')
    if res is not None:
        sh.save_window(root, 'pro_max_07_result_done.png', '生成完成结果窗')
        for o in res.findChildren(QObject):
            try:
                if o.property('text') in ('关闭', '确定', '好的') and o.property('visible') is True:
                    from PySide6.QtCore import QPointF, Qt
                    from PySide6.QtTest import QTest
                    p = o.mapToScene(QPointF(o.width() / 2.0, o.height() / 2.0))
                    QTest.mouseClick(root, Qt.MouseButton.LeftButton,
                                     Qt.KeyboardModifier.NoModifier, p.toPoint())
                    break
            except Exception:  # noqa: BLE001
                pass
        sh.pump(20)

    man = sh.dump()
    print('promax shots: %d -> %s manifest %s' % (len(sh.manifest), out_dir, man))
    try:
        bundle.close()
    except Exception:  # noqa: BLE001
        pass
    return sh.manifest


def _pmax_preview_pass(sh, app, b, w):
    """预览窗口：4 个页签截图 → 专业分析窗口 → auxiliary 对话框 → 策略管理。"""
    from ui_review_shots import _click_text

    sh.pump(30)
    # offscreen 平台屏幕 800×800 → 预览窗口被钳到 796×796；拉回设计尺寸再抓。
    try:
        w.setProperty('width', 1400)
        w.setProperty('height', 900)
        sh.pump(20)
    except Exception:  # noqa: BLE001
        pass
    # 2026-12-27 C12 重构：宽屏才默认展开右侧设置栏（layoutBand===3）；
    # 之前没展开时 4 个页签截图会一模一样。直接把它打开。
    try:
        w.setProperty('navigationRequested', True)
        w.setProperty('settingsRequested', True)
    except Exception:  # noqa: BLE001
        pass
    sh.pump(20)
    sh.save_window(w, 'pro_max_03_preview_data.png', '预览对话框 · 数据页')
    for idx, tag in ((1, 'curve'), (2, 'strategy'), (3, 'output')):
        try:
            w.setProperty('currentTab', idx)
        except Exception:  # noqa: BLE001
            pass
        sh.pump(25)
        sh.save_window(w, 'pro_max_03_preview_%s.png' % tag, '预览对话框 · %s 页' % tag)
    try:
        w.setProperty('currentTab', 0)
    except Exception:  # noqa: BLE001
        pass
    sh.pump(15)

    # ---- 专业分析窗口（模式 B）----
    try:
        b.preview.openProfessional('B')
    except Exception as e:  # noqa: BLE001
        sh.manifest.append({'file': 'pro_max_04_professional.png', 'error': repr(e)})
        return
    pw = None
    t0 = time.time()
    while time.time() - t0 < 30:
        app.processEvents()
        pw = sh.find_top('专业分析')
        if pw is not None:
            break
        time.sleep(0.05)
    if pw is None:
        sh.manifest.append({'file': 'pro_max_04_professional.png',
                            'error': 'ProfessionalWindow not found'})
        return
    sh.pump(60)
    sh.save_window(pw, 'pro_max_04_professional.png', '专业分析窗口（模式 B）')

    # ---- auxiliary 4 件 ----
    pb = None
    try:
        pb = b.preview.professional
    except Exception:  # noqa: BLE001
        pass
    if pb is not None:
        aux = pb.auxiliary
        aux_errors = []
        try:
            aux.errorOccurred.connect(lambda m: aux_errors.append(str(m)))
        except Exception:  # noqa: BLE001
            pass
        for opener, title_sub, fname, note in (
                ('openSimulation', '负荷模拟配置', 'pro_max_05a_aux_simulation.png', 'aux · 负荷模拟配置'),
                ('openFeedback', '光伏返送详情', 'pro_max_05b_aux_pvfeedback.png', 'aux · 光伏返送详情'),
                ('openMode', '选择专业分析模式', 'pro_max_05c_aux_mode.png', 'aux · 专业模式选择')):
            try:
                getattr(aux, opener)()
            except Exception as e:  # noqa: BLE001
                sh.manifest.append({'file': fname, 'error': repr(e)})
                continue
            ww = None
            t0 = time.time()
            while time.time() - t0 < 8:
                app.processEvents()
                ww = sh.find_top(title_sub)
                if ww is not None and not ww.property('visible') is False:
                    break
                time.sleep(0.05)
            if ww is not None:
                sh.pump(15)
                sh.save_window(ww, fname, note)
            else:
                sh.manifest.append({'file': fname, 'error': 'window not found',
                                    'aux_errors': list(aux_errors)[-3:]})
            try:
                aux.closeActive()
            except Exception:  # noqa: BLE001
                pass
            sh.pump(20)
        # match 对话框（需要 PV 月列表；构造一个最小 model 走 present_match）
        try:
            from pro_max.model.dialog_models import PVMonthMatchModel
            mdl = PVMonthMatchModel(['2026-07'], ['2026-07'])
            ok = aux.present_match(mdl)
            if ok:
                ww = None
                t0 = time.time()
                while time.time() - t0 < 8:
                    app.processEvents()
                    ww = sh.find_top('光伏数据月份匹配')
                    if ww is not None:
                        break
                    time.sleep(0.05)
                if ww is not None:
                    sh.pump(15)
                    sh.save_window(ww, 'pro_max_05d_aux_match.png', 'aux · 光伏数据月份匹配')
                else:
                    sh.manifest.append({'file': 'pro_max_05d_aux_match.png',
                                        'error': 'window not found'})
                aux.closeActive()
                sh.pump(20)
            else:
                sh.manifest.append({'file': 'pro_max_05d_aux_match.png',
                                    'error': 'present_match returned false'})
        except Exception as e:  # noqa: BLE001
            sh.manifest.append({'file': 'pro_max_05d_aux_match.png', 'error': repr(e)})

    # ---- 关专业分析窗口 ----
    if not _click_text(pw, '关闭'):
        try:
            pw.close()
        except Exception:  # noqa: BLE001
            pass
    sh.pump(30)

    # ---- 充放电策略管理（PreviewDialog 里的按钮）----
    # 2026-12-27 Fluent 重构：该按钮只在「策略」页签（currentTab==2）显示 → 先切页签
    try:
        if not w.property('visible'):
            w.show()
            sh.pump(15)
    except Exception:  # noqa: BLE001
        pass
    try:
        w.setProperty('currentTab', 2)
    except Exception:  # noqa: BLE001
        pass
    sh.pump(15)
    sm = None
    for _o in w.findChildren(QObject):
        try:
            if 'StrategyManager' in _o.metaObject().className():
                sm = _o
                break
        except Exception:  # noqa: BLE001
            continue
    opened = _click_text(w, '充放电策略管理')
    if not opened:
        # fallback（2026-12-27 重构后按钮在页签内、可能要 b.active 才 enabled）：
        # 直接调 PreviewDialog 里的 StrategyManager.openManager()
        from PySide6.QtCore import QMetaObject

        for o in w.findChildren(QObject):
            try:
                if 'StrategyManager' in o.metaObject().className():
                    sm = o
                    break
            except Exception:  # noqa: BLE001
                continue
        if sm is not None:
            try:
                _ok = QMetaObject.invokeMethod(sm, 'openManager')
                print('DBG invokeMethod openManager ->', _ok, flush=True)
                opened = True
            except Exception as _e:  # noqa: BLE001
                print('DBG invokeMethod err', repr(_e), flush=True)
                pass
    if opened:
        sw = None
        t0 = time.time()
        while time.time() - t0 < 8:
            app.processEvents()
            sw = sh.find_top('充放时段策略管理')
            if sw is not None:
                break
            time.sleep(0.05)
        if sw is None and sm is not None:
            # 点击没打开（或只找到对象但模拟点击没生效）→ 直接调 openManager()
            try:
                from PySide6.QtCore import QMetaObject as _QMO

                _QMO.invokeMethod(sm, 'openManager')
                sh.pump(25)
                sw = sh.find_top('充放时段策略管理')
            except Exception:  # noqa: BLE001
                pass
        if sw is not None:
            sh.pump(20)
            sh.save_window(sw, 'pro_max_05e_strategy_manager.png', '充放时段策略管理')
            _click_text(sw, '关闭')
            if _click_text(sw, '取消'):
                pass
            sh.pump(15)
            # 取消那一下没命中（窗里还有别的同名控件/模态残留）→ 窗口还开着，
            # 会挡住预览窗点击（已见：after pass 后「充放时段策略管理」仍 visible=True，
            # 紧接着点「生成图表」无效）。这里把它关干净。
            try:
                if bool(sw.property('visible')):
                    sw.close()
                    sh.pump(15)
            except Exception:  # noqa: BLE001
                pass
            if bool(sw.property('visible')):
                sh.manifest.append({'file': 'pro_max_05e_strategy_manager.png',
                                    'error': 'strategy manager still visible after close'})


if __name__ == '__main__':
    print('use: python tools/ui_review_shots.py promax')
