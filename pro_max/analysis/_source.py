"""Ultra 分析依赖适配。

不导入旧 GUI，不修改 sys.modules，不制造替代算法。
"""

from __future__ import annotations

from collections.abc import Mapping
from functools import lru_cache
from importlib import import_module
from types import ModuleType
from typing import Any


class MissingAnalysisDependency(LookupError):
    """分析依赖缺失，不能安全继续计算。"""


@lru_cache(maxsize=None)
def maybe_module(name: str) -> ModuleType | None:
    try:
        return import_module(name)
    except ModuleNotFoundError as exc:
        # 仅允许目标包自身缺失。
        # 模块内部依赖损坏不能伪装成“没有这个模块”。
        if exc.name == name or name.startswith(f"{exc.name}."):
            return None
        raise


@lru_cache(maxsize=None)
def algo(part: str) -> ModuleType:
    for prefix in ("loomgrid_algos", "algorithms"):
        mod = maybe_module(f"{prefix}.{part}")
        if mod is not None:
            return mod

    raise MissingAnalysisDependency(
        f"缺少算法模块 {part!r}，"
        f"请确认 loomgrid_algos 或 algorithms 的导入路径"
    )


_MISSING = object()


class UltraAPI:
    """集中解析 Ultra 已剥离的函数和工程常量。

    显式 sources 优先，适用于项目服务注入和单元测试。

    示例：
        api = UltraAPI(constants, diagnostics, tariff_service)
        api = UltraAPI({"_get_operating_days": lambda: 330})
    """

    _ALGO_MODULES = (
        "diagnostics",
        "periods",
        "spaces",
        "finance",
        "dispatch",
        "battery",
        "sensitivity",
        "pareto",
        "milp",
        "constants",
    )

    _SERVICE_MODULES = (
        "services.tou",
        "services.capacity",
    )

    # 2026-12-25：pro_max 自己的分析层模块（从 Ultra 搬过来的符号在这些模块里）。
    # 以前 _iter_sources 只看 algorithms.*/services.* → data_quality / tariff 里的
    # _classify_consumer_type / tariff_to_strategy … 找不到。
    _EXTRA_MODULES = (
        "pro_max.analysis.legacy_symbols",
        "pro_max.analysis.data_quality",
        "pro_max.analysis.tariff",
        "pro_max.analysis.tariff_data",
        "pro_max.analysis.extensions",
    )

    _ALIASES = {
        "_compute_data_health_score": ("compute_data_health_score",),
        "_classify_consumer_type": ("classify_consumer_type",),
        "_analyze_demand_characteristics": (
            "analyze_demand_characteristics",
        ),
        "_extreme_day_analysis": ("extreme_day_analysis",),
        "_decompose_load_trend": ("decompose_load_trend",),
        "_recommend_display_params": ("recommend_display_params",),
        "_get_operating_days": ("get_operating_days",),
        "_run_extensions": ("run_extensions",),
        "_infer_dt_minutes": ("infer_dt_minutes",),
    }

    def __init__(self, *sources: Any):
        self._sources = tuple(sources)
        self._resolved: dict[str, Any] = {}

    @staticmethod
    def _read(source: Any, names: tuple[str, ...]) -> Any:
        for name in names:
            if isinstance(source, Mapping):
                if name in source:
                    return source[name]
            else:
                value = getattr(source, name, _MISSING)
                if value is not _MISSING:
                    return value
        return _MISSING

    def _iter_sources(self):
        yield from self._sources

        for part in self._ALGO_MODULES:
            try:
                yield algo(part)
            except MissingAnalysisDependency:
                continue

        for name in self._SERVICE_MODULES:
            mod = maybe_module(name)
            if mod is not None:
                yield mod

        for name in self._EXTRA_MODULES:
            mod = maybe_module(name)
            if mod is not None:
                yield mod

    def get(self, name: str, default: Any = None) -> Any:
        # v3.2.31fix: 高级模式覆盖层——开了高级模式且该项被用户自定义时优先返回覆盖值。
        _ov = _advanced_override(name)
        if _ov is not _MISSING:
            return _ov
        if name in self._resolved:
            return self._resolved[name]

        names = (name, *self._ALIASES.get(name, ()))

        for source in self._iter_sources():
            value = self._read(source, names)
            if value is not _MISSING:
                self._resolved[name] = value
                return value

        return default

    def require(self, name: str) -> Any:
        value = self.get(name, _MISSING)

        if value is _MISSING:
            raise MissingAnalysisDependency(
                f"缺少 Ultra 分析依赖 {name!r}；"
                "请从现有算法/服务导出，或通过 UltraAPI 显式注入"
            )

        return value

    def missing(self, *names: str) -> list[str]:
        return [
            name for name in names
            if self.get(name, _MISSING) is _MISSING
        ]

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        return self.require(name)


def _advanced_override(name: str) -> Any:
    """高级模式覆盖值；未覆盖/未开高级模式/读配置失败 → _MISSING（回落默认解析）。"""
    try:
        from core import advanced_params as _ap
    except Exception:
        return _MISSING
    try:
        if _ap.is_overridden(name):
            return _ap.get_param(name)
    except Exception:
        return _MISSING
    return _MISSING


DEFAULT_API = UltraAPI()
