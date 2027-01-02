"""充放时段策略纯模型。Python 3.12，无 Qt 依赖。"""

from __future__ import annotations

import json
import math
import os
import re
import tempfile

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypedDict
from typing_extensions import NotRequired


CHARGE = "charge"
DISCHARGE = "discharge"
CHARGE_LABEL = "充电"
DISCHARGE_LABEL = "放电"

MAX_HISTORY = 30
ALL_MONTHS = tuple(range(1, 13))


class Period(TypedDict):
    start: float
    end: float
    type: str
    price_type: NotRequired[str]


class Group(TypedDict):
    name: str
    months: list[int]
    periods: list[Period]


class StrategyError(ValueError):
    """可直接展示给界面的业务错误。"""

    def __init__(self, title: str, message: str, *, close=False):
        super().__init__(message)
        self.title = title
        self.close = close


def copy_periods(periods: Iterable[Period]) -> list[Period]:
    return [p.copy() for p in periods]


def copy_group(group: Group) -> Group:
    return {
        "name": group["name"],
        "months": list(group["months"]),
        "periods": copy_periods(group["periods"]),
    }


def copy_groups(groups: Iterable[Group]) -> list[Group]:
    return [copy_group(g) for g in groups]


# ----------------------------------------------------------------------
# 独立运行规则。
# 获取旧 parse_flexible_time / _fmt_hour / _valid_periods 后可整体注入。
# ----------------------------------------------------------------------

def parse_flexible_time(value: str) -> float:
    text = str(value).strip()

    if not text:
        raise ValueError("时间不能为空")

    # 08:30、8:30、8 30
    match = re.fullmatch(r"(\d{1,2})(?::|\s+)(\d{1,2})", text)
    if match:
        hour, minute = map(int, match.groups())
        if not 0 <= minute < 60:
            raise ValueError("分钟必须在 0~59 之间")
        return hour + minute / 60.0

    # 830、0830、2400
    if re.fullmatch(r"\d{3,4}", text):
        hour = int(text[:-2])
        minute = int(text[-2:])
        if not 0 <= minute < 60:
            raise ValueError("分钟必须在 0~59 之间")
        return hour + minute / 60.0

    # 8、08、8.5
    if re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", text):
        result = float(text)
        if math.isfinite(result):
            return result

    raise ValueError("无法识别时间格式")


def fmt_hour(hour: float) -> str:
    total = round(float(hour) * 60)
    h, m = divmod(total, 60)
    return f"{h:02d}:{m:02d}"


def valid_periods(
    periods: list[Period],
) -> tuple[bool, str, list[Period]]:
    """独立运行规则：跨零点拆分、左闭右开、相邻不冲突。

    返回第三项为按开始时间排序的拆分时段。
    不原地修改输入。
    """
    expanded: list[Period] = []

    for i, p in enumerate(periods):
        try:
            s = float(p["start"])
            e = float(p["end"])
            typ = p["type"]
        except (KeyError, TypeError, ValueError):
            return False, f"第 {i + 1} 个时段格式错误", []

        if not (0 <= s <= 24 and 0 <= e <= 24):
            return False, "时间必须在 0~24 之间", []

        if s == e or (s == 24 and e == 0):
            return False, f"第 {i + 1} 个时段长度不能为零", []

        spans = [(s, e)] if s < e else [(s, 24.0), (0.0, e)]

        for left, right in spans:
            if left < right:
                expanded.append({
                    "start": left,
                    "end": right,
                    "type": typ,
                })

    expanded.sort(key=lambda p: (p["start"], p["end"]))

    for previous, current in zip(expanded, expanded[1:]):
        if current["start"] < previous["end"]:
            a = (
                f"{fmt_hour(previous['start'])}"
                f"~{fmt_hour(previous['end'])}"
            )
            b = (
                f"{fmt_hour(current['start'])}"
                f"~{fmt_hour(current['end'])}"
            )
            return False, f"时段冲突：{a} 与 {b} 重叠", expanded

    return True, "", expanded


