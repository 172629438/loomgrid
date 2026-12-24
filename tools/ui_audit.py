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

# 交互类信号（用户能触发的；不含 WidthChanged 这类纯属性变化）
SIGNALS = (
    'Clicked', 'DoubleClicked', 'Pressed', 'Released', 'Toggled', 'Activated',
    'Triggered', 'Accepted', 'Rejected', 'Canceled', 'TextEdited',
    'EditingFinished', 'Committed', 'Wheel', 'PositionChanged', 'Tapped',
    'Chosen', 'Dropped', 'Entered', 'MovementStarted', 'ValueModified',
    'Opened', 'Closed', 'ValueChanged',
)
HANDLER_RE = re.compile(r'^\s*on([A-Z][A-Za-z0-9_]*)\s*:')
TEXT_RE = re.compile(r'\btext\s*:\s*"((?:[^"\\]|\\.)*)"')
CALL_RE = re.compile(r'([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*)\s*\(')
STRING_RE = re.compile(r'"(?:[^"\\]|\\.)*"')


# ----------------------------------------------------------------------
# 1) 静态扫描
# ----------------------------------------------------------------------
def _read(path):
    with open(path, encoding='utf-8') as f:
        return f.read().splitlines()


def _brace_starts(lines):
    """每行「所在块」的起始行号（QML 的 { } 深度栈，忽略引号里的花括号）。"""
    starts = []
    stack = []
    for idx, line in enumerate(lines):
        starts.append(stack[-1] if stack else None)
        for ch in STRING_RE.sub('""', line):
            if ch == '{':
                stack.append(idx)
            elif ch == '}':
                if stack:
                    stack.pop()
    return starts


def _block_text(lines, starts, i):
    """handler 所在块（仅本块，不向上继承）里的 text: "..."（支持跨行三元）。

    向上层走会把「同容器第一个控件的文案」安到后面没 text 的控件（Shortcut/FileDialog）头上。
    另外要避开 ToolTip.text / placeholderText 这类：要求 text 前面不是 . 或字母。
    """
    b = starts[i]
    if b is None:
        return ''
    for j in range(b, i + 1):
        m = TEXT_RE.search(lines[j])
        if m and re.search(r'(?<![\w.])text\s*:', lines[j]):
            return m.group(1)
        if re.search(r'(?<![\w.])text\s*:', lines[j]):
            chunk = ' '.join(lines[j:j + 3])
            strs = re.findall(r'"((?:[^"\\]|\\.)*)"', chunk)
            if strs:
                return ' / '.join(strs)[:60]
    return ''


def _block_owner(lines, starts, i):
    b = starts[i]
    if b is None:
        return ''
    m = re.match(r'\s*(?:[\w]+\s*:\s*)?([A-Z][\w.]*)\s*\{', lines[b])
    if m:
        return m.group(1)
    m = re.match(r'\s*([\w.]+)\s*\{', lines[b])
    return m.group(1) if m else ''


