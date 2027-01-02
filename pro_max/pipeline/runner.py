# -*- coding: utf-8 -*-
"""Pro 的 Runner（QThread）—— 旧 ProcessingThread 的语义等价物（ADR-0001 §D3/D4）。

四阶段：
    1 map     自动映射（v0.1：智能识别；对应 MappingDialog 的推荐管道）
    2 scan    scan_all() → GroupSummary 列表
    3 preload DataProvider（注入扫描缓存，避免重复读）
    4 preview → confirm → generate

和旧实现的差别只在握手：旧的 dialog_event.wait() 换成 ReplyChannel.ask(token)；
永远有一份 reply（正常 / 超时 / 取消）—— 旧 _dialog_handshake 的不变量。
"""
from __future__ import annotations

import os
import threading

from PySide6.QtCore import QThread, Signal

from core.models import PlotOptions
from services.provider import DataProvider
from services.export import generate_report

from pro_max.contracts import KIND_EXPORT_CONFIRM, KIND_MAPPING, KIND_PREVIEW
from pro_max.pipeline import stages, workers
from services.pipeline.cache import ThreadSafeCache
from pro_max.pipeline.ultra_provider import get_parser as _ultra_parser
from services.config import _default_scan_workers



def _config_value(config_manager, key, default):
    """从 AppBridge / dict / Config 读取一个工作台设置。"""
    if config_manager is None:
        return default
    if isinstance(config_manager, dict):
        return config_manager.get(key, default)
    getter = getattr(config_manager, "app_set", None)
    if callable(getter):
        try:
            return getter(key, default)
        except Exception:
            return default
    return getattr(config_manager, key, default)


def _scan_workers(config_manager=None):
    """扫描线程数：优先用户设置（1..32），否则沿用 services.config 默认。"""
    try:
        value = _config_value(
            config_manager, "scan_workers", _default_scan_workers(),
        )
        return max(1, min(32, int(value)))
    except Exception:
        return 1


def _plot_workers(config_manager=None):
    """绘图进程数：优先用户设置（1..8），否则沿用 CPU 默认（≤4）。"""
    try:
        default = max(1, min(4, os.cpu_count() or 1))
        value = _config_value(config_manager, "plot_processes", default)
        return max(1, min(8, int(value)))
    except Exception:
        return 1


