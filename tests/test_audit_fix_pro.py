# -*- coding: utf-8 -*-
"""v0.7 深度审查报告 Pro 应用层修复回归（PRO-P2-1..9 + P1-14）。"""
from __future__ import annotations

import multiprocessing
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pro.model import professional_ports as ports
from pro.model.export_confirm import ExportConfirmSession
from pro.model.file_input import collect_paths, has_supported, walk_dir
from pro.model.preview_settings import PreviewSession
from pro.model.professional import ProfessionalModel

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Summary:
    asset_value: str
    month_str: str
    file_path: str = "f.xlsx"
    sheet_name: str = "Sheet1"
    min_val: float = 0.0
    max_val: float = 100.0
    date_count: int = 2
    time_points: int = 24

    def __post_init__(self):
        # PreviewSession 读取 summary.mapping；GroupSummary 同样有该属性。
        self.mapping = {}


HOURS = [f"{h:02d}:00" for h in range(24)]
PROFILE = np.asarray(
    [20.0] * 7 + [30.0] + [100.0] * 3 + [60.0] * 7
    + [100.0] * 3 + [50.0] * 2 + [20.0],
    dtype=float,
)
PERIODS = {
    "1": [
        {"start": 8, "end": 11, "type": "discharge"},
        {"start": 18, "end": 21, "type": "discharge"},
        {"start": 23, "end": 7, "type": "charge"},
    ]
}


class Config:
    def __init__(self, periods=None):
        self.values = {}
        self.periods = periods if periods is not None else PERIODS

    def app_set(self, key, default=None):
        return self.values.get(key, default)

    def set_app(self, key, value):
        self.values[key] = value

    def provinces(self):
        return ["浙江"]

    def get_province_groups(self, province):
        return [1] if province == "浙江" else []

    def get_periods_for_all_months(self, province):
        return self.periods

    def get_periods_for_month(self, province, month):
        return self.periods.get(str(month), [])

    def get_season_map(self, province):
        return {}

    def get_template_names(self):
        return []


class Settings:
    def __init__(self, summaries, bills=None, multipliers=None):
        self.summaries = summaries
        self.bills = bills or {}
        self.multipliers = multipliers or {}

    def effective_billing(self, idx):
        return self.bills.get(idx)

    def effective_multiplier(self, idx):
        return self.multipliers.get(idx, 1.0)


class Provider:
    def __init__(self, data):
        self.data = data

    def get_group_data(self, summary):
        return self.data.get(id(summary))


def monthly_data(summary, days):
    return {
        "month_str": summary.month_str,
        "load_array": np.tile(PROFILE, (days, 1)),
        "time_labels": list(HOURS),
        "date_labels": [
            f"{summary.month_str}-{d + 1:02d}" for d in range(days)
        ],
        "table_no": summary.asset_value,
        "asset": summary.asset_value,
        "sheet": summary.sheet_name,
    }


def make_model(summaries, days_by_summary, bills=None, multipliers=None,
               mode="A", province="浙江"):
    provider = Provider({
        id(summary): monthly_data(summary, days)
        for summary, days in zip(summaries, days_by_summary)
    })
    settings = Settings(summaries, bills=bills, multipliers=multipliers)
    return ProfessionalModel(
        mode, summaries, provider, Config(), settings, province, None, 1.0
    )


def basic_model(days=2):
    summary = Summary("A1", "2024-01")
    return summary, make_model(
        [summary], [days], bills={0: {"type": "capacity", "value": 100.0}}
    )


# ---------------------------------------------------------------------------
# P1-14 零容量满足天数
# ---------------------------------------------------------------------------

def test_p1_14_zero_capacity_days_is_zero():
    summary, model = basic_model()
    model.set_param("capacity", 0.0)
    assert model.calculate_days() == 0
    state = model.snapshot()
    assert state["satisfiedDays"] == 0
    assert state["annualizedDays"] == 0
    assert state["hasDaysResult"] is True


def test_p1_14_positive_capacity_counts_days():
    summary, model = basic_model(days=2)
    model.set_param("capacity", 1.0)
    assert model.calculate_days() == 2


@pytest.mark.parametrize("basis", ["min_feasible", "full_load"])
def test_p1_14_missing_charge_or_discharge_side_skipped(basis, monkeypatch):
    summary, model = basic_model()
    model.set_param("estimate", basis)
    model.set_param("capacity", 100.0)

    monkeypatch.setattr(
        model, "relevant",
        lambda month: ([np.full(2, 500.0)], []),
    )
    assert model.calculate_days() == 0

    monkeypatch.setattr(
        model, "relevant",
        lambda month: ([], [np.full(2, 500.0)]),
    )
    assert model.calculate_days() == 0


