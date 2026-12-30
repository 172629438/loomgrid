# -*- coding: utf-8 -*-
"""Pro 的绘图执行层适配 —— 共享实现在 services.pipeline.workers。

绘图 worker 用 plotting.curves._plot_single_worker（Fusion 口径），进度走 progress_queue。
"""
from __future__ import annotations

from plotting.curves import _plot_single_worker

from services.pipeline import workers as _shared
from services.pipeline.workers import (  # noqa: F401
    ManagedProcessPool,
    _eta_text,
    make_progress_queue,
)


def _submit(executor, args, cancel_event, progress_queue):
    return executor.submit(_plot_single_worker, *(args + (progress_queue, cancel_event)))


def run_plot_tasks(worker_args, cancel_event, progress_queue, total_charts,
                   actual_workers=1, log=None, progress=None, eta=None,
                   indices=None):
    return _shared.run_plot_tasks(
        worker_args, cancel_event, progress_queue, total_charts,
        actual_workers=actual_workers, log=log, progress=progress, eta=eta,
        indices=indices, submit=_submit, queue_progress=True,
    )
