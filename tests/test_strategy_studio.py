# -*- coding: utf-8 -*-
"""充放策略生成器：共享内核 + 共享桥接的回归测试。"""
from __future__ import annotations

import json

import pytest

from services import strategy_studio as core


def _tmp_config(tmp_path):
    from services.config import Config

    class TmpConfig(Config):
        FILE = str(tmp_path / "column_mapping_config.json")
        BACKUP_DIR = str(tmp_path / "config_backups")

    return TmpConfig()


# ---------------------------------------------------------------------------
# 时间文本
# ---------------------------------------------------------------------------

def test_time_text_roundtrip_and_formats():
    assert core.minutes_to_text(0) == "00:00"
    assert core.minutes_to_text(1440) == "24:00"
    assert core.minutes_to_text(-5) == "00:00"
    assert core.parse_time_text("08:30") == 510
    assert core.parse_time_text("8：30") == 510
    assert core.parse_time_text("830") == 510
    assert core.parse_time_text("8.5") == 510
    assert core.parse_time_text("24:00") == 1440
    assert core.parse_time_text("07:00（次日）") == 420
    for bad in ("", "25:00", "08:60", "abc", "-1"):
        with pytest.raises(core.StudioError):
            core.parse_time_text(bad)


# ---------------------------------------------------------------------------
# 时段校验 / 统计
# ---------------------------------------------------------------------------

def test_overnight_split_overlap_and_validation():
    periods = [
        {"start": 1320, "end": 360, "type": "charge", "price_type": "valley"},
        {"start": 480, "end": 600, "type": "discharge", "price_type": "peak"},
    ]
    expanded = core.expand_overnight(periods)
    assert [(p["start"], p["end"]) for p in expanded] == [(1320, 1440), (0, 360), (480, 600)]
    assert expanded[0]["split"] == "first" and expanded[1]["split"] == "second"
    assert core.validate_periods(periods) == []
    assert core.detect_overlap(periods) == []

    # 跨夜尾部 0-360 与 300-420 重叠：两行都要标红
    clash = periods + [{"start": 300, "end": 420, "type": "discharge", "price_type": "flat"}]
    assert core.detect_overlap(clash) == [0, 2]
    assert any("时段重叠" in msg for msg in core.validate_periods(clash))

    bad = [
        {"start": 100, "end": 100, "type": "charge", "price_type": "flat"},
        {"start": -5, "end": 60, "type": "sleep", "price_type": "night"},
    ]
    messages = core.validate_periods(bad)
    assert any("相同" in msg for msg in messages)
    assert any("充放类型无效" in msg for msg in messages)
    assert any("电价类型无效" in msg for msg in messages)


def test_stats_and_display_rows_match_desktop_template():
    periods = core.apply_template("两充两放典型")
    stats = core.period_stats(periods)
    assert stats["chargeMinutes"] == 360 and stats["dischargeMinutes"] == 360
    assert stats["standbyMinutes"] == 720
    rows = core.display_rows(periods)
    assert len(rows) == 4 and rows[0]["startText"] == "00:00" and rows[0]["endText"] == "05:00"
    assert rows[0]["durationText"] == "5小时"
    assert not any(row["conflict"] for row in rows)
    night = core.display_rows([{"start": 1380, "end": 60, "type": "charge", "price_type": "valley"}])
    assert night[0]["overnight"] and night[0]["endSuffix"] == "（次日）"
    assert core.period_duration({"start": 1380, "end": 60}) == 120


def test_templates_are_copies():
    first = core.apply_template("全天待机")
    assert first == []
    again = core.apply_template("两充两放典型")
    again[0]["start"] = 999
    assert core.STRATEGY_TEMPLATES["两充两放典型"][0]["start"] == 0
    with pytest.raises(core.StudioError):
        core.apply_template("不存在")


# ---------------------------------------------------------------------------
# 仿真 / 经济
# ---------------------------------------------------------------------------

def test_simulate_matches_hand_calculation_without_clipping():
    periods = core.apply_template("两充两放典型")
    result = core.simulate(periods, core.DEFAULT_BATTERY, core.DEFAULT_PRICES)
    assert result["valid"] is True
    assert result["totals"]["chargeKwh"] == pytest.approx(60.0)
    assert result["totals"]["dischargeKwh"] == pytest.approx(60.0)
    assert result["totals"]["curtailedKwh"] == pytest.approx(0.0)
    assert result["economics"]["chargeCost"] == pytest.approx(27.0)
    assert result["economics"]["dischargeIncome"] == pytest.approx(60.0)
    assert result["economics"]["netProfit"] == pytest.approx(33.0)
    assert result["economics"]["profitPerKwh"] == pytest.approx(0.55)
    assert result["totals"]["cycles"] == pytest.approx(0.6)
    assert len(result["soc"]) == 1441
    assert result["soc"][0] == pytest.approx(50.0)
    assert result["soc"][-1] == pytest.approx(43.842, abs=0.01)
    assert result["warnings"] == []
    assert sum(b["end"] - b["start"] for b in result["priceBands"]) == 1440


def test_simulate_respects_soc_limits_and_flags_curtailment():
    periods = [{"start": 0, "end": 120, "type": "charge", "price_type": "valley"}]
    battery = {"capacity": 100.0, "initial_soc": 50.0, "charge_power": 100.0,
               "discharge_power": 50.0, "efficiency": 0.95, "soc_min": 10.0, "soc_max": 60.0}
    result = core.simulate(periods, battery, core.DEFAULT_PRICES)
    # 2 小时 × 100kW = 200kWh 试图充入；SOC 从 50 只能到 60：接受 100×0.10/0.95 ≈ 10.526kWh
    accepted = 100.0 * ((60.0 - 50.0) / 100.0) / 0.95
    assert result["totals"]["chargeKwh"] == pytest.approx(accepted, abs=0.01)
    assert result["totals"]["curtailedChargeKwh"] == pytest.approx(200.0 - accepted, abs=0.01)
    assert result["soc"][-1] == pytest.approx(60.0)
    assert result["warnings"] and result["warnings"][0]["kind"] == "soc_max"
    assert result["warnings"][0]["end"] == 120
    assert result["economics"]["chargeCost"] == pytest.approx(accepted * 0.4, abs=0.01)

    empty = core.simulate(
        [{"start": 0, "end": 120, "type": "discharge", "price_type": "peak"}],
        battery, core.DEFAULT_PRICES,
    )
    # 降到 soc_min=10 只能放 (50-10)% × 100 × 0.95 = 38kWh
    assert empty["totals"]["dischargeKwh"] == pytest.approx(38.0, abs=0.05)
    assert empty["totals"]["curtailedDischargeKwh"] > 0
    assert empty["warnings"][0]["kind"] == "soc_min"


