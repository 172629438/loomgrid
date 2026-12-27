# -*- coding: utf-8 -*-
"""Pro Max 的 Ultra 口径长表解析器（会诊 §9.4-1 的 (a) 方案）。

原因：Ultra 的 `_convert_accumulated_to_power` 是 `diff().shift(-1)` 口径（96 点），
core 的示数转换是 95 点。长表示数这条路径（A1 场景）要按 Ultra 的口径，否则
扫描摘要与 DataProvider 取到的 load_array 会对不上。

做法：包一层签名适配（Ultra 版多返回一个 conversion_failed，且不收 fallback_asset），
由 Pro Max 的 runner / headless / _scan_health 在构造 DataProvider 时通过
``long_parser=`` 按实例注入。**不再修改 services.provider 的模块全局**，
同进程里 Pro/Fusion 的 DataProvider 仍走 core 口径。
"""
from __future__ import annotations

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
    """已废弃：保留仅为了兼容旧调用，不再做全局 monkeypatch。"""
    return None


def get_parser():
    """返回可注入 DataProvider(long_parser=...) 的 Ultra 口径解析器。"""
    return _parse_long_to_standard
