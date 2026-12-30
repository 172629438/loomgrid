# -*- coding: utf-8 -*-
"""GPT 写代码批 4（pro_max：dialog_models / dialog_sessions / ui_logic）落地后的锁测 —— 2026-12-26。

APM-02 kVA 换算失败不得沿用其他口径的旧容量值 /
APM-03 非法月份（00 / 13）不得进入模拟源 /
APM-07 光伏月份匹配：精确命中与等距首次命中规则 /
APM-08 update_recent 后加入优先、去重、不改 previous 其余项。
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def test_apm02_invalid_kva_does_not_fall_back_to_other_basis():
    from pro_max.model.ui_logic import default_preview_settings

    # transformer_kva 非法 → 不得退回去用 last_billing_value（另一种口径）
    s = default_preview_settings(2, 'out', {
        'last_billing_enabled': True,
        'capacity_basis': 'transformer_kva',
        'transformer_kva': 'abc',
        'last_billing_value': 500,
    })
    assert s['billing_dict'] == {}

    # 有效 kVA → 按 pf 折算 kW
    s2 = default_preview_settings(1, 'out', {
        'last_billing_enabled': True,
        'capacity_basis': 'transformer_kva',
        'transformer_kva': 1000,
        'power_factor': 0.9,
    })
    assert s2['billing_dict'][0]['value'] == 900.0


def test_apm03_existing_months_ignores_invalid_month_keys():
    from pro_max.model.dialog_models import SimulationConfigModel

    model = SimulationConfigModel(
        [2026],
        {'2026-13': {}, '2026-00': {}, '2026-07': {}, '2026-01': {}},
        None,
    )
    assert model.existing_months(2026) == [7, 1]


def test_apm07_pv_month_match_exact_and_nearest_first():
    from pro_max.model.dialog_models import PVMonthMatchModel

    m = PVMonthMatchModel(
        ['2026-01', '2026-02', '2026-05'],
        ['2026-01', '2026-05'],
    )
    got = {r['loadMonth']: r['matched'] for r in m.rows()}
    assert got['2026-01'] == '2026-01'
    assert got['2026-05'] == '2026-05'
    # 02 无精确：等距到 01（先）与 03（不存在）→ 取 01
    assert got['2026-02'] == '2026-01'


def test_apm08_update_recent_dedupes_and_orders():
    from pro_max.model.ui_logic import update_recent

    assert update_recent(['a', 'b'], ['b', 'c']) == ['c', 'b', 'a']
    assert update_recent([], ['a', 'b', 'a']) == ['a', 'b']
    assert update_recent(['a', 'b'], []) == ['a', 'b']
    assert update_recent(['a', 'b', 'c'], ['d'], limit=2) == ['d', 'a']
