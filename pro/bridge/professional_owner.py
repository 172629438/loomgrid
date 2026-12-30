from __future__ import annotations

from PySide6.QtCore import QObject, Signal


class ProfessionalOwner(QObject):
    error = Signal(str)

    def __init__(self, services, parent=None):
        super().__init__(parent)

        self.services = services
        self.window = None
        self._opening = False

    def open(self, context):
        if self._opening:
            return

        if self.window is not None and self.window.isVisible():
            self.sync(context)
            self.window.raise_()
            self.window.activateWindow()
            return

        summaries = list(context["summaries"])

        if not summaries:
            self.error.emit("当前资产没有可用分析数据。")
            return

        self._opening = True

        try:
            mode = self.services.choose_professional(
                config_manager=context["config_manager"],
                settings_model=context["settings_model"],
                summaries=summaries,
                current_province=context["province_name"],
                current_idx=context.get("current_idx"),
            )

            if mode is None:
                return

            window = self.services.professional_window(
                mode=mode,
                summaries=summaries,
                provider=context["provider"],
                config_manager=context["config_manager"],
                settings_model=context["settings_model"],
                province_name=context["province_name"],
                plot_options=context["plot_options"],
                global_multiplier=context["global_multiplier"],
            )

            self.window = window

            def release():
                if self.window is window:
                    self.window = None
                window.deleteLater()

            window.closed.connect(release)

            window.show()
            window.raise_()
            window.activateWindow()

        except Exception as exc:
            self.error.emit(f"无法打开专业分析：{exc}")

        finally:
            self._opening = False

    def sync(self, context):
        window = self.window

        if window is None or not window.isVisible():
            return

        window.update_asset_summaries(
            list(context["summaries"]),
            context["province_name"],
            context["plot_options"],
            context["global_multiplier"],
            context.get("settings_model"),
        )

    def close(self):
        flow = getattr(self.services, "_professional_flow", None)

        if flow is not None:
            flow.cancel_chooser()

        window = self.window

        if window is not None:
            window.close()

        self.window = None
