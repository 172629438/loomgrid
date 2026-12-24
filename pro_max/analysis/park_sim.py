"""园区多资产负荷模拟。"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .loadsim import (
    _add_pv_to_load,
    generate_load_profile,
)


@dataclass(slots=True)
class ParkAsset:
    """单个园区用能资产。"""

    name: str = "产线1"
    industry: str = "电子制造"
    power: float = 300

    def to_dict(self) -> dict:
        return asdict(self)


def _asset_dict(asset) -> dict:
    if isinstance(asset, ParkAsset):
        return asset.to_dict()

    return dict(asset)


def simulate_park(
    assets,
    pv_kw: float = 0,
    *,
    seed: int | None = None,
    n_days: int = 365,
    n_points: int = 96,
) -> dict:
    """独立模拟各资产后加总，最后执行园区级 PV 叠加。

    默认行为对应 Ultra ParkSimDialog._on_gen_park。

    显式指定 seed 时，各资产使用 seed + 资产序号，
    避免相同模板资产产生完全相同的随机扰动。
    """
    items = [_asset_dict(asset) for asset in assets]

    if not items:
        raise ValueError("请先添加至少一个资产")

    total_load = None
    date_labels = None
    time_labels = None

    for index, asset in enumerate(items):
        cfg = {
            "industry": asset["industry"],
            "avg_power_kw": asset["power"],
            "noise_std": 0.03,
        }

        # 默认年度配置保持旧引擎调用字段不变。
        if n_days != 365:
            cfg["n_days"] = n_days

        if n_points != 96:
            cfg["n_points"] = n_points

        asset_seed = (
            None
            if seed is None
            else (seed + index) % (2**32)
        )

        data = generate_load_profile(
            cfg,
            seed=asset_seed,
        )

        if not data:
            continue

        arr = data["load_array"]

        if total_load is None:
            total_load = arr.copy()
            date_labels = data["date_labels"]
            time_labels = data["time_labels"]
        else:
            # 各资产必须同采样点数才能逐点相加；维度不一致直接报错，不再静默截断。
            if arr.shape != total_load.shape:
                raise ValueError(
                    f"资产 {asset.get('name', index)} 的曲线维度 {arr.shape} "
                    f"与首个资产 {total_load.shape} 不一致"
                )
            total_load += arr

    if total_load is None:
        raise ValueError("未生成有效园区负荷")

    result = {
        "load_array": total_load,
        "time_labels": time_labels,
        "date_labels": date_labels,
        "asset": "园区总负荷",
        "asset_count": len(items),
        "total_power": sum(
            asset["power"]
            for asset in items
        ),
    }

    if pv_kw > 0:
        result["load_array"] = _add_pv_to_load(
            result["load_array"].copy(),
            result["date_labels"],
            pv_kw,
            result["load_array"].shape[1],
        )

    return result


@dataclass(slots=True)
class ParkSimModel:
    """对应旧园区编辑器的非窗口状态。"""

    assets: list[ParkAsset] = field(default_factory=list)

    pv_enabled: bool = False
    pv_kw: float = 0

    result_data: dict | None = field(
        default=None,
        repr=False,
    )

    def add_asset(
        self,
        name: str = "产线1",
        industry: str = "电子制造",
        power: float = 300,
    ) -> ParkAsset:
        name = name.strip() or f"资产{len(self.assets) + 1}"

        asset = ParkAsset(
            name=name,
            industry=industry,
            power=power,
        )

        self.assets.append(asset)
        return asset

    def remove_asset(self, index: int) -> None:
        if 0 <= index < len(self.assets):
            del self.assets[index]

    @property
    def asset_count(self) -> int:
        return len(self.assets)

    @property
    def total_power(self) -> float:
        return sum(asset.power for asset in self.assets)

    def summary(self) -> dict:
        return {
            "asset_count": self.asset_count,
            "total_power": self.total_power,
        }

    def generate(
        self,
        *,
        seed: int | None = None,
        n_days: int = 365,
        n_points: int = 96,
    ) -> dict:
        result = simulate_park(
            self.assets,
            pv_kw=self.pv_kw if self.pv_enabled else 0,
            seed=seed,
            n_days=n_days,
            n_points=n_points,
        )

        self.result_data = result

        return result


__all__ = [
    "ParkAsset",
    "ParkSimModel",
    "simulate_park",
]