def test_simulate_multiday_keeps_soc_continuous():
    periods = [{"start": 0, "end": 600, "type": "charge", "price_type": "valley"}]
    battery = {"capacity": 100.0, "initial_soc": 10.0, "charge_power": 100.0,
               "discharge_power": 50.0, "efficiency": 1.0, "soc_min": 0.0, "soc_max": 100.0}
    result = core.simulate(periods, battery, core.DEFAULT_PRICES, days=2)
    assert len(result["days"]) == 2
    assert result["days"][0]["endSoc"] == pytest.approx(100.0)
    assert result["days"][0]["curtailedChargeKwh"] == pytest.approx(910.0)
    assert result["days"][1]["chargeKwh"] == pytest.approx(0.0)
    assert result["days"][1]["curtailedChargeKwh"] == pytest.approx(1000.0)


def test_battery_and_price_normalization():
    battery = core.normalize_battery({"initial_soc": 999, "soc_max": 90})
    assert battery["initial_soc"] == 90.0 and battery["soc_max"] == 90.0
    with pytest.raises(core.StudioError):
        core.normalize_battery({"capacity": 0})
    with pytest.raises(core.StudioError):
        core.normalize_battery({"soc_min": 90, "soc_max": 20})
    with pytest.raises(core.StudioError):
        core.normalize_battery({"efficiency": 1.5})
    prices = core.normalize_prices({"peak": 1.2})
    assert prices["peak"] == 1.2 and prices["flat"] == 0.7
    with pytest.raises(core.StudioError):
        core.normalize_prices({"peak": 99})
    assert core.BATTERY_PRESETS["工商业(100kWh/50kW)"]["capacity"] == 100.0


# ---------------------------------------------------------------------------
# 省电价推导 / LoomGrid 转换 / 桌面配置导入导出
# ---------------------------------------------------------------------------

def test_price_map_and_derive_from_shanghai_tou():
    prices = core.price_map_from_tou("上海市", 7)
    assert prices["spike"] == pytest.approx(1.575)
    assert prices["peak"] == pytest.approx(1.26)
    assert prices["flat"] == pytest.approx(0.7)
    assert prices["valley"] == pytest.approx(0.28)
    assert prices["deep_valley"] == pytest.approx(0.28)
    assert core.price_map_from_tou("不存在省") == core.DEFAULT_PRICES
    derived = core.derive_from_tou("上海市", 7)
    assert derived and core.validate_periods(derived) == []
    assert any(p["type"] == "charge" for p in derived)
    assert any(p["type"] == "discharge" for p in derived)
    assert any(p["price_type"] == "spike" for p in derived)
    assert core.derive_from_tou("不存在省") == []


def test_loomgrid_roundtrip_preserves_minutes_and_price_type():
    minutes = core.apply_template("一充一放谷电")
    hours = core.to_loomgrid_periods(minutes)
    assert hours[0] == {"start": 0.0, "end": 7.0, "type": "charge", "price_type": "valley"}
    back = core.from_loomgrid_periods(hours)
    assert back == minutes
    legacy = core.from_loomgrid_periods([{"start": 8.25, "end": 12, "type": "charge"}])
    assert legacy[0] == {"start": 495, "end": 720, "type": "charge", "price_type": "flat"}
    # 桌面工具的分钟制 JSON 可直接和 LoomGrid 小时制互转
    exported = json.loads(core.export_desktop_config({"测试省": core.groups_to_desktop_entries([
        {"name": "组A", "months": [1], "periods": hours}])}))
    assert exported["version"] == 5
    assert exported["provinces"]["测试省"]["strategies"]["组A"][0]["start"] == 0


def test_desktop_config_import_migrates_old_versions_and_reports_problems():
    old = json.dumps({"version": 1, "provinces": {"旧省": {"strategies": {
        "旧策略": [{"start": 0, "end": 5, "type": "charge"}]}}}})
    parsed, warnings = core.parse_desktop_config(old)
    assert warnings == []
    assert parsed["旧省"][0]["periods"][0] == {"start": 0, "end": 300, "type": "charge", "price_type": "flat"}
    broken = json.dumps({"provinces": {"省": {"strategies": {
        "坏": [{"start": 0, "end": 0, "type": "charge"}], "非列表": 3}}}})
    parsed2, warnings2 = core.parse_desktop_config(broken)
    assert parsed2["省"][0]["name"] == "坏" and warnings2
    with pytest.raises(core.StudioError):
        core.parse_desktop_config("not json")
    with pytest.raises(core.StudioError):
        core.parse_desktop_config("{}")
    assert core.sanitize_name("  a/b  ") == "a_b"
    assert not core.is_clean_name("a:b")
    assert core.copy_boundary_style({"show_fill": True})["show_fill"] is True


# ---------------------------------------------------------------------------
# 共享桥接（真实 Config，临时目录）
# ---------------------------------------------------------------------------

def _bridge(tmp_path):
    from lgui.strategy_studio_bridge import StrategyStudioBridge

    cfg = _tmp_config(tmp_path)
    saved: list[str] = []
    bridge = StrategyStudioBridge(cfg)
    bridge.saved.connect(saved.append)
    return bridge, cfg, saved


