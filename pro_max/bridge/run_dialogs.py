from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import (
    QAbstractListModel,
    QAbstractTableModel,
    QByteArray,
    QModelIndex,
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
from PySide6.QtGui import QDesktopServices

from ..model.dialog_sessions import (
    DialogTools,
    ExportSession,
    MappingSession,
    ReadRequest,
    read_columns_and_sample,
)

from ui.window_state import (
    get_window_geometry as _load_window_geometry,
    set_window_geometry as _save_window_geometry,
)

log = logging.getLogger(__name__)


class ExportRows(QAbstractListModel):
    EntryRole = int(Qt.ItemDataRole.UserRole) + 1

    def __init__(self, parent=None):
        super().__init__(parent)
        self.session: ExportSession | None = None
        self.order: list[int] = []
        self.positions: dict[int, int] = {}

    def roleNames(self):
        return {self.EntryRole: b"entry"}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.order)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if (
            not index.isValid()
            or self.session is None
            or not 0 <= index.row() < len(self.order)
        ):
            return None

        if role == self.EntryRole:
            return self.session.view(self.order[index.row()])
        return None

    def replace(self, session: ExportSession | None):
        self.beginResetModel()
        self.session = session
        self.order = session.visible_indices() if session else []
        self.positions = {i: n for n, i in enumerate(self.order)}
        self.endResetModel()

    def update_rows(self, indices=None):
        if not self.session:
            return

        new_order = self.session.visible_indices()
        if new_order != self.order:
            self.replace(self.session)
            return

        if not self.order:
            return

        if indices is None:
            self.dataChanged.emit(
                self.index(0, 0),
                self.index(len(self.order) - 1, 0),
                [self.EntryRole],
            )
            return

        affected = sorted({
            self.positions[i]
            for i in indices
            if i in self.positions
        })

        if not affected:
            return

        first = previous = affected[0]
        for row in affected[1:]:
            if row != previous + 1:
                self.dataChanged.emit(
                    self.index(first, 0),
                    self.index(previous, 0),
                    [self.EntryRole],
                )
                first = row
            previous = row

        self.dataChanged.emit(
            self.index(first, 0),
            self.index(previous, 0),
            [self.EntryRole],
        )


class SampleTableModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.df = None

    def replace(self, df):
        self.beginResetModel()
        self.df = df
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid() or self.df is None:
            return 0
        return len(self.df.index)

    def columnCount(self, parent=QModelIndex()):
        if parent.isValid() or self.df is None:
            return 0
        return len(self.df.columns)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if (
            role != Qt.ItemDataRole.DisplayRole
            or self.df is None
            or not index.isValid()
        ):
            return None

        try:
            value = self.df.iat[index.row(), index.column()]
            return "" if value is None else str(value)
        except (IndexError, KeyError):
            return ""

    def headerData(
        self, section, orientation, role=Qt.ItemDataRole.DisplayRole
    ):
        if role != Qt.ItemDataRole.DisplayRole or self.df is None:
            return None

        if orientation == Qt.Orientation.Horizontal:
            if 0 <= section < len(self.df.columns):
                return str(self.df.columns[section])
            return ""

        return str(section + 1)


class _ReadSignals(QObject):
    ready = Signal(int, object)
    failed = Signal(int, str)


class _ReadTask(QRunnable):
    def __init__(
        self,
        ticket: int,
        tools: DialogTools,
        request: ReadRequest,
    ):
        super().__init__()
        self.ticket = ticket
        self.tools = tools
        self.request = request
        self.signals = _ReadSignals()

    def run(self):
        try:
            result = read_columns_and_sample(self.tools, self.request)
        except Exception as exc:
            log.exception("读取列名失败")
            self.signals.failed.emit(self.ticket, str(exc))
        else:
            self.signals.ready.emit(self.ticket, result)


