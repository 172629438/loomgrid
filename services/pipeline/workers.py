# -*- coding: utf-8 -*-
"""共享绘图执行层（ADR-0001 §D3 / ADR-0003）。

承接 Fusion 的 _ManagedProcessPool + _execute_plot_tasks 语义：
ProcessPoolExecutor → 由调用方注入的 submit 适配（Pro: plotting.curves 的 worker；
Pro Max: ultra_plot 的 worker）；取消时 cancel_futures。
"""
from __future__ import annotations

import multiprocessing as mp
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

from core.ingest import _translate_error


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
                   indices=None, *, submit, queue_progress=True):
    """跑绘图任务。返回 (all_paths, failed_tasks)；
    若传了 indices（与 worker_args 同序的 orig index），额外返回第三个
    failed_indexed=[(orig_idx, message), ...]（供「重试失败项」定位，GPT Pro 完成页设计），
    以及第四个 path_by_index={orig_idx: 实际落盘路径}（C2-5：报告按组回填，不靠 `_N` 后缀猜）。

    submit(executor, args, cancel_event, progress_queue) -> Future：各端的 worker 适配。
    queue_progress=True 时从 progress_queue 累计完成数（Pro）；False 时每完成一个 future +1（Pro Max）。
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
        futures = [submit(executor, args, cancel_event, progress_queue) for args in worker_args]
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

            if queue_progress:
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
            else:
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
