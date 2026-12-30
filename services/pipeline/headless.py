# -*- coding: utf-8 -*-
"""共享的无头（无 Qt）全流程 —— 给对拍脚本 / 回归测试用（ADR-0001 §D9 / ADR-0003）。

与 Runner(QThread) 走同一批 stages / workers 函数，只是没有信号与对话框：
预览设置用 `default_preview_settings()`（全选、默认绘图选项）。

两端差异由调用方注入：stages / workers 模块、以及 DataProvider 的 long_parser。
"""
from __future__ import annotations

import os

from core.models import PlotOptions
from services.provider import DataProvider
from services.export import generate_report

from services.pipeline.cache import ThreadSafeCache


def run_headless(spec, settings=None, workers_n=1, out_workers=1,
                 make_report=True, log=None, *, stages, workers, long_parser=None):
    """跑一遍完整流程。返回 {'mappings','summaries','paths','failed','report','output_dir'}。

    stages / workers：两端的管线模块（pro.pipeline.* 或 pro_max.pipeline.*）。
    long_parser：DataProvider 的长表解析器（Pro Max 传 ultra 口径；Pro 保持默认）。
    """
    def _log(s):
        if log:
            log(s)

    # 1 map
    if spec.mappings:
        mappings = spec.mappings
    else:
        mappings, notes = stages.build_mappings(spec.files, spec.header_row, spec.delimiter)
        for n in notes:
            _log(n)

    # 2 scan
    shared_cache = ThreadSafeCache()
    summaries, _notes = stages.scan_all(mappings, shared_cache=shared_cache,
                                         workers=workers_n, log=log)

    # 3 preload
    provider = DataProvider(spec.csv_encoding, long_parser=long_parser)
    for (fp, sheet), df in shared_cache.items():
        try:
            provider.inject_raw_file(fp, sheet, df)
        except Exception:
            pass

    # 4 设置（默认 = PreviewDialog 默认值）
    if settings is None:
        settings = stages.default_preview_settings(summaries, spec.output_dir)
    selected = list(settings.get('selected_indices', range(len(summaries))))

    plot_options = PlotOptions(
        show_daily=settings.get('show_daily', True),
        show_avg=settings.get('show_avg', True),
        show_max_demand=settings.get('show_max_demand', False),
        fit_types=settings.get('fit_types', []),
        highlight_mode=settings.get('highlight_mode', 'none'),
        show_weekend_bg=settings.get('show_weekend_bg', False),
        legend_position=settings.get('legend_position', 'right'),
        mark_anomalies=settings.get('mark_anomalies', False),
        dark_theme=settings.get('dark_theme', False),
    )
    global_multiplier = settings.get('global_multiplier', 1.0)
    per_group_multiplier = settings.get('per_group_multiplier', {}) or {}
    per_group_billing = settings.get('per_group_billing', {}) or {}
    billing_dict = settings.get('billing_dict', {}) or {}
    title_template = settings.get('title_template', '{table_no}_{year_month}_负荷曲线')
    filename_template = settings.get('filename_template', '{table_no}_{year_month}_负荷曲线')
    output_dir = settings.get('output_dir', spec.output_dir) or spec.output_dir
    classify_by_asset = settings.get('classify_by_asset', False)
    price_periods = settings.get('price_periods', {}) or {}
    highlight_flags = settings.get('highlight_flags') or {}

    # 5 tasks
    failed = []
    worker_args = []
    indices = []
    for orig_idx in selected:
        summary = summaries[orig_idx]
        data = provider.get_group_data(summary)
        if not data:
            err = provider.get_load_error(summary)
            failed.append(f"{summary.asset_value or '未命名'} - {summary.month_str} ({err or '无数据'})")
            continue
        mult = per_group_multiplier.get(orig_idx, global_multiplier)
        bill = per_group_billing.get(orig_idx) or billing_dict.get(orig_idx)
        opts = plot_options
        if not highlight_flags.get(orig_idx, True):
            opts = PlotOptions(**{**opts.to_dict(), 'highlight_mode': 'none'})
        worker_args.append((data, title_template, filename_template, output_dir,
                            classify_by_asset, opts, bill, price_periods, mult))
        indices.append(orig_idx)

    # 6 generate
    paths = []
    path_by_index = {}
    if worker_args:
        os.makedirs(output_dir, exist_ok=True)
        paths, more_failed, _failed_indexed, path_by_index = workers.run_plot_tasks(
            worker_args, cancel_event=None, progress_queue=None,
            total_charts=len(worker_args), actual_workers=out_workers,
            log=log, indices=indices)
        failed.extend(more_failed)

    # C2-5：导出端回传的「组 → 实际落盘路径」权威表（报告不再靠 `_N` 后缀猜）
    produced = [
        (summaries[int(idx)], path)
        for idx, path in (path_by_index or {}).items()
        if 0 <= int(idx) < len(summaries)
    ]

    # 7 report
    report = None
    if make_report and (paths or failed):
        try:
            report = generate_report(paths, failed, summaries, output_dir, filename_template,
                                     produced=produced)
        except Exception as e:
            _log(f'报告生成失败: {e}')

    return {
        'mappings': mappings,
        'summaries': summaries,
        'paths': paths,
        'failed': failed,
        'report': report,
        'output_dir': output_dir,
    }
