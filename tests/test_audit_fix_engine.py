# -*- coding: utf-8 -*-
"""v0.7 深度审查报告（algorithms/core/services/api）缺陷修复回归。"""
from __future__ import annotations

import os
import sys
import threading
import time

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


# ─────────────────────────────────────────────────────────────
# P1-10 / P1-11 / P1-8：MILP 购电上界、需量月键、月份解析
# ─────────────────────────────────────────────────────────────

def _tou_df() -> pd.DataFrame:
    hours = np.arange(24)
    price = np.where(hours < 8, 0.30, 1.10)
    return pd.DataFrame({
        "datetime": pd.date_range("2025-01-01", periods=24, freq="h"),
        "produce": 0.0,
        "consume": 100.0,
        "FiT": 0.0,
        "price": price,
        "month": 1,
        "hour": hours,
    })


def _multi_month_df() -> pd.DataFrame:
    rows = []
    for month in (1, 2, 3):
        for hour in range(8):
            rows.append({
                "datetime": pd.Timestamp(2025, month, 1) + pd.Timedelta(hours=hour),
                "produce": 0.0,
                "consume": 300.0 if hour < 4 else 100.0,
                "FiT": 0.0,
                "price": 0.7,
                "month": month,
                "hour": hour,
            })
    return pd.DataFrame(rows)


def test_milp_grid_charging_arbitrage_matches_lp_lower_bound():
    from algorithms import dispatch, milp

    dev = milp.MilpDevice(capacity=200.0, max_c_rate=1.0, price=0.0,
                          eta_ch=1.0, eta_dis=1.0)
    cfg = milp.MilpConfig(devices=[dev], demands_price={1: 0.0}, device_count=1,
                          discount_rate=0.0, lifecycle=1,
                          soc_min=0.1, soc_max=0.9, soc_initial=0.5)
    r = milp.solve_milp_capacity(_tou_df(), cfg, dt=1.0)
    assert r.status in ("optimal", "feasible")
    assert r.purchase is not None and r.charge is not None
    # 旧实现 D <= max(consume)=100 把购电卡在负荷以下 → 充电 0、objective 0。
    assert float(np.max(r.purchase)) > 100.0 + 1e-6
    assert float(np.sum(r.charge)) > 1e-6
    assert r.objective == pytest.approx(64.0, abs=0.1)
    # 月需量按实际逐时最大购电复算（不是 D 的松弛上界 FLOW_UB）
    assert r.demands == pytest.approx([float(np.max(r.purchase))], abs=1e-6)

    hours = np.arange(24)
    lp = dispatch.optimal_dispatch_lp(
        np.full(24, 100.0), np.where(hours < 8, 0.30, 1.10), np.zeros(24),
        batt_kwh=200, Pmax=200, eta_c=1.0, eta_d=1.0,
        soc_min=0.1, soc_max=0.9, soc_init=0.5, dt=1.0,
    )
    assert lp["feasible"]
    assert r.objective == pytest.approx(lp["revenue"], abs=0.1)


def test_milp_demand_limit_still_caps_grid_purchase():
    from algorithms import milp

    dev = milp.MilpDevice(capacity=200.0, max_c_rate=1.0, price=0.0,
                          eta_ch=1.0, eta_dis=1.0)
    cfg = milp.MilpConfig(devices=[dev], demands_price={1: 30.0}, device_count=1,
                          discount_rate=0.0, lifecycle=1,
                          soc_min=0.1, soc_max=0.9, soc_initial=0.5,
                          demand_limit=120.0)
    r = milp.solve_milp_capacity(_tou_df(), cfg, dt=1.0)
    assert r.status in ("optimal", "feasible")
    assert float(np.max(r.purchase)) <= 120.0 + 1e-5
    assert all(float(d) <= 120.0 + 1e-5 for d in r.demands)


