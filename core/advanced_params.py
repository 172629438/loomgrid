# -*- coding: utf-8 -*-
"""高级模式（advanced mode）参数注册表。

背景：程序里有一批「写死」的工程/经济参数（推荐功率系数、变压器功率因数、
增值税率、运维费率、所得税、残值率、寿命上限、更换成本比例、DOD/效率…）。
默认行为保持现状；在设置里打开高级模式后，用户可以逐项自定义，并持久化到
column_mapping_config.json 的 app_settings（advanced_mode / advanced_params）。

读取口径：
    get_param(name) —— 高级模式开启且该项有覆盖 → 覆盖值；否则 → 默认值。
    is_overridden(name) —— 该项当前是否处于覆盖生效状态（UltraAPI 用）。

写入口径：
    set_advanced_enabled(on) / set_param(name, value) / reset_param(name) /
    reset_all_params()  —— 走 services.config.Config().set_app(...) 落盘。
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ParamSpec:
    name: str
    default: float
    lo: float
    hi: float
    label: str
    group: str
    unit: str = ""
    desc: str = ""
    integer: bool = False


def _spec(name, default, lo, hi, label, group, unit="", desc="", integer=False):
    return ParamSpec(name, default, lo, hi, label, group, unit, desc, integer)


_PARAM_LIST = (
    # ---- 容量与推荐 ----
    _spec("CAP_PEAK_VALLEY_RATIO", 0.70, 0.05, 1.0, "峰谷差覆盖比例", "容量与推荐",
          desc="推荐功率 = 可削减峰谷差 × 本比例"),
    _spec("CAP_MIN_POWER_KW", 50.0, 0.0, 100000.0, "最小推荐功率", "容量与推荐", "kW"),
    _spec("CAP_MAX_POWER_KW", 1000.0, 1.0, 1000000.0, "最大推荐功率", "容量与推荐", "kW"),
    _spec("XFMR_POWER_FACTOR", 0.90, 0.1, 1.0, "变压器功率因数", "容量与推荐",
          desc="充电功率上限 = 变压器容量 × 本系数"),
    _spec("DQ_HEALTH_ABORT_THRESHOLD", 60.0, 0.0, 100.0, "数据健康分中止阈值", "容量与推荐", "分"),
    _spec("CAP_DAYS_PER_YEAR", 330, 1, 366, "年运行天数", "容量与推荐", "天", integer=True),
    _spec("BESS_DOD_DEFAULT", 0.90, 0.1, 1.0, "默认放电深度 DOD", "容量与推荐"),
    _spec("BESS_SOC_MIN", 0.05, 0.0, 0.5, "SOC 下限", "容量与推荐"),
    _spec("BESS_SOC_MAX", 0.95, 0.5, 1.0, "SOC 上限", "容量与推荐"),
    # ---- 效率 ----
    _spec("BESS_EFF_CH", 0.95, 0.5, 1.0, "充电效率（单边）", "效率"),
    _spec("BESS_EFF_DIS", 0.95, 0.5, 1.0, "放电效率（单边）", "效率"),
    _spec("BESS_EFF_RT", 0.93, 0.5, 1.0, "往返效率（充×放）", "效率"),
    # ---- 经济参数 ----
    _spec("ECON_SYSTEM_COST_PER_KWH", 750.0, 0.0, 100000.0, "默认系统单价", "经济参数", "元/kWh"),
    _spec("ECON_VAT_RATE", 0.065, 0.0, 0.5, "增值税率", "经济参数"),
    _spec("ECON_OM_RATE", 0.025, 0.0, 0.5, "年运维费率", "经济参数",
          desc="年 O&M = 系统投资 × 本费率"),
    _spec("ECON_INCOME_TAX_RATE", 0.25, 0.0, 0.8, "所得税率", "经济参数"),
    _spec("ECON_SALVAGE_RATE", 0.05, 0.0, 0.5, "残值率", "经济参数"),
    _spec("ECON_CALENDAR_LIFE_MAX", 15, 1, 50, "电池日历寿命上限", "经济参数", "年", integer=True),
    _spec("ECON_REPLACEMENT_COST_RATIO", 0.4, 0.0, 2.0, "更换成本比例", "经济参数",
          desc="更换年扣减 = 系统投资 × 本比例"),
    _spec("ECON_RATED_CYCLE_LIFE", 6000, 100, 100000, "额定循环寿命", "经济参数", "次", integer=True),
    _spec("CAP_PEAK_DURATION_H", 5.0, 0.5, 24.0, "容量电价峰值时长", "经济参数", "h",
          desc="114 号文容量电价：全年最长净负荷高峰持续小时数"),
    _spec("DR_DEFAULT_PRICE", 2.0, 0.0, 100.0, "需求响应默认单价", "经济参数", "元/kWh"),
    # ---- 性能与缓存 ----
    _spec("MILP_TIMEOUT_S", 60, 5, 3600, "MILP 求解超时", "性能与缓存", "s", integer=True),
    _spec("MILP_CACHE_MAX", 32, 1, 1024, "MILP 结果缓存条数", "性能与缓存", integer=True),
    _spec("COMPUTE_CACHE_MAX", 64, 1, 4096, "计算缓存条数", "性能与缓存", integer=True),
    # ---- 数据与告警 ----
    _spec("TARIFF_DB_STALE_DAYS", 180, 1, 3650, "电价库过期天数（硬门禁）", "数据与告警", "天", integer=True),
    _spec("TARIFF_DB_UPDATE_INTERVAL_DAYS", 90, 1, 3650, "电价库提醒天数（软提醒）", "数据与告警", "天", integer=True),
    # ---- 统计拟合 ----
    _spec("CURVE_MIN_DAYS_CLUSTER", 9, 1, 365, "聚类最少天数", "统计拟合", "天", integer=True),
    _spec("CURVE_MIN_DAYS_GMM", 15, 1, 365, "GMM 最少天数", "统计拟合", "天", integer=True),
    _spec("CURVE_MIN_DAYS_PERCENTILE", 5, 1, 365, "分位数包络最少天数", "统计拟合", "天", integer=True),
    # ---- 四目标对比（pareto） ----
    _spec("PARETO_DISCOUNT_RATE", 0.06, 0.0, 0.5, "四目标对比折现率", "方案对比"),
    _spec("PARETO_LIFECYCLE_YEARS", 25, 1, 50, "四目标对比周期", "方案对比", "年", integer=True),
    _spec("PARETO_DEGRADATION", 0.02, 0.0, 0.5, "四目标对比年衰减", "方案对比"),
    # ---- 预测与需量 ----
    _spec("FORECAST_HORIZON_HOURS", 168, 1, 720, "预测时长", "预测与需量", "h", integer=True),
    _spec("FORECAST_HISTORY_DAYS", 60, 7, 365, "预测历史天数", "预测与需量", "天", integer=True),
    _spec("FORECAST_FREQ_MINUTES", 15, 5, 60, "预测步长", "预测与需量", "分钟", integer=True),
    _spec("DEMAND_WINDOW_MINUTES", 15, 5, 60, "需量滑窗时长", "预测与需量", "分钟", integer=True),
    # ---- Pro 端默认（DOD / 系统效率，百分数）----
    _spec("PRO_DOD_PCT", 95, 50, 100, "Pro 默认 DOD", "Pro 端默认", "%", integer=True),
    _spec("PRO_SYS_EFF_PCT", 93, 80, 100, "Pro 默认系统效率（往返）", "Pro 端默认", "%", integer=True),
)

PARAM_SPECS: dict[str, ParamSpec] = {s.name: s for s in _PARAM_LIST}


class AdvancedParamError(ValueError):
    """高级参数非法（未知名称/非数值/越界）。"""


def _coerce(spec: ParamSpec, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise AdvancedParamError(f"{spec.label}: 需要数值")
    v = float(value)
    if not math.isfinite(v):
        raise AdvancedParamError(f"{spec.label}: 必须是有限数值")
    if not (spec.lo <= v <= spec.hi):
        raise AdvancedParamError(f"{spec.label}: 必须在 {spec.lo}~{spec.hi} 之间")
    if spec.integer:
        if v != int(v):
            raise AdvancedParamError(f"{spec.label}: 必须是整数")
        return int(v)
    return v


def _store_path() -> str:
    env = os.environ.get("LGM_ADVANCED_PARAMS_FILE")
    if env:
        return env
    try:
        from services.config import Config
        return str(Config.FILE)
    except Exception:
        return os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "column_mapping_config.json",
        )


_CACHE: dict = {"key": None, "state": None}


def _sanitize(raw):
    out: dict = {}
    if not isinstance(raw, dict):
        return out
    for name, value in raw.items():
        spec = PARAM_SPECS.get(name)
        if spec is None:
            continue
        try:
            out[name] = _coerce(spec, value)
        except AdvancedParamError:
            continue
    return out


def _read_state():
    path = _store_path()
    try:
        st = os.stat(path)
        key = (path, st.st_mtime_ns, st.st_size)
    except OSError:
        key = (path, None, None)
    if _CACHE["key"] == key and _CACHE["state"] is not None:
        return _CACHE["state"]
    state = {"mode": False, "overrides": {}, "eff_convention": "rte"}
    if key[1] is not None:
        try:
            with open(path, encoding="utf-8") as fh:
                raw = json.load(fh)
            app = raw.get("app_settings") if isinstance(raw, dict) else None
            if isinstance(app, dict):
                state = {
                    "mode": bool(app.get("advanced_mode", False)),
                    "overrides": _sanitize(app.get("advanced_params")),
                    # v3.2.31fix: 效率口径共存 —— rte（默认，系统效率=往返，单边=√eff）/ oneway（旧单次因子）。
                    "eff_convention": ("oneway" if str(app.get("eff_convention", "rte")).lower()
                                       in ("oneway", "single", "factor") else "rte"),
                }
        except Exception:
            state = {"mode": False, "overrides": {}, "eff_convention": "rte"}
    _CACHE["key"] = key
    _CACHE["state"] = state
    return state


def _write_state(mode: bool, overrides: dict, eff_convention: str | None = None):
    if eff_convention is None:
        eff_convention = str(_read_state().get("eff_convention", "rte"))
    # 测试/隔离：LGM_ADVANCED_PARAMS_FILE 指向独立 JSON（与 _read_state 的路径一致）。
    env = os.environ.get("LGM_ADVANCED_PARAMS_FILE")
    if env:
        raw = {}
        if os.path.exists(env):
            try:
                with open(env, encoding="utf-8") as fh:
                    raw = json.load(fh)
            except Exception:
                raw = {}
        if not isinstance(raw, dict):
            raw = {}
        app = raw.get("app_settings")
        if not isinstance(app, dict):
            app = {}
            raw["app_settings"] = app
        app["advanced_mode"] = bool(mode)
        app["advanced_params"] = dict(overrides)
        app["eff_convention"] = eff_convention
        os.makedirs(os.path.dirname(os.path.abspath(env)), exist_ok=True)
        with open(env, "w", encoding="utf-8") as fh:
            json.dump(raw, fh, ensure_ascii=False, indent=2)
        _CACHE["key"] = None
        _CACHE["state"] = None
        return
    try:
        from services.config import Config
    except Exception as exc:
        raise AdvancedParamError(f"配置服务不可用: {exc}")
    cfg = Config()
    cfg.set_app("advanced_mode", bool(mode))
    cfg.set_app("advanced_params", dict(overrides))
    cfg.set_app("eff_convention", eff_convention)
    _CACHE["key"] = None
    _CACHE["state"] = None


EFF_CONVENTIONS = ("rte", "oneway")


def get_eff_convention() -> str:
    """系统效率口径：rte（默认：系统效率=往返 RTE，单边=sqrt(eff)）/ oneway（旧单次因子，单边=eff）。"""
    return str(_read_state().get("eff_convention", "rte"))


def set_eff_convention(name: str) -> str:
    n = str(name or "").strip().lower()
    if n in ("single", "oneway", "factor"):
        n = "oneway"
    elif n in ("", "rte", "roundtrip", "round_trip"):
        n = "rte"
    else:
        raise AdvancedParamError(f"未知效率口径: {name}")
    st = _read_state()
    _write_state(bool(st["mode"]), dict(st["overrides"]), eff_convention=n)
    return n


def one_way_from_system(eff) -> float:
    """系统效率(0~1) → 单边效率。rte：sqrt(eff)；oneway：eff。非法输入按 0 处理。"""
    try:
        e = float(eff)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(e):
        return 0.0
    e = max(0.0, min(1.0, e))
    if get_eff_convention() == "oneway":
        return e
    return math.sqrt(e)


def advanced_enabled() -> bool:
    return bool(_read_state()["mode"])


def set_advanced_enabled(on: bool) -> None:
    st = _read_state()
    _write_state(bool(on), dict(st["overrides"]))


def get_overrides() -> dict:
    return dict(_read_state()["overrides"])


def get_param(name: str):
    spec = PARAM_SPECS.get(name)
    if spec is None:
        raise KeyError(name)
    st = _read_state()
    if st["mode"] and name in st["overrides"]:
        return st["overrides"][name]
    return spec.default


def is_overridden(name: str) -> bool:
    st = _read_state()
    return bool(st["mode"]) and name in st["overrides"]


def set_param(name: str, value):
    spec = PARAM_SPECS.get(name)
    if spec is None:
        raise AdvancedParamError(f"未知高级参数: {name}")
    v = _coerce(spec, value)
    st = _read_state()
    overrides = dict(st["overrides"])
    overrides[name] = v
    _write_state(bool(st["mode"]), overrides)
    return v


def reset_param(name: str) -> None:
    st = _read_state()
    overrides = dict(st["overrides"])
    if overrides.pop(name, None) is not None:
        _write_state(bool(st["mode"]), overrides)


def reset_all_params() -> None:
    st = _read_state()
    _write_state(bool(st["mode"]), {})


def params_view() -> list:
    st = _read_state()
    out = []
    for spec in _PARAM_LIST:
        overridden = bool(st["mode"] and spec.name in st["overrides"])
        value = st["overrides"][spec.name] if overridden else spec.default
        out.append({
            "name": spec.name,
            "label": spec.label,
            "group": spec.group,
            "unit": spec.unit,
            "desc": spec.desc,
            "min": spec.lo,
            "max": spec.hi,
            "default": spec.default,
            "value": value,
            "overridden": overridden,
        })
    return out


def reset_cache() -> None:
    """测试用：清掉 mtime 缓存，强制下次重读磁盘。"""
    _CACHE["key"] = None
    _CACHE["state"] = None
