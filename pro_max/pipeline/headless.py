# -*- coding: utf-8 -*-
"""Pro Max 的无头全流程适配 —— 共享实现见 services.pipeline.headless。"""
from __future__ import annotations

from pro_max.pipeline import stages, workers
from pro_max.pipeline.ultra_provider import get_parser as _ultra_parser
from services.pipeline.headless import run_headless as _run_headless


def run_headless(spec, settings=None, workers_n=1, out_workers=1,
                 make_report=True, log=None):
    return _run_headless(
        spec, settings=settings, workers_n=workers_n, out_workers=out_workers,
        make_report=make_report, log=log,
        stages=stages, workers=workers, long_parser=_ultra_parser(),
    )
