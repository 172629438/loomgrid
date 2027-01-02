# -*- coding: utf-8 -*-
"""pro_max/app_services —— preview_services 装配（capabilities 来源）。"""
from __future__ import annotations

import unittest

import numpy as np


class AppServicesTests(unittest.TestCase):
    def test_registered_and_unregistered(self):
        from pro_max.app_services import build_app_services

        s = build_app_services()
        for name in (
            "preview_parse_title", "preview_day_type", "preview_parse_date",
            "preview_holiday_available", "preview_clean_mad", "preview_demand",
            "preview_resample", "preview_provinces", "price_periods",
            "preview_commit_overrides", "preview_render_full", "preview_vector",
        ):
            self.assertTrue(callable(s.get(name)), name)
        # 没有实现的不注册 → capabilities 保持 False
        # （preview_professional 由 PreviewBridge.__init__ 绑定，不在这里）
        for name in (
            "preview_professional", "preview_strategy_manager",
            "preview_fusion", "preview_desensitize",
        ):
            self.assertIsNone(s.get(name), name)

    def test_full_render_is_ultra_adapter(self):
        """C1 fullRender：process_render + 3 个可调用 → ultra_render_adapter 合成。"""
        from pro_max.app_services import build_app_services

        s = build_app_services()
        render = s.get("preview_render_full")
        self.assertTrue(callable(render))
        # 适配器的闭包名（ultra_render_adapter 返回的 render）
        self.assertEqual(getattr(render, "__name__", ""), "render")

    def test_price_periods_shape(self):
        from pro_max.app_services import _price_periods
        from services.tou import list_provinces

        periods = _price_periods(list_provinces()[0])
        self.assertEqual(len(periods), 12)
        self.assertTrue(any(periods.values()))

    def test_demand_adapter(self):
        from pro_max.app_services import _demand

        arr = np.tile(np.full(96, 100.0), (3, 1))
        labels = ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)]
        value, extra = _demand(arr, labels)
        self.assertAlmostEqual(value, 100.0, places=6)
        self.assertIsNone(extra)

    def test_resample_adapter(self):
        from pro_max.app_services import _resample

        arr = np.zeros((2, 96))
        arr[0, :] = 10.0
        labels = ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)]
        new_arr, new_labels = _resample(arr, labels, 60)
        self.assertEqual(np.asarray(new_arr).shape, (2, 24))
        self.assertEqual(len(new_labels), 24)

    def test_commit_overrides_validation(self):
        from pro_max.app_services import _commit_overrides

        class _Runner:
            summaries = [object(), object(), object()]

            def __init__(self):
                self.data_overrides = {}

        runner = _Runner()
        good = {
            1: {
                "load_array": [[1.0, 2.0], [3.0, 4.0]],
                "time_labels": ["00:00", "12:00"],
                "date_labels": ["2025-01-01", "2025-01-02"],
            }
        }
        self.assertTrue(_commit_overrides(runner, good))
        self.assertEqual(set(runner.data_overrides), {1})

        with self.assertRaises(ValueError):
            _commit_overrides(runner, {9: good[1]})
        with self.assertRaises(ValueError):
            _commit_overrides(runner, {1: {"load_array": [[1.0]], "time_labels": ["00:00"],
                                           "date_labels": ["2025-01-01", "2025-01-02"]}})


class ExtensionsFallbackTests(unittest.TestCase):
    def test_run_extensions_without_bindings_via_default_api(self):
        from unittest.mock import patch

        from pro_max.analysis import _shared, extensions as ext

        arr = np.tile(np.linspace(100, 500, 96), (30, 1))
        raw = {
            "load_array": arr,
            "time_labels": ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)],
            "periods": [],
            "recommendation": {"capacity_kwh": 1000, "power_kw": 500},
            "tariff_info": {},
        }
        with patch.dict(_shared._BINDINGS, {}, clear=True):
            res = ext._run_extensions(raw, {}, config=ext.DEFAULT_EXT_CONFIG)
        self.assertIn("rainflow", res)
        self.assertIn("k6", res["rainflow"])

    def test_enable_default_extensions(self):
        from unittest.mock import patch

        from pro_max.analysis import _shared, extensions as ext

        with patch.dict(_shared._BINDINGS, {}, clear=True):
            ext.enable_default_extensions()
            self.assertIn("EXT_CONFIG", _shared._BINDINGS)
            self.assertEqual(_shared._BINDINGS["EXT_CONFIG"], ext.DEFAULT_EXT_CONFIG)