def test_milp_demands_price_str_and_int_keys_bill_baseline_and_operating():
    from algorithms import milp

    dev = milp.MilpDevice(capacity=200.0, max_c_rate=1.0, price=0.0,
                          eta_ch=0.95, eta_dis=0.95)

    def solve(dp):
        cfg = milp.MilpConfig(devices=[dev], demands_price=dp, device_count=1,
                              discount_rate=0.0, lifecycle=1,
                              soc_min=0.05, soc_max=0.95, soc_initial=0.5)
        return milp.solve_milp_capacity(_multi_month_df(), cfg, dt=1.0)

    r_int = solve({1: 30.0, 2: 30.0, 3: 30.0})
    r_str = solve({"1": 30.0, "2": 30.0, "3": 30.0})
    assert r_int.status in ("optimal", "feasible")
    assert r_str.status in ("optimal", "feasible")
    assert r_str.objective > 100.0
    assert r_str.objective == pytest.approx(r_int.objective, abs=0.02)
    assert r_str.demands == pytest.approx(r_int.demands, abs=1e-6)
    assert float(np.max(r_str.discharge)) > 1e-6

    # 目标 = 无储能成本 - 有储能成本：需量电费在基准与运行两侧都必须按 30 元/kW 计。
    df = _multi_month_df()
    cost_with = (float(np.sum(0.7 * (r_str.purchase - r_str.export)))
                 + 30.0 * float(sum(r_str.demands)))
    cost_without = float(np.sum(0.7 * df["consume"])) + 3 * 300.0 * 30.0
    assert r_str.objective == pytest.approx(cost_without - cost_with, abs=0.1)


@pytest.mark.parametrize("bad", [
    {"13": 30.0}, {"0": 30.0}, {"11月": 30.0}, {"foo": 1.0},
    {1: float("nan")}, {1: 30.0, "1": 40.0},
])
def test_milp_demands_price_rejects_invalid_month_keys(bad):
    from algorithms import milp

    dev = milp.MilpDevice(capacity=200.0, max_c_rate=1.0, price=0.0)
    cfg = milp.MilpConfig(devices=[dev], demands_price=bad, device_count=1,
                          discount_rate=0.0, lifecycle=1)
    with pytest.raises(ValueError, match="demands_price"):
        milp.solve_milp_capacity(_tou_df(), cfg, dt=1.0)


def test_bridge_month_keys_and_period_lookup():
    from algorithms import milp

    arr = np.full((1, 4), 100.0)
    labels = ["00:00", "06:00", "12:00", "18:00"]
    monthly = {
        "A-1|2025-01": {"load_array": arr, "time_labels": labels,
                        "date_labels": ["2025-01-15"]},
        "2025/02": {"load_array": arr, "time_labels": labels,
                     "date_labels": ["2025-02-15"]},
        "2025-03": {"load_array": arr, "time_labels": labels,
                     "date_labels": ["2025-03-15"]},
    }
    df = milp.bridge_ultra_to_milp(
        monthly,
        tariff_periods={"1": [(0, 24, "flat")],
                        "2025/02": [(0, 12, "valley"), (12, 24, "peak")]},
        peak_price=1.2, valley_price=0.3, flat_price=0.7,
    )
    assert len(df) == 12
    assert sorted(df["month"].unique().tolist()) == [1, 2, 3]
    assert set(df.loc[df["month"] == 1, "price"]) == {0.7}
    assert set(df.loc[df["month"] == 2, "price"]) == {0.3, 1.2}
    assert milp._month_number("A-1|2025-01") == 1
    assert milp._month_number("2025/12") == 12
    assert milp._month_number("202501") == 1
    assert milp._month_number("1月") == 1


def test_bridge_month_key_invalid_raises():
    from algorithms import milp

    arr = np.full((1, 2), 100.0)
    with pytest.raises(ValueError, match="月份"):
        milp.bridge_ultra_to_milp({
            "A|not-a-month": {"load_array": arr, "time_labels": ["00:00", "12:00"],
                              "date_labels": ["2025-01-01"]},
        })


# ─────────────────────────────────────────────────────────────
# P1-12 / P1-13 / CORE-P2-1 / CORE-P2-6：Provider 与累计示数
# ─────────────────────────────────────────────────────────────

def _scan(fp, sheet, mapping):
    from core.ingest import _scan_file_worker

    return _scan_file_worker((str(fp), sheet, mapping, None, threading.Event(), None))


