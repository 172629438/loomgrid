# -*- coding: utf-8 -*-
"""预览图渲染 —— 照抄 Fusion 的 PreviewRenderTask.run（2793-2869），只是不碰 Qt。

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
    from plotting.curves import _draw_curves_core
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
            _draw_curves_core(ax, data['date_labels'], load_array, data['time_labels'],
                              title, opts_dict, billing, periods)
            fig.tight_layout()
            buf = io.BytesIO()
            fig.savefig(buf, format='png', dpi=100)
            return buf.getvalue()
        finally:
            plt.close(fig)