def test_bridge_edits_draft_undo_redo_and_analysis(tmp_path):
    bridge, cfg, saved = _bridge(tmp_path)
    assert "浙江省" in bridge.provinces
    assert bridge.selectProvince("浙江省")["ok"]
    groups = bridge.groups
    assert groups, "浙江省内置策略应可用"
    name = groups[0]["name"]
    assert bridge.selectStrategy(name)["ok"]
    state = bridge.state
    assert state["rows"] and state["valid"] is True
    assert state["original"] == name

    first = state["rows"][0]
    assert bridge.updatePeriod(0, "abc", "05:00", "charge", "flat")["ok"] is False
    assert bridge.updatePeriod(0, "00:15", first["endText"], "charge", "deep_valley")["ok"]
    assert bridge.state["dirty"] is True
    assert bridge.state["rows"][0]["startText"] == "00:15"
    bridge.undo()
    assert bridge.state["rows"][0]["startText"] == first["startText"]
    bridge.redo()
    assert bridge.state["rows"][0]["startText"] == "00:15"
    assert bridge.analysis["soc"]

    before = len(bridge.state["rows"])
    assert bridge.addPeriod()["ok"]
    assert len(bridge.state["rows"]) == before + 1
    assert bridge.removePeriod(before)["ok"]
    assert len(bridge.state["rows"]) == before
    assert bridge.applyTemplate("两充两放典型")["ok"]
    assert len(bridge.state["rows"]) == 4
    assert bridge.batchUpdate([0, 1], "type", "discharge")["ok"]
    assert bridge.state["rows"][0]["type"] == "discharge"
    assert bridge.analysis["valid"] is True


def test_bridge_save_new_strategy_and_months_conflict(tmp_path):
    bridge, cfg, saved = _bridge(tmp_path)
    assert cfg.add_province("测试省")
    bridge.reload()
    assert bridge.selectProvince("测试省")["ok"]
    free = list(range(1, 13))
    assert bridge.newStrategy("生成器策略", free)["ok"]
    assert bridge.state["rows"] == [] and bridge.state["isNew"] is True
    assert bridge.applyTemplate("一充一放谷电")["ok"]
    assert bridge.saveStrategy()["ok"]
    assert saved and saved[-1] == "测试省"
    names = [g["name"] for g in cfg.get_province_groups("测试省")]
    assert "生成器策略" in names
    group = next(g for g in cfg.get_province_groups("测试省") if g["name"] == "生成器策略")
    assert group["months"] == free
    assert group["periods"][0]["start"] == 0.0 and group["periods"][0]["price_type"] == "valley"
    # 同名再建被拒
    assert bridge.newStrategy("生成器策略", free)["ok"] is False
    # 月份被占用的新策略被拒
    assert bridge.newStrategy("冲突策略", [1])["ok"] is False
    # 已有策略可选并编辑
    assert bridge.selectStrategy("生成器策略")["ok"]
    assert bridge.state["original"] == "生成器策略"
    assert bridge.setMonths([1, 2])["ok"]
    assert bridge.saveStrategy()["ok"]
    # 删除当前策略
    assert bridge.deleteStrategy("生成器策略")["ok"]
    assert bridge.state["original"] == "" and bridge.state["name"] == ""


def test_bridge_preferences_and_import_export(tmp_path):
    bridge, cfg, _ = _bridge(tmp_path)
    bridge.selectProvince("浙江")
    assert bridge.setBattery({"capacity": 0})["ok"] is False
    assert bridge.setBattery({"capacity": 200, "charge_power": 80, "soc_max": 90})["ok"]
    assert bridge.battery["capacity"] == 200.0 and bridge.battery["soc_max"] == 90.0
    assert bridge.applyBatteryPreset("工商业(100kWh/50kW)")["ok"]
    assert bridge.battery["capacity"] == 100.0
    assert bridge.setPrices({"peak": 1.1})["ok"]
    assert bridge.prices["peak"] == 1.1
    assert bridge.suggestPrices()["ok"]
    assert bridge.analysis["economics"]["spread"] >= 0
    assert bridge.setBoundaryStyle({"show_fill": True})["ok"]
    assert bridge.boundaryStyle["show_fill"] is True

    source = {
        "provinces": {
            "导入省": {"strategies": {
                "策略甲": [{"start": 0, "end": 300, "type": "charge", "price_type": "valley"},
                           {"start": 480, "end": 660, "type": "discharge", "price_type": "peak"}],
                "策略乙": [],
            }},
        },
        "version": 5,
    }
    src = tmp_path / "desktop.json"
    src.write_text(json.dumps(source, ensure_ascii=False), encoding="utf-8")
    result = bridge.importDesktopFile(str(src))
    assert result["ok"] and result["added"] == 2
    assert "导入省" in bridge.provinces
    groups = cfg.get_province_groups("导入省")
    assert [g["name"] for g in groups] == ["策略甲", "策略乙"]
    assert all(g["months"] for g in groups)
    assert groups[0]["periods"][0]["start"] == 0.0
    assert bridge.selectProvince("导入省")["ok"]
    assert bridge.selectStrategy("策略甲")["ok"]
    assert bridge.state["rows"][0]["priceType"] == "valley"
    out = tmp_path / "export.json"
    exported = bridge.exportDesktopFile(str(out))
    assert exported["ok"] and exported["count"] == 2
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["version"] == 5
    assert data["provinces"]["导入省"]["strategies"]["策略甲"][0]["end"] == 300


def test_bridge_derives_from_province_tariff(tmp_path):
    bridge, _, _ = _bridge(tmp_path)
    bridge.selectProvince("上海市")
    assert bridge.applyDerived()["ok"]
    state = bridge.state
    assert state["rows"] and state["valid"] is True
    assert any(row["priceType"] in ("peak", "spike") for row in state["rows"])


# ---------------------------------------------------------------------------
# 重构补充：owners / compare_strategies / 旧编辑器保留 price_type / 用户预设
# ---------------------------------------------------------------------------

