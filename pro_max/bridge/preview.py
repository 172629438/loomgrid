"""B8-02 PreviewBridge。"""

from __future__ import annotations

import copy
import importlib.util
import os
import re

from dataclasses import replace
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import (
    QAbstractListModel,
    QModelIndex,
    QObject,
    Property,
    QTimer,
    QUrl,
    Qt,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QDesktopServices,
    QGuiApplication,
)

from pro_max.model.preview_model import (
    PreviewSession,
    RENDER_FIELDS,
    capacity_value,
    multiplier_value,
)
from pro_max.model.preview_jobs import (
    build_plan,
    calculate_demand,
    clean_asset,
    cleaning_status,
    create_child_directory,
    export_chart_csv,
    export_midwide,
    export_template,
    export_vector,
    import_template,
    resample_group,
)
from pro_max.imaging.preview_queue import (
    PreviewImageBank,
    PreviewQueue,
)
from pro_max.model.ui_logic import (
    read_json,
    update_recent,
    write_json,
)


class PreviewTreeModel(QAbstractListModel):
    NodeRole = int(Qt.ItemDataRole.UserRole) + 1

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []
        self._positions = {}

    def roleNames(self):
        return {
            self.NodeRole: b"node",
        }

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0

        return len(self._rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None

        row = index.row()

        if not 0 <= row < len(self._rows):
            return None

        item = self._rows[row]

        if role == self.NodeRole:
            return dict(item)

        if role == Qt.ItemDataRole.DisplayRole:
            return item["label"]

        return None

    def replace_rows(self, rows):
        self.beginResetModel()

        self._rows = list(rows)
        self._positions = {
            node["groupIndex"]: i
            for i, node in enumerate(self._rows)
            if node["groupIndex"] >= 0
        }

        self.endResetModel()

    def update_checks(self, rows):
        rows = list(rows)

        if len(rows) != len(self._rows):
            self.replace_rows(rows)
            return

        for i, node in enumerate(rows):
            if node != self._rows[i]:
                self._rows[i] = node
                model_index = self.index(i, 0)

                self.dataChanged.emit(
                    model_index,
                    model_index,
                    [self.NodeRole],
                )

    def update_status(self, idx, message):
        row = self._positions.get(idx)

        if row is None:
            return

        self._rows[row]["status"] = message

        model_index = self.index(row, 0)

        self.dataChanged.emit(
            model_index,
            model_index,
            [self.NodeRole],
        )

    def position(self, idx):
        return self._positions.get(idx, -1)


class PreviewBridge(QObject):
    activeChanged = Signal()
    viewChanged = Signal()
    chartChanged = Signal()
    gridChanged = Signal()
    progressChanged = Signal()
    templatesChanged = Signal()
    busyChanged = Signal()

    notify = Signal(str, str)
    message = Signal(str, str)
    locateRow = Signal(int)
    finished = Signal()
    remapRequested = Signal()
    installHolidayRequested = Signal()
    strategyManagerRequested = Signal()

    def __init__(self, app, parent=None):
        super().__init__(parent or app)

        self.app = app
        self._services = app._services
        self._strategy_bridge = None
        self._strategy_binding = None
        self._pending_strategy_province = None

        self._session = None
        self._provider = None
        self._token = 0
        self._generation = 0

        self._busy = False
        self._image = ""
        self._chart_message = ""
        self._date_rows = []
        self._grid_page = 0
        self._grid_mode = False
        self._grid_size = 9
        self._clean_status = ""
        self._tracking_job = 0

        self._tree = PreviewTreeModel(self)

        # B8-05：专业分析窗口接线
        from pro_max.bridge.professional_link import ProfessionalLink

        self._professional_link = ProfessionalLink(
            preview=self,
            services=self._build_professional_services(),
            context_provider=self._professional_context,
        )

        # C1：capabilities.professional——把专业分析窗口入口注册成服务
        self._services["preview_professional"] = self._invoke_professional
        # C1：capabilities.strategyManager——预览里的「管理策略」→ 打开策略管理器
        self._services["preview_strategy_manager"] = self._invoke_strategy_manager

        self._bank = PreviewImageBank(
            max_images=int(
                self._services.get("preview_cache_size", 24)
            )
        )

        self._queue = PreviewQueue(
            self._bank,
            self,
            full_renderer=self._services.get(
                "preview_render_full"
            ),
        )

        self._queue.ready.connect(self._ready)
        self._queue.failed.connect(self._failed)
        self._queue.loading.connect(self._loading)
        self._queue.thumbnailReady.connect(
            self._thumbnail_ready
        )
        self._queue.progressChanged.connect(
            self.progressChanged
        )

        self._first_timer = self._timer(
            200, self._first_show, single=True
        )

        self._navigation_timer = self._timer(
            150, self._render_current, single=True
        )

        self._parameter_timer = self._timer(
            120, self._render_current, single=True
        )

        self._preload_timer = self._timer(
            300, self._preload
        )

        self._templates_path = (
            app._config_path.parent / "preview_templates.json"
        )

        self._templates = {}
        self._read_templates()

        self._recent_dirs = list(
            app._cfg.get("recent_output_dirs", [])
        )

    def _timer(self, interval, callback, single=False):
        timer = QTimer(self)
        timer.setInterval(interval)
        timer.setSingleShot(single)
        timer.timeout.connect(callback)
        return timer

    def _strategy_province_name(self):
        if self._session is not None:
            return str(self._session.form.get("province_name") or "")
        return str(self.app._cfg.get("last_province_name") or "")

    def _strategy_province_names(self):
        cfg = self._services.get("config_manager")
        if cfg is not None and callable(getattr(cfg, "provinces", None)):
            return list(cfg.provinces())
        getter = self._services.get("preview_provinces")
        return list(getter()) if callable(getter) else []

    def bind_strategy_bridge(self, bridge):
        """连接策略管理器与预览会话。

        策略保存/改名/删除后，重新从共享 Config 读取当前省份的分月时段；
        用户选中另一个省份时，也通过同一链路刷新预览。以前这里没有接线，
        StrategyManager 只刷新自己的树，预览仍用旧的静态时段。
        """
        if bridge is None:
            return
        from pro_max.model.strategy_binding import StrategyBinding

        self._strategy_bridge = bridge
        self._pending_strategy_province = None

        def queue_province(name):
            self._pending_strategy_province = str(name or "")

        def reload_strategy_periods():
            name = self._pending_strategy_province
            self._pending_strategy_province = None
            if name is None:
                name = self._strategy_province_name()
            self.setProvince(name)

        def refresh_view():
            self.viewChanged.emit()

        self._strategy_binding = StrategyBinding(
            get_province=self._strategy_province_name,
            set_province=queue_province,
            list_provinces=self._strategy_province_names,
            refresh_provinces=refresh_view,
            invalidate_strategy=reload_strategy_periods,
            refresh_preview=refresh_view,
            missing_province=lambda: "无",
        )
        self._strategy_binding.connect(bridge)

    def image_provider(self):
        return self._bank

    @Property(bool, notify=activeChanged)
    def active(self):
        return self._session is not None

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(QObject, constant=True)
    def treeModel(self):
        return self._tree

    @Property("QVariantMap", notify=viewChanged)  # type: ignore[arg-type]
    def view(self):
        if not self.active:
            return {}

        result = self._session.ui_state()
        result["cleanStatus"] = self._clean_status

        return result

    @Property(str, notify=chartChanged)
    def imageUrl(self):
        return self._image

    @Property(str, notify=chartChanged)
    def chartMessage(self):
        return self._chart_message

    @Property("QVariantList", notify=chartChanged)  # type: ignore[arg-type]
    def dateRows(self):
        return list(self._date_rows)

    @Property(str, notify=progressChanged)
    def cacheProgress(self):
        if not self.active:
            return ""

        total = len(
            self._session.selection.selectable()
        )

        return (
            f"已缓存：{self._queue.cached_count} / {total}"
            f"　已预览：{self._queue.completed_count} / {total}"
        )

    @Property("QVariantList", notify=templatesChanged)  # type: ignore[arg-type]
    def templates(self):
        return ["", *sorted(self._templates)]

    @Property("QVariantList", notify=templatesChanged)  # type: ignore[arg-type]
    def recentDirs(self):
        return [
            path for path in self._recent_dirs
            if os.path.isdir(path)
        ][:10]

    @Property("QVariantList", notify=viewChanged)  # type: ignore[arg-type]
    def provinces(self):
        getter = self._services.get("preview_provinces")

        if not getter:
            return ["无"]

        return [
            "无",
            *(str(name) for name in getter()),
        ]

    @Property("QVariantMap", notify=viewChanged)  # type: ignore[arg-type]
    def capabilities(self):
        services = self._services

        holiday = services.get(
            "preview_holiday_available"
        )

        return {
            "holiday": (
                bool(holiday()) if callable(holiday)
                else importlib.util.find_spec(
                    "chinese_calendar"
                ) is not None
            ),
            "clean": callable(services.get("preview_clean_mad")),
            "demand": callable(services.get("preview_demand")),
            "resample": callable(services.get("preview_resample")),
            "vector": callable(services.get("preview_vector")),
            "fullRender": callable(
                services.get("preview_render_full")
            ),
            "autoK": bool(
                services.get("preview_auto_k_supported", False)
            ),
            "plotly": False,
            "fusion": callable(services.get("preview_fusion")),
            "professional": callable(
                services.get("preview_professional")
            ),
            "strategyManager": callable(
                services.get("preview_strategy_manager")
            ),
            "desensitize": callable(
                services.get("preview_desensitize")
            ),
        }

    def _grid_indices(self):
        if not self.active:
            return []

        valid = sorted(
            self._session.selection.selectable()
        )

        start = self._grid_page * self._grid_size

        return valid[start:start + self._grid_size]

    @Property(int, notify=gridChanged)
    def gridPage(self):
        return self._grid_page

    @Property(int, notify=gridChanged)
    def gridPages(self):
        if not self.active:
            return 1

        count = len(
            self._session.selection.selectable()
        )

        return max(
            1,
            (count + self._grid_size - 1) // self._grid_size,
        )

    @Property("QVariantList", notify=gridChanged)  # type: ignore[arg-type]
    def gridRows(self):
        if not self.active:
            return []

        result = []

        for idx in self._grid_indices():
            group = self._session.groups[idx]

            result.append({
                "groupIndex": idx,
                "asset": group.asset_label,
                "month": group.month,
                "url": self._queue.url(idx, thumb=True),
                "status": self._session.selection.status.get(
                    idx, "等待加载…"
                ),
            })

        return result

    def begin(self, token, payload, runner):
        self.stop()

        summaries = getattr(
            runner, "summaries", None
        )

        provider = getattr(
            runner, "data_provider", None
        )

        if summaries is None or provider is None:
            raise RuntimeError(
                "Runner 未提供 summaries 或 data_provider"
            )

        payload_summaries = payload.get("summaries") or []

        if len(summaries) != len(payload_summaries):
            raise ValueError(
                "Runner 分组数与预览请求分组数不一致"
            )

        defaults = dict(payload.get("defaults") or {})

        defaults.setdefault(
            "output_dir",
            payload.get("output_dir") or self.app.outputDir,
        )

        cfg = self.app._cfg

        for key in (
            "weekday_color",
            "weekend_color",
            "holiday_color",
            "weekend_line_width",
            "holiday_line_width",
        ):
            if key in cfg:
                defaults.setdefault(key, cfg[key])

        defaults.setdefault(
            "title_template",
            cfg.get(
                "last_title_template",
                "{table_no}_{year_month}_负荷曲线",
            ),
        )

        defaults.setdefault(
            "filename_template",
            cfg.get(
                "last_filename_template",
                "{table_no}_{year_month}_负荷曲线",
            ),
        )

        session = PreviewSession(
            summaries,
            defaults,
            no_data=payload.get("no_data_indices") or (),
            fit_names=self._services.get("preview_fit_names"),
            fit_guides=self._services.get("preview_fit_guides"),
            constants=self._services.get("preview_constants"),
            title_parser=self._services.get("preview_parse_title"),
        )

        self._token = int(token)
        self._provider = provider
        self._session = session

        self._generation += 1
        self._grid_page = 0
        self._grid_mode = False

        self._clean_status = ""
        self._image = ""
        self._chart_message = "正在初始化预览…"
        self._date_rows = []

        self._queue.begin()
        self._rebuild_tree()

        self.activeChanged.emit()
        self.viewChanged.emit()
        self.chartChanged.emit()
        self.gridChanged.emit()
        self.progressChanged.emit()

        self._first_timer.start()

    # ---------- B8-05 专业分析窗口 ----------

    @Property(QObject, constant=True)
    def professional(self):
        return self._professional_link.bridge

    @Slot(str)
    def openProfessional(self, mode, pending_action=None):
        try:
            self._professional_link.bridge.open(str(mode), pending_action)
        except Exception as exc:
            self.message.emit("专业分析", str(exc))

    def _invoke_professional(self, request=None):
        """`invoke("professional" / "analyze")` 的 service：打开专业分析窗口（A 模式）。"""
        self.openProfessional("A")
        return None

    def _invoke_strategy_manager(self, request=None):
        """`invoke("strategy")` 的 service：发信号让 QML 打开 StrategyManager。"""
        self.strategyManagerRequested.emit()
        return None

    def _build_professional_services(self):
        # 2026-12-26 深对比审计：原来只给了 segment_periods / segmented_spaces →
        # actions 为空，ProfessionalWindow 所有动作都报「尚未接入分析服务」。
        # 现在走专业生产装配（adapters 全绑）：pro_max/professional/wiring.py
        from pro_max.professional.wiring import build_professional_services

        return build_professional_services()

    def _professional_context(self):
        from pro_max.bridge.professional_link import PreviewProfessionalContext

        s = self._session
        if s is None:
            raise RuntimeError("预览会话尚未建立")

        form = dict(getattr(s, "form", {}) or {})
        settings = s.settings

        return PreviewProfessionalContext(
            summaries=list(s.summaries),
            provider=self._provider,
            config_manager=self._pro_config_adapter(),
            settings_model=settings,
            province_name=str(form.get("province_name") or "无"),
            plot_options=form,
            global_multiplier=float(getattr(settings, "global_multiplier", 1.0) or 1.0),
            indices=None,
            cleaned_data=s.override_by_key(),
            engine="professional",
        )

    def _pro_config_adapter(self):
        cfg = self._services.get("config_manager")
        if cfg is not None and callable(
            getattr(cfg, "get_periods_for_all_months", None)
        ):
            return cfg

        cfg = getattr(self.app, "_cfg", None)

        class _Cfg:
            def __init__(self, data, services):
                self._data = data if isinstance(data, dict) else {}
                self._services = services

            def app_set(self, key, default=None):
                return self._data.get(key, default)

            def set_app(self, key, value):
                self._data[key] = value

            def get_periods_for_all_months(self, province):
                try:
                    getter = self._services.get("price_periods")
                    return getter(province) if callable(getter) else {}
                except Exception:
                    return {}

        return _Cfg(cfg, self._services)

    @Slot()
    def stop(self):
        if not self.active:
            return

        self._generation += 1
        self._tracking_job += 1

        for timer in (
            self._first_timer,
            self._navigation_timer,
            self._parameter_timer,
            self._preload_timer,
        ):
            timer.stop()

        self._queue.clear()

        self._session = None
        self._provider = None
        self._token = 0

        self._busy = False
        self._image = ""
        self._chart_message = ""
        self._date_rows = []

        self._tree.replace_rows([])

        self.activeChanged.emit()
        self.busyChanged.emit()
        self.chartChanged.emit()
        self.finished.emit()

    def shutdown(self):
        self.stop()
        self._queue.shutdown()

    def _plan(self, idx):
        return build_plan(
            self._session,
            self._provider,
            idx,
        )

    def _rebuild_tree(self):
        if self.active:
            self._tree.replace_rows(
                self._session.selection.rows()
            )

    def _sync_checks(self):
        if self.active:
            self._tree.update_checks(
                self._session.selection.rows()
            )
            self.viewChanged.emit()

    def _set_status(self, idx, status):
        if not self.active:
            return

        self._session.selection.status[idx] = str(status)
        self._tree.update_status(idx, str(status))

    def _clear_chart(self, text):
        self._image = ""
        self._chart_message = text
        self._date_rows = []
        self.chartChanged.emit()

    def _invalidate(self, indices=None, *, debounce=False):
        if not self.active:
            return

        session = self._session

        if indices is None:
            self._queue.clear()
            targets = set(range(session.count))
        else:
            targets = set(indices)
            self._queue.invalidate(targets)

        for idx in targets:
            if idx not in session.selection.no_data:
                self._set_status(idx, "等待加载…")

        if session.current in targets:
            self._clear_chart("正在渲染…")

        self.gridChanged.emit()

        if debounce:
            self._parameter_timer.start()
        else:
            self._render_current()

        self._preload_timer.start()

    @Slot()
    def _first_show(self):
        if not self.active:
            return

        self._render_current()

        current = self._session.current

        for distance in (1, -1, 2, -2):
            idx = (current + distance) % self._session.count

            if idx not in self._session.selection.no_data:
                self._queue.schedule(self._plan(idx))

        self._preload_timer.start()

    @Slot()
    def _render_current(self):
        if not self.active:
            return

        session = self._session
        idx = session.current

        self._queue.set_focus(idx)

        if idx in session.selection.no_data:
            self._clear_chart("该分组无有效数据")
            return

        self._queue.cancel_distant(
            idx,
            radius=5,
            keep=(
                self._grid_indices() if self._grid_mode else ()
            ),
        )

        self._queue.schedule(
            self._plan(idx),
            priority=True,
            retry=True,
        )

        if self._grid_mode:
            self._request_grid()

        self._preload_timer.start()

    @Slot()
    def _preload(self):
        if not self.active:
            self._preload_timer.stop()
            return

        if (
            self._navigation_timer.isActive()
            or self._parameter_timer.isActive()
        ):
            return

        session = self._session

        candidates = [
            idx for idx in range(session.count)
            if (
                idx not in session.selection.no_data
                and not self._queue.is_completed(idx)
                and not self._queue.is_scheduled(idx)
                and not self._queue.is_failed(idx)
            )
        ]

        if not candidates:
            self._preload_timer.stop()
            return

        candidates.sort(
            key=lambda idx: abs(idx - session.current)
        )

        # 不能每 300ms 无限制扩大 pending。
        allowance = max(
            0,
            12 - len(self._queue.pending),
        )

        for idx in candidates[:min(5, allowance)]:
            self._queue.schedule(self._plan(idx))

    @Slot(int)
    def _loading(self, idx):
        self._set_status(idx, "加载中…")

    @Slot(int, str)
    def _ready(self, idx, url):
        if not self.active:
            return

        self._set_status(idx, "已就绪")

        if idx != self._session.current:
            return

        self._image = url
        self._chart_message = ""
        self._date_rows = self._make_dates(
            self._queue.dates(idx)
        )

        self.chartChanged.emit()

    @Slot(int, str)
    def _thumbnail_ready(self, idx, url):
        if (
            self.active
            and self._grid_mode
            and idx in self._grid_indices()
        ):
            self.gridChanged.emit()

    @Slot(int, str)
    def _failed(self, idx, message):
        if not self.active:
            return

        self._set_status(idx, f"错误：{message}")

        if idx == self._session.current:
            self._clear_chart(
                f"渲染错误：\n{message}"
            )

        if self._grid_mode:
            self.gridChanged.emit()

    def _make_dates(self, dates):
        form = self._session.form

        mode = form["highlight_mode"]
        day_type = self._services.get("preview_day_type")
        parse_date = self._services.get("preview_parse_date")

        result = []

        if mode == "none":
            result.append({
                "text": "当前未启用日期突出，曲线颜色无特殊含义",
                "color": "",
                "tag": "",
            })

        for label in dates:
            parsed = None

            if parse_date:
                parsed = parse_date(label)
            else:
                for fmt in (
                    "%Y-%m-%d",
                    "%Y/%m/%d",
                    "%Y-%m-%d %H:%M:%S",
                ):
                    try:
                        parsed = datetime.strptime(
                            str(label), fmt
                        )
                        break
                    except ValueError:
                        continue

            weekday = ""

            if parsed:
                weekday = (
                    " 周" + "一二三四五六日"[parsed.weekday()]
                )

            kind = "weekday"

            if mode != "none":
                if day_type:
                    kind = day_type(
                        label,
                        enable_holiday=(
                            mode in ("holiday", "grouped")
                        ),
                    )
                    kind = getattr(kind, "value", kind)
                elif parsed and parsed.weekday() >= 5:
                    kind = "weekend"

            tag = {
                "weekday": "工作日",
                "weekend": "周末",
                "holiday": "节假日",
            }.get(kind, "工作日")

            result.append({
                "text": f"{label}{weekday}",
                "color": (
                    form.get(f"{kind}_color", "")
                    if mode != "none" else ""
                ),
                "tag": tag if mode != "none" else "",
            })

        return result

    @Slot(int)
    def navigate(self, idx):
        if not self.active or self._busy:
            return

        if not self._session.navigate(idx):
            return

        self._queue.set_focus(idx)

        self.viewChanged.emit()

        pos = self._tree.position(idx)

        if pos >= 0:
            self.locateRow.emit(pos)

        cached = self._queue.url(idx)

        if cached:
            self._ready(idx, cached)
        else:
            group = self._session.current_group
            self._clear_chart(
                f"正在渲染…\n"
                f"{group.asset_label} · {group.month}"
            )

        self._navigation_timer.start()

    @Slot(int)
    def move(self, offset):
        if self.active:
            self.navigate(
                self._session.current + offset
            )

    @Slot()
    def retryCurrent(self):
        if not self.active:
            return

        idx = self._session.current
        self._invalidate({idx})

    @Slot(str)
    def filterTree(self, text):
        if self.active:
            self._session.selection.filter_text = text
            self._rebuild_tree()

    @Slot(str)
    def sortTree(self, key):
        if not self.active:
            return

        if key not in ("按表号", "按月份"):
            return

        self._session.selection.sort_key = key
        self._rebuild_tree()
        self.navigate(0)

    @Slot(str)
    def toggleAsset(self, asset):
        if self.active:
            self._session.selection.toggle_expanded(asset)
            self._rebuild_tree()

    @Slot(int, bool)
    def checkGroup(self, idx, checked):
        if self.active:
            self._session.selection.set_index(idx, checked)
            self._sync_checks()

    @Slot(str, bool)
    def checkAsset(self, asset, checked):
        if self.active:
            self._session.selection.set_asset(asset, checked)
            self._sync_checks()

    @Slot(bool)
    def selectAll(self, checked):
        if self.active:
            self._session.selection.set_all(checked)
            self._sync_checks()

    @Slot()
    def undoSelection(self):
        if not self.active:
            return

        if not self._session.selection.undo():
            self.notify.emit(
                "没有可恢复的勾选状态", "info"
            )

        self._sync_checks()

    @Slot()
    def redoSelection(self):
        if not self.active:
            return

        if not self._session.selection.redo():
            self.notify.emit(
                "没有可重做的勾选状态", "info"
            )

        self._sync_checks()

    @Slot("QVariantList")
    def addAssets(self, assets):
        if self.active:
            self._session.selection.add_assets(assets)
            self._sync_checks()

    @Slot()
    def showScanSummary(self):
        if self.active:
            self.message.emit(
                "扫描摘要",
                self._session.scan_summary(),
            )

    @Slot(str, "QVariant")
    def setField(self, key, value):
        if not self.active or self.busy:
            return

        try:
            if (
                key == "highlight_mode"
                and value in ("holiday", "grouped")
                and not self.capabilities["holiday"]
            ):
                raise ValueError(
                    "节假日识别需要 chinesecalendar"
                )

            if (
                key == "auto_k"
                and value
                and not self.capabilities["autoK"]
            ):
                raise ValueError(
                    "当前分析模块未接入自动聚类数"
                )

            changed = self._session.set_field(key, value)

            if not changed:
                return

            if key == "clean_enabled" and not value:
                self._clean_status = ""

            self.viewChanged.emit()

            if key in RENDER_FIELDS or key == "clean_enabled":
                self._invalidate(debounce=True)

        except Exception as exc:
            self.message.emit("参数错误", str(exc))
            self.viewChanged.emit()

    @Slot(str, str, float)
    def applySetting(self, kind, scope, value):
        if not self.active or self.busy:
            return

        try:
            if kind == "mult":
                value = multiplier_value(value)
            elif kind == "bill":
                value = (
                    capacity_value(value)
                    if self._session.form["billing_enabled"]
                    else None
                )
            else:
                raise ValueError("未知设置类型")

            changed = self._session.apply_setting(
                kind,
                scope,
                value,
            )

            self.viewChanged.emit()
            self._invalidate(changed)

            self.notify.emit(
                f"已应用至 {len(changed)} 个分组",
                "success",
            )

        except Exception as exc:
            self.message.emit("设置失败", str(exc))
            self.viewChanged.emit()

    @Slot(str, bool)
    def history(self, kind, redo):
        if not self.active or self.busy:
            return

        try:
            changed = self._session.history(kind, redo)

            if not changed:
                return

            self.viewChanged.emit()
            self._invalidate(changed)

            self.notify.emit(
                "已重做" if redo else "已撤销",
                "success",
            )

        except Exception as exc:
            self.message.emit("操作失败", str(exc))

    @Slot(str)
    def setProvince(self, name):
        if not self.active or self.busy:
            return

        try:
            if not name or name == "无":
                periods = {}
            else:
                getter = self._services.get("price_periods")

                if getter is None:
                    raise RuntimeError("未接入电价策略服务")

                periods = getter(name)

            changed = self._session.set_periods(
                name,
                periods,
            )

            self.viewChanged.emit()

            if changed:
                self._invalidate(changed)

        except Exception as exc:
            self.message.emit("省份策略加载失败", str(exc))
            self.viewChanged.emit()

    def _job(self, name, fn, done):
        """借用 AppBridge 已存在的后台任务管理和退出等待。"""
        if not self.active or self.busy:
            return

        generation = self._generation
        self._tracking_job += 1
        serial = self._tracking_job

        self._busy = True
        self.busyChanged.emit()

        def execute():
            try:
                return True, fn()
            except Exception as exc:
                return False, str(exc)

        def receive(result):
            if (
                not self.active
                or generation != self._generation
                or serial != self._tracking_job
            ):
                return

            self._busy = False
            self.busyChanged.emit()

            ok, value = result

            if not ok:
                self.message.emit(f"{name}失败", str(value))
                return

            try:
                done(value)
            except Exception as exc:
                self.message.emit(
                    f"{name}结果处理失败",
                    str(exc),
                )

        try:
            self.app._submit(name, execute, receive)
        except Exception as exc:
            self._busy = False
            self.busyChanged.emit()
            self.message.emit(f"{name}失败", str(exc))

    @Slot(str)
    def maxDemand(self, scope):
        if not self.active or self.busy:
            return

        calculate = self._services.get("preview_demand")

        if not calculate:
            self.message.emit(
                "最大需量",
                "未接入原滑动窗口需量计算服务。",
            )
            return

        indices = self._session.scope_indices(scope)

        if not indices:
            self.message.emit("提示", "没有勾选任何分组")
            return

        plans = [
            self._plan(idx)
            for idx in sorted(indices)
        ]

        def ready(values):
            changed = self._session.settings.apply_demand(
                values
            )

            self._session.form["billing_enabled"] = True
            self._session.sync_editor()

            self.viewChanged.emit()
            self._invalidate(changed)

            self.notify.emit(
                f"已设置 {len(changed)} 个分组的容量线",
                "success",
            )

        # P0-3 K4：只在 cfg 里显式设过 demand_policy 时才传（默认 Conventions 的 strict
        # 不等价旧的 None → 不能无条件传）。
        policy = getattr(self.app, "_convention_explicit", {}).get("demand_policy")

        def calculate_with_policy(array, labels):
            if policy:
                try:
                    return calculate(array, labels, demand_policy=policy)
                except TypeError:
                    pass
            return calculate(array, labels)

        self._job(
            "计算最大需量",
            lambda: calculate_demand(plans, calculate_with_policy),
            ready,
        )

    @Slot()
    def executeCleaning(self):
        if not self.active or self.busy:
            return

        cleaner = self._services.get("preview_clean_mad")

        if not cleaner:
            self.message.emit(
                "数据清洗",
                "未接入 Ultra MAD 清洗算法。",
            )
            return

        session = self._session

        if not session.form["clean_enabled"]:
            return

        indices = session.scope_indices("same_asset")

        # 再次执行清洗时，必须从未清洗的数据开始。
        plans = [
            replace(
                self._plan(idx),
                override=session.resampled.get(idx),
            )
            for idx in sorted(indices)
        ]

        mode = session.form["clean_mode"]
        threshold = session.form["clean_threshold"]

        self._clean_status = "正在清洗…"
        self.viewChanged.emit()

        def ready(result):
            cleaned, stats = result

            changed = session.set_cleaned(cleaned, stats)

            self._clean_status = cleaning_status(
                stats,
                threshold,
            )

            self.viewChanged.emit()
            self._invalidate(changed)

        self._job(
            "数据清洗",
            lambda: clean_asset(
                plans,
                cleaner,
                mode,
                threshold,
            ),
            ready,
        )

    @Slot(int)
    def applyPrecision(self, minutes):
        if not self.active or self.busy:
            return

        resample = self._services.get("preview_resample")

        if not resample:
            self.message.emit(
                "精度转换",
                "未接入原负荷数据重采样服务。",
            )
            return

        idx = self._session.current

        plan = replace(
            self._plan(idx),
            override=self._session.resampled.get(idx),
        )

        def ready(data):
            self._session.set_resampled(idx, data)
            self._clean_status = ""

            self.viewChanged.emit()
            self._invalidate({idx})

            self.notify.emit(
                f"已转为 {minutes} 分钟",
                "success",
            )

        self._job(
            "数据精度转换",
            lambda: resample_group(
                plan, resample, minutes
            ),
            ready,
        )

    @Slot(bool)
    def setGridMode(self, enabled):
        self._grid_mode = bool(enabled)

        if enabled and self.active:
            valid = sorted(
                self._session.selection.selectable()
            )

            if self._session.current in valid:
                self._grid_page = (
                    valid.index(self._session.current)
                    // self._grid_size
                )

            self._request_grid()

        self.gridChanged.emit()

    @Slot(int)
    def setGridPage(self, page):
        if not self.active:
            return

        self._grid_page = max(
            0,
            min(int(page), self.gridPages - 1),
        )

        self._request_grid()
        self.gridChanged.emit()

    def _request_grid(self):
        if not self.active:
            return

        for idx in reversed(self._grid_indices()):
            if not self._queue.url(idx, thumb=True):
                self._queue.schedule(
                    self._plan(idx),
                    priority=True,
                )

    @Slot()
    def copyImage(self):
        if not self.active:
            return

        image = self._queue.image(
            self._session.current
        )

        if image.isNull():
            self.notify.emit("当前没有可复制的图像", "warning")
            return

        QGuiApplication.clipboard().setImage(image)

        self.notify.emit(
            "已复制到剪贴板", "success"
        )

    @Slot(str, str)
    def exportFile(self, kind, path):
        if not self.active or self.busy:
            return

        path = self.app._norm(path)

        if not path:
            return

        idx = self._session.current
        plan = self._plan(idx)

        def ready(saved):
            self.notify.emit(
                f"已保存：{saved}",
                "success",
            )

            if kind == "xlsx":
                QDesktopServices.openUrl(
                    QUrl.fromLocalFile(saved)
                )

        if kind == "png":
            image = self._queue.image(idx)

            if image.isNull():
                self.message.emit(
                    "保存失败",
                    "当前图像尚未生成。",
                )
                return

            def save():
                if not image.save(path, "PNG"):
                    raise OSError("PNG 写入失败")

                return path

            self._job("导出 PNG", save, ready)
            return

        if kind == "csv":
            self._job(
                "导出图表数据",
                lambda: export_chart_csv(plan, path),
                ready,
            )
            return

        if kind == "xlsx":
            self._job(
                "导出中间宽表",
                lambda: export_midwide(plan, path),
                ready,
            )
            return

        if kind in ("svg", "pdf"):
            renderer = self._services.get("preview_vector")

            if not renderer:
                self.message.emit(
                    "矢量导出",
                    "尚未接入原矢量图绘制服务。",
                )
                return

            self._job(
                f"导出 {kind.upper()}",
                lambda: export_vector(
                    plan, path, kind, renderer
                ),
                ready,
            )
            return

        self.message.emit("导出失败", "未知的导出格式")

    @Slot()
    def exportMidwide(self):
        if not self.active:
            return

        session = self._session
        folder = session.form["output_dir"].strip()

        if not folder:
            self.message.emit("提示", "请先设置输出目录")
            return

        try:
            Path(folder).mkdir(parents=True, exist_ok=True)

            group = session.current_group

            asset = re.sub(
                r'[<>:"/\\|?*]',
                "_",
                group.asset_label,
            )

            month = re.sub(
                r'[<>:"/\\|?*]',
                "_",
                group.month.replace("-", ""),
            )

            path = Path(folder) / (
                f"中间宽表_{asset}_{month}.xlsx"
            )

            self.exportFile("xlsx", str(path))

        except OSError as exc:
            self.message.emit("导出失败", str(exc))

    @Slot(str)
    def setOutputDir(self, path):
        if not self.active:
            return

        path = self.app._norm(path)

        if not path:
            return

        self._session.set_field("output_dir", path)

        self._recent_dirs = update_recent(
            self._recent_dirs,
            [path],
        )

        self.viewChanged.emit()
        self.templatesChanged.emit()

    @Slot(str)
    def createFolder(self, name):
        if not self.active:
            return

        try:
            folder = create_child_directory(
                self._session.form["output_dir"],
                name,
            )

            self.setOutputDir(folder)
            self.notify.emit("已创建文件夹", "success")

        except Exception as exc:
            self.message.emit("新建文件夹失败", str(exc))

    @Slot()
    def openOutputDir(self):
        if not self.active:
            return

        path = self._session.form["output_dir"]

        if not os.path.isdir(path):
            self.message.emit(
                "提示",
                "目录不存在，将在生成时创建。",
            )
            return

        if not QDesktopServices.openUrl(
            QUrl.fromLocalFile(path)
        ):
            self.message.emit("打开目录失败", path)

    def _read_templates(self):
        try:
            if self._templates_path.is_file():
                raw = read_json(self._templates_path)

                if isinstance(raw, dict):
                    self._templates = {
                        str(name): settings
                        for name, settings in raw.items()
                        if isinstance(settings, dict)
                    }
        except Exception as exc:
            self.app._log(
                f"预览模板读取失败：{exc}", "warning"
            )

    def _store_template(self, name, settings):
        name = str(name).strip()

        if not name:
            raise ValueError("模板名称不能为空")

        if len(name) > 100:
            raise ValueError("模板名称不能超过 100 字")

        new_templates = dict(self._templates)
        new_templates[name] = copy.deepcopy(settings)

        self._templates_path.parent.mkdir(
            parents=True, exist_ok=True
        )

        write_json(
            self._templates_path,
            new_templates,
        )

        self._templates = new_templates
        self.templatesChanged.emit()

    @Slot(str)
    def saveTemplate(self, name):
        if not self.active:
            return

        try:
            self._store_template(
                name,
                self._session.template(),
            )

            self.notify.emit("模板保存成功", "success")

        except Exception as exc:
            self.message.emit("保存模板失败", str(exc))

    @Slot(str)
    def loadTemplate(self, name):
        if not self.active or not name:
            return

        try:
            settings = self._templates[name]

            self._session.load_template(settings)

            self.viewChanged.emit()
            self._invalidate()

        except Exception as exc:
            self.message.emit("加载模板失败", str(exc))

    @Slot(str)
    def previewTemplate(self, name):
        settings = self._templates.get(name)

        if not settings:
            self.message.emit("提示", "请先选择一个模板")
            return

        def yes(key, default=False):
            return "是" if settings.get(key, default) else "否"

        labels = {
            "none": "不突出",
            "weekend": "突出周末",
            "holiday": "突出周末+节假日",
            "grouped": "统一分组（三色）",
        }

        text = "\n".join([
            f"模板名称：{name}",
            f"倍率：{settings.get('multiplier', 1.0)}",
            f"显示每日曲线：{yes('show_daily', True)}",
            f"显示平均曲线：{yes('show_avg', True)}",
            f"显示最大需量：{yes('show_max_demand')}",
            f"标记异常值：{yes('mark_anomalies')}",
            f"启用容量线：{yes('billing_enabled')}",
            f"容量值：{settings.get('capacity_value', 0.0)}",
            (
                "突出模式："
                + labels.get(
                    settings.get("highlight_mode", "none"),
                    "不突出",
                )
            ),
            f"标题模板：{settings.get('title_template', '')}",
            f"文件名模板：{settings.get('filename_template', '')}",
        ])

        self.message.emit("模板预览", text)

    @Slot(str, str)
    def exportTemplate(self, name, path):
        if name not in self._templates:
            self.message.emit("提示", "请先选择模板")
            return

        settings = copy.deepcopy(self._templates[name])
        path = self.app._norm(path)

        self._job(
            "导出模板",
            lambda: export_template(settings, path),
            lambda saved: self.notify.emit(
                f"已导出：{saved}",
                "success",
            ),
        )

    @Slot(str, str)
    def importTemplate(self, path, name):
        if not self.active:
            return

        path = self.app._norm(path)

        def ready(settings):
            # 使用临时会话校验，防止坏模板污染当前配置。
            candidate = PreviewSession(
                self._session.summaries,
                fit_names=self._session.fit_names,
            )

            candidate.load_template(settings)

            self._store_template(name, settings)
            self.loadTemplate(name)

            self.notify.emit("模板导入成功", "success")

        self._job(
            "导入模板",
            lambda: import_template(path),
            ready,
        )

    @Slot()
    def resetDefaults(self):
        if not self.active or self.busy:
            return

        session = self._session

        session.settings.apply(
            "mult",
            range(session.count),
            1.0,
            as_global=True,
        )

        session.settings.apply(
            "bill",
            range(session.count),
            None,
            as_global=True,
        )

        session.form["output_dir"] = session.initial_output_dir
        session.form["title_template"] = ""
        session.form["billing_enabled"] = False

        session.sync_editor()

        self.viewChanged.emit()
        self._invalidate()

        self.notify.emit("已恢复默认设置", "success")

    @Slot(str)
    def invoke(self, name):
        if not self.active or self.busy:
            return

        names = {
            "strategy": "preview_strategy_manager",
            "professional": "preview_professional",
            "analyze": "preview_professional",
            "fusion": "preview_fusion",
            "desensitize": "preview_desensitize",
        }

        key = names.get(name)

        if not key:
            return

        service = self._services.get(key)

        if not service:
            self.message.emit(
                "功能未连接",
                f"尚未接入 {key}。",
            )
            return

        try:
            value = service({
                "action": name,
                "session": self._session,
                "provider": self._provider,
                "token": self._token,
            })

            if name == "strategy":
                selected = (
                    value
                    or self._session.form["province_name"]
                    or "无"
                )

                self.setProvince(selected)
                self.viewChanged.emit()

        except Exception as exc:
            self.message.emit("操作失败", str(exc))

    @Slot()
    def installHoliday(self):
        if self.active:
            self.installHolidayRequested.emit()

    @Slot()
    def finish(self):
        if not self.active or self.busy:
            return

        try:
            session = self._session
            result = session.result()

            folder = Path(result["output_dir"])
            folder.mkdir(parents=True, exist_ok=True)

            if not folder.is_dir():
                raise ValueError("输出目录无效")

            # 当前会话有数据层覆盖时，不能默默让 Runner
            # 使用未清洗、未转换的原始数据生成最终图表。
            overrides = {
                idx: session.data_override(idx)
                for idx in result["selected_indices"]
                if session.data_override(idx) is not None
            }

            if overrides:
                commit = self._services.get(
                    "preview_commit_overrides"
                )

                if not commit:
                    raise ValueError(
                        "当前存在清洗或精度转换结果，"
                        "但生成管线尚未接入数据覆盖提交接口。"
                        "不能使用原始数据冒充当前预览生成。"
                    )

                # 该服务必须验证并原子提交，不能在失败时部分生效。
                commit(
                    self.app._runner,
                    overrides,
                )

            token = self._token

            # 普通 Python 调用，不经 QML QVariantMap 往返，
            # 保留整数键、枚举和 price_periods 的原类型。
            self.app.answer(token, result)

            pending = self.app._pending_dialog

            if pending and pending["ui_token"] == token:
                return

            self.app._cfg.update(
                session.persisted_settings()
            )

            self.app._cfg["recent_output_dirs"] = (
                update_recent(
                    self._recent_dirs,
                    [result["output_dir"]],
                )
            )

            self.app._save()
            self.app.settingsChanged.emit()

            self.stop()

        except Exception as exc:
            self.message.emit("无法生成图表", str(exc))

    @Slot()
    def reject(self):
        if not self.active:
            return

        token = self._token

        self.stop()
        self.app.cancelDialog(token)

    @Slot()
    def remap(self):
        if not self.active or self.busy:
            return

        self.remapRequested.emit()
