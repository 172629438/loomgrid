"""Pro Max 策略编辑 QObject Bridge。"""

from __future__ import annotations

import json
import logging

from typing import Any

from PySide6.QtCore import (
    QByteArray,
    QObject,
    Property,
    QRunnable,
    QThreadPool,
    Qt,
    Signal,
    Slot,
)

from ..model.strategy import (
    StrategyError,
    StrategyRules,
    StrategyService,
)

from ui.window_state import (
    get_window_geometry as _load_window_geometry,
    set_window_geometry as _save_window_geometry,
)


log = logging.getLogger(__name__)


class _PriceSignals(QObject):
    finished = Signal(int, bool, str)


class _PriceWorker(QRunnable):
    def __init__(
        self,
        request_id: int,
        province: str,
    ):
        super().__init__()

        self.request_id = request_id
        self.province = province
        self.signals = _PriceSignals()

    @Slot()
    def run(self) -> None:
        try:
            # 可选依赖，不能在模块加载时强制导入。
            import akshare as ak

            df = ak.energy_province_electricity_price()

            if df is None or df.empty:
                self.signals.finished.emit(
                    self.request_id,
                    False,
                    "未获取到电价数据",
                )
                return

            message = (
                f"获取到 {len(df)} 条记录.\n"
                "请根据数据手动填入时段配置."
            )

            province = self.province

            if province and province != "无":
                matched = df[
                    df.iloc[:, 0]
                    .astype(str)
                    .str.contains(
                        province[:2],
                        na=False,
                        regex=False,
                    )
                ]

                if not matched.empty:
                    message += (
                        "\n\n匹配到数据：\n"
                        + str(matched.head(10))
                    )

            self.signals.finished.emit(
                self.request_id,
                True,
                message,
            )

        except Exception as exc:
            log.exception("拉取省份电价失败")

            self.signals.finished.emit(
                self.request_id,
                False,
                f"拉取失败: {exc}",
            )


class StrategyBridge(QObject):
    strategySaved = Signal(str)
    strategySelected = Signal(str)
    configurationChanged = Signal()

    # 用于宿主处理当前选中省份被重命名、删除的情况。
    provinceRenamed = Signal(str, str)
    provinceDeleted = Signal(str)

    priceReady = Signal(int, bool, str)

    _GEOMETRY_KEYS = frozenset({
        "PeriodEditDialog",
        "GroupPeriodEditDialog",
        "ProvinceStrategyEditDialog",
        "ChargeDischargeManagerDialog",
    })

    def __init__(
        self,
        cfg: Any,
        rules: StrategyRules,
        parent: QObject | None = None,
    ):
        super().__init__(parent)

        self._cfg = cfg
        self._service = StrategyService(cfg, rules)
        self._studio: Any = None

        self._request_id = 0
        self._price_jobs: dict[int, _PriceWorker] = {}

    @Property(QObject, constant=True)
    def studio(self) -> Any:
        """充放策略生成器控制器：与 strategyApi 共用同一 cfg（同一份 price_strategies）。"""
        if self._studio is None:
            from lgui.strategy_studio_bridge import StrategyStudioBridge

            self._studio = StrategyStudioBridge(self._cfg, parent=self)
        return self._studio

    @Slot(str, "QVariantMap", result="QVariantMap")
    def call(
        self,
        operation: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        try:
            args = dict(arguments or {})

            data = self._service.execute(operation, args)

            if operation == "saveGroup":
                self.strategySaved.emit(data["province"])
                self.configurationChanged.emit()

            elif operation == "deleteGroup":
                self.strategySaved.emit(args["province"])
                self.configurationChanged.emit()

            elif operation == "renameProvince":
                old_name = args["oldName"]

                if data != old_name:
                    self.provinceRenamed.emit(old_name, data)
                    self.configurationChanged.emit()

            elif operation == "deleteProvince":
                self.provinceDeleted.emit(args["province"])
                self.configurationChanged.emit()

            elif operation in {
                "addProvince",
                "exportStrategy",
            }:
                self.configurationChanged.emit()

            elif operation == "importBuiltin":
                if data["imported"] or data["failures"]:
                    self.configurationChanged.emit()

            elif operation == "selectProvince":
                if data:
                    self.strategySelected.emit(data)

            return {
                "ok": True,
                "data": data,
            }

        except StrategyError as exc:
            return {
                "ok": False,
                "title": exc.title,
                "message": exc.message,
            }

        except Exception as exc:
            log.exception(
                "策略操作失败: %s",
                operation,
            )

            return {
                "ok": False,
                "title": "策略操作失败",
                "message": str(exc) or type(exc).__name__,
            }

    @Slot(str, result=int)
    def fetchPrice(self, province: str) -> int:
        self._request_id += 1

        request_id = self._request_id

        job = _PriceWorker(request_id, province)

        job.signals.finished.connect(
            self._on_price_finished,
            Qt.ConnectionType.QueuedConnection,
        )

        self._price_jobs[request_id] = job

        QThreadPool.globalInstance().start(job)

        return request_id

    @Slot(int, bool, str)
    def _on_price_finished(
        self,
        request_id: int,
        success: bool,
        message: str,
    ) -> None:
        self._price_jobs.pop(request_id, None)

        self.priceReady.emit(
            request_id,
            success,
            message,
        )

    @staticmethod
    def _geometry_key(name: str) -> str:
        return f"ProMax.QML.{name}"

    @Slot(str, result="QVariantMap")
    def loadGeometry(self, name: str) -> dict[str, Any]:
        if name not in self._GEOMETRY_KEYS:
            return {}

        try:
            raw = _load_window_geometry(self._cfg, self._geometry_key(name))

            if not raw:
                return {}

            if isinstance(raw, str):
                text = raw
            else:
                text = bytes(raw).decode("utf-8")

            data = json.loads(text)

            if data.get("version") != 1:
                return {}

            return {
                key: int(data[key])
                for key in ("x", "y", "width", "height")
            }

        except Exception:
            log.warning(
                "读取策略窗口位置失败: %s",
                name,
                exc_info=True,
            )
            return {}

    @Slot(str, int, int, int, int)
    def saveGeometry(
        self,
        name: str,
        x: int,
        y: int,
        width: int,
        height: int,
    ) -> None:
        if name not in self._GEOMETRY_KEYS:
            return

        if width <= 0 or height <= 0:
            return

        try:
            payload = {
                "version": 1,
                "x": x,
                "y": y,
                "width": width,
                "height": height,
            }

            raw = QByteArray(
                json.dumps(
                    payload,
                    separators=(",", ":"),
                ).encode("utf-8")
            )

            _save_window_geometry(self._cfg, self._geometry_key(name), raw)

        except Exception:
            log.warning(
                "保存策略窗口位置失败: %s",
                name,
                exc_info=True,
            )


def install_strategy_bridge(
    engine: Any,
    cfg: Any,
    *,
    parse_flexible_time: Any,
    fmt_hour: Any,
    valid_periods: Any,
    period_type: Any,
    tariff_db: Any,
) -> StrategyBridge:
    """必须在 engine.load() 之前调用。"""

    rules = StrategyRules(
        parse_time=parse_flexible_time,
        fmt_hour=fmt_hour,
        valid_periods=valid_periods,
        period_type=period_type,
        tariff_db=tariff_db,
    )

    bridge = StrategyBridge(
        cfg=cfg,
        rules=rules,
        parent=engine,
    )

    engine.rootContext().setContextProperty(
        "strategyApi",
        bridge,
    )

    return bridge
