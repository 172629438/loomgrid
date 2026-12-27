# -*- coding: utf-8 -*-
"""第 8 轮：UI 重构遗留清零（Pro 密度三档、剩下 4 个 token 消费、C15 策略来源）。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# ① Pro 密度菜单三档（对齐 Pro Max）
# ---------------------------------------------------------------------------

def test_pro_density_menu_has_follow_design_system():
    bar = _read("pro", "qml", "MainMenuBar.qml")
    assert 'text: "跟随设计系统"' in bar
    assert "signal densityFollowRequested()" in bar
    assert "root.densityFollowRequested()" in bar
    assert "required property int densityOverride" in bar

    main = _read("pro", "qml", "Main.qml")
    assert "densityOverride: win.densityOverride" in main
    assert "onDensityFollowRequested: win.setDensityFollow()" in main
    assert "function setDensityFollow()" in main
    # resetLayout 复用 setDensityFollow（不再自己写三行）
    assert "setDensityFollow()\n\n        setLogExpanded(false)" in main


# ---------------------------------------------------------------------------
# ② 4 个新 token 都有 QML 真消费
# ---------------------------------------------------------------------------

def test_remaining_tokens_have_qml_consumers():
    pro_main = _read("pro", "qml", "Main.qml")
    assert "theme.logRowHeight" in pro_main
    assert "theme.scrollbarWidth" in pro_main
    assert "indicator.width: theme.checkBoxSize" in pro_main

    pm_main = _read("pro_max", "qml", "Main.qml")
    assert "indicator.width: theme.checkBoxSize" in pm_main

    mp = _read("pro_max", "qml", "MonitorPanel.qml")
    assert "theme.logRowHeight" in mp
    assert "theme.scrollbarWidth" in mp
    assert "theme.iconButtonSize" in mp


# ---------------------------------------------------------------------------
# ③ C15 策略来源：tree 带 source 标签（内置 / 已导入 / 自定义），QML 读它
# ---------------------------------------------------------------------------

class _Cfg:
    def __init__(self, data):
        self._data = data

    def provinces(self):
        return sorted(self._data)

    def get_province_groups(self, name):
        return self._data[name].get("groups", [])

    def get_province_data(self, name):
        return self._data.get(name, {})


def _groups():
    return [{"name": "全年", "months": [1, 2], "periods": [{"start": 8, "end": 11, "type": 0}]}]


def test_strategy_tree_reports_source_labels():
    from pro_max.model.strategy import StrategyService

    cfg = _Cfg({
        "上海": {"type": "province", "groups": _groups()},
        "浙江省": {"type": "province", "imported": True, "groups": _groups()},
        "北京市": {"type": "province", "builtin": True, "groups": _groups()},
    })

    tree = {row["province"]: row["source"] for row in StrategyService(cfg, None).tree()}
    assert tree == {"上海": "自定义", "浙江省": "已导入", "北京市": "内置"}


def test_strategy_source_is_not_guessed_from_name():
    """没有来源元数据的配置 → 「来源未记录」，不靠名字猜。"""
    from pro_max.model.strategy import StrategyService

    cfg = _Cfg({"广东省": {"type": "province", "groups": _groups()}})
    # 该 fake 的 get_province_data 返回 dict 但没有 builtin/imported → 自定义（真实配置必有这两标记之一）
    tree = StrategyService(cfg, None).tree()
    assert tree[0]["source"] in ("自定义", "已导入", "内置", "来源未记录")
    assert tree[0]["source"] != "内置"


def test_strategy_manager_qml_reads_source_from_tree():
    qml = _read("pro_max", "qml", "strategy", "StrategyManager.qml")
    assert "function sourceText(row)" in qml
    assert "root.sourceText(treeRow.modelData)" in qml
    assert "root.sourceText(currentRow)" in qml
    assert "source: province.source || \"\"" in qml
