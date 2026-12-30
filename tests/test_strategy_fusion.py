# -*- coding: utf-8 -*-
"""彻底融合回归：生成器与两端既有策略管理共享同一 Config、同一桥接对象、同一窗口模式。"""
from __future__ import annotations

import os

import pytest


def _tmp_config(tmp_path):
    from services.config import Config

    class TmpConfig(Config):
        FILE = str(tmp_path / "column_mapping_config.json")
        BACKUP_DIR = str(tmp_path / "config_backups")

    return TmpConfig()


def test_pro_studio_save_is_immediately_visible_in_manager_tree(tmp_path):
    from pro.bridge.strategy import StrategyBridge

    cfg = _tmp_config(tmp_path)
    bridge = StrategyBridge(cfg=cfg)
    studio = bridge.studio
    assert studio is bridge.studio, "studio 必须是同一对象（constant 属性）"
    assert studio.createProvince("融合省")["ok"]
    assert studio.newStrategy("融合策略", [1, 2])["ok"]
    assert studio.applyTemplate("一充一放谷电")["ok"]
    saved = studio.saveStrategy()
    assert saved["ok"] and saved["name"] == "融合策略"

    # 模拟 leaveGenerator()：reload 后管理器的 tree 立即包含生成器刚保存的省份/策略
    assert bridge.reload()["ok"]
    node = next((item for item in bridge.tree if item["name"] == "融合省"), None)
    assert node is not None
    group = next((g for g in node["groups"] if g["name"] == "融合策略"), None)
    assert group is not None and group["months"] == [1, 2] and group["count"] == 2

    # 配置里也是同一份：price_type 一并保存，小时制时段正确（0-7h 充 / 9-13h 放）
    groups = cfg.get_province_groups("融合省")
    assert len(groups) == 1
    periods = groups[0]["periods"]
    assert periods[0]["start"] == 0.0 and periods[0]["end"] == 7.0
    assert periods[0]["price_type"] == "valley"
    assert periods[1]["type"] == "discharge" and periods[1]["price_type"] == "peak"

    # 反向：管理器的 StrategyEditor 改完后，studio.selectStrategy 能读回
    bridge.beginGroup("融合省", "融合策略")
    editor = bridge._editor
    editor.begin()
    editor.put(0, "00:30", "07:00", 0)
    bridge.saveGroup("融合策略", [1, 2])
    studio.reload()
    assert studio.selectProvince("融合省")["ok"]
    assert studio.selectStrategy("融合策略")["ok"]
    assert studio.state["rows"][0]["startText"] == "00:30"
    assert studio.state["rows"][0]["priceType"] == "valley"


def _promax_rules():
    from core.models import PeriodType
    from core.timegrid import _fmt_hour, _valid_periods, parse_flexible_time
    from pro_max.analysis.tariff_data import PROVINCE_TARIFF_DB
    from pro_max.model.strategy import StrategyRules

    return StrategyRules(
        parse_time=parse_flexible_time, fmt_hour=_fmt_hour, valid_periods=_valid_periods,
        period_type=PeriodType, tariff_db=PROVINCE_TARIFF_DB,
    )


def test_promax_studio_save_visible_in_strategy_api_tree(tmp_path):
    from pro_max.bridge.strategy_bridge import StrategyBridge

    cfg = _tmp_config(tmp_path)
    bridge = StrategyBridge(cfg, _promax_rules())
    studio = bridge.studio
    assert studio is bridge.studio
    assert studio.createProvince("融合省")["ok"]
    assert studio.newStrategy("融合策略", [5, 6])["ok"]
    assert studio.applyTemplate("两充两放典型")["ok"]
    assert studio.saveStrategy()["ok"]

    tree = bridge.call("tree", {})["data"]
    node = next((item for item in tree if item["province"] == "融合省"), None)
    assert node is not None
    assert node["groups"][0]["name"] == "融合策略"
    assert node["groups"][0]["months"] == "5,6"
    assert node["groups"][0]["periodCount"] == 4

    # 反向：strategyApi 的 tree/province 视图与 studio 看到的完全一致
    studio.reload()
    assert studio.selectProvince("融合省")["ok"]
    assert [g["name"] for g in studio.groups] == ["融合策略"]
    view = bridge.call("province", {"province": "融合省"})["data"]
    assert view["groups"][0]["name"] == "融合策略"
    assert view["covered"] == [5, 6]


def test_both_bridges_share_same_cfg_and_see_each_other(tmp_path):
    from pro.bridge.strategy import StrategyBridge as ProBridge
    from pro_max.bridge.strategy_bridge import StrategyBridge as PmBridge

    cfg = _tmp_config(tmp_path)
    pro_bridge = ProBridge(cfg=cfg)
    pm_bridge = PmBridge(cfg, _promax_rules())
    pro_studio = pro_bridge.studio
    pm_studio = pm_bridge.studio
    assert pro_studio._cfg is cfg and pm_studio._cfg is cfg

    assert pm_studio.createProvince("共享省")["ok"]
    assert pm_studio.newStrategy("共享策略", [9, 10])["ok"]
    assert pm_studio.applyTemplate("深夜充电·上午放电")["ok"]
    assert pm_studio.saveStrategy()["ok"]

    # Pro 侧 studio 立刻看到 Pro Max 侧保存的省份与策略
    pro_studio.reload()
    assert "共享省" in pro_studio.provinces
    assert pro_studio.selectProvince("共享省")["ok"]
    assert pro_studio.groups[0]["name"] == "共享策略"
    assert pro_studio.groups[0]["months"] == [9, 10]
    # Pro 的 StrategyBridge.reload 也同样看到（同一 cfg）
    assert pro_bridge.reload()["ok"]
    assert any(item["name"] == "共享省" for item in pro_bridge.tree)
    # Pro Max 的 strategyApi.tree 也看到
    tree = pm_bridge.call("tree", {})["data"]
    assert any(item["province"] == "共享省" for item in tree)