class PanelBridge(QObject):
    showRequested = Signal()
    hideRequested = Signal()
    notice = Signal(str, str)

    def __init__(self, kind, geometry_key, done, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.geometry_key = geometry_key
        self._done = done
        self._active = False
        self._cfg = None
        # 几何存储（ui.window_state 需要的 cfg 对象）；由 AppBridge 在构造路由器后注入。
        # 跟 _cfg 分开：_cfg 是会话的映射历史对象（MappingSession.cfg），现网恒为 None。
        self._geom_cfg = None

    def set_geometry_store(self, store):
        self._geom_cfg = store

    def _finish(self, result=None, *, cancelled=False, back=False):
        if not self._active:
            return

        self._active = False
        self.hideRequested.emit()
        self._release()
        self._done(self.kind, result, cancelled, back)

    def _release(self):
        pass

    @Slot()
    def cancel(self):
        self._finish(cancelled=True)

    @Slot(result="QVariantMap")
    def geometry(self):
        if not self._geom_cfg:
            return {}

        try:
            raw = _load_window_geometry(self._geom_cfg, self.geometry_key)
            if not raw:
                return {}

            data = json.loads(bytes(raw).decode("utf-8"))
            if data.get("version") != 1:
                return {}
            return data
        except Exception:
            # QWidget.saveGeometry 和 QQuickWindow 的几何格式不同。
            return {}

    @Slot(int, int, int, int)
    def saveGeometry(self, x, y, width, height):
        if not self._geom_cfg:
            return

        try:
            payload = json.dumps({
                "version": 1,
                "x": x,
                "y": y,
                "width": width,
                "height": height,
            }).encode("utf-8")

            _save_window_geometry(
                self._geom_cfg, self.geometry_key, QByteArray(payload)
            )
        except Exception:
            log.exception("保存窗口几何失败")


class ExportBridge(PanelBridge):
    changed = Signal()

    def __init__(self, tools, done, parent=None):
        super().__init__(
            "export_confirm", "QmlExportConfirmDialog", done, parent
        )
        self.tools = tools
        self._s: ExportSession | None = None
        self._rows = ExportRows(self)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)
        self._timer.timeout.connect(self._refresh_paths)

    @Property(QObject, constant=True)
    def rows(self):
        return self._rows

    @Property("QVariantMap", notify=changed)  # type: ignore[arg-type]
    def stats(self):
        if not self._s:
            return {
                "total": 0,
                "checked": 0,
                "overwrite": 0,
                "customMult": 0,
                "customBill": 0,
            }
        return self._s.stats()

    @Property(str, notify=changed)
    def outputDir(self):
        return self._s.output_dir if self._s else ""

    @Property(float, notify=changed)
    def globalMultiplier(self):
        return self._s.global_multiplier if self._s else 1.0

    @Property(bool, notify=changed)
    def customOnly(self):
        return bool(self._s and self._s.custom_only)

    @Property(int, notify=changed)
    def markedCount(self):
        return len(self._s.marked) if self._s else 0

    @Property(bool, notify=changed)
    def quickMode(self):
        # 快速模式（跳过预览）：确认窗口隐藏「返回预览窗口」（walkthrough #33）
        return bool(self._s and self._s.quick_mode)

    def begin(self, **kwargs):
        self._timer.stop()
        self._s = ExportSession(self.tools, **kwargs)
        self._cfg = self._s.config_manager
        self._active = True
        self._rows.replace(self._s)
        self.changed.emit()
        self.showRequested.emit()

    def _release(self):
        self._timer.stop()
        self._rows.replace(None)
        self._s = None
        self.changed.emit()

    def _update(self, indices=None):
        if self._s:
            self._s.prune_marks()
            self._rows.update_rows(indices)
            self.changed.emit()

    @Slot(int, int)
    def mark(self, i, modifiers):
        if not self._s or i not in self._s.rows:
            return

        old = self._s.marked.copy()
        ctrl = bool(
            modifiers & Qt.KeyboardModifier.ControlModifier.value
        )
        shift = bool(
            modifiers & Qt.KeyboardModifier.ShiftModifier.value
        )
        self._s.mark(i, ctrl, shift)
        self._update(old | self._s.marked)

    @Slot(int, bool)
    def setChecked(self, i, value):
        if self._s and i in self._s.rows:
            self._s.rows[i].checked = value
            self._update([i])

    @Slot(int, bool)
    def setHighlight(self, i, value):
        if self._s and i in self._s.rows:
            self._s.highlight_flags[i] = value
            self._update([i])

    @Slot(int, str, str, result=str)
    def edit(self, i, field, text):
        if not self._s or i not in self._s.rows:
            return ""

        try:
            result = self._s.edit(i, field, text)
        except ValueError as exc:
            self.notice.emit("提示", str(exc))
            return text

        self._update([i])
        return result

    def _batch(self, method, *args):
        if not self._s:
            return False

        affected = self._s.marked.copy()

        try:
            method(*args)
        except ValueError as exc:
            self.notice.emit("提示", str(exc))
            return False

        self._update(affected)
        return True

    @Slot(str, result=bool)
    def batchMultiplier(self, text):
        if not self._s:
            return False
        return self._batch(self._s.batch_multiplier, text)

    @Slot(str, result=bool)
    def batchBilling(self, text):
        if not self._s:
            return False
        return self._batch(self._s.batch_billing, text)

    @Slot()
    def resetCustom(self):
        if self._s:
            self._batch(self._s.reset_custom)

    @Slot(bool)
    def setCustomOnly(self, value):
        if self._s:
            self._s.set_filter(value)
            self._update()

    def _select(self, value):
        if self._s:
            self._s.select(value)
            self._update()

    @Slot()
    def selectAll(self):
        self._select(True)

    @Slot()
    def selectNone(self):
        self._select(False)

    @Slot()
    def invert(self):
        self._select(None)

    @Slot(str)
    def setOutputDir(self, path):
        if not self._s:
            return
        self._s.output_dir = path
        self.changed.emit()
        self._timer.start()

    @Slot(result=QUrl)
    def folderUrl(self):
        if not self._s or not self._s.output_dir:
            return QUrl()
        return QUrl.fromLocalFile(os.path.abspath(self._s.output_dir))

    @Slot(QUrl)
    def chooseFolder(self, url):
        if not self._s or not url.isLocalFile():
            return
        self._timer.stop()
        self._s.output_dir = url.toLocalFile()
        self._refresh_paths()

    @Slot(str, result=bool)
    def makeFolder(self, name):
        if not self._s:
            return False

        try:
            self._s.make_folder(name)
        except (OSError, ValueError) as exc:
            self.notice.emit("错误", f"无法创建文件夹: {exc}")
            return False

        self._timer.stop()
        self._refresh_paths()
        return True

    @Slot()
    def openFolder(self):
        if not self._s:
            return

        if not os.path.isdir(self._s.output_dir):
            self.notice.emit("提示", "目录不存在")
            return

        if not QDesktopServices.openUrl(self.folderUrl()):
            self.notice.emit("提示", "无法打开当前目录")

    @Slot()
    def _refresh_paths(self):
        if not self._s:
            return
        self._s.refresh_paths()
        self._update()

    @Slot()
    def confirm(self):
        if not self._s:
            return

        self._timer.stop()

        try:
            result = self._s.result()
        except ValueError as exc:
            self.notice.emit("警告", str(exc))
            return
        except OSError as exc:
            self.notice.emit("目录无效", f"无法创建输出目录: {exc}")
            return

        self._finish(result)

    @Slot()
    def returnPreview(self):
        if self._s:
            self._finish(self._s.preview_result(), back=True)


