# -*- coding: utf-8 -*-
"""Pro vs Fusion v2.3.40 启动 / 内存实测（ADR-0001 §D8 判据）。

用法：
    python tools/perf_pro.py                # 主控：两个程序各跑 3 次，取中位
    python tools/perf_pro.py --child fusion # 子进程模式（只测一次，打 JSON）
    python tools/perf_pro.py --child pro

测的是什么（每次都是**新起的 Python 进程**，防「暖缓存」作弊）：
  · 启动 = 进程起 → 窗口对象建好（Fusion: MainWindow() 构造完 / Pro: QML engine.load 完成有 rootObject）
  · 内存 = 启动完那一刻进程 RSS（psutil）
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ────────────────────────── 子进程侧 ──────────────────────────
def _child_fusion():
    t0 = time.perf_counter()
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        'lg_fusion_perf',
        os.path.join(ROOT, 'apps', '负荷曲线批量生成工具 Pro 融合版 (v2.3).py'))
    F = importlib.util.module_from_spec(spec)
    sys.modules['lg_fusion_perf'] = F
    spec.loader.exec_module(F)
    t1 = time.perf_counter()

    from PySide6.QtWidgets import QApplication
    _app = QApplication([])
    t2 = time.perf_counter()

    _w = F.MainWindow()
    t3 = time.perf_counter()

    import psutil
    rss = psutil.Process().memory_info().rss / (1024 * 1024)
    print(json.dumps({'ok': True, 'import_s': t1 - t0, 'app_s': t2 - t1,
                      'window_s': t3 - t2, 'total_s': t3 - t0, 'rss_mb': rss}))


def _child_pro():
    t0 = time.perf_counter()
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtCore import QUrl

    from lgui.theme import theme_map
    from pro.bridge.app import AppBridge
    t1 = time.perf_counter()

    _app = QGuiApplication([])
    t2 = time.perf_counter()
    bridge = AppBridge()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty('app', bridge)
    engine.rootContext().setContextProperty('theme', theme_map('deep'))
    engine.load(QUrl.fromLocalFile(os.path.join(ROOT, 'pro', 'qml', 'Main.qml')))
    n = len(engine.rootObjects())
    t3 = time.perf_counter()

    import psutil
    rss = psutil.Process().memory_info().rss / (1024 * 1024)
    print(json.dumps({'ok': n == 1, 'roots': n, 'import_s': t1 - t0, 'app_s': t2 - t1,
                      'window_s': t3 - t2, 'total_s': t3 - t0, 'rss_mb': rss}))


def child_main(target):
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    if target == 'fusion':
        _child_fusion()
    elif target == 'pro':
        _child_pro()
    else:
        raise SystemExit('unknown target')


# ────────────────────────── 主控侧 ──────────────────────────
def run_once(target):
    env = dict(os.environ)
    env['QT_QPA_PLATFORM'] = 'offscreen'
    p = subprocess.run([sys.executable, os.path.abspath(__file__), '--child', target],
                       capture_output=True, text=True, timeout=300, env=env, cwd=ROOT)
    out = (p.stdout or '').strip().splitlines()
    for line in reversed(out):
        line = line.strip()
        if line.startswith('{'):
            try:
                return json.loads(line)
            except Exception:
                continue
    return {'ok': False, 'stderr': (p.stderr or '')[-800:], 'cost': p.returncode}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--child', default='')
    ap.add_argument('--runs', type=int, default=3)
    ap.add_argument('--json', default='')
    a = ap.parse_args()

    if a.child:
        child_main(a.child)
        return 0

    res = {}
    for target in ('fusion', 'pro'):
        runs = []
        for i in range(a.runs):
            r = run_once(target)
            runs.append(r)
            print(f'{target} run {i + 1}: {json.dumps(r, ensure_ascii=False)[:200]}')
        ok = [r for r in runs if r.get('ok')]
        if ok:
            res[target] = {
                'runs': len(ok),
                'total_s_median': round(statistics.median([r['total_s'] for r in ok]), 3),
                'rss_mb_median': round(statistics.median([r['rss_mb'] for r in ok]), 1),
                'runs_detail': ok,
            }
        else:
            res[target] = {'error': runs[-1] if runs else None}

    print('\n=== 汇总（中位） ===')
    for t in ('fusion', 'pro'):
        v = res[t]
        if 'error' in v:
            print(f'{t}: 失败 → {str(v["error"])[:200]}')
        else:
            print(f'{t}: 启动 {v["total_s_median"]}s · RSS {v["rss_mb_median"]} MB（{v["runs"]} 次）')

    verdict = {}
    if 'total_s_median' in res.get('fusion', {}) and 'total_s_median' in res.get('pro', {}):
        f, p = res['fusion'], res['pro']
        verdict = {
            'startup_not_worse': p['total_s_median'] <= f['total_s_median'] * 1.05,
            'rss_not_worse': p['rss_mb_median'] <= f['rss_mb_median'] * 1.05,
            'startup_ratio': round(p['total_s_median'] / f['total_s_median'], 3),
            'rss_ratio': round(p['rss_mb_median'] / f['rss_mb_median'], 3),
        }
        print('判定:', json.dumps(verdict, ensure_ascii=False))

    if a.json:
        payload = {'generated_at': time.strftime('%Y-%m-%d %H:%M:%S'),
                   'result': res, 'verdict': verdict}
        with open(a.json, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=1)
        print('→', a.json)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
