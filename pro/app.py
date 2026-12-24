# -*- coding: utf-8 -*-
"""LoomGrid Pro 入口（ADR-0001 §D3：pro/app.py）。

    python -m pro
"""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import QUrl
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

HERE = os.path.dirname(os.path.abspath(__file__))
QML_MAIN = os.path.join(HERE, 'qml', 'Main.qml')


def main(argv=None):
    # Qt Quick Controls 的统一基础样式（默认平台样式会跟 palette 打架）
    os.environ.setdefault('QT_QUICK_CONTROLS_STYLE', 'Basic')

    from lgui.theme import theme_map
    from pro.bridge.preview_app import PreviewAppBridge

    argv = list(sys.argv if argv is None else argv)
    app = QGuiApplication(argv)
    app.setApplicationName('LoomGrid Pro')
    app.setOrganizationName('LoomGrid')
    app.setFont(QFont('Microsoft YaHei UI', 10))

    from pro.bridge.preview_services_native import NativePreviewServices

    services = NativePreviewServices()
    bridge = PreviewAppBridge(services=services)
    engine = QQmlApplicationEngine()
    # attach_engine 要在 load 之前：它注册 image provider（lggrid）。
    bridge.attach_engine(engine)

    # 专业分析块（ProfessionalFlow）→ 绑到同一份 services 上
    from pro.bridge.professional_flow import ProfessionalFlow
    professional_flow = ProfessionalFlow(engine)
    services.bind_professional_flow(professional_flow)
    app.aboutToQuit.connect(professional_flow.close)
    engine.rootContext().setContextProperty('app', bridge)
    engine.rootContext().setContextProperty('theme', theme_map('deep'))
    from pro.imaging.provider import PreviewImageProvider
    engine.addImageProvider(PreviewImageProvider.NAME, bridge.image_provider())

    # 生成确认清单（ExportConfirmDialog）的桥：QML 上下文属性 exportConfirm
    from plotting.naming import generate_filename, _sanitize_name
    from pro.bridge.export_confirm import ExportConfirmBridge
    export_confirm = ExportConfirmBridge(
        generate_filename=generate_filename,
        sanitize_name=_sanitize_name,
        parent=engine,
    )
    engine.rootContext().setContextProperty('exportConfirm', export_confirm)

    # 主窗工具（菜单/快速模式/输出目录/配置导入导出/关于/几何保存/异常钩子）
    from services.config import _validate_config_schema
    from pro.bridge.main_window import MainWindowTools
    tools = MainWindowTools(
        services.cfg,
        app_name='LoomGrid Pro',
        version='0.2',
        validate_schema=_validate_config_schema,
        parent=bridge,
    )
    engine.rootContext().setContextProperty('tools', tools)

    engine.load(QUrl.fromLocalFile(QML_MAIN))
    if not engine.rootObjects():
        return 1

    tools.bindWindow(engine.rootObjects()[0])
    tools.install_exception_hook()

    rc = app.exec()
    tools.saveWindowGeometry()
    tools.restore_exception_hook()
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