class AnalysisLayerWiringTests(unittest.TestCase):
    """analysis 层迁移补全：UltraAPI 能找到搬进 pro_max.analysis 的符号 + diagnose 能跑。"""

    NAMES = (
        "_compute_data_health_score", "_classify_consumer_type",
        "_analyze_demand_characteristics", "_decompose_load_trend",
        "_extreme_day_analysis", "check_tariff_db_freshness", "tariff_to_strategy",
        "_recommend_display_params", "estimate_dr_revenue", "_infer_dt_minutes",
        "_get_operating_days", "CAP_MAX_POWER_KW", "ECON_VAT_RATE",
        "XFMR_POWER_FACTOR", "PROVINCE_TARIFF_DB", "DQ_HEALTH_ABORT_THRESHOLD",
    )

    def test_default_api_resolves_moved_symbols(self):
        from pro_max.analysis._source import DEFAULT_API

        for name in self.NAMES:
            self.assertIsNotNone(DEFAULT_API.get(name), name)

    def test_diagnose_with_default_api(self):
        from pro_max.analysis.engineer import EnergyStorageEngineer

        arr = np.tile(np.linspace(100, 500, 96), (30, 1))
        labels = ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)]
        dates = ["2026-07-%02d" % (i + 1) for i in range(30)]
        r = EnergyStorageEngineer.diagnose(
            load_array=arr, time_labels=labels, date_labels=dates, province="浙江",
        )
        self.assertIsNone(r.get("error"))
        self.assertIn("recommendation", r)

    def test_diagnose_with_extensions_config_has_k6(self):
        from pro_max.analysis.engineer import EnergyStorageEngineer
        from pro_max.analysis.extensions import DEFAULT_EXT_CONFIG

        arr = np.tile(np.linspace(100, 500, 96), (30, 1))
        labels = ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)]
        dates = ["2026-07-%02d" % (i + 1) for i in range(30)]
        r = EnergyStorageEngineer.diagnose(
            load_array=arr, time_labels=labels, date_labels=dates, province="浙江",
            extensions_config=DEFAULT_EXT_CONFIG,
        )
        self.assertIn("rainflow", r.get("extensions") or {})
        self.assertIn("k6", r["extensions"]["rainflow"])




# ── 2026-12-31 全仓打磨补测：pro_max/bridge/analysis_bridge.py（覆盖快照 0%）+ professional_link 小函数 ──
"""全仓打磨补测：pro_max/bridge/analysis_bridge.py（覆盖快照里 0% 的桥）与 professional_link 小函数。"""

from dataclasses import dataclass

import pytest





@dataclass
class _Point:
    x: int
    y: list


class _WithDict:
    def to_dict(self):
        return {"a": 1}


















def _chk_professional_link_plot_options_dict():
    from pro_max.bridge.professional_link import _plot_options_dict

    assert _plot_options_dict(None) == {}
    src = {"enable_fit_overlay": True}
    out = _plot_options_dict(src)
    out["x"] = 1
    assert "x" not in src                         # deepcopy，不污染原字典
    assert _plot_options_dict(_WithDict()) == {"a": 1}
    assert _plot_options_dict(_Point(1, [2])) == {"x": 1, "y": [2]}

    class _Opts:
        enable_fit_overlay = True
        fit_algorithm = "kmeans"
        unrelated = 42

    got = _plot_options_dict(_Opts())
    assert got == {"enable_fit_overlay": True, "fit_algorithm": "kmeans"}
    assert "unrelated" not in got


def _chk_professional_link_indices_check():
    from pro_max.bridge.professional_link import ProfessionalLink

    link = ProfessionalLink.__new__(ProfessionalLink)

    class _Ctx:
        summaries = ["a", "b"]
        indices = None

    assert link._indices(_Ctx()) == [0, 1]
    ctx = _Ctx()
    ctx.indices = [5, 7]
    assert link._indices(ctx) == [5, 7]
    ctx.indices = [1]
    with pytest.raises(ValueError):
        link._indices(ctx)