@dataclass(frozen=True, slots=True)
class StrategyRules:
    """旧版时间规则及类型常量的单一适配点。"""

    parse: Callable = parse_flexible_time
    fmt: Callable = fmt_hour
    validate: Callable = valid_periods

    charge: str = CHARGE
    discharge: str = DISCHARGE
    charge_label: str = CHARGE_LABEL
    discharge_label: str = DISCHARGE_LABEL

    def is_charge(self, typ: str) -> bool:
        return typ in (self.charge, self.charge_label)

    def type_at(self, index: int) -> str:
        if index not in (0, 1):
            raise ValueError("无效的时段类型")

        label = (self.charge_label, self.discharge_label)[index]

        # 保留旧版通过显示文字中的“充电”判定类型的行为。
        return self.charge if "充电" in label else self.discharge

    def type_label(self, typ: str) -> str:
        return self.charge_label if self.is_charge(typ) else self.discharge_label


DEFAULT_RULES = StrategyRules()


def classic_periods(rules: StrategyRules = DEFAULT_RULES) -> list[Period]:
    return [
        {"start": 8, "end": 11, "type": rules.discharge},
        {"start": 18, "end": 21, "type": rules.discharge},
        {"start": 23, "end": 7, "type": rules.charge},
    ]


def summer_periods(rules: StrategyRules = DEFAULT_RULES) -> list[Period]:
    return [
        {"start": 10, "end": 12, "type": rules.discharge},
        {"start": 14, "end": 16, "type": rules.discharge},
        {"start": 19, "end": 22, "type": rules.discharge},
        {"start": 22, "end": 6, "type": rules.charge},
    ]


def normalize_months(months: Iterable[int]) -> list[int]:
    selected = set()

    for month in months:
        if (
            isinstance(month, bool)
            or not isinstance(month, int)
            or month not in ALL_MONTHS
        ):
            raise ValueError("月份必须在 1~12 之间")

        selected.add(month)

    return sorted(selected)


def quarter_months(quarter: int) -> list[int]:
    if (
        isinstance(quarter, bool)
        or not isinstance(quarter, int)
        or not 1 <= quarter <= 4
    ):
        raise ValueError("季度必须在 1~4 之间")

    first = (quarter - 1) * 3 + 1
    return [first, first + 1, first + 2]


def invert_months(months: Iterable[int]) -> list[int]:
    selected = set(normalize_months(months))
    return [m for m in ALL_MONTHS if m not in selected]


def covered_months(groups: Iterable[Group]) -> list[int]:
    return sorted({
        month
        for group in groups
        for month in group["months"]
    })


def months_overlap(
    groups: Iterable[Group],
    months: Iterable[int],
    *,
    exclude_index: int | None = None,
) -> bool:
    wanted = set(months)

    return any(
        i != exclude_index and wanted.intersection(group["months"])
        for i, group in enumerate(groups)
    )


def periods_for_month(groups: Iterable[Group], month: int) -> list[Period]:
    normalize_months([month])

    for group in groups:
        if month in group["months"]:
            return copy_periods(group["periods"])

    return []


# ----------------------------------------------------------------------
# 组编辑会话
# ----------------------------------------------------------------------

