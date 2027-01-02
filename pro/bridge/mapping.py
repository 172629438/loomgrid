
from __future__ import annotations

import copy
import fnmatch
import json
import logging
import os
import sys
from pathlib import Path

from PySide6.QtCore import (
    QObject,
    Property,
    QSettings,
    QThreadPool,
    QUrl,
    Qt,
    Signal,
    Slot,
)

from PySide6.QtGui import QDesktopServices

from pro.bridge.async_task import AsyncTask

from pro.model.mapping import (
    FORMATS,
    MappingError,
    MappingState,
    mapping_pattern,
    normalized_options,
    pack_mapping_reply,
)

from pro.model.mapping_io import (
    read_mapping_page,
    write_sample,
)


log = logging.getLogger(__name__)


class LocalMappingConfig:
    """没有注入旧配置对象时的本地配置实现。"""

    def __init__(self):
        self.settings = QSettings(
            "LoomGrid",
            "LoomGridPro",
        )

    def _read(self, key, default):
        raw = self.settings.value(key, "")

        if not raw:
            return default

        try:
            return json.loads(str(raw))
        except (TypeError, ValueError):
            return default

    def _write(self, key, value):
        self.settings.setValue(
            key,
            json.dumps(
                value,
                ensure_ascii=False,
            ),
        )

        self.settings.sync()

        return (
            self.settings.status()
            == QSettings.Status.NoError
        )

    def last_map(self):
        return self._read("mapping/last", None)

    def set_last_map(self, value):
        return self._write("mapping/last", value)

    def add_map(self, pattern, sheet, value):
        records = self._read("mapping/records", [])

        records = [
            r for r in records
            if not (
                r.get("pattern") == pattern
                and r.get("sheet") == sheet
            )
        ]

        records.append({
            "pattern": pattern,
            "sheet": sheet,
            "mapping": value,
        })

        return self._write("mapping/records", records)

    def recommend(self, fp, sheet, columns):
        records = self._read("mapping/records", [])
        name = os.path.basename(fp)

        for record in reversed(records):
            if record.get("sheet") != sheet:
                continue

            if fnmatch.fnmatch(
                name,
                record.get("pattern", ""),
            ):
                return record.get("mapping")

        return None