def test_bridge_coverage_bundle():
    """一条测试跑完 7 个补测（分开写会多 7 条测试项，触发离屏 Qt 的已知不稳定，见 conftest）。"""
    _chk_professional_link_plot_options_dict()
    _chk_professional_link_indices_check()
    _r2_bundle_subprocess()


# ── 2026-12-31 全仓打磨第二轮补测：headless / preview_services / render_worker ──

import sys
import types
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]


# ────────────────────── services.pipeline.headless ──────────────────────

class _Summary:
    def __init__(self, asset="A1", month="2026-07"):
        self.asset_value = asset
        self.month_str = month


class _FakeProvider:
    def __init__(self, enc="auto", long_parser=None):
        self.enc = enc
        self.long_parser = long_parser
        self.injected = []
        self.data = {}
        self.errors = {}

    def inject_raw_file(self, fp, sheet, df):
        self.injected.append((fp, sheet))

    def get_group_data(self, summary):
        return self.data.get(summary.asset_value)

    def get_load_error(self, summary):
        return self.errors.get(summary.asset_value)


class _FakeStages:
    def __init__(self):
        self.built = 0
        self.settings_calls = 0
        self.settings = {}

    def build_mappings(self, files, header_row, delimiter):
        self.built += 1
        return [("a.xlsx", "Sheet1"), ("b.xlsx", "Sheet1")], ["提示1"]

    def scan_all(self, mappings, shared_cache=None, workers=1, log=None):
        shared_cache[("a.xlsx", "Sheet1")] = {"col": [1, 2]}
        return [_Summary("A1", "2026-07"), _Summary("A2", "2026-08")], []

    def default_preview_settings(self, summaries, output_dir):
        self.settings_calls += 1
        s = {"selected_indices": list(range(len(summaries)))}
        s.update(self.settings)
        return s


class _FakeWorkers:
    def __init__(self):
        self.calls = []

    def run_plot_tasks(self, worker_args, **kw):
        self.calls.append((worker_args, kw))
        paths = [f"out/chart_{i}.png" for i in range(len(worker_args))]
        idx = kw["indices"]
        return paths, [], [], {i: p for i, p in zip(idx, paths)}


def _headless_env(monkeypatch, tmp_path, **settings):
    from services.pipeline import headless as H

    created = []

    def _make_provider(*a, **k):
        p = _FakeProvider(*a, **k)
        created.append(p)
        return p

    monkeypatch.setattr(H, "DataProvider", _make_provider)
    report_calls = []

    def _report(paths, failed, summaries, output_dir, filename_template, produced=None):
        report_calls.append((paths, failed, output_dir, filename_template, produced))
        return "REPORT"

    monkeypatch.setattr(H, "generate_report", _report)
    stages = _FakeStages()
    stages.settings = dict(settings)
    workers = _FakeWorkers()
    spec = SimpleNamespace(mappings=None, files=["a.xlsx", "b.xlsx"], header_row=None,
                           delimiter=None, csv_encoding="utf-8", output_dir=str(tmp_path))
    return H, stages, workers, spec, created, report_calls


def _r2_headless_full_flow_and_worker_args(monkeypatch, tmp_path):
    H, stages, workers, spec, created, report_calls = _headless_env(monkeypatch, tmp_path)
    logs = []
    providers = []

    def _make(*a, **k):
        p = _FakeProvider(*a, **k)
        p.data["A1"] = {"load_array": [[1, 2]], "time_labels": ["t"], "date_labels": ["d"]}
        p.data["A2"] = {"load_array": [[3, 4]]}
        providers.append(p)
        return p

    monkeypatch.setattr(H, "DataProvider", _make)
    out = H.run_headless(spec, log=logs.append, stages=stages, workers=workers, long_parser="LP")
    assert out["paths"] == ["out/chart_0.png", "out/chart_1.png"]
    assert out["failed"] == [] and out["report"] == "REPORT"
    assert out["mappings"] == [("a.xlsx", "Sheet1"), ("b.xlsx", "Sheet1")]
    assert "提示1" in logs and stages.built == 1 and stages.settings_calls == 1
    assert providers[0].long_parser == "LP" and providers[0].injected == [("a.xlsx", "Sheet1")]
    args, kw = workers.calls[0]
    assert len(args) == 2 and kw["indices"] == [0, 1] and kw["actual_workers"] == 1
    opts = args[0][5]
    assert opts.highlight_mode != "none" or opts.show_daily is True  # PlotOptions 由 settings 构造
    assert args[0][6] is None and args[0][8] == 1.0
    assert report_calls and report_calls[0][2] == str(tmp_path)


