# -*- coding: utf-8 -*-
"""补测：pro/model/professional_plot.py（cov2 8.8%）—— prepare_preview / render_preview / preview_snapshot。"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest


def _fixture():
    from core.periods import PeriodType
    from core.spaces import compute_segmented_spaces
    from pro.model.professional import MonthSpaces

    n = 96
    hours = np.arange(n) / 4.0
    labels = [f"{int(h):02d}:{int(round((h % 1) * 60)):02d}" for h in hours]
    day1 = 620.0 + 260.0 * np.sin((hours - 6.0) / 24.0 * 2.0 * np.pi) ** 2
    day2 = 540.0 + 200.0 * np.cos((hours - 8.0) / 24.0 * 2.0 * np.pi) ** 2
    arr = np.stack([day1, day2])
    segments = [
        {"type": PeriodType.CHARGE, "start": 0.0, "end": 8.0, "label": "充电", "sub_periods": []},
        {"type": PeriodType.DISCHARGE, "start": 17.0, "end": 22.0, "label": "放电", "sub_periods": []},
    ]
    billing = {"value": 800.0}
    charge, discharge, cl, dl = compute_segmented_spaces(
        arr, labels, segments, billing=billing, mode="A", rated_power=None, ignore_negative=False,
    )
    item = MonthSpaces(
        segments=segments,
        charge=[np.asarray(a, dtype=float) for a in charge],
        discharge=[np.asarray(a, dtype=float) for a in discharge],
        charge_labels=list(cl),
        discharge_labels=list(dl),
        billing=billing,
        multiplier=1.0,
    )
    model = SimpleNamespace(
        work={"2025-01": {"time_labels": labels, "load_array": arr}},
        spaces={"2025-01": item},
        mode="A",
        p=SimpleNamespace(rated_power=300.0, ignore_negative=False),
    )
    return model, arr, labels


def test_prepare_preview_shapes_and_energy_check():
    from pro.model.professional_plot import prepare_preview

    model, arr, labels = _fixture()
    prepared = prepare_preview(model, "2025-01", 1)
    assert prepared["month"] == "2025-01" and prepared["day"] == 1
    assert prepared["maxDay"] == 2
    assert len(prepared["hours"]) == len(prepared["load"]) == 96
    assert prepared["cap"] == 800.0 and prepared["mode"] == "A"
    assert isinstance(prepared["charge"]["ok"], bool)
    assert isinstance(prepared["discharge"]["ok"], bool)
    assert prepared["charge"]["ok"] is True and prepared["discharge"]["ok"] is True
    assert prepared["pvEnergy"] >= 0.0
    assert np.all(np.asarray(prepared["chargeCurve"]) >= 0.0)
    # day 超出范围 → 夹到最大日
    clamped = prepare_preview(model, "2025-01", 99)
    assert clamped["day"] == 2 and clamped["maxDay"] == 2


def test_prepare_preview_error_paths():
    from pro.model.professional_plot import prepare_preview

    model, arr, labels = _fixture()
    with pytest.raises(ValueError):
        prepare_preview(model, "2030-01", 1)            # 该月没有数据
    bad = SimpleNamespace(**vars(model))
    bad.work = {"2025-01": {"time_labels": labels, "load_array": np.ones((2, 4))}}
    with pytest.raises(ValueError):
        prepare_preview(bad, "2025-01", 1)              # 列数与时间标签不一致
    noitem = SimpleNamespace(**vars(model))
    noitem.spaces = {}
    with pytest.raises(ValueError):
        prepare_preview(noitem, "2025-01", 1)           # 未生成空间测算
    notime = SimpleNamespace(**vars(model))
    notime.work = {"2025-01": {"time_labels": ["25:00"] * 96, "load_array": arr}}
    with pytest.raises(ValueError):
        prepare_preview(notime, "2025-01", 1)           # 无有效时间刻度


def test_render_preview_and_snapshot_png_data_url():
    from pro.model.professional_plot import preview_snapshot, render_preview

    model, _arr, _labels = _fixture()
    from pro.model.professional_plot import prepare_preview

    prepared = prepare_preview(model, "2025-01", 1)
    url = render_preview(prepared)
    assert url.startswith("data:image/png;base64,") and len(url) > 2000
    snap = preview_snapshot(model, "2025-01", 2)
    assert snap["day"] == 2 and snap["error"] == "" and snap["maxDay"] == 2
    assert snap["source"].startswith("data:image/png;base64,")
    assert set(snap) >= {"month", "day", "maxDay", "charge", "discharge", "pvEnergy", "source"}
