# -*- coding: utf-8 -*-
"""v0.7 深度审查修复回归：Pro Max 桥接 / 入口 / Runner。

覆盖：
- P1-1 策略编辑器电价库 = analysis.tariff 的 live 副本（importPrice 同源）
- P1-5 主窗工具菜单四入口：open 后 pending action 真执行，不撞 busy
- P1-7 PV 返送 / 负荷模拟弹窗从 model.work_data() 取数（asset|YYYY-MM → YYYY-MM），
       PVFeedbackModel.minute_of 传分钟，action 与 bridge 口径一致
- P1-9 Runner 取消竞态：确认后、Manager 前、run_plot_tasks 前拦截，取消标志传播到 mp 事件
- PM-P2-3 全部加载失败时失败清单不重复
- PM-P2-4 动作失败（如无充放电策略的 ValueError）经桥接 message('error') 透传
- 启动时缺中文字体（plotting.fonts.CJK_FONT_MISSING）一次性 toast 提示
"""
from __future__ import annotations

import os
import threading
import time
import types

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest


@pytest.fixture(scope="module")
def qt_app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _wait_until(app, predicate, *, timeout=8.0, bridge=None):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        if bridge is not None:
            bridge._pool.waitForDone(10)
        time.sleep(0.005)
    app.processEvents()
    return predicate()


def _times96():
    return ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)]


def _group(asset="A001", month="2025-01", load=None, times=None, dates=None):
    from pro_max.professional.model import SourceGroup

    if load is None:
        load = np.tile(np.linspace(100.0, 400.0, 96), (2, 1))
    if times is None:
        times = _times96()
    if dates is None:
        dates = ["%s-01" % month, "%s-02" % month]
    return SourceGroup(
        index=0,
        asset=asset,
        month=month,
        billing={"value": 500},
        multiplier=1.0,
        data={"load_array": load, "time_labels": times, "date_labels": dates},
    )


def _stub_services():
    from pro_max.professional.services import ProfessionalServices

    return ProfessionalServices(
        segment_periods=lambda periods: [],
        segmented_spaces=lambda arr, times, segments, **kwargs: ([], [], [], []),
    )


def _provider(groups, province="浙江", periods=None):
    from pro_max.bridge.professional import ProfessionalInput

    if periods is None:
        periods = {
            "1": [
                {"type": "charge", "start": 0, "end": 8},
                {"type": "discharge", "start": 8, "end": 12},
            ]
        }

    def provider(mode):
        return ProfessionalInput(
            groups=list(groups),
            province=province,
            periods=periods,
            engine="professional",
        )

    return provider


# ----------------------------------------------------------------------
# P1-1 电价双源：策略桥必须拿到 analysis.tariff 的 live 副本
# ----------------------------------------------------------------------


def test_app_strategy_tariff_db_is_live_copy_and_reaches_rules(qt_app):
    from PySide6.QtCore import QObject

    from core.models import PeriodType
    from core.timegrid import _fmt_hour, _valid_periods, parse_flexible_time
    from pro_max import app as promax_app
    from pro_max.analysis import tariff, tariff_data
    from pro_max.bridge.strategy_bridge import install_strategy_bridge

    live = promax_app.strategy_tariff_db()
    assert live is tariff.PROVINCE_TARIFF_DB

    key = "__审查测试省__"
    snapshot = dict(live)
    try:
        tariff._safe_update_tariff_db({key: {"peak": 9.9, "valley": 1.1}})
        # importPrice 写的是 live 库：策略编辑器拿到的必须是同一份数据。
        assert promax_app.strategy_tariff_db()[key]["peak"] == 9.9
        assert key not in tariff_data.PROVINCE_TARIFF_DB
    finally:
        with tariff._tariff_db_lock:
            live.clear()
            live.update(snapshot)

    class _Context:
        def __init__(self):
            self.props = {}

        def setContextProperty(self, name, obj):
            self.props[name] = obj

    class _Engine(QObject):
        def __init__(self):
            super().__init__()
            self.context = _Context()

        def rootContext(self):
            return self.context

    engine = _Engine()
    strategy_bridge = install_strategy_bridge(
        engine,
        object(),
        parse_flexible_time=parse_flexible_time,
        fmt_hour=_fmt_hour,
        valid_periods=_valid_periods,
        period_type=PeriodType,
        tariff_db=promax_app.strategy_tariff_db(),
    )
    assert engine.context.props["strategyApi"] is strategy_bridge
    assert strategy_bridge._service.rules.tariff_db is tariff.PROVINCE_TARIFF_DB


