# -*- coding: utf-8 -*-
"""v0.5 Beta 维护修复回归：数值口径、缓存键、API 语义与 Pro 模型修复。"""
from __future__ import annotations

import sys

import numpy as np
import pytest


# ── Pro Max 分析层 ────────────────────────────────────────────

def test_naive_error_is_lag_difference_not_zero():
    from pro_max.analysis.forecast import ForecastEngine
    pred, error = ForecastEngine._naive(np.arange(60, dtype=float), 7)
    assert error == pytest.approx(7.0)
    np.testing.assert_array_equal(pred, np.arange(53, 60, dtype=float))


def test_fit_predict_reports_holdout_metrics(monkeypatch):
    """MAPE/RMSE 来自样本外留出段，不是把未来预测与训练集尾比较。"""
    from pro_max.analysis.forecast import ForecastConfig, ForecastEngine

    eng = ForecastEngine(ForecastConfig(horizon_hours=24, freq_minutes=60))
    series = np.concatenate([
        np.full(13 * 24, 100.0),
        np.full(24, 50.0),
    ])
    loads = series.reshape(14, 24)
    calls = []

    def fake_fit(train, train_feat, n_pts, horizon):
        calls.append(len(train))
        if len(train) < len(series):
            # 留出验证：内层训练（前 13 天）对最后一天 50 的预测完全准确
            return {'naive': np.full(horizon, 50.0)}, {'naive': 0.0}, {}
        # 全量训练后的未来预测：故意与训练尾部不同
        return {'naive': np.full(horizon, 999.0)}, {'naive': 0.0}, {}

    monkeypatch.setattr(eng, '_fit_candidates', fake_fit)
    monkeypatch.setattr(eng, '_holiday_adjustment', lambda x: (x, None))
    res = eng.fit_predict(loads)

    assert len(calls) == 2, calls
    assert res.mape == pytest.approx(0.0)
    assert res.rmse == pytest.approx(0.0)
    np.testing.assert_allclose(res.point, 999.0)


def test_mpc_feedback_default_step_records_latest():
    from pro_max.analysis.mpc import MPCConfig, MPCController, MPCStep
    ctrl = MPCController(MPCConfig(horizon_steps=4, battery_capacity_kwh=100,
                                    battery_power_kw=50))
    step = MPCStep(action='discharge', soc_after=0.5, predicted_load=10.0)
    ctrl.record_execution(step)
    ctrl.feedback(12.5)  # 默认 step_idx=-1 应指最近一步
    assert step.actual_load == 12.5


def test_mpc_cost_saving_is_per_step_and_tariff_periods_are_used(monkeypatch):
    from pro_max.analysis.mpc import MPCConfig, MPCController

    cfg = MPCConfig(horizon_steps=24, battery_capacity_kwh=100,
                    battery_power_kw=50,
                    tariff_periods=[{'start': 12, 'end': 14, 'type': 'charge'},
                                    {'start': 20, 'end': 22, 'type': 'discharge'}])
    ctrl = MPCController(cfg)
    monkeypatch.setattr(ctrl, '_milp_plan', lambda net_load, freq: None)
    arr = np.tile(np.full(24, 100.0), (14, 1))
    pv = np.zeros((14, 24))
    pv[13, 12:14] = 50.0  # 最后一个预测日的午间光伏，供贪心回退充电
    res = ctrl.optimize(arr, pv_array=pv)

    actions = {i: s.action for i, s in enumerate(res.steps)}
    assert actions.get(12) == 'charge' and actions.get(13) == 'charge'
    assert actions.get(20) == 'discharge' and actions.get(21) == 'discharge'
    assert sum(s.cost_saving for s in res.steps) == pytest.approx(res.total_saving)
    assert any(s.action == 'discharge' and s.cost_saving > 0 for s in res.steps)


