# -*- coding: utf-8 -*-
"""
数据契约（ADR-0001 §D3）。

旧 Fusion 用 25+ 字段的 dict 口口相传（PreviewDialog.result / ExportConfirmDialog 返回）；
这里把「开始处理」的入参钉成 RunSpec，跨线程/跨层只传这个形状。
预览 / 导出确认的答复仍是 dict（由 bridge/app.py 的 _auto_reply 与 QML 端构造，
字段见 pipeline/stages.default_preview_settings）。

v0.6.1 P-06：删除了从未被引用的 PreviewSettings / ExportDecision 两个过期 dataclass
（字段与现网 dict 已不一致，留着只会误导读者）。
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
    midnight_24_belongs_to: str = 'auto'   # K5：口径共存（app 层由 resolve_conventions 注入；auto = 旧行为）
