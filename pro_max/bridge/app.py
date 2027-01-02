# REPLACE: pro_max/bridge/app.py
"""B8-01 主窗桥。

UI 只与 AppBridge 交互。
Runner、pipeline、报告依赖保持延迟加载。
"""
from __future__ import annotations

import importlib.util
import inspect
import logging
import os
import sys
import threading
import time
import traceback
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import (
    QObject, Property, QProcess, QStandardPaths, QThread,
    QTimer, QUrl, Qt, Signal, Slot,
)
from PySide6.QtGui import QDesktopServices, QGuiApplication

from lgui.requests import ReplyChannel
from lgui.theme import theme_map, system_theme, normalize_palette
from pro_max.contracts import (
    RunSpec, KIND_MAPPING, KIND_PREVIEW, KIND_EXPORT_CONFIRM,
)
from pro_max.model.ui_logic import (
    ENCODINGS, MAX_BATCH_FILES, OPTIONAL_PACKAGES,
    LogBuffer, default_preview_settings, defaults,
    memory_estimate, normalize_path, path_key, positive_float,
    price_age_months, project_document, read_json, restorable_files,
    scan_paths, session_state, update_recent, validate_project,
    validated_settings, write_generation_reports, write_json,
)


_log = logging.getLogger(__name__)


STATE_TEXT = {
    "idle": "就绪",
    "starting": "准备中",
    "mapping": "阶段 1/4 · 文件解析与映射",
    "scanning": "阶段 2/4 · 数据扫描",
    "preloading": "阶段 3/4 · 数据预加载",
    "preview": "阶段 4/4 · 预览与参数",
    "confirm": "导出确认",
    "generating": "正在生成图表",
    "reporting": "正在导出报告",
    "cancelling": "正在取消",
    "done": "完成",
    "failed": "失败",
    "cancelled": "已取消",
}


_TOOL_FALLBACK_ROUTES = {"simulation", "diagnosis", "economics", "optimization"}

# 主窗工具菜单 → 专业分析 action（打开专业窗口后接着跑它的那一项）
_TOOL_ACTION_MAP = {
    "diagnosis": "diagnose",
    "economics": "settlement",
    "optimization": "optimization",
    "simulation": "simulation",
}


def _tool_fallback_route(name, preview_ui) -> bool:
    """G-12：主窗工具菜单在 app_services 里没 service 时，改走「打开专业分析窗口（A 模式）+ 跑对应 action」。

    P1-5：open 会立即提交 reload（busy=True），以前紧跟着 runAction 必撞 busy 被拒。
    现在把 action 作为 pending_action 交给 openProfessional，等 reload 完成后再执行；
    不支持 pending_action 的旧对象（含测试桩）保持「打开后立即 runAction」的原调用方式。
    """
    if name not in _TOOL_FALLBACK_ROUTES or preview_ui is None:
        return False
    opener = getattr(preview_ui, "openProfessional", None)
    if not callable(opener):
        return False

    action = _TOOL_ACTION_MAP.get(name)

    def _run_action_now():
        try:
            pb = getattr(preview_ui, "professional", None)
            runner = getattr(pb, "runAction", None) if pb is not None else None
            if callable(runner):
                runner(action, {})
        except Exception:
            _log.exception("工具菜单回落动作 %s 执行失败", action)

    if action and _opener_accepts_pending_action(opener):
        try:
            opener("A", pending_action={"name": action, "payload": {}})
        except Exception:
            return False
        return True

    try:
        opener("A")
    except Exception:
        return False

    if action:
        _run_action_now()

    return True


def _opener_accepts_pending_action(opener) -> bool:
    """openProfessional 是否支持 pending_action 关键字（兼容只收 mode 的旧桩）。"""
    try:
        params = inspect.signature(opener).parameters.values()
    except (TypeError, ValueError):
        return False

    return any(
        param.name == "pending_action"
        or param.kind == inspect.Parameter.VAR_KEYWORD
        for param in params
    )


class _BridgeGeometryStore:
    """PanelBridge 几何存取用的 cfg 适配器。

    ui.window_state 需要的是 .cfg（字典）/ ._lock / .save()；AppBridge 的配置就是 _cfg 字典 + _save()。
    之前 PanelBridge._cfg 取的是会话的 cfg（MappingSession.cfg 是映射历史对象，现网恒为 None）→
    mapping/export 面板的 geometry()/saveGeometry() 永远提前 return，窗口位置从未落盘。
    """

    def __init__(self, bridge):
        self._bridge = bridge
        self._lock = threading.RLock()

    @property
    def cfg(self):
        return self._bridge._cfg

    def save(self):
        return self._bridge._save()


