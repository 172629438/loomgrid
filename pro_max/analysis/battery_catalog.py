# -*- coding: utf-8 -*-
"""电池型号库 + 电池选型对比（Ultra v2.26 BESS_CATALOG / compare_battery_options 原样迁移）。

从 apps/负荷曲线批量生成Ultra.py 原样搬过来的（数值不动），供 pro_max 的 battery /
deviceCompare 两个 action 使用。
"""

from __future__ import annotations

from pro_max.analysis.engineer import EnergyStorageEngineer

BESS_CATALOG = {
    'CATL_LFP_280': {
        'name': '宁德时代 LFP 280Ah', 'chemistry': 'LFP',
        'cycle_life': 8000, 'cycle_life_at_dod': 0.80,
        'calendar_life': 15, 'degradation': 0.012,  # 年衰减1.2%
        'efficiency_charge': 0.94, 'efficiency_discharge': 0.94,
        'cost_per_kwh': 650, 'safety': '高', 'note': '2026年工商业储能主力,循环寿命长'
    },
    'BYD_BLADE_LFP': {
        'name': '比亚迪刀片电池 LFP', 'chemistry': 'LFP',
        'cycle_life': 7000, 'cycle_life_at_dod': 0.80,
        'calendar_life': 15, 'degradation': 0.010,  # 刀片结构更耐衰减
        'efficiency_charge': 0.93, 'efficiency_discharge': 0.94,
        'cost_per_kwh': 680, 'safety': '极高', 'note': '针刺不起火,空间利用率高'
    },
    'EVE_LFP_280': {
        'name': '亿纬锂能 LFP 280Ah', 'chemistry': 'LFP',
        'cycle_life': 6000, 'cycle_life_at_dod': 0.80,
        'calendar_life': 12, 'degradation': 0.015,
        'efficiency_charge': 0.92, 'efficiency_discharge': 0.93,
        'cost_per_kwh': 580, 'safety': '高', 'note': '性价比高,二线品牌首选'
    },
    'HIGEE_SODIUM': {
        'name': '海基新能源 钠离子电池', 'chemistry': 'Sodium-ion',
        'cycle_life': 4000, 'cycle_life_at_dod': 0.80,
        'calendar_life': 10, 'degradation': 0.020,  # 钠电衰减较快
        'efficiency_charge': 0.88, 'efficiency_discharge': 0.89,
        'cost_per_kwh': 400, 'safety': '极高', 'note': '低温性能优(-20C仍有80%),成本最低'
    },
    'CATL_NMC_100': {
        'name': '宁德时代 NMC 100Ah', 'chemistry': 'NMC',
        'cycle_life': 3000, 'cycle_life_at_dod': 0.90,
        'calendar_life': 10, 'degradation': 0.025,
        'efficiency_charge': 0.95, 'efficiency_discharge': 0.95,
        'cost_per_kwh': 750, 'safety': '中', 'note': '能量密度高,适合空间受限场景'
    },
}


def compare_battery_options(load_array, time_labels=None, date_labels=None,
                            province=None, month=None, periods=None, billing=None, models=None):
    """v2.26: 电池选型对比--用不同电池参数跑经济模型,输出对比表.

    Returns:
        [{'model': ..., 'name': ..., 'irr': ..., 'payback': ..., 'annual_revenue': ..., ...}, ...]
    """
    if models is None:
        models = list(BESS_CATALOG.keys())
    results = []
    for model_key in models:
        b = BESS_CATALOG.get(model_key)
        if not b:
            continue
        report = EnergyStorageEngineer.diagnose(
            load_array, time_labels=time_labels, date_labels=date_labels,
            province=province, month=month, periods=periods, billing=billing,
            system_cost_per_kwh=b["cost_per_kwh"]
        )
        econ = report.get("economics", {})
        rec = report.get("recommendation", {})
        results.append({
            "model": model_key, "name": b["name"], "chemistry": b.get("chemistry", "?"),
            "cycle_life": b["cycle_life"], "cost_per_kwh": b["cost_per_kwh"],
            "safety": b.get("safety", "?"),
            "annual_revenue": econ.get("annual_revenue", 0),
            "payback_years": econ.get("payback_years", 99),
            "roi_est": econ.get("roi_est", 0),
            "rec_power": rec.get("power_kw", 0),
            "rec_capacity": rec.get("capacity_kwh", 0),
        })
    results.sort(key=lambda r: r["payback_years"])
    return results