def _r2_headless_missing_data_goes_to_failed_and_highlight_flag(monkeypatch, tmp_path):
    H, stages, workers, spec, created, report_calls = _headless_env(monkeypatch, tmp_path)
    stages.settings = {"selected_indices": [0, 1], "highlight_flags": {0: False}, "per_group_multiplier": {0: 1.5}}
    providers = []

    def _make(*a, **k):
        p = _FakeProvider(*a, **k)
        p.data["A1"] = {"load_array": [[1, 2]]}
        p.errors["A2"] = "读取失败"
        providers.append(p)
        return p

    monkeypatch.setattr(H, "DataProvider", _make)
    out = H.run_headless(spec, stages=stages, workers=workers)
    assert len(out["failed"]) == 1 and "A2" in out["failed"][0] and "读取失败" in out["failed"][0]
    args, kw = workers.calls[0]
    assert kw["indices"] == [0] and len(args) == 1
    assert args[0][5].highlight_mode == "none" and args[0][8] == 1.5


def _r2_headless_given_mappings_and_settings_and_report_failure(monkeypatch, tmp_path):
    H, stages, workers, spec, created, report_calls = _headless_env(monkeypatch, tmp_path)
    spec.mappings = [("a.xlsx", "Sheet1")]
    logs = []

    def _boom(*a, **k):
        raise RuntimeError("磁盘满")

    monkeypatch.setattr(H, "generate_report", _boom)
    providers = []

    def _make(*a, **k):
        p = _FakeProvider(*a, **k)
        p.data["A1"] = {"load_array": [[1, 2]]}
        providers.append(p)
        return p

    monkeypatch.setattr(H, "DataProvider", _make)
    settings = {"selected_indices": [0], "output_dir": str(tmp_path / "o"), "title_template": "T",
                "filename_template": "F", "classify_by_asset": True}
    out = H.run_headless(spec, settings=settings, log=logs.append, stages=stages, workers=workers)
    assert stages.built == 0 and stages.settings_calls == 0
    assert out["report"] is None and any("报告生成失败" in s for s in logs)
    args, kw = workers.calls[0]
    assert args[0][2] == "F" and args[0][3] == str(tmp_path / "o") and args[0][4] is True
    assert (tmp_path / "o").is_dir()


def _r2_headless_make_report_false_and_no_work(monkeypatch, tmp_path):
    H, stages, workers, spec, created, report_calls = _headless_env(monkeypatch, tmp_path)
    providers = []

    def _make(*a, **k):
        p = _FakeProvider(*a, **k)
        providers.append(p)
        return p

    monkeypatch.setattr(H, "DataProvider", _make)
    out = H.run_headless(spec, make_report=False, stages=stages, workers=workers)
    assert out["paths"] == [] and out["report"] is None
    assert len(out["failed"]) == 2 and workers.calls == []


# ────────────────────── pro.bridge.preview_services ──────────────────────

class _FakeApi:
    DEFAULT_WEEKDAY_COLOR = "#111111"
    DEFAULT_WEEKEND_COLOR = "#222222"
    PREVIEW_CACHE_MAXSIZE = 77

    def _is_holiday_available(self):
        return 0

    def _parse_month_num(self, m):
        return int(m)

    def parse_title_template(self, t, ctx):
        return t.format(**ctx)

    def _parse_date_flexible(self, v):
        return ("date", v)

    def _get_day_type(self, v, enable_holiday=None):
        return (v, enable_holiday)