class StrategyEditor:
    def __init__(
        self,
        group: Group | None = None,
        rules: StrategyRules = DEFAULT_RULES,
    ):
        self.rules = rules
        self.original_name = group["name"] if group else None
        self.name = group["name"] if group else ""
        self.months = list(group["months"]) if group else []
        self.periods = copy_periods(group["periods"]) if group else []

        self._undo: list[list[Period]] = []
        self._redo: list[list[Period]] = []
        self._pending = False

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    @property
    def undo_depth(self) -> int:
        return len(self._undo)

    @property
    def redo_depth(self) -> int:
        return len(self._redo)

    @property
    def pending(self) -> bool:
        return self._pending

    def _push_history(self):
        self._undo.append(copy_periods(self.periods))

        if len(self._undo) > MAX_HISTORY:
            self._undo.pop(0)

        self._redo.clear()

    def _idle(self):
        if self._pending:
            raise StrategyError("提示", "请先完成当前编辑操作")

    def _require_pending(self):
        if not self._pending:
            raise StrategyError("提示", "尚未开始编辑操作")

    def begin(self):
        self._idle()
        self._push_history()
        self._pending = True

    def cancel(self):
        if not self._pending:
            return

        if self._undo:
            self._undo.pop()

        self._pending = False

    def _finish(self):
        self._require_pending()
        self._pending = False

    def undo(self):
        self._idle()

        if not self._undo:
            return

        self._redo.append(copy_periods(self.periods))
        self.periods = self._undo.pop()

    def redo(self):
        self._idle()

        if not self._redo:
            return

        self._undo.append(copy_periods(self.periods))
        self.periods = self._redo.pop()

    def _indices(self, indices: Iterable[int]) -> list[int]:
        values = sorted(set(indices))

        if any(
            isinstance(i, bool)
            or not isinstance(i, int)
            or i < 0
            or i >= len(self.periods)
            for i in values
        ):
            raise StrategyError("提示", "时段选择已失效")

        return values

    def put(
        self,
        index: int,
        start: str,
        end: str,
        type_index: int,
    ):
        self._require_pending()

        if index != -1:
            self._indices([index])

        try:
            s = self.rules.parse(start)
            e = self.rules.parse(end)

            if not (0 <= s <= 24 and 0 <= e <= 24):
                raise ValueError("时间必须在 0~24 之间")

            typ = self.rules.type_at(type_index)

        except Exception as exc:
            # 时间格式错误时旧编辑框不关闭，也不结束当前操作。
            raise StrategyError(
                "时间格式错误",
                f"请输入正确的时间:\n{exc}",
            ) from exc

        candidate = copy_periods(self.periods)
        value: Period = {"start": s, "end": e, "type": typ}

        if index == -1:
            candidate.append(value)
        else:
            # 保留生成器写入的可选电价时段标注（旧编辑器没有这一列，不能丢）。
            if "price_type" in self.periods[index]:
                value["price_type"] = self.periods[index]["price_type"]
            candidate[index] = value

        ok, message, _ = self.rules.validate(candidate)

        self._finish()

        if not ok:
            # 保留旧行为：冲突回滚数据，但不弹出历史。
            raise StrategyError("时段冲突", message, close=True)

        self.periods = candidate

    def remove(self, indices: Iterable[int]):
        self._require_pending()

        for index in reversed(self._indices(indices)):
            del self.periods[index]

        self._finish()

    def clear(self):
        self._require_pending()
        self.periods.clear()
        self._finish()

    def batch_type(self, indices: Iterable[int], type_index: int):
        self._require_pending()

        values = self._indices(indices)
        typ = self.rules.type_at(type_index)

        for index in values:
            self.periods[index]["type"] = typ

        self._finish()

    def preset(self, name: str):
        self._idle()

        if name == "classic":
            candidate = classic_periods(self.rules)
        elif name == "summer":
            candidate = summer_periods(self.rules)
        else:
            raise StrategyError("提示", "未知快速模板")

        self._push_history()

        ok, message, _ = self.rules.validate(candidate)

        if not ok:
            self._undo.pop()
            raise StrategyError("快速模板无效", message)

        self.periods = candidate

    def move(self, indices: Iterable[int], destination: int):
        """destination 是移动前列表中的插入缝隙，范围 0~n。"""
        self._idle()

        selected = self._indices(indices)
        count = len(self.periods)

        if not selected:
            return

        if (
            isinstance(destination, bool)
            or not isinstance(destination, int)
            or not 0 <= destination <= count
        ):
            raise StrategyError("提示", "无效的拖动位置")

        selected_set = set(selected)
        remaining = [i for i in range(count) if i not in selected_set]

        insertion = destination - sum(i < destination for i in selected)

        order = (
            remaining[:insertion]
            + selected
            + remaining[insertion:]
        )

        if order == list(range(count)):
            return

        self._push_history()

        # 正常数据下与旧 rowsMoved 的结果一致。
        # 直接按索引移动，避免旧实现按格式化时间匹配时混淆同名行。
        self.periods = [self.periods[i] for i in order]

    def overnight_indices(self) -> set[int]:
        result: set[int] = set()

        for i in range(len(self.periods) - 1):
            first = self.periods[i]
            second = self.periods[i + 1]

            if (
                first["end"] == 24.0
                and second["start"] == 0.0
                and first["type"] == second["type"]
            ):
                result.update((i, i + 1))

        return result

    def conflict(self) -> str:
        ok, message, _ = self.rules.validate(self.periods)
        return "" if ok else f"⚠ {message}"

    def rows(self) -> list[dict]:
        overnight = self.overnight_indices()
        result = []

        for i, p in enumerate(self.periods):
            label = self.rules.type_label(p["type"])

            if i in overnight:
                label += " (跨夜)"

            result.append({
                "start": self.rules.fmt(p["start"]),
                "end": self.rules.fmt(p["end"]),
                "label": label,
                "charge": self.rules.is_charge(p["type"]),
            })

        return result

    def snapshot(self) -> dict:
        return {
            "name": self.name,
            "months": list(self.months),
            "rows": self.rows(),
            "canUndo": self.can_undo,
            "canRedo": self.can_redo,
            "pending": self.pending,
            "conflict": self.conflict(),
        }

    def result(self, name: str, months: Iterable[int]) -> Group:
        self._idle()

        name = name.strip()

        if not name:
            raise StrategyError("提示", "请输入策略组名称")

        try:
            selected = normalize_months(months)
        except ValueError as exc:
            raise StrategyError("提示", str(exc)) from exc

        if not selected:
            raise StrategyError("提示", "请至少选择一个适用月份")

        if not self.periods:
            raise StrategyError("提示", "请至少添加一个充放电时段")

        ok, message, _ = self.rules.validate(self.periods)

        if not ok:
            raise StrategyError("时段校验失败", message)

        return {
            "name": name,
            "months": selected,
            "periods": copy_periods(self.periods),
        }


