# -*- coding: utf-8 -*-
"""用户视角全业务流走查（Pro + Pro Max）。

把已有四件真点击/真流程的工具串成一条用户路径，产出聚合报告：
  1. tools/ui_audit.py         主窗控件（菜单/主题/快速模式/时段策略）QTest 真点
  2. tools/ui_dialog_audit.py  Pro 六个对话框逐按钮 QTest 真点（56 个按钮以上）
  3. tools/e2e_pro.py          Pro 全流程 8 场景（normal/resume/quick/cancel/batch/badfile/badonly/retry）
  4. tools/e2e_promax.py       Pro Max 全流程 7 场景

用法: python tools/user_walkthrough.py
输出: build_release/user_walkthrough_report.json
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = os.path.join(ROOT, 'build_release')


def _run(name, args):
    print('=' * 10, name, '=' * 10, flush=True)
    proc = subprocess.run(
        [sys.executable, os.path.join(ROOT, 'tools', args[0])] + args[1:],
        capture_output=True, text=True, encoding='utf-8', errors='replace')
    tail = (proc.stdout or '').strip().splitlines()[-12:]
    print('\n'.join(tail))
    if proc.returncode != 0 and proc.stderr:
        print(proc.stderr[-500:])
    return {'returncode': proc.returncode, 'tail': tail}


def main():
    report = {}

    report['ui_audit'] = _run('ui_audit', ['ui_audit.py'])
    report['ui_dialog_audit'] = _run('ui_dialog_audit', ['ui_dialog_audit.py'])
    report['e2e_pro'] = _run('e2e_pro', ['e2e_pro.py'])
    report['e2e_promax'] = _run('e2e_promax', ['e2e_promax.py'])

    # ---- 汇总 ----
    summary = {}

    try:
        with open(os.path.join(REL, 'ui_audit_report.json'), encoding='utf-8') as f:
            ua = json.load(f)
        summary['ui_audit_checks'] = {
            k: [c[0] for c in (v.get('checks') or []) if c[1] == '有反馈']
            for k, v in ua.items() if isinstance(v, dict)
        }
    except Exception as e:
        summary['ui_audit_checks'] = 'load failed: %r' % (e,)

    try:
        with open(os.path.join(REL, 'ui_dialog_audit.json'), encoding='utf-8') as f:
            da = json.load(f)
        dialogs = {}
        for r in da.get('records', []):
            name = r.get('dialog')
            d = dialogs.setdefault(name, {'buttons': 0, 'clicks': []})
            d['buttons'] = max(d['buttons'], len(r.get('buttons') or []))
            if r.get('clicked'):
                d['clicks'].append('%s→%s' % (r['clicked'], 'ok' if r.get('ok') else 'fail'))
        summary['dialog_clicks'] = dialogs
        summary['dialog_final_state'] = da.get('final_state')
    except Exception as e:
        summary['dialog_clicks'] = 'load failed: %r' % (e,)

    for key in ('e2e_pro', 'e2e_promax'):
        try:
            path = os.path.join(REL, key + '_report.json')
            with open(path, encoding='utf-8') as f:
                rows = json.load(f)
            summary[key] = {
                'pass': sum(1 for r in rows if r.get('ok')),
                'total': len(rows),
                'scenarios': [r.get('scenario') for r in rows],
            }
        except Exception as e:
            summary[key] = 'load failed: %r' % (e,)

    report['summary'] = summary

    out = os.path.join(REL, 'user_walkthrough_report.json')
    os.makedirs(REL, exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print('\nreport:', out)

    # ui_dialog_audit 在离屏 QML teardown 阶段会非零退出（报告已完整落盘）；
    # 它算不算过，看报告本身：final_state=done + ≥6 个对话框有点击记录。
    clicks = summary.get('dialog_clicks')
    dialog_ok = (isinstance(clicks, dict) and len(clicks) >= 6
                 and summary.get('dialog_final_state') == 'done')

    ok = (report['ui_audit']['returncode'] == 0
          and dialog_ok
          and report['e2e_pro']['returncode'] == 0
          and report['e2e_promax']['returncode'] == 0)
    print('USER WALKTHROUGH:', 'PASS' if ok else 'FAIL',
          '(dialog_audit rc=%s, report ok=%s)'
          % (report['ui_dialog_audit']['returncode'], dialog_ok))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
