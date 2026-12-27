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


def test_strategy_source_unknown_when_config_has_no_metadata():
    """配置里没任何来源元数据 → 「来源未记录」，绝不靠名字猜。"""
    from pro_max.model.strategy import StrategyService

    class _NoMeta:
        def provinces(self):
            return ["广东省"]

        def get_province_groups(self, name):
            return _groups()

        def get_province_data(self, name):
            return {}

    tree = StrategyService(_NoMeta(), None).tree()
    assert tree[0]["source"] == "来源未记录"


def test_import_builtin_marks_imported_then_tree_shows_it():
    """import_builtin 真的打 imported 标记并落盘到 cfg，tree() 随之显示「已导入」。"""
    from types import SimpleNamespace

    from pro_max.model.strategy import StrategyService

    class _ImportCfg:
        def __init__(self):
            self.cfg = {"price_strategies": {}}
            self.save_calls = 0

        def save(self):
            self.save_calls += 1
            return True

        def provinces(self):
            return list(self.cfg["price_strategies"])

        def add_province(self, name):
            if name in self.cfg["price_strategies"]:
                return False
            self.cfg["price_strategies"][name] = {"type": "province", "groups": []}
            return True

        def add_group(self, province, name, months, periods):
            self.cfg["price_strategies"][province]["groups"].append(
                {"name": name, "months": list(months), "periods": list(periods)}
            )
            self.save()   # 真 Config.add_group 也是 append 后 return self.save()
            return True

        def get_province_data(self, name):
            return self.cfg["price_strategies"].get(name, {})

        def get_province_groups(self, name):
            return self.cfg["price_strategies"].get(name, {}).get("groups", [])

    cfg = _ImportCfg()
    rules = SimpleNamespace(
        tariff_db={
            "测试省": {
                "periods": [((1, 12), [(0, 8, "valley"), (8, 22, "flat")])],
            }
        },
        period_type=SimpleNamespace(CHARGE="charge", DISCHARGE="discharge"),
    )

    service = StrategyService(cfg, rules)
    result = service.import_builtin()

    assert result["imported"] == 1
    assert cfg.cfg["price_strategies"]["测试省"]["imported"] is True
    assert {r["province"]: r["source"] for r in service.tree()} == {"测试省": "已导入"}
    assert cfg.save_calls >= 1, "import_builtin 必须跑到 save 落盘"


def test_import_builtin_skips_suffix_equivalent_province():
    """tariff_db 的短名（浙江）与已存在的后缀名（浙江省）同省 → 跳过，不产生双行。"""
    from types import SimpleNamespace

    from pro_max.model.strategy import StrategyService

    class _Cfg:
        def __init__(self):
            self.cfg = {"price_strategies": {"浙江省": {"type": "province", "builtin": True, "groups": []}}}

        def provinces(self):
            return list(self.cfg["price_strategies"])

        def add_province(self, name):
            self.cfg["price_strategies"][name] = {"type": "province", "groups": []}
            return True

        def add_group(self, province, name, months, periods):
            return True

        def get_province_data(self, name):
            return self.cfg["price_strategies"].get(name, {})

        def get_province_groups(self, name):
            return self.cfg["price_strategies"].get(name, {}).get("groups", [])

    rules = SimpleNamespace(
        tariff_db={"浙江": {"periods": [((1, 12), [(0, 8, "valley")])]}},
        period_type=SimpleNamespace(CHARGE="charge", DISCHARGE="discharge"),
    )
    cfg = _Cfg()
    result = StrategyService(cfg, rules).import_builtin()

    assert result["imported"] == 0
    assert result["skipped"] == 1
    assert "浙江" not in cfg.cfg["price_strategies"]


def test_strategy_manager_qml_reads_source_from_tree():
    qml = _read("pro_max", "qml", "strategy", "StrategyManager.qml")
    assert "function sourceText(row)" in qml
    assert "root.sourceText(treeRow.modelData)" in qml
    assert "root.sourceText(currentRow)" in qml
    assert "source: province.source || \"\"" in qml
