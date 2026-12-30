# -*- coding: utf-8 -*-
"""维护修复回归：Pro Max 策略/配置/能力位、Pro 主题持久化、健康评分。"""
from __future__ import annotations

import os
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest


def _tmp_config(tmp_path):
    from services.config import Config

    class TmpConfig(Config):
        FILE = str(tmp_path / "column_mapping_config.json")
        BACKUP_DIR = str(tmp_path / "config_backups")

    return TmpConfig()


@pytest.fixture
def cfg(tmp_path):
    c = _tmp_config(tmp_path)
    assert c.add_province("测试省")
    assert c.add_group(
        "测试省", "测试组", [1, 2, 3],
        [
            {"start": 0.0, "end": 8.0, "type": "charge"},
            {"start": 16.0, "end": 22.0, "type": "discharge"},
        ],
    )
    return c


def test_app_services_follow_config_manager(cfg):
    from pro_max.app_services import build_app_services

    services = build_app_services(config_manager=cfg)
    assert services["config_manager"] is cfg
    assert "测试省" in services["preview_provinces"]()
    assert sorted(services["price_periods"]("测试省")) == ["1", "2", "3"]


def test_strategy_bridge_reloads_preview_from_shared_config(cfg):
    from core.models import PeriodType
    from core.timegrid import _fmt_hour, _valid_periods, parse_flexible_time
    from pro_max.analysis.tariff_data import PROVINCE_TARIFF_DB
    from pro_max.bridge.preview import PreviewBridge
    from pro_max.bridge.strategy_bridge import StrategyBridge
    from pro_max.model.strategy import StrategyRules

    rules = StrategyRules(
        parse_time=parse_flexible_time,
        fmt_hour=_fmt_hour,
        valid_periods=_valid_periods,
        period_type=PeriodType,
        tariff_db=PROVINCE_TARIFF_DB,
    )
    strategy_bridge = StrategyBridge(cfg, rules)

    class _FakePreview:
        def __init__(self):
            self._services = {"config_manager": cfg}
            self._session = SimpleNamespace(form={"province_name": "测试省"})
            self.app = SimpleNamespace(_cfg={})
            self.calls = []
            self.viewChanged = SimpleNamespace(
                emit=lambda: self.calls.append(("view",))
            )

        def _strategy_province_name(self):
            return PreviewBridge._strategy_province_name(self)

        def _strategy_province_names(self):
            return PreviewBridge._strategy_province_names(self)

        def setProvince(self, name):
            self.calls.append(("setProvince", name))

    preview = _FakePreview()
    PreviewBridge.bind_strategy_bridge(preview, strategy_bridge)

    # 保存策略组后应重新读取当前省份；改名/删除走同一链路。
    strategy_bridge.strategySaved.emit("测试省")
    assert preview.calls[0] == ("setProvince", "测试省")

    preview.calls.clear()
    strategy_bridge.strategySelected.emit("浙江省")
    assert preview.calls == [("setProvince", "浙江省"), ("view",)]

    preview.calls.clear()
    strategy_bridge.provinceDeleted.emit("测试省")
    assert preview.calls == [("setProvince", "无"), ("view",)]


def test_professional_adapter_uses_shared_config_and_persists(tmp_path, cfg):
    from pro_max.app_services import build_app_services
    from pro_max.bridge.app import AppBridge

    bridge = AppBridge(
        services=build_app_services(config_manager=cfg),
        config_path=str(tmp_path / "workbench.json"),
        version="test",
    )
    adapter = bridge._preview_ui._pro_config_adapter()
    assert adapter is cfg

    # 专业分析保存 pw_* 设置 → Config.set_app → 落盘；重启读回。
    adapter.set_app("pw_dod", 72)
    adapter.set_app("pw_rated_power", 640)
    reloaded = _tmp_config(tmp_path)
    assert reloaded.app_set("pw_dod") == 72
    assert reloaded.app_set("pw_rated_power") == 640


def test_pro_theme_persists_across_restart(cfg):
    from pro.bridge.app import AppBridge as ProBridge

    first = ProBridge(strategy_cfg=cfg)
    first.setTheme("deep")
    assert cfg.app_set("ui_theme") == "deep"

    second = ProBridge(strategy_cfg=cfg)
    assert second.themeName == "deep"

    second.followSystemTheme()
    assert cfg.app_set("ui_theme") == "system"
    assert ProBridge(strategy_cfg=cfg).themeName in ("deep", "light")


def test_pro_max_file_suffixes_include_excel_binary():
    from pro_max.model.ui_logic import SUPPORTED_SUFFIXES

    assert {".xlsx", ".xls", ".xlsm", ".xlsb", ".csv"} <= SUPPORTED_SUFFIXES


