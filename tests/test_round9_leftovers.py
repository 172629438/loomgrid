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
