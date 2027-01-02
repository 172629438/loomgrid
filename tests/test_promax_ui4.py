
from __future__ import annotations

import csv
import importlib
import threading

import numpy as np
import pytest

from pro_max.professional.actions import run_action
from pro_max.professional.exports import (
    export_proposal_html,
    export_report,
    export_space_csv,
    proposal_text,
)
from pro_max.professional.model import (
    ProfessionalModel,
    ProfessionalOptions,
    SourceGroup,
    SpaceResult,
    month_number,
    month_year,
    resample_load,
)
from pro_max.professional.presentation import (
    daily_table,
    monthly_table,
    plain,
    snapshot,
    visible_columns,
)
from pro_max.professional.services import (
    ProfessionalServices,
    ServiceUnavailable,
)


def make_group(
    index=0,
    asset="A001",
    month="2025-01",
    loads=None,
    times=None,
    billing=500,
    multiplier=1.0,
):
    if loads is None:
        loads = [
            [100, 200, 300, 400],
            [110, 210, 310, 410],
        ]

    arr = np.asarray(loads, dtype=float)

    if times is None:
        times = ["00:00", "06:00", "12:00", "18:00"]

    return SourceGroup(
        index=index,
        asset=asset,
        month=month,
        billing=(
            {"value": billing}
            if billing is not None
            else None
        ),
        multiplier=multiplier,
        data={
            "load_array": arr,
            "time_labels": times,
            "date_labels": [
                f"{month}-{i + 1:02d}"
                for i in range(arr.shape[0])
            ],
        },
    )


def fake_segmented_spaces(
    arr,
    times,
    segments,
    *,
    billing,
    mode,
    rated_power,
    ignore_negative,
):
    # 只用于测试 UI 数据流，非生产空间算法。
    return (
        [arr[:, 0].copy()],
        [arr[:, 1].copy()],
        ["谷段"],
        ["峰段"],
    )


def make_services():
    return ProfessionalServices(
        segment_periods=lambda periods: list(periods),
        segmented_spaces=fake_segmented_spaces,
    )


def make_model(mode="A"):
    model = ProfessionalModel(mode, make_services())

    model.load(
        [make_group()],
        province="浙江",
        periods={
            "1": [
                {"type": "charge", "start": 0, "end": 6},
                {"type": "discharge", "start": 6, "end": 12},
            ],
        },
    )

    model.recalculate()
    return model


def test_pure_professional_package_imports():
    modules = [
        "pro_max.professional.model",
        "pro_max.professional.services",
        "pro_max.professional.presentation",
        "pro_max.professional.actions",
        "pro_max.professional.exports",
        "pro_max.professional.adapters",
    ]

    for name in modules:
        module = importlib.import_module(name)
        assert module is not None


def test_pure_layer_has_no_pyside_import():
    import ast
    from pathlib import Path

    directory = (
        Path(__file__).resolve().parents[1]
        / "pro_max"
        / "professional"
    )

    for path in directory.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [item.name for item in node.names]

            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]

            else:
                continue

            assert not any(
                name == "PySide6"
                or name.startswith("PySide6.")
                or name == "pro"
                or name.startswith("pro.")
                for name in names
            ), path


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("A001|2025-01", 1),
        ("A-001|2025-12", 12),
        ("2025-09", 9),
        ("7", 7),
        ("A001|2", 2),
    ],
)
def test_month_number(key, expected):
    assert month_number(key) == expected


@pytest.mark.parametrize(
    "value",
    [
        "2025-00",
        "2025-13",
        "bad",
        "",
    ],
)
def test_invalid_month(value):
    with pytest.raises(ValueError):
        month_number(value)


def test_year_from_composite_key():
    assert month_year("A001|2025-03") == 2025
    assert month_year("2024-12") == 2024
    assert month_year("A001|3") is None


