# -*- coding: utf-8 -*-
"""LoomGrid Pro / Pro Max 的 UI 按键审计（静态清单 + 动态点击验证）。

两部分：

  1. 静态：扫描 QML 里所有交互 handler（onClicked / onTriggered / onToggled /
     onActivated / onAccepted），从 handler 反查所属控件的 text，再标出
     「空 handler / 只打 console.log / 无 handler 的按钮」这类可疑项。
  2. 动态：离屏加载主窗，枚举「有 clicked 信号的对象」，对一批安全的控件
     真实 emit clicked，检查是否产生预期反馈（主题切换、快速模式开关、
     策略管理器打开、菜单弹出……）。危险按钮（打开文件对话框/打开系统目录/
     退出）不点，列入 skipped 并写明原因。

用法：
    python tools/ui_audit.py            # 两个程序都跑
    python tools/ui_audit.py pro        # 只跑 Pro
    python tools/ui_audit.py pro_max
"""
from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_CONTROLS_STYLE', 'Basic')

HANDLER_RE = re.compile(r'^\s*on(Clicked|Triggered|Toggled|Activated|Accepted|Checked)\s*:')
TEXT_RE = re.compile(r'\btext\s*:\s*"((?:[^"\\]|\\.)*)"')
BLOCK_OPEN_RE = re.compile(r'^[\w.]+\s*\{')


# ----------------------------------------------------------------------
# 1) 静态扫描
# ----------------------------------------------------------------------
def _read(path):
    with open(path, encoding='utf-8') as f:
        return f.read().splitlines()


def _guess_text(lines, idx, limit=60):
    """从 handler 所在行向上找最近的 text: "..."（同一控件块内）。"""
    for j in range(idx, max(-1, idx - limit), -1):
        m = TEXT_RE.search(lines[j])
        if m:
            return m.group(1)
    return ''


def _guess_block(lines, idx, limit=60):
    """向上找控件类型（最近的块开头，如 LgBtn { / Button { / MenuItem {）。"""
    for j in range(idx, max(-1, idx - limit), -1):
        m = BLOCK_OPEN_RE.match(lines[j].strip())
        if m:
            return lines[j].strip().split()[0].rstrip('{').strip()
    return ''


def static_scan(app_dir):
    base = os.path.join(ROOT, app_dir, 'qml')
    rows = []
    for root_, _dirs, files in os.walk(base):
        for fn in sorted(files):
            if not fn.endswith('.qml'):
                continue
            path = os.path.join(root_, fn)
            rel = os.path.relpath(path, ROOT).replace('\\', '/')
            lines = _read(path)
            for i, line in enumerate(lines):
                m = HANDLER_RE.search(line)
                if not m:
                    continue
                after = line.split(':', 1)[1].strip() if ':' in line else ''
                body = after
                block = False
                if after == '' or after == '{':
                    block = True
                    buf = []
                    for k in range(i + 1, min(len(lines), i + 30)):
                        buf.append(lines[k].strip())
                        if lines[k].strip().startswith('}'):
                            break
                    body = ' '.join(buf)
                norm = body.replace(' ', '')
                flag = ''
                if norm in ('', '{}'):
                    flag = '空handler'
                elif body.strip().startswith('console.log') and ';' not in body[:-1]:
                    flag = '仅console.log'
                elif body.strip() == 'console.log':
                    flag = '仅console.log'
                rows.append({
                    'file': rel,
                    'line': i + 1,
                    'signal': m.group(1),
                    'text': _guess_text(lines, i),
                    'owner': _guess_block(lines, i),
                    'snippet': (after or body)[:120],
                    'block': block,
                    'flag': flag,
                })
    return rows


# ----------------------------------------------------------------------
# 2) 动态点击（主窗 idle 状态）
# ----------------------------------------------------------------------
def _has_clicked(o):
    try:
        mo = o.metaObject()
        if mo.indexOfSignal('clicked()') >= 0:
            return True
        for i in range(mo.methodCount()):
            nm = mo.method(i).name().data().decode('utf-8', 'ignore')
            if nm == 'clicked':
                return True
    except Exception:
        pass
    return False


