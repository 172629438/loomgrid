# -*- coding: utf-8 -*-
"""Pro Max 的绘图执行层（ADR-0003）。

Ultra 的绘图栈是它自己的一份（`_draw_curves_core` / `_plot_curves` / `_plot_single_worker`，
实现在 `pro_max/plot/ultra_plot.py`，原样抽自 Ultra v3.2.10）；本模块用进程池调它们。
"""
from __future__ import annotations

import multiprocessing as mp
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

from core.ingest import _translate_error
from pro_max.plot import ultra_plot as _up


class ManagedProcessPool:
    """同 Fusion _ManagedProcessPool：取消时不等进程池。"""

    def __init__(self, max_workers, cancel_event=None):
        self.executor = ProcessPoolExecutor(max_workers=max_workers)
        self.cancel_event = cancel_event

    def __enter__(self):
        return self.executor

    def __exit__(self, exc_type, exc_val, exc_tb):
        # 取消时也要 wait：worker 会在 cancel_event 检查点很快退出；不等的话
        # Runner 紧接着 manager.shutdown()，还在跑的 worker 再去摸 Manager 代理会报错。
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
                   actual_workers=1, log=None, progress=None, eta=None,
                   indices=None):
    """跑绘图任务。返回 (all_paths, failed_tasks)。

    若传了 indices（与 worker_args 同序的 orig index，C2-5），额外返回
    failed_indexed 与 path_by_index={orig_idx: 实际落盘路径}（与 Pro 同契约）。
    """
    all_paths = []
    failed_tasks = []
    failed_indexed = []
    path_by_index = {}
    total = total_charts or len(worker_args)
    start = time.time()
    completed = 0

    if log:
        log(f'开始生成 {total} 张图表...')

    with ManagedProcessPool(max_workers=max(1, int(actual_workers)),
                            cancel_event=cancel_event) as executor:
        futures = []
        for args in worker_args:
            # Ultra 的签名：9 个位置参数 + cancel_event / output_format 两个关键字
            data, tt, ft, outdir, classify, opts, bill, periods, mult = args
            futures.append(executor.submit(
                _up._plot_single_worker, data, tt, ft, outdir, classify, opts,
                bill, periods, mult, cancel_event=cancel_event, output_format='png'))
        fut_index = {}
        if indices is not None:
            if len(indices) != len(futures):
                raise ValueError('indices 与 worker_args 长度不一致')
            fut_index = dict(zip(futures, indices))
        for fut in as_completed(futures):
            if cancel_event is not None and cancel_event.is_set():
                for f in futures:
                    f.cancel()
                break
            idx = fut_index.get(fut)
            try:
                ok, msg = fut.result(timeout=120)
                if ok:
                    all_paths.append(msg)
                    if idx is not None:
                        path_by_index[int(idx)] = msg
                    if log:
                        log(f'已生成: {os.path.basename(msg)}')
                else:
                    if '已取消' in str(msg):
                        if log:
                            log('绘图任务已取消')
                    else:
                        failed_tasks.append(f'图表失败: {msg}')
                        if indices is not None:
                            failed_indexed.append((idx, f'图表失败: {msg}'))
                        if log:
                            log(f'图表失败: {msg}')
            except Exception as e:
                friendly = _translate_error(type(e), str(e))
                failed_tasks.append(f'进程异常: {friendly}')
                if indices is not None:
                    failed_indexed.append((idx, f'进程异常: {friendly}'))
                if log:
                    log(f'图表异常: {friendly}')

            completed += 1
            if progress:
                progress(completed, total)
            if eta:
                eta(_eta_text(completed, total, time.time() - start))

    if indices is not None:
        return all_paths, failed_tasks, failed_indexed, path_by_index
    return all_paths, failed_tasks


def make_progress_queue():
    """优先用 mp.Queue（不用 mp.Manager，省一层进程）。"""
    return mp.Queue()
