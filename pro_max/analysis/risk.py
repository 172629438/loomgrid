"""风险分析：复用公共 Monte Carlo / Tornado，保留旧版逐参数扫描。

run_monte_carlo 照 Ultra v3.2.10 30230-30338 的语义（PI10/P50/P90、亏损概率、
低于 8% IRR 基准概率、取消/进度回调），只去掉了 QApplication.processEvents ——
分析层不许 import PySide6。
"""

from __future__ import annotations

import logging

import numpy as np

from algorithms.sensitivity import monte_carlo, tornado


log = logging.getLogger(__name__)


def run_monte_carlo(
    base_econ_fn,
    param_uncertainties,
    n_simulations=1000,
    seed=42,
    cancel_event=None,
    progress_callback=None,
):
    rng = np.random.RandomState(seed)
    irr_arr = np.full(n_simulations, np.nan)
    npv_arr = np.full(n_simulations, np.nan)
    payback_arr = np.full(n_simulations, np.nan)
    failed_count = 0
    samples = {}

    for param, spec in param_uncertainties.items():
        base_val = spec["base"]
        std_val = spec.get("std", base_val * 0.1)
        dist_type = spec.get("type", "normal")
        min_val = spec.get("min", -np.inf)
        max_val = spec.get("max", np.inf)
        low = spec.get("low", base_val * 0.8)
        high = spec.get("high", base_val * 1.2)

        if dist_type == "normal":
            vals = rng.normal(base_val, std_val, n_simulations)
        elif dist_type == "triangular":
            vals = rng.triangular(low, base_val, high, n_simulations)
        elif dist_type == "uniform":
            vals = rng.uniform(low, high, n_simulations)
        else:
            vals = rng.normal(base_val, std_val, n_simulations)
        vals = np.clip(vals, min_val, max_val)
        samples[param] = vals

    for i in range(n_simulations):
        if cancel_event and cancel_event.is_set():
            return {"error": "模拟已取消", "n_simulations": i, "cancelled": True}
        if progress_callback and i % 50 == 0:
            progress_callback(i, n_simulations)
        kwargs = {p: samples[p][i] for p in param_uncertainties}
        try:
            econ = base_econ_fn(**kwargs)
            # v3.2.5fix: 缺失指标不再用 0/99 当真实值参与统计（会把失败结果算成正常样本）
            _irr = econ.get("irr")
            _npv = econ.get("npv")
            _payback = econ.get("payback_years")
            irr_arr[i] = np.nan if _irr is None else _irr
            npv_arr[i] = np.nan if _npv is None else _npv
            payback_arr[i] = np.nan if _payback is None else _payback
        except Exception as _e:
            failed_count += 1
            log.debug("Monte Carlo 第%d次模拟失败: %s", i, _e)

    irr_valid = irr_arr[~np.isnan(irr_arr)]
    npv_valid = npv_arr[~np.isnan(npv_arr)]
    payback_valid = payback_arr[~np.isnan(payback_arr)]

    if len(irr_valid) == 0:
        return {"error": "所有模拟均失败", "failed_simulations": failed_count,
                "n_simulations": n_simulations}

    def _percentiles(arr):
        # inf（如 payback 十年不回本）不能进 np.percentile：inf-inf 得 nan，p50/p90/std 全变 NaN。
        arr = np.asarray(arr, dtype=float)
        arr = arr[np.isfinite(arr)]
        if len(arr) == 0:
            return {"p10": 0, "p50": 0, "p90": 0, "mean": 0, "std": 0, "n": 0}
        return {"p10": round(float(np.percentile(arr, 10)), 2),
                "p50": round(float(np.percentile(arr, 50)), 2),
                "p90": round(float(np.percentile(arr, 90)), 2),
                "mean": round(float(np.mean(arr)), 2),
                "std": round(float(np.std(arr)), 2),
                "n": int(len(arr))}

    result = {
        "irr": _percentiles(irr_valid),
        "npv": _percentiles(npv_valid),
        "payback": _percentiles(payback_valid),
        "loss_probability": round(float(np.mean(irr_valid <= 0)) * 100, 1),
        "below_benchmark_probability": round(float(np.mean(irr_valid <= 8.0)) * 100, 1),
        "n_simulations": n_simulations,
        "valid_simulations": len(irr_valid),
        "failed_simulations": failed_count,
        "samples": {"irr": irr_valid.tolist(), "npv": npv_valid.tolist(),
                    "payback": payback_valid.tolist()},
    }
    if failed_count > 0:
        log.warning("Monte Carlo: %d/%d 次模拟失败 (%.1f%%)",
                    failed_count, n_simulations, failed_count / n_simulations * 100)
    return result


def run_sensitivity_analysis(base_econ_fn, param_ranges):
    """返回 {param: [(value, irr, npv, payback_years), ...]}。"""
    results = {}

    for param, (low, high, steps) in param_ranges.items():
        sweep = []

        for value in np.linspace(low, high, steps):
            try:
                econ = base_econ_fn(**{param: value})
                sweep.append((
                    round(value, 3),
                    econ.get("irr"),
                    econ.get("npv"),
                    econ.get("payback_years"),
                ))
            except Exception as exc:
                log.debug(
                    "敏感性分析参数 %s=%.3f 计算失败: %s",
                    param,
                    value,
                    exc,
                )

        results[param] = sweep

    return results


__all__ = [
    "monte_carlo",
    "tornado",
    "run_monte_carlo",
    "run_sensitivity_analysis",
]