# ----------------------------------------------------------------------
# P1-5 工具菜单四入口：open 后 pending action 执行（不再被 busy 拒绝）
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "tool,action",
    [
        ("diagnosis", "diagnose"),
        ("economics", "settlement"),
        ("optimization", "optimization"),
        ("simulation", "simulation"),
    ],
)
def test_tool_fallback_route_executes_action_after_open(qt_app, tool, action):
    from pro_max.bridge.app import _tool_fallback_route
    from pro_max.bridge.professional import ProfessionalBridge

    services = _stub_services()
    calls = []

    def make_handler(name):
        def handler(model, payload, progress, cancel):
            calls.append((name, dict(payload)))
            return {"title": name, "text": "ok"}

        return handler

    for name in ("diagnose", "settlement", "optimization", "simulation"):
        services.actions[name] = make_handler(name)

    bridge = ProfessionalBridge(services, _provider([_group()]))
    messages = []
    results = []
    bridge.message.connect(lambda kind, text: messages.append((kind, text)))
    bridge.resultReady.connect(lambda dialog: results.append(dialog))

    class _Preview:
        opened_mode = None

        @property
        def professional(self):
            return bridge

        def openProfessional(self, mode, pending_action=None):
            self.opened_mode = mode
            bridge.open(mode, pending_action=pending_action)

    preview = _Preview()
    assert _tool_fallback_route(tool, preview) is True
    assert preview.opened_mode == "A"

    assert _wait_until(
        qt_app,
        lambda: bool(calls) and not bridge.busy,
        bridge=bridge,
    ), messages
    assert calls == [(action, {})]
    assert results and results[-1].get("title") == action
    assert not any("正在计算，请等待当前任务完成" in text for _, text in messages)
    assert not any(kind == "error" for kind, _ in messages)

    bridge.closeWorkspace()
    bridge._pool.waitForDone(3000)
    qt_app.processEvents()


def test_real_preview_opener_accepts_pending_action():
    from pro_max.bridge.app import _opener_accepts_pending_action
    from pro_max.bridge.preview import PreviewBridge

    assert _opener_accepts_pending_action(PreviewBridge.openProfessional) is True


def test_run_action_during_busy_is_queued_and_runs(qt_app):
    from pro_max.bridge.professional import ProfessionalBridge

    services = _stub_services()
    calls = []

    def diagnose(model, payload, progress, cancel):
        calls.append("diagnose")
        return {"title": "diagnose", "text": "ok"}

    services.actions["diagnose"] = diagnose

    bridge = ProfessionalBridge(services, _provider([_group()]))
    messages = []
    bridge.message.connect(lambda kind, text: messages.append((kind, text)))

    bridge.open("A")
    assert bridge.busy
    bridge.runAction("diagnose", {})
    assert bridge._pending_actions == [("diagnose", {})]

    assert _wait_until(qt_app, lambda: calls and not bridge.busy, bridge=bridge)
    assert calls == ["diagnose"]
    assert not any("正在计算，请等待当前任务完成" in text for _, text in messages)

    bridge.closeWorkspace()
    bridge._pool.waitForDone(3000)
    qt_app.processEvents()


def test_action_failure_surfaces_error_and_keeps_queue_working(qt_app):
    """PM-P2-4：适配器无策略 ValueError → 桥接 message('error') 原样透传。"""
    from pro_max.bridge.professional import ProfessionalBridge

    services = _stub_services()
    text = "未配置充放电策略：A001|2025-01（请先在策略编辑中设置对应月份的充电/放电时段）"
    later = []

    def dispatch_fail(model, payload, progress, cancel):
        raise ValueError(text)

    def diagnose(model, payload, progress, cancel):
        later.append("diagnose")
        return {"title": "diagnose", "text": "ok"}

    services.actions["dispatch"] = dispatch_fail
    services.actions["diagnose"] = diagnose

    bridge = ProfessionalBridge(services, _provider([_group()]))
    messages = []
    results = []
    bridge.message.connect(lambda kind, message: messages.append((kind, message)))
    bridge.resultReady.connect(lambda dialog: results.append(dialog))

    bridge.open("A", pending_action={"name": "dispatch", "payload": {}})
    assert _wait_until(
        qt_app,
        lambda: any(kind == "error" for kind, _ in messages) and not bridge.busy,
        bridge=bridge,
    )
    assert messages[-1] == ("error", text)
    assert bridge.status == "计算失败"
    assert results == []
    assert bridge._pending_actions == []

    bridge.runAction("diagnose", {})
    assert _wait_until(qt_app, lambda: later and not bridge.busy, bridge=bridge)
    assert later == ["diagnose"]

    bridge.closeWorkspace()
    bridge._pool.waitForDone(3000)
    qt_app.processEvents()