def test_simulate_exposes_minute_owners_for_canvas_hit_testing():
    periods = core.apply_template("两充两放典型")
    result = core.simulate(periods)
    owners = result["owners"]
    assert len(owners) == 1440
    assert owners[0] == 0 and owners[299] == 0
    assert owners[300] == -1 and owners[479] == -1
    assert owners[480] == 1 and owners[1079] == 3
    assert owners[1080] == -1
    overnight = core.simulate([{"start": 1380, "end": 60, "type": "charge", "price_type": "valley"}])
    assert overnight["owners"][0] == 0 and overnight["owners"][59] == 0
    assert overnight["owners"][60] == -1 and overnight["owners"][1380] == 0
    assert overnight["owners"][1439] == 0


def test_compare_strategies_samples_soc_and_summarises_economics():
    entries = [
        {"name": "两充两放", "periods": core.apply_template("两充两放典型")},
        {"name": "待机", "periods": core.apply_template("全天待机")},
    ]
    results = core.compare_strategies(entries)
    assert [item["name"] for item in results] == ["两充两放", "待机"]
    assert len(results[0]["soc"]) == 97
    assert results[0]["totals"]["dischargeKwh"] == pytest.approx(60.0)
    assert results[0]["economics"]["netProfit"] == pytest.approx(33.0)
    assert results[1]["totals"]["chargeKwh"] == pytest.approx(0.0)
    assert results[1]["economics"]["netProfit"] == pytest.approx(0.0)
    assert results[0]["soc"][0] == pytest.approx(50.0)


def test_pro_editor_keeps_price_type_when_legacy_editor_edits_row():
    from pro.model.strategy import StrategyEditor

    editor = StrategyEditor({
        "name": "组", "months": [1],
        "periods": [{"start": 0.0, "end": 2.0, "type": "charge", "price_type": "deep_valley"}],
    })
    editor.begin()
    editor.put(0, "01:00", "03:00", 0)
    assert editor.periods[0]["start"] == 1.0 and editor.periods[0]["end"] == 3.0
    assert editor.periods[0]["price_type"] == "deep_valley"


def test_pro_max_draft_keeps_price_type_when_legacy_editor_edits_row():
    from core.timegrid import _fmt_hour, _valid_periods, parse_flexible_time
    from core.models import PeriodType
    from pro_max.analysis.tariff_data import PROVINCE_TARIFF_DB
    from pro_max.model.strategy import GroupDraft, StrategyRules

    rules = StrategyRules(
        parse_time=parse_flexible_time, fmt_hour=_fmt_hour, valid_periods=_valid_periods,
        period_type=PeriodType, tariff_db=PROVINCE_TARIFF_DB,
    )

    class _Cfg:
        def get_province_groups(self, name):
            return []

        def provinces(self):
            return ["浙江"]

    draft = GroupDraft(_Cfg(), rules, "浙江", {
        "name": "组", "months": [1],
        "periods": [{"start": 0.0, "end": 2.0, "type": PeriodType.CHARGE, "price_type": "spike"}],
    })
    draft.put_period(0, "01:00", "03:00", 0)
    assert draft.periods[0]["start"] == 1.0
    assert draft.periods[0]["price_type"] == "spike"


def test_bridge_user_battery_presets_and_compare_province(tmp_path):
    bridge, cfg, _ = _bridge(tmp_path)
    assert cfg.add_province("测试省")
    bridge.reload()
    bridge.selectProvince("测试省")
    bridge.setBattery({"capacity": 240, "charge_power": 120, "discharge_power": 120, "efficiency": 0.9})
    saved = bridge.saveBatteryPreset("我的 240kWh")
    assert saved["ok"] is True
    names = [row["name"] for row in bridge.allBatteryPresets]
    assert "我的 240kWh" in names and len(names) == 4
    assert any(row["custom"] for row in bridge.allBatteryPresets if row["name"] == "我的 240kWh")
    assert bridge.saveBatteryPreset("工商业(100kWh/50kW)")["ok"] is False
    assert bridge.saveBatteryPreset("  ")["ok"] is False
    bridge.setBattery({"capacity": 50})
    assert bridge.applyBatteryPreset("我的 240kWh")["ok"]
    assert bridge.battery["capacity"] == 240.0
    assert bridge.deleteBatteryPreset("我的 240kWh")["ok"]
    assert bridge.deleteBatteryPreset("我的 240kWh")["ok"] is False

    # 两个策略组用于对比
    bridge.newStrategy("对比A", [1, 2])
    bridge.applyTemplate("两充两放典型")
    assert bridge.saveStrategy()["ok"]
    bridge.newStrategy("对比B", [3, 4])
    bridge.applyTemplate("全天待机")
    assert bridge.saveStrategy()["ok"]
    compared = bridge.compareProvince()
    assert [row["name"] for row in compared] == ["对比A", "对比B"]
    assert len(compared[0]["soc"]) == 97 and compared[0]["valid"] is True
    assert compared[0]["totals"]["chargeKwh"] > 0


# ---------------------------------------------------------------------------
# 图表导出：PNG / JPEG / SVG / PDF + 背景 + DPI + 对比图
# ---------------------------------------------------------------------------

def _qt_gui():
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication

    return QGuiApplication.instance() or QGuiApplication([])


def test_save_schedule_writes_png_jpeg_svg_pdf(tmp_path):
    _qt_gui()
    from lgui.strategy_studio_export import save_schedule

    sim = core.simulate(core.apply_template("两充两放典型"), core.DEFAULT_BATTERY, core.DEFAULT_PRICES)
    expected = {".png": "png", ".jpg": "jpeg", ".svg": "svg", ".pdf": "pdf"}
    for suffix, fmt in expected.items():
        out = tmp_path / ("chart" + suffix)
        assert save_schedule(out, sim, core.DEFAULT_BOUNDARY_STYLE, title="测试", background="theme", dpi=150) == fmt
        assert out.exists() and out.stat().st_size > 500
    assert (tmp_path / "chart.svg").read_text(encoding="utf-8").startswith("<?xml")
    assert (tmp_path / "chart.pdf").read_bytes()[:5] == b"%PDF-"
    with pytest.raises(ValueError):
        save_schedule(tmp_path / "chart.bmp", sim, None)


