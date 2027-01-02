# -*- coding: utf-8 -*-
from __future__ import annotations

import copy
import json
import logging
import os
import sys
import threading

from PySide6.QtCore import (
    QAbstractListModel, QModelIndex, QObject, Property,
    QProcess, QRunnable, QSettings, QThreadPool, QTimer,
    QUrl, Qt, Signal, Slot,
)
from PySide6.QtGui import QDesktopServices

from pro.imaging.group_scheduler import GroupScheduler
from pro.model.preview_settings import (
    MODES,
    PreviewSession,
    capacity_input,
    date_panel_html,
    load_template_json,
    mult_input,
    periods_fingerprint,
    render_fingerprint,
    sanitize_template_settings,
)

log = logging.getLogger(__name__)


class PreviewTreeModel(QAbstractListModel):
    ROLE_NAMES = (
        "parentRow",
        "groupIndex",
        "assetName",
        "labelText",
        "checkValue",
        "canCheck",
        "expandedRow",
        "statusText",
        "currentRow",
        "markedRow",
    )

    def __init__(self, parent=None):
        super().__init__(parent)

        self.rows = []
        self._positions = {}
        self._current = -1
        self._marked = set()
        self._anchor = -1

        self._roles = {
            int(Qt.UserRole) + 1 + i: name.encode()
            for i, name in enumerate(self.ROLE_NAMES)
        }

        self._keys = {
            role: name.decode()
            for role, name in self._roles.items()
        }

    def roleNames(self):
        return self._roles

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self.rows)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None

        pos = index.row()

        if not 0 <= pos < len(self.rows):
            return None

        row = self.rows[pos]
        name = self._keys.get(role)

        if role == Qt.DisplayRole:
            return row["labelText"]

        if name == "currentRow":
            return (
                not row["parentRow"]
                and row["groupIndex"] == self._current
            )

        if name == "markedRow":
            return self._row_key(row) in self._marked

        return row.get(name)

    @staticmethod
    def _row_key(row):
        return (
            ("asset", row["assetName"])
            if row["parentRow"]
            else ("group", row["groupIndex"])
        )

    def rebuild(self, selection=None):
        self.beginResetModel()

        self.rows = selection.rows() if selection else []

        self._positions = {
            row["groupIndex"]: pos
            for pos, row in enumerate(self.rows)
            if not row["parentRow"]
        }

        self._anchor = -1

        self.endResetModel()

    def reset_marks(self):
        self._marked.clear()
        self._anchor = -1

    def refresh_checks(self, selection):
        grouped = selection.groups()

        for row in self.rows:
            if row["parentRow"]:
                row["checkValue"] = selection.parent_state(
                    grouped.get(row["assetName"], [])
                )
            else:
                row["checkValue"] = (
                    2 if row["groupIndex"] in selection.checked else 0
                )

        self._refresh_all()

    def _refresh_all(self):
        if self.rows:
            self.dataChanged.emit(
                self.index(0, 0),
                self.index(len(self.rows) - 1, 0),
            )

    def set_current(self, idx):
        old = self._current
        self._current = idx

        for group in (old, idx):
            pos = self._positions.get(group)
            if pos is not None:
                model_index = self.index(pos, 0)
                self.dataChanged.emit(model_index, model_index)

    def set_status(self, idx, text):
        pos = self._positions.get(idx)

        if pos is None:
            return

        self.rows[pos]["statusText"] = text

        index = self.index(pos, 0)
        self.dataChanged.emit(index, index)

    def select_row(self, pos, ctrl=False, shift=False):
        if not 0 <= pos < len(self.rows):
            return

        key = self._row_key(self.rows[pos])

        if shift and self._anchor >= 0:
            low, high = sorted((self._anchor, pos))
            keys = {
                self._row_key(row)
                for row in self.rows[low:high + 1]
            }

            if ctrl:
                self._marked |= keys
            else:
                self._marked = keys

        elif ctrl:
            if key in self._marked:
                self._marked.remove(key)
            else:
                self._marked.add(key)

            self._anchor = pos

        else:
            self._marked = {key}
            self._anchor = pos

        self._refresh_all()

    @Slot(int, result=int)
    def positionOf(self, idx):
        return self._positions.get(idx, -1)


class SettingsFacade(QObject):
    """给原专业模式窗口提供兼容的 QObject 设置接口。"""

    settingsChanged = Signal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.model = settings

    def __getattr__(self, name):
        model = self.__dict__.get("model")

        if model is None:
            raise AttributeError(name)

        attr = getattr(model, name)

        if callable(attr) and name.startswith(
            ("set_", "clear_", "undo_", "apply_")
        ):
            def wrapped(*args, **kwargs):
                result = attr(*args, **kwargs)
                self.settingsChanged.emit()
                return result

            return wrapped

        return attr


class _AuxRelay(QObject):
    finished = Signal(int, str, object, str)


