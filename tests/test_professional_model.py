from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pytest

from pro.model import professional_ports as ports

from pro.model.professional import (
    MERGE_CHARGE,
    ProfessionalModel,
    annualized_days,
    build_segments,
    combined_factor,
    drop_zero,
    effective_days,
    mode_errors,
    select_segments,
    settings_status,
    system_scale,
)

from pro.model.professional_simulation import (
    ALL_YEARS,
    SimulationDraft,
    best_source,
    month_distance,
    simulate,
)

from pro.pipeline.workers import _eta_text as format_eta


def array(*values):
    return np.asarray(values, dtype=float)


def monthly(year, month, rows):
    key = f"{year}-{month:02d}"

    return {
        "month_str": key,
        "load_array": np.asarray(rows, dtype=float),
        "time_labels": ["00:00", "12:00"],
        "date_labels": [
            f"{key}-{i + 1:02d}"
            for i in range(len(rows))
        ],
    }


@dataclass
class Summary:
    asset_value: str
    month_str: str


class Config:
    def __init__(self):
        self.values = {}

    def app_set(self, key, default=None):
        return self.values.get(key, default)

    def set_app(self, key, value):
        self.values[key] = value

    def provinces(self):
        return ["浙江"]

    def get_province_groups(self, province):
        return [1, 2] if province == "浙江" else []

    def get_periods_for_all_months(self, province):
        return {}

    def get_season_map(self, province):
        return {
            "冬季": [12, 1, 2],
            "夏季": [6, 7, 8],
        }


class Settings:
    def __init__(self, summaries):
        self.summaries = summaries
        self.bills = {}
        self.multipliers = {}

    def effective_billing(self, idx):
        return self.bills.get(idx)

    def effective_multiplier(self, idx):
        return self.multipliers.get(idx, 1.0)


class Provider:
    def __init__(self, data):
        self.data = data

    def get_group_data(self, summary):
        return self.data.get(summary.month_str)


@pytest.fixture
def model(monkeypatch):
    data = {
        "2024-01": monthly(
            2024, 1, [[1, 2], [3, 4], [5, 6]]
        ),
        "2024-02": monthly(
            2024, 2, [[7, 8], [9, 10]]
        ),
    }

    summaries = [
        Summary("资产甲", key)
        for key in data
    ]

    config = Config()
    settings = Settings(summaries)
    settings.bills = {
        0: {"value": 100.0},
        1: {"value": 200.0},
    }

    settings.multipliers = {0: 2.0, 1: 3.0}

    monkeypatch.setattr(ports, "defaults", lambda: (95, 93))
    monkeypatch.setattr(
        ports,
        "month_number",
        lambda text: int(text[-2:]),
    )
    monkeypatch.setattr(ports, "unify", lambda data: data)

    def fake_spaces(load, labels, segments, **kwargs):
        n = len(load)
        z = np.zeros(n)
        c1 = np.full(n, 100.0)
        d1 = np.full(n, 300.0)
        d2 = np.full(n, 280.0)

        return (
            [c1, z, z],
            [z, d1, d2],
            ["充电1", "放电1", "放电2"],
            ["充电1", "放电1", "放电2"],
        )

    monkeypatch.setattr(
        ports,
        "compute_segmented_spaces",
        fake_spaces,
    )

    def reference_daily(charge, discharge, basis):
        if not charge and not discharge:
            return np.empty(0)

        if basis == "min_feasible":
            return np.min(
                np.stack(charge + discharge),
                axis=0,
            )

        pairs = [
            np.minimum(c, d)
            for c, d in zip(charge, discharge)
        ]

        if not pairs:
            return np.zeros(len((charge or discharge)[0]))

        return np.max(np.stack(pairs), axis=0)

    monkeypatch.setattr(ports, "daily_values", reference_daily)

    monkeypatch.setattr(
        ports,
        "calc_capacity_for_days",
        lambda target, values: float(
            np.sort(values)[::-1][target - 1]
        ),
    )

    return ProfessionalModel(
        "B",
        summaries,
        Provider(data),
        config,
        settings,
        "浙江",
        None,
        1.0,
    )


def test_mode_a_requires_strategy_and_billing():
    errors = mode_errors(
        "A",
        {"hasStrategy": False, "hasBilling": False},
    )

    assert errors == [
        "需量管理/峰谷套利模式必须选择省份策略。",
        "未设置容量线（需量限制）。",
    ]


def test_mode_b_requires_neither():
    assert mode_errors(
        "B",
        {"hasStrategy": False, "hasBilling": False},
    ) == []


def test_mode_c_requires_strategy():
    assert mode_errors(
        "C",
        {"hasStrategy": False, "hasBilling": False},
    ) == ["混合模式建议选择省份策略以定义放电时段。"]


def test_mode_status_uses_any_selected_summary():
    summaries = [
        Summary("资产甲", "2024-01"),
        Summary("资产甲", "2024-02"),
    ]

    settings = Settings(summaries)
    settings.bills[1] = {"value": 500}

    result = settings_status(
        Config(), settings, summaries, "浙江"
    )

    assert result["hasStrategy"] is True
    assert result["hasBilling"] is True
    assert result["groupCount"] == 2