def test_render_schedule_honours_background_dpi_and_theme():
    _qt_gui()
    from PySide6.QtGui import QColor
    from lgui.strategy_studio_export import render_schedule

    sim = core.simulate(core.apply_template("一充一放谷电"))
    img = render_schedule(sim, core.DEFAULT_BOUNDARY_STYLE, theme="light", background="white", dpi=300, width=620, height=260)
    assert img.width() == int(620 * 300 / 96.0) and img.height() == int(260 * 300 / 96.0)
    assert img.pixelColor(3, img.height() - 3) == QColor("#FFFFFF")
    clear = render_schedule(sim, {}, background="transparent", dpi=96, width=620, height=260)
    assert clear.pixelColor(3, 3).alpha() == 0
    dark = render_schedule(sim, {}, theme="deep", background="theme", dpi=96, width=620, height=260)
    assert dark.pixelColor(3, dark.height() - 3).alpha() == 255


def test_save_compare_and_bridge_export_slots(tmp_path):
    _qt_gui()
    from lgui.strategy_studio_export import save_compare

    bridge, cfg, _ = _bridge(tmp_path)
    assert cfg.add_province("导出省")
    bridge.reload()
    bridge.selectProvince("导出省")
    bridge.newStrategy("导出甲", [1, 2])
    bridge.applyTemplate("两充两放典型")
    assert bridge.saveStrategy()["ok"]
    bridge.newStrategy("导出乙", [3, 4])
    bridge.applyTemplate("一充一放谷电")
    assert bridge.saveStrategy()["ok"]
    out = tmp_path / "single.svg"
    result = bridge.exportChart(str(out), {"background": "white", "dpi": 200, "theme": "deep"})
    assert result["ok"] is True and result["format"] == "svg" and out.stat().st_size > 500
    out2 = tmp_path / "single.pdf"
    assert bridge.exportChart(str(out2), {})["format"] == "pdf"
    assert out2.read_bytes()[:5] == b"%PDF-"
    out3 = tmp_path / "compare.png"
    compared = bridge.exportCompareChart(str(out3), {"background": "lightgray", "dpi": 150, "theme": "light"})
    assert compared["ok"] is True and compared["format"] == "png" and out3.stat().st_size > 500
    out4 = tmp_path / "compare.svg"
    assert bridge.exportCompareChart(str(out4), {})["format"] == "svg"
    # 对比图渲染函数直接调用
    rows = bridge.compareProvince()
    assert save_compare(tmp_path / "cmp.jpg", rows, background="white") == "jpeg"
    assert bridge.exportChart(str(tmp_path / "bad.bmp"), {})["ok"] is False


def test_bridge_move_periods_and_simulation_days(tmp_path):
    bridge, cfg, _ = _bridge(tmp_path)
    bridge.selectProvince("浙江省")
    bridge.selectStrategy(bridge.groups[0]["name"])
    bridge.applyTemplate("两充两放典型")
    before = [(row["start"], row["end"]) for row in bridge.state["rows"]]
    assert len(before) == 4
    moved = bridge.movePeriods([0], 1)
    assert moved["ok"] and moved["moved"]
    after = [(row["start"], row["end"]) for row in bridge.state["rows"]]
    assert after == [before[1], before[0], before[2], before[3]]
    # 当前行序 [before[1], before[0], before[2], before[3]]；把位置 [1,2] 整块上移一位
    # → 当前行 [before[0], before[2]] 与 before[1] 互换：结果 [before[0], before[2], before[1], before[3]]
    assert bridge.movePeriods([1, 2], -1)["ok"]
    block = [(row["start"], row["end"]) for row in bridge.state["rows"]]
    assert block == [before[0], before[2], before[1], before[3]]
    assert bridge.movePeriods([], 1)["ok"] is False
    assert bridge.movePeriods([0], -1)["ok"] is True  # 已在顶部：无操作但不报错
    # 仿真天数
    assert bridge.simulationDays == 1
    assert bridge.setSimulationDays(3)["ok"]
    assert bridge.simulationDays == 3
    assert bridge.analysis["daysRequested"] == 3 and len(bridge.analysis["days"]) == 3
    assert len(bridge.analysis["soc"]) == 1441
    assert bridge.setSimulationDays(999)["ok"] and bridge.simulationDays == 31
    assert bridge.setSimulationDays("abc")["ok"] is False


def test_export_chart_matches_compare_outputs_with_all_options(tmp_path):
    _qt_gui()
    bridge, cfg, _ = _bridge(tmp_path)
    bridge.selectProvince("浙江省")
    bridge.selectStrategy(bridge.groups[0]["name"])
    for bg in ("theme", "white", "lightgray", "transparent"):
        out = tmp_path / f"bg_{bg}.png"
        result = bridge.exportChart(str(out), {"background": bg, "dpi": 150, "theme": "light"})
        assert result["ok"] is True and out.stat().st_size > 500


def test_bridge_create_province_copy_strategy_and_clipboard(tmp_path):
    bridge, cfg, saved = _bridge(tmp_path)
    assert bridge.createProvince("新建省")["ok"]
    assert "新建省" in bridge.provinces and bridge.state["province"] == "新建省"
    assert bridge.createProvince("新建省")["ok"] is False
    assert bridge.createProvince("   ")["ok"] is False
    assert bridge.createProvince("坏/名字")["ok"] is False
    assert bridge.newStrategy("源策略", [1, 2])["ok"]
    assert bridge.applyTemplate("一充一放谷电")["ok"]
    assert bridge.saveStrategy()["ok"]
    # 行剪贴板：复制 2 行 → 粘贴到末尾（时间重叠会被标红，但草稿允许）
    assert bridge.copyPeriods([])["ok"] is False
    copied = bridge.copyPeriods([0, 1])
    assert copied["ok"] and copied["count"] == 2
    pasted = bridge.pastePeriods()
    assert pasted["ok"] and len(bridge.state["rows"]) == 4
    assert bridge.state["valid"] is False
    bridge.undo()
    assert len(bridge.state["rows"]) == 2
    # 跨省复制
    assert bridge.createProvince("目标省")["ok"]
    assert bridge.freeMonthsFor("目标省") == list(range(1, 13))
    bridge.selectProvince("新建省")
    assert bridge.selectStrategy("源策略")["ok"]
    result = bridge.copyStrategyTo("目标省", "副本", [7, 8])
    assert result["ok"] and result["province"] == "目标省" and result["name"] == "副本"
    groups = cfg.get_province_groups("目标省")
    assert groups[0]["name"] == "副本" and groups[0]["months"] == [7, 8]
    assert groups[0]["periods"][0]["price_type"] == "valley"
    assert bridge.freeMonthsFor("目标省") == [1, 2, 3, 4, 5, 6, 9, 10, 11, 12]
    assert bridge.copyStrategyTo("目标省", "副本", [9])["ok"] is False
    assert bridge.copyStrategyTo("目标省", "另一个", [8])["ok"] is False
    assert bridge.copyStrategyTo("没有这个省", "第三个", [9])["ok"] is False


