# LoomGrid 模块深度进化 · 批 3：pro 的管道 / 映射层

你是 LoomGrid Pro（PySide6+QML 的负荷曲线工具，pro 包）的资深工程师。
下面 3 个文件是 Pro 的管道与字段映射核心：
- pro/pipeline/stages.py  四阶段纯函数（auto_mapping / build_mappings / scan_all / summary_to_dict…）
- pro/pipeline/runner.py   runner
- pro/model/mapping.py     MappingState（映射表单 / best_match / pack_mapping_reply）

仓库有 1336 条 pytest + e2e（9 个场景）+ 对拍。改动必须保持既有行为/签名。

## 任务：全面深度进化这 3 个文件
逐维度找「真问题 + 可落地代码级改进」：
1. 正确性 / 边界（空输入、异常输入、与 _smart_classify_columns 的调用约定）
2. 性能（重复句法、重复读、无谓的 list 拷贝）
3. 健壮性 / 错误信息
4. 可维护性（重复代码、过长的函数、魔法数字）

## 输出格式
每一条：
- 【编号】ALP-01 之类
- 【为什么】现状（文件名 + 函数）
- 【改动】「旧代码片段 → 新代码片段」精确替换（旧文必须与下文逐字一致且唯一）
- 【风险】改坏了测什么能兜住
最多 8 条，按价值/风险排序。不要重写整个文件、不要改公开签名。

---


## pro/pipeline/stages.py（234 行）

