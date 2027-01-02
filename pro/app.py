# -*- coding: utf-8 -*-
"""LoomGrid Pro 入口（ADR-0001 §D3：pro/app.py）。

    python -m pro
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


def _cjk_font_missing() -> bool:
    """Return True when plotting.fonts detected no usable CJK font.

    ``_get_cached_font()`` runs detection on first use and updates
    ``plotting.fonts.CJK_FONT_MISSING``.  Reading that flag is the real
    signal: when no font is found ``_find_cjk_font()`` still returns the
    ``'DejaVu Sans'`` fallback, so ``not bool(_find_cjk_font())`` was never
    true and the startup warning was unreachable.
    """
    try:
        from plotting import fonts
        fonts._get_cached_font()
        return bool(fonts.CJK_FONT_MISSING)
    except Exception:
        return False


def main(argv=None):
    # 冻结包里 multiprocessing spawn 的 worker 会重新跑本入口：
    # 必须最先把 `--multiprocessing-fork` 参数交给 freeze_support()（PyInstaller rth 钩子会接管并 exit）。
    from multiprocessing import freeze_support
    freeze_support()

    # 冻结包端到端自测：LoomGrid-Pro.exe --e2e-pro（或 LOOMGRID_E2E=pro）
    from lgui.e2e_hook import wants_e2e, run_e2e
    if wants_e2e(argv) == 'pro':
        return run_e2e(list(sys.argv if argv is None else argv), 'pro')

    # Qt Quick Controls 的统一基础样式（默认平台样式会跟 palette 打架）
    os.environ.setdefault('QT_QUICK_CONTROLS_STYLE', 'Basic')

    # 管理员身份下 Windows 拖放会被 UIPI 拦（Fusion 的 _uipi_blocks_drop）：
    # 打包版自动以普通权限重启；非打包环境只忽略。
    from pro import main_support
    if main_support._uipi_blocks_drop() and main_support.can_relaunch_as_normal():
        if main_support._relaunch_as_normal():
            return 0

    # 依赖自检（可选依赖缺失只提示，不阻断启动）
    try:
        missing = main_support.missing_modules(
            ('scipy', 'chardet', 'chinese_calendar', 'psutil')
        )
        if missing:
            print('[依赖自检] 缺失可选依赖: ' + ', '.join(missing), file=sys.stderr)
    except Exception as exc:
        log.debug("依赖自检失败：%s", exc)

    from lgui.theme import theme_map
    from pro.bridge.preview_app import PreviewAppBridge

    argv = list(sys.argv if argv is None else argv)
    app = QGuiApplication(argv)
    from lgui.i18n import install_translator
    install_translator(app)   # translations/loomgrid_<lang>.qm（没有就退回 qsTr 源文）
    app.setApplicationName('LoomGrid Pro')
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
    # 退出时取消预览渲染/辅助任务（以前只有 tests/tools 调，正式退出不清理；v0.6.1 P-13）
    app.aboutToQuit.connect(bridge.shutdown_preview)

    # 主窗口关闭 = 退出应用，直接 exit(0)。
    # Qt 6.11 的自动退出是「lastWindowClosed → post QEvent::Quit → QGuiApplication::event()
    # 把所有还持平台句柄的顶层窗口逐个 close()」；任何一个窗口的 onClosing 设
    # close.accepted=false（QML 常见的「关闭=取消」写法）就会把整个 Quit 事件 ignore 掉，
    # app.exec() 永不返回。实证 2026-12-27：Pro 走完流程后关主窗进程驻留
    # （ExportConfirmDialog 无条件拒绝关闭；空启动则正常退出）。
    # lastWindowClosed 只在最后一个 primary 窗口关闭时发一次，直接退出不经过广播。
    app.lastWindowClosed.connect(lambda: app.exit(0))

    engine.rootContext().setContextProperty('app', bridge)
    # themeName 已在 AppBridge 构造时按 ui_theme 偏好（system/light/deep）解析。
    engine.rootContext().setContextProperty(
        'theme',
        theme_map(
            bridge.themeName,
            False,
            getattr(bridge, 'paletteName', 'obsidian'),
        ),
    )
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
    # P-12：把「缺中文字体」真实传进去（旧：cjk_font_missing 从未传、恒 False，启动告警不可达）
    _cjk_missing = _cjk_font_missing()
    tools = MainWindowTools(
        services.cfg,
        app_name='LoomGrid Pro',
        version='1.0 Beta',
        validate_schema=_validate_config_schema,
        cjk_font_missing=_cjk_missing,
        parent=bridge,
    )
    engine.rootContext().setContextProperty('tools', tools)

    # 完成页：app.finished → tools.notify_generation_finished（之前无人调用 → 完成通知/失败明细死代码）
    bridge.finished.connect(
        lambda result: tools.notify_generation_finished(
            paths=list(result.get("paths") or []),
            failed=list(result.get("failed") or []),
            output_dir=str(result.get("output_dir") or ""),
            report_path=result.get("report") or None,
            can_return_preview=False,
        )
    )

    engine.load(QUrl.fromLocalFile(QML_MAIN))
    if not engine.rootObjects():
        return 1

    tools.bindWindow(engine.rootObjects()[0])
    tools.install_exception_hook()
    # 启动清理/字体/配置恢复/UIPI 提示（此前定义却从未调用）
    tools.startupNotices()

    rc = app.exec()
    tools.saveWindowGeometry()
    tools.restore_exception_hook()
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
