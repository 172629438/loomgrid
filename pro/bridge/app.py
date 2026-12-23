# -*- coding: utf-8 -*-
"""AppBridge —— 主窗桥（ADR-0001 §D3：pro/bridge/app.py）。

QML 只跟它打交道：文件列表、开始/取消、进度、状态、日志；
策略编辑是子桥 app.strategy（pro/bridge/strategy.py）。
"""

from __future__ import annotations

import os

from PySide6.QtCore import QObject, Property, Signal, Slot, QUrl

from lgui.requests import ReplyChannel
from lgui.theme import theme_map
from pro.bridge.strategy import StrategyBridge
from pro.contracts import (
    RunSpec,
    KIND_MAPPING,
    KIND_PREVIEW,
    KIND_EXPORT_CONFIRM,
)


class AppBridge(QObject):
    stateChanged = Signal()
    filesChanged = Signal()
    themeChanged = Signal()
    busyChanged = Signal()
    progressChanged = Signal()
    logLine = Signal(str)
    finished = Signal(object)
    dialogRequested = Signal(int, str, "QVariantMap")
    previewReady = Signal(str)

    def __init__(
        self,
        parent=None,
        *,
        strategy_cfg=None,
        strategy_rules=None,
    ):
        super().__init__(parent)

        self._state = "idle"
        self._files = []
        self._theme_name = "deep"
        self._busy = False
        self._progress = 0
        self._progress_max = 0
        self._status = "就绪"

        self._engine = None
        self._runner = None
        self._ui_dialogs = False

        self._channel = ReplyChannel()
        self._channel.set_emit(self._emit_dialog_request)

        self._strategy = StrategyBridge(
            parent=self,
            cfg=strategy_cfg,
            rules=strategy_rules,
        )

        from pro.imaging.provider import PreviewImageProvider
        from pro.imaging.scheduler import PreviewScheduler

        self._preview_provider = PreviewImageProvider()

        self._preview_sched = PreviewScheduler(
            self._preview_provider,
            parent=self,
        )

        self._preview_sched.ready.connect(self.previewReady.emit)

    # ---- 属性 ----

    @Property(QObject, constant=True)
    def strategy(self):
        return self._strategy

    @Property(str, notify=stateChanged)
    def state(self):
        return self._state

    @Property("QVariantList", notify=filesChanged)
    def files(self):
        return list(self._files)

    @Property(str, notify=themeChanged)
    def themeName(self):
        return self._theme_name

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

    # ---- 主题 ----

    def attach_engine(self, engine):
        self._engine = engine

    @Slot(str)
    def setTheme(self, name):
        if name not in ("deep", "light"):
            return

        self._theme_name = name

        if self._engine is not None:
            self._engine.rootContext().setContextProperty(
                "theme",
                theme_map(name),
            )

        self.themeChanged.emit()

    @Slot()
    def toggleTheme(self):
        self.setTheme(
            "light" if self._theme_name == "deep" else "deep"
        )

    # ---- 文件 ----

    def _norm(self, p):
        if isinstance(p, QUrl):
            return p.toLocalFile()

        s = str(p)

        if s.startswith("file://"):
            return QUrl(s).toLocalFile()

        return s

    @Slot("QVariantList")
    def addFiles(self, paths):
        changed = False

        for p in paths or []:
            fp = self._norm(p)

            if fp and fp not in self._files:
                self._files.append(fp)
                changed = True

        if changed:
            self.filesChanged.emit()

    @Slot()
    def clearFiles(self):
        if self._files:
            self._files = []
            self.filesChanged.emit()

    # ---- 开始 / 取消 ----

    @Slot(str)
    def startWithOutput(self, output_dir):
        self._start(output_dir)

    @Slot()
    def start(self):
        self._start("")

    def _start(self, output_dir):
        if self._busy:
            return

        if not self._files:
            self.logLine.emit("请先添加文件")
            return

        if not output_dir:
            base = os.path.dirname(self._files[0])
            output_dir = os.path.join(base, "LoomGrid输出")

        spec = RunSpec(
            files=list(self._files),
            output_dir=output_dir,
            use_mapping_dialog=self._ui_dialogs,
        )

        self._channel = ReplyChannel()
        self._channel.set_emit(self._emit_dialog_request)

        # ADR-0001 §D8：保持重量级管线延迟加载。
        from pro.pipeline.runner import Runner

        self._runner = Runner(spec, self._channel, parent=self)

        self._runner.log.connect(self.logLine.emit)
        self._runner.stateChanged.connect(self._on_state)
        self._runner.progressMax.connect(self._on_progress_max)
        self._runner.progress.connect(self._on_progress)
        self._runner.dialogRequested.connect(self._on_dialog_requested)
        self._runner.finishedRun.connect(self._on_finished)
        self._runner.failedRun.connect(self._on_failed)

        self._busy = True
        self.busyChanged.emit()
        self._set_state("starting")
        self._runner.start()

    @Slot()
    def cancel(self):
        if self._runner is not None:
            self._runner.cancel()
            self.logLine.emit("正在取消…")

    # ---- 预览图 ----

    def image_provider(self):
        return self._preview_provider

    @Slot(int, "QVariantMap")
    def requestPreview(self, index, opts):
        """异步：按当前参数渲染第 index 个分组的预览图（结果经 previewReady(url) 回来）。

        会诊 C4：主线程不画图；渲染在 PreviewScheduler（QThreadPool 2 / 指纹 LRU 100 / 代次）里跑。
        """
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
                show_daily=bool(o.get("show_daily", True)),
                show_avg=bool(o.get("show_avg", True)),
                show_max_demand=bool(o.get("show_max_demand", False)),
                highlight_mode=str(o.get("highlight_mode", "none")),
                dark_theme=bool(o.get("dark_theme", False)),
            )

            try:
                mult = float(o.get("multiplier", 1.0) or 1.0)
            except Exception:
                mult = 1.0

            return render_preview_png(
                runner.summaries[index],
                runner.data_provider,
                po,
                multiplier=mult,
                title_tpl="{table_no}_{year_month}_负荷曲线",
            )

        self._preview_sched.request(fp, _render)

    # ---- 请求应答 ----

    @Slot()
    def enableUiDialogs(self):
        """QML 主窗加载完后调它：预览/导出确认改由对话框回答（而不是自动默认值）。"""
        self._ui_dialogs = True

    @Slot(int, "QVariantMap")
    def answer(self, token, data):
        """QML 对话框的「确定」：把设置回充给正在等的 pipeline 线程。"""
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
        """ReplyChannel 的 emit 回调（pipeline 线程内同步调用）。

        QML 对话框就位（enableUiDialogs）且 kind == preview 时：发 Qt 信号（队列）→ QML 弹窗；
        其余情况仍由桥自动按默认值答复。
        """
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
        """v0.1：预览/导出确认自动按默认值答复（QML 对话框接入后由用户作答）。"""
        if kind == KIND_PREVIEW:
            from pro.pipeline import stages

            summaries = (payload or {}).get("summaries") or []

            settings = stages.default_preview_settings(
                summaries,
                (payload or {}).get("output_dir", ""),
            )

            settings["show_daily"] = True
            settings["show_avg"] = True

            self._channel.reply(token, settings)

        elif kind == KIND_EXPORT_CONFIRM:
            idx = (payload or {}).get("selected_indices") or []

            self._channel.reply(token, {
                "indices": list(idx),
                "multipliers": {},
                "billings": {},
                "highlight_flags": dict(
                    (payload or {}).get("highlight_flags") or {}
                ),
            })

        else:
            self._channel.reply(token, {})

    # ---- Runner 信号 ----

    def _on_state(self, s):
        self._set_state(s)

    def _set_state(self, s):
        self._state = s

        self._status = {
            "idle": "就绪",
            "starting": "准备中",
            "mapping": "阶段 1/4 自动映射",
            "scanning": "阶段 2/4 扫描",
            "preloading": "阶段 3/4 预加载",
            "preview": "阶段 4/4 预览",
            "confirm": "导出确认",
            "generating": "生成图表",
            "done": "完成",
            "failed": "失败",
            "cancelled": "已取消",
        }.get(s, s)

        if s in ("done", "failed", "cancelled"):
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
        self.finished.emit(result)

        self.logLine.emit(
            f"完成：生成 {len(result.get('paths') or [])} 张图表"
            f" → {result.get('output_dir')}"
        )

    def _on_failed(self, msg):
        self.logLine.emit(f"失败：{msg}")