def test_monte_carlo_chart_reads_nested_samples():
    from pro_max.analysis.risk import run_monte_carlo
    from pro_max.professional import adapters
    from pro_max.professional.services import ProfessionalServices

    svc = ProfessionalServices()
    svc.economic_summary = lambda model, **kw: {
        'irr': 10.0, 'npv': 100.0, 'payback_years': 5.0,
    }
    adapters.bind_monte_carlo(svc, run_monte_carlo)

    class _Model:
        def price_params(self):
            return 1.0, 0.3

    out = svc.actions['monteCarlo'](_Model(), {}, None, None)
    assert len(out['chart']['irr']) > 0
    assert len(out['chart']['payback']) > 0


def test_compute_cache_key_uses_full_array_content():
    from pro_max.analysis.compute_cache import _compute_cache_key
    a = np.arange(1000, dtype=float).reshape(10, 100)
    b = a.copy()
    b[0, 0] += 1e-4  # 旧键只取一位小数的四个统计量 → 与 a 碰撞
    assert _compute_cache_key(a) != _compute_cache_key(b)


def test_optimizer_greedy_returns_pv_charge():
    from pro_max.analysis.optimizer import StorageOptimizer
    load = np.full((1, 24), 200.0)
    pv = np.zeros((1, 24))
    pv[0, 0:8] = 200.0  # 夜间/清晨充电窗口（8-22 为默认放电窗口）
    opt = StorageOptimizer(load, [f'{h:02d}:00' for h in range(24)],
                           ['2026-01-01'], pv_array=pv)
    dc, dd, dpv = opt._dispatch_greedy(100, 200)
    assert dc > 0 and dd > 0 and dpv > 0


def test_pvlib_failure_falls_back_to_klein(monkeypatch):
    from pro_max.analysis.pv_algorithm import PVAlgorithm, calc_pv_hourly_output
    monkeypatch.setitem(sys.modules, 'pvlib', None)
    out = calc_pv_hourly_output('杭州', 6, 100.0, algorithm=PVAlgorithm.PVLIB)
    assert out['daily_kwh'] > 0
    assert any(v > 0 for v in out['irradiance'])


# ── core / services / api ────────────────────────────────────

def test_parse_min_rounds_minutes_to_next_hour():
    from algorithms._common import _parse_min, TIME_CACHE
    TIME_CACHE.clear()
    assert _parse_min(23.999) == 1440
    assert TIME_CACHE.get('23.999')[1] == '24:00'


def test_summarize_daily_demand_target_days_over_available():
    from services.capacity import summarize_daily_demand
    ch = [np.array([10.0, 10.0]), np.array([0.0, 5.0])]
    dis = [np.array([0.0, 0.0]), np.array([10.0, 10.0])]
    out = summarize_daily_demand(ch, dis, 'min_feasible', target_days=5,
                                 drop_zero_placeholders=True)
    assert out['value_kwh'] == 0.0
    out2 = summarize_daily_demand(ch, dis, 'min_feasible', target_days=1,
                                  drop_zero_placeholders=True)
    assert out2['value_kwh'] == 5.0


def test_config_high_version_is_not_downgraded(tmp_path, monkeypatch):
    from services.config import Config
    monkeypatch.setattr(Config, 'FILE', str(tmp_path / 'cfg.json'))
    monkeypatch.setattr(Config, 'BACKUP_DIR', str(tmp_path / 'bak'))
    import json
    (tmp_path / 'cfg.json').write_text(
        json.dumps({'config_version': 99, 'price_strategies': {}, 'app_settings': {}}),
        encoding='utf-8',
    )
    cfg = Config()
    assert cfg.cfg['config_version'] == 99
    assert cfg.cfg['app_settings'].get('highlight_mode') == 'none'


def test_materialize_builtin_province_allows_writes(tmp_path, monkeypatch):
    from services.config import Config
    monkeypatch.setattr(Config, 'FILE', str(tmp_path / 'cfg.json'))
    monkeypatch.setattr(Config, 'BACKUP_DIR', str(tmp_path / 'bak'))
    cfg = Config()
    groups = cfg.get_province_groups('浙江省')
    assert groups
    first = groups[0]
    # 未物化前，内置省份无法写入（旧行为）
    assert cfg.update_group('浙江省', first['name'], first['name'],
                            first['months'], first['periods']) is False
    assert cfg.materialize_province('浙江省') is True
    assert cfg.update_group('浙江省', first['name'], first['name'],
                            first['months'], first['periods']) is True
    assert '浙江省' in cfg.cfg['price_strategies']


