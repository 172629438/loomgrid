# -*- coding: utf-8 -*-
"""第 9 轮：清最后几条（映射/导出面板几何落盘、import_builtin 归一化判重）。"""
from __future__ import annotations

import threading


class _Store:
    def __init__(self):
        self.cfg = {"window_geometry": {}}
        self._lock = threading.RLock()
        self.saved = 0

    def save(self):
        self.saved += 1
        return True


def test_province_name_key_normalizes_suffix():
    from pro_max.model.strategy import _province_name_key

    assert _province_name_key("浙江省") == "浙江"
    assert _province_name_key("浙江") == "浙江"
    assert _province_name_key("上海市") == "上海"
    assert _province_name_key("广西壮族自治区") == "广西"
    assert _province_name_key(" 内蒙古自治区 ") == "内蒙古"


def test_import_builtin_with_real_union_skips_suffixed_duplicates():
    """真实数据形态：provinces() 是 PROVINCE_TOU（带后缀）+ 自定义的并集，tariff_db 是短名。

    导入后不应再出现「浙江省 + 浙江」双行；大部分省份因同名已被跳过。
    """
    from types import SimpleNamespace

    from pro_max.analysis.tariff_data import PROVINCE_TARIFF_DB
    from services.tou import PROVINCE_TOU

    from pro_max.model.strategy import StrategyService

    class _UnionCfg:
        def __init__(self):
            self.cfg = {"price_strategies": {}}
            self.added = []

        def provinces(self):
            return list(PROVINCE_TOU)

        def add_province(self, name):
            self.added.append(name)
            self.cfg["price_strategies"][name] = {"type": "province", "groups": []}
            return True

        def add_group(self, province, name, months, periods):
            self.cfg["price_strategies"][province]["groups"].append(
                {"name": name, "months": list(months), "periods": list(periods)}
            )
            return True

        def get_province_data(self, name):
            return self.cfg["price_strategies"].get(name, {})

        def get_province_groups(self, name):
            return self.cfg["price_strategies"].get(name, {}).get("groups", [])

    rules = SimpleNamespace(
        tariff_db=PROVINCE_TARIFF_DB,
        period_type=SimpleNamespace(CHARGE="charge", DISCHARGE="discharge"),
    )
    cfg = _UnionCfg()
    result = StrategyService(cfg, rules).import_builtin()

    assert result["skipped"] >= 25, result
    assert result["imported"] == 3, result
    assert set(cfg.added) == {"河北", "蒙东", "蒙西"}
    assert "浙江" not in cfg.added, "同名（归一化后）已有浙江省，不应再导入浙江"
    assert len(cfg.added) == result["imported"]


def test_panel_bridge_geometry_needs_store_and_roundtrips():
    from pro_max.bridge.run_dialogs import PanelBridge

    panel = PanelBridge("mapping", "QmlMappingDialog", lambda *a: None)

    # 没注入几何存储 → 空（旧行为：_cfg 恒 None → 永远 return）
    assert panel.geometry() == {}

    store = _Store()
    panel.set_geometry_store(store)

    panel.saveGeometry(10, 20, 400, 300)
    assert store.cfg["window_geometry"], "几何必须写进 cfg 字典"
    assert store.saved >= 1, "写几何必须触发 save"

    got = panel.geometry()
    assert got == {"version": 1, "x": 10, "y": 20, "width": 400, "height": 300}


def test_appbridge_injects_geometry_store_into_run_dialog_panels(tmp_path):
    from pro_max.bridge.app import AppBridge

    cfg_path = tmp_path / "workbench.json"
    bridge = AppBridge(config_path=str(cfg_path))

    # 路由器构造时把几何存储注入 mapping/export 面板
    for panel in (bridge.runDialogs.mappingPanel, bridge.runDialogs.exportPanel):
        assert panel._geom_cfg is not None

    bridge.runDialogs.mappingPanel.saveGeometry(1, 2, 300, 200)
    assert bridge._cfg["window_geometry"], "几何应写进 AppBridge 的配置字典"

    # 重启读回同一份配置 → 几何还在
    again = AppBridge(config_path=str(cfg_path))
    assert again.runDialogs.mappingPanel.geometry() == {
        "version": 1, "x": 1, "y": 2, "width": 300, "height": 200,
    }


def test_mapping_dialog_is_embedded_modal_not_a_toplevel_window():
    """第 9 轮取证：pro_02_mapping.png 里「处理日志」半截是主窗背景被模态弹层盖住。

    MappingDialog.qml 根是 Dialog，且是 Main.qml 里的内嵌实例（不是独立顶层窗口）；
    ui_review_shots 抓的是 root（主窗）→ 截图天然把主窗被遮挡的部分也带进去。不是 UI 缺陷。
    """
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    md = (root / "pro" / "qml" / "MappingDialog.qml").read_text(encoding="utf-8")
    assert "\nDialog {" in md
    main = (root / "pro" / "qml" / "Main.qml").read_text(encoding="utf-8")
    assert "MappingDialog {" in main
    shots = (root / "tools" / "ui_review_shots.py").read_text(encoding="utf-8")
    assert "save_window(root, 'pro_02_mapping.png'" in shots