class MappingBridge(PanelBridge):
    changed = Signal()
    readFailed = Signal(str)
    mappingWarning = Signal(str)

    def __init__(self, tools, done, parent=None):
        super().__init__(
            "mapping", "QmlMappingDialog", done, parent
        )
        self.tools = tools
        self._s: MappingSession | None = None
        self._sample = SampleTableModel(self)
        self._ticket = 0
        self._tasks = {}
        self._busy = False
        self._initial = True
        self._retry = False
        self._status = ""
        self._pending_result = None
        self._pending_skip = False
        # 刷新（改 header/编码/分隔符后的重读）失败时置 True：旧 cols 还在，但不能确认
        # （verify-11-14-p1 #20：旧列名 + 新读取参数一起提交）。
        self._stale = False

        self._clear_timer = QTimer(self)
        self._clear_timer.setSingleShot(True)
        self._clear_timer.setInterval(2000)
        self._clear_timer.timeout.connect(self._clear_status)

    @Property(QObject, constant=True)
    def sampleModel(self):
        return self._sample

    @Property("QVariantMap", notify=changed)  # type: ignore[arg-type]
    def state(self):
        if not self._s:
            return {
                "columns": [],
                "optionalColumns": [""],
                "loads": [],
                "errors": {},
                "warnings": [],
                "busy": False,
                "header": 0,
                "encoding": "auto",
                "delimiter": ",",
                "format": "long",
                "hasSample": False,
                "timeEnabled": True,
                "save": True,
                "ready": False,
            }

        result = self._s.view()
        result.update({
            "busy": self._busy,
            "status": self._status,
            "ready": bool(self._s.cols) and not self._busy and not self._stale,
        })
        return result

    def begin(self, **kwargs):
        self._ticket += 1
        self._clear_timer.stop()
        self._sample.replace(None)
        self._s = MappingSession(self.tools, **kwargs)
        self._cfg = self._s.cfg
        self._active = True
        self._pending_result = None
        self._pending_skip = False
        self._initial = True
        self._retry = False
        self._busy = False
        self._status = ""
        self._stale = False

        self.changed.emit()
        self.showRequested.emit()
        self._start_read(initial=True)

    def _release(self):
        self._ticket += 1
        self._clear_timer.stop()
        self._sample.replace(None)
        self._s = None
        self._busy = False
        self._status = ""
        self._pending_result = None
        self._pending_skip = False
        self.changed.emit()

    def _start_read(self, initial=False, retry=False):
        if not self._s or self._busy:
            return

        self._clear_timer.stop()
        self._ticket += 1
        ticket = self._ticket

        self._initial = initial
        self._retry = retry
        self._busy = True
        self._status = "读取中…" if initial else "刷新中…"
        self.changed.emit()

        task = _ReadTask(ticket, self.tools, self._s.request())
        task.signals.ready.connect(
            self._on_ready, Qt.ConnectionType.QueuedConnection
        )
        task.signals.failed.connect(
            self._on_error, Qt.ConnectionType.QueuedConnection
        )
        self._tasks[ticket] = task
        QThreadPool.globalInstance().start(task)

    @Slot(int, object)
    def _on_ready(self, ticket, result):
        self._tasks.pop(ticket, None)

        if ticket != self._ticket or not self._active or not self._s:
            return

        self._busy = False
        initial = self._initial

        if not result.columns:
            self._status = ""
            self.changed.emit()

            if initial:
                self._pending_skip = True
                self.notice.emit("警告", "未能识别任何列名。")
            else:
                self._stale = True
                self.changed.emit()
                self.notice.emit("刷新失败", "未能识别任何列名。")
            return

        try:
            self._s.populate(result, initial)
        except Exception as exc:
            log.exception("应用列名与推荐配置失败")
            self._status = ""
            if not initial:
                self._stale = True
            self.changed.emit()
            self.notice.emit("读取失败", str(exc))
            return

        self._sample.replace(result.sample)
        self._initial = False
        self._stale = False
        self._status = "" if initial else "✓ 已更新"
        self.changed.emit()

        if self._status:
            self._clear_timer.start()

        self._show_mapping_warnings()

    @Slot(int, str)
    def _on_error(self, ticket, message):
        self._tasks.pop(ticket, None)

        if ticket != self._ticket or not self._active or not self._s:
            return

        self._busy = False
        self._status = ""
        if not self._initial:
            self._stale = True
        self.changed.emit()

        if self._initial:
            if self._retry:
                self._pending_skip = True
                self.notice.emit(
                    "列名读取失败",
                    f"重试读取列名失败，将跳过此文件。\n\n{message}",
                )
            else:
                self.readFailed.emit(
                    f'无法读取文件“{os.path.basename(self._s.fp)}”的列名:\n'
                    f"{message}\n\n"
                    f"请检查文件是否损坏或编码是否正确。\n"
                    f"当前标题行: 第 {self._s.header + 1} 行\n"
                    f"编码: {self._s.encoding}"
                )
        else:
            self.notice.emit(
                "刷新失败",
                f"无法读取列名:\n{message}\n\n请检查标题行或编码设置。",
            )

    @Slot()
    def _clear_status(self):
        if self._active:
            self._status = ""
            self.changed.emit()

    def _show_mapping_warnings(self):
        if self._s and self._s.warnings:
            self.mappingWarning.emit(
                "历史配置中的部分列名在当前文件中未找到:\n\n"
                + "\n".join("• " + w for w in self._s.warnings)
                + "\n\n请手动选择正确的列。"
            )

    def _editable(self):
        return self._active and self._s is not None and not self._busy

    @Slot()
    def retry(self):
        self._start_read(initial=True, retry=True)

    @Slot()
    def refresh(self):
        self._start_read(initial=False)

    @Slot(str)
    def setFormat(self, fmt):
        if self._editable():
            try:
                self._s.set_format(fmt)
            except ValueError as exc:
                self.notice.emit("提示", str(exc))
                return
            self.changed.emit()

    @Slot(bool)
    def setTranspose(self, checked):
        if self._editable() and self._s.fmt in (
            "wide", "wide_transposed"
        ):
            self._s.set_format(
                "wide_transposed" if checked else "wide"
            )
            self.changed.emit()

    @Slot(str, str)
    def setField(self, field, value):
        if not self._editable():
            return

        try:
            self._s.set_field(field, value)
        except ValueError as exc:
            self.notice.emit("提示", str(exc))
            return

        self.changed.emit()

    @Slot(str, bool)
    def toggleLoad(self, col, checked):
        if self._editable():
            self._s.toggle_load(col, checked)
            self.changed.emit()

    @Slot(str, "QVariant")
    def setOption(self, name, value):
        if self._editable():
            try:
                self._s.set_option(name, value)
            except (TypeError, ValueError) as exc:
                self.notice.emit("提示", str(exc))
                return
            self.changed.emit()

    @Slot()
    def autoRecognize(self):
        if not self._editable():
            return

        recognized = self._s.auto_recognize()
        self.changed.emit()

        if not recognized:
            self.notice.emit("智能识别", "已自动填写常用字段，请核对。")

    @Slot()
    def lastMapping(self):
        if not self._editable():
            return

        try:
            found = self._s.last()
        except Exception as exc:
            self.notice.emit("上次配置", str(exc))
            return

        self.changed.emit()
        if not found:
            self.notice.emit("上次配置", "没有找到上次使用的映射配置。")
        else:
            self._show_mapping_warnings()

    @Slot()
    def undoAuto(self):
        if self._editable():
            self._s.undo()
            self.changed.emit()

    @Slot("QVariantMap")
    def applyVisual(self, mapping):
        if self._editable():
            self._s.apply_visual(mapping)
            self.changed.emit()

    @Slot()
    def confirm(self):
        if not self._editable() or not self._s.cols or self._stale:
            return
        if self._pending_result is not None:
            return

        try:
            result = self._s.result()
        except ValueError as exc:
            self.changed.emit()
            self.notice.emit("请完善以下必填项", str(exc))
            return

        self.changed.emit()
        warning = self._s.persist(result)

        if warning:
            self._pending_result = result
            self.notice.emit("保存失败", warning)
            return

        self._finish(result)

    @Slot()
    def acknowledge(self):
        if not self._active:
            return

        if self._pending_skip:
            self._pending_skip = False
            self.skip()
            return

        if self._pending_result is not None:
            result = self._pending_result
            self._pending_result = None
            self._finish(result)

    @Slot()
    def skip(self):
        self._finish("skip")


