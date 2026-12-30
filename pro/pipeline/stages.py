# -*- coding: utf-8 -*-
"""Pro 的管线阶段适配 —— 共享实现在 services.pipeline.stages。

Pro 的扫描 worker 用 core.ingest（Fusion 口径）；其余逻辑两端共用一份。
"""
from __future__ import annotations

from core.ingest import _scan_file_worker as _SCAN_WORKER
from services.pipeline import stages as _shared
from services.pipeline.stages import (  # noqa: F401
    _auto_mapping_from_columns,
    _sample_df,
    _scan_completed,
    _table_fallback,
    auto_mapping,
    build_mappings,
    build_scan_tasks,
    columns_of,
    default_preview_settings,
    file_sheets,
    summary_to_dict,
)


def scan_all(mappings, shared_cache=None, workers=1, cancel_event=None,
             log=None, progress=None):
    """阶段 2：用 core.ingest 的扫描 worker 跑共享实现。"""
    return _shared.scan_all(
        mappings, shared_cache=shared_cache, workers=workers,
        cancel_event=cancel_event, log=log, progress=progress,
        scan_worker=_SCAN_WORKER,
    )
