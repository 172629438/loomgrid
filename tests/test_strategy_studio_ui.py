# -*- coding: utf-8 -*-
"""充放策略生成器：两端 QML 一致性、桥接契约与离屏组件加载回归。"""
from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDIO_QML = ROOT / "qml_kit" / "StrategyStudio.qml"
STUDIO_QML_PM = STUDIO_QML


def test_studio_qml_is_shared_verbatim_between_pro_and_pro_max():
    """两端共用同一份 qml_kit 源，应用目录内不再保留分叉副本。"""
    assert STUDIO_QML.is_file()
    assert (ROOT / "qml_kit" / "StrategyStudioChart.qml").is_file()
    for app in ("pro", "pro_max"):
        assert not (ROOT / app / "qml" / "strategy" / "StrategyStudio.qml").exists()
        assert not (ROOT / app / "qml" / "strategy" / "StrategyStudioChart.qml").exists()


def test_chart_component_supports_drag_edit_hover_and_tooltip():
    chart = (ROOT / "qml_kit" / "StrategyStudioChart.qml").read_text(encoding="utf-8")
    studio = STUDIO_QML.read_text(encoding="utf-8")
    assert "StrategyStudioChart {" in studio
    assert "onPeriodEdited:" in studio and "onRowHovered:" in studio
    assert chart.lstrip().startswith("pragma ComponentBehavior: Bound")
    assert "\nCanvas {" in chart
    for token in ("beginPress", "updateDrag", "endDrag", "periodEdited(", "rowSelected(", "rowHovered(",
                  "setLineDash", "theme.glassPaneTop", "theme.glassBorder", "buildOwners", "owners",
                  "snapToNeighbor", "overnight", "segmentsOf", "dragOverlap", "还没有充放时段"):
        assert token in chart, token
    # 选中行 / 悬停行 / 多选批量 / 对比入口
    for token in ("selectedRows", "hoverIndex", "selectedIndex", "toggleRowSelection", "batchSelected",
                  "comparePopup", "compareChart", "presetPopup", "allBatteryPresets", "userBatteryPresets",
                  "moveSelected", "仿真天数", "autoSave", "exportPopup", "exportChart",
                  "exportCompareChart", "pickCompareStrategy", "rowHover",
                  "openCopyPopup", "confirmCopyStrategy", "copyPopup", "provincePopup", "copyPeriods", "pastePeriods",
                  "optimizeDraft", "forecastPopup", "forecastData", "年度收益预测", "最优求解",
                  "resetBattery", "请先保存后再新建策略"):
        assert token in studio, token
    assert "batchAll" not in studio


def test_update_period_slot_signature_accepts_five_arguments():
    from lgui.strategy_studio_bridge import StrategyStudioBridge

    bridge = StrategyStudioBridge(None)
    meta = bridge.metaObject()
    signatures = [bytes(meta.method(i).methodSignature()).decode() for i in range(meta.methodCount())]
    assert any(s.startswith("updatePeriod(int,QString,QString,QString,QString)") for s in signatures), signatures
    assert any(s.startswith("compareProvince()") for s in signatures), signatures
    assert any(s.startswith("saveBatteryPreset(QString)") for s in signatures), signatures


def test_studio_qml_uses_unified_controls_and_theme_tokens():
    qml = STUDIO_QML.read_text(encoding="utf-8")
    for control in ("LgCombo", "LgTextField", "LgCheck", "LgMenu", "LgMenuItem"):
        assert control in qml, control
    assert "import QtQuick.Controls.Basic" not in qml
    for token in ("theme.radiusPanel", "theme.radiusCtl", "theme.accent", "theme.danger", "theme.ok"):
        assert token in qml, token
    # 关键能力入口
    for fn in ("applyTemplate", "applyDerived", "suggestPrices", "applyBatteryPreset", "importDesktopFile", "exportDesktopFile", "setBoundaryStyle"):
        assert fn in qml, fn


def test_qml_bridge_calls_exist_on_strategy_studio_bridge():
    from lgui.strategy_studio_bridge import StrategyStudioBridge

    qml = STUDIO_QML.read_text(encoding="utf-8")
    names = sorted(set(re.findall(r"bridge\.([A-Za-z_][A-Za-z0-9_]*)", qml)))
    assert names, "QML 应该通过 bridge 读写状态"
    for name in names:
        assert hasattr(StrategyStudioBridge, name), name


