"""口径共存配置（K1–K10）· 2026-12-24

来源：notes/refactor/koujing-decisions-2026-12-24.md
（GPT-6.3 Astra 讨论结论：10 条口径全部建议共存；小老板拍板「倾向共存」）

本模块只声明「参数名 + 默认值 + 合法取值 + 校验」，不改任何业务计算。
各计算模块按需取用；哪些已接线、哪些还只是声明，见
notes/refactor/koujing-landing.md（逐条标注）。

用法：
    from core.conventions import Conventions, DEFAULT_CONVENTIONS
    c = Conventions()                      # 全部默认值
    d = c.to_dict()                        # 落盘 / 日志 / 报告快照
    c2 = c.replace(revenue_basis="net")    # 仅改一项（返回新实例，原实例不变）
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from collections.abc import Mapping
from typing import Any

# 口径快照版本：与「计算版本」（GPT 六阶段第 1 条 calculation_version）配套使用。
CONVENTIONS_VERSION = "v2"

# 枚举型参数的合法取值（第一个是默认）。
CHOICES: dict[str, tuple[str, ...]] = {
    "revenue_basis": ("incremental", "net"),
    "sample_semantics": ("interval_average", "instantaneous"),
    "timestamp_position": ("start", "end"),
    "space_mode": ("geometric", "executable"),
    "demand_policy": ("strict", "estimate"),
    "midnight_24_belongs_to": ("auto", "next_day", "prev_day"),
    "cycle_metric": ("efc", "cycles"),
    "efc_capacity_basis": ("rated", "usable"),
    "efficiency_mode": ("roundtrip", "split"),
    "capacity_basis": ("active_kw", "transformer_kva"),
    "negative_price_policy": ("allow", "clamp_zero"),
}


def _check_choice(field: str, value: str) -> None:
    allowed = CHOICES[field]
    if value not in allowed:
        raise ValueError(
            f"口径 {field} 非法取值 {value!r}；允许: {', '.join(allowed)}"
        )


@dataclass(frozen=True, slots=True)
class Conventions:
    """十条口径（K1–K10）的参数与默认值。"""

    # K1 需量收益基准：增量收益（默认、正式指标） | 净收益
    revenue_basis: str = "incremental"

    # K2 积分语义（数据集级）：区间平均/瞬时；时间戳位置：起点/末点
    sample_semantics: str = "interval_average"
    timestamp_position: str = "start"

    # K3 容量口径：几何空间（默认） | 可执行方案
    space_mode: str = "geometric"

    # K4 时间粒度：严格核算（默认） | 估算（须披露）
    demand_policy: str = "strict"
    demand_window_minutes: int = 15

    # K5 24:00 归属：auto（按数据自身语义）| 归次日 | 归当日
    midnight_24_belongs_to: str = "auto"

    # K6 EFC：指标名 efc（默认）| cycles；容量基数 rated（额定）| usable（可用）
    cycle_metric: str = "efc"
    efc_capacity_basis: str = "rated"

    # K7 效率：roundtrip（往返效率，默认）| split（充/放分开给）
    efficiency_mode: str = "roundtrip"
    eta_roundtrip: float = 0.90
    eta_charge: float | None = None
    eta_discharge: float | None = None

    # K8 容量线单位：active_kw（有功 kW，默认）| transformer_kva（变压器容量 kVA）
    capacity_basis: str = "active_kw"
    capacity_kw: float | None = None
    transformer_kva: float | None = None
    power_factor: float = 0.9

    # K9 反送电：默认禁止；允许时限制功率与价格
    allow_export: bool = False
    export_limit_kw: float = 0.0
    export_price: float | None = None

    # K10 负电价：allow（有符号价格，默认）| clamp_zero（截断为 0）
    negative_price_policy: str = "allow"

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        for field in CHOICES:
            _check_choice(field, getattr(self, field))

        if not (0.0 < float(self.eta_roundtrip) <= 1.0):
            raise ValueError("eta_roundtrip 必须在 (0, 1] 之间")

        for name in ("eta_charge", "eta_discharge"):
            value = getattr(self, name)
            if value is not None and not (0.0 < float(value) <= 1.0):
                raise ValueError(f"{name} 必须在 (0, 1] 之间")

        if self.efficiency_mode == "split" and (
            self.eta_charge is None or self.eta_discharge is None
        ):
            raise ValueError(
                "efficiency_mode='split' 时必须同时给 eta_charge 与 eta_discharge"
            )

        if int(self.demand_window_minutes) <= 0:
            raise ValueError("demand_window_minutes 必须为正整数")

        if not (0.0 < float(self.power_factor) <= 1.0):
            raise ValueError("power_factor 必须在 (0, 1] 之间")

        if not (self.capacity_kw is None or float(self.capacity_kw) > 0):
            raise ValueError("capacity_kw 必须 > 0")

        if not (self.transformer_kva is None or float(self.transformer_kva) > 0):
            raise ValueError("transformer_kva 必须 > 0")

        if float(self.export_limit_kw) < 0:
            raise ValueError("export_limit_kw 不能为负")

        if self.export_price is not None and not (
            float(self.export_price) == float(self.export_price)
        ):
            raise ValueError("export_price 不能是 NaN")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def replace(self, **changes: Any) -> "Conventions":
        return replace(self, **changes)


DEFAULT_CONVENTIONS = Conventions()


class _Unset:
    """哨兵：区分「没传这个参数」与「显式传了 None」。"""

    __slots__ = ()

    def __repr__(self) -> str:
        return "UNSET"


UNSET = _Unset()

_FIELDS = tuple(Conventions.__dataclass_fields__.keys())


def _merge_layer(target: dict[str, Any], layer: Any) -> None:
    if not isinstance(layer, Mapping):
        return
    for name in _FIELDS:
        if name in layer and layer[name] is not UNSET:
            target[name] = layer[name]


def resolve_conventions(settings=None, overrides=None, *, forced=None) -> Conventions:
    """把多处来源的口径解析成一个不可变快照（共存优化 · 2026-12-25 GPT 建议）。

    来源优先级（高 → 低）：
        显式调用覆盖 overrides > 项目 settings（平铺字段）> settings['conventions'] > 历史默认
        （forced 再高于 overrides，留给系统硬约束）

    - settings 可为任意 Mapping（AppBridge._cfg / 项目 settings 等）。只认 Conventions
      的字段名，其余键忽略；`settings['conventions']` 可以是个 dict。
    - overrides 里的 `UNSET` 视为「未传」而忽略（用 `mapping.get(k, UNSET)` 即可）；
      显式 None 对可为 None 的字段（eta_charge 等）仍生效。
    非法取值由 Conventions.__post_init__ → validate() 抛 ValueError。
    """
    values: dict[str, Any] = {}
    if isinstance(settings, Mapping):
        nested = settings.get("conventions")
        if isinstance(nested, Mapping):
            _merge_layer(values, nested)
        _merge_layer(values, settings)
    if overrides is not None:
        _merge_layer(values, overrides)
    if forced is not None:
        _merge_layer(values, forced)
    return Conventions(**values)


def conventions_snapshot(settings=None, overrides=None, *, forced=None, applied=None) -> dict:
    """生效口径快照（P1-4）：报告/结果元数据用。

    - effective：resolve 后的实际值（to_dict）。
    - requested：当次显式 overrides（去 UNSET）；没传就不写。
    - applied：调用方报告「实际执行」的口径字段名（未执行的不写，如 K6 未跑不算已生效）。
    """
    conv = resolve_conventions(settings, overrides, forced=forced)
    snap: dict[str, Any] = {
        "version": CONVENTIONS_VERSION,
        "effective": conv.to_dict(),
    }
    if overrides is not None:
        snap["requested"] = {
            k: v for k, v in overrides.items() if v is not UNSET
        }
    if applied is not None:
        snap["applied"] = sorted(set(applied) & set(_FIELDS))
    return snap


def apply_conventions_to_mapping(mapping, conv) -> dict:
    """K5 注入：把非 auto 的 midnight_24_belongs_to 补进 mapping。

    默认 auto 不写键（完全沿用旧行为）；mapping 已有的值优先（setdefault）。
    """
    out = dict(mapping or {})
    if conv is not None and getattr(conv, "midnight_24_belongs_to", "auto") != "auto":
        out.setdefault("midnight_24_belongs_to", conv.midnight_24_belongs_to)
    return out


__all__ = [
    "CHOICES",
    "CONVENTIONS_VERSION",
    "Conventions",
    "DEFAULT_CONVENTIONS",
    "UNSET",
    "resolve_conventions",
    "conventions_snapshot",
    "apply_conventions_to_mapping",
]
