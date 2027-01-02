# -*- coding: utf-8 -*-
"""LoomGrid Pro Max 入口（ADR-0003 §D3：pro_max/app.py）。

    python -m pro_max
"""
from __future__ import annotations

import logging
import os
import sys

from PySide6.QtCore import QUrl
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

HERE = os.path.dirname(os.path.abspath(__file__))
QML_MAIN = os.path.join(HERE, 'qml', 'Main.qml')

log = logging.getLogger(__name__)


def strategy_tariff_db():
    """策略编辑器使用的省份电价库：必须是 live 副本。

    `pro_max.analysis.tariff.PROVINCE_TARIFF_DB` 才是 importPrice / import_market_prices
    写入的那一份；`analysis.tariff_data.PROVINCE_TARIFF_DB` 只是导入期的静态快照，
    直接传它会让策略编辑器看不到导入后的电价（P1-1 关联问题）。
    """
    from pro_max.analysis.tariff import PROVINCE_TARIFF_DB

    return PROVINCE_TARIFF_DB


def main(argv=None):
    # 冻结包里 multiprocessing spawn 的 worker 会重新跑本入口：
    # 必须最先把 `--multiprocessing-fork` 参数交给 freeze_support()（PyInstaller rth 钩子会接管并 exit）。
    from multiprocessing import freeze_support
    freeze_support()

    # 冻结包端到端自测：LoomGrid-ProMax.exe --e2e-promax（或 LOOMGRID_E2E=pro_max）
    from lgui.e2e_hook import wants_e2e, run_e2e
    if wants_e2e(argv) == 'pro_max':
        return run_e2e(list(sys.argv if argv is None else argv), 'pro_max')

    # Qt Quick Controls 的统一基础样式（默认平台样式会跟 palette 打架）
    os.environ.setdefault('QT_QUICK_CONTROLS_STYLE', 'Basic')

    # B8-09：启动性能（绑核/优先级/GPU）。失败不致命。
    try:
        from pro_max.imaging.performance import (
            CpuPerformanceOptions,
            GpuPerformanceOptions,
            configure_startup_performance,
        )
        configure_startup_performance(
            cpu=CpuPerformanceOptions(enabled=True),
            gpu=GpuPerformanceOptions(enabled=True),
        )
    except Exception as exc:
        log.debug("启动性能优化失败（不影响启动）：%s", exc)

    from lgui.theme import theme_map
    from pro_max.bridge.app import AppBridge

    argv = list(sys.argv if argv is None else argv)
    app = QGuiApplication(argv)
    from lgui.i18n import install_translator
    install_translator(app)   # translations/loomgrid_<lang>.qm（没有就退回 qsTr 源文）
    app.setApplicationName('LoomGrid Pro Max')
    app.setOrganizationName('LoomGrid')
    app.setOrganizationDomain('loomgrid.local')
    try:
        from PySide6.QtGui import QIcon

        _icon = os.path.join(HERE, 'resources', 'icon.ico')
        if os.path.exists(_icon):
            app.setWindowIcon(QIcon(_icon))
    except Exception as exc:
        log.debug("设置窗口图标失败：%s", exc)
    app.setFont(QFont('Microsoft YaHei UI', 10))

    # 主窗口关闭 = 退出应用，直接 exit(0)。
    # Qt 6.11 的自动退出走 QEvent::Quit 广播（QGuiApplication::event 逐个 close() 还持平台
    # 句柄的顶层窗口），任一窗口 onClosing 设 close.accepted=false 就把整个 Quit ignore 掉
    # → app.exec() 不返回（Pro 走完流程关主窗驻留的实证根因，2026-12-27；Pro Max 同源）。
    app.lastWindowClosed.connect(lambda: app.exit(0))

    # v2.27：启动时清理上次崩溃残留的 loadcurve_* 临时文件（失败不影响启动）
    try:
        from pro_max.analysis.legacy_symbols import _cleanup_orphan_tempfiles

        _cleanup_orphan_tempfiles()
    except Exception as exc:
        log.debug("清理残留临时文件失败：%s", exc)

    # 策略/电价配置与预览、专业分析共用同一个 Config 实例。
    # 以前 strategyApi 用一份独立 Config，但预览的 price_periods 却直接读
    # services.tou 静态库，导致用户新建/修改的策略对计算完全不可见。
    from services.config import Config as _StrategyConfig
    from pro_max.app_services import build_app_services

    strategy_cfg = _StrategyConfig()
    bridge = AppBridge(
        services=build_app_services(config_manager=strategy_cfg),
        version='1.0 Beta',
    )
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty('app', bridge)
    # 「一键方案」独立业务线（Pro Max 独占）：电费单+负荷→识别→配置→售前方案。
    from pro_max.bridge.solution_bridge import SolutionBridge
    solution_bridge = SolutionBridge()
    engine.rootContext().setContextProperty('solution', solution_bridge)
    # 2026-12-27 Fluent 重构：初始 theme 跟 bridge.themeName（来自配置 dark_theme）
    # 一致，不再写死 deep（否则首屏主题与 app.themeName 打架）；第 7 轮：密度也跟配置的 density_mode（1=紧凑）。
    engine.rootContext().setContextProperty(
        'theme',
        theme_map(
            getattr(bridge, 'themeName', 'light'),
            getattr(bridge, 'densityMode', -1) == 1,
            getattr(bridge, 'paletteName', 'obsidian'),
        ),
    )
    from pro_max.imaging.provider import PreviewImageProvider
    engine.addImageProvider(PreviewImageProvider.NAME, bridge.image_provider())
    # B8-06：策略编辑（strategyApi）
    from pro_max.bridge.strategy_bridge import install_strategy_bridge
    from core.timegrid import parse_flexible_time, _fmt_hour, _valid_periods
    from core.models import PeriodType

    strategy_bridge = install_strategy_bridge(
        engine,
        strategy_cfg,
        parse_flexible_time=parse_flexible_time,
        fmt_hour=_fmt_hour,
        valid_periods=_valid_periods,
        period_type=PeriodType,
        tariff_db=strategy_tariff_db(),
    )
    bridge.bind_strategy_bridge(strategy_bridge)

    engine.load(QUrl.fromLocalFile(QML_MAIN))
    if not engine.rootObjects():
        return 1
    bridge.attach_engine(engine)
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