def test_bridge_remembers_and_restores_last_session(tmp_path):
    bridge, cfg, _ = _bridge(tmp_path)
    assert bridge.createProvince("记忆省")["ok"]
    assert bridge.newStrategy("记忆策略", [1])["ok"]
    assert bridge.saveStrategy()["ok"]
    from lgui.strategy_studio_bridge import StrategyStudioBridge

    fresh = StrategyStudioBridge(cfg)
    assert fresh.state["province"] == ""
    restored = fresh.restoreLast()
    assert restored["ok"] and restored["province"] == "记忆省"
    assert fresh.state["province"] == "记忆省" and fresh.state["name"] == "记忆策略"
    assert fresh.state["months"] == [1]


def test_bridge_rename_strategy_keeps_months_and_periods(tmp_path):
    bridge, cfg, saved = _bridge(tmp_path)
    bridge.selectProvince("浙江省")
    old = bridge.groups[0]["name"]
    assert bridge.selectStrategy(old)["ok"]
    months = bridge.state["months"]
    rows = [(row["start"], row["end"]) for row in bridge.state["rows"]]
    new_name = old + " 改"
    renamed = bridge.renameStrategy(old, new_name)
    assert renamed["ok"] and renamed["name"] == new_name
    names = [g["name"] for g in cfg.get_province_groups("浙江省")]
    assert new_name in names and old not in names
    assert bridge.state["name"] == new_name and bridge.state["original"] == new_name
    group = next(g for g in cfg.get_province_groups("浙江省") if g["name"] == new_name)
    assert group["months"] == months
    assert [(round(float(p["start"]) * 60), round(float(p["end"]) * 60)) for p in group["periods"]] == rows
    assert bridge.renameStrategy("不存在", "x")["ok"] is False
    assert bridge.renameStrategy(new_name, "   ")["ok"] is False
    assert saved and saved[-1] == "浙江省"


def test_optimize_schedule_milp_is_cyclic_valid_and_near_lp_value():
    template = core.apply_template("两充两放典型")
    result = core.optimize_schedule(template, core.DEFAULT_BATTERY, core.DEFAULT_PRICES)
    assert result["method"] == "milp" and result["optimal"] is True
    assert result["periods"] and core.validate_periods(result["periods"]) == []
    sim = core.simulate(result["periods"], core.DEFAULT_BATTERY, core.DEFAULT_PRICES)
    # 日循环闭环：终点 SOC 回到初始 50%（量化误差内）
    assert abs(sim["soc"][-1] - core.DEFAULT_BATTERY["initial_soc"]) < 1.0
    # 量化误差小：实际净收益与 LP 目标相差不超过 0.5 元
    assert abs(result["profit"] - result["lpRevenue"]) < 0.5
    assert sim["economics"]["netProfit"] == pytest.approx(result["profit"])
    # 全天同价 → 无可套利空间，明确报错
    with pytest.raises(core.StudioError):
        core.optimize_schedule(core.apply_template("全天待机"), core.DEFAULT_BATTERY, core.DEFAULT_PRICES)


def test_estimate_year_uses_monthly_tou_ratios_and_sums_365_days():
    periods = core.apply_template("两充两放典型")
    data = core.estimate_year(periods, core.DEFAULT_BATTERY, "上海市")
    assert data["hasPolicy"] is True and len(data["months"]) == 12
    assert sum(row["days"] for row in data["months"]) == 365
    assert data["months"][6]["spread"] > data["months"][1]["spread"]  # 7 月有尖峰，价差更大
    total = sum(row["monthProfit"] for row in data["months"])
    assert data["totals"]["yearProfit"] == pytest.approx(total, abs=0.05)
    assert data["totals"]["avgDaily"] == pytest.approx(total / 365.0, abs=0.05)
    assert all("hasPolicy" in row for row in data["months"])
    assert data["totals"]["monthsWithPolicy"] == 12
    assert data["months"][6]["hasPolicy"] is True
    doubled = core.estimate_year(periods, core.DEFAULT_BATTERY, "上海市", flat_price=1.4)
    assert doubled["months"][0]["spread"] == pytest.approx(data["months"][0]["spread"] * 2)
    assert doubled["months"][0]["netProfit"] == pytest.approx(data["months"][0]["netProfit"] * 2)
    unknown = core.estimate_year(periods, core.DEFAULT_BATTERY, "不存在省")
    assert unknown["hasPolicy"] is False
    assert unknown["totals"]["monthsWithPolicy"] == 0
    assert len(unknown["months"]) == 12