```python
# -*- coding: utf-8 -*-
"""Pro 的四阶段纯函数（ADR-0001 §D3）—— 旧 ProcessingThread 的「无 Qt」版本。

对应关系（账本行号）：
    parse_and_map   ← ProcessingThread._parse_and_map  (Fusion 7423-7502)
    scan_prepare    ← ProcessingThread._scan_and_prepare (7504-7574)
    preload         ← ProcessingThread._preload_data     (7576-7584)
    build_chart_tasks ← ProcessingThread._generate_charts 的 args 组装 (7692-7717)

这里不 import Qt：可以给 QML 桥用，也可以给对拍脚本用。
"""
from __future__ import annotations

import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd

from core.ingest import (
    _detect_enc,
    _parse_file_meta_worker,
    _safe_read_excel,
    _scan_file_worker,
    _smart_classify_columns,
    _translate_error,
    get_columns_fast,
)
from core.models import GroupSummary


def file_sheets(fp):
    """文件 → 工作表名列表（同 ProcessingThread._parse_and_map 的取法）。"""
    try:
        _, sheets = _parse_file_meta_worker(fp)
    except Exception:
        return []
    return sheets or []


def _sample_df(fp, sheet, hrow=0, delimiter=','):
    """读前 100 行样本（同 MappingDialog 的样本口径），失败返回 None。

    delimiter 必须与 get_columns_fast 同口径：分号/制表符 CSV 不传 sep 时，
    列名按 delimiter 读、样本按逗号读 → cols 对不上 sample 列（verify-11-14-p1 #24）。
    """
    try:
        if os.path.splitext(fp)[1].lower() == '.csv':
            e = _detect_enc(fp)
            df = pd.read_csv(fp, encoding=e, nrows=100, header=hrow, sep=delimiter)
        else:
            df = _safe_read_excel(fp, sheet=sheet if sheet != 'CSV文件' else 0,
                                  nrows=100, header=hrow)
        df.columns = [str(c) for c in df.columns]
        return df
    except Exception:
        return None


def columns_of(fp, sheet, hrow=0, delimiter=','):
    """某文件的列名表（给映射对话框用）。"""
    try:
        return list(get_columns_fast(fp, sheet if sheet != 'CSV文件' else None, hrow, 'auto', delimiter) or [])
    except Exception:
        return []


def auto_mapping(fp, sheet, hrow=0, delimiter=','):
    """智能识别列映射 —— 等价于 MappingDialog._run_auto_recommendation
    （_smart_classify_columns 命中） + _ok() 组装出的 result 形状。

    返回 mapping dict；识别不出来返回 None。
    """
    try:
        cols = get_columns_fast(fp, sheet if sheet != 'CSV文件' else None, hrow, 'auto', delimiter)
    except Exception:
        return None
    if not cols:
        return None
    rec = _smart_classify_columns(cols, _sample_df(fp, sheet, hrow, delimiter))
    if not rec or 'date_col' not in rec:
        return None

    fmt = rec.get('format_type') or 'long'
    load_col = rec.get('load_col')
    if isinstance(load_col, str):
        load_col = [load_col]

    mapping = {
        'date_col': rec['date_col'],
        'time_col': rec.get('time_col') or None,
        'asset_col': rec.get('asset_col') or None,
        'load_col': load_col,
        'format_type': fmt,
        'header_row': hrow,
        'delimiter': delimiter,
        'convert_accumulated': fmt == 'accumulated',
    }
    if rec.get('transpose'):
        mapping['transpose'] = True
    return mapping


def build_mappings(files, header_row=0, delimiter=',', skip_empty=True):
    """阶段 1 的自动版：每个文件 → {sheet: mapping}。

    返回 (mappings, notes)：
        mappings[fp] = {'sheets': {sheet: mapping}}   （同 _normalize_mapping 的返回形状）
        notes: 逐文件的一行说明（给人看的日志）
    """
    mappings = {}
    notes = []
    for fp in files:
        fname = os.path.basename(fp)
        sheets = file_sheets(fp)
        if not sheets:
            notes.append(f'文件解析失败或没有工作表: {fname}')
            continue
        sheet_maps = {}
        for sheet in sheets:
            m = auto_mapping(fp, sheet, header_row, delimiter)
            if m:
                sheet_maps[sheet] = m
            elif not skip_empty:
                notes.append(f'无法自动识别列映射: {fname} [{sheet}]')
        if sheet_maps:
            mappings[fp] = {'sheets': sheet_maps, 'is_single': len(sheet_maps) == 1,
                            'apply_all': False}
            notes.append(f'自动映射: {fname}（{len(sheet_maps)} 个工作表）')
        else:
            notes.append(f'跳过（没有可用的映射）: {fname}')
    return mappings, notes


def _table_fallback(fp):
    """文件名里「表号：123」的兜底号（同 Fusion _scan_and_prepare）。"""
    tb_match = re.search(r'表号[：:\s]*(\d+)', os.path.basename(fp))
    return tb_match.group(1) if tb_match else ''


def build_scan_tasks(mappings, shared_cache=None):
    """阶段 2 的输入：与 Fusion 的 task tuple 完全同形。"""
    tasks = []
    cancel_events = {}
    for fp, mapping_info in mappings.items():
        fallback = _table_fallback(fp)
        for sheet, smap in mapping_info['sheets'].items():
            ce = threading.Event()
            cancel_events[(fp, sheet)] = ce
            tasks.append((fp, sheet, smap, fallback, ce, shared_cache))
    return tasks, cancel_events


def scan_all(mappings, shared_cache=None, workers=1, cancel_event=None,
             log=None, progress=None):
    """阶段 2：线程池跑 _scan_file_worker → (summaries, notes)。"""
    tasks, cancel_events = build_scan_tasks(mappings, shared_cache)
    summaries = []
    notes = []
    total = len(tasks)
    done = 0

    def _log(s):
        notes.append(s)
        if log:
            log(s)

    if not tasks:
        return summaries, notes

    with ThreadPoolExecutor(max_workers=max(1, int(workers))) as executor:
        futures = {executor.submit(_scan_file_worker, t): (t[0], t[1]) for t in tasks}
        for fut in as_completed(futures):
            if cancel_event is not None and cancel_event.is_set():
                for ce in cancel_events.values():
                    ce.set()
                executor.shutdown(wait=False, cancel_futures=True)
                break
            fp, sheet = futures[fut]
            done += 1
            if progress:
                progress(done, total)
            try:
                res = fut.result(timeout=120)
            except Exception as e:
                _log(f'扫描异常 ({os.path.basename(fp)}/{sheet}): {_translate_error(type(e), str(e))}')
                continue
            if isinstance(res, dict) and 'error' in res:
                _log(f"扫描错误: {_translate_error(None, res['error'])}")
            elif isinstance(res, dict) and res.get('skipped'):
                why = {'empty_sheet': '工作表无数据行（只有表头或完全为空）',
                       'no_valid_rows': '所有行的日期都无法识别'}.get(res['skipped'], res['skipped'])
                _log(f"跳过 {os.path.basename(fp)} / {sheet}：{why}")
            elif isinstance(res, list):
                for item in res:
                    summaries.append(GroupSummary.from_dict(item))
                    dropped = item.get('dropped_rows') or 0
                    if dropped:
                        _log(f'[{os.path.basename(fp)}/{sheet}] {dropped} 行的日期无法识别，已跳过')
    summaries.sort(key=lambda s: (s.month_str, s.asset_value))
    return summaries, notes


def summary_to_dict(s: GroupSummary) -> dict:
    """给 QML / JSON 的摘要（不把 mapping 全量带出去）。"""
    return {
        'file_path': s.file_path,
        'file_name': os.path.basename(s.file_path),
        'sheet_name': s.sheet_name,
        'asset_value': s.asset_value,
        'month_str': s.month_str,
        'date_count': s.date_count,
        'time_points': s.time_points,
        'min_val': s.min_val,
        'max_val': s.max_val,
    }


def default_preview_settings(summaries, output_dir=''):
    """v0.1 的默认「预览答复」：全选、默认绘图选项（等价 PreviewDialog 默认值）。"""
    return {
        'selected_indices': list(range(len(summaries))),
        'global_multiplier': 1.0,
        'per_group_multiplier': {},
        'per_group_billing': {},
        'billing_dict': {},
        'title_template': '{table_no}_{year_month}_负荷曲线',
        'filename_template': '{table_no}_{year_month}_负荷曲线',
        'output_dir': output_dir,
        'classify_by_asset': False,
        'highlight_flags': {i: True for i in range(len(summaries))},
    }

```

