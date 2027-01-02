
from __future__ import annotations

import copy
import logging
import re
import threading
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

from PySide6.QtCore import (
    QObject,
    Property,
    QRunnable,
    QThreadPool,
    QTimer,
    QUrl,
    Qt,
    Signal,
    Slot,
)

from pro_max.professional.actions import (
    ACTION_LABELS,
    run_action,
)
from pro_max.professional.exports import (
    export_proposal_html,
    export_report,
    export_space_csv,
    proposal_text,
)
from pro_max.professional.model import (
    ProfessionalModel,
    SourceGroup,
    resample_load,
)
from pro_max.professional.presentation import (
    daily_table,
    plain,
    snapshot,
)
from pro_max.professional.services import ProfessionalServices


log = logging.getLogger(__name__)


@dataclass(slots=True)
class ProfessionalInput:
    groups: list[SourceGroup]

    province: str = ""
    periods: dict[str, list] = field(default_factory=dict)

    plot_options: dict[str, Any] = field(default_factory=dict)
    global_multiplier: float = 1.0

    cleaned_data: dict[str, Any] = field(default_factory=dict)

    engine: str = "professional"
    saved_options: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class _JobResult:
    model: ProfessionalModel
    state: dict[str, Any]
    dialog: dict[str, Any] | None = None
    notice: str = ""


class _JobSignals(QObject):
    finished = Signal(int, object)
    failed = Signal(int, str)
    progress = Signal(int, int, int)


def _dialog_month_key(key: Any, item: Any = None) -> str:
    """work_data/work_dict 的键（asset|YYYY-MM）→ 弹窗模型使用的 YYYY-MM。"""
    month = str(getattr(item, "month", "") or "").strip()
    if not month:
        month = str(key or "").strip()
    month = month.rsplit("|", 1)[-1].strip().replace("/", "-")
    match = re.match(r"^(\d{4})-(\d{1,2})", month)
    if match:
        return f"{int(match.group(1)):04d}-{int(match.group(2)):02d}"
    return month


class _Worker(QRunnable):
    def __init__(
        self,
        token: int,
        operation: Callable,
        signals: _JobSignals,
        cancel_event: threading.Event,
    ) -> None:
        super().__init__()

        self.token = token
        self.operation = operation
        self.signals = signals
        self.cancel_event = cancel_event

    def run(self) -> None:
        def progress(current: int, total: int) -> None:
            self.signals.progress.emit(
                self.token,
                int(current),
                int(total),
            )

        try:
            result = self.operation(
                progress,
                self.cancel_event,
            )

            self.signals.finished.emit(
                self.token,
                result,
            )

        except Exception as exc:
            log.exception("专业分析工作任务失败")

            self.signals.failed.emit(
                self.token,
                str(exc) or type(exc).__name__,
            )


