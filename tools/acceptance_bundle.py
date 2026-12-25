# -*- coding: utf-8 -*-
"""统一、可复现的验收证据包（gpt-review-16 建议 5）。

用法：
    python tools/acceptance_bundle.py                    # pytest + e2e_pro + e2e_promax
    python tools/acceptance_bundle.py --with-walkthrough # 再加 user_walkthrough（ui_audit/ui_dialog_audit）

产出：
    notes/refactor/acceptance-bundle-<YYYY-MM-DD>.md   （人读）
    build_release/acceptance-latest.json               （机读，含每条命令退出码/耗时/日志尾）
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import platform
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = os.path.join(ROOT, 'build_release')


def _run(cmd, timeout=1800):
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=timeout)
        rc, out, err = p.returncode, p.stdout or '', p.stderr or ''
    except subprocess.TimeoutExpired as exc:
        rc, out, err = -999, (exc.stdout or ''), (exc.stderr or '')
    tail = [ln for ln in out.strip().splitlines() if ln.strip()][-8:]
    return {
        'cmd': ' '.join(cmd),
        'returncode': rc,
        'seconds': round(time.time() - t0, 1),
        'tail': tail,
        'stderr_tail': [ln for ln in err.strip().splitlines()][-3:],
    }


def _git(args):
    try:
        p = subprocess.run(['git'] + args, cwd=ROOT, capture_output=True,
                           text=True, encoding='utf-8', errors='replace', timeout=60)
        return p.stdout.strip()
    except Exception as exc:  # noqa: BLE001
        return 'git error: %r' % (exc,)


def _e2e_stats(name):
    """从 build_release/<name>_report.json 统计 真点/fallback/跳过/失败。"""
    path = os.path.join(REL, name + '_report.json')
    out = {'report': path, 'exists': os.path.exists(path)}
    if not out['exists']:
        return out
    try:
        rows = json.load(open(path, encoding='utf-8'))
    except Exception as exc:  # noqa: BLE001
        out['error'] = repr(exc)
        return out
    real_click = 0
    fallback = 0
    skipped = 0
    fails = 0
    for r in rows:
        notes = r.get('notes') or []
        real_click += sum(1 for n in notes if 'QTest click' in str(n))
        fallback += sum(1 for n in notes if ('fallback' in str(n) or '退回' in str(n)
                                             or '未找到' in str(n)))
        skipped += sum(1 for a in (r.get('answers') or [])
                       if a and str(a[0]) in ('mapping_skip', 'question', 'skip'))
        if not r.get('ok'):
            fails += 1
    out.update({
        'scenarios': len(rows),
        'passed': sum(1 for r in rows if r.get('ok')),
        'real_clicks': real_click,
        'fallback': fallback,
        'skipped_or_asked': skipped,
        'failed_scenarios': fails,
        'states': {r.get('scenario'): r.get('states') for r in rows},
    })
    return out


def _conventions_matrix():
    """从 koujing-landing.md 抽 K1–K10 接线状态行。"""
    p = os.path.join(ROOT, 'notes', 'refactor', 'koujing-landing.md')
    rows = []
    try:
        for ln in open(p, encoding='utf-8').read().splitlines():
            if ln.startswith('| K') and '✅' in ln:
                rows.append(ln)
    except Exception:  # noqa: BLE001
        pass
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--with-walkthrough', action='store_true')
    ap.add_argument('--skip-e2e', action='store_true')
    args = ap.parse_args(argv)

    cmds = [[sys.executable, '-m', 'pytest', 'tests', '-q']]
    # 深对比审计（2026-12-26）：把 parity 双对拍也纳入证据包 → ALL GREEN 有机器证据
    cmds.append([sys.executable, os.path.join('tools', 'parity_pro.py')])
    cmds.append([sys.executable, os.path.join('tools', 'parity_pro_max.py')])
    if not args.skip_e2e:
        cmds.append([sys.executable, os.path.join('tools', 'e2e_pro.py')])
        cmds.append([sys.executable, os.path.join('tools', 'e2e_promax.py')])
    if args.with_walkthrough:
        cmds.append([sys.executable, os.path.join('tools', 'user_walkthrough.py')])

    runs = []
    for cmd in cmds:
        print('▶', ' '.join(cmd), flush=True)
        r = _run(cmd)
        runs.append(r)
        print('  rc=%s %.1fs' % (r['returncode'], r['seconds']), flush=True)

    # ---- 环境 ----
    env = {
        'python': sys.version.split()[0],
        'platform': platform.platform(),
        'machine': platform.machine(),
    }
    try:
        import PySide6
        from PySide6.QtCore import qVersion
        env['pyside6'] = PySide6.__version__
        env['qt'] = qVersion()
    except Exception:  # noqa: BLE001
        pass

    head = _git(['rev-parse', 'HEAD'])
    status = _git(['status', '--short'])
    last = _git(['log', '-1', '--stat', '--oneline'])

    stats = {}
    if not args.skip_e2e:
        stats['e2e_pro'] = _e2e_stats('e2e_pro')
        stats['e2e_promax'] = _e2e_stats('e2e_promax')

    today = datetime.date.today().strftime('%Y-%m-%d')
    bundle = {
        'generated_at': datetime.datetime.now().isoformat(timespec='seconds'),
        'commit': head,
        'git_status_short': status,
        'last_commit': last,
        'env': env,
        'runs': runs,
        'e2e_stats': stats,
    }

    os.makedirs(REL, exist_ok=True)
    jpath = os.path.join(REL, 'acceptance-latest.json')
    with open(jpath, 'w', encoding='utf-8') as f:
        json.dump(bundle, f, ensure_ascii=False, indent=2)

    md_path = os.path.join(ROOT, 'notes', 'refactor', 'acceptance-bundle-%s.md' % today)
    md = []
    md.append('# 验收证据包 · %s' % today)
    md.append('')
    md.append('> 由 `tools/acceptance_bundle.py` 生成；原始 JSON：`build_release/acceptance-latest.json`')
    md.append('')
    md.append('## 代码状态')
    md.append('- commit: `%s`' % head)
    md.append('- 工作区未提交改动: %s' % (status or '（干净）').replace('\n', ' / '))
    md.append('')
    md.append('```')
    md.append(last)
    md.append('```')
    md.append('')
    md.append('## 环境')
    for k, v in env.items():
        md.append('- %s: %s' % (k, v))
    md.append('')
    md.append('## 测试命令与退出码')
    md.append('')
    md.append('| 命令 | 退出码 | 耗时(s) | 日志尾 |')
    md.append('|---|---:|---:|---|')
    for r in runs:
        tail = ' / '.join(x.replace('|', '/') for x in r['tail'][-2:])[:300]
        md.append('| `%s` | %s | %s | %s |' % (r['cmd'], r['returncode'], r['seconds'], tail))
    md.append('')

    if stats:
        md.append('## 真实点击 / fallback / 跳过统计（e2e 报告）')
        md.append('')
        md.append('| 套件 | 场景 | 通过 | 真点(QTest) | fallback | 跳过/确认 | 失败场景 |')
        md.append('|---|---:|---:|---:|---:|---:|---:|')
        for name, s in stats.items():
            md.append('| %s | %s | %s | %s | %s | %s | %s |' % (
                name, s.get('scenarios'), s.get('passed'), s.get('real_clicks'),
                s.get('fallback'), s.get('skipped_or_asked'), s.get('failed_scenarios')))
        md.append('')

    md.append('## 口径接线矩阵（自 koujing-landing.md）')
    md.append('')
    md.extend(_conventions_matrix())
    md.append('')
    md.append('## 问题裁决表索引')
    md.append('- 05–10 批：`notes/refactor/verify-01..04*.md`、`verify-05-pmax-analysis-a.md`、`verify-06-10-spotcheck.md`、`gpt-selfcheck-02.md`')
    md.append('- 11–14 批 P0：`verify-11-14-p0-review.md`（+ 2026-12-25 四条待补证收尾）')
    md.append('- 11–14 批 P1 主条 28：`verify-11-14-p1.md`（属实 15 / 部分 12 / 不属实 1）')
    md.append('- 走查 60：`verify-walkthrough-2026-12-25.md`、`verify-walkthrough-logic-2026-12-25.md`')
    md.append('- review-16 自查：`gpt-review-16-selfcheck-of-my-findings.md`')
    md.append('')
    md.append('## 未解决异常 / 崩溃')
    md.append('- 本次运行所有命令退出码见上表；若 stderr 有尾行会记录在 JSON 的 `runs[].stderr_tail`。')
    md.append('- 已知历史：`ui_dialog_audit` 离屏 teardown 已在 0e522ba 修复；`--with-walkthrough` 未跑时不做判断。')
    md.append('')

    with open(md_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md))
    print('wrote', md_path)
    print('wrote', jpath)

    bad = [r for r in runs if r['returncode'] != 0]
    if bad:
        print('FAILED:', ', '.join(r['cmd'] for r in bad))
        return 1
    print('ACCEPTANCE BUNDLE: all commands rc=0')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
