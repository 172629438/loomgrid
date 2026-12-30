# -*- coding: utf-8 -*-
"""Pro Max 预览图渲染 —— 与导出共用同一渲染源（pro_max.plot.ultra_plot._draw_curves_core）。

以前预览走 plotting.curves（Fusion 口径）、导出走 ultra_plot（Ultra 口径）→ 预览与导出
可能不一致。现在 Pro Max 的预览缩略图与正式导出都走 Ultra 渲染栈，单一来源。

输入：GroupSummary + provider + PlotOptions + 倍率/账单/时段/标题模板
输出：PNG 字节（交给 PreviewImageProvider 上屏）
"""
from __future__ import annotations

import io

import numpy as np


def render_preview_png(summary, provider, plot_options, multiplier=1.0,
                       billing=None, periods=None, title_tpl=''):
    """把某个分组按给定参数画成 PNG 字节。失败抛异常（给调用方显示文案）。"""
    import matplotlib.pyplot as plt
    from pro_max.plot import ultra_plot
    from plotting.fonts import _get_cached_font
    from plotting.naming import parse_title_template, generate_default_title

    with plt.rc_context({'font.sans-serif': [_get_cached_font()], 'axes.unicode_minus': False}):
        data = provider.get_group_data(summary)
        if not data:
            raise ValueError(provider.get_load_error(summary) or '无数据')
        load_array = np.array(data['load_array']) * multiplier
        if load_array.ndim != 2 or load_array.size == 0:
            raise ValueError(f'数据形状异常 {load_array.shape}')

        opts_dict = plot_options.to_dict()
        fig, ax = plt.subplots(figsize=(10, 6), dpi=100)
        try:
            if plot_options.dark_theme:
                fig.patch.set_facecolor('#1e1e1e')
                ax.set_facecolor('#2e2e2e')
            ctx = {
                'year_month': data.get('month_str', ''),
                'table_no': data.get('table_no', ''),
                'asset': data.get('asset', ''),
                'sheet': data.get('sheet', ''),
            }
            title = parse_title_template(title_tpl, ctx) if title_tpl else generate_default_title(ctx)
            ultra_plot._draw_curves_core(ax, data['date_labels'], load_array, data['time_labels'],
                                         title, opts_dict, billing, periods)
            fig.tight_layout()
            buf = io.BytesIO()
            fig.savefig(buf, format='png', dpi=100)
            return buf.getvalue()
        finally:
            plt.close(fig)
