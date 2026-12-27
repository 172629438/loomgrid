# -*- coding: utf-8 -*-
"""LoomGrid Pro 端到端深度测试（离屏 QML，真链路）。

每个场景都从 addFiles → 状态机 → mapping → preview → confirm → generating → done
整条链路走一遍（与 `python -m pro` 用的是同一套 bridge / QML），并对产物做断言：

  - 状态序列按预期顺序出现
  - 输出目录里真有图片与报告
  - PNG 能解码且尺寸合理
  - 报告里的「成功 N / 失败 0」与生成数量一致

用法：
    python tools/e2e_pro.py              # 全部场景
    python tools/e2e_pro.py normal       # 只跑一个场景

场景：
    normal   宽表 → 映射 → 预览 → 导出确认 → 生成 → 报告
    resume   导出确认里「返回预览」→ 再确认 → 生成
    quick    快速模式（跳过预览，仍走导出确认）
    cancel   预览里取消 → cancelled，不应有产物
    batch    两份文件（宽表 + 长表）批量 → 两张图
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_CONTROLS_STYLE', 'Basic')

from PySide6.QtCore import QObject, QMetaObject, QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

TIMEOUT_SEC = float(os.environ.get('LG_E2E_TIMEOUT', '120'))


def _fixtures():
    tests_dir = os.path.join(ROOT, 'tests')
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    import _e2e_fixtures as fx
    return fx


class EngineBundle:
    """一次完整的 Pro 运行环境：QML 引擎 + bridge + 全部上下文属性。"""

    def __init__(self):
        from lgui.theme import theme_map
        from pro.bridge.preview_app import PreviewAppBridge
        from pro.bridge.preview_services_native import NativePreviewServices
        from pro.bridge.export_confirm import ExportConfirmBridge
        from pro.bridge.main_window import MainWindowTools
        from plotting.naming import generate_filename, _sanitize_name
        from services.config import _validate_config_schema
        from pro.imaging.provider import PreviewImageProvider

        self.services = NativePreviewServices()
        self.bridge = PreviewAppBridge(services=self.services)
        self.engine = QQmlApplicationEngine()
        self.bridge.attach_engine(self.engine)
        # 专业分析块（ProfessionalFlow）—— pro/app.py 入口里同样绑定；不绑会报
        # 「专业分析窗口服务尚未初始化」（e2e 之前没走到专业模式）
        from pro.bridge.professional_flow import ProfessionalFlow
        self.professional_flow = ProfessionalFlow(self.engine)
        self.services.bind_professional_flow(self.professional_flow)
        ctx = self.engine.rootContext()
        ctx.setContextProperty('app', self.bridge)
        ctx.setContextProperty('theme', theme_map('deep'))
        self.export_confirm = ExportConfirmBridge(
            generate_filename, _sanitize_name, parent=self.engine)
        ctx.setContextProperty('exportConfirm', self.export_confirm)
        self.tools = MainWindowTools(
            self.services.cfg, app_name='LoomGrid Pro', version='0.2',
            validate_schema=_validate_config_schema, parent=self.bridge)
        ctx.setContextProperty('tools', self.tools)
        # 完成页：与 pro/app.py 同款的接线（app.finished → tools.notify_generation_finished）
        self.bridge.finished.connect(self._notify_generation_finished)
        self.engine.addImageProvider(
            PreviewImageProvider.NAME, self.bridge.image_provider())
        self.warnings = []
        self.engine.warnings.connect(
            lambda ws: [self.warnings.append(x.toString()) for x in ws])
        self.engine.load(
            QUrl.fromLocalFile(os.path.join(ROOT, 'pro', 'qml', 'Main.qml')))
        if not self.engine.rootObjects():
            raise RuntimeError('Main.qml 加载失败: ' + '; '.join(self.warnings[:3]))

    def _notify_generation_finished(self, result):
        d = result if isinstance(result, dict) else {}
        self.tools.notify_generation_finished(
            paths=list(d.get('paths') or []),
            failed=list(d.get('failed') or []),
            output_dir=str(d.get('output_dir') or ''),
            report_path=d.get('report') or None,
            can_return_preview=False,
        )

    def close(self):
        from PySide6.QtCore import QCoreApplication, QEvent

        def _drain():
            # 离屏脚本没有主事件循环，deleteLater 的 DeferredDelete 不会自己跑；
            # 手动排空（sendPostedEvents，不是 processEvents）。
            try:
                QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            except Exception:
                pass

        try:
            self.professional_flow.close()
        except Exception:
            pass

        _drain()
        _drain()

        try:
            self.bridge.shutdown_preview()
        except Exception:
            pass

        _drain()

        try:
            self.engine.deleteLater()
        except Exception:
            pass

        _drain()

        del self.engine


def _make_case(tmp, kind):
    """造 fixture 并返回（路径, 映射）。"""
    fx = _fixtures()
    if kind == 'wide':
        c = fx.make_wide(tmp)
    elif kind == 'long':
        c = fx.make_long(tmp)
    else:
        raise ValueError(kind)
    return c['path'], c['mapping']


class Scenario:
    """驱动一个场景：轮询状态机、应答对话框、按场景动作、收集证据。"""

    def __init__(self, name, files, outdir, scenario):
        self.name = name
        self.files = files
        self.outdir = outdir
        self.scenario = scenario
        self.states = []
        self.logs = []
        self.answers = []
        self.confirm_seen = 0
        self.resumed = False
        self.finished = False
        self.finished_count = 0
        self.generation_dialogs = []
        self._pv_wait = 0
        self._pv_finishing = False
        self._confirm_busy = False

    # ---- 对话框应答：映射用真实映射表，导出确认留给 QML 按钮 ----
    def on_dialog(self, token, kind, payload):
        b = self.bundle.bridge
        if kind == 'mapping':
            fname = payload.get('file_name') or ''
            m = self.mapping_by_name.get(fname)
            if m is None:
                self.notes.append('未知文件映射请求: %s' % fname)
                b.cancelDialog(token)
                return
            self.answers.append(('mapping', fname))
            b.answer(token, {
                'mapping': dict(m),
                'sheet': (payload.get('sheets') or ['Sheet1'])[0],
                'apply_all_sheets': True,
                'apply_all_files': False,
            })
        else:
            self.answers.append((kind, None))

    def build(self):
        self.bundle = EngineBundle()
        self.bundle.bridge.logLine.connect(self.logs.append)
        self.bundle.bridge.dialogRequested.connect(self.on_dialog)
        self.bundle.bridge.stateChanged.connect(self._on_state)
        self.bundle.bridge.finished.connect(self._on_finished_sig)
        self.bundle.tools.generationDialogRequested.connect(self._on_generation_dialog)

    def _on_generation_dialog(self, message, directory, report, can_return):
        self.generation_dialogs.append((message, directory, report, can_return))

    def _on_finished_sig(self, _result):
        # 生命周期不变量：每次任务只能发一次最终结果信号
        self.finished_count += 1

    def _on_state(self):
        s = self.bundle.bridge.state
        if not self.states or self.states[-1] != s:
            self.states.append(s)
        if s != 'confirm':
            self._confirm_busy = False
        if s == 'preview':
            # 回到预览（首次或从导出确认返回）→ 允许再次 finish
            self._pv_finishing = False
            self._pv_wait = 0

    def start(self):
        b = self.bundle.bridge
        b.addFiles(self.files)
        if self.scenario == 'quick':
            self.bundle.tools.setQuickMode(True)
        b.startWithOutput(self.outdir)

    def _click_dialog_button(self, dialog_cls_prefix, text):
        """在指定类型对话框里用 QTest 真鼠标点一个按钮（比 invokeMethod 更像用户）。"""
        try:
            from PySide6.QtCore import QPointF, Qt
            from PySide6.QtTest import QTest
            root = self.bundle.engine.rootObjects()[0]
            dlgs = [o for o in root.findChildren(QObject)
                    if o.metaObject().className().startswith(dialog_cls_prefix)]
            for dlg in dlgs:
                for btn in dlg.findChildren(QObject):
                    try:
                        if (btn.property('text') == text
                                and btn.property('visible') is True
                                and btn.property('enabled') is not False):
                            p = btn.mapToScene(QPointF(btn.width() / 2.0,
                                                       btn.height() / 2.0))
                            # QTest.mouseClick 只接受 QWindow/QWidget；QML 对话框是 QQuickItem，
                            # 事件必须发给它所在的 window（场景坐标）。
                            target = btn.window() if hasattr(btn, 'window') else None
                            QTest.mouseClick(target or root, Qt.MouseButton.LeftButton,
                                             Qt.KeyboardModifier.NoModifier, p.toPoint())
                            return True
                    except Exception:
                        continue
        except Exception as e:
            self.notes.append('click_dialog_button err %r' % (e,))
        return False

    def poll(self):
        b = self.bundle.bridge
        pv = b.preview
        _sig = (b.state, bool(pv.active), bool(b.busy))
        if _sig != getattr(self, '_last_sig', None):
            self._last_sig = _sig
            self.notes.append('sig state=%s active=%s busy=%s' % _sig)
        if pv.active and self.scenario in ('normal', 'resume', 'batch', 'retryfail'):
            if not self._pv_finishing:
                self._pv_wait += 1
                if self._pv_wait >= 3:
                    self._pv_wait = 0
                    self._pv_finishing = True
                    # 真点「生成图表」按钮（找不到才退回 pv.finish）
                    if self._click_dialog_button('PreviewDialog', '生成图表'):
                        self.notes.append('preview 生成图表 via QTest click')
                    else:
                        self.notes.append('未找到预览对话框的「生成图表」按钮，退回 pv.finish(True)')
                        pv.finish(True)
        if (b.state == 'confirm' and self.bundle.export_confirm.totalCount > 0
                and not getattr(self, '_confirm_busy', False)):
            self.confirm_seen += 1
            root = self.bundle.engine.rootObjects()[0]
            found = [o for o in root.findChildren(QObject)
                     if o.objectName() == 'exportConfirmDlg']
            # 必须持有整个列表：只留单个局部引用时 PySide 可能提前回收 wrapper
            self._confirm_ref = found
            dlg = found[0] if found else None
            self._confirm_busy = True
            if dlg is None:
                self.notes.append('confirm 时找不到 exportConfirmDlg')
                return
            try:
                if self.scenario == 'resume' and not self.resumed:
                    self.resumed = True
                    clicked = self._click_dialog_button('ExportConfirmDialog', '返回预览窗口')
                    if clicked:
                        self.notes.append('export confirm 返回预览 via QTest click')
                    else:
                        QMetaObject.invokeMethod(dlg, 'backToPreview')
                else:
                    clicked = self._click_dialog_button('ExportConfirmDialog', '确定生成')
                    if clicked:
                        self.notes.append('export confirm 确定生成 via QTest click')
                    else:
                        QMetaObject.invokeMethod(dlg, 'acceptGeneration')
            except Exception as e:
                self.notes.append('invoke failed: %r' % (e,))
                self._confirm_fails = getattr(self, '_confirm_fails', 0) + 1
                if self._confirm_fails >= 3:
                    self.notes.append('confirm 放弃（连续 3 次调用失败）')
                    self._confirm_busy = True
                    self.abandoned = True
                else:
                    self._confirm_busy = False
        if self.scenario == 'cancel' and b.state == 'preview':
            if not getattr(self, '_cancel_tried', False):
                if not getattr(self, '_cancel_seen', False):
                    self._cancel_seen = True
                    self.notes.append('preview state pv.active=%s' % bool(pv.active))
                if pv.active:
                    self._cancel_tried = True
                    if self._click_dialog_button('PreviewDialog', '取消'):
                        self.notes.append('preview 取消 via QTest click')
                    else:
                        self.notes.append('未找到预览对话框的「取消」按钮，退回 pv.finish(False)')
                        pv.finish(False)
                    self.notes.append('clicked preview cancel')


def run_scenario(name):
    fx = _fixtures()
    tmp = tempfile.mkdtemp(prefix='lg_e2e_pro_%s_' % name)
    outdir = os.path.join(tmp, 'out')
    os.makedirs(outdir, exist_ok=True)

    # 配置隔离：指向临时目录，不碰仓库根的真实 column_mapping_config.json
    # （否则 quick_mode 等持久化开关会把测试结果带偏）。
    from services import config as _cfgmod
    _cfgmod.Config.FILE = os.path.join(tmp, 'column_mapping_config.json')
    _cfgmod.Config.BACKUP_DIR = os.path.join(tmp, 'config_backups')

    if name == 'batch':
        p1, m1 = _make_case(tmp, 'wide')
        p2, m2 = _make_case(tmp, 'long')
        files, mapping = [p1, p2], {os.path.basename(p1): m1, os.path.basename(p2): m2}
        sc = Scenario(name, files, outdir, 'batch')
    elif name == 'badfile':
        # 好文件 + 坏数据混批：坏文件不能把整批拖崩
        p1, m1 = _make_case(tmp, 'wide')
        bad = fx.make_bad_garbage(tmp)
        files = [p1, bad['path']]
        mapping = {os.path.basename(p1): m1,
                   os.path.basename(bad['path']): bad['mapping']}
        sc = Scenario(name, files, outdir, 'batch')
    elif name == 'badonly':
        # 只有坏数据：应给出失败反馈，不能静默当成功
        bad = fx.make_bad_empty(tmp)
        files = [bad['path']]
        mapping = {os.path.basename(bad['path']): bad['mapping']}
        sc = Scenario(name, files, outdir, 'batch')
    elif name == 'retry':
        # 失败后重试：先拿坏数据跑失败 → 清列表换好文件 → 再 start 应能 done
        bad = fx.make_bad_empty(tmp)
        p1, m1 = _make_case(tmp, 'wide')
        files = [bad['path']]
        mapping = {os.path.basename(bad['path']): bad['mapping']}
        sc = Scenario(name, files, outdir, 'batch')
        sc._retry_good = (p1, m1)
    else:
        p1, m1 = _make_case(tmp, 'wide')
        files, mapping = [p1], {os.path.basename(p1): m1}
        sc = Scenario(name, files, outdir, name)

    sc.mapping_by_name = mapping
    sc.notes = []
    sc.build()
    sc.start()

    # D-1 retryfail：注入一次「单组失败」→ 完成窗 canRetryFailed → retryFailed()
    _retryfail_calls = []
    _rf_orig = None
    if name == 'retryfail':
        import pro.pipeline.workers as _W
        _rf_orig = _W.run_plot_tasks
        _rf_state = {'fired': False}

        def _rf_fake_tasks(worker_args, cancel_event, progress_queue,
                           total_charts, actual_workers=1, log=None,
                           progress=None, eta=None, indices=None):
            _retryfail_calls.append(list(indices or []))
            if not _rf_state['fired']:
                _rf_state['fired'] = True
                bad = int((indices or [0])[0])
                # 4 元组（C2-5 起带 path_by_index）
                return [], ['图表失败: 注入失败'], [(bad, '图表失败: 注入失败')], {}
            return _rf_orig(worker_args, cancel_event, progress_queue,
                            total_charts, actual_workers=actual_workers,
                            log=log, progress=progress, eta=eta, indices=indices)

        _W.run_plot_tasks = _rf_fake_tasks

    t0 = time.time()
    deadline = t0 + TIMEOUT_SEC
    app = QGuiApplication.instance()
    while time.time() < deadline:
        app.processEvents()
        sc.poll()
        st = sc.bundle.bridge.state

        if (name == 'retryfail' and st == 'done'
                and getattr(sc, '_retry_phase', 0) == 0
                and getattr(sc.bundle.bridge, 'canRetryFailed', False)):
            sc._retry_phase = 1
            sc.notes.append('注入失败 → canRetryFailed=True → retryFailed()')
            sc.bundle.bridge.retryFailed()
            continue

        if (name == 'retry' and st == 'failed'
                and getattr(sc, '_retry_phase', 0) == 0):
            sc._retry_phase = 1
            sc.notes.append('first run failed → clearFiles + add good file + start again')
            good_path, good_mapping = sc._retry_good
            sc.mapping_by_name = {os.path.basename(good_path): good_mapping}
            sc.bundle.bridge.clearFiles()
            sc.bundle.bridge.addFiles([good_path])
            sc.bundle.bridge.startWithOutput(outdir)
            continue

        if st in ('done', 'failed', 'cancelled') or getattr(sc, 'abandoned', False):
            break
        time.sleep(0.05)

    # 收尾：再跑一小轮让 finished/清理 完成
    final_at_break = sc.bundle.bridge.state
    for _ in range(10):
        app.processEvents()
        time.sleep(0.02)

    st = sc.bundle.bridge.state
    result = {
        'scenario': name,
        'final_state': st,
        'states': sc.states,
        'answers': [list(a) for a in sc.answers],
        'confirm_seen': sc.confirm_seen,
        'resumed': sc.resumed,
        'warnings': list(sc.bundle.warnings)[:5],
        'logs_tail': sc.logs[-12:],
        'notes': sc.notes,
        'outputs': [],
    }

    for root_, _dirs, fs in os.walk(outdir):
        for f in fs:
            p = os.path.join(root_, f)
            result['outputs'].append({
                'name': f, 'path': p, 'size': os.path.getsize(p)})

    # ---- 断言 ----
    errs = []

    def need(cond, msg):
        if not cond:
            errs.append(msg)

    pngs = [o for o in result['outputs'] if o['name'].lower().endswith('.png')]
    htmls = [o for o in result['outputs'] if o['name'].lower().endswith('.html')]

    if name == 'cancel':
        need(st == 'cancelled', '取消后应为 cancelled，实际 %s' % st)
        need(not pngs, '取消后不应有 PNG，实际 %d 个' % len(pngs))
    elif name == 'badfile':
        need(st == 'done', '坏文件混批后最终状态应为 done，实际 %s' % st)
        need(len(pngs) == 1, '好文件应生成 1 张 PNG，实际 %d' % len(pngs))
        need(len(htmls) >= 1, '坏文件混批后好文件应出报告')
    elif name == 'badonly':
        need(len(pngs) == 0, '坏数据不应生成 PNG，实际 %d 个' % len(pngs))
        need(st in ('failed', 'done', 'cancelled'),
             '坏数据后状态异常 %s' % st)
    elif name == 'retry':
        need(st == 'done', '重试后最终状态应为 done，实际 %s' % st)
        need('failed' in sc.states, '第一轮应以 failed 结束')
        need(len(pngs) >= 1, '重试成功后应有 PNG')
    elif name == 'retryfail':
        need(st == 'done', 'retryfail 最终应为 done，实际 %s' % st)
        need(len(pngs) >= 1, 'retryfail 重试后应有 PNG')
        need(len(_retryfail_calls) >= 2,
             'run_plot_tasks 应被调 >=2 次，实际 %s' % _retryfail_calls)
        if len(_retryfail_calls) >= 2:
            need(_retryfail_calls[1] == [0],
                 '重试应只带失败 index [0]，实际 %s' % _retryfail_calls[1])
    else:
        need(st == 'done', '最终状态应为 done，实际 %s' % st)
        need(len(pngs) >= 1, '没有 PNG 产物')
        need(len(htmls) >= 1, '没有报告 HTML')
        for o in pngs:
            img = QImage(o['path'])
            if img.isNull():
                errs.append('PNG 无法解码: %s' % o['name']); continue
            if img.width() < 600 or img.height() < 300:
                errs.append('PNG 尺寸异常: %s %dx%d' % (o['name'], img.width(), img.height()))
        if htmls:
            txt = open(htmls[0]['path'], encoding='utf-8').read()
            need('失败 <span class="failure">0</span>' in txt, '报告里出现失败项')
            need('负荷曲线批量生成报告' in txt or '生成报告' in txt, '报告标题缺失')

    if name == 'batch':
        need(len(pngs) == 2, '批量应为 2 张图，实际 %d' % len(pngs))
        need(sum(1 for a in sc.answers if a[0] == 'mapping') == 2,
             '批量应问两次映射')
    if name == 'resume':
        need(sc.resumed, 'resume 场景没有触发「返回预览」')
        need(sc.confirm_seen >= 2, 'resume 后没有再次进入确认（%d）' % sc.confirm_seen)
    if name in ('normal', 'resume', 'batch'):
        need('preview' in sc.states, '没有 preview 阶段')
        need(any(a[0] == 'preview' for a in sc.answers), '没有弹预览对话框')
        need('confirm' in sc.states, '没有 confirm 阶段')
    if name == 'quick':
        need(not any(a[0] == 'preview' for a in sc.answers),
             '快速模式不该弹预览对话框')
        need('confirm' in sc.states, '快速模式没有走导出确认')

    if not any(s == 'mapping' for s in sc.states) and name != 'badonly':
        errs.append('没看到 mapping 阶段')

    if any('处理线程异常' in l for l in sc.logs):
        errs.append('日志里出现「处理线程异常」')

    # 严格模式：真点按钮不应走 fallback（『退回 pv.finish』/『未找到…按钮』）
    fallback = [n for n in sc.notes if '退回' in n or '未找到' in n]
    if fallback:
        errs.append('真点走了 fallback: %s' % fallback[:2])

    # ---- 生命周期不变量（gpt-review-16 建议 3） ----
    terminal = [s for s in sc.states if s in ('done', 'failed', 'cancelled')]
    need(not bool(getattr(sc.bundle.bridge, 'busy', False)), '终态后 busy 未释放')
    need(st == final_at_break,
         '终态后在事件泵里又变了: %s → %s' % (final_at_break, st))
    if st == 'done':
        _want_finished = 2 if name == 'retryfail' else 1
        need(sc.finished_count == _want_finished,
             'done 应只发 %d 次 finished，实际 %d' % (_want_finished, sc.finished_count))
    else:
        need(sc.finished_count == 0,
             '%s 不应发 finished，实际 %d' % (st, sc.finished_count))
    if name == 'retry':
        need(terminal.count('failed') == 1 and terminal.count('done') == 1,
             '重试场景应为 failed→done 各一次，实际 %s' % terminal)
    elif name == 'retryfail':
        need(terminal.count('done') == 2,
             'retryfail 应为 done×2（首次带失败 → 重试成功），实际 %s' % terminal)
    else:
        need(len(terminal) == 1, '应为唯一终态，实际 %s' % terminal)
        need(sc.states.count(st) == 1, '终态 %s 重复出现' % st)

    # 完成页（GPT 设计）：done 场景恰好弹一次；cancel/badonly 不弹
    if name in ('cancel', 'badonly'):
        need(not sc.generation_dialogs,
             '不应弹完成窗，实际 %d' % len(sc.generation_dialogs))
    elif name == 'retryfail':
        need(len(sc.generation_dialogs) >= 1,
             'retryfail 应弹完成窗，实际 %d' % len(sc.generation_dialogs))
    else:
        need(len(sc.generation_dialogs) == 1,
             '完成窗应弹一次，实际 %d' % len(sc.generation_dialogs))
        if sc.generation_dialogs:
            need('图表已成功生成至' in (sc.generation_dialogs[0][0] or ''),
                 '完成窗文案不对: %r' % (sc.generation_dialogs[0][0] or '')[:60])
    if name in ('normal', 'quick', 'batch', 'resume'):
        need(getattr(sc.bundle.bridge, 'canRetryFailed', True) is False,
             '正常完成不应有 canRetryFailed')

    result['ok'] = not errs
    result['errors'] = errs
    # 产物只留路径摘要，避免报告过大
    for o in result['outputs']:
        if o['size'] > 0:
            continue
    result['outdir'] = outdir
    result['elapsed'] = round(time.time() - t0, 2)

    # 清理临时目录（保留 outdir 方便失败排查；正常删除）
    if result['ok']:
        try:
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass
        result.pop('outdir', None)

    try:
        sc.bundle.close()
    except Exception:
        pass
    return result


def main(argv):
    args = argv[1:]
    if args and args[0] == '--one':
        # 子进程模式：一个进程只跑一个场景（QML 引擎/窗口的销毁不适合同进程复用）
        _app = QGuiApplication.instance() or QGuiApplication([])
        # QML Settings 需要 organizationName/domain，否则报 QSettings 初始化失败（18 条 warnings）
        _app.setOrganizationName('LoomGrid')
        _app.setApplicationName('LoomGrid Pro')
        r = run_scenario(args[1])
        print('@@RESULT@@' + json.dumps(r, ensure_ascii=False))
        return 0 if r.get('ok') else 1

    import subprocess
    names = args or ['normal', 'resume', 'quick', 'cancel', 'batch', 'badfile', 'badonly', 'retry', 'retryfail']
    results = []
    for n in names:
        print('▶ %s ...' % n, flush=True)
        proc = subprocess.run(
            [sys.executable, os.path.abspath(__file__), '--one', n],
            capture_output=True, text=True, encoding='utf-8', errors='replace')
        line = next((l for l in proc.stdout.splitlines() if l.startswith('@@RESULT@@')), None)
        if line is None:
            print(proc.stdout[-2000:])
            print(proc.stderr[-2000:])
            r = {'scenario': n, 'ok': False, 'errors': ['子进程没有输出结果']}
        else:
            r = json.loads(line[len('@@RESULT@@'):])
        results.append(r)
        print('%s %s  (%.1fs)' % ('PASS' if r.get('ok') else 'FAIL', n, r.get('elapsed', 0)),
              flush=True)
        if r.get('errors'):
            for e in r['errors']:
                print('   ✗', e)
        print('   states:', ' → '.join(r.get('states', [])))
        if not r.get('ok') and proc.stderr.strip():
            print('   stderr tail:', proc.stderr.strip().splitlines()[-3:])

    ok = sum(1 for r in results if r.get('ok'))
    print('\nE2E PRO: %d/%d PASS' % (ok, len(results)))

    report_path = os.path.join(ROOT, 'build_release', 'e2e_pro_report.json')
    try:
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print('report:', report_path)
    except Exception as e:
        print('report write failed:', e)

    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