class RunDialogRouter(QObject):
    """
    唯一接入边界。

    decode(kind, payload) -> 对应 Session 构造参数 dict
    answer(kind, result, back) -> 转发 AppBridge 的原有回答协议
    cancel(kind) -> 转发 AppBridge 的原有取消协议
    """

    def __init__(
        self,
        tools: DialogTools,
        decode: Callable[[str, Any], dict],
        answer: Callable[[str, Any, bool], None],
        cancel: Callable[[str], None],
        parent=None,
    ):
        super().__init__(parent)
        self._decode = decode
        self._answer = answer
        self._cancel = cancel
        self._current: str | None = None

        self._export = ExportBridge(tools, self._done, self)
        self._mapping = MappingBridge(tools, self._done, self)

    def set_geometry_store(self, store):
        """面板几何存储：给 mapping/export 两个面板注入同一个几何 cfg（见 PanelBridge._geom_cfg）。"""
        self._export.set_geometry_store(store)
        self._mapping.set_geometry_store(store)

    @Property(QObject, constant=True)
    def exportPanel(self):
        return self._export

    @Property(QObject, constant=True)
    def mappingPanel(self):
        return self._mapping

    def dispatch(self, kind: str, payload: Any):
        if kind not in ("mapping", "export_confirm"):
            return False

        if self._current is not None:
            raise RuntimeError(
                f"已有未回答的对话框请求: {self._current}"
            )

        self._current = kind

        try:
            kwargs = self._decode(kind, payload)
            panel = self._mapping if kind == "mapping" else self._export
            panel.begin(**kwargs)
        except Exception:
            log.exception("初始化运行对话框失败: %s", kind)
            self._current = None
            self._cancel(kind)
            raise

        return True

    def _done(self, kind, result, cancelled, back):
        if self._current != kind:
            return

        # 必须先清除当前请求。answer 可能立即触发下一次请求。
        self._current = None

        if cancelled:
            self._cancel(kind)
        else:
            self._answer(kind, result, back)