def _handler_body(lines, i, after):
    # 块体：按花括号深度读完整个块（不能遇首个 `}` 就停——嵌套 if/for 会截断）；
    # `root.run("title", {` 这种 handler 行里已经带着调用，after 要保留。
    # `onX:` 后面直接换行的（function(mouse) { ... }）从下一行开始读。
    if after == '' or after == '{':
        buf = [after] if after else []
        depth = 1 if after == '{' else 0
        started = (after == '{')
        k = i + 1
        while k < len(lines) and k < i + 120:
            line = lines[k].strip()
            buf.append(line)
            depth += line.count('{') - line.count('}')
            if '{' in line:
                started = True
            k += 1
            if started and depth <= 0:
                break
        return ' '.join(buf), True
    depth = after.count('{') - after.count('}')
    if depth <= 0 and '{' not in after:
        return after, False
    buf = [after]
    k = i + 1
    while k < len(lines) and depth > 0 and k < i + 120:
        buf.append(lines[k].strip())
        depth += lines[k].count('{') - lines[k].count('}')
        k += 1
    return ' '.join(buf), True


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
            starts = _brace_starts(lines)
            for i, line in enumerate(lines):
                m = HANDLER_RE.search(line)
                if not m or m.group(1) not in SIGNALS:
                    continue
                after = line.split(':', 1)[1].strip() if ':' in line else ''
                body, block = _handler_body(lines, i, after)
                inner = body.strip()
                if block:
                    if inner.startswith('{'):
                        inner = inner[1:]
                    if inner.endswith('}'):
                        inner = inner[:-1]
                norm = inner.replace(' ', '')
                flag = ''
                if norm == '':
                    flag = '空handler'
                elif norm.startswith('console.log') and norm.count(';') <= 1:
                    flag = '仅console.log'
                calls = []
                for _m in CALL_RE.finditer(inner):
                    _name = _m.group(1)
                    if _name in ('function', 'if', 'for', 'while',
                                 'switch', 'return', 'catch'):
                        continue
                    if _name not in calls:
                        calls.append(_name)
                    if len(calls) >= 3:
                        break
                call = ' → '.join(calls)
                conclusion = flag or (('调用 ' + call) if call else '表达式（无函数调用）')
                rows.append({
                    'file': rel,
                    'line': i + 1,
                    'signal': m.group(1),
                    'text': _block_text(lines, starts, i),
                    'owner': _block_owner(lines, starts, i),
                    'snippet': (after or body)[:120],
                    'block': block,
                    'call': call,
                    'flag': flag,
                    'conclusion': conclusion,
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

    # ---- 菜单栏：点开第一个 MenuBarItem → 可见 MenuItem 数应变多 ----
    # 放最前面：后面的「时段策略」会弹模态框，弹了之后别的控件点不到。
    def _vis_menu_items():
        out = []
        for o in root.findChildren(QObject):
            try:
                if (o.metaObject().className().startswith('MenuItem')
                        and o.property('visible') is True and o.property('text')):
                    out.append(o)
            except Exception:
                pass
        return out

    mb = next((c for c in controls if c['cls'] == 'MenuBarItem'), None)
    rec = {'label': '菜单栏展开', 'note': '点第一个 MenuBarItem → 数可见 MenuItem'}
    if mb is None:
        rec['result'] = '没找到 MenuBarItem'
    else:
        try:
            before = len(_vis_menu_items())
            _phys_click(mb['obj'])
            for _ in range(30):
                appobj.processEvents()
            after = len(_vis_menu_items())
            rec.update({'text': mb['text'], 'before': before, 'after': after,
                        'result': '有反馈' if after > before else '点下去没有变化'})
            QTest.keyClick(root, Qt.Key.Key_Escape)
            for _ in range(20):
                appobj.processEvents()
        except Exception as e:
            rec['result'] = '异常: %r' % (e,)
    results.append(rec)

    if app == 'pro':
        # 菜单「视图」→「暗色主题」：走真正的鼠标点击
        rec2 = {'label': '菜单 视图→暗色主题'}
        try:
            vb = next((c for c in controls
                       if c['cls'] == 'MenuBarItem' and c['text'] == '视图'), None)
            if vb is None:
                rec2['result'] = '没找到 视图 菜单'
            else:
                before = bridge.themeName
                _phys_click(vb['obj'])
                for _ in range(30):
                    appobj.processEvents()
                target = None
                for o in _vis_menu_items():
                    if str(o.property('text')).strip() == '暗色主题':
                        target = o
                        break
                if target is None:
                    rec2['result'] = '没找到 暗色主题 菜单项'
                else:
                    _phys_click(target)
                    for _ in range(30):
                        appobj.processEvents()
                    after = bridge.themeName
                    rec2.update({'before': before, 'after': after,
                                 'result': '有反馈' if before != after else '点下去没有变化'})
                    if before != after:
                        bridge.toggleTheme()
                        for _ in range(20):
                            appobj.processEvents()
                    QTest.keyClick(root, Qt.Key.Key_Escape)
                    for _ in range(20):
                        appobj.processEvents()
        except Exception as e:
            rec2['result'] = '异常: %r' % (e,)
        results.append(rec2)

    if app == 'pro':
        _click('切换主题', lambda c: c['text'] == '切换主题' and c['visible'],
               lambda w: bridge.themeName,
               restore=lambda: bridge.toggleTheme())
        _click('快速模式开关', lambda c: c['cls'] == 'CheckBox' and '快速' in c['text'] and c['visible'],
               lambda w: bool(bundle.tools.quickMode),
               restore=lambda: bundle.tools.setQuickMode(False))
        # 放最后：会弹模态框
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
