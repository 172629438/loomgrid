
from __future__ import annotations

import os

from PySide6.QtCore import (
    QObject,
    Property,
    QThreadPool,
    QUrl,
    Qt,
    Signal,
    Slot,
)

from PySide6.QtGui import QDesktopServices

from pro.bridge.async_task import AsyncTask

from pro.model.file_input import (
    collect_paths,
    file_row,
    file_stats,
    has_supported,
    is_supported_file,
    path_key,
)


def local_path(value):
    if isinstance(value, QUrl):
        return value.toLocalFile() if value.isLocalFile() else ""

    value = str(value or "")

    if value.startswith("file:"):
        url = QUrl(value)

        return url.toLocalFile() if url.isLocalFile() else ""

    if "://" in value:
        return ""

    return value


class FileInputBridge(QObject):
    changed = Signal()
    scanningChanged = Signal()
    message = Signal(str)

    def __init__(self, parent):
        super().__init__(parent)

        self._app = parent
        self._rows = []
        self._keys = set()
        self._stats = file_stats([])

        self._ticket = 0
        self._scanning = False

        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def rows(self):
        return list(self._rows)

    @Property("QVariantMap", notify=changed)  # type: ignore[arg-type]
    def stats(self):
        return dict(self._stats)

    @Property(bool, notify=scanningChanged)
    def scanning(self):
        return self._scanning

    @property
    def paths(self):
        return [
            row["path"]
            for row in self._rows
        ]

    def _set_scanning(self, value):
        value = bool(value)

        if self._scanning != value:
            self._scanning = value
            self.scanningChanged.emit()

    def _notify(self):
        self._stats = file_stats(self._rows)
        self.changed.emit()

    def _merge(self, rows):
        added = 0
        duplicates = 0

        for row in rows:
            key = path_key(row["path"])

            if key in self._keys:
                duplicates += 1
                continue

            self._keys.add(key)
            self._rows.append(row)

            added += 1

        if added:
            self._notify()

        return added, duplicates

    @Slot("QVariantList")
    def addFiles(self, paths):
        if self._app.busy or self._scanning:
            return

        normalized = [
            local_path(value)
            for value in paths or []
        ]

        if any(
            path and os.path.isdir(path)
            for path in normalized
        ):
            self.dropFiles(normalized)
            return

        rows = []
        skipped = 0

        for path in normalized:
            if not path or not is_supported_file(path):
                skipped += 1
                continue

            if not os.path.isfile(path):
                skipped += 1
                continue

            rows.append(
                file_row(os.path.abspath(path))
            )

        added, duplicates = self._merge(rows)

        if skipped:
            self.message.emit(
                f"添加文件：跳过 {skipped} 个不支持或不存在的文件。"
            )

        if duplicates:
            self.message.emit(
                f"已忽略 {duplicates} 个重复文件。"
            )

        if added:
            self.message.emit(
                f"已添加 {added} 个文件。"
            )

    @Slot("QVariantList", result=bool)
    def canDrop(self, urls):
        if self._app.busy or self._scanning:
            return False

        return has_supported(
            (local_path(url) for url in (urls or [])),
            max_probe=64,
        )

    @Slot("QVariantList")
    def dropFiles(self, urls):
        if self._app.busy or self._scanning:
            return

        paths = [
            local_path(url)
            for url in urls or []
        ]

        self._ticket += 1
        ticket = self._ticket

        self._set_scanning(True)

        def collect():
            result = collect_paths(paths)

            result["rows"] = [
                file_row(path)
                for path in result["files"]
            ]

            return result

        task = AsyncTask(ticket, collect)

        task.signals.completed.connect(
            self._on_collected,
            Qt.ConnectionType.QueuedConnection,
        )

        task.signals.failed.connect(
            self._on_failed,
            Qt.ConnectionType.QueuedConnection,
        )

        self._pool.start(task)

    @Slot(int, object)
    def _on_collected(self, ticket, result):
        if ticket != self._ticket:
            return

        self._set_scanning(False)

        if self._app.busy:
            return

        added, duplicates = self._merge(
            result["rows"]
        )

        if added:
            self.message.emit(
                f"拖放：已添加 {added} 个文件。"
            )

        if duplicates:
            self.message.emit(
                f"拖放：已忽略 {duplicates} 个重复文件。"
            )

        if result["skipped"]:
            self.message.emit(
                f"拖放：{result['skipped']} 个条目被跳过"
                "（格式不支持或目录过大）。"
            )

        if result["limited"]:
            self.message.emit(
                f"有 {result['limited']} 个目录达到 "
                "5000 个文件的扫描上限。"
            )

        if not result["rows"]:
            self.message.emit(
                "拖放：没有找到可导入的文件"
                "（支持 CSV / XLSX / XLS / XLSM / XLSB）。"
            )

    @Slot(int, str)
    def _on_failed(self, ticket, message):
        if ticket != self._ticket:
            return

        self._set_scanning(False)

        self.message.emit(
            f"扫描文件夹失败：{message}"
        )

    @Slot("QVariantList")
    def removeFiles(self, paths):
        if self._app.busy or self._scanning:
            return

        targets = {
            path_key(path)
            for path in paths or []
            if path
        }

        if not targets:
            return

        old_count = len(self._rows)

        self._rows = [
            row for row in self._rows
            if path_key(row["path"]) not in targets
        ]

        if len(self._rows) == old_count:
            return

        self._keys = {
            path_key(row["path"])
            for row in self._rows
        }

        self._notify()

    @Slot()
    def clearFiles(self):
        if self._app.busy or self._scanning:
            return

        if self._rows:
            self._rows = []
            self._keys.clear()
            self._notify()

    @Slot(str)
    def openLocation(self, path):
        if not path:
            return

        directory = os.path.dirname(path)

        if not os.path.isdir(directory):
            self.message.emit("文件所在目录已不存在。")
            return

        opened = QDesktopServices.openUrl(
            QUrl.fromLocalFile(directory)
        )

        if not opened:
            self.message.emit(
                f"无法打开文件所在目录：{directory}"
            )
