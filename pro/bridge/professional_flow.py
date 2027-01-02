from __future__ import annotations
from typing import Any

from pathlib import Path

from PySide6.QtCore import (
    QObject,
    Property,
    QEventLoop,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine

from pro.model.professional import (
    ProfessionalModel,
    settings_status,
    mode_errors,
)
from .professional import ProfessionalBridge


QML_ROOT = Path(__file__).resolve().parents[1] / "qml"


class ModeBridge(QObject):
    warningChanged = Signal()
    finished = Signal()

    def __init__(
        self,
        config,
        settings,
        summaries,
        province,
        parent=None,
    ):
        super().__init__(parent)

        self._config = config
        self._settings = settings
        self._summaries = list(summaries)
        self._province = province
        self._warning = ""
        self.selected_mode = None
        self.done = False

        self._status = settings_status(
            config,
            settings,
            self._summaries,
            province,
        )

    @Property("QVariantMap", constant=True)  # type: ignore[arg-type]
    def status(self):
        return self._status

    @Property(str, notify=warningChanged)
    def warning(self):
        return self._warning

    @Slot(str)
    def enter(self, mode):
        if self.done:
            return

        status = settings_status(
            self._config,
            self._settings,
            self._summaries,
            self._province,
        )

        errors = mode_errors(mode, status)

        if errors:
            self._warning = "\n".join(errors)
            self.warningChanged.emit()
            return

        self.selected_mode = mode
        self.done = True
        self.finished.emit()

    @Slot()
    def cancel(self):
        if self.done:
            return

        self.done = True
        self.selected_mode = None
        self.finished.emit()


class ProfessionalFlow(QObject):
    def __init__(self, engine: QQmlEngine, parent=None):
        super().__init__(parent or engine)

        self.engine = engine
        self.current: ProfessionalBridge | None = None
        self._chooser = None
        # 保活窗口：CppOwnership 下由应用负责生命周期。window.destroyed 后再删 bridge。
        self._live: dict[int, tuple[Any, Any]] = {}

    def _create(self, filename, bridge):
        url = QUrl.fromLocalFile(str(QML_ROOT / filename))
        component = QQmlComponent(self.engine, url)

        if component.isError():
            raise RuntimeError(
                "\n".join(e.toString() for e in component.errors())
            )

        QQmlEngine.setObjectOwnership(
            bridge,
            QQmlEngine.ObjectOwnership.CppOwnership,
        )

        window = component.createWithInitialProperties({
            "bridge": bridge,
        })

        if window is None:
            raise RuntimeError(
                "\n".join(e.toString() for e in component.errors())
                or f"无法创建 {filename}"
            )

        QQmlEngine.setObjectOwnership(
            window,
            QQmlEngine.ObjectOwnership.CppOwnership,
        )

        # 保住 component：PySide 里局部 QQmlComponent 析构会把刚 create 的窗口一并带走。
        # 用 dict 按 window id 记、window.destroyed 时一起 pop；旧实现往列表里 append
        # 从不清理 → 反复开窗越累越多（verify-11-14-p1 #15）。
        key = id(window)
        self._keep = getattr(self, "_keep", {})
        self._keep[key] = component

        self._live[key] = (window, bridge)

        if bridge.parent() is None:
            bridge.setParent(self)

        def _forget(*_args, k=key):
            self._live.pop(k, None)
            self._keep.pop(k, None)

        window.destroyed.connect(bridge.deleteLater)
        window.destroyed.connect(_forget)

        return window

    def choose(
        self,
        config_manager,
        settings_model,
        summaries,
        current_province,
        current_idx=None,
        parent_window=None,
    ):
        if self._chooser is not None:
            return None

        bridge = ModeBridge(
            config_manager,
            settings_model,
            summaries,
            current_province,
            self,
        )

        self._chooser = bridge
        window = None

        try:
            window = self._create(
                "ProfessionalModeDialog.qml",
                bridge,
            )

            parent_window = (
                parent_window or QGuiApplication.focusWindow()
            )

            if parent_window is not None:
                window.setTransientParent(parent_window)

            loop = QEventLoop()
            bridge.finished.connect(loop.quit)

            window.show()
            window.requestActivate()

            if not bridge.done:
                loop.exec()

            return bridge.selected_mode

        finally:
            self._chooser = None

            if window is not None:
                window.close()
                window.deleteLater()
            # 无论哪条路径都释放 bridge（旧：正常路径只 deleteLater 窗口，
            # 以 flow 为 parent 的 ModeBridge 泄漏；v0.6.1 修 P-10）。
            bridge.deleteLater()

    def cancel_chooser(self):
        if self._chooser is not None:
            self._chooser.cancel()

    def create_window(
        self,
        mode,
        summaries,
        provider,
        config_manager,
        settings_model,
        province_name,
        plot_options,
        global_multiplier,
        parent_window=None,
    ):
        if self.current is not None:
            self.current.close()

        model = ProfessionalModel(
            mode,
            summaries,
            provider,
            config_manager,
            settings_model,
            province_name,
            plot_options,
            global_multiplier,
        )

        bridge = ProfessionalBridge(model, self)

        try:
            window = self._create("ProfessionalWindow.qml", bridge)
        except Exception:
            bridge.windowClosing()
            bridge.deleteLater()
            raise

        bridge.attach_window(window)

        # 专业分析是真正独立的非模态窗口。
        # 不设置 transientParent，保留单独任务栏窗口行为。
        geometry = config_manager.app_set("pw_qml_geometry", None)

        if isinstance(geometry, dict):
            try:
                x = int(geometry["x"])
                y = int(geometry["y"])
                w = max(950, int(geometry["width"]))
                h = max(700, int(geometry["height"]))

                screens = QGuiApplication.screens()
                available = [
                    s.availableGeometry()
                    for s in screens
                ]

                if any(r.contains(x + 40, y + 40) for r in available):
                    window.setGeometry(x, y, w, h)
            except (KeyError, TypeError, ValueError):
                pass

        self.current = bridge

        def release():
            if self.current is bridge:
                self.current = None

            bridge._window = None
            window.deleteLater()

            # Bridge 本身由 PreviewBridge 的引用管理。
            # 不在这里立即 deleteLater，避免旧调用方保留悬空 QObject。

        bridge.closed.connect(release)

        return bridge

    def close(self):
        self.cancel_chooser()

        if self.current is not None:
            self.current.close()