def test_mode_defaults():
    a = ProfessionalOptions.create("A")
    b = ProfessionalOptions.create("B")
    c = ProfessionalOptions.create("C")

    assert a.ignore_negative is True
    assert b.ignore_negative is False
    assert c.ignore_negative is False

    assert c.need_capacity is True

    assert a.target_days == 330
    assert a.unit_power == 125
    assert a.unit_capacity == pytest.approx(261.248)
    assert a.config_capacity == 100
    assert a.dod == 95


def test_invalid_options_are_atomic():
    options = ProfessionalOptions.create("C")

    with pytest.raises(ValueError):
        options.update({
            "rated_power": 300,
            "dod": 10,
        })

    assert options.rated_power == 100
    assert options.dod == 95


def test_invalid_numeric_options():
    options = ProfessionalOptions.create("A")

    for values in (
        {"dod": 101},
        {"target_days": 0},
        {"unit_capacity": 0},
        {"unit_power": float("nan")},
        {"rated_power": float("inf")},
        {"pv_algorithm": 5},
    ):
        with pytest.raises(ValueError):
            options.update(values)


def test_same_asset_month_merged():
    model = ProfessionalModel("A", make_services())

    model.load([
        make_group(index=0),
        make_group(index=1),
    ])

    assert len(model.monthly_data) == 1
    assert model.available_days == 4

    item = model.monthly_data["A001|2025-01"]

    assert item.index == 1
    assert item.load_array.shape == (4, 4)


def test_multiple_assets_not_overwritten():
    model = ProfessionalModel("A", make_services())

    model.load([
        make_group(asset="A001", index=3),
        make_group(asset="A002", index=9),
    ])

    assert len(model.monthly_data) == 2
    assert model.available_days == 4

    assert model.monthly_data["A001|2025-01"].index == 3
    assert model.monthly_data["A002|2025-01"].index == 9


def test_incompatible_same_month_not_merged():
    model = ProfessionalModel("A", make_services())

    model.load([
        make_group(),
        make_group(
            index=1,
            times=["00:15", "06:15", "12:15", "18:15"],
        ),
    ])

    assert model.available_days == 2
    assert model.load_warnings
    assert "时间标签" in model.load_warnings[0]


def test_resample_interpolation():
    source = np.array([[0.0, 100.0]])

    result = resample_load(
        source,
        ["00:00", "12:00"],
        ["00:00", "06:00", "12:00", "18:00"],
    )

    np.testing.assert_allclose(
        result,
        [[0, 50, 100, 100]],
    )


def test_resample_max_pooling():
    source = np.array([[10, 200, 30, 100]])

    result = resample_load(
        source,
        ["00:00", "06:00", "12:00", "18:00"],
        ["00:00", "12:00"],
    )

    np.testing.assert_allclose(result, [[200, 100]])


def test_unify_resolution():
    model = ProfessionalModel("A", make_services())

    model.load([
        make_group(),
        make_group(
            month="2025-02",
            loads=[[10, 100]],
            times=["00:00", "12:00"],
        ),
    ])

    assert model.monthly_data["A001|2025-02"].points == 4


def test_month_billing_and_multiplier_link():
    captured = []

    def spaces(arr, times, segments, **kwargs):
        captured.append((
            float(arr[0, 0]),
            kwargs.get("billing"),
        ))

        return fake_segmented_spaces(
            arr,
            times,
            segments,
            **kwargs,
        )

    services = make_services()
    services.segmented_spaces = spaces

    model = ProfessionalModel("A", services)

    model.load([
        make_group(
            month="2025-01",
            index=6,
            billing=500,
            multiplier=2.0,
        ),
        make_group(
            month="2025-02",
            index=11,
            billing=700,
            multiplier=3.0,
        ),
    ])

    model.recalculate()

    assert captured == [
        (200.0, {"value": 500}),
        (300.0, {"value": 700}),
    ]


def test_global_multiplier_fallback():
    model = ProfessionalModel("A", make_services())

    model.load(
        [make_group(multiplier=None)],
        global_multiplier=3.0,
    )

    model.recalculate()

    result = model.spaces["A001|2025-01"]

    np.testing.assert_allclose(
        result.charge[0],
        [300, 330],
    )


