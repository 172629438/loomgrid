# -*- coding: utf-8 -*-
"""补测：pro_max/imaging/performance.py —— CPU 掩码解析/绑核估算、GPU 分类与 wmic 解析、启动性能入口。"""
from __future__ import annotations

import struct


def _record(size, typ=0, ident=0, group=0, logical=0, eff=1):
    return struct.pack("<IIIHBBBBB", size, typ, ident, group, logical, 0, 0, 0, eff)


def test_performance_mask_parses_cpu_set_records():
    from pro_max.imaging.performance import _performance_mask

    rec_a = _record(19, logical=2, eff=1)            # group 0、高效核 → bit 2
    rec_b = _record(19, logical=3, eff=0)            # 非高效核 → 不计
    rec_c = _record(19, group=1, logical=4, eff=1)   # 其他 group → 不计
    rec_d = _record(20, typ=1, logical=5, eff=1)     # type != 0 → 不计
    assert _performance_mask(rec_a + rec_b + rec_c + rec_d) == 1 << 2
    assert _performance_mask(_record(19, logical=200, eff=1), pointer_bits=64) == 0
    assert _performance_mask(b"") == 0
    assert _performance_mask(struct.pack("<II", 4, 0) + rec_a) == 0   # size 非法 → 停止
    assert _performance_mask(rec_a + b"\x13\x00\x00\x00") == 1 << 2   # 截断 → 保留前项


def test_estimated_core_mask_bounds():
    from pro_max.imaging.performance import _estimated_core_mask

    assert _estimated_core_mask(16) == (1 << 9) - 1      # int(16*0.6)=9
    assert _estimated_core_mask(8) == (1 << 4) - 1       # 至少 4 个
    assert _estimated_core_mask(7) == 0                  # 少于 8 个逻辑核不推算
    assert _estimated_core_mask(6, pointer_bits=64) == 0
    assert _estimated_core_mask(256, pointer_bits=64) == 0   # 超过位宽
    assert _estimated_core_mask(16, pointer_bits=4) == 0


def test_classify_gpu_names_discrete_integrated_and_mixed():
    from pro_max.imaging.performance import _classify_gpu_names

    ok, names = _classify_gpu_names(["Intel(R) UHD Graphics 630"])
    assert ok is False and names == ["Intel(R) UHD Graphics 630"]
    ok, names = _classify_gpu_names(["NVIDIA GeForce RTX 4060", "Intel(R) UHD Graphics 630"])
    assert ok is True and names == ["NVIDIA GeForce RTX 4060"]
    ok, names = _classify_gpu_names(["AMD Radeon RX 7800 XT"])
    assert ok is True and names == ["AMD Radeon RX 7800 XT"]
    ok, names = _classify_gpu_names(["GPU A", "GPU B"])
    assert ok is True and names == ["GPU A", "GPU B"]
    ok, names = _classify_gpu_names(["  Intel(R) HD Graphics  ", "Intel(R) HD Graphics", ""])
    assert ok is False and names == ["Intel(R) HD Graphics"]


def test_parse_wmic_names_both_formats():
    from pro_max.imaging.performance import _parse_wmic_names

    csv_out = "Node,Name\r\nPC,\"NVIDIA GeForce RTX 4060\"\r\nPC,\"Intel(R) UHD Graphics 630\"\r\n"
    assert _parse_wmic_names(csv_out, csv_mode=True) == [
        "NVIDIA GeForce RTX 4060", "Intel(R) UHD Graphics 630",
    ]
    plain = "\ufeffName\r\nNVIDIA GeForce RTX 4060\r\nNVIDIA GeForce RTX 4060\r\n\r\n"
    assert _parse_wmic_names(plain, csv_mode=False) == ["NVIDIA GeForce RTX 4060"]
    assert _parse_wmic_names("", csv_mode=True) == []
    assert _parse_wmic_names("", csv_mode=False) == []


def test_limit_math_threads_sets_all_env_keys(monkeypatch):
    import os

    from pro_max.imaging.performance import THREAD_ENV_KEYS, limit_math_threads

    for key in THREAD_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    limit_math_threads()
    for key in THREAD_ENV_KEYS:
        assert os.environ[key] == "1"


def test_configure_startup_performance_wires_both_policies(monkeypatch):
    import pro_max.imaging.performance as perf

    calls = []
    monkeypatch.setattr(perf, "_win_boost_process_performance", lambda opts=None: calls.append(("cpu", opts)))
    monkeypatch.setattr(perf, "_enable_discrete_gpu_rendering", lambda opts=None: (True, "RTX 4060"))
    cpu = perf.CpuPerformanceOptions(enabled=False)
    gpu = perf.GpuPerformanceOptions(enabled=False)
    ok, msg = perf.configure_startup_performance(cpu=cpu, gpu=gpu)
    assert (ok, msg) == (True, "RTX 4060")
    assert calls == [("cpu", cpu)]

    def boom(opts=None):
        raise RuntimeError("gpu boom")

    monkeypatch.setattr(perf, "_enable_discrete_gpu_rendering", boom)
    ok, msg = perf.configure_startup_performance()
    assert ok is False and msg == "使用默认渲染"
