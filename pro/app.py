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

    bridge = PreviewAppBridge()
    engine = QQmlApplicationEngine()
    # attach_engine 要在 load 之前：它注册 image provider（lggrid）。
    bridge.attach_engine(engine)
    engine.rootContext().setContextProperty('app', bridge)
    engine.rootContext().setContextProperty('theme', theme_map('deep'))
    from pro.imaging.provider import PreviewImageProvider
    engine.addImageProvider(PreviewImageProvider.NAME, bridge.image_provider())
    engine.load(QUrl.fromLocalFile(QML_MAIN))
    if not engine.rootObjects():
        return 1
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
