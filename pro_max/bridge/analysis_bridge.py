"""QML ↔ Pro Max 纯 Python 分析层。"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from datetime import date, datetime
from enum import Enum

import numpy as np

from PySide6.QtCore import QObject, Property, Signal, Slot

from ..analysis._source import DEFAULT_API, UltraAPI
from ..analysis.engineer import EnergyStorageEngineer
from ..analysis.events import DataBus, WorkflowOrchestrator
from ..analysis.report import ReportEngine


def _variant(value):
    """递归转换为 QVariant 可表达的数据。"""

    if value is None:
        return None

    if isinstance(value, Enum):
        return _variant(value.value)

    if isinstance(value, np.ndarray):
        return _variant(value.tolist())

    if isinstance(value, np.generic):
        return _variant(value.item())

    if isinstance(value, float):
        return value if math.isfinite(value) else None

    if isinstance(value, (str, int, bool)):
        return value

    if isinstance(value, (date, datetime)):
        return value.isoformat()

    if isinstance(value, Mapping):
        return {
            str(key): _variant(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple, set)):
        return [_variant(item) for item in value]

    if is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _variant(
                getattr(value, field.name)
            )
            for field in fields(value)
        }

    if hasattr(value, "to_dict") and callable(value.to_dict):
        return _variant(value.to_dict())

    if hasattr(value, "tolist") and callable(value.tolist):
        return _variant(value.tolist())

    return str(value)


class AnalysisBridge(QObject):
    """分析窗口的薄桥，不负责具体算法。"""

    stateChanged = Signal()
    busyChanged = Signal()
    lastErrorChanged = Signal()

    analysisFinished = Signal("QVariantMap")
    analysisFailed = Signal(str)

    def __init__(
        self,
        parent=None,
        *,
        api: UltraAPI | None = None,
    ):
        super().__init__(parent)

        self._api = api or DEFAULT_API

        self._state = {}
        self._busy = False
        self._last_error = ""

        # 保证事件缓存订阅在首次分析前安装。
        self._workflow = WorkflowOrchestrator()

    @Property("QVariantMap", notify=stateChanged)
    def state(self):
        return dict(self._state)

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(str, notify=lastErrorChanged)
    def lastError(self):
        return self._last_error

    def _set_busy(self, value):
        if self._busy != value:
            self._busy = value
            self.busyChanged.emit()

    def _set_error(self, text):
        if self._last_error != text:
            self._last_error = text
            self.lastErrorChanged.emit()

    def _set_state(self, state):
        self._state = state
        self.stateChanged.emit()

    def _execute(self, operation, request):
        if self._busy:
            return {"error": "分析任务正在运行"}

        self._set_busy(True)
        self._set_error("")

        try:
            params = dict(request)
            params.pop("api", None)

            if operation == "diagnose":
                raw = EnergyStorageEngineer.diagnose(
                    **params,
                    api=self._api,
                )
            elif operation == "sweep":
                raw = EnergyStorageEngineer.sweep_capacity(
                    **params,
                    api=self._api,
                )
            else:
                raise ValueError(
                    f"未知分析操作: {operation}"
                )

            result = _variant(raw)

            if not isinstance(result, dict):
                raise TypeError("分析结果必须为字典")

            self._set_state(result)

            if "error" in result:
                message = str(result["error"])
                self._set_error(message)
                self.analysisFailed.emit(message)
            else:
                DataBus.publish(
                    "analyzed",
                    {
                        "source": "pro_max",
                        "operation": operation,
                        "result": raw,
                    },
                )

                self.analysisFinished.emit(result)

            return result

        except Exception as exc:
            message = str(exc) or type(exc).__name__
            result = {"error": message}

            self._set_error(message)
            self._set_state(result)
            self.analysisFailed.emit(message)

            return result

        finally:
            self._set_busy(False)

    @Slot("QVariantMap", result="QVariantMap")
    def diagnose(self, request):
        return self._execute("diagnose", request)

    @Slot("QVariantMap", result="QVariantMap")
    def sweepCapacity(self, request):
        return self._execute("sweep", request)

    @Slot("QVariantMap", str, result=str)
    def generateReport(self, ctx, fmt="text"):
        try:
            data = dict(ctx)

            if (
                "data_profile" in data
                or "quality_abort" in data
                or "error" in data
            ):
                data = ReportEngine.from_diagnosis(data)

            text = ReportEngine.generate(data, fmt)
            self._set_error("")
            return text

        except Exception as exc:
            message = str(exc) or type(exc).__name__
            self._set_error(message)
            self.analysisFailed.emit(message)
            return ""

    @Slot()
    def clear(self):
        if self._busy:
            return

        self._set_state({})
        self._set_error("")