def test_provider_colname_tolerance_long_scan_to_provider(tmp_path):
    from core.models import GroupSummary
    from services.provider import DataProvider

    fp = tmp_path / "colname_long.csv"
    ts = pd.date_range("2026-07-01", periods=8, freq="15min")
    df = pd.DataFrame({" 采集时间 ": ts.strftime("%Y-%m-%d %H:%M"),
                       "负荷（kW）": np.arange(8, dtype=float) + 100.0})
    df.to_csv(fp, index=False, encoding="utf-8")
    mapping = {"date_col": "采集时间", "time_col": "采集时间",
               "load_col": "负荷(kW)", "asset_col": None,
               "format_type": "long", "header_row": 0}
    res = _scan(fp, "CSV文件", mapping)
    assert isinstance(res, list) and res, res
    gs = GroupSummary.from_dict(res[0])
    prov = DataProvider()
    data = prov.get_group_data(gs)
    assert data is not None, prov.get_load_error(gs)
    assert data["load_array"].shape == (1, 8)
    assert np.allclose(data["load_array"][0], np.arange(8) + 100.0)


def test_provider_colname_tolerance_wide_scan_to_provider(tmp_path):
    from core.models import GroupSummary
    from services.provider import DataProvider

    fp = tmp_path / "colname_wide.csv"
    pd.DataFrame({" 日期 ": ["2026-01-01", "2026-01-02"],
                  " 00:00 ": [1.0, 2.0], " 00:15 ": [3.0, 4.0]}).to_csv(
        fp, index=False, encoding="utf-8")
    mapping = {"date_col": "日期", "time_col": None,
               "load_col": ["00:00", "00:15"], "asset_col": None,
               "format_type": "wide", "transpose": False, "header_row": 0}
    res = _scan(fp, "CSV文件", mapping)
    assert isinstance(res, list) and res, res
    gs = GroupSummary.from_dict(res[0])
    prov = DataProvider()
    data = prov.get_group_data(gs)
    assert data is not None, prov.get_load_error(gs)
    assert data["time_labels"] == ["00:00", "00:15"]
    assert np.allclose(data["load_array"], [[1.0, 3.0], [2.0, 4.0]])


def _wide_summary(fp, sheet, load_cols):
    from core.models import GroupSummary

    mapping = {"date_col": "日期", "time_col": None, "load_col": list(load_cols),
               "asset_col": None, "format_type": "wide", "transpose": False}
    return GroupSummary(fp, sheet, "未命名", "2026-01", 2, len(load_cols),
                        0.0, 0.0, mapping)


