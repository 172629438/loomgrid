"""Preview / Professional 共用策略选择协调逻辑。

不持有 ConfigManager 的第二份状态。
不规定宿主 PreviewBridge 的具体属性命名。
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any


class StrategyBinding:
    def __init__(
        self,
        *,
        get_province: Callable[[], str],
        set_province: Callable[[str], None],
        list_provinces: Callable[[], Sequence[str]],
        refresh_provinces: Callable[[], None],
        invalidate_strategy: Callable[[], None],
        refresh_preview: Callable[[], None],
        missing_province: Callable[[], str],
    ):
        self._get_province = get_province
        self._set_province = set_province

        self._list_provinces = list_provinces
        self._refresh_provinces = refresh_provinces

        self._invalidate_strategy = invalidate_strategy
        self._refresh_preview = refresh_preview

        # 无效省份的回退规则由 B8-02 既有逻辑提供，
        # 此处不擅自改成浙江、第一省份或“无”。
        self._missing_province = missing_province

    def connect(self, bridge: Any) -> None:
        bridge.strategySelected.connect(
            self.select_province
        )

        bridge.strategySaved.connect(
            self.strategy_saved
        )

        bridge.configurationChanged.connect(
            self.configuration_changed
        )

        bridge.provinceRenamed.connect(
            self.province_renamed
        )

        bridge.provinceDeleted.connect(
            self.province_deleted
        )

    def select_province(self, province: str) -> None:
        if not province:
            return

        if province not in self._list_provinces():
            return

        if province == self._get_province():
            return

        self._set_province(province)
        self._invalidate_strategy()
        self._refresh_preview()

    def strategy_saved(self, province: str) -> None:
        # 即使省份名称没变，内部时段也可能已经变化。
        if province != self._get_province():
            return

        self._invalidate_strategy()
        self._refresh_preview()

    def configuration_changed(self) -> None:
        # 刷新省份列表，但不得因此隐式选中第一项。
        self._refresh_provinces()

    def province_renamed(
        self,
        old_name: str,
        new_name: str,
    ) -> None:
        if old_name != self._get_province():
            return

        self._set_province(new_name)
        self._invalidate_strategy()
        self._refresh_preview()

    def province_deleted(self, province: str) -> None:
        if province != self._get_province():
            return

        fallback = self._missing_province()

        self._set_province(fallback)
        self._invalidate_strategy()
        self._refresh_preview()

    def professional_province(self) -> str:
        """Professional 每次打开或重新分析时取最新省份。"""
        return self._get_province()
