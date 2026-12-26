# -*- coding: utf-8 -*-
"""文件名与标题生成、字符串清洗。

本模块从 Fusion v2.3.9 单文件原样搬出，函数体一字未改。

注意 _sanitize_name 的两层防护：
  1. _CLEAN_RE（控制字符）—— 来自 core.timegrid
  2. _PATH_ILLEGAL_CHARS_RE + Windows 保留设备名 —— 本模块内
两层都不能省：第一层防日志/报告被控制字符打断，第二层防写盘失败。
"""
from __future__ import annotations

import logging
import os
import re

log = logging.getLogger(__name__)

from core.timegrid import _CLEAN_RE, _clean_plot
from core.timegrid import _clean_series  # noqa: F401  （已归位到 core，此处保留兼容旧引用）

__all__ = ["_sanitize_name", "generate_filename",
           "generate_default_title", "parse_title_template"]


MAX_FILENAME_LEN = 50


MAX_FILENAME_ATTEMPTS = 1000


_PATH_ILLEGAL_CHARS_RE = re.compile(r'[<>:"/\\|?*]')


_PATH_DOT_RE = re.compile(r'\.{2,}')


_WINDOWS_RESERVED_NAMES = {
    'CON', 'PRN', 'AUX', 'NUL', 'CONIN$', 'CONOUT$',
    'COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8', 'COM9',
    'LPT1', 'LPT2', 'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9',
    'COM¹', 'COM²', 'COM³', 'LPT¹', 'LPT²', 'LPT³',
}


def _sanitize_name(s, max_len=MAX_FILENAME_LEN):
    if max_len < 1:
        raise ValueError("文件名最大长度必须大于0")

    if not s:
        s = "未命名"
    s = _CLEAN_RE.sub('', str(s)).strip()
    s = _PATH_ILLEGAL_CHARS_RE.sub('_', s)
    s = _PATH_DOT_RE.sub('_', s)
    s = s.lstrip('. ').rstrip('. ') or "未命名"

    if len(s) > max_len:
        # ASCII 的三个尾点在 Windows 下可能被规范化掉。
        # 使用单字符省略号，同时严格满足 max_len。
        if max_len >= 2:
            s = s[:max_len - 1].rstrip('. ') + '…'
        else:
            s = s[:max_len]

    # Windows 设备名以第一个点为界，不能只剥离最后一层扩展名。
    # 截断之后再检查，避免短长度配置产生新的保留名。
    base, dot, rest = s.partition('.')
    base = base.rstrip(' ')
    if base.upper() in _WINDOWS_RESERVED_NAMES:
        if len(base) < max_len:
            s = (base + '_' + dot + rest)[:max_len]
        else:
            s = ('_' + s)[:max_len]

    return s.rstrip('. ') or "未命名"[:max_len]


def generate_filename(template, ctx, ext='.png'):
    raw = parse_title_template(template, ctx)
    return _sanitize_name(raw) + ext


def generate_default_title(ctx):
    parts = []
    if ctx.get('table_no'):
        parts.append(f"表号{ctx['table_no']}")
    if ctx.get('asset'):
        parts.append(str(ctx['asset']))
    parts.append(ctx.get('year_month',''))
    return '_'.join(parts)


def parse_title_template(template, ctx):
    for k,v in {'year_month':ctx.get('year_month',''),'table_no':ctx.get('table_no',''),
                'asset':ctx.get('asset',''),'sheet':ctx.get('sheet','')}.items():
        template = template.replace(f'{{{k}}}',str(v))
    return _clean_plot(template.strip())

