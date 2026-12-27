"""列映射纯逻辑。禁止导入 PySide6。"""

from __future__ import annotations

import copy
import os
import re
from difflib import SequenceMatcher


FORMATS = (
    "long",
    "wide",
    "wide_transposed",
    "accumulated",
)

MULTI_FORMATS = frozenset((
    "wide",
    "wide_transposed",
    "accumulated",
))

ENCODINGS = (
    "auto",
    "utf-8",
    "utf-8-sig",
    "gb18030",
    "gbk",
    "gb2312",
    "latin1",
)

DELIMITERS = (",", ";", "\t", "|", " ")

MATCH_THRESHOLD = 0.6

FORMAT_BASIS = {
    "long": "长表格式",
    "wide": "检测到多列时间点负荷，宽表格式",
    "wide_transposed": "检测到转置宽表，日期列已自动勾选为负荷数据",
    "accumulated": "检测到正向有功示数特征，将自动差分计算功率",
}


class MappingError(ValueError):
    """应展示给用户的映射错误。"""


def load_names(value) -> list[str]:
    if value is None:
        return []

    if isinstance(value, str):
        return [value] if value else []

    return [str(v) for v in value if v is not None and str(v)]


def mapping_pattern(path: str) -> str:
    pattern = re.sub(r"\d+", "*", os.path.basename(path))

    if "*" not in pattern:
        pattern = "*" + pattern + "*"

    return pattern


def best_match(target, columns):
    """与旧版 _find_best_match 保持一致。"""

    target = str(target or "")

    # MappingState 的列名通常已经是字符串列表，避免重复构造。
    if not (
        isinstance(columns, (list, tuple))
        and all(type(c) is str for c in columns)
    ):
        columns = [str(c) for c in columns]

    if target in columns:
        return target, 1.0

    target_lower = target.lower()
    best_score = 0.0
    best_col = None

    for col in columns:
        score = SequenceMatcher(
            None,
            target_lower,
            col.lower(),
        ).ratio()

        if score > best_score:
            best_score = score
            best_col = col

            # 精确匹配已在上面检查；相似度 1.0 不可能再提高。
            if best_score == 1.0:
                break

    if best_score >= MATCH_THRESHOLD:
        return best_col, best_score

    return target, 0.0


def normalized_options(
    header_row=0,
    encoding="auto",
    delimiter=",",
):
    try:
        header_row = int(header_row)
    except (TypeError, ValueError):
        raise MappingError("标题行必须是整数。") from None

    if not 0 <= header_row <= 19:
        raise MappingError("标题行必须在第 1～20 行之间。")

    if encoding not in ENCODINGS:
        raise MappingError("不支持的文件编码。")

    if delimiter not in DELIMITERS:
        raise MappingError("不支持的分隔符。")

    return {
        "header_row": header_row,
        "encoding": encoding,
        "delimiter": delimiter,
    }


def empty_form(columns, fmt="long"):
    columns = list(columns or [])
    first = columns[0] if columns else ""

    return {
        "format_type": fmt if fmt in FORMATS else "long",
        "date_col": first,
        "time_col": "",
        "asset_col": "",
        "load_col": first,
        "load_list": [],
        "long_acc": False,
    }


