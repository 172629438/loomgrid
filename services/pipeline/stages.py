# -*- coding: utf-8 -*-
"""四阶段纯函数（ADR-0001 §D3 / ADR-0003）—— 两端共用的无 Qt 管线阶段。

共享层：Pro 注入 core.ingest 的扫描 worker，Pro Max 注入 ultra_scan 的扫描 worker；
其余逻辑一份实现，避免「一端修了另一端漏」。

对应关系（账本行号）：
    parse_and_map   ← ProcessingThread._parse_and_map  (Fusion 7423-7502)
    scan_prepare    ← ProcessingThread._scan_and_prepare (7504-7574)
    preload         ← ProcessingThread._preload_data     (7576-7584)
    build_chart_tasks ← ProcessingThread._generate_charts 的 args 组装 (7692-7717)

这里不 import Qt：可以给 QML 桥用，也可以给对拍脚本用。
"""
from __future__ import annotations

import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd

from core.ingest import (
    _detect_enc,
    _parse_file_meta_worker,
    _safe_read_excel,
    _scan_file_worker,
    _smart_classify_columns,
    _translate_error,
    get_columns_fast,
)
from core.models import GroupSummary


def file_sheets(fp):
    """文件 → 工作表名列表（同 ProcessingThread._parse_and_map 的取法）。"""
    try:
        _, sheets = _parse_file_meta_worker(fp)
    except Exception:
        return []
    return sheets or []


def _sample_df(fp, sheet, hrow=0, delimiter=','):
    """读前 100 行样本（同 MappingDialog 的样本口径），失败返回 None。

    delimiter 必须与 get_columns_fast 同口径：分号/制表符 CSV 不传 sep 时，
    列名按 delimiter 读、样本按逗号读 → cols 对不上 sample 列（verify-11-14-p1 #24）。
    """
    try:
        if os.path.splitext(fp)[1].lower() == '.csv':
            e = _detect_enc(fp)
            df = pd.read_csv(fp, encoding=e, nrows=100, header=hrow, sep=delimiter)
        else:
            df = _safe_read_excel(fp, sheet=sheet if sheet != 'CSV文件' else 0,
                                  nrows=100, header=hrow)
        df.columns = [str(c) for c in df.columns]
        return df
    except Exception:
        return None


def columns_of(fp, sheet, hrow=0, delimiter=','):
    """某文件的列名表（给映射对话框用）。"""
    try:
        return list(get_columns_fast(fp, sheet if sheet != 'CSV文件' else None, hrow, 'auto', delimiter) or [])
    except Exception:
        return []


def auto_mapping(fp, sheet, hrow=0, delimiter=','):
    """智能识别列映射 —— 等价于 MappingDialog._run_auto_recommendation
    （_smart_classify_columns 命中） + _ok() 组装出的 result 形状。

    返回 mapping dict；识别不出来返回 None。
    """
    try:
        cols = get_columns_fast(fp, sheet if sheet != 'CSV文件' else None, hrow, 'auto', delimiter)
    except Exception:
        return None
    return _auto_mapping_from_columns(fp, sheet, cols, hrow, delimiter)


def _auto_mapping_from_columns(fp, sheet, cols, hrow=0, delimiter=','):
    """基于已读取的列名推荐映射，避免映射对话框重复获取表头。"""
    if not cols:
        return None

    sample = _sample_df(fp, sheet, hrow, delimiter)
    rec = _smart_classify_columns(cols, sample)
    if not rec or 'date_col' not in rec:
        return None

    fmt = rec.get('format_type') or 'long'
    load_col = rec.get('load_col')
    if isinstance(load_col, str):
        load_col = [load_col]

    mapping = {
        'date_col': rec['date_col'],
        'time_col': rec.get('time_col') or None,
        'asset_col': rec.get('asset_col') or None,
        'load_col': load_col,
        'format_type': fmt,
        'header_row': hrow,
        'delimiter': delimiter,
        'convert_accumulated': fmt == 'accumulated',
    }
    if rec.get('transpose'):
        mapping['transpose'] = True
    return mapping


def build_mappings(files, header_row=0, delimiter=',', skip_empty=True,
                   midnight_24_belongs_to='auto'):
    """阶段 1 的自动版：每个文件 → {sheet: mapping}。

    返回 (mappings, notes)：
        mappings[fp] = {'sheets': {sheet: mapping}}   （同 _normalize_mapping 的返回形状）
        notes: 逐文件的一行说明（给人看的日志）
    midnight_24_belongs_to：K5 口径共存（非 auto 时补进 mapping）。
    """
    mappings = {}
    notes = []
    for fp in files:
        fname = os.path.basename(fp)
        sheets = file_sheets(fp)
        if not sheets:
            notes.append(f'文件解析失败或没有工作表: {fname}')
            continue
        sheet_maps = {}
        for sheet in sheets:
            m = auto_mapping(fp, sheet, header_row, delimiter)
            if m:
                if midnight_24_belongs_to != 'auto':
                    m.setdefault('midnight_24_belongs_to', midnight_24_belongs_to)
                sheet_maps[sheet] = m
            elif not skip_empty:
                notes.append(f'无法自动识别列映射: {fname} [{sheet}]')
        if sheet_maps:
            mappings[fp] = {'sheets': sheet_maps, 'is_single': len(sheet_maps) == 1,
                            'apply_all': False}
            notes.append(f'自动映射: {fname}（{len(sheet_maps)} 个工作表）')
        else:
            notes.append(f'跳过（没有可用的映射）: {fname}')
    return mappings, notes


