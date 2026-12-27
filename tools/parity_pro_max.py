# -*- coding: utf-8 -*-
"""Pro Max ↔ Ultra v3.2.10 同基线对拍（ADR-0003 §D7 · 12 锚点 × 4 场景）。

怎么跑：
    python tools/parity_pro_max.py [--json out.json]

两边是谁：
  · Ultra 侧 —— 真的跑 Ultra v3.2.10 的 `ProcessingThread`（自动应答三个对话框），
    产出写入 <tmp>/ultra_<case>/。
  · Pro Max 侧 —— 跑 `pro_max.pipeline.headless.run_headless`（无 Qt），
    产出写入 <tmp>/promax_<case>/。

锚点（每个场景比一遍）：
    A01 分组摘要       asset/month/date_count/time_points/min_val/max_val
    A02 分组数据签名   load_array 形状、总和、首末值
    A03 充电空间       compute_segmented_spaces(mode A, cap=500) 的 charge 段
    A04 放电空间       同上 discharge 段
    A05 容量反推       calc_capacity_for_days @ target ∈ {1,2,3}
    A06 满足天数       calc_days_for_capacity @ 100/300/500
    A07 综合系数       DOD 0.95 × 系统效率 0.93
    A08 图片指纹       PNG 的 SHA-256（按文件名排序）
    A09 导出文件名清单
    A10 导出文件大小
    A11 报告关键字段   「成功 N 张 / 失败 M 张 / 总计 K 张」
    A12 文件数         PNG 数 + 报告数

退出码：全绿 0，否则 1。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import sys
import tempfile
import time

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))

ULTRA_PATH = os.path.join(ROOT, 'apps', '负荷曲线批量生成Ultra.py')
SHIM_DIR = os.path.join(tempfile.gettempdir(), 'lg_ultra_shim')
SHIM_SRC = '''# auto shim: import lg_ultra from the repo apps file
import importlib.util, os, sys
_P = os.environ['LG_ULTRA_PATH']
_spec = importlib.util.spec_from_file_location('lg_ultra', _P)
_mod = importlib.util.module_from_spec(_spec)
sys.modules['lg_ultra'] = _mod
_spec.loader.exec_module(_mod)
'''

def load_ultra():
    os.makedirs(SHIM_DIR, exist_ok=True)
    with open(os.path.join(SHIM_DIR, 'lg_ultra.py'), 'w', encoding='utf-8') as fh:
        fh.write(SHIM_SRC)
    os.environ['LG_ULTRA_PATH'] = ULTRA_PATH
    if SHIM_DIR not in sys.path:
        sys.path.insert(0, SHIM_DIR)
    import lg_ultra
    return lg_ultra


TOL = 1e-9

SEGMENTS = [
    {'start': 0.0, 'end': 8.0, 'type': 'charge', 'label': '谷充'},
    {'start': 8.0, 'end': 12.0, 'type': 'discharge', 'label': '峰放1'},
    {'start': 12.0, 'end': 17.0, 'type': 'charge', 'label': '平充'},
    {'start': 17.0, 'end': 21.0, 'type': 'discharge', 'label': '峰放2'},
]
CAP = 500.0
DOD = 0.95
SYS_EFF = 0.93


def _load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


# ────────────────────────── 场景夹具 ──────────────────────────
def build_cases(tmp):
    import _e2e_fixtures as fx
    for cid in ('W1', 'L1', 'T1', 'A1'):
        os.makedirs(os.path.join(tmp, cid), exist_ok=True)
    return {
        'W1': fx.make_wide(os.path.join(tmp, 'W1')),
        'L1': fx.make_long(os.path.join(tmp, 'L1')),
        'T1': fx.make_wide_transposed(os.path.join(tmp, 'T1')),
        'A1': fx.make_long_accumulated(os.path.join(tmp, 'A1')),
    }


def _preview_settings(summaries, out_dir):
    n = len(summaries)
    return {
        'show_daily': True, 'show_avg': True, 'show_max_demand': False,
        'highlight_mode': 'none', 'show_weekend_bg': False,
        'legend_position': 'right', 'mark_anomalies': False, 'dark_theme': False,
        'global_multiplier': 1.0, 'per_group_multiplier': {}, 'per_group_billing': {},
        'billing_dict': {}, 'title_template': '{table_no}_{year_month}_负荷曲线',
        'filename_template': '{table_no}_{year_month}_负荷曲线', 'output_dir': out_dir,
        'classify_by_asset': False, 'price_periods': {},
        'selected_indices': list(range(n)),
        'highlight_flags': {i: True for i in range(n)},
    }


# ────────────────────────── Ultra 侧 ──────────────────────────
def run_ultra_side(U, case, out_dir):
    """真的跑 Ultra 的 ProcessingThread，三个对话框用信号自动应答。"""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])

    os.makedirs(out_dir, exist_ok=True)
    cfg = U.Config()
    th = U.ProcessingThread([case['path']], out_dir, cfg)

    state = {'done': False, 'error': None, 'data_anchors': None, 'result': None}

    def on_mapping(req):
        th.set_mapping_result(dict(case['mapping']))

    def on_preview(req):
        summaries, gm, provider = req
        try:
            state['data_anchors'] = compute_anchors(summaries, provider.get_group_data, U)
        except Exception as e:
            state['error'] = f'数据锚点计算失败: {e!r}'
        th.set_preview_result(_preview_settings(summaries, out_dir))

    def on_export_confirm(payload):
        n = len(th.all_summaries)
        th.set_export_confirm_result({
            'indices': list(range(n)), 'multipliers': {}, 'billings': {},
            'highlight_flags': {i: True for i in range(n)},
        })

    def on_finished(_res):
        state['result'] = _res
        state['done'] = True
        app.quit()

    def on_error(msg):
        state['error'] = str(msg)
        state['done'] = True
        app.quit()

    th.signals.mapping_request.connect(on_mapping)
    th.signals.preview_request.connect(on_preview)
    th.signals.export_confirm_request.connect(on_export_confirm)
    th.signals.generation_finished.connect(on_finished)
    th.signals.error.connect(on_error)

    th.start()

    # 保险丝：5 分钟
    from PySide6.QtCore import QTimer
    QTimer.singleShot(300000, app.quit)
    app.exec()
    th.join(timeout=10)

    summaries = list(getattr(th, 'all_summaries', []) or [])

    # Ultra 的报告同样是 MainWindow._generate_report 生成的（UI 层）；stub self 调同一个函数。
    if state.get('result'):
        paths, failed = state['result']
        try:
            from types import SimpleNamespace
            stub = SimpleNamespace(
                output_dir=out_dir,
                _thread=SimpleNamespace(filename_template=getattr(th, 'filename_template', ''),
                                        all_summaries=summaries),
                _log=lambda s, *a: None,
            )
            U.MainWindow._generate_report(stub, list(paths), list(failed))
        except Exception as e:
            state['error'] = f'报告生成失败: {e!r}'

    return {
        'summaries': summaries,
        'data_anchors': state['data_anchors'],
        'error': state['error'],
        'out_dir': out_dir,
    }


# ────────────────────────── 计算类锚点 ──────────────────────────
def compute_anchors(summaries, get_data, sp_mod=None):
    """A02–A07：数据签名 + 空间 + 容量 + 系数。

    sp_mod：Ultra 侧传 Ultra 模块（用它自己的 compute_segmented_spaces / calc_*），
    Pro Max 侧不传 → 用 core.spaces。
    """
    if sp_mod is None:
        from core import spaces as sp_mod
    compute_segmented_spaces = sp_mod.compute_segmented_spaces
    calc_capacity_for_days = sp_mod.calc_capacity_for_days
    calc_days_for_capacity = sp_mod.calc_days_for_capacity

    out = {}

    # A02 数据签名
    sig = []
    for s in summaries:
        d = get_data(s) or {}
        arr = d.get('load_array')
        if arr is None:
            sig.append(None)
            continue
        try:
            import numpy as np
            a = np.asarray(arr, dtype=float)
            sig.append({
                'shape': list(a.shape),
                'sum': float(np.nansum(a)),
                'first': float(a.ravel()[0]) if a.size else None,
                'last': float(a.ravel()[-1]) if a.size else None,
            })
        except Exception as e:
            sig.append({'error': repr(e)})
    out['A02'] = sig

    # A03/A04 空间（取第 1 个分组）
    if summaries:
        s0 = summaries[0]
        d0 = get_data(s0) or {}
        arr = d0.get('load_array')
        tl = d0.get('time_labels') or []
        try:
            import numpy as np
            a = np.asarray(arr, dtype=float)
            cs, ds, cl, dl = compute_segmented_spaces(
                a, tl, SEGMENTS, billing={'value': CAP}, mode='A')
            out['A03'] = [np.asarray(x, dtype=float).round(9).tolist() for x in cs]
            out['A04'] = [np.asarray(x, dtype=float).round(9).tolist() for x in ds]
            # 按方向合并（累计）
            chg = np.zeros(a.shape[0])
            dis = np.zeros(a.shape[0])
            for i, seg in enumerate(SEGMENTS):
                if seg['type'] == 'charge':
                    chg = chg + np.asarray(cs[i], dtype=float)
                else:
                    dis = dis + np.asarray(ds[i], dtype=float)
            n = int(a.shape[0])
            out['A05'] = [float(calc_capacity_for_days(t, chg, dis)) if t <= n else None
                          for t in (1, 2, 3)]
            out['A06'] = [int(calc_days_for_capacity(c, chg, dis)) for c in (100.0, 300.0, 500.0)]
        except Exception as e:
            out['A03'] = f'ERROR {e!r}'
            out['A04'] = f'ERROR {e!r}'
            out['A05'] = f'ERROR {e!r}'
            out['A06'] = f'ERROR {e!r}'
    out['A07'] = round(DOD * SYS_EFF, 12)
    return out


# ────────────────────────── 产物锚点 ──────────────────────────
def artifacts(out_dir):
    files = []
    for root_, _dirs, names in os.walk(out_dir):
        for n in names:
            p = os.path.join(root_, n)
            rel = os.path.relpath(p, out_dir).replace('\\', '/')
            files.append((rel, os.path.getsize(p), _sha256(p) if n.lower().endswith('.png') else None))
    files.sort()

    png = [(f, sz, h) for f, sz, h in files if f.lower().endswith('.png')]
    report_path = os.path.join(out_dir, '生成报告.html')
    report_fields = None
    if os.path.exists(report_path):
        try:
            txt = open(report_path, encoding='utf-8').read()
            m = re.search(r'成功\s*(?:<[^>]+>)?\s*(\d+)\s*(?:<[^>]+>)?\s*张', txt)
            m2 = re.search(r'失败\s*(?:<[^>]+>)?\s*(\d+)\s*(?:<[^>]+>)?\s*张', txt)
            m3 = re.search(r'总计\s*(?:<[^>]+>)?\s*(\d+)\s*(?:<[^>]+>)?\s*张', txt)
            report_fields = {
                'success': int(m.group(1)) if m else None,
                'fail': int(m2.group(1)) if m2 else None,
                'total': int(m3.group(1)) if m3 else None,
            }
        except Exception as e:
            report_fields = f'ERROR {e!r}'

    return {
        'A08': [[f, h] for f, _sz, h in png],
        'A09': [f for f, _sz, _h in png],
        'A10': [[f, sz] for f, sz, _h in png],
        'A11': report_fields,
        'A12': {'png': len(png), 'report': 1 if os.path.exists(report_path) else 0},
    }


# ────────────────────────── 比较 ──────────────────────────
def _eq(a, b, path=''):
    """容差比较（float 1e-9；其余严格）。返回 [] 或 ['path: a != b']。"""
    if isinstance(a, float) or isinstance(b, float):
        try:
            fa, fb = float(a), float(b)
            if fa != fa and fb != fb:        # NaN == NaN（两边都 NaN 算一致）
                return []
            if abs(fa - fb) <= TOL:
                return []
        except Exception:
            pass
        return [f'{path}: {a!r} != {b!r}']
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return [f'{path}: keys {sorted(a)} != {sorted(b)}']
        diffs = []
        for k in a:
            diffs += _eq(a[k], b[k], f'{path}.{k}')
        return diffs
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f'{path}: len {len(a)} != {len(b)}']
        diffs = []
        for i, (x, y) in enumerate(zip(a, b)):
            diffs += _eq(x, y, f'{path}[{i}]')
        return diffs
    return [] if a == b else [f'{path}: {a!r} != {b!r}']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default='')
    ap.add_argument('--keep', action='store_true')
    args = ap.parse_args()

    tmp = tempfile.mkdtemp(prefix='lg_parity_pro_max_')
    print(f'[1/4] 夹具 → {tmp}')
    cases = build_cases(tmp)

    print('[2/4] 载入 Ultra v3.2.10 模块…')
    U = load_ultra()

    from pro_max.contracts import RunSpec
    from pro_max.pipeline.headless import run_headless

    results = {}
    t0 = time.time()
    for cid, case in cases.items():
        print(f'[{cid}] Ultra ProcessingThread 跑…')
        f_out = os.path.join(tmp, 'ultra_' + cid)
        f_res = run_ultra_side(U, case, f_out)

        print(f'[{cid}] Pro Max headless 跑…')
        p_out = os.path.join(tmp, 'promax_' + cid)
        p_fp = case['path']
        p_maps = {p_fp: {'sheets': {'Sheet1': dict(case['mapping'])}, 'is_single': True, 'apply_all': False}}
        p_res = run_headless(RunSpec(files=[p_fp], output_dir=p_out, mappings=p_maps),
                             workers_n=1, out_workers=1)

        # 汇总摘要（两边各自的对象 → 同一个 dict 形状）
        def sm(s):
            return {'asset': str(s.asset_value), 'month': str(s.month_str),
                    'date_count': int(s.date_count), 'time_points': int(s.time_points),
                    'min_val': float(s.min_val), 'max_val': float(s.max_val)}

        from services.provider import DataProvider
        from pro_max.pipeline.ultra_provider import get_parser

        f_data = f_res['data_anchors'] or {}
        # Pro Max 的长表解析口径按实例注入（与 Runner / headless 一致）。
        p_provider = DataProvider('auto', long_parser=get_parser())
        p_data = compute_anchors(p_res['summaries'], p_provider.get_group_data)

        f_anchors = {
            'A01': [sm(s) for s in f_res['summaries']],
            'A02': f_data.get('A02'),
            'A03': f_data.get('A03'),
            'A04': f_data.get('A04'),
            'A05': f_data.get('A05'),
            'A06': f_data.get('A06'),
            'A07': f_data.get('A07'),
        }
        p_anchors = {
            'A01': [sm(s) for s in p_res['summaries']],
            'A02': p_data.get('A02'),
            'A03': p_data.get('A03'),
            'A04': p_data.get('A04'),
            'A05': p_data.get('A05'),
            'A06': p_data.get('A06'),
            'A07': p_data.get('A07'),
        }
        f_anchors.update(artifacts(f_out))
        p_anchors.update(artifacts(p_out))

        results[cid] = {
            'fusion_error': f_res.get('error'),
            'fusion': f_anchors,
            'pro': p_anchors,
        }
        print(f'[{cid}] done（Ultra 错误: {f_res.get("error")}）')

    print('[3/4] 比较…')
    all_ok = True
    report = {'generated_at': time.strftime('%Y-%m-%d %H:%M:%S'),
              'tmp': tmp, 'scenarios': {}, 'summary': {}}
    anchor_names = ['A01', 'A02', 'A03', 'A04', 'A05', 'A06', 'A07',
                    'A08', 'A09', 'A10', 'A11', 'A12']
    per_anchor = {a: {'pass': 0, 'fail': 0, 'detail': []} for a in anchor_names}
    for cid, r in results.items():
        d = {}
        for a in anchor_names:
            diffs = _eq(r['fusion'].get(a), r['pro'].get(a), a)
            ok = not diffs
            d[a] = {'ok': ok, 'diffs': diffs[:5]}
            per_anchor[a]['pass' if ok else 'fail'] += 1
            if not ok:
                per_anchor[a]['detail'].append(f'{cid}: {diffs[:2]}')
                all_ok = False
            print(f'  {cid} {a}: {"PASS" if ok else "FAIL"}'
                  + ('' if ok else f'  {diffs[:1]}'))
        report['scenarios'][cid] = d

    report['summary'] = {a: {'pass': v['pass'], 'fail': v['fail'],
                             'detail': v['detail'][:4]} for a, v in per_anchor.items()}
    report['all_ok'] = all_ok
    report['elapsed_s'] = round(time.time() - t0, 1)

    print('[4/4] 结果')
    total = len(anchor_names) * len(results)
    passed = sum(v['pass'] for v in per_anchor.values())
    print(f'  锚点 × 场景： {passed}/{total} 通过  ·  用时 {report["elapsed_s"]}s')
    for a in anchor_names:
        v = per_anchor[a]
        print(f'   {a}: {v["pass"]}/{v["pass"] + v["fail"]}'
              + ('' if v['fail'] == 0 else f'   ✗ {v["detail"][:1]}'))

    if args.json:
        with open(args.json, 'w', encoding='utf-8') as fh:
            json.dump(report, fh, ensure_ascii=False, indent=1, default=str)
        print('  →', args.json)

    if not args.keep:
        print('  （临时目录保留:', tmp, '）')
    print('PARITY_PRO_MAX:', 'ALL GREEN' if all_ok else 'FAILED')
    return 0 if all_ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
