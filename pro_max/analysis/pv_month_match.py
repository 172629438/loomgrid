"""光伏发电量与客供负荷月份匹配模型。"""

from __future__ import annotations

from .month_keys import month_from_value


def _month_number(value) -> int:
    """提取月份数字，忽略年份。

    兼容 '2025-07'、'2025/07'、'07'、7，以及工作数据键 'A-1|2025-01'。
    """
    return month_from_value(value)


def _month_sort_key(value):
    """按月份数值排序；同月用原文打破平局（混合 int/str 不再 TypeError）。"""
    return (month_from_value(value), str(value))


def auto_match_pv_months(
    load_months,
    pv_months,
) -> dict:
    """旧自动匹配规则。

    1. 两侧先排序。
    2. 优先月份数字相同的光伏月份。
    3. 找不到时按绝对月份差选择最近者。
    4. 距离相同时保留排序后的第一个。
    5. 不按跨年环形距离计算。
    """
    loads = sorted(load_months, key=_month_sort_key)
    pvs = sorted(pv_months, key=_month_sort_key)

    result = {}

    for lm in loads:
        lm_num = _month_number(lm)
        best = None

        for pi, pm in enumerate(pvs):
            pm_num = _month_number(pm)

            if pm_num == lm_num:
                best = pi
                break

        if best is None:
            best_dist = 999

            for pi, pm in enumerate(pvs):
                pm_num = _month_number(pm)
                dist = abs(pm_num - lm_num)

                if dist < best_dist:
                    best_dist = dist
                    best = pi

        if best is not None:
            result[lm] = pvs[best]

    return result


class PVMonthMatchModel:
    """PVMonthMatchDialog 的非 UI 状态及计算。"""

    def __init__(self, load_months, pv_months):
        self.load_months = sorted(load_months, key=_month_sort_key)
        self.pv_months = sorted(pv_months, key=_month_sort_key)

        self._match_map = {}
        self._checked = set(self.load_months)

        self.result = None

        self.auto_match()

    @property
    def match_map(self) -> dict:
        """返回副本，避免调用方无意修改内部匹配状态。"""
        return dict(self._match_map)

    @property
    def checked_months(self) -> list:
        return [
            lm
            for lm in self.load_months
            if lm in self._checked
        ]

    def auto_match(self) -> dict:
        """重新执行自动匹配，覆盖手动修改，不重置勾选。"""
        self._match_map.clear()

        self._match_map.update(
            auto_match_pv_months(
                self.load_months,
                self.pv_months,
            )
        )

        return self.match_map

    def apply_match(
        self,
        selected_load_months,
        pv_month,
    ) -> dict:
        """将选中的多个负荷月份统一关联到一个光伏月份。

        原手动匹配来自 QComboBox.currentText()，
        因此手动结果保留字符串口径。
        """
        pv_sel = (
            ""
            if pv_month is None
            else str(pv_month)
        )

        valid_pv = {
            str(pm)
            for pm in self.pv_months
        }

        if not pv_sel or pv_sel not in valid_pv:
            return self.match_map

        for lm in selected_load_months:
            if lm and lm in self.load_months:
                self._match_map[lm] = pv_sel

        return self.match_map

    def set_checked(
        self,
        load_month,
        checked: bool,
    ) -> None:
        if load_month not in self.load_months:
            return

        if checked:
            self._checked.add(load_month)
        else:
            self._checked.discard(load_month)

    def set_checked_months(self, months) -> None:
        selected = set(months)

        self._checked = {
            lm
            for lm in self.load_months
            if lm in selected
        }

    def rows(self) -> list[dict]:
        """提供给未来 UI 的列表展示数据，不包含 Qt 对象。"""
        return [
            {
                "load_month": lm,
                "pv_month": self._match_map.get(lm, "?"),
                "checked": lm in self._checked,
            }
            for lm in self.load_months
        ]

    def confirm(self) -> dict:
        """只返回勾选且已建立对应关系的月份。"""
        result = {}

        for lm in self.load_months:
            if lm in self._checked and lm in self._match_map:
                result[lm] = self._match_map[lm]

        self.result = result

        return result


__all__ = [
    "auto_match_pv_months",
    "PVMonthMatchModel",
]
