# -*- coding: utf-8 -*-
"""让 Pro Max 的 DataProvider 走 Ultra 的 `_parse_long_to_standard`（会诊 §9.4-1 的 (a) 方案）。

原因：Ultra 的 `_convert_accumulated_to_power` 是 `diff().shift(-1)` 口径（96 点），
core 的示数转换是 95 点。长表示数这条路径（A1 场景）要按 Ultra 的口径，否则
扫描摘要与 DataProvider 取到的 load_array 会对不上。

做法：包一层签名适配（Ultra 版多返回一个 conversion_failed，且不收 fallback_asset），
再把 `services.provider._parse_long_to_standard` 换成它。只影响 Pro Max 进程
（parity_pro.py 不 import pro_max → 不影响 Pro/Fusion 侧）。
"""
from __future__ import annotations

import services.provider as _provider
from pro_max.plot.ultra_ingest import _parse_long_to_standard as _ultra_parse


def _parse_long_to_standard(sub_df, date_col, time_col, load_col, multiplier=1.0,
                            asset_col=None, cancel_event=None, convert_accumulated=False,
                            fallback_asset=None, midnight_24_belongs_to='auto'):
    df_clean, ratio, _conversion_failed = _ultra_parse(
        sub_df, date_col, time_col, load_col, multiplier, asset_col,
        cancel_event, convert_accumulated,
        midnight_24_belongs_to=midnight_24_belongs_to)
    return df_clean, ratio


def install():
    _provider._parse_long_to_standard = _parse_long_to_standard