## pro/pipeline/runner.py（550 行）

```python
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

from pro.contracts import KIND_EXPORT_CONFIRM, KIND_MAPPING, KIND_PREVIEW
from pro.pipeline import stages, workers
from pro.pipeline.cache import ThreadSafeCache
from pro.model.export_confirm import (
    apply_confirm_billings,
    int_key_map,
    wire_map,
)
from services.config import _default_scan_workers



def _scan_workers():
    """扫描线程数上限（会诊 C5）：沿用 services.config 默认（≤4），不随文件数无限上涨。"""
    try:
        return max(1, min(4, int(_default_scan_workers())))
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
        # 「重试失败项」（GPT Pro 完成页设计）：带 orig index 的失败项 + 可重放快照
        self.failed_indices = []
        self.retry_context = None
        # C2-5：orig_idx → 实际落盘路径（报告按组回填用）
        self.paths_by_index = {}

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
        # 重试失败项：直接进生成，跳过 mapping/scan/preload/preview/confirm（不弹映射窗）
        if getattr(spec, 'retry_context', None):
            self._run_retry(spec.retry_context)
            return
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
            self.mappings, notes = stages.build_mappings(files, spec.header_row, spec.delimiter)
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
        self.summaries, _notes = stages.scan_all(
            self.mappings, shared_cache=shared_cache,
            workers=_scan_workers(), cancel_event=self._cancel,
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
        self.data_provider = DataProvider(spec.csv_encoding)
        try:
            for (fp, sheet), df in shared_cache.items():
                self.data_provider.inject_raw_file(fp, sheet, df)
            self._log('已注入扫描缓存数据，避免重复读取。')
        except Exception as e:
            self._log(f'注入缓存失败（不影响继续）: {e}')
        if self.cancelled():
            self._set_state('cancelled')
            return

        # ---- 4 preview <-> confirm（可 「返回预览窗口」往返）----
        if not self._preview_confirm_loop():
            return

        if self.cancelled():
            self._set_state('cancelled')
            return

        # ---- 4c generate ----
        self._set_state('generating')
        paths, failed = self._generate_charts()
        self._after_generate(paths, failed)

    def _after_generate(self, paths, failed):
        self.failed_tasks.extend(failed)

        # 生成中点了取消：worker 会停，但 _generate_charts() 本身不检查取消；
        # 这里不拦截的话后面会继续出报告并 set_state('done')，让“取消”变成“成功”。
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

    def _run_retry(self, ctx):
        """重试失败项：装回上一次的上下文，只对失败的分组跑 _generate_charts（不弹映射/预览）。"""
        self.summaries = list(ctx.get('summaries') or [])
        self.data_provider = ctx.get('data_provider')
        self.plot_options = ctx.get('plot_options') or PlotOptions()
        self._highlight_flags = dict(ctx.get('highlight_flags') or {})
        self.global_multiplier = ctx.get('global_multiplier', 1.0)
        self.per_group_multiplier = dict(ctx.get('per_group_multiplier') or {})
        self.per_group_billing = dict(ctx.get('per_group_billing') or {})
        self.billing_dict = dict(ctx.get('billing_dict') or {})
        self.title_template = ctx.get('title_template', self.title_template)
        self.filename_template = ctx.get('filename_template', self.filename_template)
        self.output_dir = ctx.get('output_dir', self.output_dir)
        self.classify_by_asset = ctx.get('classify_by_asset', False)
        self.price_periods = ctx.get('price_periods', {}) or {}
        self.selected_indices = list(ctx.get('selected_indices') or [])

        self._set_state('generating')
        paths, failed = self._generate_charts()
        self._after_generate(paths, failed)

    # ---- 预览 ↔ 确认循环 ----
    def _dialog_summaries(self):
        """预览与生成确认共用的分组数据（文件名上下文含 asset_value/month_str/sheet_name）。"""
        result = []
        for summary in self.summaries:
            item = dict(stages.summary_to_dict(summary))
            item['asset_value'] = summary.asset_value
            item['month_str'] = summary.month_str
            item['sheet_name'] = summary.sheet_name
            result.append(item)
        return result

    def _preview_confirm_loop(self):
        """预览与确认之间允许往返（「返回预览窗口」），不重复扫描与加载。"""
        summaries = self._dialog_summaries()
        resume_preview = False

        while True:
            if self.cancelled():
                self._set_state('cancelled')
                return False

            # ---- 4a preview ----
            self._set_state('preview')

            if (getattr(self.spec, "quick_mode", False)
                    and self.config_manager is not None):
                # 快速模式：跳过预览对话框（仍走导出确认）
                from core import models as _core_models
                from pro.pipeline.quick_mode import build_quick_settings
                qs = build_quick_settings(
                    self.config_manager, self.summaries,
                    self.output_dir, _core_models)
                self._apply_preview_settings(qs)
            else:
                preview_payload = {
                    'summaries': summaries,
                    'output_dir': self.output_dir,
                    'resume_preview': resume_preview,
                }
                if resume_preview:
                    preview_payload['highlight_flags'] = wire_map(self._highlight_flags)

                answer = self.channel.ask(KIND_PREVIEW, preview_payload)
                if (self.cancelled() or not isinstance(answer, dict)
                        or answer.get('__cancelled__')):
                    self._set_state('cancelled')
                    return False
                if answer.get('__timeout__'):
                    self._log('预览应答超时，流程终止')
                    self._set_state('failed')
                    self.failedRun.emit('预览应答超时')
                    return False

                self._apply_preview_settings(answer)

            if self.cancelled():
                self._set_state('cancelled')
                return False

            # ---- 4b export confirm ----
            self._set_state('confirm')
            confirm_payload = {
                'summaries': summaries,
                'selected_indices': list(self.selected_indices),
                'output_dir': self.output_dir,
                'filename_template': self.filename_template,
                'title_template': self.title_template,
                'classify_by_asset': self.classify_by_asset,
                'global_multiplier': self.global_multiplier,
                'per_group_multiplier': wire_map(self.per_group_multiplier),
                'per_group_billing': wire_map(self.per_group_billing),
                'billing_dict': wire_map(self.billing_dict),
                'highlight_flags': wire_map(self._highlight_flags),
                # 快速模式（跳过预览）：确认页不显示「返回预览窗口」（walkthrough #33）
                'quick_mode': bool(getattr(self.spec, 'quick_mode', False)),
            }
            answer2 = self.channel.ask(KIND_EXPORT_CONFIRM, confirm_payload)
            if (self.cancelled() or not isinstance(answer2, dict)
                    or answer2.get('__cancelled__')):
                self._set_state('cancelled')
                return False
            if answer2.get('__timeout__'):
                self._log('导出确认超时，流程终止')
                self._set_state('failed')
                self.failedRun.emit('导出确认超时')
                return False

            # 返回预览：只回传高亮；不应用确认清单里的倍率/容量/目录/勾选
            if answer2.get('__return_to_preview__'):
                if 'highlight_flags' in answer2:
                    self._highlight_flags = {
                        int(idx): bool(value)
                        for idx, value in int_key_map(answer2.get('highlight_flags')).items()
                    }
                    self.settings['highlight_flags'] = dict(self._highlight_flags)
                resume_preview = True
                self._log('已返回预览窗口。')
                continue

            self._apply_export_decision(answer2)
            if not self.selected_indices:
                self._log('未选择任何图表，取消生成。')
                self._set_state('cancelled')
                return False
            return True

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
        self.per_group_multiplier = int_key_map(settings.get('per_group_multiplier'))
        self.per_group_billing = {
            int(idx): dict(value)
            for idx, value in int_key_map(settings.get('per_group_billing')).items()
            if value is not None
        }
        self.billing_dict = {
            int(idx): dict(value)
            for idx, value in int_key_map(settings.get('billing_dict')).items()
            if value is not None
        }
        self.title_template = settings.get('title_template', self.title_template)
        self.filename_template = settings.get('filename_template', self.filename_template)
        self.output_dir = settings.get('output_dir', self.output_dir) or self.output_dir
        self.classify_by_asset = settings.get('classify_by_asset', False)
        self.price_periods = settings.get('price_periods', {}) or {}
        self.selected_indices = [int(idx) for idx in settings.get('selected_indices', [])]
        flags = settings.get('highlight_flags')
        if flags is None:
            self._highlight_flags = {idx: True for idx in self.selected_indices}
        else:
            self._highlight_flags = {
                int(idx): bool(value)
                for idx, value in int_key_map(flags).items()
            }

    def _apply_export_decision(self, decision):
        if 'indices' in decision:
            self.selected_indices = [int(idx) for idx in decision.get('indices', [])]
        if 'multipliers' in decision:
            for idx, value in int_key_map(decision.get('multipliers')).items():
                self.per_group_multiplier[idx] = value
        if 'billings' in decision:
            # 确认清单的容量是「本次勾选图表的完整最终结果」——
            # 只 update 会让已清除的容量在生成时又冒出来，所以要按勾选集合整体重写。
            apply_confirm_billings(
                selected_indices=self.selected_indices,
                billings=decision.get('billings'),
                per_group_billing=self.per_group_billing,
                billing_dict=self.billing_dict,
            )
        if 'highlight_flags' in decision:
            self._highlight_flags = {
                int(idx): bool(value)
                for idx, value in int_key_map(decision.get('highlight_flags')).items()
            }
        if decision.get('output_dir'):
            self.output_dir = decision['output_dir']

    # ---- 生成 ----
    def _generate_charts(self):
        provider = self.data_provider
        tasks = []
        for orig_idx in self.selected_indices:
            summary = self.summaries[orig_idx]
            data = provider.get_group_data(summary)
            if data:
                mult = self.per_group_multiplier.get(orig_idx, self.global_multiplier)
                bill = self.per_group_billing.get(orig_idx) or self.billing_dict.get(orig_idx)
                tasks.append((orig_idx, data, mult, bill))
            else:
                err = provider.get_load_error(summary)
                self.failed_tasks.append(
                    f"{summary.asset_value or '未命名'} - {summary.month_str} ({err or '无数据'})")

        if not tasks:
            self._log('无有效数据，流程结束')
            return [], self.failed_tasks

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

        # Windows 上 mp.Queue / Event 必须经 Manager 代理才能传给子进程（同 Fusion 的做法）
        import multiprocessing as mp
        manager = None
        progress_queue = None
        mp_cancel = None
        try:
            manager = mp.Manager()
            progress_queue = manager.Queue()
            mp_cancel = manager.Event()
        except Exception as e:
            self._log(f'创建进度队列失败（不影响绘图）: {e}')
        self._mp_cancel = mp_cancel
        cancel_ev = mp_cancel if mp_cancel is not None else self._cancel
        try:
            paths, failed, failed_indexed, path_by_index = workers.run_plot_tasks(
                worker_args, cancel_ev, progress_queue, total,
                actual_workers=max(1, min(4, os.cpu_count() or 1)),
                log=self._log,
                progress=lambda c, t: self.progress.emit(c),
                eta=self.eta.emit,
                indices=indices)
        finally:
            if manager is not None:
                try:
                    manager.shutdown()
                except Exception:
                    pass

        # C2-5：权威的「组 → 实际落盘路径」表（报告不再靠 `_N` 后缀猜）
        self.paths_by_index = dict(path_by_index)

        # 重试失败项（GPT 设计）：带 index 的失败项 + 可重放快照（AppBridge 缓存）
        self.failed_indices = sorted({int(i) for i, _ in failed_indexed if i is not None})
        self.retry_context = None
        if self.failed_indices:
            self.retry_context = {
                'summaries': list(self.summaries),
                'data_provider': self.data_provider,
                'plot_options': self.plot_options,
                'highlight_flags': dict(self._highlight_flags),
                'global_multiplier': self.global_multiplier,
                'per_group_multiplier': dict(self.per_group_multiplier),
                'per_group_billing': dict(self.per_group_billing),
                'billing_dict': dict(self.billing_dict),
                'title_template': self.title_template,
                'filename_template': self.filename_template,
                'output_dir': self.output_dir,
                'classify_by_asset': self.classify_by_asset,
                'price_periods': self.price_periods,
                'selected_indices': list(self.failed_indices),
            }
        return paths, failed

```