class MappingState:
    """一个工作表的一份编辑状态。

    列数据和用户编辑数据分开存放，避免撤销时复制大量样例。
    """

    def __init__(
        self,
        columns=(),
        *,
        initial_format=None,
        options=None,
    ):
        self.columns = [str(c) for c in columns]

        self.options = normalized_options(
            **(options or {})
        )

        self.form = empty_form(
            self.columns,
            initial_format,
        )

        self.marks = {}
        self.message = ""
        self.format_failed = initial_format not in FORMATS
        self._before_auto = None

    @property
    def can_undo(self):
        return self._before_auto is not None

    @property
    def multi(self):
        return self.form["format_type"] in MULTI_FORMATS

    def snapshot(self):
        return {
            "form": copy.deepcopy(self.form),
            "marks": copy.deepcopy(self.marks),
            "message": self.message,
            "format_failed": self.format_failed,
        }

    def restore(self, state):
        self.form = copy.deepcopy(state["form"])
        self.marks = copy.deepcopy(state["marks"])
        self.message = state["message"]
        self.format_failed = state["format_failed"]

    def save_before_auto(self):
        self._before_auto = self.snapshot()

    def undo(self):
        if self._before_auto is None:
            return False

        state = self._before_auto
        self._before_auto = None

        self.restore(state)
        self.message = "已撤销智能识别"

        return True

    def set_format(self, fmt):
        if fmt not in FORMATS:
            raise MappingError("不支持的数据格式。")

        self.form["format_type"] = fmt
        self.format_failed = False

        if fmt in MULTI_FORMATS:
            self.form["time_col"] = ""

    def set_field(self, key, value):
        if key == "format_type":
            self.set_format(str(value))
            return

        if key == "long_acc":
            self.form[key] = bool(value)
            return

        if key not in (
            "date_col",
            "time_col",
            "asset_col",
            "load_col",
        ):
            raise MappingError("未知映射字段。")

        value = str(value or "")

        if value and value not in self.columns:
            raise MappingError(f"列名不存在：{value}")

        if key == "time_col" and self.multi:
            value = ""

        self.form[key] = value
        self.marks.pop(key, None)

    def toggle_load(self, name, checked):
        if name not in self.columns:
            raise MappingError(f"列名不存在：{name}")

        selected = set(self.form["load_list"])

        if checked:
            selected.add(name)
        else:
            selected.discard(name)

        # 保持原始工作表中的列顺序。
        self.form["load_list"] = [
            col for col in self.columns if col in selected
        ]

        self.marks.pop("load_list", None)

    def _mark(self, key, name):
        if not name:
            return

        values = self.marks.setdefault(key, [])

        if name not in values:
            values.append(name)

    def apply_record(
        self,
        record,
        *,
        fuzzy=False,
        basis="",
    ):
        """将推荐或历史配置应用到当前列集合。

        返回 False 表示日期列无法匹配，不能使用该配置。
        """

        if not isinstance(record, dict):
            return False

        date_name = str(record.get("date_col") or "")

        if not date_name:
            return False

        notes = []
        column_set = set(self.columns)

        def resolve(value, label):
            name = str(value or "")

            if not name:
                return ""

            if name in column_set:
                return name

            if not fuzzy:
                return ""

            matched, score = best_match(name, self.columns)

            if score >= MATCH_THRESHOLD:
                notes.append(
                    f"{label}“{name}”→“{matched}”"
                    f"（相似度 {score:.2f}）"
                )
                return matched

            return ""

        date_col = resolve(date_name, "日期列")

        if not date_col:
            return False

        fmt = record.get("format_type", "long")

        if fmt not in FORMATS:
            fmt = "long"

        self.marks = {}
        self.set_format(fmt)

        self.form["date_col"] = date_col
        self._mark("date_col", date_col)

        asset = resolve(record.get("asset_col"), "资产列")
        self.form["asset_col"] = asset
        self._mark("asset_col", asset)

        if self.multi:
            self.form["time_col"] = ""
        else:
            time = resolve(record.get("time_col"), "时间列")
            self.form["time_col"] = time
            self._mark("time_col", time)

        loads = []
        selected = set()

        for name in load_names(record.get("load_col")):
            matched = resolve(name, "负荷列")

            if matched and matched not in selected:
                selected.add(matched)
                loads.append(matched)

        if self.multi:
            # 输出仍按工作表原始列顺序；集合只负责成员判断。
            self.form["load_list"] = [
                c for c in self.columns if c in selected
            ]

            if self.form["load_list"]:
                # 与逐个 _mark() 一致：保持顺序，并去除重复列名。
                self.marks["load_list"] = list(
                    dict.fromkeys(self.form["load_list"])
                )

        else:
            self.form["load_col"] = loads[0] if loads else ""
            self._mark("load_col", self.form["load_col"])

        if fmt == "long" and "convert_accumulated" in record:
            self.form["long_acc"] = bool(
                record["convert_accumulated"]
            )

        self.format_failed = False
        self.message = basis

        if notes:
            self.message += "；" + "；".join(notes)

        return True

    def recommend(
        self,
        smart=None,
        historical=None,
        *,
        manual=False,
    ):
        """统一推荐管道：智能分类 → 历史匹配 → 手动兜底。"""

        self.save_before_auto()

        if smart and "date_col" in smart:
            fmt = smart.get("format_type", "long")

            basis = FORMAT_BASIS.get(
                fmt,
                FORMAT_BASIS["long"],
            )

            if self.apply_record(
                smart,
                fuzzy=False,
                basis=f"已自动推荐（智能识别：{basis}）",
            ):
                return True

        if historical:
            if self.apply_record(
                historical,
                fuzzy=True,
                basis="已自动推荐（历史配置匹配）",
            ):
                return True

        self.marks = {}

        if not manual:
            self.message = "未找到推荐配置，请手动选择"
            return False

        cols = self.columns

        self.form["date_col"] = next(
            (
                col for col in cols
                if "日期" in col or "date" in col.lower()
            ),
            cols[0] if cols else "",
        )

        self.form["asset_col"] = next(
            (
                col for col in cols
                if any(word in col for word in ("资产", "户号", "表号"))
            ),
            "",
        )

        self.form["load_col"] = (
            cols[1] if len(cols) > 1 else ""
        )

        self.message = "无法自动识别，已选常用字段，请核对。"

        return False

    def apply_last(self, record):
        if not record:
            raise MappingError("没有找到上次使用的映射配置。")

        self.save_before_auto()

        if not self.apply_record(
            record,
            fuzzy=True,
            basis="已应用上次配置",
        ):
            raise MappingError("上次配置的日期列无法匹配当前工作表。")

    def result(
        self,
        *,
        all_sheets=False,
        all_files=False,
        is_csv=False,
    ):
        form = self.form
        fmt = form["format_type"]

        if fmt not in FORMATS:
            raise MappingError("请选择有效的数据格式。")

        def selected_name(value):
            raw = str(value or "")
            stripped = raw.strip()

            if not stripped:
                return ""

            # 真实表头可能带空格；优先保留用户选择的精确列名。
            return raw if raw in self.columns else stripped

        date = selected_name(form["date_col"])

        if not date:
            raise MappingError("必须选择日期列！")

        if date not in self.columns:
            raise MappingError("选择的日期列已不存在，请刷新列名。")

        if self.multi:
            selected = set(form["load_list"])

            loads = [
                c for c in self.columns if c in selected
            ]

            if not loads:
                raise MappingError(
                    "宽表/示数表格式必须至少勾选一个负荷列！"
                )

            time = None

        else:
            load = selected_name(form["load_col"])

            if not load:
                raise MappingError("必须选择负荷列！")

            if load not in self.columns:
                raise MappingError("选择的负荷列已不存在，请刷新列名。")

            loads = [load]
            time = selected_name(form["time_col"]) or None

            if load == date:
                raise MappingError("负荷列不能与日期列相同，请重新选择。")

        asset = selected_name(form["asset_col"]) or None

        for name in (time, asset):
            if name is not None and name not in self.columns:
                raise MappingError(f"列名已不存在：{name}")

        result = {
            "date_col": date,
            "time_col": time,
            "asset_col": asset,
            "load_col": loads,
            "format_type": fmt,
            "header_row": self.options["header_row"],
            "delimiter": (
                self.options["delimiter"] if is_csv else ","
            ),
            "convert_accumulated": (
                fmt == "accumulated"
                or (
                    fmt == "long"
                    and bool(form["long_acc"])
                )
            ),
        }

        if all_sheets:
            result["__apply_to_all_sheets"] = True
            result["__base_mapping"] = copy.deepcopy(result)

        if all_files:
            result["__apply_to_all_files"] = True

        return result


def pack_mapping_reply(sheet, mapping, encoding="auto"):
    """Runner 应答协议集中适配点。

    mapping 内部保留旧 MappingDialog.result 的字段口径。
    encoding 独立传递，不污染旧映射字段。
    """

    return {
        "sheet": sheet,
        "mapping": copy.deepcopy(mapping),
        "encoding": encoding,
        "apply_all_sheets": bool(
            mapping.get("__apply_to_all_sheets")
        ),
        "apply_all_files": bool(
            mapping.get("__apply_to_all_files")
        ),
    }