class Runner(QThread):
    log = Signal(str)
    stateChanged = Signal(str)
    progressMax = Signal(int)
    progress = Signal(int)
    eta = Signal(str)
    dialogRequested = Signal(int, str, object)   # token, kind, payload
    finishedRun = Signal(object)
    failedRun = Signal(str)

    def __init__(self, spec, channel, config_manager=None, parent=None):
        super().__init__(parent)
        self.spec = spec
        self.channel = channel
        self.config_manager = config_manager
        self._cancel = threading.Event()
        self._mp_cancel = None   # 进程池用的可 pickle 的取消事件（mp.Manager().Event()）

        self.state = 'idle'
        self.summaries = []
        self.mappings = {}
        self.data_provider = None
        self.settings = {}
        self.selected_indices = []
        self.global_multiplier = 1.0
        self.per_group_multiplier = {}
        self.per_group_billing = {}
        self.billing_dict = {}
        self.price_periods = {}
        self.title_template = '{table_no}_{year_month}_负荷曲线'
        self.filename_template = '{table_no}_{year_month}_负荷曲线'
        self.classify_by_asset = False
        self.output_dir = spec.output_dir
        self.plot_options = PlotOptions()
        self._highlight_flags = {}
        self.failed_tasks = []
        # 预览会话的清洗/重采样覆盖（idx -> 数据 dict），由 preview_commit_overrides 写
        self.data_overrides = {}
        # C2-5：orig_idx → 实际落盘路径（报告按组回填用）
        self.paths_by_index = {}
        # 旧版 v2.3 内存自适应：本轮按 resolve_worker_plan 收敛后的实际并行度
        self._run_scan_workers = 0
        self._run_plot_workers = 0

    def set_data_overrides(self, overrides):
        """接收预览侧的数据覆盖（已校验；全量替换）。"""
        self.data_overrides = {
            int(k): dict(v) for k, v in (overrides or {}).items()
        }

    # ---- 小工具 ----
    def _log(self, s):
        self.log.emit(s)

    def _set_state(self, s):
        self.state = s
        self.stateChanged.emit(s)

    def cancel(self):
        self._cancel.set()
        if self._mp_cancel is not None:
            try:
                self._mp_cancel.set()
            except Exception:
                pass
        try:
            self.channel.cancel_all()
        except Exception:
            pass

    def cancelled(self):
        return self._cancel.is_set()

    # ---- 阶段 1：逐文件问 QML 映射对话框（ADR-0001 §D4）----
    def _ask_mappings(self, files):
        """返回 mappings 字典；用户取消时返回 None。"""
        mappings = {}
        reuse = None
        for fp in files:
            fname = os.path.basename(fp)
            if reuse is not None:
                mappings[fp] = reuse
                self._log(f'沿用上一文件的映射: {fname}')
                continue
            sheets = stages.file_sheets(fp)
            if not sheets:
                self._log(f'文件解析失败或没有工作表: {fname}')
                continue
            cols = {s: stages.columns_of(fp, s) for s in sheets}
            suggested = {s: stages.auto_mapping(fp, s) for s in sheets}
            ans = self.channel.ask(KIND_MAPPING, {
                'file_path': fp, 'file_name': fname,
                'sheets': sheets, 'columns': cols, 'suggested': suggested,
            })
            if not isinstance(ans, dict) or ans.get('__cancelled__'):
                self._log('用户取消处理')
                return None
            if ans.get('__timeout__'):
                self._log('映射应答超时，流程终止')
                return None
            if ans.get('skip'):
                self._log(f'跳过文件: {fname}')
                continue
            m = ans.get('mapping')
            if not isinstance(m, dict) or 'date_col' not in m:
                self._log(f'{fname}: 映射不完整，跳过')
                continue
            if ans.get('apply_all_sheets'):
                sheet_map = {s: dict(m) for s in sheets}
            else:
                sheet_map = {ans.get('sheet') or sheets[0]: dict(m)}
            mappings[fp] = {'sheets': sheet_map, 'is_single': len(sheet_map) == 1,
                            'apply_all': bool(ans.get('apply_all_sheets'))}
            self._log(f'映射已确认: {fname}（{len(sheet_map)} 个工作表）')
            if ans.get('apply_all_files'):
                reuse = mappings[fp]
        return mappings

    # ---- 主流程 ----
    def run(self):
        try:
            self._run()
        except Exception as e:
            from core.ingest import _translate_error
            friendly = _translate_error(type(e), str(e))
            self._log(f'处理线程异常: {friendly}')
            self._set_state('failed')
            self.failedRun.emit(friendly)

    def _run(self):
        spec = self.spec
        files = list(spec.files)

        # ---- 1 map ----
        self._set_state('mapping')
        if spec.mappings:
            self.mappings = spec.mappings
            self._log(f'使用显式映射: {len(self.mappings)} 个文件')
        elif spec.use_mapping_dialog:
            self.mappings = self._ask_mappings(files)
            if self.mappings is None:
                self._set_state('cancelled')
                return
        else:
            self.mappings, notes = stages.build_mappings(
                files, spec.header_row, spec.delimiter,
                midnight_24_belongs_to=getattr(spec, 'midnight_24_belongs_to', 'auto'),
            )
            for n in notes:
                self._log(n)
        if not self.mappings:
            self._log('没有有效的文件映射，流程终止')
            self._set_state('failed')
            self.failedRun.emit('没有有效的文件映射')
            return
        if self.cancelled():
            self._set_state('cancelled')
            return

        # ---- 2 scan ----
        self._set_state('scanning')
        shared_cache = ThreadSafeCache()
        # 旧版 v2.3 _adjust_for_memory/_clamp_workers_by_commit：用户配置 → psutil 可用内存
        # → 超大文件 → Windows 提交内存余量，逐级收敛并行度（与 Pro 共用同一策略函数）。
        _scanw = _scan_workers(self.config_manager)
        _plotw = _plot_workers(self.config_manager)
        try:
            from services.batch_policy import (
                available_memory_bytes, maximum_file_size, resolve_worker_plan,
                windows_commit_free_gb)
            _plan = resolve_worker_plan(
                plot_workers=_plotw,
                scan_workers=_scanw,
                maximum_size=maximum_file_size(list(self.mappings or {})),
                huge_file_size=200 * 1024 * 1024,
                available_bytes=available_memory_bytes(),
                commit_free_gb=windows_commit_free_gb())
            for _msg in _plan.messages:
                self._log(_msg)
            _plotw = int(_plan.plot_workers)
            _scanw = int(_plan.scan_workers)
        except Exception:
            self._log('并行度自适应失败，沿用配置值')
        self._run_scan_workers = _scanw
        self._run_plot_workers = _plotw
        self.summaries, _notes = stages.scan_all(
            self.mappings, shared_cache=shared_cache,
            workers=_scanw, cancel_event=self._cancel,
            log=self._log, progress=None)
        if self.cancelled():
            self._set_state('cancelled')
            return
        self._log(f'扫描完成，共 {len(self.summaries)} 个分组')
        if not self.summaries:
            self._set_state('failed')
            self.failedRun.emit('扫描完成但没有得到任何分组')
            return

        # ---- 3 preload ----
        self._set_state('preloading')
        self.data_provider = DataProvider(
            spec.csv_encoding, long_parser=_ultra_parser()
        )
        try:
            for (fp, sheet), df in shared_cache.items():
                self.data_provider.inject_raw_file(fp, sheet, df)
            self._log('已注入扫描缓存数据，避免重复读取。')
        except Exception as e:
            self._log(f'注入缓存失败（不影响继续）: {e}')
        if self.cancelled():
            self._set_state('cancelled')
            return

        # ---- 4 preview (ask) ----
        # 预览 ↔ 确认循环：确认页「返回预览窗口」回来带 __return_to_preview__ 时
        # 回到 preview 再问一次（与 Pro 的 _preview_confirm_loop 同口径）；
        # 以前不认这个键 → 直接继续生成（walkthrough 逻辑复核 #32）。
        while True:
            self._set_state('preview')
            answer = self.channel.ask(KIND_PREVIEW, {
                'summaries': [stages.summary_to_dict(s) for s in self.summaries],
                'output_dir': self.output_dir,
            })
            if not isinstance(answer, dict) or answer.get('__cancelled__'):
                self._set_state('cancelled')
                return
            if answer.get('__timeout__'):
                self._log('预览应答超时，流程终止')
                self._set_state('failed')
                self.failedRun.emit('预览应答超时')
                return
            self._apply_preview_settings(answer)

            # ---- 4b export confirm (ask) ----
            self._set_state('confirm')
            payload = {
                'summaries': [stages.summary_to_dict(s) for s in self.summaries],
                'selected_indices': list(self.selected_indices),
                'output_dir': self.output_dir,
                'filename_template': self.filename_template,
                'title_template': self.title_template,
                'global_multiplier': self.global_multiplier,
                'highlight_flags': dict(self._highlight_flags),
            }
            answer2 = self.channel.ask(KIND_EXPORT_CONFIRM, payload)
            if not isinstance(answer2, dict) or answer2.get('__cancelled__'):
                self._set_state('cancelled')
                return
            if answer2.get('__timeout__'):
                self._log('导出确认超时，流程终止')
                self._set_state('failed')
                self.failedRun.emit('导出确认超时')
                return
            if answer2.get('__return_to_preview__'):
                hl = answer2.get('highlight_flags')
                if isinstance(hl, dict):
                    self._highlight_flags = {
                        int(k): bool(v) for k, v in hl.items()
                    }
                self._log('已返回预览窗口。')
                continue
            self._apply_export_decision(answer2)
            if not self.selected_indices:
                self._log('未选择任何图表，取消生成。')
                self._set_state('cancelled')
                return
            break

        # ---- 4c generate ----
        # P1-9：确认后、启动任何绘图 worker 之前再检查一次取消。
        if self.cancelled():
            self._log('已取消，跳过图表生成')
            self._set_state('cancelled')
            return

        self._set_state('generating')
        paths, failed = self._generate_charts()
        self.failed_tasks.extend(failed)

        # 生成中点了取消：不拦截的话后面会继续出报告并 set_state('done')
        if self.cancelled():
            self._log('已取消，不再生成报告')
            self._set_state('cancelled')
            return

        # 报告（与旧 MainWindow._on_generation_finished 同样走 services.export.generate_report）
        produced = [
            (self.summaries[int(idx)], path)
            for idx, path in (self.paths_by_index or {}).items()
            if 0 <= int(idx) < len(self.summaries)
        ]
        report_path = None
        try:
            report_path = generate_report(paths, self.failed_tasks, self.summaries,
                                          self.output_dir, self.filename_template,
                                          produced=produced)
        except Exception as e:
            self._log(f'报告生成失败: {e}')

        self._set_state('done')
        self.finishedRun.emit({
            'paths': paths,
            'failed': list(self.failed_tasks),
            'report': report_path,
            'output_dir': self.output_dir,
            'summaries': [stages.summary_to_dict(s) for s in self.summaries],
        })

    # ---- 设置回填 ----
    def _apply_preview_settings(self, settings):
        self.settings = dict(settings)
        self.plot_options = PlotOptions(
            show_daily=settings.get('show_daily', True),
            show_avg=settings.get('show_avg', True),
            show_max_demand=settings.get('show_max_demand', False),
            fit_types=settings.get('fit_types', []),
            highlight_mode=settings.get('highlight_mode', 'none'),
            show_weekend_bg=settings.get('show_weekend_bg', False),
            legend_position=settings.get('legend_position', 'right'),
            mark_anomalies=settings.get('mark_anomalies', False),
            dark_theme=settings.get('dark_theme', False),
        )
        self.global_multiplier = settings.get('global_multiplier', 1.0)
        self.per_group_multiplier = settings.get('per_group_multiplier', {}) or {}
        self.per_group_billing = settings.get('per_group_billing', {}) or {}
        self.billing_dict = settings.get('billing_dict', {}) or {}
        self.title_template = settings.get('title_template', self.title_template)
        self.filename_template = settings.get('filename_template', self.filename_template)
        self.output_dir = settings.get('output_dir', self.output_dir) or self.output_dir
        self.classify_by_asset = settings.get('classify_by_asset', False)
        self.price_periods = settings.get('price_periods', {}) or {}
        self.selected_indices = [int(idx) for idx in settings.get('selected_indices', [])]
        self._highlight_flags = settings.get(
            'highlight_flags', {i: True for i in self.selected_indices}) or {}

    def _apply_export_decision(self, decision):
        if 'indices' in decision:
            self.selected_indices = [int(idx) for idx in decision.get('indices', self.selected_indices)]
        if decision.get('multipliers'):
            for k, v in decision['multipliers'].items():
                self.per_group_multiplier[int(k)] = v
        if 'billings' in decision:
            # v3.2.31fix: 确认清单的容量是本次勾选图表的完整最终结果。只 update 会让
            # 已清空的容量在生成时经 billing_dict 回退又冒出来（Pro 侧 apply_confirm_billings 已修）。
            confirmed = {int(k): v for k, v in (decision.get('billings') or {}).items()}
            for idx in self.selected_indices:
                idx = int(idx)
                if idx not in confirmed:
                    self.per_group_billing.pop(idx, None)
                    self.billing_dict.pop(idx, None)
            for idx, billing in confirmed.items():
                self.per_group_billing[idx] = dict(billing)
        if decision.get('highlight_flags'):
            self._highlight_flags = {int(k): v for k, v in decision['highlight_flags'].items()}
        if decision.get('output_dir'):
            self.output_dir = decision['output_dir']

    # ---- 生成 ----
    def _generate_charts(self):
        # P1-9：已取消不得启动 worker（确认后 / Manager 前 / run_plot_tasks 前都查）。
        if self.cancelled():
            self._log('已取消，跳过图表生成')
            return [], []

        provider = self.data_provider
        tasks = []
        failed_now = []
        for orig_idx in self.selected_indices:
            summary = self.summaries[orig_idx]
            data = self.data_overrides.get(orig_idx)
            if data is None:  # 用 is None，不用真值判断（数组真值会抛）
                data = provider.get_group_data(summary)
            if data:
                mult = self.per_group_multiplier.get(orig_idx, self.global_multiplier)
                bill = self.per_group_billing.get(orig_idx) or self.billing_dict.get(orig_idx)
                tasks.append((orig_idx, data, mult, bill))
            else:
                err = provider.get_load_error(summary)
                failed_now.append(
                    f"{summary.asset_value or '未命名'} - {summary.month_str} ({err or '无数据'})")

        if not tasks:
            self._log('无有效数据，流程结束')
            # PM-P2-3：只返回本次失败清单，由调用方统一 extend 一次（以前再返回
            # self.failed_tasks 会被 _run 二次 extend，同一失败出现两遍）。
            return [], failed_now

        worker_args = []
        indices = []
        for orig_idx, data, mult, bill in tasks:
            opts = self.plot_options
            if not self._highlight_flags.get(orig_idx, True):
                opts = PlotOptions(**{**opts.to_dict(), 'highlight_mode': 'none'})
            worker_args.append((data, self.title_template, self.filename_template,
                                self.output_dir, self.classify_by_asset, opts,
                                bill, self.price_periods, mult))
            indices.append(orig_idx)

        total = len(worker_args)
        self.progressMax.emit(total)
        self.progress.emit(0)

        if self.cancelled():
            self._log('已取消，跳过图表生成')
            return [], failed_now

        # Windows 上 mp.Queue / Event 必须经 Manager 代理才能传给子进程（同 Fusion 的做法）
        import multiprocessing as mp
        manager = None
        progress_queue = None
        mp_cancel = None
        try:
            manager = mp.Manager()
            progress_queue = manager.Queue()
            mp_cancel = manager.Event()
            # P1-9：Manager/Event 创建期间线程取消标志可能已经置位，同步到新建的 mp 事件。
            if self._cancel.is_set():
                mp_cancel.set()
        except Exception as e:
            self._log(f'创建进度队列失败（不影响绘图）: {e}')
        self._mp_cancel = mp_cancel
        # 启动 worker 前最后一次检查：已取消不得调用 run_plot_tasks。
        if self._cancel.is_set():
            if mp_cancel is not None:
                try:
                    mp_cancel.set()
                except Exception:
                    pass
            self._log('已取消，跳过图表生成')
            if manager is not None:
                try:
                    manager.shutdown()
                except Exception:
                    pass
            self._mp_cancel = None
            return [], failed_now
        cancel_ev = mp_cancel if mp_cancel is not None else self._cancel
        try:
            paths, failed, _failed_indexed, path_by_index = workers.run_plot_tasks(
                worker_args, cancel_ev, progress_queue, total,
                actual_workers=self._run_plot_workers or _plot_workers(self.config_manager),
                log=self._log,
                progress=lambda c, t: self.progress.emit(c),
                eta=self.eta.emit,
                indices=indices)
        finally:
            self._mp_cancel = None
            if manager is not None:
                try:
                    manager.shutdown()
                except Exception:
                    pass
        # C2-5：权威的「组 → 实际落盘路径」表（报告不再靠 `_N` 后缀猜）
        self.paths_by_index = dict(path_by_index)
        return paths, failed_now + list(failed)