def test_entry_wiring_pro_and_pro_max():
    # 彻底融合：生成器不再是独立窗口/独立桥，而是 StrategyManager 窗口内的第二模式，
    # 桥接挂在既有策略桥上（Pro: app.strategy.studio；Pro Max: strategyApi.studio）。
    pro_strategy = (ROOT / "pro" / "bridge" / "strategy.py").read_text(encoding="utf-8")
    assert "def studio(self)" in pro_strategy
    assert "StrategyStudioBridge(self._storage()" in pro_strategy
    pro_app = (ROOT / "pro" / "bridge" / "app.py").read_text(encoding="utf-8")
    assert "def strategyStudio" not in pro_app
    menu = (ROOT / "pro" / "qml" / "MainMenuBar.qml").read_text(encoding="utf-8")
    assert "signal strategyStudioRequested" in menu and "充放策略生成器" in menu
    main = (ROOT / "pro" / "qml" / "Main.qml").read_text(encoding="utf-8")
    assert "onStrategyStudioRequested: strategyManager.openGenerator" in main
    assert "StrategyStudio {" not in main and "app.strategyStudio" not in main
    pro_manager = (ROOT / "pro" / "qml" / "strategy" / "StrategyManager.qml").read_text(encoding="utf-8")
    # 2026-12-31：StrategyManager 的大块抽到 strategy/manager_parts（ManagerHome 等），源码断言读「主文件 + parts」
    pro_manager_all = pro_manager + "\n" + "\n".join(
        p.read_text(encoding="utf-8") for p in sorted((ROOT / "pro" / "qml" / "strategy" / "manager_parts").glob("*.qml")))
    assert "property bool generatorMode" in pro_manager
    assert "function openGenerator(" in pro_manager and "function leaveGenerator(" in pro_manager
    assert "onClicked: host.leaveGenerator()" in pro_manager_all
    assert "StrategyStudio {" in pro_manager_all and "bridge: app.strategy.studio" in pro_manager_all
    assert "function onSaved(province)" in pro_manager

    pm_bridge = (ROOT / "pro_max" / "bridge" / "strategy_bridge.py").read_text(encoding="utf-8")
    assert "def studio(self)" in pm_bridge and "StrategyStudioBridge(self._cfg" in pm_bridge
    pm_app = (ROOT / "pro_max" / "app.py").read_text(encoding="utf-8")
    assert "setContextProperty('strategyStudio'" not in pm_app
    preview = (ROOT / "pro_max" / "qml" / "PreviewDialog.qml").read_text(encoding="utf-8")
    assert "strategyManager.openGenerator(" in preview
    assert "StrategyStudio {" not in preview
    pm_manager = (ROOT / "pro_max" / "qml" / "strategy" / "StrategyManager.qml").read_text(encoding="utf-8")
    assert "property bool generatorMode" in pm_manager
    assert "function openGenerator(" in pm_manager and "function leaveGenerator(" in pm_manager
    assert "onClicked: root.leaveGenerator()" in pm_manager
    assert "StrategyStudio {" in pm_manager and "root.api.studio" in pm_manager

    # 面板根不再是 Window（嵌入 StrategyManager）
    studio = STUDIO_QML.read_text(encoding="utf-8")
    assert "\nRectangle {" in studio and "\nWindow {" not in studio
    # 嵌入面板通过宿主窗口 closing 信号做未保存拦截（不用 Window.onClosing）
    assert "closeConfirmPopup" in studio and "studio.discardAndClose()" in studio
    assert "target: studio.hostWindow" in studio and "studio.allowClose" in studio


def _qt_app():
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _tmp_config(tmp_path):
    from services.config import Config

    class TmpConfig(Config):
        FILE = str(tmp_path / "column_mapping_config.json")
        BACKUP_DIR = str(tmp_path / "config_backups")

    return TmpConfig()


@pytest.mark.parametrize("which", ["pro", "pro_max"])
def test_studio_qml_loads_offscreen_and_binds_bridge(which, tmp_path):
    _qt_app()
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    from PySide6.QtQuickControls2 import QQuickStyle

    from lgui.strategy_studio_bridge import StrategyStudioBridge
    from lgui.theme import theme_map

    QQuickStyle.setStyle("Basic")
    engine = QQmlEngine()
    engine.rootContext().setContextProperty("theme", theme_map("deep"))
    bridge = StrategyStudioBridge(_tmp_config(tmp_path))
    path = ROOT / "qml_kit" / "StrategyStudio.qml"
    component = QQmlComponent(engine, QUrl.fromLocalFile(str(path)))
    errors = "\n".join(error.toString() for error in component.errors())
    assert component.status() == QQmlComponent.Ready, errors
    window = component.create()
    assert window is not None, errors
    window.setProperty("bridge", bridge)
    assert bridge.selectProvince("浙江省")["ok"]
    assert bridge.groups, "浙江省应至少有一个内置策略组"
    assert bridge.selectStrategy(bridge.groups[0]["name"])["ok"]
    assert bridge.applyTemplate("两充两放典型")["ok"]
    _qt_app().processEvents()
    # 内嵌面板：根是普通 Item（没有 title/show/close），绑定后状态可读
    assert window.property("st") is not None
    assert window.property("color") is not None
    assert window.property("title") is None
    window.deleteLater()
    _qt_app().processEvents()


def test_strategy_bridges_own_the_studio_controller(tmp_path):
    """彻底融合：两端既有策略桥直接拥有 studio 控制器（同一 cfg），不是独立 context 桥。"""
    _qt_app()
    from lgui.strategy_studio_bridge import StrategyStudioBridge
    from pro.bridge.strategy import StrategyBridge as ProStrategyBridge

    cfg = _tmp_config(tmp_path)
    pro_bridge = ProStrategyBridge(cfg=cfg)
    pro_studio = pro_bridge.studio
    assert isinstance(pro_studio, StrategyStudioBridge)
    assert pro_bridge.studio is pro_studio
    assert "浙江省" in pro_studio.provinces

    from core.models import PeriodType
    from core.timegrid import _fmt_hour, _valid_periods, parse_flexible_time
    from pro_max.analysis.tariff_data import PROVINCE_TARIFF_DB
    from pro_max.bridge.strategy_bridge import StrategyBridge as PmStrategyBridge
    from pro_max.model.strategy import StrategyRules

    rules = StrategyRules(
        parse_time=parse_flexible_time, fmt_hour=_fmt_hour, valid_periods=_valid_periods,
        period_type=PeriodType, tariff_db=PROVINCE_TARIFF_DB,
    )
    pm_bridge = PmStrategyBridge(cfg, rules)
    pm_studio = pm_bridge.studio
    assert isinstance(pm_studio, StrategyStudioBridge)
    assert pm_bridge.studio is pm_studio
    assert "浙江省" in pm_studio.provinces
    # 两端 studio 都指向同一个 cfg（保存后既有策略服务能立刻读到）
    assert pro_studio.selectProvince("浙江省")["ok"]
    assert pm_studio.selectProvince("浙江省")["ok"]
