
from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, is_dataclass
from typing import Any, Callable

import numpy as np

from pro_max.bridge.professional import (
    ProfessionalBridge,
    ProfessionalInput,
)
from pro_max.professional.model import SourceGroup
from pro_max.professional.services import ProfessionalServices


@dataclass(slots=True)
class PreviewProfessionalContext:
    summaries: list
    provider: Any
    config_manager: Any
    settings_model: Any

    province_name: str
    plot_options: Any
    global_multiplier: float

    # 传入的是筛选后的资产 summaries 时，
    # 必须传它们在原 SettingsModel 中的真实行号。
    indices: list[int] | None = None

    cleaned_data: dict | None = None
    engine: str = "professional"


def _plot_options_dict(value: Any) -> dict:
    if value is None:
        return {}

    if isinstance(value, dict):
        return copy.deepcopy(value)

    if hasattr(value, "to_dict"):
        return copy.deepcopy(value.to_dict())

    if is_dataclass(value):
        return asdict(value)  # type: ignore[arg-type]

    fields = (
        "enable_fit_overlay",
        "fit_algorithm",
        "replace_with_fit",
        "show_fit_clusters",
        "fit_percentile",
        "fit_n_clusters",
        "fit_n_components",
    )

    return {
        key: getattr(value, key)
        for key in fields
        if hasattr(value, key)
    }


class ProfessionalLink:
    """
    由 PreviewBridge 或它的装配器持有。
    不反向依赖 PreviewBridge 的私有属性名。
    """

    def __init__(
        self,
        preview,
        services: ProfessionalServices,
        context_provider: Callable[[], PreviewProfessionalContext],
    ) -> None:
        self._context_provider = context_provider

        self.bridge = ProfessionalBridge(
            services,
            self._snapshot,
            settings_provider=self._settings,
            save_settings=self._save_settings,
            save_panel=self._save_panel,
            parent=preview,
        )

        # B8-07：专业桥拿上下文供应商（auxiliary 工厂用）
        setattr(self.bridge, "_context_provider", self._context_provider)

    def _indices(
        self,
        context: PreviewProfessionalContext,
    ) -> list[int]:
        indices = context.indices

        if indices is None:
            return list(range(len(context.summaries)))

        if len(indices) != len(context.summaries):
            raise ValueError("专业分析摘要与原始索引数量不一致")

        return list(indices)

    def _settings(self) -> dict[int, dict]:
        context = self._context_provider()

        settings = context.settings_model
        result: dict[int, dict] = {}

        if settings is None:
            return result

        for index in self._indices(context):
            result[index] = {
                "billing": copy.deepcopy(
                    settings.effective_billing(index)
                ),
                "multiplier": settings.effective_multiplier(index),
            }

        return result

    def _snapshot(self, mode: str) -> ProfessionalInput:
        context = self._context_provider()

        groups = []
        settings = context.settings_model

        for index, summary in zip(
            self._indices(context),
            context.summaries,
            strict=True,
        ):
            raw = context.provider.get_group_data(summary)

            data = None

            if raw:
                data = {
                    "load_array": np.array(
                        raw["load_array"],
                        dtype=float,
                        copy=True,
                    ),
                    "time_labels": list(
                        raw.get("time_labels", [])
                    ),
                    "date_labels": list(
                        raw.get("date_labels", [])
                    ),
                }

            billing = (
                settings.effective_billing(index)
                if settings is not None
                else None
            )

            multiplier = (
                settings.effective_multiplier(index)
                if settings is not None
                else None
            )

            groups.append(
                SourceGroup(
                    index=index,
                    asset=str(summary.asset_value),
                    month=str(summary.month_str),
                    data=data,
                    billing=copy.deepcopy(billing),
                    multiplier=multiplier,
                    source_file=str(
                        getattr(
                            summary,
                            "source_file",
                            getattr(summary, "file_path", ""),
                        )
                    ),
                )
            )

        cm = context.config_manager
        province = context.province_name

        periods = {}

        if cm and province and province != "无":
            periods = copy.deepcopy(
                cm.get_periods_for_all_months(province)
            )

        saved_options = {}

        if cm:
            saved_options = {
                "rated_power": cm.app_set(
                    "pw_rated_power",
                    100.0,
                ),
                "dod": cm.app_set("pw_dod", 95),
                "capacity_mode": cm.app_set(
                    "pw_capacity_mode",
                    "two_two",
                ),
                "charge_option": cm.app_set(
                    "pw_charge_option",
                    "",
                ),
                "discharge_option": cm.app_set(
                    "pw_discharge_option",
                    "",
                ),
                "pv_algorithm": cm.app_set(
                    "pw_pv_algo",
                    0,
                ),
                "ignore_negative": cm.app_set(
                    "pw_ignore_negative",
                    mode == "A",
                ),
            }

            if mode == "C":
                saved_options["need_capacity"] = cm.app_set(
                    "pw_need_capacity",
                    True,
                )

        return ProfessionalInput(
            groups=groups,
            province=province or "",
            periods=periods,
            plot_options=_plot_options_dict(
                context.plot_options
            ),
            global_multiplier=float(
                context.global_multiplier
            ),
            cleaned_data=copy.deepcopy(
                context.cleaned_data or {}
            ),
            engine=context.engine,
            saved_options=saved_options,
        )

    def _save_settings(self, options: dict) -> None:
        context = self._context_provider()
        cm = context.config_manager

        if not cm:
            return

        mapping = {
            "dod": "pw_dod",
            "capacity_mode": "pw_capacity_mode",
            "charge_option": "pw_charge_option",
            "discharge_option": "pw_discharge_option",
            "pv_algorithm": "pw_pv_algo",
            "ignore_negative": "pw_ignore_negative",
        }

        if options["mode"] in {"B", "C"}:
            mapping["rated_power"] = "pw_rated_power"

        if options["mode"] == "C":
            mapping["need_capacity"] = "pw_need_capacity"

        for field, config_key in mapping.items():
            cm.set_app(
                config_key,
                options[field],
            )

    def _save_panel(
        self,
        name: str,
        expanded: bool,
    ) -> None:
        context = self._context_provider()
        cm = context.config_manager

        if not cm:
            return

        states = dict(cm.app_set("panel_states", {}) or {})
        states[name] = bool(expanded)

        cm.set_app("panel_states", states)