def test_zero_billing_is_not_configured():
    summaries = [Summary("资产甲", "2024-01")]
    settings = Settings(summaries)
    settings.bills[0] = {"value": 0}

    result = settings_status(
        Config(), settings, summaries, "浙江"
    )

    assert result["hasBilling"] is False


def test_b_segments_are_full_day():
    segments = build_segments("B", [])

    assert len(segments) == 2
    assert segments[0]["label"] == "光伏返送存电"
    assert segments[1]["label"] == "负荷放电"

    for segment in segments:
        assert segment["start"] == 0.0
        assert segment["end"] == 24.0


def test_c_fallback_to_full_day_discharge():
    segments = build_segments("C", [])

    assert len(segments) == 2
    assert segments[1]["label"] == "放电1"
    assert segments[1]["end"] == 24.0


def test_combined_factor():
    assert combined_factor(95, 93) == pytest.approx(0.95 * 0.93 ** 0.5)


def test_effective_days():
    assert effective_days(330, 365) == 330
    assert effective_days(330, 100) == 90
    assert effective_days(330, 0) == 0
    assert effective_days(1, 10) == 0


def test_annualized_days():
    assert annualized_days(90, 100) == 328
    assert annualized_days(0, 0) == 0


def test_zero_capacity_produces_zero_units():
    scale = system_scale(0, 125, 261.248, 95, 93)

    assert scale["units"] == 0
    assert scale["totalPower"] == 0
    assert scale["totalCapacity"] == 0
    assert scale["rte"] == "91.61%"   # v3.2.31fix: 往返 93% → 单边 sqrt(0.93)，DOD 95%×0.9644=91.61%


def test_system_units_ceil():
    scale = system_scale(522.497, 125, 261.248, 95, 93)

    assert scale["units"] == 3
    assert scale["totalPower"] == pytest.approx(375)
    assert scale["totalCapacity"] == pytest.approx(783.744)


def test_drop_placeholder_zeros():
    values = drop_zero([
        array(0, 0),
        array(10, 20),
        array(np.nan, np.nan),
        array(0, 1),
    ])

    assert len(values) == 2
    np.testing.assert_allclose(values[0], [10, 20])
    np.testing.assert_allclose(values[1], [0, 1])


def test_merge_all_three_segments():
    result = select_segments(
        [array(1, 2), array(3, 4), array(5, 6)],
        ["充电1", "充电2", "充电3"],
        MERGE_CHARGE,
        MERGE_CHARGE,
    )

    assert len(result) == 1
    np.testing.assert_allclose(result[0], [9, 12])


def test_month_distance_cross_year():
    assert month_distance(1, 12) == 1
    assert month_distance(12, 1) == 1
    assert month_distance(1, 7) == 6


def test_best_source_cross_year():
    assert best_source(1, [3, 11, 12], {}) == 12


def test_best_source_prefer_same_season():
    result = best_source(
        1,
        [3, 11, 12],
        {"冬季": [12, 1, 2]},
    )

    assert result == 12


def test_cyclic_simulation_leap_year():
    original = {
        "2024-01": monthly(
            2024, 1, [[1, 2], [3, 4]]
        )
    }

    result = simulate(
        original,
        {
            2024: {
                2: {
                    "src": "01月",
                    "strategy": "循环复制",
                }
            }
        },
    )

    feb = result["2024-02"]

    assert feb["load_array"].shape == (29, 2)
    assert feb["date_labels"][-1] == "2024-02-29"
    assert feb["simulated"] is True

    np.testing.assert_allclose(feb["load_array"][0], [1, 2])
    np.testing.assert_allclose(feb["load_array"][1], [3, 4])
    np.testing.assert_allclose(feb["load_array"][2], [1, 2])

    assert "2024-02" not in original


def test_average_simulation():
    original = {
        "2023-01": monthly(
            2023, 1, [[1, 2], [3, 4]]
        )
    }

    result = simulate(
        original,
        {
            2023: {
                2: {
                    "src": "01月",
                    "strategy": "平均曲线",
                }
            }
        },
    )

    feb = result["2023-02"]

    assert feb["load_array"].shape == (28, 2)

    np.testing.assert_allclose(
        feb["load_array"],
        np.tile([2, 3], (28, 1)),
    )


def test_simulation_does_not_overwrite_original():
    original = {
        "2024-01": monthly(2024, 1, [[1, 2]]),
        "2024-02": monthly(2024, 2, [[10, 20]]),
    }

    result = simulate(
        original,
        {
            2024: {
                2: {
                    "src": "01月",
                    "strategy": "循环复制",
                }
            }
        },
    )

    np.testing.assert_allclose(
        result["2024-02"]["load_array"],
        [[10, 20]],
    )


