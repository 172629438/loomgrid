# -*- coding: utf-8 -*-
"""v3.2 统一计算缓存 + MILP 超时/缓存（Ultra 原样迁移）。

对应 Ultra v3.2.10 的六个「性能类 helper」（深对比审计 §3.1 记的 6 个未迁）：
_compute_cache_key / _get_or_compute / _invalidate_compute_cache /
_data_fingerprint / _run_milp_with_timeout / _cached_milp_solve。

与 Ultra 的差别只有一处：solve_milp_capacity 多了 dt 参数透传
（bridge_ultra_to_milp 的 datetime 只到日期，不传 dt 会撞等间隔检查）。
"""

from __future__ import annotations

import copy
import hashlib
import threading

import numpy as np

from core.advanced_params import get_param

# ── MILP 结果缓存 ──
_milp_cache: dict = {}
MILP_CACHE_MAX = 32
MILP_TIMEOUT_S = 60

# ── v3.2: 统一计算缓存层（跨按钮复用） ──
_compute_cache: dict = {}
COMPUTE_CACHE_MAX = 64


def _compute_cache_key(load_array: np.ndarray) -> str:
    """计算负荷数据的完整内容哈希键（shape + 全部元素字节）。

    v3.2 旧实现只取一位小数的 mean/std/min/max，形状相同、统计相近的两份
    不同负荷会碰撞并共享同一份 diagnose 报告。现在按数组内容精确哈希。"""
    arr = np.asarray(load_array, dtype=np.float64)
    h = hashlib.sha256()
    h.update(str(arr.shape).encode())
    h.update(np.ascontiguousarray(arr).tobytes())
    return h.hexdigest()[:12]


def _get_or_compute(cache_key: str, stage: str, compute_fn, force: bool = False):
    """统一调度：有缓存直接返回，无缓存计算并存入。"""
    if not force and cache_key in _compute_cache and stage in _compute_cache[cache_key]:
        return _compute_cache[cache_key][stage]
    result = compute_fn()
    if cache_key not in _compute_cache:
        # v3.2.31fix: 高级模式可自定义缓存条数（默认 64）。
        if len(_compute_cache) >= int(get_param("COMPUTE_CACHE_MAX")):
            _compute_cache.pop(next(iter(_compute_cache)))
        _compute_cache[cache_key] = {}
    _compute_cache[cache_key][stage] = result
    return result


def _invalidate_compute_cache():
    """清空计算缓存（数据变更时调用）。"""
    _compute_cache.clear()


def _data_fingerprint(df, config=None, dt=None) -> str:
    """数据指纹：shape + 列名 + MILP 依赖的全部输入列 + 全部 config 字段 + dt。

    v0.6.1：旧版只哈希 consume/produce 与 discount_rate/demand_limit/lifecycle/device 容量价，
    漏了 price/FiT/month/charge_sign、eta、soc_*、demands_price、更换周期与 dt ——
    同负荷换省份/换电价/改效率时缓存键不变，会直接复用旧结果。
    """
    h = hashlib.sha256()
    h.update(str(df.shape).encode())
    h.update(",".join(sorted(df.columns)).encode())
    h.update(f"dt={dt!r}".encode())
    for col in ["consume", "produce", "price", "FiT", "month", "charge_sign"]:
        if col in df.columns:
            try:
                vals = np.ascontiguousarray(
                    df[col].to_numpy(dtype=np.float64, copy=False)
                )
                h.update(vals.tobytes())
            except (TypeError, ValueError):
                h.update(",".join(map(str, df[col].tolist())).encode())
    if config is not None:
        for key in ("discount_rate", "demand_limit", "lifecycle", "soc_min",
                    "soc_max", "soc_initial", "device_count",
                    "pack_replace_months", "cell_replace_months"):
            h.update(f"{key}={getattr(config, key, None)!r}".encode())
        dp = getattr(config, "demands_price", None) or {}
        for k in sorted(dp, key=str):
            h.update(f"dp{k}={dp[k]!r}".encode())
        for d in (getattr(config, "devices", None) or []):
            h.update(
                f"dv{d.capacity},{d.max_c_rate},{d.price},"
                f"{getattr(d, 'eta_ch', 0.95)},{getattr(d, 'eta_dis', 0.95)}".encode()
            )
    return h.hexdigest()[:16]


def _milp_api():
    from .dispatch import algo

    return algo("milp")


def _run_milp_with_timeout(df, config, timeout_s=None, *, dt=None):
    """带超时的 MILP 求解：子线程求解，主线程等待，超时返回 timeout 状态。"""
    # v3.2.31fix: 超时默认值改在调用时解析（高级模式 MILP_TIMEOUT_S，缺省 60s）。
    if timeout_s is None:
        timeout_s = float(get_param("MILP_TIMEOUT_S"))
    m = _milp_api()
    result_holder = []
    exception_holder = []

    def _solve():
        try:
            result_holder.append(m.solve_milp_capacity(df, config, dt=dt, time_limit_s=timeout_s))
        except Exception as e:  # noqa: BLE001 - 原样透传给主线程
            exception_holder.append(e)

    t = threading.Thread(target=_solve, daemon=True)
    t.start()
    t.join(timeout=timeout_s)
    if t.is_alive():
        return m.MilpResult(status="timeout", solve_time_s=timeout_s)
    if exception_holder:
        raise exception_holder[0]
    return result_holder[0] if result_holder else m.MilpResult(status="error")


def _cached_milp_solve(df, config, *, dt=None):
    """带缓存的 MILP 求解：相同数据指纹直接返回缓存结果。"""
    fp = _data_fingerprint(df, config, dt=dt)
    if fp in _milp_cache:
        cached = _milp_cache[fp]
        # 缓存命中不能就地改 solve_time_s：同一对象会被多个调用方共享，改一次就永久变 0。
        # 返回浅拷贝，只把这一次的耗时标记为 0（P-opt：Ultra 原实现是就地写）。
        hit = copy.copy(cached)
        hit.solve_time_s = 0.0  # 缓存命中，耗时标记为 0
        return hit
    if len(_milp_cache) >= int(get_param("MILP_CACHE_MAX")):
        _milp_cache.pop(next(iter(_milp_cache)))
    result = _run_milp_with_timeout(df, config, dt=dt)
    if result.status in ("optimal", "feasible"):
        _milp_cache[fp] = result
    return result