@pytest.mark.parametrize("basis", ["min_feasible", "full_load"])
def test_p1_14_daily_values_zero_when_side_missing(basis):
    values = ports.daily_values(
        [np.full(2, 500.0)], [], basis
    )
    np.testing.assert_allclose(values, [0.0, 0.0])


def test_p1_14_qml_disables_days_for_zero_capacity():
    qml = (ROOT / "pro" / "qml" / "ProfessionalWindow.qml").read_text(
        encoding="utf-8"
    )
    assert "readonly property bool hasCapacity" in qml
    assert "&& root.hasCapacity" in qml
    assert "配置容量为 0" in qml


# ---------------------------------------------------------------------------
# PRO-P2-1 嵌套目录：has_supported 与 walk_dir 递归语义一致
# ---------------------------------------------------------------------------

def test_p2_1_nested_folder_only_is_droppable(tmp_path):
    sub = tmp_path / "sub" / "deeper"
    sub.mkdir(parents=True)
    csv = sub / "2024.csv"
    csv.write_text("date,load\n2024-01-01,1\n", encoding="utf-8")

    assert has_supported([str(tmp_path)]) is True
    result = collect_paths([str(tmp_path)])
    assert result["files"] == [str(csv.resolve())]


def test_p2_1_depth_limit_matches_walk_dir(tmp_path):
    current = tmp_path
    for depth in range(8):
        (current / f"{depth}.csv").touch()
        current = current / "child"
        current.mkdir()

    found, limited = walk_dir(str(tmp_path), max_depth=6)
    assert len(found) == 7 and not limited
    assert has_supported([str(tmp_path)], max_depth=6) is True

    # 超过统一深度上限：只含深层文件的目录两边都判为空。
    deep_only = tmp_path / "deep_only"
    node = deep_only
    for depth in range(7):
        node = node / "level"
        node.mkdir(parents=True)
    (node / "too_deep.csv").touch()
    found_deep, _ = walk_dir(str(deep_only), max_depth=6)
    assert found_deep == []
    assert has_supported([str(deep_only)], max_depth=6) is False
    assert collect_paths([str(deep_only)])["files"] == []


def test_p2_1_max_files_cap_matches(tmp_path):
    for i in range(3):
        (tmp_path / f"{i}.csv").touch()
    found, limited = walk_dir(str(tmp_path), max_files=2)
    assert len(found) == 2 and limited
    assert has_supported([str(tmp_path)], max_files=2) is True
    assert has_supported([str(tmp_path)], max_files=0) is False


# ---------------------------------------------------------------------------
# PRO-P2-2 last_multiplier 恢复
# ---------------------------------------------------------------------------

def test_p2_2_preview_session_defaults_to_last_multiplier():
    cfg = Config()
    cfg.values["last_multiplier"] = 2.5
    session = PreviewSession([Summary("A1", "2024-01")], cfg)
    assert session.settings.global_multiplier == 2.5
    assert session.mult_draft == 2.5

    explicit = PreviewSession(
        [Summary("A1", "2024-01")], cfg, initial_multiplier=3.5
    )
    assert explicit.settings.global_multiplier == 3.5


def test_p2_2_persist_then_next_session_restores():
    cfg = Config()
    first = PreviewSession([Summary("A1", "2024-01")], cfg)
    first.settings.apply_global_multiplier(2.5)
    first.persist()
    assert cfg.values["last_multiplier"] == 2.5

    second = PreviewSession([Summary("A1", "2024-01")], cfg)
    assert second.settings.global_multiplier == 2.5
    assert second.result()["global_multiplier"] == 2.5


def test_p2_2_invalid_saved_multiplier_falls_back():
    cfg = Config()
    cfg.values["last_multiplier"] = float("nan")
    session = PreviewSession([Summary("A1", "2024-01")], cfg)
    assert session.settings.global_multiplier == 1.0