# ----------------------------------------------------------------------
# 策略持久化。接口与所给旧对话框调用的 ConfigManager 对齐。
# ----------------------------------------------------------------------

def _check_group(value: Any) -> Group:
    if not isinstance(value, dict):
        raise ValueError("策略组格式错误")

    name = value.get("name")
    months = value.get("months")
    periods = value.get("periods")

    if not isinstance(name, str):
        raise ValueError("策略组名称格式错误")

    if not isinstance(months, list) or not isinstance(periods, list):
        raise ValueError("月份或时段格式错误")

    checked_periods: list[Period] = []

    for p in periods:
        if not isinstance(p, dict):
            raise ValueError("时段格式错误")

        for field in ("start", "end"):
            number = p.get(field)

            if (
                isinstance(number, bool)
                or not isinstance(number, (float, int))
                or not math.isfinite(number)
            ):
                raise ValueError(f"时段字段 {field} 格式错误")

        if not isinstance(p.get("type"), str):
            raise ValueError("时段类型格式错误")

        item: Period = {
            "start": p["start"],
            "end": p["end"],
            "type": p["type"],
        }
        # v3.2.31fix: price_type 是生成器写入的可选电价时段标注，原重建时被丢掉。
        if "price_type" in p:
            if not isinstance(p["price_type"], str):
                raise ValueError("时段 price_type 格式错误")
            item["price_type"] = p["price_type"]
        checked_periods.append(item)

    # v3.2.31fix: 入库前做时段合法性校验（越界/零时长/重叠）——原只查类型，
    # 坏时段可绕过 UI 校验经 JSON 导入直接入库。
    _ok, _msg, _ = valid_periods(checked_periods)
    if not _ok:
        raise ValueError(_msg)

    return {
        "name": name,
        "months": normalize_months(months),
        "periods": checked_periods,
    }


def dumps_strategies(provinces: dict[str, list[Group]]) -> str:
    return json.dumps(
        {"version": 1, "provinces": provinces},
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    )


def loads_strategies(text: str) -> dict[str, list[Group]]:
    document = json.loads(text)

    if (
        not isinstance(document, dict)
        or type(document.get("version")) is not int
        or document["version"] != 1
    ):
        raise ValueError("不支持的策略配置版本")

    raw = document.get("provinces")

    if not isinstance(raw, dict):
        raise ValueError("省份策略格式错误")

    result = {}

    for province, groups in raw.items():
        if not isinstance(province, str) or not isinstance(groups, list):
            raise ValueError("省份策略格式错误")

        result[province] = [_check_group(g) for g in groups]

    return result


