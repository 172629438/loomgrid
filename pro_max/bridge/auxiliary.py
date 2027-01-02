"""B8-07 QObject bridge for auxiliary dialogs."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QObject, Property, Signal, Slot

from pro_max.model.dialog_models import (
    PVFeedbackModel,
    ProfessionalModeModel,
    PVMonthMatchModel,
    SimulationConfigModel,
    SIMULATION_EMPTY_WARNING,
)


@dataclass(slots=True)
class SimulationSession:
    model: SimulationConfigModel
    use_simulation: bool
    restore_original: Callable[[], None]


class AuxiliaryBridge(QObject):
    """One active auxiliary dialog per owning window."""

    opened = Signal(str, "QVariantMap")  # type: ignore[arg-type]
    dismissed = Signal(str)
    cancelled = Signal(str)

    activeChanged = Signal()

    modeAccepted = Signal(str)

    # Python-only result delivery.
    # Do not route these result dictionaries through QVariantMap.
    simulationAccepted = Signal(object)
    matchAccepted = Signal(object)

    feedbackAccepted = Signal()

    errorOccurred = Signal(str)

    def __init__(
        self,
        parent: QObject | None = None,
        *,
        mode_factory: (
            Callable[[], ProfessionalModeModel] | None
        ) = None,
        simulation_factory: (
            Callable[[], SimulationSession] | None
        ) = None,
        feedback_factory: (
            Callable[[], PVFeedbackModel] | None
        ) = None,
        match_factory: (
            Callable[[], PVMonthMatchModel] | None
        ) = None,
    ) -> None:
        super().__init__(parent)

        self._mode_factory = mode_factory
        self._simulation_factory = simulation_factory
        self._feedback_factory = feedback_factory
        self._match_factory = match_factory

        self._kind = ""
        self._session: (
            ProfessionalModeModel
            | SimulationSession
            | PVFeedbackModel
            | PVMonthMatchModel
            | None
        ) = None

    @Property(str, notify=activeChanged)
    def activeDialog(self) -> str:
        return self._kind

    @Property(bool, notify=activeChanged)
    def busy(self) -> bool:
        return bool(self._kind)

    def _begin(
        self,
        kind: str,
        session: Any,
        snapshot: dict[str, Any],
    ) -> bool:
        if self._session is not None:
            return False

        self._kind = kind
        self._session = session

        self.activeChanged.emit()
        self.opened.emit(kind, snapshot)

        return True

    def _end(self) -> str:
        kind = self._kind

        if not kind:
            return ""

        self._kind = ""
        self._session = None

        self.activeChanged.emit()
        self.dismissed.emit(kind)

        return kind

    def _report_error(self, exc: Exception) -> None:
        self.errorOccurred.emit(
            f"{type(exc).__name__}: {exc}"
        )

    def _open_factory(
        self,
        factory: Callable[[], Any] | None,
        presenter: Callable[[Any], bool],
        label: str,
    ) -> None:
        if self._session is not None:
            return

        if factory is None:
            self.errorOccurred.emit(
                f"{label}入口尚未接入数据源."
            )
            return

        try:
            presenter(factory())
        except Exception as exc:
            self._report_error(exc)

    @Slot(str)
    def cancel(self, kind: str) -> None:
        if self._kind != kind:
            return

        closed = self._end()

        if closed:
            self.cancelled.emit(closed)

    @Slot()
    def closeActive(self) -> None:
        if self._kind:
            self.cancel(self._kind)

    # ------------------------------------------------------------------
    # Professional mode
    # ------------------------------------------------------------------

    @Slot()
    def openMode(self) -> None:
        self._open_factory(
            self._mode_factory,
            self.present_mode,
            "专业模式",
        )

    def present_mode(
        self,
        model: ProfessionalModeModel,
    ) -> bool:
        if self._session is not None:
            return False

        return self._begin(
            "mode",
            model,
            model.status(),
        )

    @Slot(str, result=str)
    def enterMode(self, mode: str) -> str:
        model = self._session

        if (
            self._kind != "mode"
            or not isinstance(model, ProfessionalModeModel)
        ):
            return ""

        try:
            warning = model.validate(mode)

        except Exception as exc:
            self._report_error(exc)
            return str(exc)

        if warning:
            return warning

        self._end()
        self.modeAccepted.emit(mode)

        return ""

    # ------------------------------------------------------------------
    # PV feedback
    # ------------------------------------------------------------------

    @Slot()
    def openFeedback(self) -> None:
        self._open_factory(
            self._feedback_factory,
            self.present_feedback,
            "光伏返送详情",
        )

    def present_feedback(
        self,
        model: PVFeedbackModel,
    ) -> bool:
        if self._session is not None:
            return False

        months = model.months

        initial_sheet = model.refresh(
            months[0] if months else ""
        )

        return self._begin(
            "feedback",
            model,
            {
                "months": months,
                "sheet": initial_sheet,
            },
        )

    @Slot(str, result="QVariantMap")
    def feedbackSheet(
        self,
        month: str,
    ) -> dict[str, Any]:
        model = self._session

        if (
            self._kind != "feedback"
            or not isinstance(model, PVFeedbackModel)
        ):
            return {"summary": "", "rows": []}

        try:
            return model.refresh(month)

        except Exception as exc:
            self._report_error(exc)
            return {"summary": "", "rows": []}

    @Slot()
    def acceptFeedback(self) -> None:
        if self._kind != "feedback":
            return

        self._end()
        self.feedbackAccepted.emit()

    # ------------------------------------------------------------------
    # Simulation configuration
    # ------------------------------------------------------------------

    @Slot()
    def openSimulation(self) -> None:
        self._open_factory(
            self._simulation_factory,
            self.present_simulation,
            "负荷模拟配置",
        )

    def present_simulation(
        self,
        session: SimulationSession,
    ) -> bool:
        if self._session is not None:
            return False

        snapshot = session.model.initial_snapshot()

        snapshot["canRestore"] = bool(
            session.use_simulation
        )

        return self._begin(
            "simulation",
            session,
            snapshot,
        )

    def _simulation(self) -> SimulationSession | None:
        if (
            self._kind == "simulation"
            and isinstance(self._session, SimulationSession)
        ):
            return self._session

        return None

    @Slot(str, result="QVariantMap")
    def simulationYear(
        self,
        text: str,
    ) -> dict[str, Any]:
        session = self._simulation()

        if session is None:
            return {}

        return session.model.change_year(text)

    @Slot(bool, result="QVariantMap")
    def simulationAverageAll(
        self,
        checked: bool,
    ) -> dict[str, Any]:
        session = self._simulation()

        if session is None:
            return {}

        return session.model.set_average_all(checked)

    @Slot(int, int)
    def simulationStrategy(
        self,
        month: int,
        index: int,
    ) -> None:
        session = self._simulation()

        if session is not None:
            session.model.set_strategy(month, index)

    @Slot(int, int)
    def simulationSource(
        self,
        month: int,
        index: int,
    ) -> None:
        session = self._simulation()

        if session is not None:
            session.model.set_source(month, index)

    @Slot(result="QVariantMap")
    def simulationRecommend(self) -> dict[str, Any]:
        session = self._simulation()

        if session is None:
            return {}

        return session.model.auto_fill()

    @Slot(result=str)
    def acceptSimulation(self) -> str:
        session = self._simulation()

        if session is None:
            return ""

        configs = session.model.collect_configs()

        if not configs:
            return SIMULATION_EMPTY_WARNING

        self._end()

        # Keep integer year/month keys intact.
        self.simulationAccepted.emit(configs)

        return ""

    @Slot(result=bool)
    def restoreSimulation(self) -> bool:
        session = self._simulation()

        if session is None or not session.use_simulation:
            return False

        try:
            session.restore_original()

        except Exception as exc:
            self._report_error(exc)
            return False

        session.use_simulation = False

        # Ultra keeps the dialog open after restoring.
        return True

    # ------------------------------------------------------------------
    # PV month matching
    # ------------------------------------------------------------------

    @Slot()
    def openMatch(self) -> None:
        self._open_factory(
            self._match_factory,
            self.present_match,
            "光伏数据月份匹配",
        )

    def present_match(
        self,
        model: PVMonthMatchModel,
    ) -> bool:
        if self._session is not None:
            return False

        return self._begin(
            "match",
            model,
            model.initial_snapshot(),
        )

    @Slot(result="QVariantList")
    def autoMatch(self) -> list[dict[str, str]]:
        model = self._session

        if (
            self._kind != "match"
            or not isinstance(model, PVMonthMatchModel)
        ):
            return []

        model.auto_match()

        return model.rows()

    @Slot("QVariantList", int, result="QVariantList")
    def applyMatch(
        self,
        selected: list[Any],
        pv_index: int,
    ) -> list[dict[str, str]]:
        model = self._session

        if (
            self._kind != "match"
            or not isinstance(model, PVMonthMatchModel)
        ):
            return []

        model.apply_match(
            [int(index) for index in selected],
            pv_index,
        )

        return model.rows()

    @Slot("QVariantList")
    def acceptMatch(self, checked: list[Any]) -> None:
        model = self._session

        if (
            self._kind != "match"
            or not isinstance(model, PVMonthMatchModel)
        ):
            return

        try:
            result = model.confirm(
                [bool(value) for value in checked]
            )

        except Exception as exc:
            self._report_error(exc)
            return

        self._end()

        # Empty matching is a valid accepted result.
        self.matchAccepted.emit(result)
