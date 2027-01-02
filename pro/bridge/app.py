# -*- coding: utf-8 -*-

"""AppBridge：LoomGrid Pro 主窗口桥。"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QObject,
    QTimer,
    Property,
    Signal,
    Slot,
)

from lgui.requests import ReplyChannel
from lgui.theme import theme_map, system_theme, normalize_palette

from pro.bridge.strategy import StrategyBridge
from pro.bridge.file_input import FileInputBridge
from pro.bridge.mapping import MappingBridge

from pro.contracts import (
    RunSpec,
    KIND_MAPPING,
    KIND_PREVIEW,
    KIND_EXPORT_CONFIRM,
)


log = logging.getLogger(__name__)


def _load_help_texts():
    path = (
        Path(__file__).resolve().parents[1]
        / "resources"
        / "help_texts.json"
    )

    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, dict):
            return data

    except (OSError, ValueError):
        log.warning(
            "未能读取帮助文案：%s",
            path,
            exc_info=True,
        )

    return {}


class AppBridge(QObject):
    stateChanged = Signal()
    filesChanged = Signal()
    themeChanged = Signal()
    busyChanged = Signal()
    progressChanged = Signal()

    logLine = Signal(str)
    finished = Signal(object)
    dialogRequested = Signal(int, str, "QVariantMap")  # type: ignore[arg-type]
    previewReady = Signal(str)

    def __init__(
        self,
        parent=None,
        *,
        strategy_cfg=None,
        strategy_rules=None,
        mapping_cfg=None,
        sample_dir=None,
    ):
        super().__init__(parent)

        # 退出广播（QEvent::Quit）放行标志：Qt 6.11 的 Quit 逐个 close() 顶层窗口，
        # 任一 onClosing 否决都会让 app.exec() 永不返回（tests/test_quit_not_vetoed.py）。
        # 主窗退场动画只在「用户关窗」时拦；Quit 广播进来先置位 → onClosing 直接放行。
        self._quit_requested = False
        _app = QCoreApplication.instance()
        if _app is not None:
            _app.installEventFilter(self)

        self._cfg = strategy_cfg
        self._state = "idle"
        # 主题偏好存 services.config（system / light / deep）；首次运行默认跟随系统。
        saved_theme = "system"
        if strategy_cfg is not None and callable(
            getattr(strategy_cfg, "app_set", None)
        ):
            saved_theme = strategy_cfg.app_set("ui_theme", "system")
        if saved_theme in ("deep", "light"):
            self._theme_name = saved_theme
        else:
            self._theme_name = system_theme('light')
        # 可选配色套件（obsidian / jade / copper / steel）；非法或旧值回退曜石黄铜。
        saved_palette = "obsidian"
        if strategy_cfg is not None and callable(
            getattr(strategy_cfg, "app_set", None)
        ):
            saved_palette = strategy_cfg.app_set("ui_palette", "obsidian")
        self._palette_name = normalize_palette(saved_palette)
        # 2026-12-27 第 7 轮：紧凑密度由 QML 的 workspaceSettings.density 恢复后
        # 调 setCompact(True) 回推 theme_map(name, compact)（theme.compact 与 A5.1 度量才真的变）
        self._compact = False
        self._busy = False

        self._progress = 0
        self._progress_max = 0
        self._status = "就绪"

        self._engine = None
        self._runner = None
        self._retry_context = None
        self._output_dir = ""
        self._ui_dialogs = False

        self._channel = ReplyChannel()
        self._channel.set_emit(
            self._emit_dialog_request
        )

        self._strategy = StrategyBridge(
            parent=self,
            cfg=strategy_cfg,
            rules=strategy_rules,
        )

        self._input = FileInputBridge(self)

        self._input.changed.connect(
            self.filesChanged.emit
        )

        self._input.message.connect(
            self.logLine.emit
        )

        if mapping_cfg is None and strategy_cfg is not None:
            required = (
                "recommend",
                "last_map",
                "set_last_map",
                "add_map",
            )

            if all(
                callable(getattr(strategy_cfg, name, None))
                for name in required
            ):
                mapping_cfg = strategy_cfg

        self._mapping = MappingBridge(
            self,
            cfg=mapping_cfg,
            sample_dir=sample_dir,
        )

        self._help_texts = _load_help_texts()

        from pro.imaging.provider import PreviewImageProvider
        from pro.imaging.scheduler import PreviewScheduler

        self._preview_provider = PreviewImageProvider()

        self._preview_sched = PreviewScheduler(
            self._preview_provider,
            parent=self,
        )

        self._preview_sched.ready.connect(
            self.previewReady.emit
        )

    # ---------- 退出广播 ----------

    def eventFilter(self, watched, event):
        try:
            if event.type() == QEvent.Type.Quit:
                self._quit_requested = True
        except Exception:
            pass
        return False

    @Property(bool, notify=stateChanged)
    def quitRequested(self):
        """True = 应用正在走 Quit 广播（窗口 onClosing 必须放行，不能再演退场动画）。"""
        return self._quit_requested

    # ---------- 子桥 ----------

    @Property(QObject, constant=True)
    def strategy(self):
        return self._strategy

    @Property(QObject, constant=True)
    def mapping(self):
        return self._mapping

    @Property(QObject, constant=True)
    def input(self):
        return self._input

    @Property("QVariantMap", constant=True)  # type: ignore[arg-type]
    def helpTexts(self):
        return self._help_texts

    # ---------- 主窗属性 ----------

    @Property(str, notify=stateChanged)
    def state(self):
        return self._state

    @Property("QVariantList", notify=filesChanged)  # type: ignore[arg-type]
    def files(self):
        return self._input.paths

    @Property(str, notify=themeChanged)
    def themeName(self):
        return self._theme_name

    @Property(str, notify=themeChanged)
    def paletteName(self):
        return self._palette_name

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(int, notify=progressChanged)
    def progress(self):
        return self._progress

    @Property(int, notify=progressChanged)
    def progressMax(self):
        return self._progress_max

    @Property(str, notify=stateChanged)
    def status(self):
        return self._status

    # ---------- 主题 ----------

    def attach_engine(self, engine):
        self._engine = engine

    @Slot(str)
    def setTheme(self, name):
        self._apply_theme(name, persist=True)

    def _apply_theme(self, name, *, persist):
        if name not in ("deep", "light"):
            return

        self._theme_name = name

        if self._engine is not None:
            self._engine.rootContext().setContextProperty(
                "theme",
                theme_map(name, self._compact, self._palette_name),
            )

        if persist:
            cfg = getattr(self, "_cfg", None)
            setter = getattr(cfg, "set_app", None)
            if callable(setter):
                try:
                    setter("ui_theme", name)
                except Exception as exc:
                    log.debug("写入界面主题失败：%s", exc)

        self.themeChanged.emit()

    @Slot(bool)
    def setCompact(self, compact):
        """紧凑密度开关：重推 theme（theme.compact 与 A5.1 度量随之变化）。"""
        compact = bool(compact)
        if compact == self._compact:
            return

        self._compact = compact

        if self._engine is not None:
            self._engine.rootContext().setContextProperty(
                "theme",
                theme_map(self._theme_name, self._compact, self._palette_name),
            )

        self.themeChanged.emit()

    @Slot(str)
    def setPalette(self, key):
        """切换配色套件并写入配置；只改 ui_palette，不覆盖跟随系统主题偏好。"""
        key = normalize_palette(key)
        if key == self._palette_name:
            return

        self._palette_name = key

        if self._engine is not None:
            self._engine.rootContext().setContextProperty(
                "theme",
                theme_map(self._theme_name, self._compact, self._palette_name),
            )

        cfg = getattr(self, "_cfg", None)
        setter = getattr(cfg, "set_app", None)
        if callable(setter):
            try:
                setter("ui_palette", key)
            except Exception as exc:
                log.debug("写入界面配色失败：%s", exc)

        self.themeChanged.emit()

    @Slot()
    def toggleTheme(self):
        self.setTheme(
            "light"
            if self._theme_name == "deep"
            else "deep"
        )

    @Slot(result=str)
    def followSystemTheme(self):
        """跟随系统深浅色：读 Windows AppsUseLightTheme，取不到回退浅色。"""
        name = system_theme('light')
        self._apply_theme(name, persist=False)
        cfg = getattr(self, "_cfg", None)
        setter = getattr(cfg, "set_app", None)
        if callable(setter):
            try:
                setter("ui_theme", "system")
            except Exception as exc:
                log.debug("写入界面主题(跟随系统)失败：%s", exc)
        return name

    # ---------- 文件 ----------

    @Slot("QVariantList")
    def addFiles(self, paths):
        self._input.addFiles(paths)

    @Slot()
    def clearFiles(self):
        self._input.clearFiles()

    @Slot("QVariantList")
    def removeFiles(self, paths):
        self._input.removeFiles(paths)

    # ---------- 开始 / 取消 ----------

    @Slot(str)
    def startWithOutput(self, output_dir):
        self._start(output_dir)

    @Slot()
    def start(self):
        self._start("")

    def _start(self, output_dir, retry_context=None):
        if self._busy:
            return

        self._retry_context = None

        if self._input.scanning:
            self.logLine.emit(
                "正在扫描文件夹，请等待扫描完成。"
            )
            return

        files = self.files

        if not files:
            self.logLine.emit("请先添加文件")
            return

        if not output_dir:
            base = os.path.dirname(files[0])

            output_dir = os.path.join(
                base,
                "LoomGrid输出",
            )

        # 快速模式：启动批次时冻结本次模式快照（tools.quickMode → 配置）
        cfg = getattr(self, "_cfg", None)
        quick = False
        if cfg is not None:
            try:
                quick = bool(cfg.app_set("quick_mode", False))
            except Exception:
                quick = False

        spec = RunSpec(
            files=list(files),
            output_dir=output_dir,
            use_mapping_dialog=self._ui_dialogs,
            quick_mode=quick,
            retry_context=retry_context,
        )

        # 重试失败项要用（retryFailed → _start(self._output_dir)）：D-1 e2e retryfail 抓出
        # 这个属性从未被赋值（retryFailed 一调就 AttributeError）
        self._output_dir = output_dir

        self._channel = ReplyChannel()

        self._channel.set_emit(
            self._emit_dialog_request
        )

        # ADR-0001 §D8：重量级管线延迟加载。
        from pro.pipeline.runner import Runner

        # 旧 Runner 是 AppBridge 的 QObject 子对象，被覆盖后一直挂着（summaries +
        # DataProvider 缓存逐批累积，verify-11-14-p1 #06）→ 新一轮开始前释放上一轮。
        old_runner = getattr(self, "_runner", None)
        if old_runner is not None:
            still_running = False
            try:
                if old_runner.isRunning():
                    # wait() 返回 False = 超时。还在跑就不能 deleteLater（会销毁运行中的 QThread）
                    # → 挂 finished -> deleteLater 等它自己结束（GPT 复审 2026-12-25）。
                    still_running = not old_runner.wait(2000)
            except Exception:
                still_running = False
            try:
                old_runner.blockSignals(True)
            except Exception:
                pass
            if still_running:
                # blockSignals 会屏蔽 QThread::finished → 旧的 finished→deleteLater 永不触发。
                # 改成轮询 isRunning()，线程结束后再 deleteLater（v0.6.1 修 P-03）。
                def _cleanup_when_done(_r=old_runner):
                    try:
                        if _r.isRunning():
                            QTimer.singleShot(200, _cleanup_when_done)
                        else:
                            _r.deleteLater()
                    except Exception:
                        pass
                QTimer.singleShot(200, _cleanup_when_done)
            else:
                old_runner.deleteLater()
          
        self._runner = Runner(
            spec,
            self._channel,
            config_manager=cfg,
            parent=self,
        )

        self._runner.log.connect(
            self.logLine.emit
        )

        self._runner.stateChanged.connect(
            self._on_state
        )

        self._runner.progressMax.connect(
            self._on_progress_max
        )

        self._runner.progress.connect(
            self._on_progress
        )

        self._runner.dialogRequested.connect(
            self._on_dialog_requested
        )

        self._runner.finishedRun.connect(
            self._on_finished
        )

        self._runner.failedRun.connect(
            self._on_failed
        )

        self._busy = True
        self.busyChanged.emit()

        self._set_state("starting")
        self._runner.start()

    @Slot()
    def cancel(self):
        if self._runner is not None:
            self._runner.cancel()
            self.logLine.emit("正在取消…")

    # ---------- 预览图 ----------

    def image_provider(self):
        return self._preview_provider

    @Slot(int, "QVariantMap")
    def requestPreview(self, index, opts):
        runner = self._runner

        if (
            runner is None
            or not 0 <= index < len(runner.summaries)
        ):
            return

        o = opts or {}

        fp = "|".join(str(x) for x in (
            id(runner),
            index,
            o.get("multiplier"),
            o.get("show_daily"),
            o.get("show_avg"),
            o.get("show_max_demand"),
            o.get("highlight_mode"),
            o.get("dark_theme"),
        ))

        def _render():
            from core.models import PlotOptions
            from pro.imaging.render import render_preview_png

            po = PlotOptions(
                show_daily=bool(
                    o.get("show_daily", True)
                ),
                show_avg=bool(
                    o.get("show_avg", True)
                ),
                show_max_demand=bool(
                    o.get("show_max_demand", False)
                ),
                highlight_mode=str(
                    o.get("highlight_mode", "none")
                ),
                dark_theme=bool(
                    o.get("dark_theme", False)
                ),
            )

            try:
                # 0 是合法倍率：旧写法 `o.get(...) or 1.0` 把数值 0 变成 1.0
                # （字符串 "0" 却是 0.0）；只在 None/空串 时回落 1.0（v0.6.1 P-05）。
                _raw_mult = o.get("multiplier", 1.0)
                if _raw_mult is None or _raw_mult == "":
                    _raw_mult = 1.0
                mult = float(_raw_mult)
            except Exception:
                mult = 1.0

            return render_preview_png(
                runner.summaries[index],
                runner.data_provider,
                po,
                multiplier=mult,
                title_tpl="{table_no}_{year_month}_负荷曲线",
            )

        self._preview_sched.request(
            fp,
            _render,
        )

    # ---------- 请求应答 ----------

    @Slot()
    def enableUiDialogs(self):
        self._ui_dialogs = True

    @Slot(int, "QVariantMap")
    def answer(self, token, data):
        self._channel.reply(
            int(token),
            dict(data) if data is not None else {},
        )

    @Slot(int)
    def cancelDialog(self, token):
        self._channel.reply(
            int(token),
            {"__cancelled__": True},
        )

    def _emit_dialog_request(self, token, kind, payload):
        if self._ui_dialogs and kind in (
            KIND_MAPPING,
            KIND_PREVIEW,
            KIND_EXPORT_CONFIRM,
        ):
            self.dialogRequested.emit(
                int(token),
                str(kind),
                dict(payload or {}),
            )
            return

        self._auto_reply(token, kind, payload)

    def _on_dialog_requested(self, token, kind, payload):
        self._auto_reply(token, kind, payload)

    def _auto_reply(self, token, kind, payload):
        if kind == KIND_PREVIEW:
            from pro.pipeline import stages

            summaries = (
                (payload or {}).get("summaries") or []
            )

            settings = stages.default_preview_settings(
                summaries,
                (payload or {}).get("output_dir", ""),
            )

            settings["show_daily"] = True
            settings["show_avg"] = True

            self._channel.reply(token, settings)

        elif kind == KIND_EXPORT_CONFIRM:
            idx = (
                (payload or {}).get("selected_indices") or []
            )

            self._channel.reply(token, {
                "indices": list(idx),
                "multipliers": {},
                "billings": {},
                "highlight_flags": dict(
                    (payload or {}).get(
                        "highlight_flags"
                    ) or {}
                ),
            })

        else:
            self._channel.reply(token, {})

    # ---------- Runner 信号 ----------

    def _on_state(self, state):
        self._set_state(state)

    def _set_state(self, state):
        self._state = state

        self._status = {
            "idle": "就绪",
            "starting": "准备中",
            "mapping": "阶段 1/4 字段映射",
            "scanning": "阶段 2/4 扫描",
            "preloading": "阶段 3/4 预加载",
            "preview": "阶段 4/4 预览",
            "confirm": "导出确认",
            "generating": "生成图表",
            "done": "完成",
            "failed": "失败",
            "cancelled": "已取消",
        }.get(state, state)

        if state in ("done", "failed", "cancelled"):
            self._mapping.invalidate()

            self._busy = False
            self.busyChanged.emit()

        self.stateChanged.emit()

    def _on_progress_max(self, n):
        self._progress_max = int(n)
        self.progressChanged.emit()

    def _on_progress(self, n):
        self._progress = int(n)
        self.progressChanged.emit()

    def _on_finished(self, result):
        # 重试失败项：缓存本次 runner 的 retry_context（有带 index 的失败项时才有）
        runner = self._runner
        self._retry_context = getattr(runner, "retry_context", None) if runner is not None else None
        self.stateChanged.emit()
        self.finished.emit(result)

        paths = list(result.get('paths') or [])
        failed = list(result.get('failed') or [])

        if paths:
            self.logLine.emit(
                f"完成：生成 {len(paths)} 张图表"
                f" → {result.get('output_dir')}"
            )
        elif failed:
            self.logLine.emit(
                f"失败：{len(failed)} 项图表未生成"
                f" → {result.get('output_dir')}"
            )
        else:
            self.logLine.emit(
                f"未生成任何图表 → {result.get('output_dir')}"
            )

    @Property(bool, notify=stateChanged)
    def canRetryFailed(self):
        return self._retry_context is not None

    @Slot()
    def retryFailed(self):
        """重试失败项：用缓存的 retry_context 起一个新 Runner（直接进生成，不弹映射/预览）。"""
        ctx = self._retry_context
        if ctx is None or self._busy:
            return
        self._retry_context = None
        self._start(self._output_dir, retry_context=ctx)

    def _on_failed(self, msg):
        self.logLine.emit(f"失败：{msg}")