class MappingBridge(QObject):
    pageChanged = Signal()
    formChanged = Signal()
    uiChanged = Signal()

    notice = Signal(str, str)

    def __init__(
        self,
        parent,
        *,
        cfg=None,
        sample_dir=None,
    ):
        super().__init__(parent)

        self._app = parent

        self._cfg = (
            cfg if cfg is not None
            else LocalMappingConfig()
        )

        if sample_dir is None:
            base = (
                Path(sys.executable).resolve().parent
                if getattr(sys, "frozen", False)
                else Path(__file__).resolve().parents[2]
            )

            sample_dir = base / "samples"

        self._sample_dir = str(sample_dir)

        self._settings = QSettings(
            "LoomGrid",
            "LoomGridPro",
        )

        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)

        self._ticket = 0
        self._sample_ticket = 0
        self._sample_busy = False

        self._token = -1
        self._fp = ""
        self._sheets = []
        self._sheet_index = 0
        self._payload = {}

        self._state = MappingState()
        self._page = {}
        self._cache = {}

        self._pending = normalized_options()

        self._busy = False
        self._error = ""
        self._status = ""
        self._mode = "initial"
        self._pending_last = None
        self._previous_page = None

    @Property("QVariantMap", notify=pageChanged)  # type: ignore[arg-type]
    def page(self):
        return {
            "columns": list(self._page.get("columns", [])),
            "rows": list(self._page.get("rows", [])),
            "sample_count": int(
                self._page.get("sample_count", 0)
            ),
            "sample_warning": str(
                self._page.get("sample_warning", "")
            ),
        }

    @Property("QVariantMap", notify=formChanged)  # type: ignore[arg-type]
    def form(self):
        return {
            **copy.deepcopy(self._state.form),
            "marks": copy.deepcopy(self._state.marks),
        }

    @Property("QVariantMap", notify=uiChanged)  # type: ignore[arg-type]
    def ui(self):
        return {
            "active": self._token >= 0,
            "file_name": (
                os.path.basename(self._fp)
                or self._payload.get("file_name", "")
            ),
            "file_path": self._fp,
            "sheets": list(self._sheets),
            "sheet_index": self._sheet_index,
            "sheet": self._sheet_name(),
            "is_csv": self._fp.lower().endswith(".csv"),
            "multi_sheet": len(self._sheets) > 1,
            "multi_file": bool(
                self._payload.get(
                    "batch_multi_file",
                    len(self._app.files) > 1,
                )
            ),
            "busy": self._busy,
            "sample_busy": self._sample_busy,
            "error": self._error,
            "status": self._status,
            "message": self._state.message,
            "format_failed": self._state.format_failed,
            "can_undo": (
                self._state.can_undo
                or self._previous_page is not None
            ),
            "options": dict(self._pending),
            "dirty": self._pending != self._state.options,
            "ready": (
                self._token >= 0
                and not self._busy
                and bool(self._state.columns)
                and self._pending == self._state.options
                and not self._error
            ),
        }

    def _sheet_name(self):
        if 0 <= self._sheet_index < len(self._sheets):
            return self._sheets[self._sheet_index]

        return ""

    def _emit_all(self):
        self.pageChanged.emit()
        self.formChanged.emit()
        self.uiChanged.emit()

    def _emit_edit(self):
        self.formChanged.emit()
        self.uiChanged.emit()

    def _resolve_path(self, payload):
        for key in ("file_path", "fp", "path", "file"):
            value = payload.get(key)

            if isinstance(value, str) and value:
                if value.startswith("file:"):
                    return QUrl(value).toLocalFile()

                return value

        name = payload.get("file_name", "")

        matches = [
            path for path in self._app.files
            if os.path.basename(path) == name
        ]

        if len(matches) == 1:
            return matches[0]

        if not name and len(self._app.files) == 1:
            return self._app.files[0]

        raise MappingError(
            "映射请求中缺少唯一文件路径。"
            "请检查 Runner 的 mapping payload.file_path。"
        )

    def _initial_options(self):
        p = self._payload

        return normalized_options(
            header_row=p.get("header_row", 0),
            encoding=p.get("encoding") or p.get("enc") or "auto",
            delimiter=p.get("delimiter", ","),
        )

    @Slot(int, "QVariantMap")
    def begin(self, token, payload):
        self.invalidate()

        self._token = int(token)
        self._payload = dict(payload or {})

        self._fp = ""
        self._sheets = []
        self._sheet_index = 0
        self._cache = {}
        self._page = {}
        self._state = MappingState()

        self._pending = normalized_options()

        self._error = ""
        self._status = ""
        self._previous_page = None

        try:
            self._fp = self._resolve_path(self._payload)

            self._sheets = [
                str(s)
                for s in self._payload.get("sheets", [])
            ]

            if not self._sheets:
                single = self._payload.get("sheet")

                if single is not None:
                    self._sheets = [str(single)]

                elif self._fp.lower().endswith(".csv"):
                    self._sheets = ["CSV文件"]

                else:
                    raise MappingError(
                        "未取得工作表名称。"
                        "请检查文件是否损坏。"
                    )

            self._pending = self._initial_options()
            self._load("initial")

        except Exception as exc:
            self._error = str(exc)
            self._busy = False
            self._emit_all()

    def _save_cache(self):
        if self._state.columns and not self._busy:
            self._cache[self._sheet_index] = {
                "state": self._state,
                "page": self._page,
                "pending": dict(self._pending),
                "previous": self._previous_page,
                "error": self._error,
                # 每张表的加载来源也要缓存：不然切回旧表时 _mode 还是上一张的
                # "refresh"，_recommend() 的 initial 回退（用 payload suggested）就丢了。
                "mode": self._mode,
            }

    @Slot(int)
    def selectSheet(self, index):
        if self._token < 0 or self._busy:
            return

        if not 0 <= index < len(self._sheets):
            return

        if index == self._sheet_index:
            return

        self._save_cache()

        self._sheet_index = index
        self._previous_page = None
        self._error = ""
        self._status = ""

        cached = self._cache.get(index)

        if cached:
            self._state = cached["state"]
            self._page = cached["page"]
            self._pending = dict(cached["pending"])
            self._previous_page = cached["previous"]
            self._error = cached["error"]
            self._mode = cached.get("mode", self._mode)

            self._emit_all()
            return

        self._state = MappingState()
        self._page = {}
        self._pending = self._initial_options()

        self._load("initial")

    @Slot(str, "QVariant")
    def setOption(self, key, value):
        if self._busy or self._token < 0:
            return

        if key not in ("header_row", "encoding", "delimiter"):
            return

        try:
            options = dict(self._pending)
            options[key] = value

            self._pending = normalized_options(**options)
            self._error = ""

            if self._pending != self._state.options:
                self._status = "参数已改变，请刷新列名"
            else:
                self._status = ""

        except MappingError as exc:
            self._error = str(exc)

        self.uiChanged.emit()

    @Slot()
    def refresh(self):
        if self._token < 0 or self._busy:
            return

        if not self._fp or not self._sheets:
            self.begin(self._token, self._payload)
            return

        self._load("refresh")

    def _load(self, mode):
        self._ticket += 1

        ticket = self._ticket
        fp = self._fp
        sheet = self._sheet_name()
        options = dict(self._pending)

        self._mode = mode
        self._busy = True
        self._error = ""
        self._status = (
            "读取中…" if mode == "initial"
            else "刷新中…"
        )

        self._emit_all()

        task = AsyncTask(
            ticket,
            lambda: read_mapping_page(
                fp,
                sheet,
                options,
            ),
        )

        task.signals.completed.connect(
            self._on_loaded,
            Qt.ConnectionType.QueuedConnection,
        )

        task.signals.failed.connect(
            self._on_load_error,
            Qt.ConnectionType.QueuedConnection,
        )

        self._pool.start(task)

    def _historical(self):
        try:
            return self._cfg.recommend(
                self._fp,
                self._sheet_name(),
                self._state.columns,
            )
        except Exception:
            log.warning(
                "获取历史映射失败",
                exc_info=True,
            )

        return None

    def _recommend(self, manual=False):
        smart = self._page.get("smart") or {}

        if not smart and self._mode == "initial":
            suggested = self._payload.get("suggested") or {}

            if isinstance(suggested, dict):
                smart = suggested.get(
                    self._sheet_name(),
                    {},
                ) or {}

        if smart and smart.get("date_col") in self._state.columns:
            history = None
        else:
            history = self._historical()

        return self._state.recommend(
            smart,
            history,
            manual=manual,
        )

    @Slot(int, object)
    def _on_loaded(self, ticket, page):
        if ticket != self._ticket or self._token < 0:
            return

        mode = self._mode

        previous = None

        if mode == "last":
            previous = {
                "page": self._page,
                "state": self._state,
            }

        self._busy = False
        self._error = ""

        initial = self._payload.get("initial_format_type")

        if mode == "refresh":
            initial = self._state.form["format_type"]

        if initial not in FORMATS:
            initial = (page.get("smart") or {}).get("format_type")

        self._page = page

        self._state = MappingState(
            page["columns"],
            initial_format=initial,
            options=page["options"],
        )

        self._pending = dict(self._state.options)
        self._previous_page = None

        if mode == "initial":
            self._recommend(manual=False)
            self._status = ""

        elif mode == "last":
            try:
                self._state.apply_last(self._pending_last)
                self._previous_page = previous
                self._status = "✓ 已更新"

            except MappingError as exc:
                self._state = previous["state"]
                self._page = previous["page"]
                self._pending = dict(self._state.options)
                self._status = ""
                self.notice.emit("上次配置", str(exc))

            self._pending_last = None

        else:
            self._state.message = (
                "列名已刷新，请点击「智能识别」重新匹配"
            )

            self._status = "✓ 已更新"

        self._emit_all()

    @Slot(int, str)
    def _on_load_error(self, ticket, message):
        if ticket != self._ticket or self._token < 0:
            return

        self._busy = False
        self._status = ""

        if self._mode == "last" and self._state.columns:
            self._pending = dict(self._state.options)
            self._pending_last = None

            self.notice.emit(
                "上次配置",
                f"按上次配置刷新列名失败：\n{message}",
            )

            self.uiChanged.emit()
            return

        self._error = (
            f"无法读取文件“{os.path.basename(self._fp)}”的列名：\n"
            f"{message}\n"
            f"当前标题行设为第 {self._pending['header_row'] + 1} 行，"
            f"编码为 {self._pending['encoding']}。"
            "\n请检查文件是否损坏、标题行、编码或分隔符设置。"
        )

        self.uiChanged.emit()

    def _editable(self):
        return (
            self._token >= 0
            and not self._busy
            and bool(self._state.columns)
            and not self._error
            and self._pending == self._state.options
        )

    @Slot(str, "QVariant")
    def setField(self, key, value):
        if not self._editable():
            return

        try:
            self._state.set_field(key, value)
        except MappingError as exc:
            self.notice.emit("映射设置", str(exc))

        self._emit_edit()

    @Slot(str, bool)
    def toggleLoad(self, name, checked):
        if not self._editable():
            return

        try:
            self._state.toggle_load(name, checked)
        except MappingError as exc:
            self.notice.emit("负荷列", str(exc))

        self._emit_edit()

    @Slot()
    def recognize(self):
        if not self._editable():
            return

        self._previous_page = None

        matched = self._recommend(manual=True)

        self._emit_edit()

        if not matched:
            self.notice.emit(
                "智能识别",
                "已自动填写常用字段，请核对。",
            )

    @Slot()
    def useLast(self):
        if not self._editable():
            return

        try:
            record = self._cfg.last_map()

            if not record:
                raise MappingError(
                    "没有找到上次使用的映射配置。"
                )

            options = dict(self._state.options)

            if "header_row" in record:
                options["header_row"] = record["header_row"]

            if self._fp.lower().endswith(".csv"):
                if "delimiter" in record:
                    options["delimiter"] = record["delimiter"]

                if "encoding" in record:
                    options["encoding"] = record["encoding"]

            options = normalized_options(**options)

            if options != self._state.options:
                self._pending_last = copy.deepcopy(record)
                self._pending = options
                self._load("last")
                return

            self._previous_page = None
            self._state.apply_last(record)

            self._emit_edit()

        except Exception as exc:
            self.notice.emit("上次配置", str(exc))

    @Slot()
    def undo(self):
        if not self._editable():
            return

        if self._previous_page is not None:
            old = self._previous_page
            self._previous_page = None

            self._state = old["state"]
            self._page = old["page"]

            self._pending = dict(self._state.options)
            self._state.message = "已撤销智能识别"
            self._status = ""

            self._emit_all()
            return

        if self._state.undo():
            self._emit_edit()

    @Slot(str)
    def openSample(self, kind):
        if self._sample_busy or self._token < 0:
            return

        self._sample_ticket += 1
        ticket = self._sample_ticket

        self._sample_busy = True
        self.uiChanged.emit()

        sample_dir = self._sample_dir

        task = AsyncTask(
            ticket,
            lambda: write_sample(kind, sample_dir),
        )

        task.signals.completed.connect(
            self._sample_ready,
            Qt.ConnectionType.QueuedConnection,
        )

        task.signals.failed.connect(
            self._sample_failed,
            Qt.ConnectionType.QueuedConnection,
        )

        self._pool.start(task)

    @Slot(int, object)
    def _sample_ready(self, ticket, result):
        if ticket != self._sample_ticket:
            return

        self._sample_busy = False
        self.uiChanged.emit()

        opened = QDesktopServices.openUrl(
            QUrl.fromLocalFile(result["path"])
        )

        message = (
            f"{result['description']}\n\n"
            f"文件位置：\n{result['path']}\n\n"
            f"共 {result['rows']} 行 × {result['columns']} 列。\n"
            "可以直接把它拖进主窗口，对照着配映射。"
        )

        if not opened:
            message += "\n\n系统未能自动打开文件，请手动打开。"

        self.notice.emit("示例文件已生成", message)

    @Slot(int, str)
    def _sample_failed(self, ticket, message):
        if ticket != self._sample_ticket:
            return

        self._sample_busy = False
        self.uiChanged.emit()

        self.notice.emit(
            "生成失败",
            f"无法生成示例文件：\n{message}",
        )

    @Slot(bool, bool, bool, result=bool)
    def confirm(self, save, all_sheets, all_files):
        if not self._editable():
            return False

        try:
            result = self._state.result(
                is_csv=self._fp.lower().endswith(".csv"),
                all_sheets=(
                    all_sheets and len(self._sheets) > 1
                ),
                all_files=(
                    all_files
                    and bool(self.ui["multi_file"])
                ),
            )

        except MappingError as exc:
            self.notice.emit("错误", str(exc))
            return False

        try:
            last_saved = self._cfg.set_last_map(
                copy.deepcopy(result)
            )

            if last_saved is False:
                self._app.logLine.emit(
                    "上次映射配置保存失败，请检查磁盘空间或权限。"
                )

            if save:
                success = self._cfg.add_map(
                    mapping_pattern(self._fp),
                    self._sheet_name(),
                    copy.deepcopy(result),
                )

                if success is False:
                    self._app.logLine.emit(
                        "配置保存失败，请检查磁盘空间或权限。"
                    )

        except Exception as exc:
            self._app.logLine.emit(
                f"配置保存失败：{exc}"
            )

        reply = pack_mapping_reply(
            self._sheet_name(),
            result,
            encoding=self._state.options["encoding"],
        )

        token = self._token
        self.invalidate()

        self._app.answer(token, reply)

        return True

    @Slot()
    def skip(self):
        if self._token < 0:
            return

        token = self._token
        self.invalidate()

        self._app.answer(
            token,
            {"skip": True},
        )

    @Slot()
    def cancel(self):
        if self._token < 0:
            return

        token = self._token
        self.invalidate()

        self._app.cancelDialog(token)

    @Slot()
    def invalidate(self):
        self._ticket += 1
        self._sample_ticket += 1

        self._token = -1
        self._busy = False
        self._sample_busy = False
        self._pending_last = None

        self._pool.clear()
        self.uiChanged.emit()

    @Slot(result="QVariantMap")
    def savedSize(self):
        return {
            "width": self._settings.value(
                "mapping/width",
                980,
                type=int,
            ),
            "height": self._settings.value(
                "mapping/height",
                790,
                type=int,
            ),
        }

    @Slot(int, int)
    def saveSize(self, width, height):
        if width >= 820 and height >= 600:
            self._settings.setValue(
                "mapping/width",
                width,
            )

            self._settings.setValue(
                "mapping/height",
                height,
            )