def test_mode_c_can_disable_capacity_limit():
    captured = []

    services = make_services()

    def spaces(arr, times, segments, **kwargs):
        captured.append(kwargs["billing"])

        return fake_segmented_spaces(
            arr,
            times,
            segments,
            **kwargs,
        )

    services.segmented_spaces = spaces

    model = ProfessionalModel("C", services)
    model.options.need_capacity = False

    model.load([make_group()])
    model.recalculate()

    assert captured == [None]


def test_month_filter_changes_effective_days():
    model = ProfessionalModel("A", make_services())

    model.load([
        make_group(month="2025-01"),
        make_group(month="2025-02"),
    ])

    assert model.available_days == 4

    model.set_months([2])
    model.recalculate()

    assert model.available_days == 2
    assert model.effective_days == 1

    assert list(model.work_data()) == ["A001|2025-02"]


def test_empty_month_filter():
    model = make_model()

    model.set_months([])
    model.recalculate()

    assert model.available_days == 0
    assert model.calculate_capacity() == 0
    assert model.calculate_days() == (0, 0)


def test_minimum_capacity_rule():
    model = make_model()

    model.options.target_days = 365
    model.options.dod = 100

    assert model.daily_needs() == [100, 110]
    assert model.calculate_capacity() == 100


def test_target_days_old_percentile_rule():
    model = make_model()

    model.options.target_days = 330
    model.options.dod = 95

    # int(330 * 2 / 365) = 1
    # 排序 [100, 110]，取 index = 2 - 1 = 1。
    assert model.effective_days == 1

    assert model.calculate_capacity() == pytest.approx(
        round(110 / 0.95, 3)
    )


def test_capacity_rule_365_days_choose_330():
    model = ProfessionalModel("A", make_services())

    model.load([
        make_group(
            loads=np.tile([100, 200, 300, 400], (365, 1)),
        ),
    ])

    model.spaces = {
        "A001|2025-01": SpaceResult(
            charge=[np.arange(1, 366, dtype=float)],
            discharge=[np.full(365, 1000.0)],
        )
    }

    model.options.target_days = 330
    model.options.dod = 100

    assert model.calculate_capacity() == 36


def test_full_pairing_old_rule():
    model = make_model()

    model.spaces["A001|2025-01"] = SpaceResult(
        charge=[
            np.array([100, 200]),
            np.array([300, 400]),
        ],
        discharge=[
            np.array([80, 150]),
            np.array([240, 350]),
        ],
    )

    model.options.estimate = "full"

    assert model.daily_needs() == [240, 350]


def test_soc_service_injection():
    services = make_services()

    calls = []

    def soc(**kwargs):
        calls.append(kwargs)
        return np.array([100.0, 200.0]), 20.0

    services.soc_needs = soc

    model = ProfessionalModel("C", services)

    model.load([
        make_group(month="2025-01"),
        make_group(month="2025-02"),
    ])

    model.recalculate()
    model.options.estimate = "soc"

    assert model.daily_needs() == [100, 200, 100, 200]

    assert calls[0]["initial_soc"] == 0.0
    assert calls[1]["initial_soc"] == 20.0

    assert calls[0]["dod"] == pytest.approx(0.95)


def test_soc_not_silently_replaced():
    model = make_model()

    model.options.estimate = "soc"

    with pytest.raises(ServiceUnavailable):
        model.daily_needs()


def test_satisfied_days_uses_usable_capacity_after_dod():
    model = make_model()

    # dod 默认 95：可用 = 110 × 0.95 = 104.5 → needs [100, 110] 中仅 100 满足。
    model.options.config_capacity = 110

    actual, effective = model.calculate_days()

    assert actual == 1
    assert effective == 182

    # 同容量把 dod 调到 50 → 可用 55 → 0 天满足（旧实现按装机直接比会报 1）。
    model.options.dod = 50
    assert model.calculate_days() == (0, 0)