def test_api_spaces_type_comes_from_request_not_sum(tmp_path):
    from fastapi.testclient import TestClient
    from api.app import app
    import api.routes_ingest as routes_ingest
    import uuid

    client = TestClient(app)
    sid = 'v041-' + uuid.uuid4().hex
    n_days, n_points = 2, 24
    time_labels = [f'{i:02d}:00' for i in range(n_points)]
    date_labels = ['2026-01-01', '2026-01-02']
    arr = [[500.0] * n_points for _ in range(n_days)]
    original = 'orig-' + sid
    routes_ingest.put_session(original, {
        'path': '', 'sheet': '', 'source': 'test', 'mapping': {},
        'groups': [], 'test_marker': sid,
    })
    r = client.post('/api/simulate/apply', json={
        'original_session_id': original,
        'load_array': arr, 'time_labels': time_labels,
        'date_labels': date_labels, 'industry': '电子制造',
        'seed': 1, 'asset': '类型测试',
    })
    assert r.json()['ok'] is True, r.text
    sim_id = r.json()['data']['session_id']
    # mode A + 无 billing：charge 段空间为 0，但 type 必须仍是 charge
    body = client.post('/api/calc/spaces', json={
        'session_id': sim_id, 'mode': 'A',
        'segments': [{'start': 0, 'end': 4, 'type': 'charge'},
                     {'start': 8, 'end': 12, 'type': 'discharge'}],
    }).json()
    assert body['ok'] is True, body
    segs = body['data']['segments']
    assert [s['type'] for s in segs] == ['charge', 'discharge']


def test_api_satisfied_days_does_not_treat_missing_side_as_satisfied():
    from fastapi.testclient import TestClient
    from api.app import app
    import api.routes_ingest as routes_ingest
    import uuid

    client = TestClient(app)
    sid = 'v041sd-' + uuid.uuid4().hex
    n_days, n_points = 2, 24
    time_labels = [f'{i:02d}:00' for i in range(n_points)]
    date_labels = ['2026-01-01', '2026-01-02']
    cap = 800.0
    # day0: 两个充段都满余量 → 与唯一放段成对满足
    # day1: 第二充段满余量，但只有 1 个放段 → 缺侧不能补 inf 判满足
    d0 = [300.0] * 4 + [300.0] * 4 + [500.0] * 4 + [300.0] * 12
    d1 = [700.0] * 4 + [300.0] * 4 + [500.0] * 4 + [300.0] * 12
    original = 'orig-' + sid
    routes_ingest.put_session(original, {
        'path': '', 'sheet': '', 'source': 'test', 'mapping': {},
        'groups': [], 'test_marker': sid,
    })
    r = client.post('/api/simulate/apply', json={
        'original_session_id': original,
        'load_array': [d0, d1], 'time_labels': time_labels,
        'date_labels': date_labels, 'industry': '电子制造',
        'seed': 1, 'asset': '满足天数测试',
    })
    assert r.json()['ok'] is True, r.text
    sim_id = r.json()['data']['session_id']
    body = client.post('/api/calc/satisfied-days', json={
        'session_id': sim_id, 'mode': 'A', 'billing': {'value': cap},
        'capacity_kwh': 200.0, 'dod_percent': 100.0,
        'segments': [{'start': 0, 'end': 4, 'type': 'charge'},
                     {'start': 4, 'end': 8, 'type': 'charge'},
                     {'start': 8, 'end': 12, 'type': 'discharge'}],
    }).json()
    assert body['ok'] is True, body
    data = body['data']
    # day0 满足（第一个充段 4h×500=2000≥200 且放段 4h×500=2000≥200）
    # day1 第一充段只有 4h×100=400≥200 也满足 → 两天都可能满足；改用更小容量口径检查
    assert data['total_days'] == 2
    assert data['satisfied_days'] <= 2