def _r2_preview_services_defaults_and_passthroughs():
    from pro.bridge.preview_services import PreviewServices
    from pro.model.preview_settings import DISPLAY_DEFAULTS

    svc = PreviewServices(_FakeApi(), "cfg")
    d = svc.defaults
    assert d["weekday_color"] == "#111111" and d["weekend_color"] == "#222222"
    assert d["holiday_color"] == DISPLAY_DEFAULTS["holiday_color"]  # API 没给的常量回落默认
    assert svc.cache_size == 77
    assert svc.holiday_available() is False
    assert svc.parse_month("7") == 7
    assert svc.parse_title("t-{m}", {"m": 3}) == "t-3"
    assert svc.parse_date("x") == ("date", "x")
    assert svc.day_type("v", enable_holiday=True) == ("v", True)
    assert PreviewServices(object(), None).cache_size == 100


def _r2_preview_services_dialogs_with_fake_qt_dialogs(monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialog

    from pro.bridge.preview_services import PreviewServices

    class _Dlg:
        def __init__(self, accepted, result=None):
            self._accepted = accepted
            self.result = result
            self.selected_mode = "B"

        def exec(self):
            return QDialog.Accepted if self._accepted else QDialog.Rejected

    class _Api(_FakeApi):
        def ChargeDischargeManagerDialog(self, *a, **k):
            return _Dlg(True, result={"ok": 1})

        def ProfessionalModeDialog(self, *a, **k):
            return _Dlg(True)

    svc = PreviewServices(_Api(), "cfg")
    assert svc.manage_strategies() == (True, {"ok": 1})
    assert svc.choose_professional(None, [], "福建", 0) == "B"

    class _ApiNo(_FakeApi):
        def ChargeDischargeManagerDialog(self, *a, **k):
            return _Dlg(False)

        def ProfessionalModeDialog(self, *a, **k):
            return _Dlg(False)

    svc2 = PreviewServices(_ApiNo(), "cfg")
    assert svc2.manage_strategies() == (False, None)
    assert svc2.choose_professional(None, [], "福建", 0) is None

    captured = {}

    class _PlotOptions:
        def __init__(self, **kw):
            captured["po"] = kw

        def to_dict(self):
            return {"po": dict(captured["po"])}

    class _Win:
        def __init__(self, **kw):
            captured["win"] = kw
            self.attrs = []

        def setAttribute(self, a):
            self.attrs.append(a)

    class _Api3(_FakeApi):
        PlotOptions = _PlotOptions
        ProfessionalWindow = _Win

    svc3 = PreviewServices(_Api3(), "cfg")
    w = svc3.professional_window("A", "s", ["sum"], "prov", "福建", {"title": "x"}, 1.2)
    assert captured["po"] == {"fit_types": [], "title": "x"}
    assert captured["win"]["mode"] == "A" and captured["win"]["plot_options"] == {"po": {"fit_types": [], "title": "x"}}
    assert captured["win"]["global_multiplier"] == 1.2 and captured["win"]["province_name"] == "福建"
    assert w.attrs == [Qt.WA_DeleteOnClose]


def _r2_preview_services_from_environment(monkeypatch, tmp_path):
    from pro.bridge.preview_services import PreviewServices

    monkeypatch.delenv("LOOMGRID_LEGACY", raising=False)
    with pytest.raises(RuntimeError):
        PreviewServices.from_environment()
    monkeypatch.setenv("LOOMGRID_LEGACY", str(tmp_path / "nope.py"))
    with pytest.raises(FileNotFoundError):
        PreviewServices.from_environment()

    legacy = tmp_path / "legacy_api_probe.py"
    legacy.write_text("class ConfigManager:\n    pass\n", encoding="utf-8")
    monkeypatch.setenv("LOOMGRID_LEGACY", str(legacy))
    monkeypatch.delenv("LOOMGRID_CONFIG_FACTORY", raising=False)
    monkeypatch.delitem(sys.modules, "_loomgrid_preview_legacy_api", raising=False)
    svc = PreviewServices.from_environment()
    try:
        assert svc.cfg.__class__.__name__ == "ConfigManager"
        assert sys.modules["_loomgrid_preview_legacy_api"] is svc.api
        svc2 = PreviewServices.from_environment()          # 二次调用复用已加载模块
        assert svc2.api is svc.api
    finally:
        sys.modules.pop("_loomgrid_preview_legacy_api", None)

    fac = tmp_path / "lg_factory_probe_mod.py"
    fac.write_text("def make_cfg():\n    return {'cfg': 1}\n", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv("LOOMGRID_CONFIG_FACTORY", "lg_factory_probe_mod:make_cfg")
    monkeypatch.delitem(sys.modules, "_loomgrid_preview_legacy_api", raising=False)
    try:
        svc3 = PreviewServices.from_environment()
        assert svc3.cfg == {"cfg": 1}
        monkeypatch.setenv("LOOMGRID_CONFIG_FACTORY", "no_colon_here")
        with pytest.raises(ValueError):
            PreviewServices.from_environment()
    finally:
        sys.modules.pop("_loomgrid_preview_legacy_api", None)
        sys.modules.pop("lg_factory_probe_mod", None)


# ────────────────────── pro_max.imaging.render_worker ──────────────────────

@pytest.fixture
def rw(monkeypatch):
    from pro_max.imaging import render_worker as M

    saved = {k: getattr(M, k) for k in ("_SPEC", "_PLT", "_DRAW", "_FIG", "_AX")}
    monkeypatch.setattr(M, "limit_math_threads", lambda: None)
    monkeypatch.setattr(M, "_win_boost_process_performance", lambda cpu: None)
    try:
        yield M
    finally:
        for k, v in saved.items():
            setattr(M, k, v)


def _fake_draw_module(monkeypatch, name, fn):
    mod = types.ModuleType(name)
    mod._draw_curves_core = fn
    monkeypatch.setitem(sys.modules, name, mod)
    return mod


def _r2_render_worker_count_and_spec(monkeypatch):
    from pro_max.imaging import render_worker as M
    from pro_max.imaging.performance import CpuPerformanceOptions

    monkeypatch.setattr(M, "cpu_count", lambda: 1)
    assert M.render_worker_count() == 2
    monkeypatch.setattr(M, "cpu_count", lambda: 8)
    assert M.render_worker_count() == 4
    monkeypatch.setattr(M, "cpu_count", lambda: 64)
    assert M.render_worker_count() == 4

    def _na():
        raise NotImplementedError

    monkeypatch.setattr(M, "cpu_count", _na)
    assert M.render_worker_count() == 2
    spec = M.RenderWorkerSpec(draw_module="x", figsize=(1, 1), dpi=80)
    assert spec.draw_name == "_draw_curves_core" and isinstance(spec.cpu, CpuPerformanceOptions)


def _r2_render_worker_setup_rcparams_and_draw_core_errors(rw):
    class _P:
        rcParams = {}

    rw._setup_rcparams(_P)
    assert _P.rcParams["font.sans-serif"] == list(rw.FONT_FAMILIES)
    assert _P.rcParams["axes.unicode_minus"] is False
    with pytest.raises(RuntimeError):
        rw._ensure_draw_core()


def _r2_render_worker_process_and_figure_reuse(rw, monkeypatch):
    calls = []

    def _draw(ax, date_labels, arr, time_labels, title, opts_dict, billing, periods_list, precomputed_day_types=None):
        calls.append((title, opts_dict.get("dark_theme"), billing, periods_list, precomputed_day_types))
        ax.plot([0, 1], [0, 1])

    _fake_draw_module(monkeypatch, "_lg_rw_draw_probe", _draw)
    spec = rw.RenderWorkerSpec(draw_module="_lg_rw_draw_probe", figsize=(2, 1), dpi=50)
    rw._init_render_worker(spec)
    assert rw._SPEC is spec and rw._DRAW is None
    fig1, _ax1 = rw._acquire_figure()
    fig2, _ax2 = rw._acquire_figure()
    assert fig1 is fig2
    res = rw._process_render_in_subprocess(3, [[1.0, 2.0], [3.0, 4.0]], ["00:00", "12:00"],
                                           ["2026-07-01", "2026-07-02"], "T", {"dark_theme": True}, {}, [], None)
    assert res[0] == 3 and isinstance(res[1], bytes) and res[1][:4] == b"\x89PNG"
    assert calls[-1][1] is True and calls[-1][2] is None
    res2 = rw._process_render_in_subprocess(4, [[1.0, 2.0]], ["00:00", "12:00"], ["2026-07-01"],
                                            "T2", {"dark_theme": False}, {"value": 1}, [{"k": 1}], ["d"])
    assert res2[1][:4] == b"\x89PNG" and calls[-1][2] == {"value": 1} and calls[-1][3] == [{"k": 1}]
    rw._close_render_figure()
    assert rw._FIG is None and rw._AX is None


def _r2_render_worker_process_errors(rw, monkeypatch):
    rw._SPEC = None
    res = rw._process_render_in_subprocess(1, [[1, 2]], ["a"], ["d"], "t", {}, {}, [], None)
    assert res[0] == 1 and res[1] is None and "尚未初始化" in res[2]
    res = rw._process_render_in_subprocess(2, [1, 2, 3], ["a"], ["d"], "t", {}, {}, [], None)
    assert res[1] is None and res[2] == "数据形状异常"

    def _oom(*a, **k):
        raise MemoryError

    _fake_draw_module(monkeypatch, "_lg_rw_oom", _oom)
    rw._init_render_worker(rw.RenderWorkerSpec(draw_module="_lg_rw_oom", figsize=(1, 1), dpi=30))
    res = rw._process_render_in_subprocess(5, [[1.0, 2.0]], ["00:00", "12:00"], ["d"], "t", {}, {}, [], None)
    assert res[1] is None and "内存不足" in res[2]

    def _bad(*a, **k):
        raise ValueError("bad shape")

    _fake_draw_module(monkeypatch, "_lg_rw_bad", _bad)
    rw._init_render_worker(rw.RenderWorkerSpec(draw_module="_lg_rw_bad", figsize=(1, 1), dpi=30))
    res = rw._process_render_in_subprocess(6, [[1.0, 2.0]], ["00:00", "12:00"], ["d"], "t", {}, {}, [], None)
    assert res[1] is None and "绘图数据形状异常" in res[2]

    mod = types.ModuleType("_lg_rw_notcallable")
    mod._draw_curves_core = 5
    monkeypatch.setitem(sys.modules, "_lg_rw_notcallable", mod)
    rw._init_render_worker(rw.RenderWorkerSpec(draw_module="_lg_rw_notcallable", figsize=(1, 1), dpi=30))
    with pytest.raises(TypeError):
        rw._ensure_draw_core()

def run_all():
    """在子进程里跑完 11 个补测（离屏 Qt 的 access violation 与进程内测试项数量相关，独立进程最稳）。"""
    from pathlib import Path
    import tempfile

    from _pytest.monkeypatch import MonkeyPatch

    from pro_max.imaging import render_worker as M

    saved = {k: getattr(M, k) for k in ("_SPEC", "_PLT", "_DRAW", "_FIG", "_AX")}
    mp = MonkeyPatch()
    mp.setattr(M, "limit_math_threads", lambda: None)
    mp.setattr(M, "_win_boost_process_performance", lambda cpu: None)
    tmp = Path(tempfile.mkdtemp(prefix="lg_r2_"))
    try:
        _r2_headless_full_flow_and_worker_args(mp, tmp)
        _r2_headless_missing_data_goes_to_failed_and_highlight_flag(mp, tmp)
        _r2_headless_given_mappings_and_settings_and_report_failure(mp, tmp)
        _r2_headless_make_report_false_and_no_work(mp, tmp)
        _r2_preview_services_defaults_and_passthroughs()
        _r2_preview_services_dialogs_with_fake_qt_dialogs(mp)
        _r2_preview_services_from_environment(mp, tmp)
        _r2_render_worker_count_and_spec(mp)
        _r2_render_worker_setup_rcparams_and_draw_core_errors(M)
        _r2_render_worker_process_and_figure_reuse(M, mp)
        _r2_render_worker_process_errors(M, mp)
    finally:
        mp.undo()
        for k, v in saved.items():
            setattr(M, k, v)


def _r2_bundle_subprocess():
    _run_bundle_subprocess()


def _run_bundle_subprocess():
    import os
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]
    here = Path(__file__).resolve().parent
    code = (
        "import sys\n"
        "sys.path.insert(0, r'%s')\n"
        "sys.path.insert(0, r'%s')\n"
        "from test_app_services import run_all\n"
        "run_all()\n"
        "print('ROUND2_OK')\n"
    ) % (str(root), str(here))
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-c", code], cwd=str(root), capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=300, env=env)
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 0 and "ROUND2_OK" in out, out[-2500:]


if __name__ == "__main__":
    unittest.main()