def test_all_years_has_independent_configs():
    original = {
        "2023-01": monthly(2023, 1, [[1, 2]]),
        "2024-06": monthly(2024, 6, [[3, 4]]),
    }

    draft = SimulationDraft(original, {})
    draft.select_year(ALL_YEARS)
    result = draft.configs()

    assert set(result) == {2023, 2024}
    assert len(result[2023]) == 11
    assert len(result[2024]) == 11

    assert result[2023][2]["src"] == "01月"
    assert result[2024][2]["src"] == "06月"


def test_no_simulation_config_rejected():
    original = {
        f"2024-{m:02d}": monthly(2024, m, [[1, 2]])
        for m in range(1, 13)
    }

    draft = SimulationDraft(original, {})

    with pytest.raises(ValueError, match="没有配置任何模拟月份"):
        draft.configs()


def test_month_multiplier_and_billing(model):
    jan = model.spaces["2024-01"]
    feb = model.spaces["2024-02"]

    assert jan.multiplier == 2.0
    assert feb.multiplier == 3.0
    assert jan.cap == 100
    assert feb.cap == 200


def test_model_available_days(model):
    assert model.available_days == 5


def test_monthly_table_one_column_per_segment(model):
    table = model.monthly_table()

    assert table["headers"] == [
        "月份",
        "充电1",
        "放电1",
        "放电2",
        "月最小段总和(kWh)",
    ]

    assert table["rows"][0] == [
        "2024-01",
        "300.00",
        "900.00",
        "840.00",
        "300.00",
    ]


def test_full_load_no_unpaired_discharge(model):
    model.set_param("estimate", "full_load")

    values = model.daily_demands()

    # charge=[100] discharge=[300,280] 只能配成一个循环。
    np.testing.assert_allclose(values, np.full(5, 100.0))


def test_daily_table_full_load(model):
    model.set_param("estimate", "full_load")

    table = model.daily_table()

    assert table["rows"][0][-1] == "100.000"


def test_capacity_reverse(model):
    model.set_param("targetDays", 365)
    capacity = model.calculate_capacity()

    assert capacity == pytest.approx(round(100 / (0.95 * 0.93 ** 0.5), 3))


def test_satisfaction_uses_combined_factor(model):
    model.set_param("capacity", 100)
    assert model.calculate_days() == 5

    model.set_param("capacity", 200)
    assert model.calculate_days() == 0


def test_zero_effective_target(model):
    model.set_param("targetDays", 1)

    assert model.calculate_capacity() == 0
    assert model.snapshot()["scale"]["units"] == 0


def test_simulation_restore_and_asset_sync(model):
    draft = model.simulation_draft()

    model.apply_simulation(draft)

    assert model.simulated
    assert model.available_days > 5

    model.restore_original()

    assert not model.simulated
    assert model.available_days == 5

    model.apply_simulation(model.simulation_draft())
    model.update_asset_summaries(
        model.summaries,
        "浙江",
        None,
        1.0,
    )

    assert not model.simulated
    assert model.available_days == 5


def test_persisted_settings(model):
    model.set_param("dod", 91)
    model.set_param("efficiency", 94)
    model.set_param("ratedPower", 250.0)
    model.set_param("capacityMode", "one_one")

    model.save_parameters()

    assert model.config.values["pw_dod"] == 91
    assert model.config.values["pw_sys_eff"] == 94
    assert model.config.values["pw_rated_power"] == 250
    assert model.config.values["pw_capacity_mode"] == "one_one"


def test_invalid_numeric_parameter(model):
    with pytest.raises(ValueError):
        model.set_param("capacity", float("nan"))


def test_mode_b_cannot_ignore_negative(model):
    model.set_param("ignoreNegative", True)
    assert model.p.ignore_negative is False


def test_eta():
    assert format_eta(0, 100, 1) == ""
    assert format_eta(10, 100, 0.1) == ""

    assert format_eta(10, 100, 10) == (
        "已完成 10/100 张，预计剩余 1分30秒"
    )


# 以下是真实服务契约测试，故意不使用 monkeypatch。
# 此段应与仓库已有 services.capacity、services.pvfeedback 对拍。

def test_real_capacity_service_full_load_contract():
    values = ports.daily_values(
        [array(100, 80)],
        [array(300, 200), array(280, 250)],
        "full_load",
    )

    np.testing.assert_allclose(values, [100, 80])


def test_real_capacity_service_conservative_contract():
    values = ports.daily_values(
        [array(100, 80), array(40, 90)],
        [array(300, 200)],
        "min_feasible",
    )

    np.testing.assert_allclose(values, [40, 80])


def test_real_pv_service_contract():
    result = ports.feedback(
        [[-10, -20, 5], [2, 3, 4]],
        ["00:00", "01:00", "02:00"],
        ["2024-01-01", "2024-01-02"],
        2.0,
    )

    np.testing.assert_allclose(result.energy, [60.0, 0.0])
    np.testing.assert_allclose(result.power, [40.0, 0.0])


def test_real_time_parser_contract():
    values = ports.time_hours(["00:00", "12:30", "23:45"])

    np.testing.assert_allclose(values, [0.0, 12.5, 23.75])


def test_real_month_parser_contract():
    assert ports.month_number("2024-09") == 9
    assert ports.month_number("未知月份") is None