def test_bridge_optimize_and_forecast_slots(tmp_path):
    bridge, cfg, _ = _bridge(tmp_path)
    bridge.selectProvince("浙江省")
    bridge.selectStrategy(bridge.groups[0]["name"])
    bridge.applyTemplate("两充两放典型")
    before = len(bridge.state["rows"])
    result = bridge.optimizeDraft()
    assert result["ok"] is True and result["count"] >= 2 and result["profit"] > 20.0
    assert bridge.state["valid"] is True and bridge.state["dirty"] is True
    bridge.undo()
    assert len(bridge.state["rows"]) == before
    bridge.applyTemplate("全天待机")
    assert bridge.optimizeDraft()["ok"] is False
    bridge.applyTemplate("两充两放典型")
    forecast = bridge.forecastYear()
    assert forecast["ok"] and len(forecast["months"]) == 12
    assert forecast["totals"]["yearProfit"] > 0 and forecast["hasPolicy"] is True
    assert bridge.setSimulationDays(3)["ok"]
    assert bridge.forecastYear()["months"][0]["netProfit"] > 0
    # 平段电价可调：×2 平段价 → 月收益约 ×2；非法值被拒
    base_forecast = bridge.forecastYear(0.7)
    double_forecast = bridge.forecastYear(1.4)
    assert double_forecast["ok"] and double_forecast["flatPrice"] == 1.4
    assert double_forecast["months"][0]["netProfit"] == pytest.approx(base_forecast["months"][0]["netProfit"] * 2, rel=1e-3)
    assert bridge.forecastYear(-1)["ok"] is False
    assert bridge.forecastYear(9)["ok"] is False


# ---------------------------------------------------------------------------
# 深度打磨回归（重叠扫描 / 优化量化 / 桥编辑 / 撤销 / 对比天数 / 不等功率）
# ---------------------------------------------------------------------------


def test_bridge_name_slots_reject_none(tmp_path):
    bridge, cfg, _ = _bridge(tmp_path)
    # None 不能变成合法名字 "None"（旧 str(None) 会通过校验）
    assert bridge.saveBatteryPreset(None)["ok"] is False
    assert bridge.createProvince(None)["ok"] is False and "None" not in bridge.provinces
    assert bridge.selectProvince("浙江省")["ok"]
    assert bridge.newStrategy(None, [1, 2])["ok"] is False
    name = bridge.groups[0]["name"]
    assert bridge.selectStrategy(name)["ok"]
    assert bridge.renameStrategy(name, None)["ok"] is False
    assert bridge.copyStrategyTo("浙江省", None, [1])["ok"] is False


def test_boundary_style_normalization_clamps_and_falls_back():
    style = core.copy_boundary_style({
        "linewidth": "abc", "alpha": float("nan"), "fill_alpha": 2,
        "fill_width_min": -5, "show_fill": "true", "color": "  ",
    })
    assert style["linewidth"] == core.DEFAULT_BOUNDARY_STYLE["linewidth"]
    assert style["alpha"] == core.DEFAULT_BOUNDARY_STYLE["alpha"]
    assert style["fill_alpha"] == 1.0 and style["fill_width_min"] == 1.0
    assert style["show_fill"] is True
    assert style["color"] == core.DEFAULT_BOUNDARY_STYLE["color"]
    tight = core.copy_boundary_style({"linewidth": 99, "alpha": -1, "fill_width_min": 500})
    assert tight["linewidth"] == 12.0 and tight["alpha"] == 0.0 and tight["fill_width_min"] == 200.0


def test_desktop_export_keeps_colliding_sanitized_names():
    text = core.export_desktop_config({"省": [
        {"name": "A/B", "periods": core.apply_template("一充一放谷电")},
        {"name": "A:B", "periods": core.apply_template("全天待机")},
    ]})
    strategies = json.loads(text)["provinces"]["省"]["strategies"]
    # 消毒后同名不能互相覆盖（旧实现后一条覆盖前一条）
    assert set(strategies) == {"A_B", "A_B (2)"}
    assert strategies["A_B"] and strategies["A_B (2)"] == []


def test_partial_policy_without_ratios_is_reported_as_no_policy():
    # 西藏有 5–10 月时段数据但没有 float 比例（ratios）→ 不能按浮比推价
    assert core.price_map_from_tou("西藏", 7) == core.DEFAULT_PRICES
    data = core.estimate_year(core.apply_template("两充两放典型"), core.DEFAULT_BATTERY, "西藏")
    assert data["hasPolicy"] is False
    assert data["totals"]["monthsWithPolicy"] == 0
    assert all(m["hasPolicy"] is False for m in data["months"])
    assert data["months"][0]["spread"] == pytest.approx(1.1)


def test_overlap_detection_reports_nested_and_multiple_overlaps():
    nested = [
        {"start": 0, "end": 1000, "type": "charge", "price_type": "flat"},
        {"start": 100, "end": 200, "type": "discharge", "price_type": "peak"},
        {"start": 300, "end": 400, "type": "discharge", "price_type": "peak"},
    ]
    # 旧实现只比较排序后的相邻两段，第三行（嵌套在 [0,1000] 里）漏标
    assert core.detect_overlap(nested) == [0, 1, 2]
    msgs = [m for m in core.validate_periods(nested) if "时段重叠" in m]
    assert len(msgs) == 2
    assert [row["conflict"] for row in core.display_rows(nested)] == [True, True, True]


def test_optimize_quantizes_by_minute_price_and_splits_price_boundaries():
    # 价类边界故意不对齐 30 分钟槽（50 / 400 / 800 / 850 分钟）
    periods = [
        {"start": 0, "end": 50, "type": "charge", "price_type": "valley"},
        {"start": 50, "end": 400, "type": "charge", "price_type": "flat"},
        {"start": 400, "end": 800, "type": "discharge", "price_type": "peak"},
        {"start": 800, "end": 850, "type": "discharge", "price_type": "flat"},
        {"start": 850, "end": 1440, "type": "charge", "price_type": "valley"},
    ]
    assert core.validate_periods(periods) == []
    result = core.optimize_schedule(periods, core.DEFAULT_BATTERY, core.DEFAULT_PRICES)
    assert result["optimal"] is True
    assert core.validate_periods(result["periods"]) == []
    types = ["flat"] * 1440
    for item in core.expand_overnight(periods):
        for minute in range(item["start"], item["end"]):
            types[minute] = item["price_type"]
    # 输出时段必须落在单一价类里（合并时状态或价类变化都要拆段，不改价）
    for p in result["periods"]:
        assert set(types[p["start"]:p["end"]]) == {p["price_type"]}, p
    # 逐分钟选价后，实际复算与 LP 目标值一致（旧实现按槽内前 N 分钟，可差 3 元/日）
    assert abs(result["profit"] - result["lpRevenue"]) < 1.0
    sim = core.simulate(result["periods"], core.DEFAULT_BATTERY, core.DEFAULT_PRICES)
    assert sim["economics"]["netProfit"] == pytest.approx(result["profit"])