def test_p2_2_preview_bridge_begin_defaults_to_last_multiplier(qt_app):
    from PySide6.QtCore import QObject, Signal
    from lgui.requests import ReplyChannel
    from pro.bridge.preview import PreviewBridge
    from pro.bridge.preview_services_native import NativePreviewServices

    class App(QObject):
        logLine = Signal(str)

        def __init__(self, runner):
            super().__init__()
            self._runner = runner
            self._channel = ReplyChannel()
            self._channel.set_emit(lambda *a: None)

        def cancelDialog(self, token):
            pass

    cfg = Config()
    cfg.values["last_multiplier"] = 2.5
    summary = Summary("A1", "2024-01")
    runner = SimpleNamespace(
        summaries=[summary],
        data_provider=SimpleNamespace(
            get_group_data=lambda s: None,
            get_load_error=lambda s: "no data",
        ),
    )
    bridge = PreviewBridge(App(runner), services=NativePreviewServices(cfg=cfg))
    payload = {"summaries": [{}], "output_dir": "", "no_data_indices": [0]}

    assert bridge.begin(1, payload) is True
    assert bridge.session.settings.global_multiplier == 2.5
    assert bridge.view["mult"] == 2.5
    bridge._shutdown()
    bridge.queue.shutdown()

    # 显式 initial_multiplier 优先于配置里的 last_multiplier。
    bridge = PreviewBridge(App(runner), services=NativePreviewServices(cfg=cfg))
    explicit = dict(payload, initial_multiplier=4.0)
    assert bridge.begin(2, explicit) is True
    assert bridge.session.settings.global_multiplier == 4.0
    bridge._shutdown()
    bridge.queue.shutdown()


def test_p2_2_runner_preview_payload_carries_last_multiplier(qt_app, tmp_path):
    from pro.contracts import KIND_PREVIEW
    from pro.pipeline.runner import Runner

    class Channel:
        def __init__(self):
            self.calls = []

        def ask(self, kind, payload=None, timeout=600.0):
            self.calls.append((kind, dict(payload or {})))
            return {"__cancelled__": True}

        def cancel_all(self):
            pass

    cfg = Config()
    cfg.values["last_multiplier"] = 2.5
    channel = Channel()
    runner = Runner(
        SimpleNamespace(output_dir=str(tmp_path), quick_mode=False),
        channel,
        config_manager=cfg,
    )
    runner.summaries = [Summary("A1", "2024-01")]
    states = []
    runner.stateChanged.connect(states.append)

    assert runner._preview_confirm_loop() is False
    assert channel.calls and channel.calls[0][0] == KIND_PREVIEW
    assert channel.calls[0][1]["initial_multiplier"] == 2.5
    assert states[-1] == "cancelled"


# ---------------------------------------------------------------------------
# PRO-P2-3 模板切换后已开专业窗拿到新 settings
# ---------------------------------------------------------------------------

def test_p2_3_model_switches_settings_on_update():
    summary, model = basic_model()
    old = model.settings
    new = Settings(
        [summary],
        bills={0: {"type": "capacity", "value": 50.0}},
        multipliers={0: 2.0},
    )
    key = model.months[0]
    assert model.multiplier(key) == 1.0

    model.update_asset_summaries(
        [summary], "浙江", None, 2.0, settings_model=new
    )
    assert model.settings is new and model.settings is not old
    assert model.multiplier(key) == 2.0
    assert model._billing(key)["value"] == 50.0
    assert model.billing_signature()[0][1] == 50.0


def test_p2_3_template_switch_pushes_settings_to_open_window(qt_app):
    from pro.bridge.preview import PreviewBridge, SettingsFacade
    from pro.bridge.preview_services_native import NativePreviewServices

    pytest.importorskip("PySide6")

    summary = Summary("A1", "2024-01")
    templates = {
        "T": {
            "show_daily": True,
            "multiplier": 3.0,
            "billing_enabled": True,
            "capacity_value": 200.0,
        }
    }

    class Cfg(Config):
        def __init__(self):
            super().__init__()
            self.values["last_multiplier"] = 1.0
            self.templates = templates

        def get_template_names(self):
            return list(self.templates)

        def get_template(self, name):
            return self.templates.get(name)

    cfg = Cfg()
    bridge = PreviewBridge(None, services=NativePreviewServices(cfg=cfg))
    bridge.session = PreviewSession([summary], cfg, initial_multiplier=1.0)
    bridge._active = False
    bridge._facade = SettingsFacade(bridge.session.settings, bridge)

    class Owner:
        def __init__(self):
            self.window = object()
            self.contexts = []

        def sync(self, context):
            self.contexts.append(context)

        def close(self):
            pass

    owner = Owner()
    bridge._professional_owner = owner
    old_settings = bridge.session.settings

    bridge._load_template("T")

    assert bridge.session.settings is not old_settings
    assert len(owner.contexts) == 1
    context = owner.contexts[0]
    assert context["settings_model"] is bridge.session.settings
    assert context["global_multiplier"] == 3.0
    assert bridge.session.settings.effective_billing(0)["value"] == 200.0

    bridge._shutdown()
    bridge.queue.shutdown()


