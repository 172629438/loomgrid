# -*- coding: utf-8 -*-
"""Pro Max 的绘图执行层适配 —— 共享实现在 services.pipeline.workers。

Ultra 的绘图栈是它自己的一份（`_draw_curves_core` / `_plot_curves` / `_plot_single_worker`，
实现在 `pro_max/plot/ultra_plot.py`）；本模块只做提交适配，调度/取消/失败归因共用共享实现。
"""
from __future__ import annotations

from pro_max.plot import ultra_plot as _up
from services.pipeline import workers as _shared
from services.pipeline.workers import (  # noqa: F401
    ManagedProcessPool,
    _eta_text,
    make_progress_queue,
)


def _submit(executor, args, cancel_event, progress_queue):
    # Ultra 的签名：9 个位置参数 + cancel_event / output_format 两个关键字
    data, tt, ft, outdir, classify, opts, bill, periods, mult = args
    return executor.submit(
        _up._plot_single_worker, data, tt, ft, outdir, classify, opts,
        bill, periods, mult, cancel_event=cancel_event, output_format='png')


def run_plot_tasks(worker_args, cancel_event, progress_queue, total_charts,
                   actual_workers=1, log=None, progress=None, eta=None,
                   indices=None):
    return _shared.run_plot_tasks(
        worker_args, cancel_event, progress_queue, total_charts,
        actual_workers=actual_workers, log=log, progress=progress, eta=eta,
        indices=indices, submit=_submit, queue_progress=False,
    )
