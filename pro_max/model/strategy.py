"""Ultra 策略编辑业务模型。

Python 3.12。
仅依赖标准库。
不依赖 PySide6，不依赖 pro，不持有任何 QML 对象。
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, TypedDict


class Period(TypedDict):
    start: float
    end: float
    type: Any


class StrategyGroup(TypedDict):
    name: str
    months: list[int]
    periods: list[Period]


# 用普通赋值（TypeAlias 语义）而不是 PEP 695 的 `type X = ...`：
# 后者是 Python 3.12 语法，pyproject / README 声明 >=3.10，3.10/3.11 会 import 即 SyntaxError。
SaveCallback = Callable[[str, list[int], list[Period]], bool]
Snapshot = tuple[list[Period], set[int]]


class StrategyError(ValueError):
    """可直接展示给用户的业务错误。"""

    def __init__(self, title: str, message: str):
        super().__init__(message)
        self.title = title
        self.message = message


@dataclass(frozen=True, slots=True)
class StrategyRules:
    """注入 Pro Max 与 Ultra 对应的现有业务函数。"""

    parse_time: Callable[[str], float]
    fmt_hour: Callable[[float], str]
    valid_periods: Callable[
        [list[Period]],
        tuple[bool, str, Any],
    ]
    period_type: Any
    tariff_db: Mapping[str, Mapping[str, Any]]

    @property
    def labels(self) -> list[str]:
        pt = self.period_type
        return [
            str(pt.CHARGE_LABEL.value),
            str(pt.DISCHARGE_LABEL.value),
        ]

    def is_charge(self, value: Any) -> bool:
        pt = self.period_type
        return value in (pt.CHARGE, pt.CHARGE_LABEL)

    def type_from_index(self, index: int) -> Any:
        if index not in (0, 1):
            raise StrategyError("类型错误", "请选择充电或放电")

        pt = self.period_type
        return pt.CHARGE if index == 0 else pt.DISCHARGE

    def parse_period(
        self,
        start_text: str,
        end_text: str,
        type_index: int,
    ) -> Period:
        try:
            start = self.parse_time(start_text)
            end = self.parse_time(end_text)

            if not (
                0 <= start <= 24
                and 0 <= end <= 24
            ):
                raise ValueError("时间必须在 0~24 之间")

        except Exception as exc:
            raise StrategyError(
                "时间格式错误",
                f"请输入正确的时间:\n{exc}",
            ) from exc

        return {
            "start": start,
            "end": end,
            "type": self.type_from_index(type_index),
        }

    def validate(
        self,
        periods: list[Period],
    ) -> tuple[bool, str]:
        # 不使用第三返回值，不擅自改变原时段结构。
        ok, message, _ = self.valid_periods(deepcopy(periods))
        return bool(ok), str(message or "")


def overnight_indices(periods: Sequence[Period]) -> set[int]:
    """严格沿用 Ultra 的相邻拆段跨夜识别方式。"""

    result: set[int] = set()

    for index in range(len(periods) - 1):
        first = periods[index]
        second = periods[index + 1]

        if (
            first["end"] == 24.0
            and second["start"] == 0.0
            and first["type"] == second["type"]
        ):
            result.add(index)
            result.add(index + 1)

    return result


_PROVINCE_SUFFIXES = (
    "壮族自治区", "回族自治区", "维吾尔自治区", "特别行政区",
    "自治区", "省", "市",
)


def _province_name_key(name: str) -> str:
    """省份名判重用归一化：去空白 + 去行政后缀（只用于判重，不改显示名）。"""
    text = str(name or "").strip().replace(" ", "")
    for suffix in _PROVINCE_SUFFIXES:
        if text.endswith(suffix) and len(text) > len(suffix):
            return text[: -len(suffix)]
    return text


def builtin_groups(
    province: str,
    info: Mapping[str, Any],
    period_type: Any,
) -> list[StrategyGroup]:
    """内置电价结构转换为 Ultra Config 策略组结构。"""

    periods = info.get("periods", [])

    def convert(items: Sequence[Any]) -> list[Period]:
        result: list[Period] = []

        for start, end, tariff_type in items:
            charge = tariff_type in (
                "valley",
                "deep_valley",
            )

            result.append({
                "start": start,
                "end": end,
                "type": (
                    period_type.CHARGE
                    if charge
                    else period_type.DISCHARGE
                ),
            })

        return result

    groups: list[StrategyGroup] = []

    if (
        periods
        and isinstance(periods[0], tuple)
        and isinstance(periods[0][0], tuple)
    ):
        for months_tuple, period_list in periods:
            season = (
                "夏冬"
                if set(months_tuple) & {1, 7, 8, 12}
                else "春秋"
            )

            groups.append({
                "name": f"{province}{season}",
                "months": list(months_tuple),
                "periods": convert(period_list),
            })

    else:
        groups.append({
            "name": f"{province}全年",
            "months": list(range(1, 13)),
            "periods": convert(periods),
        })

    return groups


class GroupDraft:
    """单个策略组的独立编辑事务。"""

    MAX_HISTORY = 30

    def __init__(
        self,
        cfg: Any,
        rules: StrategyRules,
        province: str,
        group: StrategyGroup | None = None,
        save_callback: SaveCallback | None = None,
    ):
        self.cfg = cfg
        self.rules = rules
        self.province = province

        self.original_name = (
            group["name"] if group is not None else None
        )

        self.initial_name = self.original_name or ""

        # 必须深拷贝，禁止修改未提交的 Config 原始字典。
        self.periods: list[Period] = (
            deepcopy(group["periods"])
            if group is not None
            else []
        )

        self.months: set[int] = (
            set(group["months"])
            if group is not None
            else set()
        )

        self.result: StrategyGroup | None = None

        self._undo_stack: list[Snapshot] = []
        self._redo_stack: list[Snapshot] = []
        self._save_callback = save_callback

    @property
    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo_stack)

    def _snapshot(self) -> Snapshot:
        return deepcopy(self.periods), self.months.copy()

    def _push_history(self) -> None:
        self._undo_stack.append(self._snapshot())

        if len(self._undo_stack) > self.MAX_HISTORY:
            self._undo_stack.pop(0)

        self._redo_stack.clear()

    def _restore(self, state: Snapshot) -> None:
        periods, months = state
        self.periods = deepcopy(periods)
        self.months = months.copy()

    def undo(self) -> None:
        if not self._undo_stack:
            return

        self._redo_stack.append(self._snapshot())
        self._restore(self._undo_stack.pop())

    def redo(self) -> None:
        if not self._redo_stack:
            return

        self._undo_stack.append(self._snapshot())

        if len(self._undo_stack) > self.MAX_HISTORY:
            self._undo_stack.pop(0)

        self._restore(self._redo_stack.pop())

    def set_month(self, month: int, checked: bool) -> None:
        if not 1 <= month <= 12:
            raise StrategyError("月份错误", "月份必须在 1~12 之间")

        # 原 Ultra _on_month_toggled 不单独 push_history。
        if checked:
            self.months.add(month)
        else:
            self.months.discard(month)

    def set_all_months(self, checked: bool) -> None:
        target = set(range(1, 13)) if checked else set()

        if target == self.months:
            return

        self._push_history()
        self.months = target

    def _indices(
        self,
        indices: Sequence[int],
    ) -> list[int]:
        result = sorted({int(index) for index in indices})

        if any(
            index < 0 or index >= len(self.periods)
            for index in result
        ):
            raise StrategyError(
                "时段错误",
                "所选时段已不存在，请重新选择",
            )

        return result

    def period_form(self, index: int = -1) -> dict[str, Any]:
        if index == -1:
            return {
                "index": -1,
                "start": "08:00",
                "end": "11:00",
                "typeIndex": 0,
                "labels": self.rules.labels,
            }

        self._indices([index])

        period = self.periods[index]

        return {
            "index": index,
            "start": self.rules.fmt_hour(period["start"]),
            "end": self.rules.fmt_hour(period["end"]),
            # P1-6：按存储的时段类型回填（充电=0，放电=1）。
            # 旧实现恒返回 0，重开放电时段后不改类型直接保存会变成充电。
            "typeIndex": 0 if self.rules.is_charge(period["type"]) else 1,
            "labels": self.rules.labels,
        }

    def put_period(
        self,
        index: int,
        start_text: str,
        end_text: str,
        type_index: int,
    ) -> None:
        period = self.rules.parse_period(
            start_text,
            end_text,
            type_index,
        )

        candidate = deepcopy(self.periods)

        if index == -1:
            candidate.append(period)
        else:
            self._indices([index])
            # 保留生成器写入的可选电价时段标注（旧编辑器没有这一列，不能丢）。
            previous = self.periods[index]
            if "price_type" in previous:
                period["price_type"] = previous["price_type"]  # type: ignore[typeddict-item]
            candidate[index] = period

        ok, message = self.rules.validate(candidate)

        if not ok:
            raise StrategyError("时段冲突", message)

        self._push_history()
        self.periods = candidate

    def delete_periods(self, indices: Sequence[int]) -> None:
        selected = self._indices(indices)

        if not selected:
            return

        self._push_history()

        for index in reversed(selected):
            del self.periods[index]

    def clear_periods(self) -> None:
        if not self.periods:
            return

        self._push_history()
        self.periods = []

    def change_type(
        self,
        indices: Sequence[int],
        type_index: int,
    ) -> None:
        selected = self._indices(indices)

        if not selected:
            return

        new_type = self.rules.type_from_index(type_index)

        self._push_history()

        for index in selected:
            self.periods[index]["type"] = new_type

    def move_periods(
        self,
        indices: Sequence[int],
        destination: int,
    ) -> list[int]:
        """重排行。

        destination 是删除原行之前的插入槽：
        0 表示第一行之前，len(periods) 表示最后一行之后。
        """

        selected = self._indices(indices)
        count = len(self.periods)

        if not selected:
            return []

        if not 0 <= destination <= count:
            raise StrategyError("排序失败", "目标位置无效")

        selected_set = set(selected)

        remaining = [
            i
            for i in range(count)
            if i not in selected_set
        ]

        insert_at = destination - sum(
            i < destination for i in selected
        )

        new_order = (
            remaining[:insert_at]
            + selected
            + remaining[insert_at:]
        )

        if new_order != list(range(count)):
            self._push_history()
            self.periods = [
                self.periods[index]
                for index in new_order
            ]

        return list(range(
            insert_at,
            insert_at + len(selected),
        ))

    def apply_preset(self, kind: str) -> None:
        pt = self.rules.period_type

        if kind == "classic":
            candidate: list[Period] = [
                {
                    "start": 8,
                    "end": 11,
                    "type": pt.DISCHARGE,
                },
                {
                    "start": 18,
                    "end": 21,
                    "type": pt.DISCHARGE,
                },
                {
                    "start": 23,
                    "end": 7,
                    "type": pt.CHARGE,
                },
            ]

        elif kind == "summer":
            candidate = [
                {
                    "start": 10,
                    "end": 12,
                    "type": pt.DISCHARGE,
                },
                {
                    "start": 14,
                    "end": 16,
                    "type": pt.DISCHARGE,
                },
                {
                    "start": 19,
                    "end": 22,
                    "type": pt.DISCHARGE,
                },
                {
                    "start": 22,
                    "end": 6,
                    "type": pt.CHARGE,
                },
            ]

        else:
            raise StrategyError("模板错误", "未知快速模板")

        ok, message = self.rules.validate(candidate)

        if not ok:
            raise StrategyError("快速模板无效", message)

        self._push_history()
        self.periods = candidate

    def month_conflicts(self) -> tuple[list[int], list[str]]:
        groups = self.cfg.get_province_groups(self.province)
        used: dict[int, str] = {}

        for group in groups:
            if (
                self.original_name
                and group["name"] == self.original_name
            ):
                continue

            for month in group["months"]:
                used[month] = group["name"]

        overlap = [
            month
            for month in sorted(self.months)
            if month in used
        ]

        # 稳定顺序，避免原 set 格式在不同进程中变化。
        names = list(dict.fromkeys(
            used[month] for month in overlap
        ))

        return overlap, names

    def conflict_text(self) -> str:
        ok, message = self.rules.validate(self.periods)

        if not ok:
            return f"⚠ {message}"

        overlap, names = self.month_conflicts()

        if overlap:
            return (
                f"⚠ 月份 {overlap} "
                f"已被 [{', '.join(names)}] 占用"
            )

        return ""

    def view(self) -> dict[str, Any]:
        overnight = overnight_indices(self.periods)
        rows: list[dict[str, Any]] = []

        labels = self.rules.labels

        for index, period in enumerate(self.periods):
            charge = self.rules.is_charge(period["type"])

            label = labels[0 if charge else 1]

            if index in overnight:
                label += " (跨夜)"

            rows.append({
                "index": index,
                "start": self.rules.fmt_hour(period["start"]),
                "end": self.rules.fmt_hour(period["end"]),
                "typeLabel": label,
                "charge": charge,
                "overnight": index in overnight,
            })

        return {
            "province": self.province,
            "name": self.initial_name,
            "editing": self.original_name is not None,
            "months": sorted(self.months),
            "periods": rows,
            "labels": labels,
            "canUndo": self.can_undo,
            "canRedo": self.can_redo,
            "conflict": self.conflict_text(),
        }

    def save(self, name: str) -> StrategyGroup:
        name = name.strip()

        if not name:
            raise StrategyError("提示", "请输入策略组名称")

        months = sorted(self.months)

        if not months:
            raise StrategyError(
                "提示",
                "请至少选择一个适用月份",
            )

        if not self.periods:
            raise StrategyError(
                "提示",
                "请至少添加一个充放电时段",
            )

        ok, message = self.rules.validate(self.periods)

        if not ok:
            raise StrategyError("时段校验失败", message)

        overlap, names = self.month_conflicts()

        if overlap:
            raise StrategyError(
                "月份重叠",
                "以下月份已被其他策略组占用:\n"
                f"{overlap}\n\n"
                f"冲突策略组:{', '.join(names)}\n\n"
                "请取消冲突月份的勾选后重试.",
            )

        result: StrategyGroup = {
            "name": name,
            "months": months,
            "periods": deepcopy(self.periods),
        }

        if self._save_callback is not None:
            success = self._save_callback(
                name,
                months.copy(),
                deepcopy(self.periods),
            )

            if not success:
                raise StrategyError(
                    "保存失败",
                    "策略组保存失败,可能原因:\n"
                    "• 月份与已有策略组重叠\n"
                    "• 策略组名称已存在\n\n"
                    "弹窗将保持打开,请调整后重试.",
                )

        self.result = deepcopy(result)
        return result

    def reject(self) -> None:
        self.result = None


class StrategyService:
    """管理器、省份编辑器及当前策略组会话的业务入口。"""

    def __init__(self, cfg: Any, rules: StrategyRules):
        self.cfg = cfg
        self.rules = rules
        self.draft: GroupDraft | None = None

    def require_draft(self) -> GroupDraft:
        if self.draft is None:
            raise StrategyError(
                "编辑会话失效",
                "请重新打开策略组编辑窗口",
            )

        return self.draft

    def require_province(self, name: str) -> None:
        if not name:
            raise StrategyError("提示", "请选择省份")

        if name not in self.cfg.provinces():
            raise StrategyError(
                "省份不存在",
                f"找不到省份「{name}」",
            )

    @staticmethod
    def _check_write(result: Any, message: str) -> None:
        # 部分旧 Config 操作无返回值，None 表示正常完成。
        if result is False:
            raise StrategyError("操作失败", message)

    def _province_source(self, name: str) -> str:
        """策略来源标签：内置 / 已导入 / 自定义——只看真实配置，不靠名称猜（C15）。"""
        data = None
        getter = getattr(self.cfg, "get_province_data", None)
        try:
            if callable(getter):
                data = getter(name)
        except Exception:
            data = None

        if not isinstance(data, dict) or not data:
            raw = getattr(self.cfg, "cfg", None)
            if isinstance(raw, dict):
                data = raw.get("price_strategies", {}).get(name)

        if not isinstance(data, dict) or not data:
            return "来源未记录"
        if data.get("imported"):
            return "已导入"
        if data.get("builtin"):
            return "内置"
        return "自定义"

    def tree(self) -> list[dict[str, Any]]:
        result = []

        for name in self.cfg.provinces():
            groups = self.cfg.get_province_groups(name)

            result.append({
                "province": name,
                "source": self._province_source(name),
                "groups": [
                    {
                        "name": group["name"],
                        "months": ",".join(
                            str(month)
                            for month in group["months"]
                        ),
                        "periodCount": len(group["periods"]),
                    }
                    for group in groups
                ],
            })

        return result

    def province_view(self, name: str) -> dict[str, Any]:
        self.require_province(name)

        groups = self.cfg.get_province_groups(name)
        covered: set[int] = set()
        rows = []

        for group in groups:
            covered.update(group["months"])

            rows.append({
                "name": group["name"],
                "months": ",".join(
                    str(month) for month in group["months"]
                ),
                "periodCount": len(group["periods"]),
            })

        return {
            "province": name,
            "groups": rows,
            "covered": sorted(covered),
        }

    def add_province(self, name: str) -> str:
        name = name.strip()

        if not name:
            raise StrategyError("提示", "请输入省份名称")

        if name in self.cfg.provinces():
            raise StrategyError("错误", "省份已存在")

        self._check_write(
            self.cfg.add_province(name),
            "新建省份失败",
        )

        return name

    def _materialize(self, province: str) -> None:
        """把内置省份物化为可写副本（Config 子类/测试替身没有该方法时静默跳过）。"""
        fn = getattr(self.cfg, "materialize_province", None)
        if callable(fn):
            fn(province)

    def rename_province(
        self,
        old_name: str,
        name: str,
    ) -> str:
        self.require_province(old_name)

        name = name.strip()

        if not name:
            raise StrategyError("提示", "请输入新名称")

        if name == old_name:
            return old_name

        # v3.2.31fix: Config.rename_province 返回 bool（部分测试替身返回 (ok, error) 元组），
        # 原实现直接解包 bool → TypeError，重命名 100% 失败。
        self._materialize(old_name)
        result = self.cfg.rename_province(old_name, name)
        if isinstance(result, tuple):
            success, error = result
        else:
            success, error = bool(result), ""

        if not success:
            raise StrategyError("重命名失败", str(error) or "省份不存在或重名")

        return name

    def delete_province(self, name: str) -> None:
        self.require_province(name)

        self._check_write(
            self.cfg.delete_province(name),
            "删除省份失败",
        )

    def delete_group(self, province: str, name: str) -> None:
        self.require_province(province)

        # v3.2.31fix: 内置省份尚未物化时 delete_group 恒返回 False；先物化再删。
        self._materialize(province)
        self._check_write(
            self.cfg.delete_group(province, name),
            "删除策略组失败",
        )

    def begin_group(
        self,
        province: str,
        group_name: str = "",
    ) -> dict[str, Any]:
        self.require_province(province)

        target: StrategyGroup | None = None

        if group_name:
            groups = self.cfg.get_province_groups(province)

            target = next(
                (
                    group
                    for group in groups
                    if group["name"] == group_name
                ),
                None,
            )

            if target is None:
                raise StrategyError(
                    "策略组不存在",
                    f"找不到策略组「{group_name}」",
                )

        if target is None:

            def save_callback(name, months, periods):
                # v3.2.31fix: 内置省份从未物化 → add_group 恒失败。保存前先物化。
                self._materialize(province)
                return self.cfg.add_group(
                    province,
                    name,
                    months,
                    periods,
                )

        else:
            original_name = group_name

            def save_callback(name, months, periods):
                self._materialize(province)
                return self.cfg.update_group(
                    province,
                    original_name,
                    name,
                    months,
                    periods,
                )

        self.draft = GroupDraft(
            self.cfg,
            self.rules,
            province,
            target,
            save_callback,
        )

        return self.draft.view()

    def cancel_group(self) -> None:
        if self.draft is not None:
            self.draft.reject()
            self.draft = None

    def save_group(self, name: str) -> dict[str, str]:
        draft = self.require_draft()

        # 仅在保存成功后释放会话。
        result = draft.save(name)

        saved = {
            "province": draft.province,
            "name": result["name"],
        }

        self.draft = None
        return saved

    def import_builtin(self) -> dict[str, Any]:
        # 短名/后缀名归一化判重：tariff_db 用的是「浙江」，内置 TOU 用的是「浙江省」。
        # 两边同时存在时直接比字符串会同一省出现两行（双行风险），这里按去后缀后的名字判重。
        existing_norm = {
            _province_name_key(name) for name in self.cfg.provinces()
        }

        imported = 0
        skipped = 0
        failures: list[str] = []

        for province, info in self.rules.tariff_db.items():
            if _province_name_key(province) in existing_norm:
                skipped += 1
                continue

            added_province = False
            try:
                groups = builtin_groups(
                    province,
                    info,
                    self.rules.period_type,
                )

                self._check_write(
                    self.cfg.add_province(province),
                    "新建省份失败",
                )
                added_province = True

                # C15 来源标记：导入的省份记 imported，tree() 据此显示「已导入」
                raw_entry = (getattr(self.cfg, "cfg", {}) or {})
                raw_entry = raw_entry.get("price_strategies", {}).get(province)
                if isinstance(raw_entry, dict):
                    raw_entry["imported"] = True

                for group in groups:
                    success = self.cfg.add_group(
                        province,
                        group["name"],
                        group["months"],
                        deepcopy(group["periods"]),
                    )

                    if not success:
                        raise StrategyError(
                            "导入失败",
                            f"策略组「{group['name']}」保存失败",
                        )

            except Exception as exc:
                # v3.2.31fix: 中途失败回滚本次新建的省份（原半导入后下次因同名被跳过，
                # 永久留半套策略组）。只删这次新建的，绝不删原有省份。
                if added_province:
                    try:
                        self.cfg.delete_province(province)
                    except Exception as rollback_exc:
                        failures.append(f"{province}: 回滚失败 {rollback_exc}")
                failures.append(f"{province}: {exc}")
                continue

            existing_norm.add(_province_name_key(province))
            imported += 1

        if imported:
            message = (
                f"已导入 {imported} 个内置省份策略.\n"
                f"跳过 {skipped} 个已有同名省份(内置/自定义,未覆盖).\n\n"
                "内置策略基于各省发改委公开电价政策,"
                "建议根据实际项目调整."
            )
        else:
            message = (
                f"所有 {skipped} 个内置省份已有同名策略(内置/自定义),"
                "无需重复导入."
            )

        if failures:
            message = (
                f"成功导入 {imported} 个省份，"
                f"跳过 {skipped} 个省份。\n"
                "以下省份未完整导入，请检查配置：\n"
                + "\n".join(failures)
            )

        return {
            "imported": imported,
            "skipped": skipped,
            "failures": failures,
            "message": message,
        }

    def export_strategy(
        self,
        province: str,
        name: str,
    ) -> str:
        self.require_province(province)

        strategies = self.cfg.get_strat(province)

        if not strategies:
            raise StrategyError(
                "提示",
                f"省份'{province}'无可用策略",
            )

        if not name:
            raise StrategyError("提示", "请输入策略名称")

        if not self.cfg.save_strat(
            name,
            deepcopy(strategies),
        ):
            raise StrategyError("失败", "策略保存失败")

        return name

    def execute(
        self,
        operation: str,
        arguments: Mapping[str, Any] | None = None,
    ) -> Any:
        args = dict(arguments or {})

        match operation:
            case "tree":
                return self.tree()

            case "province":
                return self.province_view(args["province"])

            case "addProvince":
                return self.add_province(args["name"])

            case "renameProvince":
                return self.rename_province(
                    args["oldName"],
                    args["name"],
                )

            case "deleteProvince":
                self.delete_province(args["province"])
                return True

            case "deleteGroup":
                self.delete_group(
                    args["province"],
                    args["group"],
                )
                return True

            case "beginGroup":
                return self.begin_group(
                    args["province"],
                    args.get("group", ""),
                )

            case "saveGroup":
                return self.save_group(args["name"])

            case "cancelGroup":
                self.cancel_group()
                return True

            case "importBuiltin":
                return self.import_builtin()

            case "exportStrategy":
                return self.export_strategy(
                    args["province"],
                    args["name"],
                )

            case "selectProvince":
                name = args.get("province", "")

                if name:
                    self.require_province(name)

                return name

        draft = self.require_draft()

        match operation:
            case "draft":
                return draft.view()

            case "periodForm":
                return draft.period_form(
                    int(args.get("index", -1))
                )

            case "putPeriod":
                draft.put_period(
                    int(args["index"]),
                    str(args["start"]),
                    str(args["end"]),
                    int(args["typeIndex"]),
                )

            case "setMonth":
                draft.set_month(
                    int(args["month"]),
                    bool(args["checked"]),
                )

            case "setAllMonths":
                draft.set_all_months(
                    bool(args["checked"])
                )

            case "deletePeriods":
                draft.delete_periods(args["indices"])

            case "clearPeriods":
                draft.clear_periods()

            case "changeType":
                draft.change_type(
                    args["indices"],
                    int(args["typeIndex"]),
                )

            case "movePeriods":
                selected = draft.move_periods(
                    args["indices"],
                    int(args["destination"]),
                )

                view = draft.view()
                view["selectedIndices"] = selected
                return view

            case "preset":
                draft.apply_preset(args["kind"])

            case "undo":
                draft.undo()

            case "redo":
                draft.redo()

            case _:
                raise StrategyError(
                    "操作错误",
                    f"未知策略操作: {operation}",
                )

        return draft.view()