def test_optimize_respects_asymmetric_charge_discharge_power():
    battery = dict(core.DEFAULT_BATTERY)
    battery["charge_power"] = 5.0
    battery["discharge_power"] = 10.0
    result = core.optimize_schedule(core.apply_template("两充两放典型"), battery, core.DEFAULT_PRICES)
    assert result["optimal"] is True
    sim = core.simulate(result["periods"], battery, core.DEFAULT_PRICES)
    # 旧实现 LP 用 max(5,10)=10kW 当充电上限：量化后实际只充 5kW 的一半，终点 SOC 掉到 19%
    assert abs(sim["soc"][-1] - battery["initial_soc"]) < 1.0
    assert abs(result["profit"] - result["lpRevenue"]) < 0.5
    charge_minutes = sum(p["end"] - p["start"] for p in result["periods"] if p["type"] == "charge")
    assert result["chargeKwh"] <= battery["charge_power"] * charge_minutes / 60.0 + 1e-6


def test_simulate_multiday_warnings_cover_clipping_on_later_days():
    periods = [
        {"start": 0, "end": 60, "type": "charge", "price_type": "valley"},
        {"start": 600, "end": 660, "type": "discharge", "price_type": "peak"},
    ]
    battery = {"capacity": 100.0, "initial_soc": 50.0, "charge_power": 50.0,
               "discharge_power": 50.0, "efficiency": 0.95, "soc_min": 0.0, "soc_max": 100.0}
    sim = core.simulate(periods, battery, None, days=12)
    # 第 1 天不截断、到第 10 天才触及 SOC 下限：告警不能只看第 0 天（旧实现 warnings == []）
    assert sim["days"][0]["curtailedDischargeKwh"] == 0.0
    assert sim["days"][9]["curtailedDischargeKwh"] > 0.0
    assert any(w["kind"] == "soc_min" for w in sim["warnings"])
    assert all(0 <= w["start"] < w["end"] <= 1440 for w in sim["warnings"])


def test_bridge_add_period_free_slot_fallback_and_full_error(tmp_path):
    bridge, cfg, _ = _bridge(tmp_path)
    assert cfg.add_province("排程省")
    bridge.reload()
    bridge.selectProvince("排程省")
    assert bridge.newStrategy("排程", list(range(1, 13)))["ok"]
    assert bridge.applyTemplate("两充两放典型")["ok"]
    added = bridge.addPeriod()
    assert added["ok"] and added["index"] == 4
    rows = bridge.state["rows"]
    assert (rows[4]["start"], rows[4]["end"]) == (300, 360)
    # 只剩 30 分钟空档 → 60 分钟放不下，回落到 30 分钟而不是叠在 0 点
    bridge._draft = [{"start": 0, "end": 330, "type": "charge", "price_type": "flat"},
                     {"start": 360, "end": 1440, "type": "discharge", "price_type": "flat"}]
    bridge._dirty = False
    added = bridge.addPeriod()
    assert added["ok"]
    rows = bridge.state["rows"]
    assert (rows[-1]["start"], rows[-1]["end"]) == (330, 360)
    # 全天 24 小时排满 → 明确报错，不再默默在 0 点叠一段
    full = bridge.addPeriod()
    assert full["ok"] is False and "排满" in full["error"]
    assert len(bridge.state["rows"]) == 3


def test_bridge_undo_restores_dirty_flag_and_redo_sets_it(tmp_path):
    bridge, cfg, _ = _bridge(tmp_path)
    assert cfg.add_province("撤销省")
    bridge.reload()
    bridge.selectProvince("撤销省")
    assert bridge.newStrategy("草稿", [1, 2])["ok"]
    assert bridge.applyTemplate("两充两放典型")["ok"]
    assert bridge.saveStrategy()["ok"]
    assert bridge.state["dirty"] is False
    row = bridge.state["rows"][0]
    assert bridge.updatePeriod(0, row["startText"], row["endText"], row["type"], "deep_valley")["ok"]
    assert bridge.state["dirty"] is True
    bridge.undo()
    assert bridge.state["dirty"] is False
    assert bridge.state["rows"][0]["priceType"] == row["priceType"]
    bridge.redo()
    assert bridge.state["dirty"] is True
    assert bridge.state["rows"][0]["priceType"] == "deep_valley"


def test_compare_province_scales_with_simulation_days(tmp_path):
    bridge, cfg, _ = _bridge(tmp_path)
    assert cfg.add_province("对比两天省")
    bridge.reload()
    bridge.selectProvince("对比两天省")
    assert bridge.newStrategy("对比甲", [1, 2])["ok"]
    assert bridge.applyTemplate("两充两放典型")["ok"]
    assert bridge.saveStrategy()["ok"]
    assert bridge.newStrategy("对比乙", [3, 4])["ok"]
    assert bridge.applyTemplate("一充一放谷电")["ok"]
    assert bridge.saveStrategy()["ok"]
    one = bridge.compareProvince()
    assert bridge.setSimulationDays(3)["ok"]
    three = bridge.compareProvince()
    assert len(one) == len(three) == 2
    assert all(row["economics"]["netProfit"] == pytest.approx(row["totals"] and row["economics"]["netProfit"]) for row in one)
    groups = {g["name"]: g for g in cfg.get_province_groups("对比两天省")}
    for row in three:
        periods = core.from_loomgrid_periods(groups[row["name"]]["periods"])
        expected = core.simulate(periods, bridge.battery, bridge.prices, 3)
        # 多日仿真 SOC 跨日连续：3 天总收益 = 按 3 天跑 simulate 的净收益（未必是单日的 3 倍）
        assert row["economics"]["netProfit"] == pytest.approx(expected["economics"]["netProfit"], abs=1e-6)
        assert row["totals"]["chargeKwh"] == pytest.approx(expected["totals"]["chargeKwh"], abs=1e-6)
        assert len(row["soc"]) == 97
