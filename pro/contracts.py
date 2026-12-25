# -*- coding: utf-8 -*-
"""Pro 的数据契约（ADR-0001 §D3）。

旧 Fusion 用 25+ 字段的 dict 口口相传（PreviewDialog.result / ExportConfirmDialog 返回），
Pro 把这些形状钉成类型；跨线程/跨层只传这些形状。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# —— 请求-应答的 kind（ADR-0001 §D4）——
KIND_MAPPING = 'mapping'
KIND_PREVIEW = 'preview'
KIND_EXPORT_CONFIRM = 'export_confirm'


@dataclass
class RunSpec:
    """一次「开始处理」的全部入参（对应旧 ProcessingThread.__init__ 的形参 + 配置缺省）。"""
    files: List[str] = field(default_factory=list)
    output_dir: str = ''
    csv_encoding: str = 'auto'
    header_row: int = 0
    delimiter: str = ','
    auto_mapping: bool = True          # v0.1：智能识别直接出映射，不弹映射框
    mappings: Optional[Dict[str, Any]] = None   # 显式映射（对拍/无头用）: {fp: {'sheets': {sheet: mapping}}}
    use_mapping_dialog: bool = False   # True：逐文件问 QML 映射对话框（GUI 用）
    quick_mode: bool = False           # True：跳过预览对话框（仍走导出确认）—— 快速模式
    # 「重试失败项」：上一次 Runner.build 的 retry_context（直接进生成，跳过 map/scan/preview）
    retry_context: Optional[Dict[str, Any]] = None


@dataclass
class PreviewSettings:
    """预览对话框的答复形状（对应旧 PreviewDialog 的 result dict 里的核心字段）。"""
    selected_indices: List[int] = field(default_factory=list)
    global_multiplier: float = 1.0
    per_group_multiplier: Dict[int, float] = field(default_factory=dict)
    per_group_billing: Dict[int, Any] = field(default_factory=dict)
    billing_dict: Dict[int, Any] = field(default_factory=dict)
    title_template: str = '{table_no}_{year_month}_负荷曲线'
    filename_template: str = '{table_no}_{year_month}_负荷曲线'
    output_dir: str = ''
    classify_by_asset: bool = False
    highlight_flags: Dict[int, bool] = field(default_factory=dict)
    show_daily: bool = True
    show_avg: bool = True
    show_max_demand: bool = False
    highlight_mode: str = 'none'
    show_weekend_bg: bool = False
    legend_position: str = 'right'
    mark_anomalies: bool = False
    dark_theme: bool = False


@dataclass
class ExportDecision:
    """导出确认的答复（对应旧 ExportConfirmDialog._on_accept 的返回）。"""
    indices: List[int] = field(default_factory=list)
    multipliers: Dict[int, float] = field(default_factory=dict)
    billings: Dict[int, Any] = field(default_factory=dict)
    highlight_flags: Dict[int, bool] = field(default_factory=dict)
    output_dir: Optional[str] = None