def test_production_dispatch_without_strategy_reports_bridge_error(qt_app):
    """PM-P2-4 端到端：生产装配的 dispatch 无策略 ValueError → message('error')。"""
    from pro_max.bridge.professional import ProfessionalBridge, ProfessionalInput
    from pro_max.professional.wiring import build_professional_services

    bridge = ProfessionalBridge(
        build_professional_services(),
        lambda mode: ProfessionalInput(
            groups=[_group()], province="浙江", periods={}, engine="professional"
        ),
    )
    messages = []
    results = []
    bridge.message.connect(lambda kind, text: messages.append((kind, text)))
    bridge.resultReady.connect(lambda dialog: results.append(dialog))

    bridge.open("A", pending_action={"name": "dispatch", "payload": {}})
    assert _wait_until(
        qt_app,
        lambda: any(kind == "error" for kind, _ in messages) and not bridge.busy,
        bridge=bridge,
    )
    assert messages[-1][0] == "error"
    assert "未配置充放电策略" in messages[-1][1]
    assert results == []
    assert bridge.status == "计算失败"

    bridge.closeWorkspace()
    bridge._pool.waitForDone(3000)
    qt_app.processEvents()


# ----------------------------------------------------------------------
# P1-7 弹窗数据：model.work_data() 归一 + minute_of 传分钟 + action 一致
# ----------------------------------------------------------------------


def test_feedback_dialog_uses_model_work_data_minutes_and_matches_action(qt_app):
    from pro_max.bridge.professional import ProfessionalBridge
    from pro_max.model.dialog_models import PVFeedbackModel
    from pro_max.professional.actions import run_action
    from pro_max.professional.actions_extended import bind_pv_feedback
    from pro_max.professional.model import ProfessionalModel

    services = _stub_services()
    bind_pv_feedback(services)

    load = np.array([[-1.0, -1.0, -1.0, -1.0]])
    times = ["00:00", "00:15", "00:30", "00:45"]
    group = _group(
        asset="A-1",
        month="2025-01",
        load=load,
        times=times,
        dates=["2025-01-01"],
    )
    model = ProfessionalModel("A", services)
    model.load([group], province="浙江", periods={"1": []})
    model.recalculate()

    bridge = ProfessionalBridge(services, _provider([group]))
    bridge._model = model

    feedback = bridge._make_feedback_dialog()
    assert isinstance(feedback, PVFeedbackModel)
    assert feedback.months == ["2025-01"]
    sheet = feedback.refresh("2025-01")
    # 4 个 15 分钟点 = 1 小时；返送 -1 kW × 1 h = 1.000 kWh（旧 bridge 路径是 0.017）
    assert sheet["rows"] == [
        {"date": "2025-01-01", "energy": "1.000", "power": "1.000"}
    ]

    action = run_action(
        model, "pvFeedback", {}, lambda a, b: None, threading.Event()
    )
    assert action["table"]["rows"] == [["2025-01-01", "1.000", "1.000"]]
    assert sheet["rows"][0]["energy"] == action["table"]["rows"][0][1]

    # auxiliary 工厂接线：openFeedback → feedbackSheet 用的就是同一份模型数据
    bridge.auxiliary.openFeedback()
    assert bridge.auxiliary.activeDialog == "feedback"
    wired = bridge.auxiliary.feedbackSheet("2025-01")
    assert wired["rows"] == sheet["rows"]
    assert wired["summary"] == sheet["summary"]
    bridge.auxiliary.acceptFeedback()