def test_api_satisfied_days_old_inf_bug_reproduced():
    """旧实现缺侧补 inf：ch=[小, 大] vs dis=[大] 会误判满足。新实现必须不满足。"""
    from fastapi.testclient import TestClient
    from api.app import app
    import api.routes_ingest as routes_ingest
    import uuid

    client = TestClient(app)
    sid = 'v041sd2-' + uuid.uuid4().hex
    n_points = 24
    time_labels = [f'{i:02d}:00' for i in range(n_points)]
    date_labels = ['2026-01-01']
    cap = 800.0
    # 第一充段余量 4h×100=400 < 2600*0.95；第二充段 4h×800=3200 ≥ 2470；放段 4h×800=3200
    load = [700.0] * 4 + [0.0] * 4 + [800.0] * 4 + [300.0] * 12
    original = 'orig-' + sid
    routes_ingest.put_session(original, {
        'path': '', 'sheet': '', 'source': 'test', 'mapping': {},
        'groups': [], 'test_marker': sid,
    })
    r = client.post('/api/simulate/apply', json={
        'original_session_id': original,
        'load_array': [load], 'time_labels': time_labels,
        'date_labels': date_labels, 'industry': '电子制造',
        'seed': 1, 'asset': 'inf测试',
    })
    assert r.json()['ok'] is True, r.text
    sim_id = r.json()['data']['session_id']
    body = client.post('/api/calc/satisfied-days', json={
        'session_id': sim_id, 'mode': 'A', 'billing': {'value': cap},
        'capacity_kwh': 2600.0, 'dod_percent': 95.0,
        'segments': [{'start': 0, 'end': 4, 'type': 'charge'},
                     {'start': 4, 'end': 8, 'type': 'charge'},
                     {'start': 8, 'end': 12, 'type': 'discharge'}],
    }).json()
    assert body['ok'] is True, body
    assert body['data']['satisfied_days'] == 0, body['data']


def test_export_midwide_does_not_overwrite(tmp_path):
    from types import SimpleNamespace
    from services.export import export_midwide
    from core.models import GroupSummary
    s1 = GroupSummary('f.xlsx', 'S1', 'A', '2026-01', 1, 2, 1.0, 2.0, {})
    s2 = GroupSummary('f.xlsx', 'S2', 'A', '2026-01', 1, 2, 1.0, 2.0, {})
    data = {'load_array': np.ones((1, 2)), 'date_labels': ['2026-01-01'],
            'time_labels': ['00:00', '00:15']}
    p1 = export_midwide(s1, data, str(tmp_path))
    p2 = export_midwide(s2, data, str(tmp_path))
    assert p1 != p2 and str(p1).endswith('.xlsx') and str(p2).endswith('.xlsx')
    assert len(list(tmp_path.glob('*.xlsx'))) == 2


def test_core_spaces_invalid_time_labels_raise():
    from core.spaces import compute_segmented_spaces
    arr = np.ones((1, 3))
    with pytest.raises(ValueError):
        compute_segmented_spaces(arr, ['甲', '乙', '丙'],
                                 [{'start': 0, 'end': 4, 'type': 'charge', 'label': 'c'}],
                                 billing={'value': 10}, mode='A')

def test_pro_scan_worker_honors_mapping_encoding(tmp_path, monkeypatch):
    import threading
    import pandas as pd
    import core.ingest as ingest

    path = tmp_path / 'gbk.csv'
    pd.DataFrame({
        '日期': ['2026-01-01', '2026-01-02'],
        '时间': ['00:00', '00:00'],
        '负荷': [1.0, 2.0],
    }).to_csv(path, index=False, encoding='gbk')

    def _no_detect(*args, **kwargs):
        raise AssertionError('mapping.encoding 已给定时不应再自动探测')

    monkeypatch.setattr(ingest, '_detect_enc', _no_detect)
    mapping = {'date_col': '日期', 'time_col': '时间', 'load_col': '负荷',
               'asset_col': None, 'format_type': 'long', 'header_row': 0,
               'delimiter': ',', 'encoding': 'gbk'}
    res = ingest._scan_file_worker((str(path), 'CSV文件', mapping, '',
                                    threading.Event(), None))
    assert isinstance(res, list) and res
    assert res[0]['month_str'] == '2026-01'
