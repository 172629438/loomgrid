# -*- coding: utf-8 -*-
"""Pro 的绘图执行层（ADR-0001 §D3：pipeline/workers.py）。

承接 Fusion 的 _ManagedProcessPool + _execute_plot_tasks（6707-6773），
语义照抄：ProcessPoolExecutor → plotting.curves._plot_single_worker；
取消时 shutdown(wait=False, cancel_futures=True)。
"""
from __future__ import annotations

import multiprocessing as mp
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

from core.ingest import _translate_error
from plotting.curves import _plot_single_worker


class ManagedProcessPool:
    """同 Fusion _ManagedProcessPool：取消时不等进程池。"""

    def __init__(self, max_workers, cancel_event=None):
        self.executor = ProcessPoolExecutor(max_workers=max_workers)
        self.cancel_event = cancel_event

    def __enter__(self):
        return self.executor

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.cancel_event is not None and self.cancel_event.is_set():
            self.executor.shutdown(wait=False, cancel_futures=True)
        else:
            self.executor.shutdown(wait=True, cancel_futures=True)
        return False


def _eta_text(completed, total, elapsed):
    if elapsed <= 0.5 or completed <= 0:
        return ''
    rate = completed / elapsed
    remaining = (total - completed) / rate if rate > 0 else 0
    if remaining > 3600:
        return f'已完成 {completed}/{total} 张，预计剩余 {int(remaining // 3600)}时{int((remaining % 3600) // 60)}分'
    if remaining > 60:
        return f'已完成 {completed}/{total} 张，预计剩余 {int(remaining // 60)}分{int(remaining % 60)}秒'
    return f'已完成 {completed}/{total} 张，预计剩余 {int(remaining)}秒'


def run_plot_tasks(worker_args, cancel_event, progress_queue, total_charts,
                   actual_workers=1, log=None, progress=None, eta=None):
    """跑绘图任务。返回 (all_paths, failed_tasks)。"""
    all_paths = []
    failed_tasks = []
    total = total_charts or len(worker_args)
    start = time.time()
    completed = 0

    if log:
        log(f'开始生成 {total} 张图表...')

    with ManagedProcessPool(max_workers=max(1, int(actual_workers)),
                            cancel_event=cancel_event) as executor:
        futures = [executor.submit(_plot_single_worker, *(args + (progress_queue, cancel_event)))
                   for args in worker_args]
        for fut in as_completed(futures):
            if cancel_event is not None and cancel_event.is_set():
                for f in futures:
                    f.cancel()
                break
            try:
                ok, msg = fut.result(timeout=120)
                if ok:
                    all_paths.append(msg)
                    if log:
                        log(f'已生成: {os.path.basename(msg)}')
                else:
                    if '已取消' in str(msg):
                        if log:
                            log('绘图任务已取消')
                    else:
                        failed_tasks.append(f'图表失败: {msg}')
                        if log:
                            log(f'图表失败: {msg}')
            except Exception as e:
                friendly = _translate_error(type(e), str(e))
                failed_tasks.append(f'进程异常: {friendly}')
                if log:
                    log(f'图表异常: {friendly}')

            while progress_queue is not None and not progress_queue.empty():
                try:
                    inc = progress_queue.get_nowait()
                    completed += inc
                    if progress:
                        progress(completed, total)
                    if eta:
                        eta(_eta_text(completed, total, time.time() - start))
                except Exception:
                    break

    return all_paths, failed_tasks


def make_progress_queue():
    """优先用 mp.Queue（不用 mp.Manager，省一层进程）。"""
    return mp.Queue()
