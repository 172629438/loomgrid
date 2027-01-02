# -*- coding: utf-8 -*-
"""Pro Max vs Ultra v3.2.10 启动 / 内存实测（ADR-0003 · ADR-0001 §D8 判据）。

用法：
    python tools/perf_pro_max.py            # 主控：两个程序各跑 3 次，取中位
    python tools/perf_pro_max.py --child ultra # 子进程模式（只测一次，打 JSON）
    python tools/perf_pro_max.py --child promax

测的是什么（每次都是**新起的 Python 进程**，防「暖缓存」作弊）：
  · 启动 = 进程起 → 窗口对象建好（Ultra: MainWindow() 构造完 / Pro Max: QML engine.load 完成有 rootObject）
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
def _child_ultra():
    t0 = time.perf_counter()
    import tempfile

    shim_dir = os.path.join(tempfile.gettempdir(), 'lg_ultra_shim')
    os.makedirs(shim_dir, exist_ok=True)
    shim = os.path.join(shim_dir, 'lg_ultra.py')
    if not os.path.exists(shim):
        with open(shim, 'w', encoding='utf-8') as fh:
            fh.write(
                "import importlib.util, os, sys\n"
                "_P = os.environ['LG_ULTRA_PATH']\n"
                "_spec = importlib.util.spec_from_file_location('lg_ultra', _P)\n"
                "_mod = importlib.util.module_from_spec(_spec)\n"
                "sys.modules['lg_ultra'] = _mod\n"
                "_spec.loader.exec_module(_mod)\n")
    os.environ['LG_ULTRA_PATH'] = os.path.join(ROOT, 'apps', '负荷曲线批量生成Ultra.py')
    if shim_dir not in sys.path:
        sys.path.insert(0, shim_dir)
    import lg_ultra as U
    t1 = time.perf_counter()

    from PySide6.QtWidgets import QApplication
    _app = QApplication([])
    t2 = time.perf_counter()

    _w = U.MainWindow()
    t3 = time.perf_counter()

    import psutil
    rss = psutil.Process().memory_info().rss / (1024 * 1024)
    print(json.dumps({'ok': True, 'import_s': t1 - t0, 'app_s': t2 - t1,
                      'window_s': t3 - t2, 'total_s': t3 - t0, 'rss_mb': rss}))


def _child_promax():
    t0 = time.perf_counter()
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtCore import QUrl

    from lgui.theme import theme_map
    from pro_max.bridge.app import AppBridge
    t1 = time.perf_counter()

    _app = QGuiApplication([])
    t2 = time.perf_counter()
    bridge = AppBridge()
    # 与 pro_max/app.py 的上下文一致：缺 solution 会让 SolutionWizard 在加载期刷
    # 「ReferenceError: solution is not defined」并污染测量。
    from pro_max.bridge.solution_bridge import SolutionBridge
    _solution = SolutionBridge()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty('app', bridge)
    engine.rootContext().setContextProperty('solution', _solution)
    engine.rootContext().setContextProperty('theme', theme_map('deep'))
    engine.load(QUrl.fromLocalFile(os.path.join(ROOT, 'pro_max', 'qml', 'Main.qml')))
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
    if target == 'ultra':
        _child_ultra()
    elif target == 'promax':
        _child_promax()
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
    for target in ('ultra', 'promax'):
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
    for t in ('ultra', 'promax'):
        v = res[t]
        if 'error' in v:
            print(f'{t}: 失败 → {str(v["error"])[:200]}')
        else:
            print(f'{t}: 启动 {v["total_s_median"]}s · RSS {v["rss_mb_median"]} MB（{v["runs"]} 次）')

    verdict = {}
    if 'total_s_median' in res.get('ultra', {}) and 'total_s_median' in res.get('promax', {}):
        f, p = res['ultra'], res['promax']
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