class AppBridge(QObject):
    stateChanged = Signal()
    filesChanged = Signal()
    themeChanged = Signal()
    busyChanged = Signal()
    progressChanged = Signal()
    settingsChanged = Signal()
    toolsChanged = Signal()

    logLine = Signal(str)
    logBatch = Signal("QVariantList")  # type: ignore[arg-type]
    expandLog = Signal()
    finished = Signal(object)
    dialogRequested = Signal(int, str, "QVariantMap")  # type: ignore[arg-type]
    dismissRunDialogs = Signal()
    previewReady = Signal(str)

    toast = Signal(str, str)
    message = Signal(str, str)
    question = Signal(int, str, str, bool)
    completed = Signal("QVariantMap")  # type: ignore[arg-type]
    welcomeRequested = Signal()
    closeReady = Signal()
    engineModeChanged = Signal(str)
    toolRequested = Signal(str, "QVariantMap")  # type: ignore[arg-type]

    _event = Signal(object)

    def __init__(
        self,
        parent=None,
        *,
        services=None,
        config_path=None,
        version="",
    ):
        super().__init__(parent)

        self._services = dict(services or {})
        self._version = str(version or self._services.get("version", ""))
        self._engine = None
        self._ui_dialogs = False
        self._state = "idle"
        self._status = "就绪"
        self._phase = ""
        self._eta = ""
        self._busy = False
        self._progress = 0
        self._progress_max = 0
        self._phase_started = time.monotonic()

        self._rows = []
        self._allowed_huge = set()
        self._memory = {}
        self._mappings = {}
        # F-MAP-01：MappingSession 的 cfg（QSettings 映射历史）+ 文件级记忆
        from pro_max.bridge.mapping_memory import LocalMappingMemory
        self._mapping_memory = LocalMappingMemory()
        self._runner = None
        self._channel = None
        self._generation = 0
        self._pending_dialog = None
        self._next_dialog_token = 0
        self._seen_requests = set()
        self._terminal = None
        self._run_result = None
        self._run_error = ""
        self._last_result = {}
        self._last_context = {}
        self._last_preview = {}
        self._price_warned = False
        self._cjk_font_noticed = False

        self._closing = False
        self._closed = False
        self._close_geometry = {}
        self._question_id = 0
        self._questions = {}
        self._worker_serial = 0
        self._work = {}
        self._stop_work = threading.Event()
        self._pool = ThreadPoolExecutor(
            max_workers=2,
            thread_name_prefix="lg-workbench",
        )

        self._event.connect(
            self._dispatch,
            Qt.ConnectionType.QueuedConnection,
        )

        base = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppConfigLocation
        )
        self._config_path = (
            Path(config_path) if config_path
            else Path(base or Path.home() / ".loomgrid") / "workbench.json"
        )

        self._cfg = defaults()
        self._config_warning = ""

        try:
            loader = self._services.get("load_settings")
            if loader:
                self._cfg = validated_settings(loader())
            elif self._config_path.is_file():
                self._cfg = validated_settings(read_json(self._config_path))
        except Exception as exc:
            self._config_warning = f"配置读取失败，已使用默认值：{exc}"

        self._theme_name = "deep" if self._cfg["dark_theme"] else "light"
        # 可选配色套件：obsidian / jade / copper / steel；坏值回退默认并写回。
        self._palette_name = normalize_palette(
            self._cfg.get("ui_palette", "obsidian")
        )
        self._cfg["ui_palette"] = self._palette_name

        out = self._cfg["last_output_dir"]
        if not out or not os.path.isdir(out):
            desktop = QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.DesktopLocation
            )
            out = os.path.join(
                desktop or os.path.expanduser("~/Desktop"),
                "负荷曲线输出",
            )
        self._output_dir = out

        self._logs = LogBuffer()
        self._log_paused = False
        self._log_handler = None
        self._logger = logging.getLogger(f"loomgrid.workbench.{id(self)}")
        self._logger.propagate = False
        self._open_session_log()

        self._log_timer = QTimer(self)
        self._log_timer.setInterval(500)
        self._log_timer.timeout.connect(self._flush_logs)
        self._log_timer.start()

        self._finish_timer = QTimer(self)
        self._finish_timer.setInterval(40)
        self._finish_timer.timeout.connect(self._try_finish)

        self._install_queue = deque()
        self._install_process = None
        self._install_tail = ""
        self._missing = self._check_dependencies()

        from pro_max.imaging.provider import PreviewImageProvider
        from pro_max.imaging.scheduler import PreviewScheduler

        self._preview_provider = PreviewImageProvider()
        self._preview_sched = PreviewScheduler(
            self._preview_provider, parent=self,
        )
        self._preview_sched.ready.connect(self._on_preview_ready)

        # B8-02：全量预览窗口的桥（PreviewDialog.qml）
        from pro_max.bridge.preview import PreviewBridge
        self._preview_ui = PreviewBridge(self, parent=self)
        self.dismissRunDialogs.connect(self._preview_ui.stop)
        self._preview_bank_registered = False

        # B8-03/04：全量 mapping / export_confirm 对话框的路由（RunDialogRouter）
        from pro_max.bridge.run_dialogs import RunDialogRouter
        self._dialog_router = RunDialogRouter(
            tools=self._dialog_tools(),
            decode=self._decode_run_dialog,
            answer=self._dialog_answer,
            cancel=self._dialog_cancel,
            parent=self,
        )
        # 映射/导出面板的窗口几何存储：把本桥的配置字典包成 ui.window_state 认可的 cfg
        self._dialog_router.set_geometry_store(_BridgeGeometryStore(self))
        self._dialog_kind = None

    @Property(QObject, constant=True)
    def preview(self):
        return self._preview_ui

    @Property(QObject, constant=True)
    def runDialogs(self):
        return self._dialog_router

    @Property("QVariantMap", notify=themeChanged)  # type: ignore[arg-type]
    def skin(self):
        # RunPanelWindow / MappingDialog / ExportConfirmDialog 用的 skin 别名
        t = self._theme_tokens()
        # 2026-12-27 Fluent 重构：skin 之前只导出旧别名；新策略窗（StrategyButton 等）会裸读
        # skin.<新 token>（radiusCtl / fControl / controlHeight / onAccent / surfaceHover …）
        # → 直接把全量 theme token 也当底色带上，再叠旧别名。
        d = dict(t)
        d.update({
            "bg0": t.get("bgBase"),
            "bg1": t.get("bgPanel"),
            "bg2": t.get("bgRaised"),
            "text0": t.get("textPrimary"),
            "text1": t.get("textSecondary"),
            "accent": t.get("accent"),
            "line0": t.get("lineSubtle"),
            "danger": t.get("danger"),
            "fsBody": t.get("fs3"),
            "fsSmall": t.get("fs2"),
            "radMd": t.get("rad2"),
            "accentWarm": t.get("warning"),
            # strategy QML 的命名（StrategyWindow/StrategyButton 用）
            "bg": t.get("bgBase"),
            "bg3": t.get("bgRaised"),
            "text": t.get("textPrimary"),
            "text2": t.get("textTertiary"),
            "line": t.get("lineSubtle"),
            "success": t.get("success"),
            "warning": t.get("warning"),
            "fsSm": t.get("fs2"),
            "fsMd": t.get("fs3"),
            "textOnAccent": t.get("accentInk"),
            # 旧 strategy QML 还用过、theme_map 里没有的两个别名
            "fsLg": t.get("fs4"),
            "radSm": t.get("rad1"),
        })
        return d

    # ---------- QML 属性 ----------

    @Property(str, notify=stateChanged)
    def state(self):
        return self._state

    @Property(str, notify=stateChanged)
    def status(self):
        return self._status

    @Property(str, notify=stateChanged)
    def phase(self):
        return self._phase

    @Property(str, notify=stateChanged)
    def eta(self):
        return self._eta

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(bool, notify=busyChanged)
    def locked(self):
        return (
            self._busy or bool(self._work)
            or self._install_process is not None
            or self._closing
        )

    @Property(int, notify=progressChanged)
    def progress(self):
        return self._progress

    @Property(int, notify=progressChanged)
    def progressMax(self):
        return self._progress_max

    @Property("QVariantList", notify=filesChanged)  # type: ignore[arg-type]
    def files(self):
        return [r["path"] for r in self._rows]

    @Property("QVariantList", notify=filesChanged)  # type: ignore[arg-type]
    def fileRows(self):
        return [dict(r) for r in self._rows]

    @Property(str, notify=themeChanged)
    def themeName(self):
        return self._theme_name

    @Property(str, notify=themeChanged)
    def paletteName(self):
        return self._palette_name

    @Property(str, notify=settingsChanged)
    def outputDir(self):
        return self._output_dir

    @Property(bool, notify=settingsChanged)
    def quickMode(self):
        return self._cfg["quick_mode"]

    @Property(str, notify=settingsChanged)
    def engineMode(self):
        return self._cfg["engine_mode"]

    @Property(int, notify=settingsChanged)
    def densityMode(self):
        """界面密度：-1 跟随设计系统 / 0 标准 / 1 紧凑（配置键 density_mode）。"""
        return int(self._cfg.get("density_mode", -1))

    def _density_compact(self):
        """紧凑密度开关：density_mode == 1；“跟随设计系统”( -1 ) 按标准算。"""
        return int(self._cfg.get("density_mode", -1)) == 1

    def _theme_tokens(self):
        """theme_map 带密度与配色：紧凑时 A5.1 度量全部变紧，配色跟随 ui_palette。"""
        return theme_map(
            self._theme_name,
            self._density_compact(),
            self._palette_name,
        )

    @Property("QVariantMap", notify=settingsChanged)  # type: ignore[arg-type]
    def settings(self):
        return dict(self._cfg)

    @Property("QVariantList", notify=settingsChanged)  # type: ignore[arg-type]
    def recentFiles(self):
        return [
            p for p in self._cfg["recent_files"]
            if os.path.isfile(p)
        ][:8]

    @Property("QVariantList", notify=settingsChanged)  # type: ignore[arg-type]
    def recentDirs(self):
        return [
            p for p in self._cfg["recent_output_dirs"]
            if os.path.isdir(p)
        ][:10]

    @Property(str, constant=True)
    def version(self):
        return self._version

    @Property("QVariantList", notify=toolsChanged)  # type: ignore[arg-type]
    def missingDependencies(self):
        return list(self._missing)

    def app_set(self, key, default=None):
        """Runner 读取工作台设置（与 services.config.Config.app_set 同形）。"""
        return self._cfg.get(key, default)

    @Property("QVariantMap", notify=toolsChanged)  # type: ignore[arg-type]
    def capabilities(self):
        names = (
            "health", "simulation", "batch", "diagnosis",
            "economics", "optimization", "retry", "reopen_preview",
        )
        return {
            name: callable(self._services.get(name))
            for name in names
        }

    @Property(str, notify=settingsChanged)
    def logDirectory(self):
        return str(
            self._cfg.get("log_dir")
            or self._config_path.parent / "logs"
        )

    # ---------- 基础设施 ----------

    def attach_engine(self, engine):
        self._engine = engine
        engine.rootContext().setContextProperty(
            "theme", self._theme_tokens(),
        )

        if not getattr(self, "_preview_bank_registered", False):
            engine.addImageProvider(
                "b8preview", self._preview_ui.image_provider(),
            )
            self._preview_bank_registered = True

    def bind_strategy_bridge(self, strategy_bridge):
        """把策略管理器桥接到预览桥（同一 Config、同一省份/时段刷新链路）。"""
        self._preview_ui.bind_strategy_bridge(strategy_bridge)

    def image_provider(self):
        return self._preview_provider

    def _save(self):
        try:
            saver = self._services.get("save_settings")
            if saver:
                saver(dict(self._cfg))
            else:
                write_json(self._config_path, self._cfg)
            return True
        except Exception as exc:
            self._log(f"保存配置失败：{exc}", "error")
            return False

    def _open_session_log(self):
        try:
            folder = Path(self.logDirectory)
            folder.mkdir(parents=True, exist_ok=True)

            old = sorted(folder.glob("session_*.log"), reverse=True)
            for path in old[9:]:
                try:
                    path.unlink()
                except OSError:
                    pass

            name = datetime.now().strftime("session_%Y%m%d_%H%M%S_%f.log")
            handler = logging.FileHandler(folder / name, encoding="utf-8")
            handler.setFormatter(logging.Formatter(
                "%(asctime)s [%(levelname)s] %(message)s"
            ))

            previous = self._log_handler
            self._log_handler = handler
            self._logger.addHandler(handler)

            if previous:
                self._logger.removeHandler(previous)
                previous.close()

            self._logger.setLevel(
                logging.DEBUG if self._cfg["debug"] else logging.INFO
            )
        except OSError as exc:
            self._config_warning = f"日志目录不可用：{exc}"

    def _log(self, text, level="info"):
        text = str(text)
        self._logs.append(text, level)
        self.logLine.emit(text)

        severity = {
            "warning": logging.WARNING,
            "error": logging.ERROR,
        }.get(level, logging.INFO)

        self._logger.log(severity, "[%s] %s", level, text)

        if level in ("warning", "error"):
            self.expandLog.emit()

    @Slot()
    def _flush_logs(self):
        if self._log_paused:
            return

        batch = self._logs.flush(50)
        self._log_timer.setInterval(self._logs.interval)
        if batch:
            self.logBatch.emit(batch)

    @Slot(bool)
    def pauseLogs(self, paused):
        self._log_paused = bool(paused)
        if not paused:
            self._flush_logs()

    @Slot(str, result="QVariantList")
    def logHistory(self, level):
        return self._logs.history(level)

    def _set_status(self, text):
        self._status = str(text)
        self.stateChanged.emit()

    def _set_state(self, state):
        self._state = str(state)
        self._status = STATE_TEXT.get(self._state, self._state)
        self._phase = self._status if self._busy else ""

        if state not in ("generating", "scanning", "preloading"):
            self._eta = ""

        self.stateChanged.emit()

    def _set_busy(self, value):
        value = bool(value)
        if self._busy != value:
            self._busy = value
            self.busyChanged.emit()

    def _ask(self, title, text, callback, default_yes=False):
        self._question_id += 1
        token = self._question_id
        self._questions[token] = callback
        self.question.emit(token, title, text, bool(default_yes))

    @Slot(int, bool)
    def respond(self, token, accepted):
        fn = self._questions.pop(int(token), None)
        if fn is not None:
            try:
                fn(bool(accepted))
            except Exception as exc:
                self._log(f"确认操作失败：{exc}", "error")
                self.message.emit("操作失败", str(exc))

    def _submit(self, name, fn, done):
        self._worker_serial += 1
        ident = self._worker_serial
        self._work[ident] = (name, done)
        self.busyChanged.emit()

        future = self._pool.submit(fn)

        def dispatch(f):
            try:
                value = f.result()
                event = ("worker", ident, value, "")
            except Exception:
                event = ("worker", ident, None, traceback.format_exc())
            try:
                self._event.emit(event)
            except RuntimeError:
                pass

        future.add_done_callback(dispatch)

    @Slot(object)
    def _dispatch(self, event):
        if self._closed:
            return

        kind = event[0]

        if kind == "worker":
            _, ident, value, error = event
            pending = self._work.pop(ident, None)
            self.busyChanged.emit()

            if pending is None:
                return

            name, done = pending
            try:
                if error:
                    self._log(f"{name}失败：\n{error}", "error")
                    if name == "生成报告":
                        self._finish_reports({"errors": [error]})
                    elif not self._closing:
                        self.message.emit(f"{name}失败", error[-2000:])
                elif not self._closing or name == "生成报告":
                    done(value)
            except Exception as exc:
                self._log(f"{name}结果处理失败：{exc}", "error")
                if name == "生成报告":
                    self._release_runner()
            finally:
                self._try_close()
            return

        _, generation, name, data = event

        if generation != self._generation or self._runner is None:
            return

        if name == "log":
            self._log(str(data))
        elif name == "progress":
            self._on_progress(data)
        elif name == "maximum":
            self._on_progress_max(data)
        elif name == "state":
            state = str(data)
            if self._state != "cancelling":
                self._set_state(state)
            if state in ("done", "failed", "cancelled"):
                self._terminal = state
                self._finish_timer.start()
        elif name == "eta":
            self._eta = str(data)
            self.stateChanged.emit()
        elif name == "dialog":
            self._handle_dialog(*data)
        elif name == "result":
            self._run_result = dict(data or {})
            self._terminal = "done"
            self._finish_timer.start()
        elif name == "failure":
            self._run_error = str(data)
            self._terminal = "failed"
            self._finish_timer.start()
        elif name == "thread_end":
            if not self._terminal:
                self._terminal = (
                    "cancelled" if self._state == "cancelling"
                    else "failed"
                )
            self._finish_timer.start()

    def _norm(self, value):
        if isinstance(value, QUrl):
            return value.toLocalFile() if value.isLocalFile() else ""

        value = str(value or "")
        if value.startswith("file:"):
            url = QUrl(value)
            return url.toLocalFile() if url.isLocalFile() else ""
        return value

    @Slot(QUrl, result=str)
    def localPath(self, url):
        return self._norm(url)

    @Slot(str, result=QUrl)
    def fileUrl(self, path):
        return QUrl.fromLocalFile(path)

    # ---------- 主题、设置 ----------

    @Slot(str)
    def setTheme(self, name):
        if name not in ("deep", "light"):
            return

        self._theme_name = name
        self._cfg["dark_theme"] = name == "deep"

        if self._engine is not None:
            self._engine.rootContext().setContextProperty(
                "theme", self._theme_tokens(),
            )

        self._save()
        self.themeChanged.emit()
        self.settingsChanged.emit()

    @Slot(str)
    def setPalette(self, key):
        """切换配色套件并写盘（obsidian / jade / copper / steel）。"""
        key = normalize_palette(key)
        if key == self._palette_name:
            return

        self._palette_name = key
        self._cfg["ui_palette"] = key

        if self._engine is not None:
            self._engine.rootContext().setContextProperty(
                "theme", self._theme_tokens(),
            )

        self._save()
        self.themeChanged.emit()
        self.settingsChanged.emit()

    @Slot()
    def toggleTheme(self):
        self.setTheme("light" if self._theme_name == "deep" else "deep")

    @Slot(result=str)
    def followSystemTheme(self):
        """跟随系统深浅色：读 Windows AppsUseLightTheme，取不到回退浅色。"""
        name = system_theme('light')
        self.setTheme(name)
        return name

    @Slot(int)
    def setDensityMode(self, mode):
        """切换界面密度并写盘（-1 跟随设计系统 / 0 标准 / 1 紧凑），重启从配置恢复。"""
        if mode not in (-1, 0, 1):
            return
        if int(self._cfg.get("density_mode", -1)) == mode:
            return

        self._cfg["density_mode"] = int(mode)
        self._save()

        if self._engine is not None:
            self._engine.rootContext().setContextProperty(
                "theme", self._theme_tokens(),
            )

        self.themeChanged.emit()
        self.settingsChanged.emit()

    @Slot(str)
    def setEngineMode(self, mode):
        if self.locked or mode not in ("basic", "professional"):
            return
        if mode == self.engineMode:
            return

        try:
            setter = self._services.get("set_engine_mode")
            if setter:
                setter(mode)

            self._cfg["engine_mode"] = mode
            self._save()
            self.settingsChanged.emit()
            self.engineModeChanged.emit(mode)

            label = "基础" if mode == "basic" else "专业"
            self._log(f"引擎模式已切换：{label}", "info")
            self.toast.emit(f"已选择{label}模式", "success")
        except Exception as exc:
            self.message.emit("引擎切换失败", str(exc))
            self.settingsChanged.emit()

    @Slot(bool)
    def setQuickMode(self, enabled):
        if self.locked:
            return
        self._cfg["quick_mode"] = bool(enabled)
        self._save()
        self.settingsChanged.emit()

    # ---------- 高级模式（可自定义工程/经济参数，v3.2.31 新增） ----------

    @Property(bool, notify=settingsChanged)
    def advancedMode(self):
        """高级模式开关：开 → 下面 advancedParams 里的覆盖值生效。"""
        from core import advanced_params as ap
        return ap.advanced_enabled()

    @Slot(bool)
    def setAdvancedMode(self, enabled):
        from core import advanced_params as ap
        try:
            ap.set_advanced_enabled(bool(enabled))
        except Exception as exc:
            self.message.emit("高级模式", str(exc))
            return
        self.settingsChanged.emit()

    @Property("QVariantList", notify=settingsChanged)  # type: ignore[arg-type]
    def advancedParams(self):
        """全部可自定义参数（name/label/group/unit/desc/min/max/default/value/overridden）。"""
        from core import advanced_params as ap
        return ap.params_view()

    @Slot(str, float)
    def setAdvancedParam(self, name, value):
        from core import advanced_params as ap
        try:
            ap.set_param(name, value)
        except Exception as exc:
            self.message.emit("高级参数", str(exc))
            return
        self.settingsChanged.emit()

    @Slot(str)
    def resetAdvancedParam(self, name):
        from core import advanced_params as ap
        ap.reset_param(name)
        self.settingsChanged.emit()

    @Slot()
    def resetAdvancedParams(self):
        from core import advanced_params as ap
        ap.reset_all_params()
        self.settingsChanged.emit()

    @Property(str, notify=settingsChanged)
    def effConvention(self):
        """效率口径：rte（系统效率=往返 RTE，单边=√eff）/ oneway（旧单次因子）。"""
        from core import advanced_params as ap
        return ap.get_eff_convention()

    @Slot(str)
    def setEffConvention(self, name):
        from core import advanced_params as ap
        try:
            ap.set_eff_convention(name)
        except Exception as exc:
            self.message.emit("效率口径", str(exc))
            return
        self.settingsChanged.emit()

    @Slot("QVariantMap")
    def saveSettings(self, values):
        if self.locked:
            return

        allowed = {
            "scan_workers", "plot_processes", "enable_particles",
            "skip_animation", "debug", "show_welcome", "log_dir",
            "auto_open_dir", "chart_dark_theme", "ui_palette",
        }

        try:
            merged = dict(self._cfg)
            merged.update({
                k: v for k, v in dict(values).items() if k in allowed
            })
            merged = validated_settings(merged)

            old_log = self._cfg["log_dir"]
            if merged["log_dir"]:
                Path(merged["log_dir"]).mkdir(parents=True, exist_ok=True)

            old_palette = self._palette_name
            self._cfg = merged
            if old_log != merged["log_dir"]:
                self._open_session_log()

            self._logger.setLevel(
                logging.DEBUG if merged["debug"] else logging.INFO
            )

            palette_changed = (
                merged.get("ui_palette", "obsidian") != old_palette
            )
            self._palette_name = normalize_palette(
                merged.get("ui_palette", "obsidian")
            )
            if palette_changed and self._engine is not None:
                self._engine.rootContext().setContextProperty(
                    "theme", self._theme_tokens(),
                )
                self.themeChanged.emit()

            self._save()
            self.settingsChanged.emit()
            self.toast.emit("设置已保存", "success")
        except Exception as exc:
            self.message.emit("保存设置失败", str(exc))

    # ---------- 文件列表 ----------

    @Slot("QVariantList")
    def addFiles(self, paths):
        if self.locked:
            return

        normalized = [self._norm(p) for p in paths or []]
        normalized = [p for p in normalized if p]

        if not normalized:
            return

        self._stop_work.clear()
        existing = list(self.files)
        threshold = self._services.get("huge_file_size")

        self._set_status("正在检查文件…")
        self._submit(
            "文件扫描",
            lambda: scan_paths(
                normalized,
                existing,
                huge_bytes=threshold,
                stop=self._stop_work,
            ),
            self._confirm_add,
        )

    def _confirm_add(self, result):
        if result["cancelled"]:
            return

        for error in result["errors"]:
            self._log(f"扫描目录：{error}", "warning")

        if result["overflow"]:
            self._ask(
                "文件数量过多",
                f"检测到 {result['total']} 个文件，超过建议上限 "
                f"{MAX_BATCH_FILES} 个。\n\n"
                f"是否仅加载前 {MAX_BATCH_FILES} 个？",
                lambda yes: (
                    self._confirm_huge(result)
                    if yes else self._set_status("已取消添加")
                ),
                True,
            )
        else:
            self._confirm_huge(result)

    def _confirm_huge(self, result):
        huge = set(result["huge"])

        if not huge:
            self._commit_add(result, False)
            return

        names = "\n".join(
            f"{r['name']}（{r['sizeText']}）"
            for r in result["rows"] if r["path"] in huge
        )

        self._ask(
            "超大文件提示",
            "以下文件较大，处理可能耗时较长或失败：\n\n"
            f"{names}\n\n是否仍要加载？",
            lambda yes: self._commit_add(result, yes),
            False,
        )

    def _commit_add(self, result, allow_huge):
        if self._closing:
            return

        huge = set(result["huge"])
        existing = {path_key(p) for p in self.files}
        accepted = []

        for row in result["rows"]:
            fp = row["path"]
            key = path_key(fp)

            if key in existing:
                continue
            if fp in huge and not allow_huge:
                continue

            if fp in huge:
                self._allowed_huge.add(fp)

            self._rows.append(row)
            existing.add(key)
            accepted.append(fp)

        if accepted:
            self._cfg["recent_files"] = update_recent(
                self._cfg["recent_files"], accepted,
            )

            getter = self._services.get("memory_get")
            if getter:
                restored = 0
                for fp in accepted:
                    try:
                        memory = getter(fp)
                        if memory:
                            self._memory[fp] = memory
                            if memory.get("mapping"):
                                self._mappings[fp] = memory["mapping"]
                            restored += 1
                    except Exception as exc:
                        self._log(f"读取文件记忆失败：{exc}", "warning")

                if restored:
                    self.toast.emit(
                        f"已恢复 {restored} 个文件的配置记忆", "success"
                    )

            self._save()
            self.filesChanged.emit()
            self.settingsChanged.emit()
            self._log(f"已添加 {len(accepted)} 个文件")
            self.toast.emit(f"已添加 {len(accepted)} 个文件", "success")

        duplicates = result["duplicates"]
        if duplicates:
            self._set_status(
                f"已添加 {len(accepted)} 个，跳过 {duplicates} 个重复文件"
            )
        elif self._rows:
            self._set_status(f"共 {len(self._rows)} 个文件待处理")
        else:
            self._set_status("未找到支持的 Excel / CSV 文件")

    @Slot("QVariantList")
    def deleteFiles(self, paths):
        if self.locked:
            return

        wanted = {path_key(str(p)) for p in paths}
        selected = [p for p in self.files if path_key(p) in wanted]

        if not selected:
            return

        self._ask(
            "删除选中文件",
            f"从列表中移除选中的 {len(selected)} 个文件？\n"
            "不会删除磁盘上的源文件。",
            lambda yes: self._remove(selected) if yes else None,
        )

    def _remove(self, paths):
        if self.locked:
            return

        removing = set(paths)
        self._rows = [
            r for r in self._rows if r["path"] not in removing
        ]

        for path in removing:
            self._allowed_huge.discard(path)
            self._memory.pop(path, None)
            self._mappings.pop(path, None)

        self.filesChanged.emit()
        self._set_status(
            f"共 {len(self._rows)} 个文件待处理" if self._rows else "就绪"
        )

    @Slot()
    def clearFiles(self):
        if self.locked or not self._rows:
            return

        snapshot = list(self.files)

        def clear(yes):
            if yes:
                self._remove(snapshot)
                self._log("文件列表已清空")

        self._ask("确认清空", "清空所有文件？", clear)

    @Slot()
    def undoLastFile(self):
        if self.locked or not self._rows:
            return
        self._remove([self._rows[-1]["path"]])
        self._log(f"已撤销，剩余 {len(self._rows)} 个文件")
        self.toast.emit("已撤销", "info")

    @Slot(int, int)
    def moveFile(self, source, target):
        if self.locked:
            return

        if (
            0 <= source < len(self._rows)
            and 0 <= target < len(self._rows)
            and source != target
        ):
            item = self._rows.pop(source)
            self._rows.insert(target, item)
            self.filesChanged.emit()

    def _file_status(self, path, status):
        if not path:
            return

        for row in self._rows:
            if path_key(row["path"]) == path_key(path):
                row["status"] = status
                self.filesChanged.emit()
                break

    @Slot(str)
    def setOutputDir(self, path):
        if self.locked:
            return

        path = normalize_path(self._norm(path))
        if not path:
            return

        self._output_dir = path
        self._cfg["last_output_dir"] = path
        self._cfg["recent_output_dirs"] = update_recent(
            self._cfg["recent_output_dirs"], [path],
        )
        self._save()
        self.settingsChanged.emit()

    @Slot()
    def openOutput(self):
        self.openPath(self._output_dir)

    @Slot()
    def openLogDirectory(self):
        try:
            Path(self.logDirectory).mkdir(parents=True, exist_ok=True)
            self.openPath(self.logDirectory)
        except OSError as exc:
            self.message.emit("打开日志目录失败", str(exc))

    @Slot(str)
    def openPath(self, path):
        if not path or not os.path.exists(path):
            self.message.emit(
                "提示", "目录或文件尚不存在，生成完成后再试。",
            )
            return

        if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
            self.message.emit("打开失败", path)

    @Slot(str)
    def copyText(self, text):
        QGuiApplication.clipboard().setText(str(text))
        self.toast.emit("已复制到剪贴板", "success")

    # ---------- 开始、Runner、取消 ----------

    @Slot()
    def start(self):
        self._start(self._output_dir)

    @Slot(str)
    def startWithOutput(self, output_dir):
        self._start(self._norm(output_dir) or self._output_dir)

    def _start(self, output_dir):
        if self.locked or self._pending_dialog is not None:
            return

        if not self._rows:
            self._log("请先添加文件", "warning")
            return

        missing = [p for p in self.files if not os.path.isfile(p)]
        if missing:
            self.message.emit(
                "源文件不存在",
                "\n".join(missing[:10]),
            )
            return

        if not self._price_warned:
            self._price_warned = True
            version = self._services.get("price_data_version", "")
            age = price_age_months(version)
            limit = self._services.get("price_check_months", 6)
            if age > limit:
                self.toast.emit(
                    f"电价数据已 {age} 个月未更新（{version}），"
                    "请核对现行政策。",
                    "warning",
                )

        try:
            os.makedirs(output_dir, exist_ok=True)
        except OSError as exc:
            self.message.emit("无法创建输出目录", str(exc))
            return

        try:
            import psutil

            size = sum(os.path.getsize(p) for p in self.files)
            estimate = memory_estimate(
                size, psutil.virtual_memory().available,
            )
            if estimate["warn"]:
                self._ask(
                    "内存预警",
                    f"预估需要 {estimate['estimated'] / 1024**3:.1f} GB，"
                    f"可用 {estimate['available'] / 1024**3:.1f} GB。\n\n"
                    "建议分批处理或关闭其他程序。\n仍要继续？",
                    lambda yes: (
                        self._launch(output_dir) if yes else None
                    ),
                )
                return
        except (ImportError, OSError) as exc:
            _log.debug("内存预警评估失败，直接继续：%s", exc)

        self._launch(output_dir)

    def _launch(self, output_dir):
        if self.locked or not self._rows:
            return

        self._generation += 1
        generation = self._generation
        # P0-3：每次任务启动解析一份不可变口径快照（任务内复用）。
        try:
            from core.conventions import resolve_conventions

            self._conventions = resolve_conventions(self._cfg)
        except ValueError as exc:
            self._log(f"口径配置无效，回退默认：{exc}", "warning")
            self._conventions = None

        # 显式写过的口径键（否则 Conventions 的默认 demand_policy="strict" 不等价旧的 None）
        _conv = self._cfg.get("conventions")
        _explicit = dict(_conv) if isinstance(_conv, dict) else {}
        for _key in ("demand_policy", "midnight_24_belongs_to"):
            if _key in self._cfg:
                _explicit.setdefault(_key, self._cfg[_key])
        self._convention_explicit = _explicit

        self._seen_requests.clear()
        self._pending_dialog = None
        self._run_result = None
        self._run_error = ""
        self._terminal = None
        self._last_preview = {}
        self._progress = 0
        self._progress_max = 0
        self.progressChanged.emit()

        for row in self._rows:
            row["status"] = "pending"
        self.filesChanged.emit()

        self._output_dir = output_dir
        self._cfg["last_output_dir"] = output_dir
        self._save()
        self.settingsChanged.emit()

        self._set_busy(True)
        self._set_state("starting")
        self._log("=" * 40, "title")
        self._log("开始处理流程…")

        def post(name, data=None):
            try:
                self._event.emit(("run", generation, name, data))
            except RuntimeError:
                pass

        try:
            build_spec = self._services.get("build_spec")

            if build_spec:
                spec = build_spec({
                    "files": list(self.files),
                    "output_dir": output_dir,
                    "ui_dialogs": self._ui_dialogs,
                    "settings": dict(self._cfg),
                    "memory": dict(self._memory),
                    "mappings": dict(self._mappings),
                    "allowed_huge_files": set(self._allowed_huge),
                })
            else:
                if self._allowed_huge:
                    raise RuntimeError(
                        "已允许超大文件，但尚未接入强制分块读取的 "
                        "RunSpec 构造器。"
                    )

                spec = RunSpec(
                    files=list(self.files),
                    output_dir=output_dir,
                    use_mapping_dialog=self._ui_dialogs,
                    midnight_24_belongs_to=(
                        self._conventions.midnight_24_belongs_to
                        if self._conventions is not None else 'auto'
                    ),
                )

            self._channel = ReplyChannel()
            self._channel.set_emit(
                lambda token, kind, payload: post(
                    "dialog", (token, kind, payload),
                )
            )

            factory = self._services.get("runner_factory")
            if factory is None:
                from pro_max.pipeline.runner import Runner
                factory = Runner

            runner = factory(spec, self._channel, config_manager=self, parent=self)
            self._runner = runner

            runner.log.connect(lambda value: post("log", value))
            runner.stateChanged.connect(
                lambda value: post("state", value)
            )
            runner.progressMax.connect(
                lambda value: post("maximum", value)
            )
            runner.progress.connect(
                lambda value: post("progress", value)
            )
            runner.dialogRequested.connect(
                lambda token, kind, payload: post(
                    "dialog", (token, kind, payload),
                )
            )
            runner.finishedRun.connect(
                lambda result: post("result", result)
            )
            runner.failedRun.connect(
                lambda error: post("failure", error)
            )

            if hasattr(runner, "eta"):
                runner.eta.connect(lambda value: post("eta", value))

            if isinstance(runner, QThread):
                runner.finished.connect(lambda: post("thread_end"))

            runner.start()
        except Exception as exc:
            self._log(f"启动失败：{exc}", "error")
            self._set_busy(False)
            self._set_state("failed")
            self._runner = None
            self._channel = None
            self.message.emit("启动失败", str(exc))

    def _on_progress_max(self, n):
        self._progress_max = max(0, int(n))
        self._progress = 0
        self._phase_started = time.monotonic()
        self._eta = ""
        self.progressChanged.emit()
        self.stateChanged.emit()
        self._taskbar()

    def _on_progress(self, n):
        value = max(0, int(n))
        if self._progress_max > 0:
            value = min(value, self._progress_max)
        self._progress = value

        if (
            value > 0 and self._progress_max > value
            and not hasattr(self._runner, "eta")
        ):
            elapsed = time.monotonic() - self._phase_started
            remaining = int(
                elapsed * (self._progress_max - value) / value
            )
            self._eta = (
                f"预计剩余 {remaining // 60:02d}:{remaining % 60:02d}"
            )
            self.stateChanged.emit()
        elif value == self._progress_max:
            self._eta = ""
            self.stateChanged.emit()

        self.progressChanged.emit()
        self._taskbar()

    def _taskbar(self):
        fn = self._services.get("taskbar_progress")
        if fn:
            try:
                fn(self._busy, self._progress, self._progress_max)
            except Exception as exc:
                self._logger.debug("任务栏进度失败：%s", exc)

    @Slot()
    def cancel(self):
        self._stop_work.set()

        if self._install_process is not None:
            self._install_queue.clear()
            self._install_process.terminate()
            return

        runner = self._runner
        if runner is None or self._state == "reporting":
            return

        self._set_state("cancelling")
        self._log("用户取消操作", "warning")

        pending = self._pending_dialog
        self._pending_dialog = None
        self.dismissRunDialogs.emit()

        if pending and self._channel is not None:
            try:
                self._channel.reply(
                    pending["raw_token"], {"__cancelled__": True},
                )
            except Exception as exc:
                self._log(f"取消对话框失败：{exc}", "warning")

        try:
            runner.cancel()
        except Exception as exc:
            self._log(f"请求取消失败：{exc}", "error")

    # ---------- ReplyChannel ----------

    @Slot()
    def enableUiDialogs(self):
        self._ui_dialogs = True

    # ---------- B8-03/04 运行对话框（RunDialogRouter 回调） ----------

    def _dialog_tools(self):
        from pro_max.model.dialog_sessions import DialogTools
        from core.timegrid import _normalize_time_column_name, _parse_min, INVALID_MINUTES

        import pandas as _pd
        from plotting.naming import generate_filename, _sanitize_name
        from pro_max.analysis import data_ingest as _di
        from pro_max.analysis import ingest_helpers as _ux

        return DialogTools(
            generate_filename=generate_filename,
            sanitize_name=_sanitize_name,
            get_columns_fast=_di.get_columns_fast,
            get_pd=lambda: _pd,
            detect_enc=_di._detect_enc,
            smart_classify_columns=_di._smart_classify_columns,
            detect_wide_matrix=_di._detect_wide_matrix,
            normalize_time_column_name=_normalize_time_column_name,
            parse_min=_parse_min,
            invalid_minutes=int(INVALID_MINUTES),
            looks_like_date=_ux._looks_like_date,
        )

    def _decode_run_dialog(self, kind, payload):
        raw = dict(payload or {})
        if kind == "mapping":
            sheets = list(raw.get("sheets") or [])
            return {
                "fp": raw.get("file_path") or raw.get("fp") or "",
                "sheet": raw.get("sheet") or (sheets[0] if sheets else ""),
                "cfg": raw.get("cfg") or self._mapping_memory,
                "hrow": int(raw.get("header_row", raw.get("hrow", 0)) or 0),
                "multi_sheet": len(sheets) > 1,
                "enc": raw.get("enc"),
                "delimiter": raw.get("delimiter", ","),
                "batch_multi_file": bool(raw.get("batch_multi_file", len(self.files) > 1)),
                "initial_format_type": raw.get("initial_format_type"),
                # F-MAP-01：_handle_dialog 写的是 payload["saved_mapping"]（文件记忆），原来只读 initial_mapping → 永远 None。
                "initial_mapping": raw.get("initial_mapping") or raw.get("saved_mapping"),
            }
        if kind == "export_confirm":
            return {
                "all_summaries": raw.get("summaries") or raw.get("all_summaries") or [],
                "selected_indices": list(raw.get("selected_indices") or []),
                "filename_tpl": raw.get("filename_template", "") or raw.get("filename_tpl", ""),
                "title_tpl": raw.get("title_template", "") or raw.get("title_tpl", ""),
                "output_dir": raw.get("output_dir") or self._output_dir,
                "classify": bool(raw.get("classify", raw.get("classify_by_asset", False))),
                "per_group_multiplier": raw.get("per_group_multiplier"),
                "per_group_billing": raw.get("per_group_billing"),
                "billing_dict": raw.get("billing_dict"),
                "global_multiplier": float(raw.get("global_multiplier", 1.0) or 1.0),
                "config_manager": raw.get("config_manager"),
                "highlight_flags": raw.get("highlight_flags"),
                # 快速模式（跳过预览）下确认页不显示「返回预览窗口」（walkthrough #33）
                "quick_mode": bool(self.quickMode),
            }
        raise ValueError(f"不支持的运行对话框: {kind}")

    def _with_conventions(self, mapping):
        """K5 口径共存：把非 auto 的 midnight_24_belongs_to 补进 mapping（GPT P0-3 设计）。"""
        conv = getattr(self, "_conventions", None)
        if conv is None or not isinstance(mapping, dict):
            return mapping
        from core.conventions import apply_conventions_to_mapping

        return apply_conventions_to_mapping(mapping, conv)

    def _dialog_answer(self, kind, result, back):
        pending = self._pending_dialog
        if not pending or self._channel is None:
            return
        raw_token = pending.get("raw_token")
        self._pending_dialog = None
        try:
            if kind == "mapping":
                if result == "skip":
                    self._channel.reply(raw_token, {"skip": True})
                    return
                m = dict(result or {})
                apply_sheets = bool(m.pop("__apply_to_all_sheets", False))
                apply_files = bool(m.pop("__apply_to_all_files", False))
                m.pop("__base_mapping", None)
                sheets = list((pending.get("payload") or {}).get("sheets") or [])
                fp = (pending.get("payload") or {}).get("file_path")
                if fp:
                    self._mappings[fp] = dict(m)
                self._channel.reply(raw_token, {
                    "mapping": self._with_conventions(m),
                    "sheet": sheets[0] if sheets else "",
                    "apply_all_sheets": apply_sheets,
                    "apply_all_files": apply_files,
                })
                return
            if kind == "export_confirm":
                r = dict(result or {})
                if back:
                    r["__return_to_preview__"] = True
                self._channel.reply(raw_token, r)
                return
        except Exception as exc:
            self._log(f"对话框答复失败：{exc}", "error")

    def _dialog_cancel(self, kind):
        pending = self._pending_dialog
        if not pending:
            return
        self._pending_dialog = None
        if self._channel is not None:
            self._channel.reply(pending.get("raw_token"), {"__cancelled__": True})

    def _handle_dialog(self, token, kind, payload):
        if self._channel is None:
            return

        request_key = (int(token), str(kind))
        if request_key in self._seen_requests:
            return
        self._seen_requests.add(request_key)

        payload = dict(payload or {})
        kind = str(kind)

        if self._state == "cancelling" or self._closing:
            self._channel.reply(int(token), {"__cancelled__": True})
            return

        if kind == KIND_MAPPING:
            fp = payload.get("file_path") or payload.get("path")
            if not fp and payload.get("file_name"):
                matches = [
                    p for p in self.files
                    if os.path.basename(p) == payload["file_name"]
                ]
                if len(matches) == 1:
                    fp = matches[0]

            if fp:
                payload["file_path"] = fp
                if fp in self._mappings:
                    payload["saved_mapping"] = self._mappings[fp]

        if kind == KIND_PREVIEW:
            summaries = payload.get("summaries") or []
            defaults_map = self._preview_defaults(
                len(summaries),
                payload.get("output_dir") or self._output_dir,
            )
            payload["defaults"] = defaults_map

            if self.quickMode or not self._ui_dialogs:
                self._last_preview = defaults_map
                self._channel.reply(int(token), defaults_map)
                self._log("快速模式：跳过预览，使用保存的默认参数")
                return

        if kind == KIND_EXPORT_CONFIRM and not self._ui_dialogs:
            self._channel.reply(int(token), {
                "indices": list(payload.get("selected_indices") or []),
                "multipliers": {},
                "billings": {},
                "highlight_flags": dict(
                    payload.get("highlight_flags") or {}
                ),
            })
            return

        valid = (KIND_MAPPING, KIND_PREVIEW, KIND_EXPORT_CONFIRM)

        if not self._ui_dialogs or kind not in valid:
            self._channel.reply(int(token), {})
            return

        if self._pending_dialog is not None:
            self._log("收到并发对话框请求，已取消当前任务", "error")
            self._channel.reply(int(token), {"__cancelled__": True})
            self.cancel()
            return

        self._next_dialog_token += 1
        ui_token = self._next_dialog_token

        self._pending_dialog = {
            "ui_token": ui_token,
            "raw_token": int(token),
            "kind": kind,
            "payload": payload,
        }

        if kind in ("mapping", "export_confirm"):
            # B8-03/04：全量对话框走 RunDialogRouter（QML 的 MappingDialog / ExportConfirmDialog）
            try:
                self._dialog_router.dispatch(kind, payload)
            except Exception as exc:
                self._log(f"对话框初始化失败：{exc}", "error")
                self._pending_dialog = None
                self._channel.reply(int(token), {"__cancelled__": True})
            return

        if kind == KIND_PREVIEW:
            # B8-02：全量预览窗口 —— 会话模型在 PreviewBridge 里建，QML 只拿少量元数据
            try:
                self._preview_ui.begin(ui_token, payload, self._runner)
            except Exception as exc:
                self._log(f"初始化预览窗口失败：{exc}", "error")
                self._channel.reply(int(token), {"__cancelled__": True})
                self._pending_dialog = None
                self.cancel()
                return

            self.dialogRequested.emit(ui_token, kind, {
                "count": len(payload.get("summaries") or []),
                "output_dir": payload.get("output_dir") or self._output_dir,
            })
            return

        self.dialogRequested.emit(
            ui_token, kind, self._qml_value(payload),
        )

    @staticmethod
    def _qml_value(value):
        if isinstance(value, dict):
            return {
                str(k): AppBridge._qml_value(v)
                for k, v in value.items()
            }
        if isinstance(value, (list, tuple)):
            return [AppBridge._qml_value(v) for v in value]
        if isinstance(value, Path):
            return str(value)
        return value

    def _preview_defaults(self, count, output_dir):
        periods = {}
        province = self._cfg.get("last_province_name")

        fn = self._services.get("price_periods")
        if fn and province and province != "无":
            try:
                periods = fn(province)
            except Exception as exc:
                self._log(f"读取电价时段失败：{exc}", "warning")

        return default_preview_settings(
            count, output_dir, self._cfg, periods,
        )

    @Slot(int, "QVariantMap")
    def answer(self, token, data):
        pending = self._pending_dialog
        if (
            not pending
            or pending["ui_token"] != token
            or self._channel is None
        ):
            return

        payload = pending["payload"]
        kind = pending["kind"]
        reply = dict(data or {})

        try:
            if kind == KIND_MAPPING:
                fp = payload.get("file_path")
                mapping = reply.get("mapping")

                if isinstance(mapping, dict):
                    mapping = self._with_conventions(mapping)
                    reply["mapping"] = mapping

                if fp and reply.get("skip"):
                    self._file_status(fp, "warning")
                elif fp and mapping:
                    self._file_status(fp, "success")
                    self._mappings[fp] = mapping

                    setter = self._services.get("memory_set")
                    if setter:
                        try:
                            setter(fp, mapping, None)
                        except Exception as exc:
                            self._log(
                                f"保存文件记忆失败：{exc}", "warning",
                            )

            elif kind == KIND_PREVIEW:
                settings = dict(payload.get("defaults") or {})
                settings.update(reply)

                indices = [
                    int(i) for i in settings.get("selected_indices", [])
                ]
                total = len(payload.get("summaries") or [])

                if not indices or any(i < 0 or i >= total for i in indices):
                    raise ValueError("请选择至少一个有效分组")

                settings["selected_indices"] = list(dict.fromkeys(indices))
                settings["global_multiplier"] = positive_float(
                    settings.get("global_multiplier")
                )

                for key in (
                    "per_group_multiplier", "per_group_billing",
                    "billing_dict", "highlight_flags",
                ):
                    settings[key] = {
                        int(k): v
                        for k, v in (settings.get(key) or {}).items()
                        if str(k).isdigit()
                    }

                self._last_preview = settings
                self._cfg["last_multiplier"] = settings["global_multiplier"]
                self._cfg["chart_dark_theme"] = bool(
                    settings.get("dark_theme", False)
                )

                for key in (
                    "show_daily", "show_avg", "show_max_demand",
                    "highlight_mode", "show_weekend_bg",
                    "legend_position", "mark_anomalies",
                    "classify_by_asset",
                ):
                    if key in settings:
                        self._cfg[key] = settings[key]

                flags = settings.get("highlight_flags")
                if flags:
                    self._cfg["highlight_enabled_default"] = any(
                        flags.values()
                    )

                self._output_dir = (
                    settings.get("output_dir") or self._output_dir
                )
                self._cfg["last_output_dir"] = self._output_dir
                self._save()
                self.settingsChanged.emit()
                reply = settings

            elif kind == KIND_EXPORT_CONFIRM:
                allowed = set(payload.get("selected_indices") or [])
                indices = list(dict.fromkeys(
                    int(i) for i in reply.get("indices", [])
                ))

                if not indices or not set(indices).issubset(allowed):
                    raise ValueError("导出清单不能为空或包含无效分组")

                reply["indices"] = indices

                for key in ("multipliers", "billings", "highlight_flags"):
                    reply[key] = {
                        int(k): v
                        for k, v in (reply.get(key) or {}).items()
                        if str(k).isdigit()
                    }

            self._pending_dialog = None
            self._channel.reply(pending["raw_token"], reply)

        except Exception as exc:
            self._log(f"对话框答复失败：{exc}", "error")
            self._pending_dialog = pending
            self.message.emit("参数错误", str(exc))
            self.dialogRequested.emit(
                token, kind, self._qml_value(payload),
            )

    @Slot(int)
    def cancelDialog(self, token):
        pending = self._pending_dialog
        if pending and pending["ui_token"] == token:
            self.cancel()

    # ---------- 预览图 ----------

    @Slot(str)
    def _on_preview_ready(self, url):
        pending = self._pending_dialog
        if pending and pending["kind"] == KIND_PREVIEW:
            self.previewReady.emit(url)

    @Slot(int, "QVariantMap")
    def requestPreview(self, index, opts):
        runner = self._runner
        if runner is None:
            return

        summaries = getattr(runner, "summaries", None)
        provider = getattr(runner, "data_provider", None)

        if summaries is None or provider is None:
            return
        if not 0 <= index < len(summaries):
            return

        summary = summaries[index]
        options = dict(opts or {})

        fingerprint = "|".join(str(v) for v in (
            self._generation, index,
            options.get("multiplier"),
            options.get("show_daily"),
            options.get("show_avg"),
            options.get("show_max_demand"),
            options.get("highlight_mode"),
            options.get("dark_theme"),
        ))

        def render():
            from core.models import PlotOptions
            from pro_max.imaging.render import render_preview_png

            po = PlotOptions(
                show_daily=bool(options.get("show_daily", True)),
                show_avg=bool(options.get("show_avg", True)),
                show_max_demand=bool(options.get("show_max_demand", False)),
                highlight_mode=str(options.get("highlight_mode", "none")),
                dark_theme=bool(options.get("dark_theme", False)),
            )

            return render_preview_png(
                summary,
                provider,
                po,
                multiplier=positive_float(options.get("multiplier")),
                title_tpl="{table_no}_{year_month}_负荷曲线",
            )

        self._preview_sched.request(fingerprint, render)

    # ---------- 终态与报告 ----------

    @Slot()
    def _try_finish(self):
        runner = self._runner

        if runner is None:
            self._finish_timer.stop()
            return

        if isinstance(runner, QThread) and runner.isRunning():
            return

        if not self._terminal:
            return

        if (
            self._terminal == "done"
            and self._run_result is None
            and not isinstance(runner, QThread)
        ):
            # 非 QThread Runner 必须通过 finishedRun 通知结果。
            return

        self._finish_timer.stop()
        self.dismissRunDialogs.emit()
        self._pending_dialog = None

        if self._terminal == "cancelled" or (
            self._state == "cancelling" and self._run_result is None
        ):
            self._log("处理已取消", "warning")
            self._terminal = "cancelled"
            self._release_runner()
            return

        if self._terminal == "failed" or self._run_result is None:
            message = self._run_error or "处理线程退出，但未返回有效结果"
            self._log(f"处理失败：{message}", "error")
            self._terminal = "failed"
            if not self._closing:
                self.message.emit("处理失败", message)
            self._release_runner()
            return

        result = dict(self._run_result)
        result["output_dir"] = (
            result.get("output_dir") or self._output_dir
        )
        result.setdefault("paths", [])
        result.setdefault("failed", [])
        self._output_dir = result["output_dir"]

        context = {
            "summaries": list(getattr(runner, "summaries", None) or []),
            "provider": getattr(runner, "data_provider", None),
            "preview_settings": dict(self._last_preview),
            "mappings": dict(self._mappings),
            "scan_errors": list(
                result.get("scan_errors")
                or getattr(runner, "scan_errors", None)
                or []
            ),
        }

        self._last_context = context
        self._last_result = result
        self._set_state("reporting")

        cfg = dict(self._cfg)
        cfg["preview_settings"] = dict(self._last_preview)
        files = list(self.files)

        self._submit(
            "生成报告",
            lambda: write_generation_reports(
                result,
                cfg,
                files,
                summaries=context["summaries"],
                provider=context["provider"],
                version=self._version,
            ),
            self._finish_reports,
        )

    def _finish_reports(self, reports):
        result = self._last_result
        paths = result.get("paths") or []
        failed = result.get("failed") or []

        for msg in reports.get("errors", []):
            self._log(msg, "warning")

        if paths:
            self._log(f"成功生成 {len(paths)} 张图表", "success")
        elif not failed:
            self._log(
                "未生成图表：请检查文件内容、列映射和有效分组。",
                "warning",
            )

        if failed:
            self._log(f"失败 {len(failed)} 项", "error")

        self._progress = self._progress_max
        self.progressChanged.emit()

        summary = {
            "count": len(paths),
            "failed": [str(f) for f in failed],
            "output_dir": self._output_dir,
            "report": reports.get("report", ""),
            "excel": reports.get("excel", ""),
            "meta": reports.get("meta", ""),
            "canRetry": bool(
                self._last_context.get("scan_errors")
                and self.capabilities["retry"]
            ),
            "canPreview": bool(
                self._last_context.get("summaries")
                and self._last_context.get("provider") is not None
                and self.capabilities["reopen_preview"]
            ),
        }

        self.finished.emit(result)
        self._release_runner()

        if self._closing:
            return

        self._set_status(
            f"生成完成：成功 {len(paths)} 张，失败 {len(failed)} 项"
        )

        if self._cfg["auto_open_dir"] and paths:
            self.openOutput()

        self.completed.emit(summary)

    def _release_runner(self):
        runner = self._runner
        self._runner = None
        self._channel = None
        self._pending_dialog = None
        self._generation += 1
        self._finish_timer.stop()

        state = self._terminal or "idle"
        self._terminal = None
        self._set_busy(False)
        self._set_state(state)
        self._taskbar()

        if isinstance(runner, QObject):
            runner.deleteLater()

        self._try_close()

    # ---------- 配置、项目 ----------

    @Slot(str)
    def exportConfig(self, path):
        try:
            exporter = self._services.get("export_config")
            if exporter:
                exporter(path)
            else:
                write_json(path, {
                    "format": "loomgrid-pro-max-settings",
                    "version": 1,
                    "app_settings": self._cfg,
                })
            self.toast.emit("配置已导出", "success")
        except Exception as exc:
            self.message.emit("导出配置失败", str(exc))

    @Slot(str)
    def importConfig(self, path):
        if self.locked:
            return

        try:
            importer = self._services.get("read_config")
            if importer:
                raw = importer(path)
            else:
                doc = read_json(path)
                if (
                    doc.get("format") != "loomgrid-pro-max-settings"
                    or doc.get("version") != 1
                ):
                    raise ValueError(
                        "不是本版工作台配置。Ultra 配置需接入迁移服务。"
                    )
                raw = doc["app_settings"]

            cfg = validated_settings(raw)
        except Exception as exc:
            self.message.emit("导入配置失败", str(exc))
            return

        def apply(yes):
            if not yes or self.locked:
                return

            self._cfg = cfg
            self._output_dir = (
                cfg["last_output_dir"] or self._output_dir
            )
            self.setTheme("deep" if cfg["dark_theme"] else "light")
            self._open_session_log()
            self._save()
            self.settingsChanged.emit()
            self.toast.emit("配置已导入", "success")

        self._ask("确认导入", "导入将覆盖当前配置，继续？", apply)

    @Slot(str, result=bool)
    def saveProject(self, path):
        try:
            doc = project_document(
                self.files,
                self._output_dir,
                self._cfg,
                self._mappings,
            )

            saver = self._services.get("save_project")
            if saver:
                saver(path, doc)
            else:
                write_json(path, doc)

            self.toast.emit("项目已保存", "success")
            return True
        except Exception as exc:
            self.message.emit("保存项目失败", str(exc))
            return False

    @Slot(str, result=bool)
    def loadProject(self, path):
        if self.locked:
            return False

        try:
            loader = self._services.get("load_project")
            doc = loader(path) if loader else read_json(path)
            doc = validate_project(doc)

            config = dict(self._cfg)
            config.update(doc.get("settings", {}))
            config = validated_settings(config)

        except Exception as exc:
            self.message.emit("加载项目失败", str(exc))
            return False

        def apply(yes):
            if not yes or self.locked:
                return

            self._rows.clear()
            self._allowed_huge.clear()
            self._memory.clear()
            self._mappings = dict(doc.get("mappings", {}))
            self._cfg = config
            self._output_dir = doc.get("output_dir") or self._output_dir
            self._cfg["last_output_dir"] = self._output_dir

            self.setTheme(
                "deep" if self._cfg["dark_theme"] else "light"
            )
            self.filesChanged.emit()
            self.settingsChanged.emit()
            self._save()

            valid = restorable_files(doc)
            missing = len(doc["files"]) - len(valid)
            if missing:
                self._log(
                    f"项目中有 {missing} 个文件不存在或无效", "warning",
                )

            self.addFiles(valid)

        if self._rows:
            self._ask("加载项目", "加载项目将替换当前文件列表，继续？", apply)
        else:
            apply(True)
        return True

    # ---------- 健康、分析、模拟、批处理 ----------

    @Slot()
    def scanHealth(self):
        if self.locked:
            return

        scorer = self._services.get("health")
        if not scorer:
            self.message.emit(
                "健康评分", "尚未接入 Pro Max 健康评分服务。",
            )
            return

        files = list(self.files)
        if not files:
            self.message.emit("健康评分", "请先添加文件。")
            return

        self._stop_work.clear()
        self._set_status(f"正在扫描数据健康评分，共 {len(files)} 个文件")

        def calculate():
            result = {}
            for fp in files:
                if self._stop_work.is_set():
                    break
                try:
                    result[fp] = scorer(fp)
                except Exception as exc:
                    result[fp] = {"error": str(exc)}
            return result

        def ready(result):
            for row in self._rows:
                info = result.get(row["path"])
                if not info:
                    continue

                if "error" in info:
                    row["health"] = "失败"
                    row["healthDetail"] = info["error"]
                    row["status"] = "error"
                else:
                    row["health"] = (
                        f"{info.get('grade', '')} "
                        f"{info.get('score', '')}"
                    ).strip()
                    row["healthDetail"] = str(info.get("detail", ""))

            self.filesChanged.emit()
            self._set_status("健康评分完成")
            self.toast.emit("数据健康评分完成", "success")

        self._submit("健康评分", calculate, ready)

    @Slot(str, "QVariantMap")
    def invokeTool(self, name, options):
        if self.locked:
            return

        allowed = {
            "simulation", "batch", "diagnosis", "economics",
            "optimization", "retry", "reopen_preview",
        }

        if name not in allowed:
            return

        options = dict(options or {})
        fn = self._services.get(name)

        if not fn:
            if name in _TOOL_FALLBACK_ROUTES and not getattr(
                self._preview_ui, "active", False
            ):
                self.message.emit(
                    "分析",
                    "请先开始处理并进入预览，再打开专业分析。",
                )
                return
            # G-12：先试改跳转（打开专业分析窗口）；不行再落回「未连接」提示。
            if _tool_fallback_route(name, getattr(self, "_preview_ui", None)):
                return
            self.toolRequested.emit(name, options)
            self.message.emit(
                "功能尚未连接",
                f"主窗已提供 {name} 调用入口，"
                "请接入对应的 Pro Max 服务。",
            )
            return

        context = {
            "files": list(self.files),
            "output_dir": self._output_dir,
            "settings": dict(self._cfg),
            "result": dict(self._last_result),
            **self._last_context,
        }

        if name in ("diagnosis", "economics", "optimization"):
            if not context.get("summaries"):
                self.message.emit("分析", "请先完成数据扫描与处理。")
                return

        if name == "retry":
            if options.get("encoding") not in ENCODINGS:
                self.message.emit("重试", "不支持的编码。")
                return
            header_row = int(options.get("header_row", 0))
            if not 0 <= header_row < 20:
                self.message.emit("重试", "标题行必须在 1~20 之间。")
                return

        try:
            if name in ("batch", "retry"):
                self._stop_work.clear()
                self._submit(
                    name,
                    lambda: fn(context, options, self._stop_work),
                    lambda value: self._tool_done(name, value),
                )
            else:
                # 模拟窗口、analysis 窗口等 GUI 服务必须在 GUI 线程调用。
                value = fn(context, options)
                self._tool_done(name, value)
        except Exception as exc:
            self._log(f"{name} 调用失败：{exc}", "error")
            self.message.emit("工具执行失败", str(exc))

    def _tool_done(self, name, value):
        if value is None:
            return

        if name == "simulation":
            paths = [value] if isinstance(value, str) else list(value)
            self.addFiles(paths)
        elif name == "batch":
            self.message.emit(
                "批量处理",
                f"成功：{len(value.get('success', []))} 个项目\n"
                f"失败：{value.get('failed', [])}",
            )
        elif name == "retry":
            if isinstance(value, dict):
                self._last_context.update(value)
                self.message.emit(
                    "重试完成",
                    f"新增 {value.get('added', 0)} 个分组，"
                    f"仍有 {len(value.get('scan_errors', []))} 项失败。",
                )

    # ---------- 可选依赖 ----------

    @staticmethod
    def _check_dependencies():
        return [
            dist for module, dist in OPTIONAL_PACKAGES.items()
            if importlib.util.find_spec(module) is None
        ]

    @Slot(result="QVariantList")
    def dependencyStatus(self):
        return [
            {
                "name": name,
                "installed": importlib.util.find_spec(name) is not None,
            }
            for name in OPTIONAL_PACKAGES
        ]

    @Slot()
    def installDependencies(self):
        if self.locked:
            return

        self._missing = self._check_dependencies()
        self.toolsChanged.emit()

        if not self._missing:
            self.message.emit("依赖检查", "所有可选依赖均已安装。")
            return

        if getattr(sys, "frozen", False):
            self.message.emit(
                "安装依赖",
                "当前为打包运行环境，请使用安装程序维护可选依赖。",
            )
            return

        packages = list(self._missing)

        def install(yes):
            if yes:
                self._install_queue = deque(packages)
                self._install_next()

        self._ask(
            "安装依赖",
            "将通过当前 Python 环境的 pip 安装以下可选依赖：\n\n"
            + "\n".join(packages)
            + "\n\n需要网络连接，是否继续？",
            install,
        )

    def _install_next(self):
        if self._closing or not self._install_queue:
            self._missing = self._check_dependencies()
            self.toolsChanged.emit()
            self.busyChanged.emit()
            self._set_status("依赖检查完成")
            self._try_close()
            return

        package = self._install_queue.popleft()

        if package not in OPTIONAL_PACKAGES.values():
            self._install_next()
            return

        proc = QProcess(self)
        self._install_process = proc
        self._install_tail = ""
        self.busyChanged.emit()
        self._set_status(f"正在安装 {package}…")
        self._log(f"正在安装 {package}")

        proc.setProcessChannelMode(
            QProcess.ProcessChannelMode.MergedChannels
        )

        def read():
            text = bytes(proc.readAllStandardOutput()).decode(
                "utf-8", errors="replace",
            )
            self._install_tail = (self._install_tail + text)[-3000:]

        def finish(code):
            if self._install_process is not proc:
                return

            read()
            self._install_process = None
            proc.deleteLater()

            if code == 0:
                self._log(f"{package} 安装成功", "success")
            else:
                self._log(
                    f"{package} 安装失败：{self._install_tail[-1000:]}",
                    "error",
                )

            self._install_next()

        proc.readyReadStandardOutput.connect(read)
        proc.finished.connect(lambda code, status: finish(code))
        proc.errorOccurred.connect(
            lambda error: (
                finish(-1)
                if error == QProcess.ProcessError.FailedToStart
                else None
            )
        )

        args = ["-m", "pip", "install"]
        if sys.prefix == sys.base_prefix:
            args.append("--user")
        args.append(package)

        proc.start(sys.executable, args)

    # ---------- 欢迎、会话、几何 ----------

    @Slot()
    def startup(self):
        self.enableUiDialogs()
        self._log("程序启动，等待操作…")
        self._notify_cjk_font_once()

        if self._config_warning:
            self._log(self._config_warning, "warning")
            self.message.emit("配置恢复", self._config_warning)

        if self._cfg["show_welcome"]:
            self.welcomeRequested.emit()
        else:
            self.afterWelcome()

    def _notify_cjk_font_once(self) -> None:
        """启动时若缺中文字体，发一次 warning toast（每个 bridge 实例只提示一次）。"""
        if self._cjk_font_noticed:
            return

        self._cjk_font_noticed = True

        try:
            from pro_max.app_services import cjk_font_missing

            missing = bool(cjk_font_missing())
        except Exception:
            missing = False

        if not missing:
            return

        self._log("警告：未找到中文字体，图表中文可能显示为方块。", "warning")
        self.toast.emit(
            "未找到可用的中文字体，图表中的中文可能显示为方块。"
            "请安装中文字体（如微软雅黑、思源黑体、Noto Sans SC），"
            "或把字体文件放到程序目录的 fonts/ 目录后重启。",
            "warning",
        )

    @Slot(bool)
    def setWelcomeVisible(self, value):
        self._cfg["show_welcome"] = bool(value)
        self._save()
        self.settingsChanged.emit()

    @Slot()
    def afterWelcome(self):
        state = self._cfg.get("last_session") or {}
        files = restorable_files(state)

        if not files:
            saved = state.get("output_dir", "")
            if isinstance(saved, str) and os.path.isdir(saved):
                self._output_dir = saved
                self.settingsChanged.emit()
            return

        names = "\n".join(
            "• " + os.path.basename(p) for p in files[:5]
        )
        if len(files) > 5:
            names += f"\n…共 {len(files)} 个文件"

        def restore(yes):
            if not yes:
                self._cfg["last_session"] = {}
                self._save()
                return

            saved = state.get("output_dir", "")
            if isinstance(saved, str) and os.path.isdir(saved):
                self._output_dir = saved
                self._cfg["last_output_dir"] = saved

            self._cfg["quick_mode"] = bool(
                state.get("quick_mode", self.quickMode)
            )

            self.settingsChanged.emit()
            self.addFiles(files)

        self._ask(
            "恢复工作台",
            f"上次会话：{state.get('saved_at', '未知时间')}\n\n"
            f"{names}\n\n是否恢复？",
            restore,
            True,
        )

    @Slot(result="QVariantMap")
    def windowGeometry(self):
        screens = QGuiApplication.screens()
        if not screens:
            return {
                "x": 0, "y": 0, "width": 950, "height": 700,
                "maximized": False, "split": 0.5,
            }

        screen = QGuiApplication.primaryScreen() or screens[0]
        area = screen.availableGeometry()
        saved = self._cfg.get("window_geometry") or {}

        try:
            x = int(saved.get("x", area.x()))
            y = int(saved.get("y", area.y()))

            for candidate in screens:
                rect = candidate.availableGeometry()
                if rect.contains(x, y):
                    area = rect
                    break

            w = max(900, int(saved.get("width", area.width() * 0.7)))
            h = max(650, int(saved.get("height", area.height() * 0.75)))

            w = min(w, max(900, area.width()))
            h = min(h, max(650, area.height()))

            if not saved:
                x = area.x() + (area.width() - w) // 2
                y = area.y() + (area.height() - h) // 2

            x = max(area.left(), min(x, area.right() - w + 1))
            y = max(area.top(), min(y, area.bottom() - h + 1))

            return {
                "x": x,
                "y": y,
                "width": w,
                "height": h,
                "maximized": bool(saved.get("maximized", False)),
                "split": max(
                    0.25, min(0.75, float(saved.get("split", 0.5)))
                ),
            }
        except (ValueError, TypeError, OverflowError):
            return {
                "x": area.x(), "y": area.y(),
                "width": 950, "height": 700,
                "maximized": False, "split": 0.5,
            }

    @Slot("QVariantMap")
    def requestClose(self, geometry):
        if self._closing or self._closed:
            return

        self._close_geometry = dict(geometry)

        if self.locked:
            self._ask(
                "确认退出",
                "正在执行任务，退出将取消未完成的操作。\n确定退出吗？",
                lambda yes: self._begin_close() if yes else None,
            )
        elif self._rows:
            self._ask(
                "确认退出",
                f"文件列表中有 {len(self._rows)} 个文件。\n"
                "将保存工作台状态，是否退出？",
                lambda yes: self._begin_close() if yes else None,
            )
        else:
            self._begin_close()

    def _begin_close(self):
        if self._closing:
            return

        self._closing = True
        self.busyChanged.emit()
        self._cfg["window_geometry"] = dict(self._close_geometry)
        self._cfg["last_session"] = session_state(
            self.files, self._output_dir, self._cfg,
        )
        self._save()

        self._stop_work.set()
        self._install_queue.clear()

        if self._runner is not None or self._install_process is not None:
            self.cancel()

        self._try_close()

    def _try_close(self):
        if not self._closing or self._closed:
            return

        if self._runner is not None or self._work:
            return
        if self._install_process is not None:
            return

        self._closed = True
        self._log_timer.stop()
        self._finish_timer.stop()

        shutdown = getattr(self._preview_sched, "shutdown", None)
        if callable(shutdown):
            try:
                shutdown()
            except Exception as exc:
                self._logger.warning("预览调度器关闭失败：%s", exc)

        self._pool.shutdown(wait=False, cancel_futures=True)

        try:
            self._preview_ui.shutdown()
        except Exception as exc:
            self._logger.warning("预览界面关闭失败：%s", exc)

        if self._log_handler:
            self._logger.removeHandler(self._log_handler)
            self._log_handler.close()
            self._log_handler = None

        self.closeReady.emit()