def test_unit_scale_ceil():
    model = make_model()

    model.options.config_capacity = 522.497

    scale = model.system_scale()

    assert scale["units"] == 3
    assert scale["total_power"] == 375
    assert scale["total_capacity"] == pytest.approx(783.744)


def test_zero_capacity_keeps_one_unit_compat():
    model = make_model()

    model.options.config_capacity = 0

    assert model.system_scale()["units"] == 1


def test_visible_columns_remove_placeholders():
    model = make_model()

    model.charge_labels = ["谷", "平", "峰"]
    model.discharge_labels = ["谷", "平", "峰"]

    zero = np.zeros(2)

    model.spaces = {
        "A001|2025-01": SpaceResult(
            charge=[
                np.array([100.0, 110.0]),
                zero,
                zero,
            ],
            discharge=[
                zero,
                zero,
                np.array([200.0, 210.0]),
            ],
            charge_labels=["谷", "平", "峰"],
            discharge_labels=["谷", "平", "峰"],
        )
    }

    columns = visible_columns(model)

    assert columns == [
        ("charge", "谷"),
        ("discharge", "峰"),
    ]

    monthly = monthly_table(model)
    daily = daily_table(model, "A001|2025-01")

    assert monthly["headers"] == [
        "月份",
        "谷",
        "峰",
        "容量线(kW)",
        "月最小值(kWh)",
    ]

    assert monthly["rows"][0][-1] == "210.00"
    assert daily["rows"][0][-1] == "100.000"


def test_pv_does_not_double_subtract():
    model = make_model()

    original = model.monthly_data[
        "A001|2025-01"
    ].load_array.copy()

    profile = {
        "A001|2025-01": np.full((2, 4), 50.0)
    }

    model.set_pv_profile(profile)

    first = model.work_data()["A001|2025-01"].load_array.copy()

    model.set_pv_profile(profile)

    second = model.work_data()["A001|2025-01"].load_array.copy()

    np.testing.assert_allclose(first, original - 50)
    np.testing.assert_allclose(second, first)

    np.testing.assert_allclose(
        model.monthly_data["A001|2025-01"].load_array,
        original,
    )


def test_pv_padding_preserves_existing_days():
    result = ProfessionalModel.align_pv(
        np.array([
            [1, 2],
            [3, 4],
        ]),
        days=4,
        points=2,
    )

    np.testing.assert_allclose(
        result,
        [
            [1, 2],
            [3, 4],
            [3, 4],
            [3, 4],
        ],
    )


def test_cleaned_data_by_composite_key():
    model = make_model()

    model.set_cleaned_data({
        "A001|2025-01": {
            "load_array": np.full((2, 4), 88.0),
        }
    })

    model.recalculate()

    arr = model.monthly_data["A001|2025-01"].load_array

    np.testing.assert_allclose(arr, 88.0)


def test_scenario_restore():
    import copy

    model = make_model()

    original = model.monthly_data["A001|2025-01"]

    updated = copy.copy(original)
    updated.load_array = original.load_array * 2
    updated.simulated = True

    model.save_scenario(
        "模拟1",
        {"A001|2025-01": updated},
    )

    assert model.active_scenario == "模拟1"

    assert (
        model.work_data()["A001|2025-01"].load_array[0, 0]
        == 200
    )

    model.switch_scenario("原始数据")

    assert model.active_scenario == ""

    assert (
        model.work_data()["A001|2025-01"].load_array[0, 0]
        == 100
    )

    assert "模拟1" in model.scenarios


def test_fork_does_not_change_original_options():
    model = make_model()

    worker = model.fork()
    worker.options.dod = 80
    worker.set_months([])

    assert model.options.dod == 95
    assert model.available_days == 2