def test_feedback_dialog_merges_assets_sharing_one_month(qt_app):
    from pro_max.bridge.professional import ProfessionalBridge
    from pro_max.professional.model import ProfessionalModel

    services = _stub_services()
    load = np.array([[-1.0, -1.0, -1.0, -1.0]])
    times = ["00:00", "00:15", "00:30", "00:45"]
    groups = [
        _group(asset="A1", month="2025-01", load=load, times=times, dates=["2025-01-01"]),
        _group(asset="A2", month="2025-01", load=load, times=times, dates=["2025-01-02"]),
    ]
    groups[1].index = 1
    model = ProfessionalModel("A", services)
    model.load(groups, province="浙江", periods={"1": []})
    model.recalculate()

    bridge = ProfessionalBridge(services, _provider(groups))
    bridge._model = model
    feedback = bridge._make_feedback_dialog()
    assert feedback.months == ["2025-01"]
    sheet = feedback.refresh("2025-01")
    assert [row["date"] for row in sheet["rows"]] == ["2025-01-01", "2025-01-02"]
    assert "2.000 kWh" in sheet["summary"]


def test_simulation_dialog_maps_asset_prefixed_months_and_years(qt_app):
    from pro_max.bridge.professional import ProfessionalBridge
    from pro_max.model.dialog_models import ALL_YEARS
    from pro_max.professional.model import ProfessionalModel

    services = _stub_services()
    load = np.ones((1, 4))
    times = ["00:00", "06:00", "12:00", "18:00"]
    groups = [
        _group(asset="A-1", month="2025-01", load=load, times=times, dates=["2025-01-01"]),
        _group(asset="B|2", month="2025-02", load=load, times=times, dates=["2025-02-01"]),
    ]
    groups[1].index = 1
    model = ProfessionalModel("A", services)
    model.load(groups, province="浙江", periods={"1": [], "2": []})
    model.recalculate()

    bridge = ProfessionalBridge(services, _provider(groups))
    bridge._model = model
    session = bridge._make_simulation_dialog()
    assert session is not None
    assert session.use_simulation is False

    snapshot = session.model.initial_snapshot()
    assert "2025" in snapshot["years"]
    assert ALL_YEARS in snapshot["years"]
    assert snapshot["grid"]["warning"] == ""
    assert len(snapshot["grid"]["rows"]) == 12
    assert list(session.model.monthly_data) == ["2025-01", "2025-02"]

    grid = session.model.change_year("2025")
    assert [row["month"] for row in grid["rows"] if row["existing"]] == [1, 2]
    assert grid["sources"] == ["01月", "02月"]

    bridge.auxiliary.openSimulation()
    assert bridge.auxiliary.activeDialog == "simulation"
    bridge.auxiliary.closeActive()


def test_pv_month_match_model_handles_dash_asset_and_slash_month():
    from pro_max.model.dialog_models import PVMonthMatchModel

    model = PVMonthMatchModel(["A-1|2025-01"], ["2025/01"])
    assert model.confirm([True]) == {"A-1|2025-01": "2025/01"}


def test_import_pv_match_surfaces_error_instead_of_silent_pass(qt_app, tmp_path):
    from PySide6.QtCore import QUrl

    from pro_max.bridge.professional import ProfessionalBridge

    bridge = ProfessionalBridge(_stub_services(), _provider([_group()]))
    messages = []
    bridge.message.connect(lambda kind, text: messages.append((kind, text)))
    missing = tmp_path / "missing.csv"
    bridge.importPvMatch(QUrl.fromLocalFile(str(missing)))
    assert messages and messages[-1][0] == "error"
    assert messages[-1][1]


def test_import_pv_match_normalizes_pv_months_and_keeps_work_keys(qt_app, tmp_path):
    from PySide6.QtCore import QUrl

    import pandas as pd

    from pro_max.bridge.professional import ProfessionalBridge
    from pro_max.professional.model import ProfessionalModel

    services = _stub_services()
    load = np.ones((1, 4))
    times = ["00:00", "06:00", "12:00", "18:00"]
    group = _group(
        asset="A-1", month="2025-01", load=load, times=times, dates=["2025-01-01"]
    )
    model = ProfessionalModel("A", services)
    model.load([group], province="浙江", periods={"1": []})

    csv_path = tmp_path / "pv.csv"
    pd.DataFrame({"日期": ["2025/01/01"], "t0": [1.0], "t1": [2.0]}).to_csv(
        csv_path, index=False
    )

    bridge = ProfessionalBridge(services, _provider([group]))
    bridge._model = model
    opened = []
    bridge.auxiliary.opened.connect(lambda kind, snap: opened.append((kind, snap)))
    bridge.importPvMatch(QUrl.fromLocalFile(str(csv_path)))

    assert bridge.auxiliary.activeDialog == "match"
    assert opened and opened[-1][0] == "match"
    snapshot = opened[-1][1]
    assert snapshot["pvMonths"] == ["2025-01"]
    assert snapshot["rows"][0]["loadMonth"] == "A-1|2025-01"
    assert snapshot["rows"][0]["matched"] == "2025-01"
    bridge.auxiliary.cancel("match")


