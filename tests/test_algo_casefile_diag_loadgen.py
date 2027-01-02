# -*- coding: utf-8 -*-
"""补测：algorithms.casefile（cov2 0%）、diagnostics 指纹/退化、loadgen 生成（低覆盖）。"""
from __future__ import annotations

import numpy as np
import pytest


def test_casefile_validate_and_roundtrip(tmp_path):
    from algorithms.casefile import load_case, make_demo_case, save_case, validate_case

    c = make_demo_case()
    assert len(c["load_kw"]) == 96 and len(c["buy_price"]) == 96 and len(c["sell_price"]) == 96
    assert validate_case(c) is c
    p = tmp_path / "case.json"
    assert save_case(str(p), c) == str(p)
    c2 = load_case(str(p))
    assert c2["name"] == c["name"] and c2["params"]["batt_kwh"] == c["params"]["batt_kwh"]
    for bad in (None, [], {}, {"load_kw": [], "buy_price": [1], "sell_price": [1]},
                {"load_kw": [1], "buy_price": [1], "sell_price": [1, 2]},
                {"load_kw": [1], "buy_price": [1], "sell_price": [1], "params": "bad"}):
        with pytest.raises(ValueError):
            validate_case(bad)


def test_casefile_run_case_summary():
    from algorithms.casefile import make_demo_case, run_case

    r = run_case(make_demo_case())
    assert r["feasible"] is True
    assert r["charge_kwh"] > 0 and r["discharge_kwh"] > 0
    assert {"feasible", "revenue", "charge_kwh", "discharge_kwh", "peak_demand"} <= set(r)
    c = make_demo_case()
    c["params"]["dt"] = 0.25            # params 里也带 dt 时走 case.dt 优先分支
    r2 = run_case(c)
    assert r2["feasible"] is True


def test_analyze_load_fingerprint_and_match():
    from algorithms.diagnostics import analyze_load_fingerprint, match_fingerprint_to_industry

    short = analyze_load_fingerprint(np.ones((2, 96)), ["2026-01-01", "2026-01-02"], ["00:00"] * 96)
    assert short["primary_key"] == "" and short["confidence"] == 0.0
    assert match_fingerprint_to_industry(None) == ("电子制造", 50)

    rng = np.random.default_rng(0)
    arr = np.tile(np.r_[np.full(36, 100.0), np.full(60, 400.0)], (28, 1)) + rng.normal(0, 10, (28, 96))
    dates = [f"2026-01-{d:02d}" for d in range(1, 29)]
    times = [f"{i // 4:02d}:{(i % 4) * 15:02d}" for i in range(96)]
    fp = analyze_load_fingerprint(arr, dates, times)
    assert isinstance(fp, dict) and "primary_tag" in fp and "features" in fp
    name, conf = match_fingerprint_to_industry(fp)
    assert isinstance(name, str) and isinstance(conf, (int, float))


def test_estimate_degradation_basic():
    from algorithms.diagnostics import _estimate_degradation

    r = _estimate_degradation(365)
    assert r["chemistry"] == "LFP" and len(r["yearly_soh_pct"]) >= 10
    assert 0 < r["year5_soh_pct"] <= 100
    r2 = _estimate_degradation(365, chemistry="NMC", ambient_temp_c=35, project_life_years=10)
    assert r2["chemistry"] == "NMC"


def test_generate_load_profile_and_industries():
    from algorithms.loadgen import _generate_load_profile, list_industries

    inds = list_industries()
    assert isinstance(inds, list) and len(inds) >= 10
    arr, dates, times = _generate_load_profile("电子制造", 50000, 600, 7, 96, seed=42)
    assert np.asarray(arr).shape == (7, 96) and (np.asarray(arr) >= 0).all()
    assert len(dates) == 7 and len(times) == 96