def test_fitted_curves_are_used_in_professional_only():
    calls = []

    def fit(arr, **kwargs):
        calls.append(kwargs)
        return [
            (np.array([50, 60, 70, 80]), "拟合"),
        ], {}

    model = make_model()

    model.services.fitted_curves = fit

    model.plot_options = {
        "enable_fit_overlay": True,
        "fit_algorithm": "percentile",
    }

    model.recalculate()

    assert len(calls) == 1

    model.options.engine = "basic"
    model.recalculate()

    assert len(calls) == 1


def test_no_finance_fallback():
    model = make_model()

    with pytest.raises(ServiceUnavailable):
        model.update_economics()


def test_economics_injection():
    model = make_model()

    model.services.economic_summary = (
        lambda model, **kwargs: {
            "irr": 12.3,
            "npv": 50000,
            "payback_years": 6.4,
        }
    )

    result = model.update_economics()

    assert result["irr"] == 12.3

    state = snapshot(model)

    assert state["steps"]["econ"] is True
    assert "NPV" in state["economicText"]


def test_plain_converts_nan_infinity():
    value = plain({
        "arr": np.array([1, np.nan]),
        "infinite": float("inf"),
        "count": np.int64(5),
    })

    assert value == {
        "arr": [1.0, None],
        "infinite": None,
        "count": 5,
    }


def test_export_space_csv(tmp_path):
    model = make_model()

    path = tmp_path / "space.csv"

    export_space_csv(model, path)

    assert path.read_bytes().startswith(b"\xef\xbb\xbf")

    with path.open(
        encoding="utf-8-sig",
        newline="",
    ) as fp:
        rows = list(csv.reader(fp))

    assert rows[0] == [
        "月份",
        "充电_谷段",
        "放电_峰段",
        "月最小值(kWh)",
    ]

    assert rows[1][-1] == "210.00"


def test_export_report_csv(tmp_path):
    model = make_model()

    path = tmp_path / "report.csv"

    export_report(model, path)

    text = path.read_text(encoding="utf-8-sig")

    assert "逐日充放电明细" in text
    assert "月度充放电空间汇总" in text
    assert "2025-01-01" in text


def test_proposal_uses_real_configuration():
    model = make_model()

    model.options.config_capacity = 456.123

    text = proposal_text(
        model,
        ["overview", "config"],
    )

    assert "456.123" in text
    assert "A001" in text
    assert "【经济指标】" not in text


def test_proposal_escapes_html(tmp_path):
    path = tmp_path / "proposal.html"

    export_proposal_html(
        "<script>alert(1)</script>",
        path,
    )

    text = path.read_text(encoding="utf-8")

    assert "<script>" not in text
    assert "&lt;script&gt;" in text


def test_basic_engine_disables_advanced_action():
    model = make_model()
    model.options.engine = "basic"

    with pytest.raises(ValueError, match="专业引擎"):
        run_action(
            model,
            "monteCarlo",
            {},
            lambda current, total: None,
            threading.Event(),
        )


def test_milp_success_updates_capacity():
    model = make_model()

    model.services.actions["milp"] = (
        lambda model, payload, progress, cancel: {
            "status": "optimal",
            "capacity": 522.496,
            "text": "最优解",
        }
    )

    run_action(
        model,
        "milp",
        {},
        lambda current, total: None,
        threading.Event(),
    )

    assert model.options.config_capacity == pytest.approx(
        522.496
    )


def test_milp_failure_does_not_update_capacity():
    model = make_model()

    model.services.actions["milp"] = (
        lambda model, payload, progress, cancel: {
            "status": "timeout",
            "capacity": 9999,
        }
    )

    original = model.options.config_capacity

    with pytest.raises(ValueError):
        run_action(
            model,
            "milp",
            {},
            lambda current, total: None,
            threading.Event(),
        )

    assert model.options.config_capacity == original


def test_cancelled_action_not_executed():
    model = make_model()

    cancel = threading.Event()
    cancel.set()

    result = run_action(
        model,
        "monteCarlo",
        {},
        lambda current, total: None,
        cancel,
    )

    assert result["cancelled"] is True