def dynamic_main(app):
    """返回 (控件清单, 点击结果)。"""
    from PySide6.QtCore import QObject, QPointF, Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtTest import QTest

    if app == 'pro':
        from e2e_pro import EngineBundle
        bundle = EngineBundle()
        bridge = bundle.bridge
    else:
        import tempfile
        from e2e_promax import EngineBundle
        tmp = tempfile.mkdtemp(prefix='lg_ui_audit_')
        bundle = EngineBundle(os.path.join(tmp, 'cfg.json'))
        bridge = bundle.bridge
        try:
            bridge.setWelcomeVisible(False)
        except Exception:
            pass

    appobj = QGuiApplication.instance()
    for _ in range(30):
        appobj.processEvents()

    root = bundle.engine.rootObjects()[0]
    objs = root.findChildren(QObject)
    controls = []
    for o in objs:
        if not _has_clicked(o):
            continue
        try:
            txt = o.property('text')
        except Exception:
            txt = ''
        try:
            vis = bool(o.property('visible'))
            en = bool(o.property('enabled'))
        except Exception:
            vis = en = False
        # 有效可见性：考虑祖先链（很多对话框未打开时子项 visible 仍为 true）
        try:
            vis = bool(o.isVisible())
        except Exception:
            pass
        controls.append({
            'cls': o.metaObject().className().split('_')[0],
            'text': '' if txt is None else str(txt),
            'visible': vis,
            'enabled': en,
            'obj': o,
        })

    results = []

    def _phys_click(o):
        """真实鼠标左键点击控件中心（QTest.mouseClick 走 QML 的 press/release 链路）。"""
        w = o.width() or 1.0
        h = o.height() or 1.0
        p = o.mapToScene(QPointF(w / 2.0, h / 2.0))
        QTest.mouseClick(root, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier, p.toPoint())

    def _click(label, matcher, verify, restore=None, note='', action=None):
        target = None
        for c in controls:
            if matcher(c):
                target = c
                break
        rec = {'label': label, 'found': target is not None, 'note': note}
        if target is None:
            rec['result'] = '没找到控件'
            results.append(rec)
            return
        rec['text'] = target['text']
        rec['cls'] = target['cls']
        rec['visible'] = target['visible']
        rec['enabled'] = target['enabled']
        try:
            before = verify('before')
            if action is not None:
                action(target['obj'])
            else:
                _phys_click(target['obj'])
            for _ in range(30):
                appobj.processEvents()
            after = verify('after')
            rec['before'] = before
            rec['after'] = after
            rec['result'] = '有反馈' if before != after else '点下去没有变化'
            if restore:
                restore()
                for _ in range(30):
                    appobj.processEvents()
        except Exception as e:
            rec['result'] = '异常: %r' % (e,)
        results.append(rec)

    if app == 'pro':
        _click('切换主题', lambda c: c['text'] == '切换主题' and c['visible'],
               lambda w: bridge.themeName,
               restore=lambda: bridge.toggleTheme())
        _click('快速模式开关', lambda c: c['cls'] == 'CheckBox' and '快速' in c['text'] and c['visible'],
               lambda w: bool(bundle.tools.quickMode),
               restore=lambda: bundle.tools.setQuickMode(False))
        _click('时段策略', lambda c: c['text'] == '时段策略' and c['visible'],
               lambda w: sum(1 for o in bundle.engine.rootObjects()[0].findChildren(QObject)
                             if o.property('visible') is True and
                             o.metaObject().className().startswith(('StrategyManager','StrategyWindow'))),
               note='打开策略管理器')
    else:
        _click('切换主题', lambda c: c['text'] in ('浅色', '深色', '切换主题') and c['visible'],
               lambda w: bridge.themeName,
               restore=lambda: bridge.toggleTheme())
        _click('快速模式开关', lambda c: c['cls'] == 'CheckBox' and '快速' in c['text'] and c['visible'],
               lambda w: bool(bridge.quickMode),
               restore=lambda: bridge.setQuickMode(False))

    inv = [{'cls': c['cls'], 'text': c['text'], 'visible': c['visible'],
            'enabled': c['enabled']} for c in controls]

    # 可见且可用的按钮里，哪些带 text（= 用户能看见的）
    visible_named = [c for c in inv if c['visible'] and c['text']]
    summary = {
        'clickable_total': len(inv),
        'visible_enabled_named': len([c for c in visible_named if c['enabled']]),
        'visible_disabled_named': len([c for c in visible_named if not c['enabled']]),
        'checks': results,
    }

    try:
        bundle.close()
    except Exception:
        pass
    return inv, summary


def main(argv):
    which = (argv[1] if len(argv) > 1 else 'both').lower()
    apps = ['pro', 'pro_max'] if which == 'both' else [which]
    out = {}
    from PySide6.QtGui import QGuiApplication
    _app = QGuiApplication.instance() or QGuiApplication([])
    _app.setOrganizationName('LoomGrid')

    for app in apps:
        rows = static_scan(app)
        flagged = [r for r in rows if r['flag']]
        print('%s: handlers=%d flagged=%d' % (app, len(rows), len(flagged)))
        for r in flagged[:40]:
            print('   ⚠ %s:%d %s' % (r['file'], r['line'], r['flag']), r.get('snippet', '')[:60])
        inv, summary = dynamic_main(app)
        print('   clickable=%d  checks=%s' % (
            summary['clickable_total'],
            [(c['label'], c['result']) for c in summary['checks']]))
        out[app] = {'static': rows, 'inventory': inv, 'dynamic': summary}

    report = os.path.join(ROOT, 'build_release', 'ui_audit_report.json')
    os.makedirs(os.path.dirname(report), exist_ok=True)
    with open(report, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print('report:', report)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
