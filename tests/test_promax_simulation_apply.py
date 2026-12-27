# -*- coding: utf-8 -*-
"""G-13：SimulationConfigDialog 的 configs → apply_simulation_configs → 模拟月写回。"""
from __future__ import annotations

import numpy as np

from pro_max.professional.model import ProfessionalModel, SourceGroup
from pro_max.professional.simulation_apply import apply_simulation_configs
from pro_max.professional.wiring import build_professional_services


def _group(month: str, value: float, days: int = 2):
    arr = np.full((days, 96), value, dtype=float)
    times = ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)]
    dates = ["%s-%02d" % (month, d + 1) for d in range(days)]
    return SourceGroup(
        index=0, asset="A1", month=month, billing={"value": 600}, multiplier=1.0,
        data={"load_array": arr, "time_labels": times, "date_labels": dates},
    )


def _model():
    services = build_professional_services()
    model = ProfessionalModel("A", services)
    model.load([_group("2025-01", 300.0), _group("2025-02", 200.0)], province="浙江",
               periods={"1": [{"type": "charge", "start": 0, "end": 6},
                              {"type": "discharge", "start": 16, "end": 22}]})
    model.recalculate()
    return model


def test_apply_simulation_average():
    model = _model()
    cfg = {2025: {2: {"src": "1月", "strategy": "平均曲线"}}}
    changed = apply_simulation_configs(model, cfg)
    assert changed == 1
    item = next(it for it in model.monthly_data.values() if str(it.month).endswith("2025-02"))
    assert item.simulated is True
    assert item.load_array.shape == (28, 96)  # 2025-02 有 28 天
    assert float(np.nanmean(item.load_array)) == 300.0  # 取的是 1 月的曲线


def test_apply_simulation_cycle_copy():
    model = _model()
    cfg = {2025: {2: {"src": "1月", "strategy": "循环复制"}}}
    assert apply_simulation_configs(model, cfg) == 1
    item = next(it for it in model.monthly_data.values() if str(it.month).endswith("2025-02"))
    assert item.load_array.shape[0] == 28
    assert np.allclose(item.load_array[0], item.load_array[2])


def test_apply_simulation_noop():
    model = _model()
    assert apply_simulation_configs(model, {}) == 0
    assert apply_simulation_configs(model, None) == 0


def test_apply_simulation_max_demand_days():
    model = _model()
    cfg = {2025: {2: {"src": "1月", "strategy": "最大需量日保留"}}}
    assert apply_simulation_configs(model, cfg) == 1
    item = next(it for it in model.monthly_data.values() if str(it.month).endswith("2025-02"))
    assert item.load_array.shape == (28, 96)


def test_qml_has_auxiliary_simulation_entry():
    from pathlib import Path

    qml = (
        Path(__file__).resolve().parents[1] / "pro_max" / "qml" / "ProfessionalWindow.qml"
    ).read_text(encoding="utf-8")
    assert "bridge.auxiliary.openSimulation()" in qml


def test_tool_fallback_route_opens_professional():
    from pro_max.bridge.app import _tool_fallback_route

    class _FakePreview:
        def __init__(self):
            self.mode = None

        def openProfessional(self, mode):
            self.mode = mode

    p = _FakePreview()
    assert _tool_fallback_route("simulation", p) is True
    assert p.mode == "A"
    assert _tool_fallback_route("diagnosis", p) is True
    assert _tool_fallback_route("unknown_tool", p) is False
    assert _tool_fallback_route("simulation", None) is False


def test_tool_fallback_route_runs_mapped_action():
    from pro_max.bridge.app import _tool_fallback_route

    class _PB:
        def __init__(self):
            self.calls = []

        def runAction(self, name, payload):
            self.calls.append((name, payload))

    class _PV:
        def __init__(self):
            self.professional = _PB()
            self.mode = None

        def openProfessional(self, mode):
            self.mode = mode

    pv = _PV()
    assert _tool_fallback_route("diagnosis", pv) is True
    assert pv.mode == "A"
    assert pv.professional.calls == [("diagnose", {})]

    pv2 = _PV()
    # batch 没有对应的专业分析 action：不能假装打开专业窗。
    assert _tool_fallback_route("batch", pv2) is False
    assert pv2.mode is None
    assert pv2.professional.calls == []
