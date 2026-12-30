from __future__ import annotations

import logging
import os
import sys
import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import (
    QObject,
    Property,
    QRect,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QDesktopServices,
    QGuiApplication,
    QWindow,
)

from pro.main_support import (
    CJK_WARNING_LOG,
    CJK_WARNING_TEXT,
    CONFIG_RESTORED_TEXT,
    RELAUNCH_FAILED_TEXT,
    RESTORED_STATUS,
    UIPI_SOURCE_TEXT,
    UIPI_WARNING_LOG,
    UIPI_WARNING_TEXT,
    _relaunch_as_normal,
    _uipi_blocks_drop,
    apply_config_candidate,
    build_about_text,
    can_relaunch_as_normal,
    cleanup_temp_files,
    export_config,
    initial_output_dir,
    prepare_output_dir,
    read_config_candidate,
)
from pro.pipeline.generation_report import (
    all_failed_text,
    completion_text,
    failure_text,
)


log = logging.getLogger(__name__)


_GEOMETRY_KEY = "pro_main_window_geometry"


class MainWindowTools(QObject):
    """
    主窗辅助能力。

    不持有 Runner，不持有 PreviewBridge，
    不持有第二份文件列表，不维护另一套处理状态机。
    """

    quickModeChanged = Signal()
    outputDirChanged = Signal()

    logRequested = Signal(str)
    statusRequested = Signal(str)

    informationRequested = Signal(str, str)
    warningRequested = Signal(str, str)
    errorRequested = Signal(str, str)

    importConfirmRequested = Signal(str)
    relaunchConfirmRequested = Signal(str)

    closeRequested = Signal()

    generationDialogRequested = Signal(
        str,
        str,
        str,
        bool,
    )

    fatalException = Signal(str)

    def __init__(
        self,
        config_manager: Any,
        *,
        app_name: str,
        version: str,
        validate_schema: Callable[[Any], bool],
        cjk_font_missing: bool = False,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self._config = config_manager
        self._app_name = app_name
        self._version = version
        self._validate_schema = validate_schema

        self._cjk_font_missing = bool(cjk_font_missing)

        self._quick_mode = bool(
            config_manager.app_set(
                "quick_mode",
                False,
            )
        )

        self._output_dir = initial_output_dir(
            config_manager
        )

        self._pending_import: dict[str, Any] | None = None

        self._window: QWindow | None = None
        self._normal_rect: QRect | None = None
        self._maximized = False

        self._startup_notices_sent = False

        self._previous_exception_hook = None
        self._installed_exception_hook = None

        self.fatalException.connect(
            self._show_fatal_exception
        )

    @Property(str, constant=True)
    def appName(self) -> str:
        return self._app_name

    @Property(str, constant=True)
    def version(self) -> str:
        return self._version

    @Property(str, constant=True)
    def windowTitle(self) -> str:
        return f"{self._app_name} v{self._version}"

    @Property(bool, notify=quickModeChanged)
    def quickMode(self) -> bool:
        return self._quick_mode

    @Property(str, notify=outputDirChanged)
    def outputDir(self) -> str:
        return self._output_dir

    @Slot(bool)
    def setQuickMode(self, enabled: bool) -> None:
        enabled = bool(enabled)

        if enabled == self._quick_mode:
            return

        try:
            self._config.set_app(
                "quick_mode",
                enabled,
            )
        except Exception as exc:
            self.errorRequested.emit(
                "错误",
                f"保存快速模式失败: {exc}",
            )
            return

        self._quick_mode = enabled
        self.quickModeChanged.emit()

    @Slot(str)
    def setOutputDir(self, directory: str) -> None:
        if not directory:
            return

        try:
            self._config.set_app(
                "last_output_dir",
                directory,
            )
        except Exception as exc:
            self.errorRequested.emit(
                "错误",
                f"保存输出目录失败: {exc}",
            )
            return

        if directory == self._output_dir:
            return

        self._output_dir = directory
        self.outputDirChanged.emit()

    @Slot(result=bool)
    def prepareOutput(self) -> bool:
        try:
            prepare_output_dir(self._output_dir)
            return True

        except Exception as exc:
            self.errorRequested.emit(
                "错误",
                f"无法创建输出目录: {exc}",
            )
            return False

    @Slot()
    def openOutput(self) -> None:
        self.openDirectory(
            self._output_dir
        )

    @Slot(str)
    def openDirectory(self, directory: str) -> None:
        if not os.path.isdir(directory):
            self.informationRequested.emit(
                "提示",
                "输出目录尚不存在，生成图表后将自动创建。",
            )
            return

        try:
            opened = QDesktopServices.openUrl(
                QUrl.fromLocalFile(
                    os.path.abspath(directory)
                )
            )

            if not opened:
                raise OSError("系统未能打开该文件夹")

        except Exception as exc:
            self.warningRequested.emit(
                "错误",
                f"无法打开文件夹: {exc}",
            )

    @Slot(str)
    def openReport(self, report_path: str) -> None:
        if not report_path:
            return

        if not os.path.isfile(report_path):
            self.warningRequested.emit(
                "错误",
                "报告文件不存在或已被移动。",
            )
            return

        try:
            opened = QDesktopServices.openUrl(
                QUrl.fromLocalFile(
                    os.path.abspath(report_path)
                )
            )

            if not opened:
                raise OSError("系统未能打开该报告")

        except Exception as exc:
            self.warningRequested.emit(
                "错误",
                f"无法打开报告: {exc}",
            )

    @Slot()
    def copyOutput(self) -> None:
        self.copyDirectory(
            self._output_dir
        )

    @Slot(str)
    def copyDirectory(self, directory: str) -> None:
        try:
            QGuiApplication.clipboard().setText(directory)

            self.informationRequested.emit(
                "已复制",
                f"路径已复制到剪贴板:\n{directory}",
            )

        except Exception as exc:
            self.warningRequested.emit(
                "错误",
                f"复制路径失败: {exc}",
            )

    @staticmethod
    def _local_path(url: QUrl) -> str:
        if not url.isLocalFile():
            raise ValueError("请选择本地文件。")

        path = url.toLocalFile()

        if not path:
            raise ValueError("未选择有效文件。")

        return path

    @Slot(QUrl)
    def requestImportConfig(self, url: QUrl) -> None:
        if self._pending_import is not None:
            self.warningRequested.emit(
                "提示",
                "已有待确认的配置导入操作。",
            )
            return

        try:
            path = self._local_path(url)

            candidate = read_config_candidate(
                path,
                self._validate_schema,
            )

        except Exception as exc:
            self.errorRequested.emit(
                "错误",
                f"导入失败: {exc}",
            )
            return

        self._pending_import = candidate

        self.importConfirmRequested.emit(
            "导入将覆盖当前配置，继续？"
        )

    @Slot(bool)
    def resolveImportConfig(
        self,
        accepted: bool,
    ) -> None:
        candidate = self._pending_import
        self._pending_import = None

        if not accepted or candidate is None:
            return

        try:
            apply_config_candidate(
                self._config,
                candidate,
            )

        except Exception as exc:
            log.exception("配置导入失败")

            self.errorRequested.emit(
                "错误",
                f"导入失败: {exc}",
            )
            return

        # 导入的配置里 quick_mode 会紧跟生效（AppBridge._start 每批重读 cfg），
        # 但界面 _quick_mode 只在 setQuickMode 里改 → 显示与实际相反（verify-11-14-p1 #12）。
        new_quick = bool(self._config.app_set("quick_mode", False))
        if new_quick != self._quick_mode:
            self._quick_mode = new_quick
            self.quickModeChanged.emit()

        self.informationRequested.emit(
            "完成",
            "配置已导入。省份、分时策略与显示设置需重启程序后全部生效。",
        )

    @Slot(QUrl)
    def exportConfig(self, url: QUrl) -> None:
        try:
            path = self._local_path(url)

            export_config(
                self._config,
                path,
            )

        except Exception as exc:
            log.exception("配置导出失败")

            self.errorRequested.emit(
                "错误",
                f"导出失败: {exc}",
            )
            return

        self.informationRequested.emit(
            "完成",
            "配置已导出",
        )

    @Slot()
    def showAbout(self) -> None:
        self.informationRequested.emit(
            "关于",
            build_about_text(
                self._app_name,
                self._version,
            ),
        )

    @Slot()
    def showWelcome(self) -> None:
        self.informationRequested.emit(
            f"欢迎 — {self.windowTitle}",
            (
                f"{self.windowTitle}\n\n"
                "本工具适用于批量生成负荷曲线图表，\n"
                "并支持专业储能分析。\n\n"
                "请先添加 Excel/CSV 文件开始。"
            ),
        )

    @Slot()
    def startupNotices(self) -> None:
        if self._startup_notices_sent:
            return

        self._startup_notices_sent = True

        cleanup_temp_files(self._output_dir)

        self.logRequested.emit(
            "程序启动，等待操作..."
        )

        if self._cjk_font_missing:
            self.logRequested.emit(
                CJK_WARNING_LOG
            )

            QTimer.singleShot(
                600,
                self._show_font_warning,
            )

        if getattr(
            self._config,
            "restored_from_backup",
            False,
        ):
            self.statusRequested.emit(
                RESTORED_STATUS
            )

            QTimer.singleShot(
                500,
                self._show_config_restored,
            )

        if _uipi_blocks_drop():
            self.logRequested.emit(
                UIPI_WARNING_LOG
            )

            if can_relaunch_as_normal():
                self.relaunchConfirmRequested.emit(
                    UIPI_WARNING_TEXT
                )
            else:
                self.informationRequested.emit(
                    "管理员权限会限制拖放",
                    UIPI_WARNING_TEXT + UIPI_SOURCE_TEXT,
                )

    @Slot()
    def _show_font_warning(self) -> None:
        self.warningRequested.emit(
            "缺少中文字体",
            CJK_WARNING_TEXT,
        )

    @Slot()
    def _show_config_restored(self) -> None:
        self.warningRequested.emit(
            "配置恢复",
            CONFIG_RESTORED_TEXT,
        )

    @Slot(bool)
    def resolveRelaunch(
        self,
        accepted: bool,
    ) -> None:
        if not accepted:
            return

        if _relaunch_as_normal():
            self.logRequested.emit(
                "已请求以普通权限重启，本窗口即将关闭…"
            )

            QTimer.singleShot(
                300,
                self.closeRequested.emit,
            )
            return

        self.warningRequested.emit(
            "重启失败",
            RELAUNCH_FAILED_TEXT,
        )

    def install_exception_hook(self) -> None:
        if self._installed_exception_hook is not None:
            return

        self._previous_exception_hook = sys.excepthook

        def hook(
            exc_type,
            exc_value,
            exc_tb,
        ) -> None:
            if issubclass(exc_type, KeyboardInterrupt):
                previous = self._previous_exception_hook

                if previous is not None:
                    previous(
                        exc_type,
                        exc_value,
                        exc_tb,
                    )
                return

            detail = "".join(
                traceback.format_exception(
                    exc_type,
                    exc_value,
                    exc_tb,
                )
            )

            log.critical(
                "GUI异常:\n%s",
                detail,
            )

            try:
                self.fatalException.emit(detail)

            except RuntimeError:
                previous = self._previous_exception_hook

                if previous is not None:
                    previous(
                        exc_type,
                        exc_value,
                        exc_tb,
                    )

        self._installed_exception_hook = hook
        sys.excepthook = hook

    def restore_exception_hook(self) -> None:
        if (
            self._installed_exception_hook is not None
            and sys.excepthook is self._installed_exception_hook
            and self._previous_exception_hook is not None
        ):
            sys.excepthook = self._previous_exception_hook

        self._installed_exception_hook = None
        self._previous_exception_hook = None

    @Slot(str)
    def _show_fatal_exception(
        self,
        detail: str,
    ) -> None:
        self.errorRequested.emit(
            "致命错误",
            (
                "程序遇到未处理异常:\n"
                f"{detail}\n"
                "建议重启程序。"
            ),
        )

    @Slot(QObject)
    def bindWindow(
        self,
        window: QObject,
    ) -> None:
        if not isinstance(window, QWindow):
            raise TypeError(
                "bindWindow 需要 QWindow 或 ApplicationWindow"
            )

        if self._window is window:
            return

        if self._window is not None:
            raise RuntimeError(
                "主窗口已经绑定"
            )

        self._window = window

        self._restore_geometry()

        window.xChanged.connect(
            self._remember_normal_geometry
        )
        window.yChanged.connect(
            self._remember_normal_geometry
        )
        window.widthChanged.connect(
            self._remember_normal_geometry
        )
        window.heightChanged.connect(
            self._remember_normal_geometry
        )
        window.visibilityChanged.connect(
            self._visibility_changed
        )

        self._remember_normal_geometry()

    def _restore_geometry(self) -> None:
        window = self._window

        if window is None:
            return

        value = self._config.app_set(
            _GEOMETRY_KEY,
            None,
        )

        if not isinstance(value, dict):
            window.resize(900, 600)
            return

        try:
            width = max(
                900,
                int(value["width"]),
            )
            height = max(
                600,
                int(value["height"]),
            )

            rect = QRect(
                int(value["x"]),
                int(value["y"]),
                width,
                height,
            )

        except (KeyError, TypeError, ValueError, OverflowError):
            window.resize(900, 600)
            return

        screens = QGuiApplication.screens()

        visible = any(
            screen.availableGeometry().intersects(rect)
            for screen in screens
        )

        if not visible:
            screen = QGuiApplication.primaryScreen()

            if screen is not None:
                available = screen.availableGeometry()

                rect.moveCenter(
                    available.center()
                )

        self._normal_rect = QRect(rect)

        window.setGeometry(rect)

        if value.get("maximized", False):
            self._maximized = True
            window.showMaximized()

    def _remember_normal_geometry(
        self,
        *_args,
    ) -> None:
        window = self._window

        if window is None:
            return

        if window.visibility() != QWindow.Visibility.Windowed:
            return

        rect = window.geometry()

        if rect.width() < 900 or rect.height() < 600:
            return

        self._normal_rect = QRect(rect)

    def _visibility_changed(
        self,
        visibility,
    ) -> None:
        if visibility == QWindow.Visibility.Maximized:
            self._maximized = True

        elif visibility == QWindow.Visibility.Windowed:
            self._maximized = False
            self._remember_normal_geometry()

    @Slot()
    def saveWindowGeometry(self) -> None:
        self._remember_normal_geometry()

        rect = self._normal_rect

        if rect is None:
            return

        self._config.set_app(
            _GEOMETRY_KEY,
            {
                "x": rect.x(),
                "y": rect.y(),
                "width": rect.width(),
                "height": rect.height(),
                "maximized": self._maximized,
            },
        )

    def notify_generation_finished(
        self,
        *,
        paths: list[str],
        failed: list[Any],
        output_dir: str,
        report_path: str | None,
        can_return_preview: bool,
    ) -> None:
        """
        由 GUI 线程调用。

        报告文件应在调用本方法之前生成完成。
        """
        self.setOutputDir(output_dir)

        if paths:
            self.logRequested.emit(
                f"成功生成 {len(paths)} 张图表"
            )

        if failed:
            self.logRequested.emit(
                f"失败 {len(failed)} 项"
            )
            # GPT 完成页设计：失败明细并进完成窗 message，不再另弹一条 warning（避免连续弹两窗）。

        if (
            paths
            and self._config.app_set(
                "auto_open_dir",
                True,
            )
        ):
            try:
                opened = QDesktopServices.openUrl(
                    QUrl.fromLocalFile(
                        os.path.abspath(output_dir)
                    )
                )

                if not opened:
                    raise OSError(
                        "系统未能打开输出目录"
                    )

            except Exception as exc:
                self.logRequested.emit(
                    f"无法打开输出目录: {exc}"
                )

        if paths:
            self.statusRequested.emit(
                f"完成，已生成 {len(paths)} 张图表至 {output_dir}"
            )
            message = completion_text(
                output_dir,
                len(paths),
                report_path,
            )
            if failed:
                message += f"\n\n失败 {len(failed)} 项\n{failure_text(failed)}"
        elif failed:
            self.statusRequested.emit(
                f"生成失败：{len(failed)} 项失败，未生成图表"
            )
            message = all_failed_text(output_dir, failed)
        else:
            self.statusRequested.emit("未生成任何图表")
            message = "未生成任何图表。"

        self.generationDialogRequested.emit(
            message,
            output_dir,
            report_path or "",
            can_return_preview,
        )