class _AuxTask(QRunnable):
    def __init__(self, serial, kind, function, relay):
        super().__init__()
        self.serial = serial
        self.kind = kind
        self.function = function
        self.relay = relay

    def run(self):
        result = None
        error = ""

        try:
            result = self.function()
        except Exception as exc:
            error = str(exc)

        self.relay.finished.emit(
            self.serial, self.kind, result, error
        )


class PreviewBridge(QObject):
    changed = Signal()
    activeChanged = Signal()
    imageChanged = Signal()
    cacheChanged = Signal()
    holidayChanged = Signal()

    notice = Signal(str, str)
    prompt = Signal(str, str, str)
    dismiss = Signal()

    def __init__(self, app, services=None):
        super().__init__(app)

        self.app = app
        self.services = services
        self.session = None
        self.provider = None

        self._tree = PreviewTreeModel(self)

        self.queue = GroupScheduler(self)
        self.queue.ready.connect(self._image_ready)
        self.queue.failed.connect(self._image_failed)
        self.queue.changed.connect(self.cacheChanged)
        self.queue.drained.connect(self._flush_reply)

        self._provider_lock = threading.RLock()

        self._active = False
        self._token = None
        self._channel = None
        self._pending_reply = None
        # 导出确认「返回预览窗口」时保留上次确定过的会话（新 token 重绑）
        self._retained_session = None

        self._url = ""
        self._error = ""
        self._dates = None
        self._date_html = ""

        self._templates = []
        self._provinces = []
        self._periods = {}
        self._period_fp = {}

        self._pending_template = None
        self._professional_owner = None
        self._facade = None

        self._preload_seen = set()

        self._preload = QTimer(self)
        self._preload.setInterval(800)
        self._preload.timeout.connect(self._preload_step)

        self._title_timer = QTimer(self)
        self._title_timer.setSingleShot(True)
        self._title_timer.setInterval(220)
        self._title_timer.timeout.connect(self._title_changed)

        self._process = None
        self._retry = False
        self._install_text = ""
        self._holiday_available = False

        self._timeout = QTimer(self)
        self._timeout.setSingleShot(True)
        self._timeout.timeout.connect(self._install_timeout)

        self._aux_pool = QThreadPool(self)
        self._aux_pool.setMaxThreadCount(1)

        self._aux_relay = _AuxRelay(self)
        self._aux_relay.finished.connect(
            self._aux_finished, Qt.QueuedConnection
        )

        self._serial = 0
        self._aux_busy = False
        self._aux_outstanding = 0
        self._peak_indices = []

        self._geometry = QSettings("LoomGrid", "Pro")

    @Property(bool, notify=activeChanged)
    def active(self):
        return self._active

    @Property(QObject, constant=True)
    def tree(self):
        return self._tree

    @Property(str, notify=imageChanged)
    def imageUrl(self):
        return self._url

    @Property(str, notify=imageChanged)
    def imageError(self):
        return self._error

    @Property(str, notify=imageChanged)
    def dateHtml(self):
        return self._date_html

    @Property(str, notify=cacheChanged)
    def cacheText(self):
        session = self.session

        total = (
            len(session.summaries) - len(session.selection.no_data)
            if session else 0
        )

        return f"已缓存: {self.queue.cached_count} / {total}"

    @Property(bool, notify=holidayChanged)
    def installing(self):
        return self._process is not None

    @Property(bool, notify=holidayChanged)
    def holidayAvailable(self):
        return self._holiday_available

    @Property(str, notify=holidayChanged)
    def installText(self):
        return self._install_text

    @Property("QVariantMap", notify=changed)  # type: ignore[arg-type]
    def geometryState(self):
        store = self._geometry

        return {
            "width": store.value("preview/width", 1200, type=int),
            "height": store.value("preview/height", 800, type=int),
            "x": store.value("preview/x", -1, type=int),
            "y": store.value("preview/y", -1, type=int),
            "left": store.value("preview/left", 460, type=int),
            "maximized": store.value(
                "preview/maximized", False, type=bool
            ),
        }

    @Slot("QVariantMap")
    def saveGeometryState(self, state):
        for key in ("width", "height", "x", "y", "left", "maximized"):
            if key in state:
                self._geometry.setValue(
                    "preview/" + key, state[key]
                )

        self._geometry.sync()

    @Property("QVariantMap", notify=changed)  # type: ignore[arg-type]
    def view(self):
        s = self.session

        if s is None:
            return {
                "index": -1,
                "count": 0,
                "options": {},
                "templates": [""],
                "provinces": ["无"],
                "assets": [],
                "checkedCount": 0,
                "mult": 1.0,
                "capacity": 0.0,
                "auxBusy": False,
            }

        try:
            preview_title = s.title_preview(
                self.services.parse_title
            )
        except Exception as exc:
            preview_title = f"预览: {exc}"

        idx = s.current

        return {
            "index": idx,
            "count": len(s.summaries),
            "indexText": (
                f"{idx + 1} / {len(s.summaries)}"
                if s.valid else "0 / 0"
            ),
            "checkedCount": len(s.selection.checked),
            "assets": s.selection.assets(),
            "search": s.selection.search,
            "sortIndex": (
                1 if s.selection.sort_key == "按月份" else 0
            ),
            "infoHtml": s.info_html(),
            "options": copy.deepcopy(s.options),
            "highlightIndex": MODES.index(
                s.options["highlight_mode"]
            ),
            "mult": s.mult_draft,
            "capacity": s.capacity_draft,
            "billEnabled": s.bill_enabled,
            "customMult": (
                s.valid and s.settings.has_custom_mult(idx)
            ),
            "customBill": (
                s.valid and s.settings.has_custom_bill(idx)
            ),
            "templates": [""] + self._templates,
            "templateIndex": (
                self._templates.index(s.template_name) + 1
                if s.template_name in self._templates else 0
            ),
            "templateName": s.template_name,
            "provinces": ["无"] + self._provinces,
            "provinceIndex": (
                self._provinces.index(s.province) + 1
                if s.province in self._provinces else 0
            ),
            "outputDir": s.output_dir,
            "outputUrl": QUrl.fromLocalFile(
                s.output_dir
            ).toString(),
            "classify": s.classify,
            "title": s.title,
            "filename": s.filename,
            "titlePreview": preview_title,
            "filenameWarning": s.filename_warning(),
            "auxBusy": self._aux_busy,
        }

    @Slot(int, "QVariantMap", result=bool)
    def begin(self, token, payload):
        if self._active:
            return False

        if self._pending_reply is not None:
            return False

        try:
            if self.services is None:
                from pro.bridge.preview_services_native import NativePreviewServices
                self.services = NativePreviewServices()

            if self._professional_owner is None:
                from pro.bridge.professional_owner import ProfessionalOwner
                self._professional_owner = ProfessionalOwner(self.services, self)
                self._professional_owner.error.connect(self._professional_error)

            runner = self.app._runner

            if runner is None:
                raise RuntimeError("预览请求没有关联的运行任务")

            summaries = list(runner.summaries)
            self.provider = runner.data_provider

            if self.provider is None:
                raise RuntimeError("当前运行任务没有数据提供器")

            payload = dict(payload or {})

            self.queue.reset()
            self.queue.max_cache = max(
                1, self.services.cache_size
            )

            self._serial += 1
            self._token = int(token)
            self._channel = self.app._channel

            # 显式 initial_multiplier / global_multiplier 优先；
            # 普通预览两者都没给时，从配置恢复上次的 last_multiplier。
            initial_multiplier = payload.get(
                "initial_multiplier",
                payload.get("global_multiplier"),
            )

            if initial_multiplier is None:
                initial_multiplier = self.services.cfg.app_set(
                    "last_multiplier", 1.0
                )

            self.session = PreviewSession(
                summaries,
                self.services.cfg,
                initial_multiplier=initial_multiplier,
                initial_show_max_demand=payload.get(
                    "initial_show_max_demand",
                    payload.get("show_max_demand", False),
                ),
                output_dir=payload.get(
                    "initial_output_dir",
                    payload.get("output_dir", ""),
                ),
                no_data_indices=(
                    payload.get("no_data_indices") or ()
                ),
                defaults=self.services.defaults,
            )

            self._retained_session = None

            self._facade = SettingsFacade(
                self.session.settings, self
            )
            self._facade.settingsChanged.connect(
                self._professional_settings_changed
            )

            self._templates = list(
                self.services.cfg.get_template_names()
            )

            self._provinces = list(
                self.services.cfg.provinces()
            )

            self._holiday_available = (
                self.services.holiday_available()
            )

            self._install_text = (
                "" if self._holiday_available else
                "⚠ 节假日识别需要安装 chinesecalendar 库"
            )

            self._retry = False
            self._pending_template = None
            self._aux_busy = False
            self._preload_seen.clear()

            self._rebuild_periods()

            self._url = ""
            self._error = ""
            self._dates = None
            self._date_html = ""

            self._active = True

            self._tree.reset_marks()
            self._tree.rebuild(self.session.selection)
            self._tree.set_current(self.session.current)

            self.activeChanged.emit()
            self.changed.emit()
            self.imageChanged.emit()
            self.holidayChanged.emit()
            self.cacheChanged.emit()

            if self.session.valid:
                self._schedule(self.session.current)
                self._restart_preload()

            return True

        except Exception as exc:
            log.exception("无法打开预览窗口")
            self.app.logLine.emit(f"预览初始化失败：{exc}")
            self.app.cancelDialog(token)
            self._active = False
            self.activeChanged.emit()
            return False

    def _set_status(self, idx, text):
        self.session.selection.status[idx] = text
        self._tree.set_status(idx, text)

    def _rebuild_periods(self):
        s = self.session

        self._periods = {}
        self._period_fp = {}

        for idx in range(len(s.summaries)):
            periods = s.periods_for(
                idx, self.services.parse_month
            )

            self._periods[idx] = copy.deepcopy(periods)
            self._period_fp[idx] = periods_fingerprint(periods)

    def _restart_preload(self):
        if self._active:
            self._preload.start()

    def _preload_step(self):
        s = self.session

        if not self._active or not s or not s.valid:
            self._preload.stop()
            return

        total = len(s.summaries)

        # P-opt-5（v0.6.1）：GroupScheduler 有 2 个绘图槽（线程池 2）。旧实现每个 800ms
        # tick 只排 1 张，另一槽要空等到下个 tick。现在一个 tick 里把空槽补满。
        while self.queue.inflight < 2:
            picked = None

            for offset in range(1, total + 1):
                idx = (s.current + offset) % total

                if (
                    idx in s.selection.no_data
                    or idx in self._preload_seen
                    or self.queue.contains(idx)
                    or self.queue.rendering(idx)
                ):
                    continue

                picked = idx
                break

            if picked is None:
                self._preload.stop()
                return

            self._schedule(picked)

            # 没排进（例如窗口已失活）就停表，避免同一候选被反复挑中死循环。
            if picked not in self._preload_seen:
                self._preload.stop()
                return

    def _schedule(self, idx):
        s = self.session

        if (
            not self._active
            or s is None
            or not 0 <= idx < len(s.summaries)
        ):
            return

        if idx in s.selection.no_data:
            self._set_status(idx, "无数据")

            if idx == s.current:
                self._url = ""
                self._error = "该分组无有效数据"
                self._dates = None
                self._date_html = "<i>无法加载日期数据</i>"
                self.imageChanged.emit()

            return

        multiplier = s.settings.effective_multiplier(idx)
        billing = copy.deepcopy(
            s.settings.effective_billing(idx)
        )

        options = copy.deepcopy(s.options)
        periods = copy.deepcopy(
            self._periods.get(idx, [])
        )

        title = s.title

        fingerprint = render_fingerprint(
            multiplier, billing, options, periods, title
        )

        summary = s.summaries[idx]
        api = self.services.api
        provider = self.provider
        provider_lock = self._provider_lock

        def work(cancelled):
            from pro.imaging.group_render import render_group

            return render_group(
                api=api,
                summary=summary,
                provider=provider,
                options=options,
                multiplier=multiplier,
                billing=billing,
                periods=periods,
                title=title,
                cancelled=cancelled,
                provider_lock=provider_lock,
            )

        self._preload_seen.add(idx)

        if not self.queue.contains(idx):
            self._set_status(idx, "加载中...")

        if idx == s.current:
            self._url = ""
            self._error = ""
            self._dates = None
            self._date_html = ""
            self.imageChanged.emit()

        self.queue.request(
            idx, fingerprint, work,
            priority=(idx == s.current),
        )

    @Slot(int, str, object)
    def _image_ready(self, idx, url, dates):
        if not self._active:
            return

        self._set_status(idx, "已就绪")

        if idx == self.session.current:
            self._url = url
            self._error = ""
            self._dates = dates
            self._update_dates()
            self.imageChanged.emit()

    @Slot(int, str)
    def _image_failed(self, idx, message):
        if not self._active:
            return

        self._set_status(idx, f"错误: {message[:30]}...")

        if idx == self.session.current:
            self._url = ""
            self._error = message
            self._dates = None
            self._date_html = "<i>无法加载日期数据</i>"
            self.imageChanged.emit()

    def _update_dates(self):
        self._date_html = date_panel_html(
            self._dates,
            self.session.options,
            self.services.parse_date,
            self.services.day_type,
        )

    def _invalidate(self, indices=None, eager=False):
        s = self.session

        if indices is None:
            self.queue.reset()
            self._preload_seen.clear()
            targets = list(range(len(s.summaries)))

        else:
            targets = list(dict.fromkeys(indices))

            for idx in targets:
                self.queue.invalidate(idx)
                self._preload_seen.discard(idx)

        for idx in targets:
            self._set_status(
                idx,
                "无数据" if idx in s.selection.no_data
                else "等待加载...",
            )

        if s.current in targets:
            self._schedule(s.current)

        if eager:
            for idx in targets:
                if idx != s.current:
                    self._schedule(idx)

        self._restart_preload()

    def _navigate(self, idx):
        s = self.session

        old_asset = (
            s.current_summary.asset_value if s.valid else None
        )

        if not s.navigate(idx):
            return

        self._tree.set_current(idx)
        self._schedule(idx)

        if s.current_summary.asset_value != old_asset:
            self._sync_professional()

    def _title_changed(self):
        if self._active:
            self._invalidate()

    def _set_province(self, index):
        if not 0 <= index <= len(self._provinces):
            return

        province = (
            None if index == 0 else self._provinces[index - 1]
        )

        s = self.session

        if s.province == province:
            return

        old_fp = self._period_fp.copy()
        s.province = province

        self._rebuild_periods()

        changed = [
            idx for idx, fp in self._period_fp.items()
            if fp != old_fp.get(idx)
        ]

        if changed:
            self._invalidate(changed, eager=True)

        # 省份变更后同步已开的专业窗口（旧：只在切换资产时 _sync_professional，
        # 专业窗仍用旧省份算分时；v0.6.1 修 P-11）。
        self._sync_professional()

    @staticmethod
    def _local_path(value):
        if isinstance(value, QUrl):
            return value.toLocalFile()

        value = str(value or "")

        if value.startswith("file:"):
            return QUrl(value).toLocalFile()

        return value

    def _apply(self, kind, scope):
        s = self.session
        indices = s.scope_indices(scope)

        if not indices:
            self.notice.emit("提示", "没有选中任何分组")
            return

        if kind == "mult":
            value = s.mult_draft
            indices = s.apply_multiplier(scope)

            text = (
                f"已将全局倍率设置为 {value}。"
                if scope == "all" else
                f"已将倍率 {value} 应用到 {len(indices)} 个分组。"
            )

        else:
            enabled = s.bill_enabled
            value = s.capacity_draft
            indices = s.apply_billing(scope)

            text = (
                f"已将容量线 {value} 应用到 {len(indices)} 个分组。"
                if enabled else
                f"已清除 {len(indices)} 个分组的容量设置。"
            )

        if scope == "all":
            self._invalidate()
        else:
            self._invalidate(
                indices,
                eager=(scope == "selected"),
            )

        self.notice.emit("已应用", text)

    def _undo(self, kind):
        s = self.session

        if not s.valid:
            return

        success = (
            s.settings.undo_last_mult(s.current)
            if kind == "mult"
            else s.settings.undo_last_bill(s.current)
        )

        if success:
            s.refresh_inputs()
            self._invalidate([s.current])

            label = "倍率" if kind == "mult" else "容量"
            self.notice.emit(
                "已撤销", f"已撤销最后一次{label}更改。"
            )

    def _start_aux(self, kind, function):
        if self._aux_busy:
            return

        self._aux_busy = True
        self._aux_outstanding += 1

        task = _AuxTask(
            self._serial,
            kind,
            function,
            self._aux_relay,
        )

        self._aux_pool.start(task)
        self.changed.emit()

    def _peak(self, scope):
        s = self.session
        indices = s.scope_indices(scope)

        if not indices:
            self.notice.emit("提示", "没有勾选任何分组")
            return

        self._peak_indices = indices

        multipliers = {
            idx: s.settings.effective_multiplier(idx)
            for idx in indices
        }

        summaries = list(s.summaries)
        provider = self.provider
        provider_lock = self._provider_lock

        def calculate():
            from pro.imaging.group_render import calculate_peaks

            return calculate_peaks(
                summaries, provider, multipliers, provider_lock
            )

        self._start_aux("peak", calculate)

    def _midwide(self):
        s = self.session

        if not s.valid:
            return

        summary = s.current_summary
        provider = self.provider
        directory = s.output_dir
        provider_lock = self._provider_lock

        def export():
            from pro.imaging.group_render import export_midwide

            return export_midwide(
                summary, provider, directory, provider_lock
            )

        self._start_aux("midwide", export)

    @Slot(int, str, object, str)
    def _aux_finished(self, serial, kind, result, error):
        self._aux_outstanding = max(
            0, self._aux_outstanding - 1
        )

        if serial != self._serial or not self._active:
            self._flush_reply()
            return

        self._aux_busy = False

        if error:
            self.notice.emit("操作失败", error)

        elif kind == "peak":
            self.session.apply_peak_values(result)
            self._invalidate(self._peak_indices)

            self.notice.emit(
                "已设置",
                f"已将 {len(result)} 个分组的容量线设置为当月最大需量",
            )

        elif kind == "midwide":
            QDesktopServices.openUrl(
                QUrl.fromLocalFile(result)
            )

            self.notice.emit(
                "已导出", f"中间宽表已保存至：\n{result}"
            )

        self.changed.emit()
        self._flush_reply()

    def _load_template(self, name):
        if not name:
            self.session.template_name = ""
            return

        settings = self.services.cfg.get_template(name)

        if not settings:
            return

        if not self.session.load_template(settings):
            return

        self.session.template_name = name

        # facade 对象保持稳定，专业窗口不持有已失效的模型。
        self._facade.model = self.session.settings

        self._title_timer.stop()
        self._invalidate()
        # 已开的专业窗口还持有旧的 PerGroupSettings；把新 settings 推过去，
        # 它的轮询/重算就能看到新模板，而不是等下次重开。
        self._sync_professional()

    def _save_template(self, name, imported=False):
        name = name.strip()

        if not name:
            return

        settings = (
            self._pending_template
            if imported else self.session.make_template()
        )

        if settings is None:
            return

        self.services.cfg.save_template(name, settings)

        self._templates = list(
            self.services.cfg.get_template_names()
        )

        if imported:
            self._pending_template = None
            self._load_template(name)
            self.notice.emit(
                "已导入", f"模板“{name}”导入成功。"
            )
        else:
            self.session.template_name = ""
            self.notice.emit(
                "已保存", f"模板“{name}”保存成功。"
            )

    def _read_template(self, path):
        self._pending_template = None
        settings = load_template_json(path)

        if not isinstance(settings, dict) or "show_daily" not in settings:
            raise ValueError("无效的模板文件格式")

        self._pending_template = sanitize_template_settings(
            settings
        )

        self.prompt.emit(
            "importTemplate",
            "导入模板",
            os.path.basename(path).replace(".json", ""),
        )

    def _export_template(self, path):
        name = self.session.template_name

        if not name:
            self.notice.emit(
                "提示", "请先从模板列表中选择一个模板再导出。"
            )
            return

        settings = self.services.cfg.get_template(name)

        if not settings:
            return

        with open(path, "w", encoding="utf-8") as stream:
            json.dump(
                settings, stream,
                ensure_ascii=False, indent=2,
            )

        self.notice.emit(
            "已导出", f"模板“{name}”已导出到:\n{path}"
        )

    def _manage(self):
        old = self.session.province

        accepted, selected = self.services.manage_strategies()

        if not accepted:
            # Pro 的策略编辑走主窗 StrategyManager（Native 实现恒 (False, None)）。
            # 至少给出提示，不再静默无操作（v0.6.1 修 P-02）。
            self.notice.emit(
                "管理策略",
                "策略编辑请在主窗口「工具 → 策略管理」中打开；预览窗暂不支持直接编辑。")
            return

        self._provinces = list(
            self.services.cfg.provinces()
        )

        if selected and selected in self._provinces:
            self.session.province = selected

        elif old in self._provinces:
            self.session.province = old

        else:
            self.session.province = None

        self._rebuild_periods()
        self._invalidate()

    def _professional_settings_changed(self):
        if self._active:
            self.session.refresh_inputs()
            self._invalidate()
            self.changed.emit()

    def _asset_summaries(self):
        s = self.session

        if not s.valid:
            return []

        asset = s.current_summary.asset_value

        return [
            summary for summary in s.summaries
            if summary.asset_value == asset
        ]

    def _professional_error(self, message):
        self.notice.emit("专业分析", str(message))

    def _professional_context(self):
        """专业分析块（ProfessionalOwner）要的上下文：当前资产/策略/参数快照。"""
        s = self.session
        options = self.services.api.PlotOptions(fit_types=[], **s.options)
        return {
            "summaries": self._asset_summaries(),
            "provider": self.provider,
            "config_manager": self.services.cfg,
            "settings_model": s.settings,
            "province_name": s.province or "无",
            "plot_options": options.to_dict(),
            "global_multiplier": s.settings.global_multiplier,
            "current_idx": s.current,
        }

    def _professional_mode(self):
        s = self.session

        if not s.valid:
            self.notice.emit(
                "提示", "请先选择一个有效的分组。"
            )
            return

        if not self._asset_summaries():
            self.notice.emit(
                "提示", "未找到该表号下的数据。"
            )
            return

        self._professional_owner.open(self._professional_context())

    def _sync_professional(self):
        owner = self._professional_owner

        if owner is None or owner.window is None:
            return

        owner.sync(self._professional_context())

    def _close_professional(self):
        if self._professional_owner is not None:
            self._professional_owner.close()

    def _help(self, topic):
        help_text = {
            "multiplier": (
                "倍率",
                "实际负荷 = 原始负荷 × 有效倍率。\n"
                "专属倍率优先于全局倍率。修改输入框后需要应用。",
            ),
            "bill_capacity": (
                "计费容量线",
                "容量线是人为设定的容量参考值。\n"
                "勾选复选框允许编辑；取消勾选后点击应用，"
                "用于清除对应范围的容量设置。\n"
                "清除专属容量后可能回退到表号的全局容量。",
            ),
            "show_max_demand": (
                "最大需量",
                "显示最大需量用于标记实际出现的最高负荷，"
                "不是设定目标。\n"
                "一键最大需量会把乘有效倍率后的当月峰值"
                "写入该分组专属容量。",
            ),
            "highlight_mode": (
                "日期突出",
                "不突出、突出周末、突出周末及节假日、"
                "统一按工作日/周末/节假日三色分组。\n"
                "快捷键：Ctrl+1～Ctrl+4。",
            ),
            "province": (
                "省份与分时时段",
                "按所选省份及每个分组的月份取得分时时段。\n"
                "未选择省份或月份无法解析时，不套用时段。",
            ),
        }

        title, text = help_text[topic]
        self.notice.emit(title, text)

    def _install(self, user=False):
        if self._process is not None:
            self.notice.emit("安装中", "安装已在进行中，请稍候。")
            return

        process = QProcess(self)

        self._process = process

        process.setProcessChannelMode(
            QProcess.MergedChannels
        )

        process.finished.connect(self._install_finished)
        process.errorOccurred.connect(self._install_error)

        args = ["-m", "pip", "install"]

        if user:
            args.append("--user")

        args.append("chinesecalendar")

        self._install_text = (
            "普通安装失败，尝试用户级安装 ..."
            if user else "正在安装 chinesecalendar ..."
        )

        self._timeout.start(120000)
        process.start(sys.executable, args)
        self.holidayChanged.emit()

    def _release_process(self, process):
        self._timeout.stop()

        if self._process is process:
            self._process = None

        process.deleteLater()

    def _install_error(self, error):
        process = self.sender()

        if process is not self._process:
            return

        if error == QProcess.FailedToStart:
            message = process.errorString()
            self._release_process(process)

            self._install_text = "安装进程启动失败"
            self.holidayChanged.emit()
            self.notice.emit("安装失败", message)

    def _install_finished(self, code, status):
        process = self.sender()

        if process is not self._process:
            return

        self._release_process(process)

        if not self._active:
            return

        if status == QProcess.NormalExit and code == 0:
            try:
                self.services.reload_holiday()
                self._holiday_available = True
                self._install_text = ""

                self._invalidate()

                self.notice.emit(
                    "安装成功",
                    "chinesecalendar 已安装成功，"
                    "现在可以使用节假日高亮。",
                )

            except ImportError:
                self._install_text = "安装成功，但需要重新启动程序"

                self.notice.emit(
                    "安装失败",
                    "安装成功但无法导入，请手动重新启动程序。",
                )

        elif status == QProcess.NormalExit and not self._retry:
            self._retry = True
            self._install(user=True)
            return

        else:
            self._install_text = "安装失败，可点击重新尝试"

            self.notice.emit(
                "安装失败",
                "安装失败，请手动在命令行执行："
                "pip install chinesecalendar。",
            )

        self.holidayChanged.emit()

    def _install_timeout(self):
        process = self._process

        if process is None:
            return

        self._process = None
        process.kill()
        process.deleteLater()

        self._install_text = "安装超时，请手动安装或检查网络。"
        self.holidayChanged.emit()

        self.notice.emit(
            "安装超时",
            "chinesecalendar 安装超时，请检查网络或稍后重试。",
        )

    @Slot(str, "QVariantMap")
    def command(self, operation, arguments):
        if not self._active or self.session is None:
            return

        if self._aux_busy:
            return

        try:
            self._execute(operation, dict(arguments or {}))
        except Exception as exc:
            log.exception("预览命令失败：%s", operation)
            self.notice.emit("操作失败", str(exc))

        self.changed.emit()

    def _execute(self, op, a):
        s = self.session
        selection = s.selection
        value = a.get("value")

        if op == "filter":
            selection.search = str(value or "")
            self._tree.rebuild(selection)

        elif op == "sort":
            selection.sort_key = (
                "按月份" if int(value) == 1 else "按表号"
            )
            selection.collapsed.clear()
            self._tree.rebuild(selection)
            self._navigate(0)

        elif op == "expand":
            selection.toggle_expanded(a["asset"])
            self._tree.rebuild(selection)

        elif op == "navigate":
            self._navigate(int(a["index"]))

        elif op == "rowSelect":
            self._tree.select_row(
                int(a["row"]),
                bool(a.get("ctrl")),
                bool(a.get("shift")),
            )

        elif op == "check":
            idx = int(a["index"])

            if idx == -1:
                selection.set_asset(
                    a["asset"], bool(a["checked"])
                )
            else:
                selection.set_group(
                    idx, bool(a["checked"])
                )

            self._tree.refresh_checks(selection)

        elif op == "allCheck":
            selection.set_all(bool(value))
            self._tree.refresh_checks(selection)

        elif op == "undoCheck":
            if selection.undo_check():
                self._tree.refresh_checks(selection)
            else:
                self.notice.emit(
                    "提示", "没有可恢复的勾选状态"
                )

        elif op == "assets":
            selection.select_assets(a.get("assets", []))
            self._tree.refresh_checks(selection)

        elif op == "summary":
            self.notice.emit("扫描摘要", s.scan_summary())

        elif op == "mult":
            s.mult_draft = mult_input(value)

        elif op == "capacity":
            if s.bill_enabled:
                s.capacity_draft = capacity_input(value)

        elif op == "billEnabled":
            s.bill_enabled = bool(value)
            s.refresh_billing()

        elif op == "applyMult":
            self._apply("mult", a["scope"])

        elif op == "applyBill":
            self._apply("bill", a["scope"])

        elif op == "undoMult":
            self._undo("mult")

        elif op == "undoBill":
            self._undo("bill")

        elif op == "peak":
            self._peak(a["scope"])

        elif op == "option":
            key = a["key"]

            if (
                key == "highlight_mode"
                and value in ("holiday", "grouped")
                and not self._holiday_available
            ):
                self.notice.emit(
                    "提示", "请先安装 chinesecalendar"
                )
                return

            if s.set_option(key, value):
                self._invalidate()

        elif op == "province":
            self._set_province(int(value))

        elif op == "manage":
            self._manage()

        elif op == "professional":
            self._professional_mode()

        elif op == "output":
            s.output_dir = self._local_path(value)

        elif op == "newFolder":
            name = str(value or "")

            if name:
                base = s.output_dir or os.path.expanduser("~")
                path = os.path.join(base, name)

                os.makedirs(path, exist_ok=True)
                s.output_dir = path

                self.notice.emit(
                    "已创建", f"文件夹已创建: {path}"
                )

        elif op == "openOutput":
            if os.path.isdir(s.output_dir):
                QDesktopServices.openUrl(
                    QUrl.fromLocalFile(s.output_dir)
                )
            else:
                self.notice.emit(
                    "提示", "目录不存在，将在生成时创建"
                )

        elif op == "classify":
            s.classify = bool(value)

        elif op == "title":
            s.title = str(value or "")
            self._title_timer.start()

        elif op == "filename":
            s.filename = str(value or "")

        elif op == "midwide":
            self._midwide()

        elif op == "loadTemplate":
            self._load_template(str(value or ""))

        elif op == "saveTemplate":
            self._save_template(str(value or ""))

        elif op == "readTemplate":
            self._read_template(self._local_path(value))

        elif op == "importTemplate":
            self._save_template(
                str(value or ""), imported=True
            )

        elif op == "exportTemplate":
            self._export_template(self._local_path(value))

        elif op == "installHoliday":
            if self._process is None:
                self._retry = False
            self._install()

        elif op == "help":
            self._help(a["topic"])

        else:
            raise ValueError(f"未知预览命令：{op}")

    def _shutdown(self):
        self._preload.stop()
        self._title_timer.stop()
        self._timeout.stop()

        process = self._process
        self._process = None

        if process is not None:
            process.kill()
            process.deleteLater()

        self._close_professional()

        if self._facade is not None:
            self._facade.deleteLater()
            self._facade = None

        self._pending_template = None

        self._active = False
        self._serial += 1

        self.queue.reset()

        self._url = ""
        self._error = ""
        self._date_html = ""

        self.imageChanged.emit()
        self.activeChanged.emit()
        self.holidayChanged.emit()

    @Slot(bool)
    def finish(self, accepted):
        if not self._active:
            return

        if accepted and self._aux_busy:
            self.notice.emit("提示", "请等待当前数据操作结束。")
            return

        if accepted:
            try:
                result = self.session.result()
                self.session.persist()

            except Exception as exc:
                self.notice.emit("提示", str(exc))
                return

        else:
            result = {"__cancelled__": True}

        if accepted:
            # 导出确认可以「返回预览窗口」：保留本次会话，回来后 resumeFor 重绑新 token。
            self._retained_session = self.session

        self._pending_reply = (
            self._channel,
            self._token,
            result,
        )

        self._shutdown()
        self.dismiss.emit()
        self._flush_reply()

    @Slot(int, "QVariantMap", result=bool)
    def resumeFor(self, token, highlight_flags=None):
        """导出确认「返回预览窗口」：复用上次 confirm 时的会话，绑新 token 重新激活。

        - 不重建 PreviewSession（保留已确认的预览设置与各分组勾选/倍率/容量）
        - highlight_flags：确认清单里改过的高亮，回写并用于刷新界面
        """
        if self._retained_session is None or self._active:
            return False

        try:
            self.session = self._retained_session
            self._retained_session = None

            # highlight_flags 由 Runner 的 _highlight_flags 权威持有（确认清单改动会先回写它，
            # 再带着 resume_preview 重新 ask）；此处不重复存一份。
            if highlight_flags:
                self.session.highlight_flags = {
                    int(k): bool(v) for k, v in highlight_flags.items()
                }
            self._serial += 1
            self._token = int(token)
            self._channel = self.app._channel

            self._facade = SettingsFacade(
                self.session.settings, self
            )
            self._facade.settingsChanged.connect(
                self._professional_settings_changed
            )

            self._templates = list(
                self.services.cfg.get_template_names()
            )
            self._provinces = list(
                self.services.cfg.provinces()
            )
            self._holiday_available = (
                self.services.holiday_available()
            )
            self._install_text = (
                "" if self._holiday_available else
                "⚠ 节假日识别需要安装 chinesecalendar 库"
            )
            self._retry = False
            self._pending_template = None
            self._aux_busy = False
            self._preload_seen.clear()

            self._rebuild_periods()

            self._url = ""
            self._error = ""
            self._dates = None
            self._date_html = ""

            self._active = True

            self._tree.reset_marks()
            self._tree.rebuild(self.session.selection)
            self._tree.set_current(self.session.current)

            self.activeChanged.emit()
            self.changed.emit()
            self.imageChanged.emit()
            self.holidayChanged.emit()
            self.cacheChanged.emit()

            if self.session.valid:
                self._schedule(self.session.current)
                self._restart_preload()

            return True

        except Exception:
            log.exception("重开预览窗口失败")
            return False

    @Slot()
    def releaseRetained(self):
        """最终生成/取消之后，释放保留的预览会话。"""
        self._retained_session = None

    @Slot()
    def _flush_reply(self):
        if self._pending_reply is None:
            return

        if self.queue.busy or self._aux_outstanding:
            return

        channel, token, result = self._pending_reply
        self._pending_reply = None

        # 不走 QVariantMap：保留 per_group_* 和 billing_dict 的 int 键。
        channel.reply(token, result)

    def shutdown(self):
        if self._active:
            self.finish(False)

        self.queue.shutdown()
        self._aux_pool.waitForDone()
