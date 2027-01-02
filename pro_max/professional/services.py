
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any, Callable

# v3.2.31fix（F-EFF-01）：默认「系统效率 93%」按往返效率定义 → 单边 = sqrt(0.93)。
_DEFAULT_ONE_WAY_EFF = math.sqrt(0.93)


def _default_eff() -> float:
    """系统效率 93% → 单边效率（按 eff_convention：rte=sqrt(0.93) / oneway=0.93）。"""
    try:
        from core.advanced_params import one_way_from_system
        return float(one_way_from_system(0.93))
    except Exception:
        return _DEFAULT_ONE_WAY_EFF


Service = Callable[..., Any]


class ServiceUnavailable(RuntimeError):
    """所需分析服务尚未接入。"""


@dataclass(slots=True)
class ProfessionalServices:
    """
    ProfessionalWindow 与 pro_max.analysis 之间的唯一适配边界。

    所有回调均须为普通 Python 服务：
    - 不读取 QObject
    - 不访问 QML
    - 不弹窗
    - 不修改原始输入数组
    """

    # 必需：空间计算
    segment_periods: Service | None = None
    segmented_spaces: Service | None = None

    # 可选：算法拟合
    fitted_curves: Service | None = None

    # 可选：工程容量相关
    soc_needs: Service | None = None
    relevant_segments: Service | None = None

    # 可选：经济、诊断
    economic_summary: Service | None = None
    diagnostic_summary: Service | None = None
    demand_summary: Service | None = None
    sliding_demand: Service | None = None

    # 可选：省份电价
    tariff_prices: Service | None = None

    # 可选：光伏
    pv_output: Service | None = None
    pv_cities: tuple[str, ...] = ()
    province_default_city: dict[str, str] = field(default_factory=dict)

    # 可选：全局物理参数
    # v3.2.31fix: 默认单边效率随 eff_convention 变化（rte → sqrt(0.93)；oneway → 0.93）。
    charge_efficiency: float = field(default_factory=lambda: _default_eff())
    discharge_efficiency: float = field(default_factory=lambda: _default_eff())
    transformer_power_factor: float | None = None

    # 已有业务模块的高级入口
    actions: dict[str, Service] = field(default_factory=dict)

    @staticmethod
    def require(fn: Service | None, label: str) -> Service:
        if fn is None:
            raise ServiceUnavailable(f"尚未接入分析服务：{label}")
        return fn

    def get_action(self, name: str) -> Service:
        return self.require(self.actions.get(name), name)

    def validate_core(self) -> None:
        self.require(self.segment_periods, "segment_periods")
        self.require(self.segmented_spaces, "compute_segmented_spaces")

        if not 0.5 < self.charge_efficiency <= 1.0:
            raise ValueError("充电效率超出有效范围")

        if not 0.5 < self.discharge_efficiency <= 1.0:
            raise ValueError("放电效率超出有效范围")