# ----------------------------------------------------------------------
# P1-9 / PM-P2-3 Runner 取消竞态与失败清单去重
# ----------------------------------------------------------------------


def _runner(tmp_path, summaries, provider, indices):
    import pro_max.pipeline.runner as runner_mod
    from lgui.requests import ReplyChannel

    spec = types.SimpleNamespace(output_dir=str(tmp_path))
    runner = runner_mod.Runner(spec, ReplyChannel())
    runner.summaries = list(summaries)
    runner.data_provider = provider
    runner.selected_indices = list(indices)
    return runner


class _GoodProvider:
    def get_group_data(self, summary):
        return {
            "load_array": np.ones((2, 4)),
            "date_labels": ["d1", "d2"],
            "time_labels": ["t0", "t1", "t2", "t3"],
        }

    def get_load_error(self, summary):
        return ""


class _FailProvider:
    def get_group_data(self, summary):
        return None

    def get_load_error(self, summary):
        return "模拟读取失败"


def _summary(asset="A1", month="2026-01"):
    return types.SimpleNamespace(asset_value=asset, month_str=month)


def test_generate_charts_does_not_start_worker_when_already_cancelled(
    qt_app, tmp_path, monkeypatch
):
    import pro_max.pipeline.runner as runner_mod

    called = []
    monkeypatch.setattr(
        runner_mod.workers,
        "run_plot_tasks",
        lambda *a, **k: called.append(1) or ([], [], [], {}),
    )
    runner = _runner(tmp_path, [_summary()], _GoodProvider(), [0])
    runner.cancel()  # 模拟确认后、生成前已点取消
    assert runner._generate_charts() == ([], [])
    assert called == []
    assert runner.failed_tasks == []


def test_generate_charts_propagates_cancel_to_new_mp_event_and_skips_worker(
    qt_app, tmp_path, monkeypatch
):
    import multiprocessing as mp

    import pro_max.pipeline.runner as runner_mod

    called = []
    monkeypatch.setattr(
        runner_mod.workers,
        "run_plot_tasks",
        lambda *a, **k: called.append(1) or ([], [], [], {}),
    )
    runner = _runner(tmp_path, [_summary()], _GoodProvider(), [0])

    class _Event:
        def __init__(self):
            self.flag = False

        def set(self):
            self.flag = True

        def is_set(self):
            return self.flag

    class _Manager:
        def __init__(self):
            self.events = []
            self.shutdown_called = False

        def Queue(self):
            return object()

        def Event(self):
            event = _Event()
            self.events.append(event)
            # 模拟 Manager/Event 创建期间用户取消：此时 _mp_cancel 还没挂上
            runner.cancel()
            return event

        def shutdown(self):
            self.shutdown_called = True

    manager = _Manager()
    monkeypatch.setattr(mp, "Manager", lambda: manager)

    assert runner._generate_charts() == ([], [])
    assert called == []
    assert manager.events and manager.events[0].is_set() is True
    assert manager.shutdown_called is True
    assert runner._mp_cancel is None


def test_runner_run_stops_after_confirm_when_cancelled(qt_app, tmp_path, monkeypatch):
    import pro_max.pipeline.runner as runner_mod
    from pro_max.contracts import KIND_EXPORT_CONFIRM

    summary = types.SimpleNamespace(
        file_path="x.csv",
        sheet_name="S1",
        asset_value="A1",
        month_str="2025-01",
        date_count=2,
        time_points=4,
        min_val=0.0,
        max_val=1.0,
    )
    spec = types.SimpleNamespace(
        files=[],
        mappings={"x.csv": {"sheets": {}}},
        use_mapping_dialog=False,
        output_dir=str(tmp_path),
        header_row=0,
        delimiter=None,
        csv_encoding="utf-8",
    )
    runner = runner_mod.Runner(spec, None)
    monkeypatch.setattr(
        runner_mod.stages, "scan_all", lambda *a, **k: ([summary], [])
    )
    monkeypatch.setattr(
        runner_mod,
        "DataProvider",
        lambda *a, **k: types.SimpleNamespace(inject_raw_file=lambda *x: None),
    )

    answers = iter([
        {"selected_indices": [0], "output_dir": str(tmp_path)},
        {"indices": [0]},
    ])

    class _Channel:
        def ask(self, kind, payload=None, timeout=600.0):
            if kind == KIND_EXPORT_CONFIRM:
                runner.cancel()  # 确认返回后、生成前点取消
            return next(answers)

        def cancel_all(self):
            pass

    runner.channel = _Channel()
    generated = []

    def _generate():
        generated.append(1)
        return [], []

    monkeypatch.setattr(runner, "_generate_charts", _generate)
    runner._run()
    assert runner.state == "cancelled"
    assert generated == []


