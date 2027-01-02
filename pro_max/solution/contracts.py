# -*- coding: utf-8 -*-
"""Pro Max「一键方案」业务线 —— 数据契约（独立于既有模块）。"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class BillRecord:
    """单张电费账单（一条书签）。"""
    period: str
    start: str
    end: str
    kwh: float = 0.0
    amount: float = 0.0
    biz_amount: float = 0.0
    res_amount: float = 0.0
    demand_kw: float = 0.0
    avg_price: float = 0.0
    ratios: list[float] = field(default_factory=list)


@dataclass
class BillMonth:
    month: str
    kwh: float = 0.0
    amount: float = 0.0
    biz_amount: float = 0.0
    res_amount: float = 0.0
    demand_kw: float = 0.0
    avg_price: float = 0.0


@dataclass
class BillProfile:
    source: str = ""
    account_no: str = ""
    account_name: str = ""
    category: str = ""
    voltage: str = ""
    provider: str = ""
    address: str = ""
    market_attr: str = ""
    meter_no: str = ""
    province: str = ""
    city: str = ""
    bill_count: int = 0
    months: list[BillMonth] = field(default_factory=list)
    annual_kwh: float = 0.0
    annual_amount: float = 0.0
    avg_price: float = 0.0
    max_demand_kw: float = 0.0
    bills: list[BillRecord] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LoadMonth:
    month: str
    kwh_buy: float = 0.0
    kwh_sell: float = 0.0
    kwh_net: float = 0.0
    peak_kw: float = 0.0
    min_kw: float = 0.0
    avg_kw: float = 0.0
    days: int = 0


@dataclass
class LoadProfile:
    source: str = ""
    meter_no: str = ""
    interval_min: int = 15
    start: str = ""
    end: str = ""
    points: int = 0
    days: int = 0
    missing_points: int = 0
    kwh_buy: float = 0.0
    kwh_sell: float = 0.0
    kwh_net: float = 0.0
    peak_kw: float = 0.0
    min_kw: float = 0.0
    avg_kw: float = 0.0
    load_rate: float = 0.0
    months: list[LoadMonth] = field(default_factory=list)
    hourly24: dict[str, list[float]] = field(default_factory=dict)
    tou_kwh: dict[str, float] = field(default_factory=dict)
    # 原始序列（JSON 时可以不写，to_dict(include_series=False)）
    time_labels: list[str] = field(default_factory=list)
    load_array: list[float] = field(default_factory=list)

    def to_dict(self, include_series: bool = True) -> dict[str, Any]:
        d = asdict(self)
        if not include_series:
            d.pop("time_labels", None)
            d.pop("load_array", None)
        return d


@dataclass
class CycleRule:
    """一行循环策略：充/放的电价类别与普通月/7-9月次数。"""
    label: str
    charge_price: str          # 谷/平/光
    discharge_price: str       # 峰/尖
    normal: float = 0.0
    summer: float = 0.0
    # 可选：直接给充/放电价数值（元/kWh）。省 xlsx 模型用的 price_of(类别)；
    # 按省分时推导的通用模型用加权平均价，填这两个字段。
    charge_value: float | None = None
    discharge_value: float | None = None


@dataclass
class RevenueModel:
    """来自省 xlsx 的一个 sheet（如 2.5充放）。"""
    name: str
    sheet: str = ""
    price_sharp: float = 0.0
    price_peak: float = 0.0
    price_flat: float = 0.0
    price_valley: float = 0.0
    price_pv: float = 0.0
    capacity_fee: float = 0.0
    demand_fee: float = 0.0
    dod: float = 0.95
    run_days: float = 260.0
    summer_days: float = 0.0
    charge_eff: float = 0.94
    discharge_eff: float = 0.94
    kwh_per_unit: float = 261.0
    base_units: int = 0
    fade: list[float] = field(default_factory=list)
    demand_saving: float = 0.0
    epc_per_wh: float = 0.71
    owner_share: float = 0.0
    cycles: list[CycleRule] = field(default_factory=list)

    def price_of(self, kind: str) -> float:
        return {"尖": self.price_sharp, "峰": self.price_peak, "平": self.price_flat,
                "谷": self.price_valley, "光": self.price_pv}.get(kind, 0.0)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Candidate:
    units: int
    kw: float
    kwh: float
    epc: float
    model_name: str = ""
    year1: float = 0.0
    total10y: float = 0.0
    payback: float = 0.0
    feasible: bool = True
    note: str = ""
    yearly: list[float] = field(default_factory=list)
    cumulative: list[float] = field(default_factory=list)
    demand_saving: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SolutionResult:
    project_name: str = ""
    province: str = ""
    units: int = 0
    kw: float = 0.0
    kwh: float = 0.0
    model_name: str = ""
    payback: float = 0.0
    total10y: float = 0.0
    year1: float = 0.0
    outputs: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