def atomic_write_text(path: Path, text: str):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temporary, path)

    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class StrategyStore:
    """path=None 时为纯内存仓库，便于 pytest 和 headless 使用。"""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path is not None else None
        self._data: dict[str, list[Group]] = {}
        self.reload()

    def reload(self):
        if self.path is None:
            return

        if not self.path.exists():
            self._data = {}
            return

        # 先完整解析，成功后才替换当前状态。
        data = loads_strategies(self.path.read_text(encoding="utf-8"))
        self._data = data

    def _snapshot(self) -> dict[str, list[Group]]:
        return {
            name: copy_groups(groups)
            for name, groups in self._data.items()
        }

    def _commit(self, data: dict[str, list[Group]]):
        if self.path is not None:
            atomic_write_text(self.path, dumps_strategies(data))

        # 写盘失败不提交内存状态。
        self._data = data

    def provinces(self) -> list[str]:
        return list(self._data)

    def get_province_groups(self, name: str) -> list[Group]:
        return copy_groups(self._data.get(name, []))

    def add_province(self, name: str) -> bool:
        name = name.strip()

        if not name or name in self._data:
            return False

        data = self._snapshot()
        data[name] = []
        self._commit(data)
        return True

    def rename_province(self, old: str, new: str) -> bool:
        new = new.strip()

        if old not in self._data or not new:
            return False

        if old == new:
            return True

        if new in self._data:
            return False

        data = {
            new if name == old else name: copy_groups(groups)
            for name, groups in self._data.items()
        }

        self._commit(data)
        return True

    def delete_province(self, name: str) -> bool:
        if name not in self._data:
            return False

        data = self._snapshot()
        del data[name]
        self._commit(data)
        return True

    def add_group(
        self,
        province: str,
        name: str,
        months: list[int],
        periods: list[Period],
    ) -> bool:
        if province not in self._data:
            return False

        group = _check_group({
            "name": name,
            "months": list(months),
            "periods": list(periods),
        })

        # v3.2.31fix: 同省内策略组名称唯一（原允许重名 → delete/edit 只打到第一个）。
        if any(g["name"] == group["name"] for g in self._data[province]):
            return False

        if months_overlap(self._data[province], group["months"]):
            return False

        data = self._snapshot()
        data[province].append(group)
        self._commit(data)
        return True

    def update_group(
        self,
        province: str,
        old_name: str,
        new_name: str,
        months: list[int],
        periods: list[Period],
    ) -> bool:
        groups = self._data.get(province, [])

        index = next(
            (i for i, g in enumerate(groups) if g["name"] == old_name),
            None,
        )

        if index is None:
            return False

        group = _check_group({
            "name": new_name,
            "months": list(months),
            "periods": list(periods),
        })

        # v3.2.31fix: 改名后不能与其他组重名（排除自身）。
        if any(i != index and g["name"] == group["name"] for i, g in enumerate(groups)):
            return False

        if months_overlap(groups, group["months"], exclude_index=index):
            return False

        data = self._snapshot()
        data[province][index] = group
        self._commit(data)
        return True

    def delete_group(self, province: str, name: str) -> bool:
        groups = self._data.get(province, [])

        index = next(
            (i for i, g in enumerate(groups) if g["name"] == name),
            None,
        )

        if index is None:
            return False

        data = self._snapshot()
        del data[province][index]
        self._commit(data)
        return True

    def periods_for_month(self, province: str, month: int) -> list[Period]:
        return periods_for_month(self._data.get(province, []), month)

    def to_json(self) -> str:
        return dumps_strategies(self._data)

    def import_json(self, text: str):
        self._commit(loads_strategies(text))


# ----------------------------------------------------------------------
# 旧版模板清洗：保留“缺失字段不主动填充”的行为。
# ----------------------------------------------------------------------

def _sanitize_template_settings(settings):
    if not isinstance(settings, dict):
        return {}

    out = dict(settings)

    def _num(key, default):
        v = out.get(key, default)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            out[key] = default

    def _boolean(key, default):
        v = out.get(key, default)
        if not isinstance(v, bool):
            out[key] = default

    def _text(key, default):
        v = out.get(key, default)
        if not isinstance(v, str):
            out[key] = default

    _num("multiplier", 1.0)
    _num("capacity_value", 0.0)
    _num("weekend_line_width", 1)
    _num("holiday_line_width", 1)

    for k in (
        "show_daily", "show_avg", "show_max_demand",
        "mark_anomalies", "billing_enabled",
        "show_weekend_bg", "dark_theme",
    ):
        _boolean(k, False if k != "show_daily" else True)

    _text("title_template", "")
    _text("filename_template", "{table_no}_{year_month}_负荷曲线")

    for k, d in (
        ("weekday_color", "#FFFFFF"),
        ("weekend_color", "#E8F4FF"),
        ("holiday_color", "#FFE8E8"),
    ):
        v = out.get(k, d)

        if not isinstance(v, str) or not v.startswith("#"):
            out[k] = d

    if out.get("highlight_mode") not in (
        "none", "weekend", "holiday", "grouped",
    ):
        out["highlight_mode"] = "none"

    if out.get("legend_position") not in ("right", "bottom"):
        out["legend_position"] = "right"

    return out


sanitize_template_settings = _sanitize_template_settings


def dumps_template(settings: dict) -> str:
    return json.dumps(
        sanitize_template_settings(settings),
        ensure_ascii=False,
        indent=2,
    )


def loads_template(text: str) -> dict:
    return sanitize_template_settings(json.loads(text))