## pro/model/mapping.py（556 行）

```python
"""列映射纯逻辑。禁止导入 PySide6。"""

from __future__ import annotations

import copy
import os
import re
from difflib import SequenceMatcher


FORMATS = (
    "long",
    "wide",
    "wide_transposed",
    "accumulated",
)

MULTI_FORMATS = frozenset((
    "wide",
    "wide_transposed",
    "accumulated",
))

ENCODINGS = (
    "auto",
    "utf-8",
    "utf-8-sig",
    "gb18030",
    "gbk",
    "gb2312",
    "latin1",
)

DELIMITERS = (",", ";", "\t", "|", " ")

MATCH_THRESHOLD = 0.6

FORMAT_BASIS = {
    "long": "长表格式",
    "wide": "检测到多列时间点负荷，宽表格式",
    "wide_transposed": "检测到转置宽表，日期列已自动勾选为负荷数据",
    "accumulated": "检测到正向有功示数特征，将自动差分计算功率",
}


class MappingError(ValueError):
    """应展示给用户的映射错误。"""


def load_names(value) -> list[str]:
    if value is None:
        return []

    if isinstance(value, str):
        return [value] if value else []

    return [str(v) for v in value if v is not None and str(v)]


def mapping_pattern(path: str) -> str:
    pattern = re.sub(r"\d+", "*", os.path.basename(path))

    if "*" not in pattern:
        pattern = "*" + pattern + "*"

    return pattern


def best_match(target, columns):
    """与旧版 _find_best_match 保持一致。"""

    target = str(target or "")
    columns = [str(c) for c in columns]

    if target in columns:
        return target, 1.0

    best_score = 0.0
    best_col = None

    for col in columns:
        score = SequenceMatcher(
            None,
            target.lower(),
            col.lower(),
        ).ratio()

        if score > best_score:
            best_score = score
            best_col = col

    if best_score >= MATCH_THRESHOLD:
        return best_col, best_score

    return target, 0.0


def normalized_options(
    header_row=0,
    encoding="auto",
    delimiter=",",
):
    try:
        header_row = int(header_row)
    except (TypeError, ValueError):
        raise MappingError("标题行必须是整数。") from None

    if not 0 <= header_row <= 19:
        raise MappingError("标题行必须在第 1～20 行之间。")

    if encoding not in ENCODINGS:
        raise MappingError("不支持的文件编码。")

    if delimiter not in DELIMITERS:
        raise MappingError("不支持的分隔符。")

    return {
        "header_row": header_row,
        "encoding": encoding,
        "delimiter": delimiter,
    }


def empty_form(columns, fmt="long"):
    columns = list(columns or [])
    first = columns[0] if columns else ""

    return {
        "format_type": fmt if fmt in FORMATS else "long",
        "date_col": first,
        "time_col": "",
        "asset_col": "",
        "load_col": first,
        "load_list": [],
        "long_acc": False,
    }


class MappingState:
    """一个工作表的一份编辑状态。

    列数据和用户编辑数据分开存放，避免撤销时复制大量样例。
    """

    def __init__(
        self,
        columns=(),
        *,
        initial_format=None,
        options=None,
    ):
        self.columns = [str(c) for c in columns]

        self.options = normalized_options(
            **(options or {})
        )

        self.form = empty_form(
            self.columns,
            initial_format,
        )

        self.marks = {}
        self.message = ""
        self.format_failed = initial_format not in FORMATS
        self._before_auto = None

    @property
    def can_undo(self):
        return self._before_auto is not None

    @property
    def multi(self):
        return self.form["format_type"] in MULTI_FORMATS

    def snapshot(self):
        return {
            "form": copy.deepcopy(self.form),
            "marks": copy.deepcopy(self.marks),
            "message": self.message,
            "format_failed": self.format_failed,
        }

    def restore(self, state):
        self.form = copy.deepcopy(state["form"])
        self.marks = copy.deepcopy(state["marks"])
        self.message = state["message"]
        self.format_failed = state["format_failed"]

    def save_before_auto(self):
        self._before_auto = self.snapshot()

    def undo(self):
        if self._before_auto is None:
            return False

        state = self._before_auto
        self._before_auto = None

        self.restore(state)
        self.message = "已撤销智能识别"

        return True

    def set_format(self, fmt):
        if fmt not in FORMATS:
            raise MappingError("不支持的数据格式。")

        self.form["format_type"] = fmt
        self.format_failed = False

        if fmt in MULTI_FORMATS:
            self.form["time_col"] = ""

    def set_field(self, key, value):
        if key == "format_type":
            self.set_format(str(value))
            return

        if key == "long_acc":
            self.form[key] = bool(value)
            return

        if key not in (
            "date_col",
            "time_col",
            "asset_col",
            "load_col",
        ):
            raise MappingError("未知映射字段。")

        value = str(value or "")

        if value and value not in self.columns:
            raise MappingError(f"列名不存在：{value}")

        if key == "time_col" and self.multi:
            value = ""

        self.form[key] = value
        self.marks.pop(key, None)

    def toggle_load(self, name, checked):
        if name not in self.columns:
            raise MappingError(f"列名不存在：{name}")

        selected = set(self.form["load_list"])

        if checked:
            selected.add(name)
        else:
            selected.discard(name)

        # 保持原始工作表中的列顺序。
        self.form["load_list"] = [
            col for col in self.columns if col in selected
        ]

        self.marks.pop("load_list", None)

    def _mark(self, key, name):
        if not name:
            return

        values = self.marks.setdefault(key, [])

        if name not in values:
            values.append(name)

    def apply_record(
        self,
        record,
        *,
        fuzzy=False,
        basis="",
    ):
        """将推荐或历史配置应用到当前列集合。

        返回 False 表示日期列无法匹配，不能使用该配置。
        """

        if not isinstance(record, dict):
            return False

        date_name = str(record.get("date_col") or "")

        if not date_name:
            return False

        notes = []

        def resolve(value, label):
            name = str(value or "")

            if not name:
                return ""

            if name in self.columns:
                return name

            if not fuzzy:
                return ""

            matched, score = best_match(name, self.columns)

            if score >= MATCH_THRESHOLD:
                notes.append(
                    f"{label}“{name}”→“{matched}”"
                    f"（相似度 {score:.2f}）"
                )
                return matched

            return ""

        date_col = resolve(date_name, "日期列")

        if not date_col:
            return False

        fmt = record.get("format_type", "long")

        if fmt not in FORMATS:
            fmt = "long"

        self.marks = {}
        self.set_format(fmt)

        self.form["date_col"] = date_col
        self._mark("date_col", date_col)

        asset = resolve(record.get("asset_col"), "资产列")
        self.form["asset_col"] = asset
        self._mark("asset_col", asset)

        if self.multi:
            self.form["time_col"] = ""
        else:
            time = resolve(record.get("time_col"), "时间列")
            self.form["time_col"] = time
            self._mark("time_col", time)

        loads = []

        for name in load_names(record.get("load_col")):
            matched = resolve(name, "负荷列")

            if matched and matched not in loads:
                loads.append(matched)

        if self.multi:
            selected = set(loads)

            self.form["load_list"] = [
                c for c in self.columns if c in selected
            ]

            for name in self.form["load_list"]:
                self._mark("load_list", name)

        else:
            self.form["load_col"] = loads[0] if loads else ""
            self._mark("load_col", self.form["load_col"])

        if fmt == "long" and "convert_accumulated" in record:
            self.form["long_acc"] = bool(
                record["convert_accumulated"]
            )

        self.format_failed = False
        self.message = basis

        if notes:
            self.message += "；" + "；".join(notes)

        return True

    def recommend(
        self,
        smart=None,
        historical=None,
        *,
        manual=False,
    ):
        """统一推荐管道：智能分类 → 历史匹配 → 手动兜底。"""

        self.save_before_auto()

        if smart and "date_col" in smart:
            fmt = smart.get("format_type", "long")

            basis = FORMAT_BASIS.get(
                fmt,
                FORMAT_BASIS["long"],
            )

            if self.apply_record(
                smart,
                fuzzy=False,
                basis=f"已自动推荐（智能识别：{basis}）",
            ):
                return True

        if historical:
            if self.apply_record(
                historical,
                fuzzy=True,
                basis="已自动推荐（历史配置匹配）",
            ):
                return True

        self.marks = {}

        if not manual:
            self.message = "未找到推荐配置，请手动选择"
            return False

        cols = self.columns

        self.form["date_col"] = next(
            (
                col for col in cols
                if "日期" in col or "date" in col.lower()
            ),
            cols[0] if cols else "",
        )

        self.form["asset_col"] = next(
            (
                col for col in cols
                if any(word in col for word in ("资产", "户号", "表号"))
            ),
            "",
        )

        self.form["load_col"] = (
            cols[1] if len(cols) > 1 else ""
        )

        self.message = "无法自动识别，已选常用字段，请核对。"

        return False

    def apply_last(self, record):
        if not record:
            raise MappingError("没有找到上次使用的映射配置。")

        self.save_before_auto()

        if not self.apply_record(
            record,
            fuzzy=True,
            basis="已应用上次配置",
        ):
            raise MappingError("上次配置的日期列无法匹配当前工作表。")

    def result(
        self,
        *,
        all_sheets=False,
        all_files=False,
        is_csv=False,
    ):
        form = self.form
        fmt = form["format_type"]

        if fmt not in FORMATS:
            raise MappingError("请选择有效的数据格式。")

        date = str(form["date_col"] or "").strip()

        if not date:
            raise MappingError("必须选择日期列！")

        if date not in self.columns:
            raise MappingError("选择的日期列已不存在，请刷新列名。")

        if self.multi:
            selected = set(form["load_list"])

            loads = [
                c for c in self.columns if c in selected
            ]

            if not loads:
                raise MappingError(
                    "宽表/示数表格式必须至少勾选一个负荷列！"
                )

            time = None

        else:
            load = str(form["load_col"] or "").strip()

            if not load:
                raise MappingError("必须选择负荷列！")

            if load not in self.columns:
                raise MappingError("选择的负荷列已不存在，请刷新列名。")

            loads = [load]
            time = str(form["time_col"] or "").strip() or None

        asset = str(form["asset_col"] or "").strip() or None

        for name in (time, asset):
            if name is not None and name not in self.columns:
                raise MappingError(f"列名已不存在：{name}")

        result = {
            "date_col": date,
            "time_col": time,
            "asset_col": asset,
            "load_col": loads,
            "format_type": fmt,
            "header_row": self.options["header_row"],
            "delimiter": (
                self.options["delimiter"] if is_csv else ","
            ),
            "convert_accumulated": (
                fmt == "accumulated"
                or (
                    fmt == "long"
                    and bool(form["long_acc"])
                )
            ),
        }

        if all_sheets:
            result["__apply_to_all_sheets"] = True
            result["__base_mapping"] = copy.deepcopy(result)

        if all_files:
            result["__apply_to_all_files"] = True

        return result


def pack_mapping_reply(sheet, mapping, encoding="auto"):
    """Runner 应答协议集中适配点。

    mapping 内部保留旧 MappingDialog.result 的字段口径。
    encoding 独立传递，不污染旧映射字段。
    """

    return {
        "sheet": sheet,
        "mapping": copy.deepcopy(mapping),
        "encoding": encoding,
        "apply_all_sheets": bool(
            mapping.get("__apply_to_all_sheets")
        ),
        "apply_all_files": bool(
            mapping.get("__apply_to_all_files")
        ),
    }

```