def test_core_periods_normalize_tariff_aliases_and_merge_overlap():
    from core.models import PeriodType
    from core.periods import _segment_periods

    segments = _segment_periods([
        {"start": 0.0, "end": 6.0, "type": "valley"},
        {"start": 4.0, "end": 8.0, "type": "deep_valley"},
        {"start": 8.0, "end": 16.0, "type": "flat"},
        {"start": 16.0, "end": 22.0, "type": "peak"},
    ])
    assert segments[0]["start"] == 0.0 and segments[0]["end"] == 8.0
    assert segments[0]["type"] == PeriodType.CHARGE
    assert segments[1]["type"] == "flat" and segments[1]["label"] == "平段"
    assert segments[2]["type"] == PeriodType.DISCHARGE
    assert segments[2]["start"] == 16.0 and segments[2]["end"] == 22.0


def test_pro_max_capabilities_health_enabled_and_batch_honest(tmp_path, cfg):
    from pro_max.app_services import build_app_services
    from pro_max.bridge.app import AppBridge

    bridge = AppBridge(
        services=build_app_services(config_manager=cfg),
        config_path=str(tmp_path / "workbench.json"),
        version="test",
    )
    assert bridge.capabilities["health"] is True
    assert bridge.capabilities["batch"] is False

    messages = []
    bridge.message.connect(lambda title, body: messages.append((title, body)))
    bridge.invokeTool("batch", {})
    assert messages and messages[-1][0] == "功能尚未连接"


def test_health_scorer_runs_on_generated_workbook(tmp_path):
    from pro_max.app_services import _scan_health

    times = [
        f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 15, 30, 45)
    ]
    dates = ["2026-07-01", "2026-07-02", "2026-07-03"]
    data = np.array([
        [300 + (p % 96) * 2 + d * 20 for p in range(96)]
        for d in range(len(dates))
    ], dtype=float)
    df = pd.DataFrame(data, columns=times)
    df.insert(0, "日期", dates)
    path = tmp_path / "health_wide.xlsx"
    df.to_excel(path, index=False)

    result = _scan_health(str(path))
    assert result["grade"] in ("A", "B", "C", "D", "F")
    assert 0 <= result["score"] <= 100
    assert "1 个分组" in result["detail"]


def test_runner_worker_settings_are_honored():
    from pro_max.pipeline.runner import _plot_workers, _scan_workers

    assert _scan_workers({"scan_workers": 7}) == 7
    assert _scan_workers({"scan_workers": 999}) == 32
    assert _plot_workers({"plot_processes": 3}) == 3
    assert _plot_workers({"plot_processes": 999}) == 8


def test_pro_max_pipeline_does_not_globally_patch_provider_parser():
    """导入 Pro Max stages 不能改 services.provider 的模块级解析函数。"""
    import services.provider as provider_mod
    import pro_max.pipeline.headless  # noqa: F401
    import pro_max.pipeline.runner  # noqa: F401
    import pro_max.pipeline.stages  # noqa: F401
    from pro_max.pipeline.ultra_provider import get_parser

    assert provider_mod._parse_long_to_standard.__module__ == "core.ingest"
    assert get_parser() is not provider_mod._parse_long_to_standard


def test_data_provider_long_parser_is_per_instance():
    from core.models import GroupSummary
    from services.provider import DataProvider

    calls = []

    def parser(sub_df, date_col, time_col, load_col, *args, **kwargs):
        calls.append((date_col, time_col, load_col))
        n = len(sub_df)
        stamps = [
            pd.Timestamp("2026-07-01 00:00") + pd.Timedelta(minutes=15 * i)
            for i in range(n)
        ]
        return pd.DataFrame({
            "__dt__": stamps,
            "__ym__": ["2026-07"] * n,
            "__load__": [10.0] * n,
        }), 0.0

    raw = pd.DataFrame({
        "日期": ["2026-07-01"] * 2,
        "时间": ["00:00", "00:15"],
        "负荷": [10.0, 10.0],
    })
    prov = DataProvider(long_parser=parser)
    prov.inject_raw_file(r"C:\fake\a.xlsx", "Sheet1", raw)
    gs = GroupSummary(
        file_path=r"C:\fake\a.xlsx", sheet_name="Sheet1", asset_value="1",
        month_str="2026-07", date_count=1, time_points=2, min_val=0.0,
        max_val=0.0,
        mapping={
            "format_type": "long", "date_col": "日期", "time_col": "时间",
            "load_col": "负荷", "asset_col": None, "header_row": 0,
            "delimiter": ",",
        },
    )
    data = prov.get_group_data(gs)
    assert calls == [("日期", "时间", "负荷")]
    assert data is not None
    assert data["load_array"].shape == (1, 2)
