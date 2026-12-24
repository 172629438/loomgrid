"""生成确认清单的 Qt Bridge / ListModel。"""

from __future__ import annotations

import os

from PySide6.QtCore import (
    QAbstractListModel,
    QModelIndex,
    QObject,
    Property,
    QRect,
    QSettings,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QDesktopServices, QGuiApplication

from pro.model.export_confirm import (
    ExportConfirmSession,
    ExportRow,
    wire_map,
)


class ExportConfirmBridge(QAbstractListModel):
    """QML 可直接作为 ListView.model 使用。"""

    changed = Signal()
    directoryChanged = Signal()
    warning = Signal(str, str)

    _FIELDS = (
        ("rid", "idx"),
        ("assetText", "asset"),
        ("monthText", "month"),
        ("multText", "multiplier_text"),
        ("billText", "billing_text"),
        ("customMult", "custom_multiplier"),
        ("customBill", "custom_billing"),
        ("previewPath", "path_preview"),
        ("statusText", "status"),
        ("included", "checked"),
        ("lit", "highlight"),
        ("marked", "marked"),
    )

    _FIRST_ROLE = int(Qt.ItemDataRole.UserRole) + 1

    def __init__(
        self,
        generate_filename,
        sanitize_name,
        parent: QObject | None = None,
        settings: QSettings | None = None,
    ) -> None:
        super().__init__(parent)

        self._generate_filename = generate_filename
        self._sanitize_name = sanitize_name

        self._session: ExportConfirmSession | None = None
        self._visible: list[ExportRow] = []

        self._roles = {
            self._FIRST_ROLE + offset: role_name.encode("utf-8")
            for offset, (role_name, _) in enumerate(self._FIELDS)
        }

        self._attrs = {
            self._FIRST_ROLE + offset: attr_name
            for offset, (_, attr_name) in enumerate(self._FIELDS)
        }

        self._path_timer = QTimer(self)
        self._path_timer.setSingleShot(True)
        self._path_timer.setInterval(300)
        self._path_timer.timeout.connect(self.refreshPaths)

        self._settings = (
            settings
            if settings is not None
            else QSettings("LoomGrid", "Pro")
        )

    # ------------------------------------------------------------------
    # QAbstractListModel
    # ------------------------------------------------------------------

    def roleNames(self):
        return self._roles

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0

        return len(self._visible)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None

        position = index.row()

        if not 0 <= position < len(self._visible):
            return None

        attr = self._attrs.get(int(role))

        if attr is None:
            return None

        return getattr(self._visible[position], attr)

    def _set_visible(self, rows: list[ExportRow]) -> None:
        self.beginResetModel()
        self._visible = rows
        self.endResetModel()

    def _notify(
        self,
        *,
        membership: bool = False,
        idx: int | None = None,
    ) -> None:
        if self._session is None:
            return

        if membership:
            rows = self._session.visible_rows

            before = [row.idx for row in self._visible]
            after = [row.idx for row in rows]

            if before != after:
                self._set_visible(rows)
                self.changed.emit()
                return

        if self._visible:
            if idx is None:
                self.dataChanged.emit(
                    self.index(0, 0),
                    self.index(len(self._visible) - 1, 0),
                    list(self._roles),
                )
            else:
                for position, row in enumerate(self._visible):
                    if row.idx == idx:
                        index = self.index(position, 0)

                        self.dataChanged.emit(
                            index,
                            index,
                            list(self._roles),
                        )
                        break

        self.changed.emit()

    def _require_session(self) -> ExportConfirmSession:
        if self._session is None:
            raise RuntimeError("生成确认会话尚未开始")

        return self._session

    # ------------------------------------------------------------------
    # 可绑定属性
    # ------------------------------------------------------------------

    @Property(str, notify=changed)
    def statsText(self):
        session = self._session

        if session is None:
            return "共 0 张图表 | 自定义倍率: 0 张 | 自定义容量: 0 张"

        return session.stats_text

    @Property(int, notify=changed)
    def totalCount(self):
        return self._session.total_count if self._session else 0

    @Property(int, notify=changed)
    def checkedCount(self):
        return self._session.checked_count if self._session else 0

    @Property(int, notify=changed)
    def markedCount(self):
        return self._session.marked_count if self._session else 0

    @Property(bool, notify=changed)
    def onlyCustom(self):
        return self._session.only_custom if self._session else False

    @Property(bool, notify=changed)
    def classify(self):
        return self._session.classify if self._session else False

    @Property(float, notify=changed)
    def globalMultiplier(self):
        return (
            self._session.global_multiplier
            if self._session
            else 1.0
        )

    @Property(str, notify=directoryChanged)
    def outputDir(self):
        return self._session.output_dir if self._session else ""

    # ------------------------------------------------------------------
    # 初始化
    # ------------------------------------------------------------------

    @Slot("QVariantMap", result=bool)
    def start(self, payload):
        self._path_timer.stop()

        try:
            session = ExportConfirmSession(
                payload,
                self._generate_filename,
                self._sanitize_name,
            )
        except Exception as exc:
            self.beginResetModel()
            self._session = None
            self._visible = []
            self.endResetModel()

            self.changed.emit()
            self.directoryChanged.emit()

            self.warning.emit(
                "生成确认清单",
                f"无法建立生成确认清单: {exc}",
            )
            return False

        self.beginResetModel()
        self._session = session
        self._visible = session.visible_rows
        self.endResetModel()

        self.changed.emit()
        self.directoryChanged.emit()

        return True

    # ------------------------------------------------------------------
    # 选择、勾选和高亮
    # ------------------------------------------------------------------

    @Slot(int, bool, bool)
    def pick(self, idx, ctrl, shift):
        session = self._require_session()
        session.pick(idx, ctrl, shift)
        self._notify()

    @Slot(int, bool)
    def setChecked(self, idx, value):
        session = self._require_session()
        session.set_checked(idx, value)
        self._notify(idx=idx)

    @Slot(int, bool)
    def setHighlight(self, idx, value):
        session = self._require_session()
        session.set_highlight(idx, value)
        self._notify(idx=idx)

    @Slot()
    def selectAll(self):
        self._require_session().select_all()
        self._notify()

    @Slot()
    def deselectAll(self):
        self._require_session().deselect_all()
        self._notify()

    @Slot()
    def invert(self):
        self._require_session().invert()
        self._notify()

    @Slot(bool)
    def setOnlyCustom(self, value):
        session = self._require_session()

        if session.only_custom == value:
            return

        session.set_only_custom(value)
        self._notify(membership=True)

    # ------------------------------------------------------------------
    # 编辑
    # ------------------------------------------------------------------

    @Slot(int, str, str, result=bool)
    def edit(self, idx, field, text):
        session = self._require_session()

        try:
            valid = session.edit(idx, field, text)

        except Exception as exc:
            self.warning.emit("编辑失败", str(exc))
            self._notify(membership=True, idx=idx)
            return False

        self._notify(membership=True, idx=idx)
        return valid

    @Slot(str, str, result=bool)
    def batch(self, field, text):
        session = self._require_session()

        try:
            if field == "multiplier":
                session.batch_multiplier(text)

            elif field == "billing":
                valid = session.batch_billing(text)

                if not valid:
                    return False

            else:
                raise ValueError(f"未知批量字段: {field}")

        except (ValueError, TypeError) as exc:
            self.warning.emit("提示", str(exc))
            return False

        except Exception as exc:
            self.warning.emit("批量修改失败", str(exc))
            return False

        self._notify(membership=True)
        return True

    @Slot(result=bool)
    def resetCustom(self):
        session = self._require_session()

        try:
            session.reset_custom()

        except ValueError as exc:
            self.warning.emit("提示", str(exc))
            return False

        except Exception as exc:
            self.warning.emit("重置失败", str(exc))
            return False

        self._notify(membership=True)
        return True

    # ------------------------------------------------------------------
    # 输出目录
    # ------------------------------------------------------------------

    @Slot(str)
    def setOutputDir(self, path):
        if self._session is None:
            return

        if self._session.output_dir == path:
            return

        self._session.set_output_dir(path)

        self.directoryChanged.emit()

        self._path_timer.stop()
        self._path_timer.start()

    @Slot()
    def refreshPaths(self):
        self._path_timer.stop()

        if self._session is None:
            return

        try:
            self._session.refresh_paths()
        except Exception as exc:
            self.warning.emit(
                "路径预览",
                f"无法刷新路径预览: {exc}",
            )
            return

        self._notify()

    @Slot(str, result=QUrl)
    def folderUrl(self, path):
        if not path:
            path = os.path.expanduser("~")

        return QUrl.fromLocalFile(os.path.abspath(path))

    @Slot(QUrl, result=str)
    def localPath(self, url):
        return url.toLocalFile()

    @Slot(str, result=bool)
    def createFolder(self, name):
        session = self._require_session()

        if not name:
            return False

        try:
            session.create_folder(name)

        except (OSError, ValueError) as exc:
            self.warning.emit(
                "错误",
                f"无法创建文件夹: {exc}",
            )
            return False

        self.directoryChanged.emit()

        self._path_timer.stop()
        self._path_timer.start()

        return True

    @Slot()
    def openCurrentDir(self):
        path = self._require_session().output_dir

        if not os.path.isdir(path):
            self.warning.emit("提示", "目录不存在")
            return

        try:
            opened = QDesktopServices.openUrl(
                QUrl.fromLocalFile(os.path.abspath(path))
            )

        except Exception as exc:
            self.warning.emit("错误", f"无法打开文件夹: {exc}")
            return

        if not opened:
            self.warning.emit("提示", "无法打开文件夹")

    # ------------------------------------------------------------------
    # 答复
    # ------------------------------------------------------------------

    @staticmethod
    def _wire_result(result):
        answer = dict(result)

        for field in (
            "multipliers",
            "billings",
            "highlight_flags",
        ):
            if field in answer:
                answer[field] = wire_map(answer[field])

        return answer

    @Slot(result="QVariantMap")
    def acceptResult(self):
        session = self._require_session()

        try:
            result = session.result()

        except ValueError as exc:
            self.warning.emit("警告", str(exc))
            return {}

        except OSError as exc:
            self.warning.emit(
                "目录无效",
                f"无法创建输出目录: {exc}",
            )
            return {}

        except Exception as exc:
            self.warning.emit("生成确认失败", str(exc))
            return {}

        self._path_timer.stop()

        return self._wire_result(result)

    @Slot(result="QVariantMap")
    def returnResult(self):
        self._path_timer.stop()

        return self._wire_result(
            self._require_session().return_result()
        )

    @Slot()
    def stop(self):
        self._path_timer.stop()

    # ------------------------------------------------------------------
    # 窗口几何信息
    # ------------------------------------------------------------------

    @Slot(QObject)
    def restoreWindow(self, window):
        if window is None:
            return

        key = "windows/ExportConfirmDialog/geometry"

        rect = self._settings.value(key)

        if not isinstance(rect, QRect) or not rect.isValid():
            return

        if rect.width() < 900 or rect.height() < 600:
            return

        # 防止断开第二块显示器后，窗口恢复到不可见位置。
        visible = any(
            screen.availableGeometry().intersects(rect)
            for screen in QGuiApplication.screens()
        )

        if visible:
            window.setGeometry(rect)

    @Slot(QObject)
    def saveWindow(self, window):
        if window is None:
            return

        rect = window.geometry()

        if rect.isValid():
            self._settings.setValue(
                "windows/ExportConfirmDialog/geometry",
                rect,
            )
