from __future__ import annotations
from typing import Any

import logging
import threading

from PySide6.QtCore import (
    Property, QObject, QRunnable, Qt, QThreadPool, QTimer, Signal, Slot,
)

from pro.model.professional import ProfessionalModel
from pro.model.professional_plot import render_preview


log = logging.getLogger(__name__)


class _PreviewRelay(QObject):
    done = Signal(int, object, str)


class _PreviewTask(QRunnable):
    """后台渲染一张专业分析预览图（matplotlib 不在 GUI 线程）。P-opt-5（v0.6.1）。"""

    def __init__(self, gen, prepared, relay):
        super().__init__()
        self.gen = gen
        self.prepared = prepared
        self.relay = relay
        self.cancelled = threading.Event()

    def run(self):
        image, error = "", ""
        try:
            if not self.cancelled.is_set():
                image = render_preview(self.prepared)
        except Exception as exc:  # noqa: BLE001 - 原样回传给 GUI 线程
            error = str(exc)
        try:
            self.relay.done.emit(self.gen, image, error)
        except RuntimeError:
            pass


class ProfessionalBridge(QObject):
    stateChanged = Signal()
    tablesChanged = Signal()
    previewChanged = Signal()
    simulationChanged = Signal()
    pvChanged = Signal()
    messageChanged = Signal()
    closed = Signal()

    def __init__(self, model: ProfessionalModel, parent=None):
        super().__init__(parent)

        self.model = model
        self._window = None
        self._closed = False
        self._draft = None
        self._pv_multiplier = 1.0
        self._message = ""

        self._state: dict[str, Any] = {}
        self._monthly: dict[str, Any] = {"headers": [], "rows": []}
        self._daily: dict[str, Any] = {"headers": [], "rows": []}
        self._simulation: dict[str, Any] = {}
        self._pv = {
            "headers": [],
            "rows": [],
            "months": [],
            "month": "",
            "summary": "",
        }

        self._preview = {
            "month": "",
            "day": 1,
            "maxDay": 31,
            "source": "",
            "error": "",
            "charge": {},
            "discharge": {},
            "pvEnergy": 0.0,
        }

        self._preview_requested = False

        # P-opt-5：预览渲染的单槽线程池（只保留最新请求，旧代次结果丢弃）
        self._preview_pool = QThreadPool(self)
        self._preview_pool.setMaxThreadCount(1)
        self._preview_relay = _PreviewRelay(self)
        self._preview_relay.done.connect(self._preview_done, Qt.ConnectionType.QueuedConnection)
        self._preview_task = None
        self._preview_gen = 0

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(100)
        self._debounce.timeout.connect(self._recalculate)

        self._sync = QTimer(self)
        self._sync.setInterval(1500)
        self._sync.timeout.connect(self._sync_settings)

        self._signature = self.model.billing_signature()

        self._publish_all()
        self._sync.start()

    @Property("QVariantMap", notify=stateChanged)  # type: ignore[arg-type]
    def state(self):
        return self._state

    @Property("QVariantMap", notify=tablesChanged)  # type: ignore[arg-type]
    def monthly(self):
        return self._monthly

    @Property("QVariantMap", notify=tablesChanged)  # type: ignore[arg-type]
    def daily(self):
        return self._daily

    @Property("QVariantMap", notify=previewChanged)  # type: ignore[arg-type]
    def preview(self):
        return self._preview

    @Property("QVariantMap", notify=simulationChanged)  # type: ignore[arg-type]
    def simulation(self):
        return self._simulation

    @Property("QVariantMap", notify=pvChanged)  # type: ignore[arg-type]
    def pv(self):
        return self._pv

    @Property(str, notify=messageChanged)
    def message(self):
        return self._message

    def attach_window(self, window):
        self._window = window

    def _set_message(self, text):
        text = str(text)

        if text != self._message:
            self._message = text
            self.messageChanged.emit()

    def _error(self, exc):
        log.exception("专业分析操作失败")
        self._set_message(str(exc) or type(exc).__name__)

    def _publish_state(self):
        self._state = self.model.snapshot()
        self.stateChanged.emit()

    def _publish_tables(self):
        self._monthly = self.model.monthly_table()
        self._daily = self.model.daily_table()
        self.tablesChanged.emit()

    def _publish_all(self):
        self._publish_state()
        self._publish_tables()

        if self._preview_requested:
            month = self._preview.get("month", "")

            if month not in self.model.work:
                month = self.model.daily_month

            self.drawPreview(
                month,
                int(self._preview.get("day", 1)),
            )

        if self._pv.get("month"):
            month = self._pv["month"]

            if month not in self.model.work:
                month = next(iter(self.model.months), "")

            self.selectPVMonth(month)

    def _flush(self):
        if self._debounce.isActive():
            self._debounce.stop()
            self.model.recalculate()
            self._signature = self.model.billing_signature()
            self._publish_all()

    def _recalculate(self):
        if self._closed:
            return

        try:
            self.model.recalculate()
            self._signature = self.model.billing_signature()
            self._publish_all()
            self._set_message("")
        except Exception as exc:
            self._error(exc)

    def _sync_settings(self):
        if self._closed:
            return

        try:
            signature = self.model.billing_signature()

            if signature != self._signature:
                self._recalculate()
                return

            cap_text = self.model.capacity_text()

            if cap_text != self._state.get("capacityText"):
                self._publish_state()
        except Exception as exc:
            self._error(exc)

    @Slot(str, "QVariant")
    def setParam(self, name, value):
        if self._closed:
            return

        try:
            self._set_message("")

            if name in self.model.PLAN_PARAMS:
                self._flush()

            self.model.set_param(name, value)

            if name in self.model.SPACE_PARAMS:
                self._publish_state()
                self._debounce.start()
                return

            if name in self.model.PLAN_PARAMS:
                self.model.calculate_capacity(allow_empty=True)
                self._publish_tables()

            self._publish_state()

        except Exception as exc:
            self._error(exc)
            self._publish_state()

    @Slot(str)
    def selectMonth(self, month):
        if month not in self.model.work:
            return

        try:
            self.model.daily_month = month
            self._daily = self.model.daily_table()
            self.tablesChanged.emit()
            self._publish_state()
        except Exception as exc:
            self._error(exc)

    @Slot()
    def calculateCapacity(self):
        try:
            self._flush()
            self.model.calculate_capacity()
            self._publish_state()
            self._set_message("")
        except Exception as exc:
            self._error(exc)

    @Slot()
    def calculateDays(self):
        try:
            self._flush()
            self.model.calculate_days()
            self._publish_state()
            self._set_message("")
        except Exception as exc:
            self._error(exc)

    @Slot(str, int)
    def drawPreview(self, month, day):
        if self._closed:
            return

        self._preview_requested = True

        if not month:
            month = self.model.daily_month

        try:
            if self._debounce.isActive():
                self._debounce.stop()
                self.model.recalculate()
                self._publish_state()
                self._publish_tables()

            from pro.model.professional_plot import prepare_preview

            prepared = prepare_preview(self.model, month, day)
        except Exception as exc:
            log.warning("空间预览失败", exc_info=True)

            self._preview = {
                "month": month,
                "day": max(1, day),
                "maxDay": 31,
                "source": "",
                "error": str(exc),
                "charge": {},
                "discharge": {},
                "pvEnergy": 0.0,
            }

            self.previewChanged.emit()
            return

        # P-opt-5（v0.6.1）：matplotlib 渲染移出 GUI 线程 —— 单槽线程池里只保留最新一次请求，
        # 旧代次的结果在 _preview_done 里按 gen 丢弃。prepare_preview 仍在本线程（读模型）。
        self._preview_gen += 1
        gen = self._preview_gen

        self._preview = {
            "month": prepared["month"],
            "day": prepared["day"],
            "maxDay": prepared["maxDay"],
            "charge": prepared["charge"],
            "discharge": prepared["discharge"],
            "pvEnergy": prepared["pvEnergy"],
            "source": "",
            "error": "",
        }
        self.previewChanged.emit()

        old = self._preview_task
        if old is not None:
            old.cancelled.set()

        task = _PreviewTask(gen, prepared, self._preview_relay)
        self._preview_task = task
        self._preview_pool.start(task)

    @Slot(int, object, str)
    def _preview_done(self, gen, image, error):
        if self._closed or gen != self._preview_gen:
            return  # 过期结果：丢弃（只保留最新一次请求的图）

        self._preview_task = None

        if error:
            self._preview["error"] = error
            self._preview["source"] = ""
        else:
            self._preview["source"] = image or ""
            self._preview["error"] = ""

        self.previewChanged.emit()

    def _publish_simulation(self):
        self._simulation = (
            self._draft.snapshot()
            if self._draft is not None
            else {}
        )

        self.simulationChanged.emit()

    @Slot(result=bool)
    def openSimulation(self):
        try:
            self._flush()
            self._draft = self.model.simulation_draft()
            self._publish_simulation()
            self._set_message("")
            return True
        except Exception as exc:
            self._error(exc)
            return False

    @Slot(str)
    def simulationYear(self, year):
        if self._draft is None:
            return

        try:
            self._draft.select_year(year)
            self._publish_simulation()
            self._set_message("")
        except Exception as exc:
            self._error(exc)

    @Slot(bool)
    def simulationAverage(self, checked):
        if self._draft is None:
            return

        self._draft.set_average(checked)
        self._publish_simulation()

    @Slot(int, int, int)
    def simulationEdit(self, month, strategy, source_index):
        if self._draft is None:
            return

        try:
            self._draft.edit(month, strategy, source_index)
            self._publish_simulation()
        except Exception as exc:
            self._error(exc)

    @Slot()
    def recommendSimulation(self):
        if self._draft is None:
            return

        try:
            self._draft.recommend()
            self._publish_simulation()
            self._set_message("已按季节映射自动推荐源月份。")
        except Exception as exc:
            self._error(exc)

    @Slot(result=bool)
    def applySimulation(self):
        if self._draft is None:
            return False

        try:
            self.model.apply_simulation(self._draft)
            self._draft = None
            self._publish_simulation()
            self._publish_all()
            self._set_message(
                "负荷模拟完成，数据已更新。可点击“恢复原始数据”撤销。"
            )
            return True
        except Exception as exc:
            self._error(exc)
            return False

    @Slot()
    def restoreOriginal(self):
        try:
            self.model.restore_original()
            self._publish_all()
            self._set_message("已恢复为原始数据。")
        except Exception as exc:
            self._error(exc)

    @Slot(result=bool)
    def openPV(self):
        if not self.model.work:
            self._set_message("无可用的光伏返送数据。")
            return False

        try:
            self._flush()

            # 旧版：打开详情时确定倍率，后续切月份仍使用该倍率。
            self._pv_multiplier = self.model.multiplier(
                self.model.daily_month
            )

            month = self.model.months[0]
            self._pv = self.model.pv_table(
                month,
                self._pv_multiplier,
            )
            self.pvChanged.emit()
            self._set_message("")
            return True
        except Exception as exc:
            self._error(exc)
            return False

    @Slot(str)
    def selectPVMonth(self, month):
        try:
            self._pv = self.model.pv_table(
                month,
                self._pv_multiplier,
            )
            self.pvChanged.emit()
        except Exception as exc:
            self._error(exc)

    def update_asset_summaries(
        self,
        new_summaries,
        new_province_name,
        new_plot_options,
        new_global_multiplier,
        settings_model=None,
    ):
        if self._closed:
            return

        self._debounce.stop()

        try:
            self.model.update_asset_summaries(
                new_summaries,
                new_province_name,
                new_plot_options,
                new_global_multiplier,
                settings_model=settings_model,
            )

            self._draft = None
            self._publish_simulation()

            self._pv_multiplier = self.model.multiplier(
                self.model.daily_month
            )

            self._signature = self.model.billing_signature()
            self._publish_all()
            self._set_message("")
        except Exception as exc:
            self._error(exc)

    def show(self):
        if self._window is not None and not self._closed:
            self._window.show()
            self._window.requestActivate()

    def raise_(self):
        if self._window is not None and not self._closed:
            self._window.raise_()

    def activateWindow(self):
        if self._window is not None and not self._closed:
            self._window.requestActivate()

    def isVisible(self):
        return (
            not self._closed
            and self._window is not None
            and self._window.isVisible()
        )

    def close(self):
        if self._closed:
            return

        if self._window is not None:
            self._window.close()
        else:
            self.windowClosing()

    @Slot()
    def requestClose(self):
        self.close()

    @Slot()
    def windowClosing(self):
        if self._closed:
            return

        self._closed = True
        self._debounce.stop()
        self._sync.stop()

        try:
            self.model.save_parameters()

            window = self._window

            if window is not None and self.model.config is not None:
                self.model.config.set_app(
                    "pw_qml_geometry",
                    {
                        "x": window.x(),
                        "y": window.y(),
                        "width": window.width(),
                        "height": window.height(),
                    },
                )
        except Exception:
            log.exception("保存专业窗口参数失败")
        finally:
            self.closed.emit()
