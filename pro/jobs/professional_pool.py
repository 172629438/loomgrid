from __future__ import annotations

import multiprocessing as mp
import os
import queue
import time

from concurrent.futures import (
    FIRST_COMPLETED,
    ProcessPoolExecutor,
    wait,
)


class ManagedProcessPool:
    def __init__(self, max_workers, cancel_event=None):
        self.cancel_event = cancel_event

        self.executor = ProcessPoolExecutor(
            max_workers=max_workers,
            mp_context=mp.get_context("spawn"),
        )

    def __enter__(self):
        return self.executor

    def __exit__(self, exc_type, exc_value, traceback):
        # 等待正在运行的 worker 协作退出，
        # 避免 Manager 提前销毁后 worker 操作失效代理。
        self.executor.shutdown(
            wait=True,
            cancel_futures=True,
        )


def format_eta(completed, total, elapsed):
    if elapsed <= 0.5 or completed <= 0:
        return ""

    rate = completed / elapsed

    remaining = (
        max(0.0, total - completed) / rate
        if rate > 0 else 0.0
    )

    prefix = f"已完成 {completed}/{total} 张，预计剩余 "

    if remaining > 3600:
        return (
            prefix
            + f"{int(remaining // 3600)}时"
            + f"{int((remaining % 3600) // 60)}分"
        )

    if remaining > 60:
        return (
            prefix
            + f"{int(remaining // 60)}分"
            + f"{int(remaining % 60)}秒"
        )

    return prefix + f"{int(remaining)}秒"


def execute_plot_tasks(
    worker_args,
    config_manager,
    signals,
    cancel_event,
    *,
    worker,
    translate_error=None,
    total_charts=None,
    actual_workers=None,
):
    tasks = list(worker_args)

    total = (
        int(total_charts)
        if total_charts is not None
        else len(tasks)
    )

    workers = (
        int(actual_workers)
        if actual_workers is not None
        else int(config_manager.get_plot_processes())
    )

    workers = max(1, workers)

    all_paths = []
    failures = []

    signals.progress_max.emit(total)
    signals.log.emit(f"开始生成 {total} 张图表...")

    if not tasks or cancel_event.is_set():
        return all_paths, failures

    context = mp.get_context("spawn")

    start = time.monotonic()
    completed = 0

    with context.Manager() as manager:
        shared_cancel = manager.Event()
        progress_queue = manager.Queue()

        def drain():
            nonlocal completed

            while True:
                try:
                    amount = progress_queue.get_nowait()
                except queue.Empty:
                    break

                completed += int(amount)

                signals.progress.emit(completed)

                eta = format_eta(
                    completed,
                    total,
                    time.monotonic() - start,
                )

                if eta:
                    signals.eta.emit(eta)

        with ManagedProcessPool(
            max_workers=workers,
            cancel_event=shared_cancel,
        ) as executor:
            pending = set()

            for args in tasks:
                if cancel_event.is_set():
                    shared_cancel.set()
                    break

                full_args = tuple(args) + (
                    progress_queue,
                    shared_cancel,
                )

                future = executor.submit(worker, *full_args)
                pending.add(future)

            cancellation_logged = False

            while pending:
                if cancel_event.is_set():
                    shared_cancel.set()

                    for future in pending:
                        future.cancel()

                    if not cancellation_logged:
                        signals.log.emit("绘图任务已取消")
                        cancellation_logged = True

                done, pending = wait(
                    pending,
                    timeout=0.1,
                    return_when=FIRST_COMPLETED,
                )

                drain()

                for future in done:
                    if future.cancelled():
                        continue

                    try:
                        ok, message = future.result()

                        if ok:
                            all_paths.append(message)

                            signals.log.emit(
                                f"已生成: {os.path.basename(message)}"
                            )
                        elif "已取消" in str(message):
                            if not cancellation_logged:
                                signals.log.emit("绘图任务已取消")
                                cancellation_logged = True
                        else:
                            text = f"图表失败: {message}"
                            failures.append(text)
                            signals.log.emit(text)

                    except Exception as exc:
                        friendly = (
                            translate_error(type(exc), str(exc))
                            if translate_error is not None
                            else str(exc)
                        )

                        failures.append(f"进程异常: {friendly}")
                        signals.log.emit(f"图表异常: {friendly}")

                drain()

        drain()

    return all_paths, failures


# 旧服务层如使用原函数名，可直接复用这两个兼容名称。
_ManagedProcessPool = ManagedProcessPool
_execute_plot_tasks = execute_plot_tasks
