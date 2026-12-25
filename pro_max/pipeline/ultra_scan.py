# -*- coding: utf-8 -*-
"""pro_max 的扫描 worker —— core.ingest._scan_file_worker 的副本，只换长表分支。

区别只有一处：长表 / 示数分支的 `_scan_long_chunk` 换成 Ultra v3.2.10 的同名函数
（`pro_max/plot/ultra_ingest.py` 里的 `_scan_long_chunk`，原样抽自 Ultra）。
原因：Ultra 的 `_convert_accumulated_to_power` 是 `diff().shift(-1)` 口径（96 点），
core 是 95 点 —— 对拍 A1（长表示数）要按 Ultra 的口径。
"""
from __future__ import annotations

import logging
import os

from core.ingest import (
    _detect_enc,
    _mapping_is_long_shape,
    _read_file_full,
    _resolve_col,
    _scan_wide_chunk,
    _translate_error,
)

from pro_max.plot.ultra_ingest import _scan_long_chunk as _ultra_scan_long_chunk

log = logging.getLogger(__name__)


def scan_file_worker(args):
    fp, sheet, mapping_dict, fallback, cancel_event, shared_cache = args
    if not isinstance(mapping_dict, dict) or 'date_col' not in mapping_dict:
        return {'error': _translate_error(ValueError, f'{fp}/{sheet}: invalid mapping')}
    mapping = mapping_dict
    try:
        ext = os.path.splitext(fp)[1].lower()
        hrow = mapping.get('header_row', 0)
        delimiter = mapping.get('delimiter', ',')
        df = shared_cache.get((fp, sheet)) if shared_cache else None
        if df is None:
            df = _read_file_full(fp, sheet if sheet != "CSV文件" else None, hrow,
                                 _detect_enc(fp) if ext == '.csv' else None, delimiter)
            if shared_cache is not None:
                shared_cache[(fp, sheet)] = df
        if cancel_event.is_set():
            return {'cancelled': True}
        # v3.0fix: 空工作表跳过——0行数据无需扫描,节省列映射时间
        # v2.3.8fix: 但「跳过」不能等于「静默」。返回可识别的 skipped，
        # 由调用方向用户说明，否则用户只知道「少了这个 sheet」。
        if df is not None and len(df) == 0:
            return {'skipped': 'empty_sheet'}
        if _resolve_col(df, mapping['date_col']) is None and not mapping.get('transpose'):
            return {'error': _translate_error(KeyError, f"日期列不存在，可用列: {list(df.columns)}")}
        monthly_stats = {}
        normative = mapping.copy()
        # v2.3.4fix(J4): accumulated 长表形（日期+时间+示数）不该走宽表分支
        _fmt = mapping.get('format_type')
        if _fmt in ('wide', 'wide_transposed') or (_fmt == 'accumulated' and not _mapping_is_long_shape(mapping)):
            _scan_wide_chunk(fp, sheet, normative, df, fallback, monthly_stats, cancel_event)
        else:
            load_col = mapping['load_col']
            if isinstance(load_col, list):
                if not load_col:
                    return {'error': _translate_error(ValueError, "长表 load_col 列表为空")}
                load_col = load_col[0]
            normative['load_col'] = load_col
            _ultra_scan_long_chunk(fp, sheet, normative, df, fallback, monthly_stats, cancel_event)
        dropped = monthly_stats.pop('__dropped__', 0)
        if not monthly_stats:
            # 有行但全部无法归类（日期列全乱码就是这种）——以前返回 []，
            # 界面表现与「这个 sheet 是空的」完全一样。
            return {'skipped': 'no_valid_rows', 'dropped': dropped}
        summaries = []
        for _pos, ((ym, asset), stats) in enumerate(monthly_stats.items()):
            summaries.append({
                'file_path': fp,
                'sheet_name': sheet,
                'asset_value': asset,
                'month_str': ym,
                'date_count': stats['date_count'],
                'time_points': len(stats['time_set']),
                'min_val': stats['min_val'],
                'max_val': stats['max_val'],
                'dates': sorted(stats.get('dates') or []),
                'yearless_samples': stats.get('yearless') or [],
                # GroupSummary.from_dict 只取白名单字段，这个额外字段不会进对象，
                # 但调用方能在构造前读到它并给出提示。
                # 工作表级计数只挂在第一组上：以前每组都写一份 → 消费端每组打印一遍（#28）。
                'dropped_rows': dropped if _pos == 0 else 0,
                'mapping': normative
            })
        return summaries
    except Exception as e:
        log.debug(f"扫描异常: {fp}/{sheet}", exc_info=True)
        return {'error': _translate_error(type(e), str(e))}