class ProfessionalBridge(QObject):
    stateChanged = Signal()
    busyChanged = Signal()
    statusChanged = Signal()
    progressChanged = Signal()
    openedChanged = Signal()

    openRequested = Signal()
    resultReady = Signal("QVariantMap")  # type: ignore[arg-type]
    message = Signal(str, str)

    def __init__(
        self,
        services: ProfessionalServices,
        snapshot_provider: Callable[[str], ProfessionalInput],
        *,
        settings_provider: Callable[[], dict] | None = None,
        save_settings: Callable[[dict], None] | None = None,
        save_panel: Callable[[str, bool], None] | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self._services = services
        self._snapshot_provider = snapshot_provider
        self._settings_provider = settings_provider
        self._save_settings = save_settings
        self._save_panel = save_panel

        self._model = ProfessionalModel("A", services)

        self._opened = False
        self._busy = False
        self._can_cancel = False

        self._status = "等待打开专业分析"
        self._progress = -1

        self._mode = "A"
        self._selected_key = ""

        self._state: dict[str, Any] = {}
        self._last_proposal = ""

        self._pending_options: dict[str, Any] = {}
        self._pending_sync: dict[str, Any] = {}
        self._pending_reload = False
        self._pending_actions: list[tuple[str, dict[str, Any]]] = []

        self._settings_cache: dict[int, dict] = {}

        self._serial = 0
        self._active_token = 0

        self._cancel_event: threading.Event | None = None

        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)

        self._signals = _JobSignals()

        # B8-07：辅助对话框（模式选择 / 模拟配置 / 光伏反馈 / PV 月份匹配）
        from pro_max.bridge.auxiliary import AuxiliaryBridge

        self._auxiliary = AuxiliaryBridge(
            self,
            mode_factory=self._make_mode_dialog,
            simulation_factory=self._make_simulation_dialog,
            feedback_factory=self._make_feedback_dialog,
        )

        # G-13：auxiliary 对话框的 accept 信号要有人接（之前零监听）
        self._auxiliary.simulationAccepted.connect(self._on_simulation_accepted)
        self._auxiliary.modeAccepted.connect(self._on_mode_accepted)
        self._auxiliary.feedbackAccepted.connect(self._on_feedback_accepted)
        self._auxiliary.matchAccepted.connect(self._on_match_accepted)

        self._signals.finished.connect(
            self._on_finished,
            Qt.ConnectionType.QueuedConnection,
        )

        self._signals.failed.connect(
            self._on_failed,
            Qt.ConnectionType.QueuedConnection,
        )

        self._signals.progress.connect(
            self._on_progress,
            Qt.ConnectionType.QueuedConnection,
        )

        self._param_timer = QTimer(self)
        self._param_timer.setSingleShot(True)
        self._param_timer.setInterval(100)
        self._param_timer.timeout.connect(self._flush_parameters)

        self._econ_timer = QTimer(self)
        self._econ_timer.setSingleShot(True)
        self._econ_timer.setInterval(300)
        self._econ_timer.timeout.connect(self._auto_economics)

        self._cap_timer = QTimer(self)
        self._cap_timer.setInterval(1500)
        self._cap_timer.timeout.connect(self.sync_settings)

        self._demand_timer = QTimer(self)
        self._demand_timer.setSingleShot(True)
        self._demand_timer.setInterval(500)
        self._demand_timer.timeout.connect(self._auto_demand)

    @Property("QVariantMap", notify=stateChanged)  # type: ignore[arg-type]
    def state(self) -> dict:
        return self._state

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy

    @Property(bool, notify=busyChanged)
    def canCancel(self) -> bool:
        return self._can_cancel

    @Property(bool, notify=openedChanged)
    def opened(self) -> bool:
        return self._opened

    @Property(str, notify=statusChanged)
    def status(self) -> str:
        return self._status

    @Property(int, notify=progressChanged)
    def progress(self) -> int:
        return self._progress

    def _set_status(self, value: str) -> None:
        if value != self._status:
            self._status = value
            self.statusChanged.emit()

    def _set_progress(self, value: int) -> None:
        if value != self._progress:
            self._progress = value
            self.progressChanged.emit()

    def _set_busy(
        self,
        value: bool,
        *,
        cancellable: bool = False,
    ) -> None:
        self._busy = value
        self._can_cancel = value and cancellable
        self.busyChanged.emit()

    def _warn(self, text: str) -> None:
        self.message.emit("warning", text)

    def _submit(
        self,
        title: str,
        operation: Callable,
        *,
        cancellable: bool = False,
        auto_economics: bool = False,
        auto_demand: bool = False,
    ) -> bool:
        if not self._opened:
            return False

        if self._busy:
            self._warn("正在计算，请等待当前任务完成")
            return False

        self._econ_timer.stop()

        self._serial += 1
        token = self._serial

        self._active_token = token
        self._cancel_event = threading.Event()

        self._job_auto_econ = auto_economics
        self._job_auto_demand = auto_demand

        self._set_status(title)
        self._set_progress(-1)
        self._set_busy(True, cancellable=cancellable)

        worker = _Worker(
            token,
            operation,
            self._signals,
            self._cancel_event,
        )

        self._pool.start(worker)

        return True

    def _submit_model(
        self,
        title: str,
        mutate: Callable,
        *,
        cancellable: bool = False,
        auto_economics: bool = False,
        auto_demand: bool = False,
        accept_pending: bool = True,
    ) -> bool:
        if self._busy or not self._opened:
            if self._busy:
                self._warn("正在计算，请等待当前任务完成")
            return False

        selected = self._selected_key
        source = self._model

        pending = (
            dict(self._pending_options)
            if accept_pending
            else {}
        )

        def operation(progress, cancel):
            candidate = source.fork()

            if pending:
                candidate.options.update(pending)

                if self._requires_recalc(pending):
                    candidate.recalculate()
                else:
                    candidate.economics = {}
                    candidate.report_generated = False

                # 防抖窗口内其他 _submit_model 会提前吃掉 pending → 派生步骤也要跟上
                # （以前只在 _flush_parameters 里做；verify-11-14 P0 #3）
                self._apply_derived_options(candidate, pending)

            result = mutate(
                candidate,
                progress,
                cancel,
            ) or {}

            return _JobResult(
                model=candidate,
                state=snapshot(candidate, selected),
                dialog=result.get("dialog"),
                notice=result.get("notice", ""),
            )

        submitted = self._submit(
            title,
            operation,
            cancellable=cancellable,
            auto_economics=auto_economics,
            auto_demand=auto_demand,
        )

        if submitted and pending:
            self._pending_options.clear()
            self._param_timer.stop()

        return submitted

    @staticmethod
    def _apply_derived_options(candidate, changes) -> None:
        """pending 参数里的派生量（容量模式/估算天数等）——_flush_parameters 与
        _submit_model 的 pending 路径共用。"""
        keys = set(changes)

        if {"capacity_mode", "estimate", "charge_option", "discharge_option"} & keys:
            candidate.calculate_capacity()

        if "config_capacity" in keys:
            candidate.configured = candidate.options.config_capacity > 0

        if {"config_capacity", "target_days", "estimate", "capacity_mode"} & keys:
            candidate.satisfied_days = 0
            candidate.effective_satisfied_days = 0

    @staticmethod
    def _requires_recalc(values: dict) -> bool:
        return bool(set(values) & {
            "engine",
            "rated_power",
            "need_capacity",
            "ignore_negative",
            "transformer_capacity",
            "initial_soc_kwh",
            "dod",
            "net_demand",
        })

    @Slot(int, int, int)
    def _on_progress(
        self,
        token: int,
        current: int,
        total: int,
    ) -> None:
        if token != self._active_token or not self._opened:
            return

        if total > 0:
            self._set_progress(
                max(0, min(100, int(current * 100 / total)))
            )

            self._set_status(f"计算中：{current}/{total}")

    @Slot(int, object)
    def _on_finished(
        self,
        token: int,
        result: _JobResult,
    ) -> None:
        if token != self._active_token or not self._opened:
            return

        cancelled = (
            self._cancel_event is not None
            and self._cancel_event.is_set()
        )

        self._cancel_event = None
        self._active_token = 0
        self._set_busy(False)
        self._set_progress(-1)

        if cancelled:
            self._pending_actions.clear()
            self._set_status("已取消")
        else:
            self._model = result.model
            self._state = result.state
            self._selected_key = self._state.get("selectedKey", "")

            self._settings_cache = {
                item.index: {
                    "billing": copy.deepcopy(item.billing),
                    "multiplier": item.multiplier,
                }
                for item in self._model.monthly_data.values()
            }

            self.stateChanged.emit()

            self._set_status(result.notice or "就绪")

            if result.dialog:
                if result.dialog.get("kind") == "proposal":
                    self._last_proposal = result.dialog["text"]

                self.resultReady.emit(plain(result.dialog))

        if self._pending_reload:
            self._pending_reload = False
            self.reload()
            return

        if self._pending_sync:
            self._flush_sync()
            return

        if self._pending_options:
            self._param_timer.start()
            return

        if not cancelled and self._pending_actions:
            auto_demand_after = self._job_auto_demand
            if self._start_pending_action():
                if auto_demand_after and self._busy:
                    # reload 的需量统计没来得及启动：动作进行中/完成后补上
                    self._demand_timer.start()
                return

        if not cancelled and self._job_auto_econ:
            self._econ_timer.start()

        if not cancelled and self._job_auto_demand:
            self._demand_timer.start()

    @Slot(int, str)
    def _on_failed(
        self,
        token: int,
        error: str,
    ) -> None:
        if token != self._active_token or not self._opened:
            return

        self._active_token = 0
        self._cancel_event = None
        self._pending_actions.clear()

        self._set_busy(False)
        self._set_progress(-1)
        self._set_status("计算失败")

        self.message.emit("error", error)

        if self._pending_reload:
            self._pending_reload = False
            self.reload()

        elif self._pending_sync:
            self._flush_sync()

        elif self._pending_options:
            self._param_timer.start()

    @Slot(str)
    def open(self, mode: str, pending_action: dict | None = None) -> None:
        if mode not in {"A", "B", "C"}:
            self._warn("专业模式必须是 A、B 或 C")
            return

        if self._busy:
            self._warn("正在计算，请稍后重新打开")
            return

        if self._opened:
            self.closeWorkspace()

        self._mode = mode
        self._selected_key = ""

        self._model = ProfessionalModel(mode, self._services)
        self._state = {}
        self._last_proposal = ""
        self._pending_actions = []
        queued = self._normalise_pending_action(pending_action)
        if queued is not None:
            self._pending_actions.append(queued)

        self._opened = True

        self.openedChanged.emit()
        self.stateChanged.emit()
        self.openRequested.emit()

        self._cap_timer.start()
        self.reload()

        # reload 没提交（例如预览快照读取失败，已 message error）→ 不执行排队动作
        if self._pending_actions and not self._busy:
            self._pending_actions = []

    @staticmethod
    def _normalise_pending_action(value) -> tuple[str, dict[str, Any]] | None:
        if not value:
            return None
        if isinstance(value, dict):
            name = str(value.get("name") or "").strip()
            payload = value.get("payload") or {}
        elif isinstance(value, (tuple, list)):
            name = str(value[0] if value else "").strip()
            payload = value[1] if len(value) > 1 else {}
        else:
            return None
        if not name:
            return None
        return name, copy.deepcopy(dict(payload or {}))

    @Slot()
    def reload(self) -> None:
        if not self._opened:
            return

        if self._busy:
            self._pending_reload = True
            return

        try:
            # 必须在 GUI 线程读取 Preview / Settings / ConfigManager。
            data = self._snapshot_provider(self._mode)

            if not isinstance(data, ProfessionalInput):
                raise TypeError(
                    "snapshot_provider 必须返回 ProfessionalInput"
                )

        except Exception as exc:
            self._set_status("读取预览数据失败")
            self.message.emit("error", str(exc))
            return

        mode = self._mode
        services = self._services

        def operation(progress, cancel):
            candidate = ProfessionalModel(mode, services)

            options = dict(data.saved_options)
            options["engine"] = data.engine

            if options:
                candidate.options.update(options)

            if "pv_city" not in options:
                candidate.options.pv_city = (
                    services.province_default_city.get(
                        data.province,
                        "杭州",
                    )
                )

            candidate.load(
                data.groups,
                province=data.province,
                periods=data.periods,
                plot_options=data.plot_options,
                global_multiplier=data.global_multiplier,
                cleaned_data=data.cleaned_data,
            )

            progress(1, 2)

            if not cancel.is_set():
                candidate.recalculate()

            progress(2, 2)

            return _JobResult(
                model=candidate,
                state=snapshot(candidate),
                notice="专业分析数据已加载",
            )

        self._submit(
            "正在加载专业分析数据…",
            operation,
            auto_demand=True,
        )

    @Slot()
    def closeWorkspace(self) -> None:
        if not self._opened:
            return

        self._param_timer.stop()
        self._econ_timer.stop()
        self._cap_timer.stop()
        self._demand_timer.stop()

        if self._cancel_event is not None:
            self._cancel_event.set()

        # 已运行的不可取消服务可以稍后返回，
        # 通过 token 丢弃其过期结果。
        self._active_token = 0
        self._serial += 1

        self._pending_sync.clear()
        self._pending_reload = False
        self._pending_actions.clear()

        if self._save_settings:
            try:
                options = copy.copy(self._model.options)

                if self._pending_options:
                    options.update(self._pending_options)

                self._save_settings(options.to_dict())

            except Exception:
                log.exception("保存专业分析设置失败")

        self._pending_options.clear()

        self._opened = False
        self._set_busy(False)
        self._set_progress(-1)

        self.openedChanged.emit()

    @Slot(str, "QVariant")
    def setParameter(self, key: str, value: Any) -> None:
        if not self._opened:
            return

        if self._busy:
            self._warn("计算期间不能修改参数")
            return

        if key == "engine":
            self.switchEngine(str(value))
            return

        try:
            options = copy.copy(self._model.options)
            options.update({
                **self._pending_options,
                key: value,
            })

        except (ValueError, TypeError) as exc:
            self._warn(str(exc))
            self.stateChanged.emit()
            return

        self._pending_options[key] = value

        # 乐观显示输入值，计算结果仍在 Worker 成功后原子提交。
        self._state = {
            **self._state,
            "options": options.to_dict(),
        }

        self.stateChanged.emit()
        self._param_timer.start()

    @Slot()
    def _flush_parameters(self) -> None:
        if not self._opened or not self._pending_options:
            return

        if self._busy:
            return

        # pending 的应用/派生都已收进 _submit_model 的 pending 路径
        # （_apply_derived_options）；这里只需触发一次提交。
        self._submit_model(
            "正在更新参数…",
            lambda candidate, progress, cancel: None,
            auto_economics=True,
        )

    @Slot("QVariantList")
    def setMonths(self, months: list) -> None:
        def update(candidate, progress, cancel):
            candidate.set_months(months)
            candidate.recalculate()

        self._submit_model(
            "正在更新测算月份…",
            update,
            auto_economics=True,
        )

    @Slot(str)
    def selectMonth(self, key: str) -> None:
        if self._busy:
            return

        item = self._model.work_data().get(key)

        if item is None:
            return

        self._selected_key = key

        billing = item.billing or {}

        self._state = {
            **self._state,
            "selectedKey": key,
            "daily": daily_table(self._model, key),
            "capacityLine": float(billing.get("value") or 0),
        }

        self.stateChanged.emit()

    @Slot(str)
    def switchEngine(self, engine: str) -> None:
        if engine not in {"basic", "professional"}:
            self._warn("未知分析引擎")
            return

        if self._busy:
            self._warn("计算进行中，不能切换分析引擎")
            return

        if engine == self._model.options.engine:
            return

        def change(candidate, progress, cancel):
            candidate.options.update({"engine": engine})
            candidate.recalculate()

        self._submit_model(
            "正在切换分析引擎…",
            change,
            auto_economics=True,
        )

    @Slot(str)
    def switchScenario(self, name: str) -> None:
        def change(candidate, progress, cancel):
            candidate.switch_scenario(name)
            candidate.recalculate()

        self._submit_model(
            "正在切换场景…",
            change,
            auto_economics=True,
        )

    @Slot()
    def recalculate(self) -> None:
        def calculate(candidate, progress, cancel):
            candidate.recalculate()

        self._submit_model(
            "正在计算充放电空间…",
            calculate,
            auto_economics=True,
        )

    @Slot()
    def calculateCapacity(self) -> None:
        def calculate(candidate, progress, cancel):
            candidate.calculate_capacity()

        self._submit_model(
            "正在反推配置容量…",
            calculate,
            auto_economics=True,
        )

    @Slot()
    def calculateDays(self) -> None:
        def calculate(candidate, progress, cancel):
            candidate.calculate_days()

        self._submit_model(
            "正在计算满足天数…",
            calculate,
            auto_economics=True,
        )

    @Slot()
    def updateEconomics(self) -> None:
        def calculate(candidate, progress, cancel):
            candidate.update_economics()

        self._submit_model(
            "正在计算经济指标…",
            calculate,
        )

    @Slot()
    def _auto_economics(self) -> None:
        if (
            not self._opened
            or self._services.economic_summary is None
        ):
            return

        if self._busy:
            self._econ_timer.start()
            return

        if self._model.spaces:
            self.updateEconomics()

    @Slot()
    def _auto_demand(self) -> None:
        if (
            not self._opened
            or self._services.demand_summary is None
        ):
            return

        if self._busy:
            self._demand_timer.start()
            return

        def calculate(candidate, progress, cancel):
            candidate.demand = (
                candidate.services.demand_summary(candidate) or {}
            )

        self._submit_model(
            "正在统计需量…",
            calculate,
        )

    @Slot()
    def applyPv(self) -> None:
        def apply(candidate, progress, cancel):
            candidate.apply_pv()
            candidate.recalculate()

            return {
                "notice": (
                    "光伏已应用"
                    if candidate.pv_profile
                    else "光伏已禁用"
                )
            }

        self._submit_model(
            "正在应用光伏…",
            apply,
            auto_economics=True,
        )

    @Slot()
    def runFullFlow(self) -> None:
        def calculate(candidate, progress, cancel):
            candidate.recalculate()
            progress(1, 3)

            if cancel.is_set():
                return

            candidate.calculate_capacity()
            progress(2, 3)

            if cancel.is_set():
                return

            candidate.update_economics()
            progress(3, 3)

            scale = candidate.system_scale()

            from pro_max.professional.presentation import economic_text

            return {
                "notice": "全流程已完成",
                "dialog": {
                    "title": "一键全流程",
                    "text": (
                        f"推荐配置："
                        f"{candidate.options.config_capacity:.3f} kWh\n"
                        f"单柜数量：{scale['units']} 台\n\n"
                        f"{economic_text(candidate.economics)}\n\n"
                        "下一步：生成方案建议书或导出报告。"
                    ),
                },
            }

        self._submit_model(
            "正在执行一键全流程…",
            calculate,
            cancellable=True,
        )

    @Slot(str, "QVariantMap")
    def runAction(self, name: str, payload: dict) -> None:
        if name not in ACTION_LABELS:
            self._warn(f"未知操作：{name}")
            return

        payload = copy.deepcopy(payload or {})

        if not self._opened:
            return

        if self._busy:
            # P1-5：打开/重载/参数刷新尚未结束时提交的动作排队，
            # 当前任务收尾后由 _on_finished 自动执行，不再撞 busy 被丢弃。
            self._pending_actions.append((name, payload))
            return

        self._execute_action(name, payload)

    def _execute_action(self, name: str, payload: dict[str, Any]) -> None:
        def calculate(candidate, progress, cancel):
            result = run_action(
                candidate,
                name,
                payload,
                progress,
                cancel,
            )

            return {"dialog": result}

        self._submit_model(
            f"正在执行{ACTION_LABELS[name]}…",
            calculate,
            cancellable=name == "monteCarlo",
        )

    def _start_pending_action(self) -> bool:
        while self._pending_actions and self._opened and not self._busy:
            name, payload = self._pending_actions.pop(0)
            if name not in ACTION_LABELS:
                self._warn(f"未知操作：{name}")
                continue
            self._execute_action(name, payload)
            return True

        return False

    @Slot()
    def cancel(self) -> None:
        if self._can_cancel and self._cancel_event is not None:
            self._cancel_event.set()
            self._set_status("正在取消…")

    @Slot(str, QUrl)
    def exportFile(self, kind: str, url: QUrl) -> None:
        if not url.isLocalFile():
            self._warn("请选择本地文件路径")
            return

        path = url.toLocalFile()
        proposal = self._last_proposal

        def export(candidate, progress, cancel):
            if kind == "space":
                export_space_csv(candidate, path)

            elif kind == "report":
                export_report(candidate, path)

            elif kind == "proposal":
                if not proposal:
                    raise ValueError("请先生成建议书")

                export_proposal_html(proposal, path)

            else:
                raise ValueError(f"未知导出类型：{kind}")

            if kind in {"report", "proposal"}:
                candidate.report_generated = True

            return {"notice": f"已导出：{path}"}

        self._submit_model(
            "正在导出文件…",
            export,
        )

    @Slot("QVariantList")
    def generateProposal(self, chapters: list) -> None:
        def generate(candidate, progress, cancel):
            if (
                "econ" in chapters
                and candidate.services.economic_summary
                and not candidate.economics
            ):
                candidate.update_economics()

            text = proposal_text(candidate, chapters)
            candidate.report_generated = True

            return {
                "dialog": {
                    "kind": "proposal",
                    "title": "储能配置方案建议书",
                    "text": text,
                },
            }

        self._submit_model(
            "正在生成方案建议书…",
            generate,
        )

    @Slot(str, bool)
    def savePanel(self, name: str, expanded: bool) -> None:
        if self._save_panel:
            try:
                self._save_panel(name, expanded)
            except Exception:
                log.exception("保存折叠面板状态失败")

    @Slot()
    def sync_settings(self) -> None:
        if (
            not self._opened
            or self._busy
            or self._pending_options
            or self._settings_provider is None
            or not self._model.monthly_data
        ):
            return

        try:
            values = self._settings_provider()

            relevant = {
                index: {
                    "billing": data.get("billing"),
                    "multiplier": data.get("multiplier"),
                }
                for index, data in values.items()
                if index in self._settings_cache
            }

            if not relevant:
                return

            if all(
                self._settings_cache.get(index) == value
                for index, value in relevant.items()
            ):
                return

            self._pending_sync["settings"] = copy.deepcopy(relevant)
            self._flush_sync()

        except Exception:
            log.exception("同步容量线失败")

    def _flush_sync(self) -> None:
        if self._busy or not self._opened:
            return

        changes = self._pending_sync
        self._pending_sync = {}

        def update(candidate, progress, cancel):
            if "settings" in changes:
                candidate.set_settings(changes["settings"])

            if "cleaned" in changes:
                candidate.set_cleaned_data(changes["cleaned"])

            if "plot_options" in changes:
                candidate.plot_options.update(
                    changes["plot_options"]
                )

            if "multiplier" in changes:
                candidate.global_multiplier = float(
                    changes["multiplier"]
                )

            candidate.recalculate()

        self._submit_model(
            "正在同步预览参数…",
            update,
            auto_economics=True,
        )

    def update_fit_settings(self, options: dict) -> None:
        self._pending_sync["plot_options"] = copy.deepcopy(options)
        self._flush_sync()

    def set_cleaned_data(self, cleaned: dict) -> None:
        self._pending_sync["cleaned"] = copy.deepcopy(cleaned)
        self._flush_sync()

    def set_global_multiplier(self, value: float) -> None:
        self._pending_sync["multiplier"] = float(value)
        self._flush_sync()

    def update_asset_summaries(self) -> None:
        # Preview 侧更新自身状态后再调用。
        self.reload()


    # ---------- B8-07 auxiliary ----------

    def _on_mode_accepted(self, mode) -> None:
        """G-13：ProfessionalModeDialog 选定模式 → 用该模式打开专业分析窗口。"""
        if str(mode) in ("A", "B", "C"):
            try:
                self.open(str(mode))
            except Exception:
                log.exception("按模式 %s 打开专业分析窗口失败", mode)

    def _on_feedback_accepted(self) -> None:
        """G-13：PVFeedbackDialog 确认（只读浏览）→ 刷一下状态。"""
        self.stateChanged.emit()

    def _on_match_accepted(self, result) -> None:
        """G-13：PVMonthMatchDialog 确认 → 用之前存的 PV 数据 set_pv_profile。"""
        data = getattr(self, "_pv_import", None)
        model = getattr(self, "_model", None)
        if model is None or not data:
            return
        try:
            from pro_max.professional.actions_extended import apply_pv_match

            n = apply_pv_match(model, data.get("dates") or [], data.get("values"), result)
            if n:
                self.stateChanged.emit()
        except Exception:
            log.exception("应用光伏匹配结果失败")

    @Slot(QUrl)
    def importPvMatch(self, url) -> None:
        """G-13：选 PV 文件 → 读表 → 开 PVMonthMatchDialog（Ultra _on_import_pv 的流程）。"""
        try:
            from pro_max.model.dialog_models import PVMonthMatchModel
            from pro_max.analysis.month_keys import year_month_key
            from pro_max.professional.actions_extended import _payload_path, _read_pv_table

            url_text = url.toString() if hasattr(url, "toString") else str(url)
            path = _payload_path({"url": url_text})
            if not path:
                self._warn("请选择光伏数据文件")
                return

            dates, values = _read_pv_table(path)
            self._pv_import = {"dates": dates, "values": values, "path": path}

            # P1-8：'2025/01/01'、'2025-01-01 00:00:00' 统一成 YYYY-MM。
            pv_months = sorted({year_month_key(d) for d in dates})
            model = getattr(self, "_model", None)
            load_months = sorted(model.work_data().keys()) if model is not None else []

            self._auxiliary.present_match(PVMonthMatchModel(load_months, pv_months))
        except Exception as exc:
            # P1-8：不再吞异常；月份/文件错误要能透传到界面。
            log.exception("导入光伏数据匹配失败")
            self.message.emit("error", str(exc) or type(exc).__name__)

    def _on_simulation_accepted(self, configs) -> None:
        """G-13：SimulationConfigDialog 确认 → 把模拟月数据写回 model 并重算。"""
        model = getattr(self, "_model", None)
        if model is None:
            return
        try:
            from pro_max.professional.simulation_apply import apply_simulation_configs

            changed = apply_simulation_configs(model, configs)
            if changed:
                model.invalidate()
                model.recalculate()
                self.stateChanged.emit()
        except Exception:
            log.exception("应用仿真配置失败")

    def _aux_context(self):
        provider = getattr(self, "_context_provider", None)
        if provider is None:
            return None
        try:
            return provider()
        except Exception:
            return None

    @Property(QObject, constant=True)
    def auxiliary(self):
        return self._auxiliary

    def _make_mode_dialog(self):
        from pro_max.model.dialog_models import ProfessionalModeModel
        ctx = self._aux_context()
        if ctx is None:
            return None
        return ProfessionalModeModel(
            config_manager=ctx.config_manager,
            settings_model=ctx.settings_model,
            summaries=list(ctx.summaries),
            current_province=ctx.province_name,
            current_idx=0,
        )

    def _monthly_dialog_data(self) -> dict[str, dict[str, Any]]:
        """把 model.work_data() 的 asset|YYYY-MM 归一/合并成弹窗用的 YYYY-MM 数据。

        P1-7：PreviewProfessionalContext 没有 monthly_data，旧实现读 ctx 恒为空；
        真实数据在 ProfessionalModel.work_data()（键带 asset 前缀），必须拆分合并。
        """
        model = getattr(self, "_model", None)
        if model is None:
            return {}
        try:
            work = model.work_data()
        except Exception:
            log.exception("读取专业分析月度数据失败")
            return {}

        monthly: dict[str, dict[str, Any]] = {}
        for key, item in work.items():
            month = _dialog_month_key(key, item)
            if not month:
                continue
            try:
                array = np.asarray(item.load_array, dtype=float)
                times = [str(t) for t in item.time_labels]
                dates = [str(d) for d in item.date_labels]
            except Exception:
                continue
            entry = monthly.get(month)
            if entry is None:
                monthly[month] = {
                    "load_array": np.array(array, dtype=float, copy=True),
                    "time_labels": times,
                    "date_labels": dates,
                }
                continue
            if entry["time_labels"] != times:
                try:
                    array = resample_load(array, times, entry["time_labels"])
                except Exception:
                    continue
            entry["load_array"] = np.vstack([entry["load_array"], array])
            entry["date_labels"].extend(dates)
        return monthly

    def _make_simulation_dialog(self):
        try:
            from pro_max.model.dialog_models import SimulationConfigModel
            from pro_max.bridge.auxiliary import SimulationSession
        except Exception:
            return None
        monthly = self._monthly_dialog_data()
        years = sorted({
            int(month[:4])
            for month in monthly
            if re.match(r"^\d{4}-\d{2}$", month)
        })
        try:
            model = SimulationConfigModel(years, monthly, None)
            return SimulationSession(model=model, use_simulation=False, restore_original=lambda: None)
        except Exception:
            log.exception("创建负荷模拟配置模型失败")
            return None

    def _make_feedback_dialog(self):
        try:
            from pro_max.model.dialog_models import PVFeedbackModel
        except Exception:
            return None
        monthly = self._monthly_dialog_data()
        try:
            from core.timegrid import _parse_min, _normalize_time_column_name
            multiplier = float(getattr(self._model, "global_multiplier", 1.0) or 1.0)
            return PVFeedbackModel(
                monthly_data=monthly,
                global_multiplier=multiplier,
                # PVFeedbackModel 内部再 /60 换小时；这里必须传分钟（P1-7 的 60 倍差）
                minute_of=lambda v: float(
                    _parse_min(_normalize_time_column_name(str(v)))
                ),
            )
        except Exception:
            log.exception("创建光伏返送模型失败")
            return None
