# -*- coding: utf-8 -*-
"""不确定性分析（v3.2.12）：tornado 单因子敏感 + Monte Carlo 区间。

用法：给一个「参数字典 → 一个可比较的数」的 evaluate 函数（比如用 optimal_dispatch_lp 的
revenue 当目标），就能得到：

    tornado(base_kwargs, vary={'buy_price_scale': (0.8, 1.2), ...}, evaluate=fn)
        → 每个参数 ± 变动时的输出、按影响大小排序

    monte_carlo(base_kwargs, dists={'buy_price_scale': ('uniform', 0.8, 1.2)}, evaluate=fn, n=1000)
        → 输出分布：mean / std / P10 / P50 / P90

不依赖 numpy.random 以外的任何东西；种子固定可复现。
"""
from __future__ import annotations

import numpy as np


def tornado(base_kwargs: dict, vary: dict, evaluate) -> dict:
    """单因子敏感（tornado）。

    Args:
        base_kwargs: 基准参数字典（会被拷贝，不原地改）
        vary: {参数名: (low, high)} —— 每个参数只动它、其余保持基准
        evaluate: callable(dict) -> float

    Returns:
        {'base': 基准输出,
         'rows': [{'name', 'low', 'high', 'low_out', 'high_out', 'span'}, ...] | 按 span 降序}
    """
    base_out = float(evaluate(dict(base_kwargs)))
    rows = []
    for k, (lo, hi) in vary.items():
        kw = dict(base_kwargs)
        kw[k] = lo
        ol = float(evaluate(kw))
        kw = dict(base_kwargs)
        kw[k] = hi
        oh = float(evaluate(kw))
        rows.append({'name': k, 'low': lo, 'high': hi, 'low_out': ol,
                     'high_out': oh, 'span': abs(oh - ol)})
    rows.sort(key=lambda r: r['span'], reverse=True)
    return {'base': base_out, 'rows': rows}


def monte_carlo(base_kwargs: dict, dists: dict, evaluate, n: int = 1000,
                seed: int = 42, percentiles=(10, 50, 90)) -> dict:
    """Monte Carlo：按分布抽样参数，统计输出区间。

    dists 的值三选一：
        ('uniform', lo, hi)    均匀分布
        ('normal', mu, sigma)  正态分布
        (lo, hi)               同上 uniform（简写）

    Returns:
        {'n', 'mean', 'std', 'p10'/'p50'/'p90'（按 percentiles）, 'samples': ndarray}
    """
    rng = np.random.RandomState(seed)
    outs: np.ndarray = np.empty(n, dtype=float)
    for i in range(n):
        kw = dict(base_kwargs)
        for k, spec in dists.items():
            if len(spec) == 3 and spec[0] == 'uniform':
                kw[k] = float(rng.uniform(spec[1], spec[2]))
            elif len(spec) == 3 and spec[0] == 'normal':
                kw[k] = float(rng.normal(spec[1], spec[2]))
            elif len(spec) == 2 and not isinstance(spec[0], str):
                kw[k] = float(rng.uniform(spec[0], spec[1]))
            else:
                raise ValueError(f"不认识的分布规格: {k}={spec!r}（用 ('uniform',lo,hi) / ('normal',mu,sd) / (lo,hi)）")
        outs[i] = float(evaluate(kw))
    out = {'n': int(n), 'mean': float(outs.mean()), 'std': float(outs.std()),
           'samples': outs}
    for p in percentiles:
        out[f'p{int(p)}'] = float(np.percentile(outs, p))
    return out
