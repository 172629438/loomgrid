# -*- coding: utf-8 -*-
"""D-02 / D-07 回归：陕西 2027 新政登记 + effective_from 按 as_of 选版本。"""
from __future__ import annotations

from services import tou as tou_mod


def test_shaanxi_records_2027_system_fee_policy():
    entry = tou_mod.PROVINCE_TOU["陕西"]
    assert entry["checked"] == "2026-12-28"
    up = entry["upcoming"]
    assert up["effective_from"] == "2027-01-01"
    assert "系统运行费" in up["note"]
    assert "尖峰上浮90%" in up["note"] and "低谷下浮70%" in up["note"]
    # 12 个月的时段仍在（新政不改时段表）
    assert len(entry["months"]) == 12


def test_periods_for_selects_version_by_as_of(monkeypatch):
    months_old = tou_mod._months([((1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12), {
        "peak": [(8, 12)], "flat": [], "valley": [(0, 8), (12, 24)],
        "ratios": {"peak": 1.5, "flat": 1.0, "valley": 0.5},
    })])
    months_new = tou_mod._months([((1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12), {
        "peak": [(16, 23)], "flat": [(6, 11), (14, 16), (23, 24)], "valley": [(0, 6), (11, 14)],
        "ratios": {"peak": 1.7, "flat": 1.0, "valley": 0.3},
    })])
    monkeypatch.setitem(tou_mod.PROVINCE_TOU, "测试省", {
        "source": "synthetic", "checked": "2026-12-28",
        "months": months_old,
        "versions": [
            {"effective_from": "2025-08-01", "months": months_old},
            {"effective_from": "2027-01-01", "months": months_new},
        ],
    })
    old_plan = tou_mod.periods_for("测试省", 1, as_of="2026-12-31")
    new_plan = tou_mod.periods_for("测试省", 1, as_of="2027-01-01")
    assert old_plan != new_plan
    assert any(d["type"] == "discharge" and d["start"] == 8.0 for d in old_plan)
    assert any(d["type"] == "discharge" and d["start"] == 16.0 for d in new_plan)
    # as_of 早于最早版本 → 尚未生效 → None → 空计划
    assert tou_mod.effective_entry("测试省", "2025-01-01") is None
    assert tou_mod.periods_for("测试省", 1, as_of="2025-01-01") == []


def test_tariff_to_strategy_accepts_as_of():
    from pro_max.analysis.tariff import tariff_to_strategy

    out = tariff_to_strategy("陕西", 1, as_of="2027-01-01")
    assert isinstance(out, list) and out
