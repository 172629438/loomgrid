# -*- coding: utf-8 -*-
"""LoomGrid Pro Max 端到端深度测试（离屏 QML，真链路）。

与 tools/e2e_pro.py 同一套骨架：addFiles → 状态机 → mapping → preview →
confirm → generating → done，对产物做断言（PNG 解码、尺寸、报告内容）。

用法：
    python tools/e2e_promax.py              # 全部场景
    python tools/e2e_promax.py normal       # 只跑一个场景

场景：
    normal   宽表 → 映射 → 预览 → 导出确认 → 生成 → 报告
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

from PySide6.QtCore import QObject, QMetaObject, QUrl  # noqa: E402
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
    """一次完整的 Pro Max 运行环境（与 pro_max/app.py 的组装一致）。"""

    def __init__(self, config_path):
        from lgui.theme import theme_map
        from pro_max.bridge.app import AppBridge
        from pro_max.imaging.provider import PreviewImageProvider
        from pro_max.bridge.strategy_bridge import install_strategy_bridge
        from services.config import Config as _StrategyConfig
        from core.timegrid import parse_flexible_time, _fmt_hour, _valid_periods
        from core.models import PeriodType
        from pro_max.analysis.tariff_data import PROVINCE_TARIFF_DB

        self.bridge = AppBridge(version='3.2.10', config_path=config_path)
        self.engine = QQmlApplicationEngine()
        ctx = self.engine.rootContext()
        ctx.setContextProperty('app', self.bridge)
        ctx.setContextProperty('theme', theme_map('deep'))
        self.engine.addImageProvider(
            PreviewImageProvider.NAME, self.bridge.image_provider())
        strategy_cfg = _StrategyConfig()
        install_strategy_bridge(
            self.engine, strategy_cfg,
            parse_flexible_time=parse_flexible_time,
            fmt_hour=_fmt_hour,
            valid_periods=_valid_periods,
            period_type=PeriodType,
            tariff_db=PROVINCE_TARIFF_DB,
        )

        self.warnings = []
        self.engine.warnings.connect(
            lambda ws: [self.warnings.append(x.toString()) for x in ws])
        self.engine.load(
            QUrl.fromLocalFile(os.path.join(ROOT, 'pro_max', 'qml', 'Main.qml')))
        if not self.engine.rootObjects():
            raise RuntimeError('Main.qml 加载失败: ' + '; '.join(self.warnings[:3]))
        self.bridge.attach_engine(self.engine)

    def find_by_class(self, needle):
        """按 QML 类型名（className 前缀）找对象。"""
        root = self.engine.rootObjects()[0]
        out = []
        for o in root.findChildren(QObject):
            try:
                cn = o.metaObject().className()
            except Exception:
                continue
            if needle.lower() in cn.lower():
                out.append(o)
        return out

    def close(self):
        try:
            self.bridge.preview.stop()
        except Exception:
            pass
        del self.engine


def _make_case(tmp, kind):
    fx = _fixtures()
    if kind == 'wide':
        c = fx.make_wide(tmp)
    elif kind == 'long':
        c = fx.make_long(tmp)
    else:
        raise ValueError(kind)
    return c['path'], c['mapping']


class Scenario:
    def __init__(self, name, files, outdir, scenario):
        self.name = name
        self.files = files
        self.outdir = outdir
        self.scenario = scenario
        self.states = []
        self.logs = []
        self.answers = []
        self.notes = []
        self.confirm_token = None
        self.confirm_payload = None
        self._confirm_busy = False
        self._pv_finishing = False
        self._pv_wait = 0
        self._handled = set()
        self.auto_detects = []
        self.finished_count = 0

    def build(self, config_path):
        self.bundle = EngineBundle(config_path)
        b = self.bundle.bridge
        b.logLine.connect(self.logs.append)
        b.dialogRequested.connect(self.on_dialog)
        b.question.connect(self._on_question)
        b.stateChanged.connect(self._on_state)
        b.finished.connect(self._on_finished_sig)
        b.setWelcomeVisible(False)

    def _on_finished_sig(self, _result):
        # 生命周期不变量：每次任务只能发一次最终结果信号
        self.finished_count += 1

    def _on_question(self, token, title, text, default_yes):
        # 拒绍分支（deny 场景）：第一次「确认清空」答否，并顺手验「已消费 token 二次 respond 不生效」
        if (self.scenario == 'deny' and title == '确认清空'
                and not getattr(self, '_deny_answered', False)):
            self._deny_answered = True
            self.notes.append('question(answered no): %s' % title)
            self.answers.append(['question_no', int(token)])
            self.bundle.bridge.respond(int(token), False)
            self.bundle.bridge.respond(int(token), True)  # 二次：已消费，不应生效
            self._deny_after = len(self.bundle.bridge.files)
            return
        # 确认类弹窗（清空列表、超大文件…）：离屏测试里没人点，统一答「是」
        self.notes.append('question(answered yes): %s' % title)
        self.answers.append(['question', int(token)])
        self.bundle.bridge.respond(int(token), True)

    def _on_state(self):
        s = self.bundle.bridge.state
        if not self.states or self.states[-1] != s:
            self.states.append(s)
        if s != 'confirm':
            self._confirm_busy = False
        if s == 'preview':
            self._pv_finishing = False
            self._pv_wait = 0

    def on_dialog(self, token, kind, payload):
        # Pro Max 只有 preview 走 dialogRequested；mapping / export_confirm
        # 走 RunDialogRouter（不发这个信号），在 poll 里看 _pending_dialog。
        self.answers.append([kind, token])

    def _click_win_button(self, title_sub, text, cls_prefix=None, prefer_bottom=False):
        """Pro Max 的对话框是独立 ApplicationWindow（RunPanelWindow）：
        在标题含 title_sub 的 QQuickWindow 里 QTest 真点文本为 text 的可见按钮。
        cls_prefix：限定类名前缀（如 'Button' 排掉 StrategyButton）；
        prefer_bottom：同名按钮取最下面那个（窗口 footer 的 取消 在底边）。"""
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtTest import QTest
        app = QGuiApplication.instance()
        cands = []
        for w in app.topLevelWindows():
            try:
                if not w.property('visible'):
                    continue
                if title_sub not in str(w.title() or ''):
                    continue
                for o in w.findChildren(QObject):
                    try:
                        if o.property('text') != text:
                            continue
                        if o.property('visible') is not True:
                            continue
                        if o.property('enabled') is False:
                            continue
                        cls = o.metaObject().className().split('_')[0]
                        if cls_prefix and not cls.startswith(cls_prefix):
                            continue
                        p = o.mapToScene(QPointF(o.width() / 2.0, o.height() / 2.0))
                        cands.append((w, p))
                    except Exception:
                        continue
            except Exception:
                continue
        if not cands:
            return False
        if prefer_bottom:
            cands.sort(key=lambda wp: wp[1].y())
            w, p = cands[-1]
        else:
            w, p = cands[0]
        QTest.mouseClick(w, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier, p.toPoint())
        return True

    def _handle_pending(self):
        """mapping / export_confirm：Pro Max 走 RunDialogRouter（mappingPanel / exportPanel）。"""
        b = self.bundle.bridge
        pd = getattr(b, '_pending_dialog', None)
        if not pd:
            return
        kind = pd.get('kind')
        token = pd.get('ui_token')
        payload = pd.get('payload') or {}
        if kind == 'mapping':
            if token in self._handled:
                return
            mp = b.runDialogs.mappingPanel
            if not mp.state.get('ready'):
                # 坏文件读不出列名：桥会置 _pending_skip 并发 notice；QML 的 noticeAcknowledged
                # 会调 acknowledge() → skip。离屏测试里没人点，这里替它点。
                if getattr(mp, '_pending_skip', False):
                    self._handled.add(token)
                    self.answers.append(['mapping_skip', token])
                    self.notes.append(
                        'bad file → acknowledge → skip: %s' % (payload.get('file_name') or ''))
                    mp.acknowledge()
                return  # 异步读表还没就绪
            fname = payload.get('file_name') or ''
            m = self.mapping_by_name.get(fname)
            if m is None:
                self.notes.append('未知文件映射请求: %s' % fname)
                b.cancelDialog(token)
                return
            st = mp.state
            self.auto_detects.append({
                'file': fname, 'format': st.get('format'), 'date': st.get('date'),
                'time': st.get('time'), 'loads': len(st.get('loads') or []),
            })
            self._apply_mapping_truth(mp, m)
            self._handled.add(token)
            self.answers.append(['mapping', token])
            # 真点对话框里的「确认」；没窗口才退回 bridge 槽
            if self._click_win_button('配置字段映射', '确认'):
                self.notes.append('mapping 确认 via QTest click')
            else:
                self.notes.append('mapping 确认 fallback bridge.confirm')
                mp.confirm()
        elif kind == 'export_confirm':
            if token in self._handled:
                return
            ep = b.runDialogs.exportPanel
            self._handled.add(token)
            self.answers.append(['export_confirm', token])
            if self._click_win_button('生成确认清单', '确定生成'):
                self.notes.append('export 确认 via QTest click')
            else:
                self.notes.append('export 确认 fallback bridge.confirm')
                ep.confirm()
        elif kind == 'preview':
            # preview 的 begin 已由 app 自己做；等 pv.active 后 finish()
            pass

    @staticmethod
    def _apply_mapping_truth(mp, m):
        """把 fixture 的真值映射填进 MappingBridge（不走自动识别）。"""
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

    def start(self):
        b = self.bundle.bridge
        if self.scenario == 'quick':
            b.setQuickMode(True)
        # Pro Max 的 addFiles 是异步的（_submit → 线程），等 files 到位再 start
        b.addFiles(self.files)

    def poll(self):
        b = self.bundle.bridge
        pv = b.preview

        if self.scenario == 'deny' and not getattr(self, '_deny_sent', False):
            if len(b.files) >= len(self.files) and not b.busy:
                self._deny_sent = True
                b.clearFiles()  # → question 信号 → _on_question 答「否」
            return

        if not getattr(self, '_launched', False):
            if len(b.files) >= len(self.files) and not b.busy:
                self._launched = True
                b.startWithOutput(self.outdir)
            return

        self._handle_pending()

        if pv.active and self.scenario in ('normal', 'batch', 'deny'):
            if not self._pv_finishing and not pv.busy:
                self._pv_wait += 1
                if self._pv_wait >= 3:
                    self._pv_wait = 0
                    self._pv_finishing = True
                    if self._click_win_button('负荷曲线预览与设置', '生成图表'):
                        self.notes.append('preview 生成图表 via QTest click')
                    else:
                        self.notes.append('preview finish fallback pv.finish')
                        pv.finish()

        if self.scenario == 'cancel' and b.state == 'preview' and pv.active:
            if not getattr(self, '_cancel_tried', False):
                self._cancel_tried = True
                # 窗口里有两个可见「取消」（弹层里还一个），取最底边的 footer 那个
                # 2026-12-27 Fluent 重构：预览窗的按钮是局部组件 WorkButton（类名不是 Button*）
                # → 不再用 cls_prefix 过滤，靠 prefer_bottom 取最底边那个
                if not self._click_win_button('负荷曲线预览与设置', '取消',
                                              prefer_bottom=True):
                    self.notes.append('preview 取消 fallback pv.reject')
                    pv.reject()


def run_scenario(name):
    fx = _fixtures()
    tmp = tempfile.mkdtemp(prefix='lg_e2e_pmax_%s_' % name)
    outdir = os.path.join(tmp, 'out')
    os.makedirs(outdir, exist_ok=True)
    config_path = os.path.join(tmp, 'pro_max_config.json')

    if name == 'batch':
        p1, m1 = _make_case(tmp, 'wide')
        p2, m2 = _make_case(tmp, 'long')
        files, mapping = [p1, p2], {os.path.basename(p1): m1, os.path.basename(p2): m2}
        sc = Scenario(name, files, outdir, 'batch')
    elif name == 'badfile':
        p1, m1 = _make_case(tmp, 'wide')
        bad = fx.make_bad_garbage(tmp)
        files = [p1, bad['path']]
        mapping = {os.path.basename(p1): m1,
                   os.path.basename(bad['path']): bad['mapping']}
        sc = Scenario(name, files, outdir, 'batch')
    elif name == 'badonly':
        bad = fx.make_bad_empty(tmp)
        files = [bad['path']]
        mapping = {os.path.basename(bad['path']): bad['mapping']}
        sc = Scenario(name, files, outdir, 'batch')
    elif name == 'retry':
        bad = fx.make_bad_empty(tmp)
        p1, m1 = _make_case(tmp, 'wide')
        files = [bad['path']]
        mapping = {os.path.basename(bad['path']): bad['mapping']}
        sc = Scenario(name, files, outdir, 'batch')
        sc._retry_good = (p1, m1)
    elif name == 'deny':
        p1, m1 = _make_case(tmp, 'wide')
        files, mapping = [p1], {os.path.basename(p1): m1}
        sc = Scenario(name, files, outdir, 'deny')
    else:
        p1, m1 = _make_case(tmp, 'wide')
        files, mapping = [p1], {os.path.basename(p1): m1}
        sc = Scenario(name, files, outdir, name)

    sc.mapping_by_name = mapping
    sc.build(config_path)
    sc.start()

    t0 = time.time()
    deadline = t0 + TIMEOUT_SEC
    app = QGuiApplication.instance()
    while time.time() < deadline:
        app.processEvents()
        sc.poll()
        st = sc.bundle.bridge.state

        if (name == 'retry' and st == 'failed'
                and getattr(sc, '_retry_phase', 0) == 0):
            sc._retry_phase = 1
            sc.notes.append('first run failed → clearFiles + add good file + start again')
            # 等终态收尾（_finish_timer 40ms）把 busy 放掉，否则 clearFiles/addFiles 会被 locked 拒掉
            tw = time.time()
            while time.time() - tw < 5 and sc.bundle.bridge.busy:
                app.processEvents()
                time.sleep(0.02)
            good_path, good_mapping = sc._retry_good
            sc.mapping_by_name = {os.path.basename(good_path): good_mapping}
            sc.bundle.bridge.clearFiles()
            sc.bundle.bridge.addFiles([good_path])
            # Pro Max 的 addFiles 是异步的：等好文件真进了列表且不 busy 再 start
            tw = time.time()
            while time.time() - tw < 15:
                app.processEvents()
                files_now = list(sc.bundle.bridge.files or [])
                if (any(str(p).endswith(os.path.basename(good_path)) for p in files_now)
                        and not sc.bundle.bridge.busy):
                    break
                time.sleep(0.05)
            sc.bundle.bridge.startWithOutput(outdir)
            continue

        if st in ('done', 'failed', 'cancelled'):
            break
        time.sleep(0.05)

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
        'warnings': list(sc.bundle.warnings)[:5],
        'logs_tail': sc.logs[-12:],
        'notes': sc.notes,
        'auto_detects': sc.auto_detects,
        'outputs': [],
    }
    for root_, _dirs, fs in os.walk(outdir):
        for f in fs:
            p = os.path.join(root_, f)
            result['outputs'].append({
                'name': f, 'path': p, 'size': os.path.getsize(p)})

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
    elif name == 'badonly':
        need(len(pngs) == 0, '坏数据不应生成 PNG，实际 %d 个' % len(pngs))
        need(st in ('failed', 'done', 'cancelled'), '坏数据后状态异常 %s' % st)
    elif name == 'retry':
        need(st == 'done', '重试后最终状态应为 done，实际 %s' % st)
        need('failed' in sc.states, '第一轮应以 failed 结束')
        need(len(pngs) >= 1, '重试成功后应有 PNG')
    else:
        need(st == 'done', '最终状态应为 done，实际 %s' % st)
        need(len(pngs) >= 1, '没有 PNG 产物')
        need(len(htmls) >= 1, '没有报告 HTML')
        for o in pngs:
            img = QImage(o['path'])
            if img.isNull():
                errs.append('PNG 无法解码: %s' % o['name'])
                continue
            if img.width() < 600 or img.height() < 300:
                errs.append('PNG 尺寸异常: %s %dx%d' % (o['name'], img.width(), img.height()))
        if htmls:
            txt = open(htmls[0]['path'], encoding='utf-8').read()
            # Pro Max 的报告是「成功 N 张，失败 0 张」纯文本口径（Pro 是带 span 的旧样式）
            need(('失败 0 张' in txt) or ('失败 <span class="failure">0</span>' in txt),
                 '报告里出现失败项')
            need('负荷曲线' in txt, '报告内容缺失')

    if name == 'batch':
        need(len(pngs) == 2, '批量应为 2 张图，实际 %d' % len(pngs))
        need(sum(1 for a in sc.answers if a[0] == 'mapping') == 2, '批量应问两次映射')
    if name in ('normal', 'batch'):
        need('preview' in sc.states, '没有 preview 阶段')
        need('confirm' in sc.states, '没有 confirm 阶段')
    if name == 'normal' and sc.auto_detects:
        ad = sc.auto_detects[0]
        need(ad['format'] == 'wide', '宽表自动识别应为 wide，实际 %s' % ad['format'])
        need(ad['date'] == '日期', '宽表自动识别的日期列应为「日期」，实际 %r' % ad['date'])
    if name == 'quick':
        need(not any(a[0] == 'preview' for a in sc.answers), '快速模式不该弹预览对话框')
        need('confirm' in sc.states, '快速模式没有走导出确认')
    if name == 'deny':
        need(getattr(sc, '_deny_answered', False), '未触发「确认清空」问题')
        need(len(sc.bundle.bridge.files) >= 1, '拒绝清空后文件列表被清掉了')
        need(('question_no',) and any(a[0] == 'question_no' for a in sc.answers),
             '没记录到拒绝清空')
    if not any(s == 'mapping' for s in sc.states) and name != 'badonly':
        errs.append('没看到 mapping 阶段')
    if any('处理线程异常' in l for l in sc.logs):
        errs.append('日志里出现「处理线程异常」')

    # 严格模式：真点按钮不应走 fallback（与 e2e_pro 同口径）
    fallback = [n for n in sc.notes if 'fallback' in str(n)]
    if fallback:
        errs.append('真点走了 fallback: %s' % fallback[:2])

    # ---- 生命周期不变量（gpt-review-16 建议 3） ----
    terminal = [s for s in sc.states if s in ('done', 'failed', 'cancelled')]
    need(not bool(getattr(sc.bundle.bridge, 'busy', False)), '终态后 busy 未释放')
    need(st == final_at_break,
         '终态后在事件泵里又变了: %s → %s' % (final_at_break, st))
    if st == 'done':
        need(sc.finished_count == 1,
             'done 应只发一次 finished，实际 %d' % sc.finished_count)
    else:
        need(sc.finished_count == 0,
             '%s 不应发 finished，实际 %d' % (st, sc.finished_count))
    if name == 'retry':
        need(terminal.count('failed') == 1 and terminal.count('done') == 2,
             'Pro Max 重试场景应为 failed×1 → done×2（done→reporting→done），实际 %s' % terminal)
    elif name == 'cancel':
        need(terminal.count('cancelled') == 1, '取消场景应只有一个 cancelled，实际 %s' % terminal)
    elif name == 'badonly':
        need(terminal.count('failed') == 1, '坏数据应只有一个 failed，实际 %s' % terminal)
    else:
        # Pro Max 正常路径状态序列是 ...→done→reporting→done（两次 done 夹 reporting）
        need(terminal.count('done') == 2 and terminal[-2:] == ['done', 'done']
             or terminal == ['done'],
             '应为 ...done→reporting→done，实际 %s' % terminal)

    result['ok'] = not errs
    result['errors'] = errs
    result['elapsed'] = round(time.time() - t0, 2)
    result['outdir'] = outdir

    if result['ok']:
        shutil.rmtree(tmp, ignore_errors=True)
        result.pop('outdir', None)

    try:
        sc.bundle.close()
    except Exception:
        pass
    return result


def main(argv):
    args = argv[1:]
    if args and args[0] == '--one':
        _app = QGuiApplication.instance() or QGuiApplication([])
        _app.setOrganizationName('LoomGrid')
        _app.setApplicationName('LoomGrid Pro Max')
        r = run_scenario(args[1])
        print('@@RESULT@@' + json.dumps(r, ensure_ascii=False))
        return 0 if r.get('ok') else 1

    import subprocess
    names = args or ['normal', 'quick', 'cancel', 'batch', 'badfile', 'badonly', 'retry', 'deny']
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
        for e in r.get('errors', []):
            print('   ✗', e)
        print('   states:', ' → '.join(r.get('states', [])))
        if not r.get('ok') and proc.stderr.strip():
            print('   stderr tail:', proc.stderr.strip().splitlines()[-3:])

    ok = sum(1 for r in results if r.get('ok'))
    print('\nE2E PRO MAX: %d/%d PASS' % (ok, len(results)))

    report_path = os.path.join(ROOT, 'build_release', 'e2e_promax_report.json')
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
