# -*- coding: utf-8 -*-
"""多格式负荷数据 → 自动映射 → 扫描 → 数据（峰值/总电量/点数/天数）矩阵。

用法： python tools/data_format_matrix.py
输出： build_release/ui_review/data_format_matrix.json + 控制台表

「自动识别」走 pro.pipeline.stages.build_mappings（= MappingDialog 的「智能识别」
入口同源：_smart_classify_columns）。对每种格式：自动映射结果 + 扫描分组数 +
每组 stats 对比 fixture 真值（最大/总和/点数/天数）。
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))

import _e2e_fixtures as fx  # noqa: E402
from pro.pipeline.stages import build_mappings, scan_all  # noqa: E402
from services.provider import DataProvider  # noqa: E402


def _write_csv(path, df_or_text):
    if isinstance(df_or_text, str):
        io.open(path, 'w', encoding='utf-8', newline='').write(df_or_text)
    else:
        df_or_text.to_csv(path, index=False, encoding='utf-8')
    return path


def _mk_csv_wide(tmp):
    """宽表 96 × CSV 版（日期 + 96 列时刻）。"""
    dates, times, load = fx.make_truth()
    df = pd.DataFrame(load, columns=times)
    df.insert(0, '日期', dates)
    p = _write_csv(os.path.join(tmp, 'wide_96.csv'), df)
    return {'path': p, 'truth': fx.truth_stats(load), 'dates': dates,
            'times': times, 'load': load, 'expect_points': 96, 'expect_days': len(dates)}


def _mk_csv_long(tmp):
    """长表 CSV 版：采集时间 + 有功功率（同一列里带日期+时间）。"""
    dates, times, load = fx.make_truth()
    rows = []
    for d, date in enumerate(dates):
        for pt, t in enumerate(times):
            rows.append({'采集时间': f'{date} {t}', '有功功率': load[d, pt]})
    df = pd.DataFrame(rows)
    p = _write_csv(os.path.join(tmp, 'long_96.csv'), df)
    return {'path': p, 'truth': fx.truth_stats(load), 'dates': dates,
            'times': times, 'load': load, 'expect_points': 96, 'expect_days': len(dates)}


def _mk_dirty_csv(tmp):
    """脏数据：空行 + 缺列 + 乱码行 + 正常行混合。"""
    dates, times, load = fx.make_truth()
    df = pd.DataFrame(load, columns=times)
    df.insert(0, '日期', dates)
    lines = [','.join(['日期'] + list(times))]
    for i, row in enumerate(df.itertuples(index=False)):
        if i == 1:
            lines.append('')  # 空行
            continue
        if i == 2:
            lines.append('乱码行,xxx,yyy,')  # 乱码 + 缺列
            continue
        lines.append(','.join(str(x) for x in row))
    p = _write_csv(os.path.join(tmp, 'dirty_wide.csv'), '\n'.join(lines) + '\n')
    return {'path': p, 'truth': fx.truth_stats(load), 'dates': dates, 'times': times,
            'load': load, 'expect_points': 96, 'expect_days': len(dates),
            'expect_min_days': len(dates) - 2,
            'manual': {'date_col': '日期', 'load_col': list(times), 'asset_col': None,
                       'format_type': 'wide', 'header_row': 0, 'delimiter': ',',
                       'transpose': False, 'time_col': None}}


def _mk_transposed_fullday(tmp):
    """转置宽表 · 全天 30 分钟粒度（48 时刻，跨度 23.5h）——
    fixture 的 make_wide_transposed(48) 只取 00:00-11:45 半天（跨度 11.75h），
    `_detect_transposed_wide` 的跨度下限 12h 会把它拒掉（见限制）。这里补一个全天样本。"""
    times = [f'{h:02d}:{m:02d}' for h in range(24) for m in (0, 30)]
    dates = ['2026-07-01', '2026-07-02']
    data = {'时刻': times}
    for d, date in enumerate(dates):
        data[date] = [d * 1000 + p for p in range(len(times))]
    df = pd.DataFrame(data)
    p = os.path.join(tmp, 'transposed_fullday_48.xlsx')
    df.to_excel(p, index=False)
    load = np.array([[d * 1000 + p2 for p2 in range(len(times))] for d in range(len(dates))],
                    dtype=float)
    return {'path': p, 'truth': fx.truth_stats(load), 'dates': dates, 'times': times,
            'load': load, 'expect_points': len(times), 'expect_days': len(dates)}


def _build_cases(tmp):
    out = []
    d = os.path.join(tmp, 'wide96')
    os.makedirs(d, exist_ok=True)
    c = fx.make_wide(d)
    out.append(('宽表96_xlsx', c['path'], c))

    d = os.path.join(tmp, 'wide48')
    os.makedirs(d, exist_ok=True)
    c = fx.make_wide(d, n_points=48)
    out.append(('宽表48_xlsx', c['path'], c))

    d = os.path.join(tmp, 'long')
    os.makedirs(d, exist_ok=True)
    c = fx.make_long(d)
    out.append(('长表_采集时间_xlsx', c['path'], c))

    d = os.path.join(tmp, 'acc')
    os.makedirs(d, exist_ok=True)
    c = fx.make_wide_accumulated(d)
    out.append(('宽表示数_差分_xlsx', c['path'], c))

    d = os.path.join(tmp, 'trans')
    os.makedirs(d, exist_ok=True)
    c = fx.make_wide_transposed(d, n_points=48)
    out.append(('转置宽表_xlsx', c['path'], c))

    d = os.path.join(tmp, 'trans48')
    os.makedirs(d, exist_ok=True)
    out.append(('转置宽表_全天48点_xlsx', None, _mk_transposed_fullday(d)))

    d = os.path.join(tmp, 'yearless')
    os.makedirs(d, exist_ok=True)
    c = fx.make_wide_yearless(d)
    out.append(('无年份日期_xlsx', c['path'], c))

    d = os.path.join(tmp, 'multiasset')
    os.makedirs(d, exist_ok=True)
    c = fx.make_long_two_assets(d)
    out.append(('多资产_长表_xlsx', c['path'], c))

    d = os.path.join(tmp, 'csvwide')
    os.makedirs(d, exist_ok=True)
    out.append(('宽表96_csv', None, _mk_csv_wide(d)))

    d = os.path.join(tmp, 'csvlong')
    os.makedirs(d, exist_ok=True)
    out.append(('长表_csv', None, _mk_csv_long(d)))

    d = os.path.join(tmp, 'dirty')
    os.makedirs(d, exist_ok=True)
    out.append(('脏数据_csv', None, _mk_dirty_csv(d)))

    d = os.path.join(tmp, 'cn')
    os.makedirs(d, exist_ok=True)
    c = fx.make_wide_cn(d)
    out.append(('中文年月_宽表_xlsx', c['path'], c))

    return out


def _case_stats(case, path):
    """对单个文件：自动映射 → 扫描 → 汇总数据指标。"""
    rec = {'file': os.path.basename(path)}
    try:
        mappings, notes = build_mappings([path], header_row=0, delimiter=',', skip_empty=True)
        rec['notes'] = notes
        if path not in mappings:
            rec['auto_mapping'] = None
            rec['ok'] = False
            rec['why'] = '自动映射未命中（build_mappings 无该文件）'
            return rec
        sm = mappings[path]['sheets']
        sheet, mapping = next(iter(sm.items()))
        rec['sheet'] = sheet
        rec['auto_mapping'] = {k: mapping.get(k) for k in
                               ('format_type', 'date_col', 'time_col', 'asset_col')}
        rec['auto_mapping']['load_col'] = (list(mapping.get('load_col') or [])[:3] +
                                           (['…'] if len(mapping.get('load_col') or []) > 3 else []))
        summaries, scan_notes = scan_all(mappings, workers=1)
        rec['scan_notes'] = scan_notes[-3:]
        rec['groups'] = len(summaries)
        if not summaries:
            rec['ok'] = False
            rec['why'] = '扫描后无分组'
            return rec

        prov = DataProvider()
        stats = []
        for s in summaries:
            data = prov.get_group_data(s)
            arr = np.asarray(data.get('load_array'), dtype=float) if data else None
            if arr is None or arr.size == 0:
                stats.append({'asset': getattr(s, 'asset_value', ''), 'empty': True})
                continue
            stats.append({
                'asset': s.asset_value, 'month': s.month_str,
                'days': int(arr.shape[0]), 'points': int(arr.shape[1]),
                'max': round(float(np.nanmax(arr)), 3),
                'sum': round(float(np.nansum(arr)), 3),
                'min': round(float(np.nanmin(arr)), 3),
            })
        rec['stats'] = stats
        rec['ok'] = True
        return rec
    except Exception as e:  # noqa: BLE001
        rec['ok'] = False
        rec['why'] = repr(e)
        return rec


def _manual_stats(path, mapping):
    """手动选映射（映射对话框里手动选格式/列）后的扫描指标。"""
    from pro.pipeline.stages import file_sheets

    sheets = file_sheets(path) or ['CSV文件']
    sheet = sheets[0]
    mappings = {path: {'sheets': {sheet: dict(mapping)}, 'is_single': True, 'apply_all': False}}
    summaries, notes = scan_all(mappings, workers=1)
    st = []
    prov = DataProvider()
    for s in summaries:
        data = prov.get_group_data(s)
        arr = np.asarray(data.get('load_array'), dtype=float) if data else None
        if arr is None or arr.size == 0:
            st.append({'empty': True})
            continue
        st.append({'days': int(arr.shape[0]), 'points': int(arr.shape[1]),
                   'max': round(float(np.nanmax(arr)), 3),
                   'sum': round(float(np.nansum(arr)), 3)})
    return {'groups': len(summaries), 'stats': st, 'notes': notes[-3:]}


def main():
    tmp = tempfile.mkdtemp(prefix='lg_fmt_matrix_')
    cases = _build_cases(tmp)
    out = []
    print('%-22s %-10s %-8s %-9s %s' % ('格式', '自动映射', '组数', '天数/点数', '峰值/总电量'))
    for tag, _p, case in cases:
        path = case['path']
        rec = _case_stats(case, path)
        rec['tag'] = tag
        truth = case.get('truth')
        if truth:
            rec['truth'] = {'max': truth['max'], 'sum': truth['sum'],
                            'days': truth['days'], 'points': truth['points']}
        manual = case.get('mapping') or case.get('manual')
        if manual and (not rec.get('ok') or '示数' in tag):
            try:
                rec['manual'] = _manual_stats(path, manual)
            except Exception as e:  # noqa: BLE001
                rec['manual'] = {'error': repr(e)}
        out.append(rec)

        am = rec.get('auto_mapping')
        am_s = ('%s/%s' % (am['format_type'], am.get('date_col'))) if am else '—'
        st = rec.get('stats') or []
        g = rec.get('groups', 0)
        if st and st[0].get('days') is not None:
            dp = '%d天/%d点' % (st[0]['days'], st[0]['points'])
            mx = '%.0f/%.0f' % (st[0]['max'], st[0]['sum'])
        elif st and st[0].get('empty'):
            dp = '空数据'
            mx = '-'
        else:
            dp = '-'
            mx = '-'
        print('%-22s %-10s %-8s %-9s %s %s' % (
            tag, am_s[:10], str(g), dp, mx,
            '' if rec.get('ok') else ('  ✗ ' + str(rec.get('why', ''))[:60])))
        if truth:
            print('    truth: %d天/%d点 max=%.0f sum=%.0f' % (
                truth['days'], truth['points'], truth['max'], truth['sum']))

    outp = os.path.join(ROOT, 'build_release', 'ui_review', 'data_format_matrix.json')
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    json.dump(out, open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('->', outp)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