def test_provider_wide_time_labels_follow_sorted_vcols():
    from services.provider import DataProvider

    fp = "mem_wide.xlsx"
    df = pd.DataFrame([[100.0, 10.0, 20.0], [200.0, 30.0, 40.0]],
                      columns=["10:00", "08:00", "09:00"])
    df.insert(0, "日期", ["2026-01-01", "2026-01-02"])
    p = DataProvider()
    p.inject_raw_file(fp, "S1", df)
    data, err = p._load_group_data(_wide_summary(fp, "S1", ["10:00", "08:00", "09:00"]))
    assert err is None and data is not None
    assert data["time_labels"] == ["08:00", "09:00", "10:00"]
    assert np.asarray(data["load_array"]).tolist() == [
        [10.0, 20.0, 100.0], [30.0, 40.0, 200.0]]

    df2 = pd.DataFrame([[1.0, None, 2.0, 3.0], [4.0, None, 5.0, 6.0]],
                       columns=["08:00", "x", "09:00", "10:00"])
    df2.insert(0, "日期", ["2026-01-01", "2026-01-02"])
    p2 = DataProvider()
    p2.inject_raw_file(fp, "S2", df2)
    data2, err2 = p2._load_group_data(
        _wide_summary(fp, "S2", ["08:00", "x", "09:00", "10:00"]))
    assert err2 is None and data2 is not None
    assert data2["time_labels"] == ["08:00", "09:00", "10:00"]
    assert np.asarray(data2["load_array"]).tolist() == [
        [1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]


def _accum_frames(daily_reset=False):
    ts = pd.date_range("2026-01-01", periods=96 * 3, freq="15min")
    if daily_reset:
        values = np.tile(np.arange(96, dtype=float), 3) + 100.0
    else:
        values = np.arange(len(ts), dtype=float) + 100.0
    single = pd.DataFrame({"采集时间": ts.strftime("%Y-%m-%d %H:%M"), "有功": values})
    split = pd.DataFrame({"日期": ts.strftime("%Y-%m-%d"),
                          "时刻": ts.strftime("%H:%M"), "有功": values})
    return single, split


def test_accumulated_detection_single_timestamp_matches_split():
    from core.ingest import _detect_accumulated_pattern, _smart_classify_columns

    single, split = _accum_frames()
    assert _detect_accumulated_pattern(single, "有功", "采集时间", "采集时间") is True
    assert _detect_accumulated_pattern(split, "有功", "日期", "时刻") is True
    assert _smart_classify_columns(list(single.columns), single)["format_type"] == "accumulated"
    assert _smart_classify_columns(list(split.columns), split)["format_type"] == "accumulated"


def test_accumulated_conversion_single_timestamp_matches_split():
    from core.ingest import _convert_accumulated_to_power

    single, split = _accum_frames(daily_reset=True)
    a = _convert_accumulated_to_power(single.copy(), "采集时间", "采集时间", "有功")
    b = _convert_accumulated_to_power(split.copy(), "日期", "时刻", "有功")
    assert a.attrs.get("accumulated_error") is None
    assert b.attrs.get("accumulated_error") is None
    assert len(a) == len(b) > 200
    assert np.allclose(a["有功"].to_numpy(), 4.0)
    assert np.allclose(a["有功"].to_numpy(), b["有功"].to_numpy())


def _dummy_summary():
    from core.models import GroupSummary

    return GroupSummary("mem.xlsx", "S1", "A", "2026-01", 1, 2, 0.0, 1.0, {})


def test_provider_singleflight_shares_failure_across_waiters():
    from services.provider import DataProvider

    dp = DataProvider()
    summary = _dummy_summary()
    calls = {"n": 0}
    entered = threading.Event()
    release = threading.Event()

    def fake_loader(s):
        calls["n"] += 1
        entered.set()
        release.wait(2.0)
        return None, "bad parse"

    dp._load_group_data = fake_loader
    results = []
    threads = [threading.Thread(target=lambda: results.append(dp.get_group_data(summary)))
               for _ in range(4)]
    for t in threads:
        t.start()
    assert entered.wait(2.0)
    flight = None
    deadline = time.time() + 2.0
    while time.time() < deadline:
        with dp._lock:
            flight = dp._inflight.get(dp._group_key(summary))
        if flight is not None and flight.waiters == 3:
            break
        time.sleep(0.005)
    assert flight is not None and flight.waiters == 3
    release.set()
    for t in threads:
        t.join(timeout=5.0)
    assert not any(t.is_alive() for t in threads)
    assert calls["n"] == 1
    assert results == [None, None, None, None]
    assert dp.get_load_error(summary) == "bad parse"


def test_provider_singleflight_shares_exception_across_waiters():
    from services.provider import DataProvider

    dp = DataProvider()
    summary = _dummy_summary()
    calls = {"n": 0}
    entered = threading.Event()
    release = threading.Event()

    def fake_loader(s):
        calls["n"] += 1
        entered.set()
        release.wait(2.0)
        raise RuntimeError("boom")

    dp._load_group_data = fake_loader
    results = []

    def worker():
        try:
            dp.get_group_data(summary)
            results.append("no-exc")
        except RuntimeError as exc:
            results.append(str(exc))

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    assert entered.wait(2.0)
    flight = None
    deadline = time.time() + 2.0
    while time.time() < deadline:
        with dp._lock:
            flight = dp._inflight.get(dp._group_key(summary))
        if flight is not None and flight.waiters == 3:
            break
        time.sleep(0.005)
    assert flight is not None and flight.waiters == 3
    release.set()
    for t in threads:
        t.join(timeout=5.0)
    assert calls["n"] == 1
    assert results == ["boom"] * 4


def test_provider_singleflight_success_cached_once():
    from services.provider import DataProvider

    dp = DataProvider()
    summary = _dummy_summary()
    calls = {"n": 0}
    entered = threading.Event()
    release = threading.Event()
    payload = {"load_array": np.ones((1, 2)), "time_labels": ["00:00", "00:15"]}

    def fake_loader(s):
        calls["n"] += 1
        entered.set()
        release.wait(2.0)
        return payload, None

    dp._load_group_data = fake_loader
    results = []
    threads = [threading.Thread(target=lambda: results.append(dp.get_group_data(summary)))
               for _ in range(4)]
    for t in threads:
        t.start()
    assert entered.wait(2.0)
    flight = None
    deadline = time.time() + 2.0
    while time.time() < deadline:
        with dp._lock:
            flight = dp._inflight.get(dp._group_key(summary))
        if flight is not None and flight.waiters == 3:
            break
        time.sleep(0.005)
    assert flight is not None and flight.waiters == 3
    release.set()
    for t in threads:
        t.join(timeout=5.0)
    assert calls["n"] == 1
    assert all(r is payload for r in results)
    assert dp.get_group_data(summary) is payload
    assert calls["n"] == 1


# ─────────────────────────────────────────────────────────────
# CORE-P2-2 / CORE-P2-3 / CORE-P2-4 / CORE-P2-5
# ─────────────────────────────────────────────────────────────

def _labels_96():
    return [f"{i * 15 // 60:02d}:{i * 15 % 60:02d}" for i in range(96)]


def test_timeline_trailing_24_00_does_not_add_extra_interval():
    from services.timeline import unify_time_resolution

    l96 = _labels_96()
    l97 = l96 + ["24:00"]
    md = {
        "2026-01": {"load_array": np.full((1, 97), 100.0), "time_labels": l97},
        "2026-02": {"load_array": np.full((1, 96), 100.0), "time_labels": l96},
    }
    out = unify_time_resolution(md)
    for month in ("2026-01", "2026-02"):
        arr = np.asarray(out[month]["load_array"], dtype=float)
        assert arr.shape == (1, 96)
        assert out[month]["time_labels"] == l96
        assert np.isfinite(arr).all()
        # 恒 100 kW × 24h = 2400 kWh；旧实现对 24:00 尾点多补 15 分钟 → 2425
        assert float(arr.sum() * 0.25) == pytest.approx(2400.0)

    single = {"2026-01": {"load_array": np.full((1, 97), 100.0), "time_labels": l97}}
    unify_time_resolution(single)
    assert np.asarray(single["2026-01"]["load_array"]).shape == (1, 96)
    assert single["2026-01"]["time_labels"] == l96


def test_timeline_invalid_minutes_label_raises_without_partial_mutation():
    from services.timeline import unify_time_resolution

    md = {
        "2026-01": {"load_array": [[10.0, 10.0, 10.0]],
                     "time_labels": ["00:00", "00:15", "bad"]},
        "2026-02": {"load_array": [[10.0, 10.0]],
                     "time_labels": ["00:00", "00:15"]},
    }
    with pytest.raises(ValueError, match="非法时间标签"):
        unify_time_resolution(md)
    assert md["2026-01"]["time_labels"] == ["00:00", "00:15", "bad"]


@pytest.mark.parametrize(("text", "expected"), [
    ("8:00 PM", 1200), ("12:00 AM", 0), ("12:00 PM", 720),
    ("7:30 pm", 1170), ("8:00 AM", 480), ("24:00", 1440), ("8:00:00", 480),
])
def test_core_and_algorithms_parse_min_agree_on_ampm(text, expected):
    from algorithms._common import _parse_min as alg_parse
    from core.timegrid import _parse_min as core_parse

    assert core_parse(text) == expected
    assert alg_parse(text) == expected


@pytest.mark.parametrize("allow_export", [False, None])
def test_dispatch_breakdown_reconciles_with_allow_export(allow_export):
    from algorithms import dispatch, trace

    load = np.array([-100.0] * 4 + [300.0] * 4)
    buy = np.full(8, 0.5)
    sell = np.full(8, 0.3)
    r = dispatch.optimal_dispatch_lp(
        load, buy, sell, batt_kwh=100, Pmax=50, eta_c=1.0, eta_d=1.0,
        soc_min=0.05, soc_max=0.95, soc_init=0.5, dt=1.0,
        allow_export=allow_export,
    )
    assert r["feasible"]
    bd = trace.dispatch_breakdown(r, load, buy, sell, dt=1.0)
    assert bd["verification_status"] == "ok", bd
    assert bd["match"] is True
    assert bd["difference"] == pytest.approx(0.0, abs=0.02)
    if allow_export is False:
        assert np.allclose(r["grid_out"], 0.0)
        assert r["allow_export"] is False


def test_dispatch_breakdown_allow_export_false_with_monthly_demand():
    from algorithms import dispatch, trace

    load = np.array([-100.0] * 4 + [300.0] * 4)
    buy = np.full(8, 0.5)
    sell = np.full(8, 0.3)
    month_index = [1] * 8
    r = dispatch.optimal_dispatch_lp(
        load, buy, sell, batt_kwh=100, Pmax=50, eta_c=1.0, eta_d=1.0,
        soc_min=0.05, soc_max=0.95, soc_init=0.5, dt=1.0,
        demand_limit=350.0, demand_rate=30.0, month_index=month_index,
        allow_export=False,
    )
    assert r["feasible"] and r["demand_enabled"] is True
    bd = trace.dispatch_breakdown(r, load, buy, sell, dt=1.0,
                                  demand_rate=30.0, month_index=month_index)
    assert bd["verification_status"] == "ok", bd
    assert bd["match"] is True


def test_extract_ym_recognizes_compact_dates():
    from core.ingest import UNKNOWN_MONTH, _extract_ym

    assert _extract_ym("20260101") == "2026-01"
    assert _extract_ym("20261231") == "2026-12"
    assert _extract_ym("202601") == "2026-01"
    assert _extract_ym("2026-01-01") == "2026-01"
    assert _extract_ym("20261301") == UNKNOWN_MONTH
    assert _extract_ym(45800) != UNKNOWN_MONTH  # Excel 序列号仍可用


# ─────────────────────────────────────────────────────────────
# API-P2-1 / API-P2-2 / CORE-P2-7：API 校验、hints、分隔符/TSV
# ─────────────────────────────────────────────────────────────

def _client():
    from fastapi.testclient import TestClient
    from api.app import app

    return TestClient(app, raise_server_exceptions=False)


def test_calc_segment_type_only_accepts_charge_or_discharge():
    from api.routes_calc import (
        SpacesRequest, _segment_output_type, _to_internal_segments,
    )

    segs = _to_internal_segments(SpacesRequest(session_id="x", segments=[
        {"start": 0, "end": 8, "type": "CHARGE"},
        {"start": 8, "end": 12, "type": "discharge"},
    ]))
    assert [s["label"] for s in segs] == ["充电1", "放电2"]
    for bad in ("valley", "flat", "peak", "充电", "c", ""):
        with pytest.raises(ValueError, match="charge 或 discharge"):
            _to_internal_segments(SpacesRequest(
                session_id="x", segments=[{"start": 0, "end": 8, "type": bad}]))

    # periods 走产品自己的切分：valley=充电，flat 保持平段，不能报告成放电
    psegs = _to_internal_segments(SpacesRequest(session_id="x", periods=[
        {"start": 0, "end": 4, "type": "valley"},
        {"start": 8, "end": 12, "type": "flat"},
    ]))
    assert [_segment_output_type(s["type"]) for s in psegs] == ["charge", "flat"]

    client = _client()
    body = client.post("/api/calc/spaces", json={
        "session_id": "missing", "segments": [{"start": 0, "end": 8, "type": "valley"}],
    }).json()
    assert body["ok"] is False
    assert body["error"]["code"] == "CALC_INVALID_SEGMENT"


@pytest.mark.parametrize(("path", "payload"), [
    ("/api/calc/spaces", {"session_id": "missing"}),
    ("/api/calc/satisfied-days", {"session_id": "missing", "capacity_kwh": 100.0}),
    ("/api/calc/monthly-spaces", {"session_ids": ["missing"]}),
    ("/api/calc/capacity", {"session_id": "missing"}),
])
def test_calc_period_overlap_returns_envelope_error(path, payload):
    client = _client()
    body = dict(payload)
    body["periods"] = [{"start": 0, "end": 10, "type": "charge"},
                       {"start": 5, "end": 12, "type": "discharge"}]
    resp = client.post(path, json=body)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["ok"] is False
    assert data["error"]["code"] == "CALC_INVALID_SEGMENT"
    assert "重叠" in data["error"]["message"]


@pytest.mark.parametrize("path", ["/api/calc/satisfied-days", "/api/calc/capacity"])
@pytest.mark.parametrize("dod", [0, 0.0, -1, 100.1, 150])
def test_calc_dod_percent_must_be_between_0_and_100(path, dod):
    client = _client()
    payload = {"session_id": "missing", "dod_percent": dod,
               "segments": [{"start": 0, "end": 4, "type": "charge"}]}
    if path.endswith("satisfied-days"):
        payload["capacity_kwh"] = 100.0
    body = client.post(path, json=payload).json()
    assert body["ok"] is False
    assert body["error"]["code"] == "CALC_INVALID_DOD"


@pytest.mark.parametrize("path", ["/api/calc/satisfied-days", "/api/calc/capacity"])
def test_calc_dod_percent_accepts_100_and_default(path):
    client = _client()
    for extra in ({"dod_percent": 100.0}, {}):
        payload = {"session_id": "missing",
                   "segments": [{"start": 0, "end": 4, "type": "charge"}], **extra}
        if path.endswith("satisfied-days"):
            payload["capacity_kwh"] = 100.0
        body = client.post(path, json=payload).json()
        assert body["ok"] is False
        assert body["error"]["code"] != "CALC_INVALID_DOD"


def test_ingest_groups_includes_yearless_hints():
    import uuid

    import api.routes_ingest as routes_ingest

    marker = "test-" + uuid.uuid4().hex
    sid = "groups-" + marker
    routes_ingest.put_session(sid, {
        "path": "load.csv", "sheet": "CSV文件", "mapping": {}, "test_marker": marker,
        "groups": [{
            "asset_value": "A", "month_str": "2026-01", "date_count": 2,
            "time_points": 2, "min_val": 0.0, "max_val": 1.0, "dates": [],
            "yearless_samples": ["1月1日", "1月2日"],
        }],
    })
    try:
        client = _client()
        body = client.get("/api/ingest/groups", params={"session_id": sid}).json()
        assert body["ok"] is True, body
        guessed = body["data"]["hints"].get("guessed_year")
        assert guessed is not None
        assert guessed["samples"] == ["1月1日", "1月2日"]
        assert guessed["count"] == 2
        assert body["data"]["groups"][0]["yearless_samples"] == ["1月1日", "1月2日"]
    finally:
        routes_ingest.drop_sessions_where(lambda s: s.get("test_marker") == marker)


def test_semicolon_wide_csv_and_tsv_inspect_use_same_delimiter_as_read(tmp_path, monkeypatch):
    import api.routes_ingest as routes_ingest
    from core.ingest import (
        _detect_file_format_type, _read_file_full, _smart_classify_columns,
        get_columns_fast,
    )

    semi = tmp_path / "semi_wide.csv"
    semi.write_text(
        "日期;00:00;00:15;00:30;00:45\n"
        "2026-01-01;10;11;12;13\n"
        "2026-01-02;14;15;16;17\n",
        encoding="utf-8",
    )
    df_semi = _read_file_full(str(semi))
    assert list(df_semi.columns) == ["日期", "00:00", "00:15", "00:30", "00:45"]
    assert df_semi.shape == (2, 5)
    assert _detect_file_format_type(str(semi), "CSV文件") == "wide"
    assert _smart_classify_columns(list(df_semi.columns), df_semi)["format_type"] == "wide"

    tsv = tmp_path / "load.tsv"
    tsv.write_text(
        "采集时间\t有功\n"
        "2026-01-01 00:00\t10\n"
        "2026-01-01 00:15\t11\n",
        encoding="utf-8",
    )
    df_tsv = _read_file_full(str(tsv))
    assert list(df_tsv.columns) == ["采集时间", "有功"]
    assert df_tsv.shape == (2, 2)
    assert get_columns_fast(str(tsv)) == ["采集时间", "有功"]
    assert _detect_file_format_type(str(tsv), "CSV文件") == "long"

    monkeypatch.setattr(routes_ingest, "_path_allowed", lambda _p: True)
    routes_ingest._INSPECT_CACHE.clear()
    try:
        body_semi = routes_ingest.inspect({"path": str(semi)})
        assert body_semi["ok"] is True, body_semi
        sheet_semi = body_semi["data"]["sheets"][0]
        assert sheet_semi["suggest"]["format_type"] == "wide"
        assert sheet_semi["columns"] == ["日期", "00:00", "00:15", "00:30", "00:45"]

        body_tsv = routes_ingest.inspect({"path": str(tsv)})
        assert body_tsv["ok"] is True, body_tsv
        sheet_tsv = body_tsv["data"]["sheets"][0]
        assert sheet_tsv["columns"] == ["采集时间", "有功"]
        assert sheet_tsv["suggest"]["format_type"] == "long"
        assert sheet_tsv["suggest"]["date_col"] == "采集时间"
    finally:
        routes_ingest._INSPECT_CACHE.clear()