# ---------------------------------------------------------------------------
# PRO-P2-4 midwide 文件名消毒与去重
# ---------------------------------------------------------------------------

def test_p2_4_midwide_sanitizes_asset_and_never_overwrites(tmp_path):
    from pro.imaging.group_render import export_midwide

    class P:
        def get_group_data(self, summary):
            return {
                "load_array": [[1.0, 2.0]],
                "date_labels": ["2024-01-01"],
                "time_labels": ["00:00", "01:00"],
            }

    out = tmp_path / "out"
    lock = threading.RLock()
    summary = SimpleNamespace(asset_value="A/B", month_str="2024-01")

    first = export_midwide(summary, P(), str(out), lock)
    second = export_midwide(summary, P(), str(out), lock)

    assert Path(first).is_file() and Path(second).is_file()
    assert first != second
    assert Path(first).parent == out
    assert Path(first).name == "中间宽表_A_B_202401.xlsx"
    assert Path(second).name == "中间宽表_A_B_202401_1.xlsx"
    assert len(list(out.glob("*.xlsx"))) == 2


# ---------------------------------------------------------------------------
# PRO-P2-5 模板 NaN / Inf / 负倍率
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bad_multiplier", [float("nan"), float("inf"), -5, 0, 1e308])
def test_p2_5_template_numeric_sanitized(bad_multiplier):
    from pro.model.preview_settings import sanitize_template_settings

    result = sanitize_template_settings({
        "show_daily": True,
        "multiplier": bad_multiplier,
        "capacity_value": -100.0,
        "weekend_line_width": float("inf"),
    })
    assert result["multiplier"] == 1.0
    assert result["capacity_value"] == 0.0
    assert result["weekend_line_width"] == 1


def test_p2_5_load_template_never_yields_nan_or_negative_multiplier():
    cfg = Config()
    session = PreviewSession([Summary("A1", "2024-01")], cfg)
    assert session.load_template({
        "show_daily": True, "multiplier": float("nan"),
        "capacity_value": -100,
    }) is True
    result = session.result()
    assert result["global_multiplier"] == 1.0

    assert session.load_template({
        "show_daily": True, "multiplier": -5,
    }) is True
    assert session.result()["global_multiplier"] == 1.0


def test_p2_5_json_template_rejects_nan_and_infinity(tmp_path):
    from pro.model.preview_settings import load_template_json

    for token in ("NaN", "Infinity", "-Infinity"):
        path = tmp_path / f"bad_{token.strip('-')}.json"
        path.write_text(
            '{"show_daily": true, "multiplier": ' + token + '}',
            encoding="utf-8",
        )
        with pytest.raises(ValueError):
            load_template_json(str(path))


def test_p2_5_read_template_rejects_nan_file(qt_app, tmp_path):
    from pro.bridge.preview import PreviewBridge
    from pro.bridge.preview_services_native import NativePreviewServices

    path = tmp_path / "bad.json"
    path.write_text(
        '{"show_daily": true, "multiplier": NaN}', encoding="utf-8"
    )
    bridge = PreviewBridge(None, services=NativePreviewServices(cfg=Config()))
    with pytest.raises(ValueError):
        bridge._read_template(str(path))
    assert bridge._pending_template is None
    bridge.deleteLater()


# ---------------------------------------------------------------------------
# PRO-P2-6 确认清单边界校验
# ---------------------------------------------------------------------------

def make_export_session(tmp_path):
    from plotting.naming import _sanitize_name, generate_filename

    summaries = [
        {"asset_value": "A1", "month_str": "2024-01", "sheet_name": "S1"},
    ]
    payload = {
        "summaries": summaries,
        "selected_indices": [0],
        "output_dir": str(tmp_path),
        "global_multiplier": 2.0,
    }
    return ExportConfirmSession(payload, generate_filename, _sanitize_name)