def _table_fallback(fp):
    """文件名里「表号：123」的兜底号（同 Fusion _scan_and_prepare）。"""
    tb_match = re.search(r'表号[：:\s]*(\d+)', os.path.basename(fp))
    return tb_match.group(1) if tb_match else ''


def build_scan_tasks(mappings, shared_cache=None):
    """阶段 2 的输入：与 Fusion 的 task tuple 完全同形。"""
    tasks = []
    cancel_events = {}
    for fp, mapping_info in mappings.items():
        fallback = _table_fallback(fp)
        for sheet, smap in mapping_info['sheets'].items():
            ce = threading.Event()
            cancel_events[(fp, sheet)] = ce
            tasks.append((fp, sheet, smap, fallback, ce, shared_cache))
    return tasks, cancel_events


_CANCEL_POLL_SECONDS = 0.1


def _scan_completed(futures, cancel_events, cancel_event):
    """保持 as_completed 的消费方式，同时及时向 worker 传播取消。"""
    if cancel_event is None:
        yield from as_completed(futures)
        return

    stopped = threading.Event()

    def propagate_cancel():
        while not stopped.is_set():
            if cancel_event.is_set():
                for ce in cancel_events.values():
                    ce.set()
                for fut in futures:
                    fut.cancel()
                return
            stopped.wait(_CANCEL_POLL_SECONDS)

    watcher = threading.Thread(
        target=propagate_cancel,
        name='LoomGridScanCancel',
        daemon=True,
    )
    watcher.start()
    try:
        yield from as_completed(futures)
    finally:
        stopped.set()
        watcher.join()


def scan_all(mappings, shared_cache=None, workers=1, cancel_event=None,
             log=None, progress=None, scan_worker=None):
    """阶段 2：线程池跑扫描 worker → (summaries, notes)。

    scan_worker 为 None 时用 core.ingest 的默认扫描器（Fusion 口径）。
    """
    tasks, cancel_events = build_scan_tasks(mappings, shared_cache)
    summaries = []
    notes = []
    total = len(tasks)
    done = 0

    def _log(s):
        notes.append(s)
        if log:
            log(s)

    if not tasks or (cancel_event is not None and cancel_event.is_set()):
        return summaries, notes

    worker_fn = scan_worker or _scan_file_worker
    with ThreadPoolExecutor(max_workers=max(1, int(workers))) as executor:
        futures = {executor.submit(worker_fn, t): (t[0], t[1]) for t in tasks}
        completed = _scan_completed(futures, cancel_events, cancel_event)
        for fut in completed:
            if cancel_event is not None and cancel_event.is_set():
                for ce in cancel_events.values():
                    ce.set()
                executor.shutdown(wait=False, cancel_futures=True)
                completed.close()
                break
            fp, sheet = futures[fut]
            done += 1
            if progress:
                progress(done, total)
            try:
                # as_completed 只产出已完成的 future，此处无需再次设置超时。
                res = fut.result()
            except Exception as e:
                _log(f'扫描异常 ({os.path.basename(fp)}/{sheet}): {_translate_error(type(e), str(e))}')
                continue
            if isinstance(res, dict) and 'error' in res:
                _log(f"扫描错误: {_translate_error(None, res['error'])}")
            elif isinstance(res, dict) and res.get('skipped'):
                why = {'empty_sheet': '工作表无数据行（只有表头或完全为空）',
                       'no_valid_rows': '所有行的日期都无法识别'}.get(res['skipped'], res['skipped'])
                _log(f"跳过 {os.path.basename(fp)} / {sheet}：{why}")
            elif isinstance(res, list):
                for item in res:
                    summaries.append(GroupSummary.from_dict(item))
                    dropped = item.get('dropped_rows') or 0
                    if dropped:
                        _log(f'[{os.path.basename(fp)}/{sheet}] {dropped} 行的日期无法识别，已跳过')
    summaries.sort(key=lambda s: (s.month_str, s.asset_value))
    return summaries, notes


def summary_to_dict(s: GroupSummary) -> dict:
    """给 QML / JSON 的摘要（不把 mapping 全量带出去）。"""
    return {
        'file_path': s.file_path,
        'file_name': os.path.basename(s.file_path),
        'sheet_name': s.sheet_name,
        'asset_value': s.asset_value,
        'month_str': s.month_str,
        'date_count': s.date_count,
        'time_points': s.time_points,
        'min_val': s.min_val,
        'max_val': s.max_val,
    }


def default_preview_settings(summaries, output_dir=''):
    """v0.1 的默认「预览答复」：全选、默认绘图选项（等价 PreviewDialog 默认值）。"""
    return {
        'selected_indices': list(range(len(summaries))),
        'global_multiplier': 1.0,
        'per_group_multiplier': {},
        'per_group_billing': {},
        'billing_dict': {},
        'title_template': '{table_no}_{year_month}_负荷曲线',
        'filename_template': '{table_no}_{year_month}_负荷曲线',
        'output_dir': output_dir,
        'classify_by_asset': False,
        'highlight_flags': {i: True for i in range(len(summaries))},
    }