def test_generate_charts_empty_tasks_reports_each_failure_once(
    qt_app, tmp_path, monkeypatch
):
    import pro_max.pipeline.runner as runner_mod

    called = []
    monkeypatch.setattr(
        runner_mod.workers,
        "run_plot_tasks",
        lambda *a, **k: called.append(1) or ([], [], [], {}),
    )
    runner = _runner(tmp_path, [_summary()], _FailProvider(), [0])

    paths, failed = runner._generate_charts()
    assert paths == []
    assert failed == ["A1 - 2026-01 (模拟读取失败)"]
    # 契约：_generate_charts 不改 failed_tasks，调用方 _run 只 extend 一次
    assert runner.failed_tasks == []
    runner.failed_tasks.extend(failed)
    assert runner.failed_tasks == ["A1 - 2026-01 (模拟读取失败)"]
    assert called == []


def test_generate_charts_mixed_success_and_missing_failure_lists_once(
    qt_app, tmp_path, monkeypatch
):
    import pro_max.pipeline.runner as runner_mod

    class _MixedProvider:
        def get_group_data(self, summary):
            if summary.asset_value == "A0":
                return None
            return _GoodProvider().get_group_data(summary)

        def get_load_error(self, summary):
            return "无数据"

    monkeypatch.setattr(
        runner_mod.workers,
        "run_plot_tasks",
        lambda *a, **k: (["p.png"], ["图表失败: boom"], [], {1: "p.png"}),
    )
    runner = _runner(
        tmp_path,
        [_summary("A0"), _summary("A1")],
        _MixedProvider(),
        [0, 1],
    )
    paths, failed = runner._generate_charts()
    assert paths == ["p.png"]
    assert failed == ["A0 - 2026-01 (无数据)", "图表失败: boom"]
    runner.failed_tasks.extend(failed)
    assert runner.failed_tasks == ["A0 - 2026-01 (无数据)", "图表失败: boom"]
    assert runner.paths_by_index == {1: "p.png"}


# ----------------------------------------------------------------------
# 启动时缺中文字体一次性提示
# ----------------------------------------------------------------------


def test_cjk_font_missing_probe_and_startup_toast_once(qt_app, tmp_path, monkeypatch):
    from plotting import fonts
    from pro_max import app_services
    from pro_max.bridge.app import AppBridge

    probe_calls = []

    def fake_find():
        fonts.CJK_FONT_MISSING = True
        probe_calls.append(1)
        return "DejaVu Sans"

    monkeypatch.setattr(fonts, "CJK_FONT_MISSING", False)
    monkeypatch.setattr(fonts, "_find_cjk_font", fake_find)
    assert app_services.cjk_font_missing() is True
    assert probe_calls == [1]

    bridge = AppBridge(config_path=str(tmp_path / "workbench.json"))
    bridge._cfg["show_welcome"] = False
    toasts = []
    bridge.toast.connect(lambda text, kind: toasts.append((text, kind)))
    bridge.startup()
    bridge.startup()  # 第二次调用不得重复提示
    assert len(toasts) == 1
    assert toasts[0][1] == "warning"
    assert "中文字体" in toasts[0][0]

    monkeypatch.setattr(fonts, "CJK_FONT_MISSING", False)
    monkeypatch.setattr(fonts, "_find_cjk_font", lambda: "Microsoft YaHei")
    healthy = AppBridge(config_path=str(tmp_path / "workbench2.json"))
    healthy._cfg["show_welcome"] = False
    ok_toasts = []
    healthy.toast.connect(lambda text, kind: ok_toasts.append((text, kind)))
    healthy.startup()
    assert ok_toasts == []


def test_font_notice_qml_has_toast_entry():
    from pathlib import Path

    qml = (
        Path(__file__).resolve().parents[1] / "pro_max" / "qml" / "Main.qml"
    ).read_text(encoding="utf-8")
    assert "function onToast(text, kind)" in qml
    assert "app.startup()" in qml