def test_p2_6_edit_rejects_negative_capacity_and_huge_multiplier(tmp_path):
    session = make_export_session(tmp_path)

    assert session.edit(0, "multiplier", "1e308") is False
    assert session.edit(0, "multiplier", "-2.5") is False
    assert session.edit(0, "multiplier", "0") is False
    assert 0 not in session.per_group_multiplier
    assert session.row(0).multiplier_text == "2.0000"

    assert session.edit(0, "billing", "-5") is False
    assert session.edit(0, "billing", "1e308") is False
    assert 0 not in session.per_group_billing
    assert session.row(0).billing_text == ""


@pytest.mark.parametrize("text,expected", [("0.01", 0.01), ("10000000", 1e7)])
def test_p2_6_edit_accepts_bounds(tmp_path, text, expected):
    session = make_export_session(tmp_path)
    assert session.edit(0, "multiplier", text) is True
    assert session.per_group_multiplier[0] == expected


def test_p2_6_batch_rejects_out_of_range(tmp_path):
    session = make_export_session(tmp_path)
    session.pick(0)

    assert session.batch_billing("-5") is False
    assert session.batch_billing("1e308") is False
    assert 0 not in session.per_group_billing
    assert session.batch_billing("10000000") is True
    assert session.per_group_billing[0]["value"] == 1e7

    with pytest.raises(ValueError):
        session.batch_multiplier(float("nan"))
    with pytest.raises(ValueError):
        session.batch_multiplier(float("inf"))
    with pytest.raises(ValueError):
        session.batch_multiplier(1e7 + 1)


def test_p2_6_result_only_contains_valid_values(tmp_path):
    session = make_export_session(tmp_path)
    session.edit(0, "multiplier", "4.5")
    session.edit(0, "billing", "250")
    result = session.result(ensure_directory=False)
    assert result["multipliers"][0] == 4.5
    assert result["billings"][0]["value"] == 250.0


# ---------------------------------------------------------------------------
# PRO-P2-7 同资产同月多工作表不互相覆盖
# ---------------------------------------------------------------------------

def test_p2_7_same_month_multiple_sheets_keep_both():
    s1 = Summary("A1", "2024-01", "f1.xlsx", "sheet1")
    s2 = Summary("A1", "2024-01", "f2.xlsx", "sheet2")
    bills = {
        0: {"type": "capacity", "value": 100.0},
        1: {"type": "capacity", "value": 100.0},
    }
    model = make_model(
        [s1, s2], [2, 10], bills=bills,
        multipliers={0: 1.0, 1: 3.0},
    )

    assert len(model.original) == 2
    assert len(model.months) == 2
    assert model.available_days == 12
    assert len(model.monthly_table()["rows"]) == 2
    assert model.months[0] != model.months[1]
    assert "sheet1" in model.months[0] and "sheet2" in model.months[1]
    assert ports.month_number(model.months[0]) == 1
    assert ports.month_number(model.months[1]) == 1

    # 倍率/容量按各自的 summary 索引取，不共用最后一张表。
    assert model.multiplier(model.months[0]) == 1.0
    assert model.multiplier(model.months[1]) == 3.0
    assert model._billing(model.months[0])["value"] == 100.0

    model.set_param("capacity", 1.0)
    assert model.calculate_days() == 12


def test_p2_7_simulation_still_reads_composite_month_keys():
    from pro.model.professional_simulation import SimulationDraft, existing_months

    s1 = Summary("A1", "2024-01", "f1.xlsx", "sheet1")
    s2 = Summary("A1", "2024-01", "f2.xlsx", "sheet2")
    model = make_model(
        [s1, s2], [2, 10],
        bills={0: {"value": 100.0}, 1: {"value": 100.0}},
    )
    assert existing_months(model.original, 2024) == [1]
    draft = SimulationDraft(model.original, {})
    assert draft.years == [2024]


# ---------------------------------------------------------------------------
# PRO-P2-8 全失败文案
# ---------------------------------------------------------------------------

def test_p2_8_completion_text_zero_success_not_success_word():
    from pro.pipeline.generation_report import all_failed_text, completion_text

    text = completion_text("/tmp/out", 0, None)
    assert "成功生成" not in text
    assert "共 0 张" not in text

    all_failed = all_failed_text("/tmp/out", ["boom"])
    assert "未生成任何图表" in all_failed
    assert "boom" in all_failed
    assert "成功" not in all_failed


