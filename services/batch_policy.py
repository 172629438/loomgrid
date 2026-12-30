from __future__ import annotations

import ctypes
import logging
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass


log = logging.getLogger(__name__)


_TABLE_NUMBER_RE = re.compile(r"表号[：:\s]*(\d+)")


@dataclass(frozen=True, slots=True)
class WorkerPlan:
    plot_workers: int
    scan_workers: int
    messages: tuple[str, ...] = ()


def maximum_file_size(
    file_paths: Iterable[str],
) -> int:
    maximum = 0

    for path in file_paths:
        try:
            size = os.path.getsize(path)
        except OSError:
            log.debug(
                "无法读取文件大小: %s",
                path,
                exc_info=True,
            )
            continue

        maximum = max(maximum, size)

    return maximum


def resolve_worker_plan(
    *,
    plot_workers: int,
    scan_workers: int,
    maximum_size: int,
    huge_file_size: int,
    available_bytes: int | None,
    commit_free_gb: float | None = None,
) -> WorkerPlan:
    """
    available_bytes=None 表示没有可用的 psutil 内存信息。
    commit_free_gb=None 表示读不到 Windows 提交内存余量（非 Windows 或探测失败）。

    旧版阈值：
        < 1 GB：扫描与绘图均为 1。
        < 2 GB：扫描与绘图分别减半。
    旧版 v2.3 的提交内存钳制：能读到余量时绘图并行度再按
        free_gb * 0.6 / 0.55 收敛（最低 1，只收绘图，不动扫描）。
    """
    plot = max(1, int(plot_workers))
    scan = max(1, int(scan_workers))

    messages: list[str] = []

    if maximum_size > huge_file_size:
        maximum_mb = maximum_size / (1024 * 1024)

        messages.append(
            f"检测到超大文件 ({maximum_mb:.0f}MB)，"
            "将自动降低并行度以避免内存溢出"
        )

    if available_bytes is None:
        if maximum_size > huge_file_size:
            scan = 1

            messages.append(
                "超大文件检测，扫描并行度降至1 "
                "(psutil未安装，无法根据内存调整)"
            )
    else:
        available_gb = available_bytes / (1024 ** 3)

        if available_gb < 1.0:
            plot = 1
            scan = 1

            messages.append(
                "可用内存不足1GB，自动将绘图并行度降至1，"
                "扫描并行度降至1"
            )

        elif available_gb < 2.0:
            plot = max(1, plot // 2)
            scan = max(1, scan // 2)

            messages.append(
                f"可用内存 {available_gb:.1f}GB，"
                f"降低并行度：绘图={plot}，扫描={scan}"
            )

    if commit_free_gb is not None:
        budget = suggest_plot_workers(plot, commit_free_gb)

        if budget < plot:
            messages.append(
                f"提交内存余量 {commit_free_gb:.1f}GB，"
                f"绘图并行度 {plot} → {budget}"
            )
            plot = budget

    return WorkerPlan(
        plot_workers=plot,
        scan_workers=scan,
        messages=tuple(messages),
    )


def available_memory_bytes() -> int | None:
    try:
        import psutil
    except ImportError:
        return None

    try:
        return int(psutil.virtual_memory().available)
    except Exception:
        log.warning(
            "读取可用内存失败",
            exc_info=True,
        )
        return None


# 单个绘图子进程冷启动实测提交内存（numpy+pandas+matplotlib+scipy+PySide6 ≈ 520MB）
_PER_WORKER_COMMIT_GB = 0.55


class _PerformanceInfo(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_uint32),
        ("CommitTotal", ctypes.c_size_t),
        ("CommitLimit", ctypes.c_size_t),
        ("CommitPeak", ctypes.c_size_t),
        ("PhysicalTotal", ctypes.c_size_t),
        ("PhysicalAvailable", ctypes.c_size_t),
        ("SystemCache", ctypes.c_size_t),
        ("KernelTotal", ctypes.c_size_t),
        ("KernelPaged", ctypes.c_size_t),
        ("KernelNonpaged", ctypes.c_size_t),
        ("PageSize", ctypes.c_size_t),
        ("HandleCount", ctypes.c_uint32),
        ("ProcessCount", ctypes.c_uint32),
        ("ThreadCount", ctypes.c_uint32),
    ]


def windows_commit_free_gb() -> float | None:
    """Windows 提交内存余量(GB)。非 Windows 或调用失败返回 None。

    旧版 v2.3 _get_commit_free_gb：psutil 的 virtual_memory().available 只反映物理内存，
    看不到 CommitLimit；页文件偏小的机器上，物理内存看着充裕、提交内存却已耗尽，
    子进程会在启动阶段直接被系统终止（BrokenProcessPool）。
    """
    try:
        pi = _PerformanceInfo()
        pi.cb = ctypes.sizeof(pi)
        if not ctypes.WinDLL("psapi").GetPerformanceInfo(
            ctypes.byref(pi), pi.cb
        ):
            return None
        return (pi.CommitLimit - pi.CommitTotal) * pi.PageSize / (1024 ** 3)
    except Exception:
        return None


def suggest_plot_workers(configured: int, free_gb: float | None) -> int:
    """按提交内存余量收敛绘图并行度（旧版 v2.3 _suggest_plot_workers）。

    读不到余量时原样返回 configured。
    """
    configured = max(1, int(configured))

    if free_gb is None:
        return configured

    budget = max(1, int(free_gb * 0.6 / _PER_WORKER_COMMIT_GB))

    return min(configured, budget)


def extract_table_number_fallback(
    file_path: str,
) -> str:
    match = _TABLE_NUMBER_RE.search(
        os.path.basename(file_path)
    )

    return match.group(1) if match else ""


def mapping_timeout_seconds(
    config_manager,
) -> int:
    try:
        return int(
            config_manager.app_set("mapping_timeout", 60) or 60
        )
    except Exception:
        return 60


def mapping_timeout_message(
    timeout_seconds: int,
) -> str:
    return (
        f"映射超时({timeout_seconds}s)，处理已中止。"
        "若要继续请重新开始（映射对话框里可选「跳过」）。"
    )


def scan_skipped_message(
    file_path: str,
    sheet: str,
    result: dict,
) -> str:
    skipped = result.get("skipped", "")

    reason = {
        "empty_sheet": "工作表无数据行（只有表头或完全为空）",
        "no_valid_rows": "所有行的日期都无法识别",
    }.get(skipped, skipped)

    dropped = result.get("dropped")

    extra = f"，共 {dropped} 行" if dropped else ""

    return (
        f"跳过 {os.path.basename(file_path)} / "
        f"{sheet}：{reason}{extra}"
    )


def dropped_rows_message(
    file_path: str,
    sheet: str,
    dropped_rows: int,
) -> str:
    return (
        f"[{os.path.basename(file_path)}/{sheet}] "
        f"{dropped_rows} 行的日期无法识别，已跳过"
    )