def test_p2_8_runner_all_failed_keeps_retry_handshake(qt_app, tmp_path):
    from pro.pipeline.runner import Runner

    class Channel:
        def cancel_all(self):
            pass

    runner = Runner(SimpleNamespace(output_dir=str(tmp_path)), Channel())
    states, results = [], []
    runner.stateChanged.connect(states.append)
    runner.finishedRun.connect(results.append)

    runner._after_generate([], ["图表失败: boom"])

    # 仍走完成握手，完成页才能显示失败文案并提供「重试失败项」。
    assert runner.state == "done"
    assert states[-1] == "done"
    assert results[0]["paths"] == []
    assert results[0]["failed"] == ["图表失败: boom"]


def test_p2_8_notify_all_failed_has_no_success_wording(qt_app, tmp_path):
    from pro.bridge.main_window import MainWindowTools

    class Cfg:
        def __init__(self):
            self.values = {}

        def app_set(self, key, default=None):
            return self.values.get(key, default)

        def set_app(self, key, value):
            self.values[key] = value

    tools = MainWindowTools(
        Cfg(), app_name="LoomGrid Pro", version="x",
        validate_schema=lambda c: True,
    )
    statuses, dialogs = [], []
    tools.statusRequested.connect(statuses.append)
    tools.generationDialogRequested.connect(lambda *args: dialogs.append(args))

    tools.notify_generation_finished(
        paths=[], failed=["图表失败: boom"],
        output_dir=str(tmp_path), report_path=None, can_return_preview=False,
    )
    assert statuses and "失败" in statuses[-1]
    assert "成功" not in statuses[-1]
    message = dialogs[0][0]
    assert "成功生成" not in message
    assert "共 0 张" not in message
    assert "boom" in message

    statuses.clear(); dialogs.clear()
    tools.notify_generation_finished(
        paths=[str(tmp_path / "a.png")], failed=[],
        output_dir=str(tmp_path), report_path=None, can_return_preview=False,
    )
    assert "完成" in statuses[-1] and "1 张" in statuses[-1]
    assert "成功生成" in dialogs[0][0]


# ---------------------------------------------------------------------------
# PRO-P2-9 加载失败也进入重试上下文
# ---------------------------------------------------------------------------

def test_p2_9_load_failure_records_failed_indices_and_retry_context(qt_app, tmp_path):
    from pro.pipeline.runner import Runner

    class Channel:
        def cancel_all(self):
            pass

    class P:
        def get_group_data(self, summary):
            return None

        def get_load_error(self, summary):
            return "模拟读取失败"

    runner = Runner(SimpleNamespace(output_dir=str(tmp_path)), Channel())
    runner.summaries = [Summary("A1", "2024-01")]
    runner.data_provider = P()
    runner.selected_indices = [0]

    paths, failed = runner._generate_charts()

    assert paths == [] and failed == []
    assert runner.failed_indices == [0]
    assert runner.retry_context is not None
    assert runner.retry_context["selected_indices"] == [0]
    assert runner.retry_context["summaries"] == runner.summaries
    assert any("模拟读取失败" in item for item in runner.failed_tasks)


def test_p2_9_retry_context_unions_load_and_worker_failures(monkeypatch, qt_app, tmp_path):
    from pro.pipeline import runner as runner_module

    class Channel:
        def cancel_all(self):
            pass

    class P:
        def get_group_data(self, summary):
            return None if summary.asset_value == "A1" else {"load_array": [[1.0]]}

        def get_load_error(self, summary):
            return "加载失败"

    class FakeManager:
        def Queue(self):
            return object()

        def Event(self):
            return threading.Event()

        def shutdown(self):
            pass

    monkeypatch.setattr(multiprocessing, "Manager", lambda: FakeManager())
    monkeypatch.setattr(
        runner_module.workers, "run_plot_tasks",
        lambda *a, **k: ([], ["图表失败: B2"], [(1, "boom")], {}),
    )

    runner = runner_module.Runner(
        SimpleNamespace(output_dir=str(tmp_path)), Channel()
    )
    runner.summaries = [
        Summary("A1", "2024-01"),
        Summary("B2", "2024-02"),
    ]
    runner.data_provider = P()
    runner.selected_indices = [0, 1]

    paths, failed = runner._generate_charts()

    assert paths == [] and failed == ["图表失败: B2"]
    assert runner.failed_indices == [0, 1]
    assert runner.retry_context is not None
    assert runner.retry_context["selected_indices"] == [0, 1]


# ---------------------------------------------------------------------------
# Qt 应用 fixture（offscreen）
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def qt_app():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])

