from __future__ import annotations

import logging
import math
import os
import re
from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

log = logging.getLogger(__name__)

FORMATS = ("long", "wide", "wide_transposed", "accumulated")

ENCODINGS = (
    "auto", "utf-8", "utf-8-sig", "gb18030",
    "gbk", "gb2312", "latin1",
)

DELIMITERS = (",", ";", "\t", "|", " ")


@dataclass(frozen=True, slots=True)
class DialogTools:
    """绑定 Pro Max 已有实现。这里不复制分析算法。"""

    generate_filename: Callable
    sanitize_name: Callable
    get_columns_fast: Callable
    get_pd: Callable
    detect_enc: Callable
    smart_classify_columns: Callable
    detect_wide_matrix: Callable
    normalize_time_column_name: Callable
    parse_min: Callable
    invalid_minutes: int
    looks_like_date: Callable


def _int_keys(data: Mapping | None) -> dict:
    return {int(k): deepcopy(v) for k, v in (data or {}).items()}


def _attr(obj: Any, name: str, default: Any = "") -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _as_columns(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value else []
    return [str(v) for v in value if v is not None and str(v)]


@dataclass(slots=True)
class ExportRow:
    index: int
    asset: str
    month: str
    preview: str
    mult_text: str
    bill_text: str
    checked: bool = True
    overwrite: bool = False


class ExportSession:
    """一次确认窗口的独立草稿。取消不修改调用方的数据。"""

    def __init__(
        self,
        tools: DialogTools,
        all_summaries: Sequence | Mapping,
        selected_indices: Sequence[int],
        filename_tpl: str,
        title_tpl: str,
        output_dir: str,
        classify: bool,
        per_group_multiplier: Mapping | None = None,
        per_group_billing: Mapping | None = None,
        billing_dict: Mapping | None = None,
        global_multiplier: float = 1.0,
        highlight_flags: Mapping | None = None,
        config_manager: Any = None,
        quick_mode: bool = False,
    ):
        self.tools = tools
        self.all_summaries = all_summaries
        self.order = [int(i) for i in selected_indices]
        self.filename_tpl = filename_tpl
        self.title_tpl = title_tpl
        self.output_dir = str(output_dir)
        self.classify = bool(classify)
        self.config_manager = config_manager
        self.quick_mode = bool(quick_mode)

        self.mult = _int_keys(per_group_multiplier)
        self.bill = _int_keys(per_group_billing)
        self.billing_dict = _int_keys(billing_dict)
        self.global_multiplier = float(global_multiplier)

        self.highlight_flags = (
            _int_keys(highlight_flags)
            if highlight_flags is not None
            else {i: True for i in self.order}
        )

        self.rows: dict[int, ExportRow] = {}
        self.marked: set[int] = set()
        self.anchor: int | None = None
        self.custom_only = False

        for i in self.order:
            summary = self._summary(i)
            asset = str(_attr(summary, "asset_value") or "未命名")
            month = str(_attr(summary, "month_str"))
            self.rows[i] = ExportRow(
                index=i,
                asset=asset,
                month=month,
                preview="",
                mult_text=f"{self.effective_multiplier(i):.4f}",
                bill_text=self._effective_bill_text(i),
            )

        # 统一生成文件名预览并检查覆盖，避免构造阶段重复生成。
        self.refresh_paths()

    def _summary(self, i: int) -> Any:
        source = self.all_summaries
        if isinstance(source, Mapping):
            if i in source:
                return source[i]
            return source[str(i)]
        return source[i]

    def _preview(self, i: int) -> str:
        s = self._summary(i)
        asset = _attr(s, "asset_value")
        ctx = {
            "year_month": _attr(s, "month_str"),
            "table_no": asset or "未命名",
            "asset": asset or "未命名",
            "sheet": _attr(s, "sheet_name"),
        }
        name = self.tools.generate_filename(self.filename_tpl, ctx)
        if not self.classify:
            return name

        folder = self.tools.sanitize_name(asset) if asset else "其他"
        return os.path.join(folder, name)

    def effective_multiplier(self, i: int) -> float:
        return self.mult.get(i, self.global_multiplier)

    def effective_billing(self, i: int) -> dict | None:
        if i in self.bill:
            return self.bill[i]
        return self.billing_dict.get(i)

    def _effective_bill_text(self, i: int) -> str:
        value = self.effective_billing(i)
        return f"{value['value']:.2f}" if value else ""

    def custom(self, i: int) -> bool:
        return i in self.mult or i in self.bill

    def visible_indices(self) -> list[int]:
        if not self.custom_only:
            return self.order.copy()
        return [i for i in self.order if self.custom(i)]

    def view(self, i: int) -> dict:
        r = self.rows[i]
        return {
            "groupIndex": i,
            "asset": r.asset,
            "month": r.month,
            "preview": r.preview,
            "multText": r.mult_text,
            "billText": r.bill_text,
            "customMult": i in self.mult,
            "customBill": i in self.bill,
            "selected": i in self.marked,
            "checked": r.checked,
            "highlight": bool(self.highlight_flags.get(i, True)),
            "overwrite": r.overwrite,
        }

    def stats(self) -> dict:
        return {
            "total": len(self.order),
            "checked": sum(self.rows[i].checked for i in self.order),
            "overwrite": sum(
                self.rows[i].checked and self.rows[i].overwrite
                for i in self.order
            ),
            "customMult": sum(i in self.mult for i in self.order),
            "customBill": sum(i in self.bill for i in self.order),
        }

    def mark(self, i: int, ctrl: bool = False, shift: bool = False):
        visible = self.visible_indices()
        if i not in visible:
            return

        if shift and self.anchor in visible:
            a = visible.index(self.anchor)
            b = visible.index(i)
            group = set(visible[min(a, b):max(a, b) + 1])
            self.marked = self.marked | group if ctrl else group
            return

        if ctrl:
            if i in self.marked:
                self.marked.remove(i)
            else:
                self.marked.add(i)
        else:
            self.marked = {i}

        self.anchor = i

    def set_filter(self, value: bool):
        self.custom_only = bool(value)
        self.prune_marks()

    def prune_marks(self):
        self.marked.intersection_update(self.visible_indices())
        if self.anchor not in self.marked:
            self.anchor = None

    def select(self, value: bool | None):
        for i in self.order:
            row = self.rows[i]
            row.checked = not row.checked if value is None else value

    def refresh_paths(self):
        for i in self.order:
            row = self.rows[i]
            row.preview = self._preview(i)
            path = os.path.join(
                self.output_dir, row.preview.replace("/", os.sep)
            )
            row.overwrite = os.path.exists(path)

    def edit(self, i: int, field: str, text: str) -> str:
        row = self.rows[i]

        if field == "mult":
            try:
                value = float(text)
                if not math.isfinite(value):
                    raise ValueError("倍率必须是有限数值")
                # v3.2.31fix: 单行编辑与 batch_multiplier 同范围（原只查 finite，可写负/0/1e12）。
                if not 0.01 <= value <= 10000000.0:
                    raise ValueError("倍率应在 0.01 至 10000000 之间")
            except (TypeError, ValueError):
                row.mult_text = f"{self.effective_multiplier(i):.4f}"
            else:
                self.mult[i] = value
                row.mult_text = text
            return row.mult_text

        if field == "bill":
            text = text.strip()
            if not text:
                self.bill.pop(i, None)
                row.bill_text = ""
                return ""

            try:
                value = float(text)
                if not math.isfinite(value):
                    raise ValueError("容量必须是有限数值")
                if value < 0:  # v3.2.31fix: 与 batch_billing 一致，负容量拒绝
                    raise ValueError("容量值不能为负数")
            except (TypeError, ValueError):
                row.bill_text = self._effective_bill_text(i)
            else:
                self.bill[i] = {"type": "capacity", "value": value}
                row.bill_text = text
            return row.bill_text

        raise ValueError(f"未知编辑字段: {field}")

    def require_marked(self) -> list[int]:
        if not self.marked:
            raise ValueError("请先选中要修改的行")
        return [i for i in self.order if i in self.marked]

    def batch_multiplier(self, text: str):
        indices = self.require_marked()
        try:
            value = float(text)
        except (TypeError, ValueError):
            raise ValueError(f"无法解析为数字: '{text}'") from None

        if not 0.01 <= value <= 10000000.0:
            raise ValueError("倍率应在 0.01 至 10000000 之间")

        # Ultra 的批量倍率控件为默认两位精度 QDoubleSpinBox。
        value = float(f"{value:.2f}")

        for i in indices:
            self.mult[i] = value
            self.rows[i].mult_text = f"{value:.4f}"

    def batch_billing(self, text: str):
        indices = self.require_marked()
        text = text.strip()

        if not text:
            for i in indices:
                self.bill.pop(i, None)
                self.rows[i].bill_text = ""
            return

        try:
            value = float(text)
        except ValueError:
            raise ValueError(f"无法解析为数字: '{text}'") from None

        if not math.isfinite(value):
            raise ValueError("容量必须是有限数值")

        if value < 0:
            raise ValueError("容量值不能为负数")

        for i in indices:
            self.bill[i] = {"type": "capacity", "value": value}
            self.rows[i].bill_text = f"{value:.2f}"

    def reset_custom(self):
        for i in self.require_marked():
            row = self.rows[i]
            if i in self.mult:
                del self.mult[i]
                row.mult_text = f"{self.global_multiplier:.4f}"
            if i in self.bill:
                del self.bill[i]
                row.bill_text = ""

    def make_folder(self, name: str):
        # v3.2.31fix（F-DIALOG-02）：校验文件夹名（.. / 分隔符 / 绝对路径 / 盘符）——
        # 复用 preview_jobs.create_child_directory；原 os.path.join 可移出输出目录。
        from pro_max.model.preview_jobs import create_child_directory

        self.output_dir = create_child_directory(self.output_dir, name)
        self.refresh_paths()

    def result(self) -> dict:
        indices = []
        multipliers = {}
        billings = {}

        for i in self.order:
            row = self.rows[i]
            if not row.checked:
                continue

            indices.append(i)
            try:
                multipliers[i] = float(row.mult_text)
            except (TypeError, ValueError):
                multipliers[i] = self.global_multiplier

            if row.bill_text.strip():
                try:
                    value = float(row.bill_text)
                except (TypeError, ValueError):
                    pass
                else:
                    billings[i] = {
                        "type": "capacity",
                        "value": value,
                    }

        if not indices:
            raise ValueError("请至少勾选一项")

        if not os.path.isdir(self.output_dir):
            os.makedirs(self.output_dir, exist_ok=True)

        return {
            "indices": indices,
            "multipliers": multipliers,
            "billings": billings,
            "output_dir": self.output_dir,
            "highlight_flags": self.highlight_flags.copy(),
        }

    def preview_result(self) -> dict:
        return {"highlight_flags": self.highlight_flags.copy()}


@dataclass(frozen=True, slots=True)
class ReadRequest:
    fp: str
    sheet: str
    header: int
    encoding: str
    delimiter: str


@dataclass(slots=True)
class ReadResult:
    columns: list[str]
    sample: Any
    sample_error: str = ""


def read_columns_and_sample(
    tools: DialogTools,
    request: ReadRequest,
) -> ReadResult:
    """可在线程池执行。除文件读操作外，不修改任何会话或 Qt 对象。"""

    fp = request.fp
    sheet = None if request.sheet == "CSV文件" else request.sheet

    cols = tools.get_columns_fast(
        fp, sheet, request.header,
        request.encoding, request.delimiter,
    )
    cols = [str(c) for c in cols]

    if not cols:
        return ReadResult([], None)

    try:
        pd = tools.get_pd()
        if os.path.splitext(fp)[1].lower() == ".csv":
            enc = request.encoding
            if enc == "auto":
                enc = tools.detect_enc(fp)
            df = pd.read_csv(
                fp,
                encoding=enc,
                sep=request.delimiter,
                header=request.header,
                nrows=200,
            )
        else:
            df = pd.read_excel(
                fp,
                sheet_name=sheet if sheet is not None else 0,
                header=request.header,
                nrows=200,
            )

        # 以现有 get_columns_fast 为列名真源。
        # pandas 自行去重可能生成 .1，而分析层使用 _1。
        if len(df.columns) == len(cols):
            df.columns = cols
        else:
            seen: dict[str, int] = {}
            names = []
            for value in df.columns:
                name = str(value)
                n = seen.get(name, 0)
                names.append(f"{name}_{n}" if n else name)
                seen[name] = n + 1
            df.columns = names

        return ReadResult(cols, df)

    except Exception as exc:
        log.exception("读取样本数据失败，智能识别将降级")
        return ReadResult(cols, None, str(exc))


class MappingSession:
    """一次字段映射窗口的完整状态。"""

    def __init__(
        self,
        tools: DialogTools,
        fp: str,
        sheet: str,
        cfg: Any = None,
        hrow: int = 0,
        multi_sheet: bool = False,
        enc: str | None = None,
        delimiter: str = ",",
        batch_multi_file: bool = False,
        initial_format_type: str | None = None,
        initial_mapping: Mapping | None = None,
    ):
        self.tools = tools
        self.fp = fp
        self.sheet = sheet
        self.cfg = cfg
        self.multi_sheet = bool(multi_sheet)
        self.batch_multi_file = bool(batch_multi_file)
        self.is_csv = os.path.splitext(fp)[1].lower() == ".csv"

        self.header = max(0, min(19, int(hrow)))
        self.encoding = enc if enc in ENCODINGS else "auto"
        self.delimiter = delimiter if delimiter in DELIMITERS else ","

        self.initial_mapping = deepcopy(dict(initial_mapping or {}))
        self.fmt = (
            initial_format_type
            if initial_format_type in FORMATS
            else "long"
        )

        self.cols: list[str] = []
        self.sample = None
        self.sample_error = ""

        self.date = ""
        self.time = ""
        self.asset = ""
        self.load = ""
        self.loads: list[str] = []

        self.save = True
        self.all_sheets = False
        self.all_files = False

        self.confidence = ""
        self.warnings: list[str] = []
        self.errors: dict[str, str] = {}
        self.pre_auto: dict | None = None
        self.wide_detected = False
        self._previews: dict[str, str] = {}

    @property
    def transposed(self) -> bool:
        return self.fmt == "wide_transposed"

    @property
    def multi(self) -> bool:
        return self.fmt != "long"

    @property
    def time_enabled(self) -> bool:
        return self.fmt in ("long", "wide_transposed")

    def request(self) -> ReadRequest:
        return ReadRequest(
            self.fp,
            self.sheet,
            self.header,
            self.encoding if self.is_csv else "auto",
            self.delimiter if self.is_csv else ",",
        )

    def populate(self, result: ReadResult, initial: bool):
        self.cols = list(result.columns)
        self.sample = result.sample
        self.sample_error = result.sample_error

        # 样本已经替换：识别结论、警告、撤销快照和列预览全部失效。
        self.errors.clear()
        self.warnings.clear()
        self.confidence = ""
        self.pre_auto = None
        self._previews.clear()

        first = self.cols[0] if self.cols else ""

        if self.date not in self.cols:
            self.date = first
        if self.time not in self.cols:
            self.time = ""
        if self.asset not in self.cols:
            self.asset = ""
        if self.load not in self.cols:
            self.load = first

        previous = set(self.loads)
        self.loads = [c for c in self.cols if c in previous]

        self.wide_detected = False
        if self.sample is not None and not self.sample.empty:
            try:
                wd, wl = self.tools.detect_wide_matrix(
                    self.sample, list(self.sample.columns)
                )
                self.wide_detected = wd is not None and wl is not None
            except Exception:
                log.exception("宽表预判失败")

        if not self.time_enabled:
            self.time = ""

        if initial and self.cols:
            self.initial_recommend()

    def preview(self, col: str) -> str:
        if not col:
            return ""
        if col in self._previews:
            return self._previews[col]

        df = self.sample
        if df is None or df.empty or col not in df.columns:
            return ""

        try:
            values = df[col].dropna().head(3).astype(str).tolist()
            text = " · ".join(v[:30] for v in values)
            result = f"↳ {text}" if text else "(空)"
        except Exception:
            result = ""

        self._previews[col] = result
        return result

    def transpose_preview(self) -> str:
        if not self.transposed or not self.time:
            return ""

        df = self.sample
        if df is None or self.time not in df.columns:
            return ""

        try:
            names = [str(c) for c in df.columns if c != self.time]
            examples = ", ".join(c[:10] for c in names[:3])
            return (
                f"转置预览: {len(names)} 列(日期) × "
                f"{len(df.index)} 行(时间点) | 示例列: {examples}"
            )
        except Exception:
            return "无法生成转置预览"

    def set_format(self, fmt: str):
        if fmt not in FORMATS:
            raise ValueError(f"未知格式: {fmt}")

        self.fmt = fmt
        self.errors.clear()

        if not self.time_enabled:
            self.time = ""

        if fmt == "long":
            self.loads.clear()

        if self.transposed and not self.time:
            self._suggest_transposed_time()

    def _suggest_transposed_time(self):
        # Ultra time_combo 第一个选项为空，所以最多检查前四列。
        for c in self.cols[:4]:
            try:
                minutes = self.tools.parse_min(
                    self.tools.normalize_time_column_name(c)
                )
            except Exception:
                continue

            if minutes != self.tools.invalid_minutes:
                self.time = c
                break

    def set_field(self, field: str, value: str):
        if field not in ("date", "time", "asset", "load"):
            raise ValueError("未知映射字段")

        if value and value not in self.cols:
            raise ValueError(f"当前列名不存在: {value}")

        if field == "time" and not self.time_enabled:
            value = ""

        setattr(self, field, value)
        self.errors.pop(field, None)

    def toggle_load(self, col: str, checked: bool):
        if col not in self.cols:
            return

        selected = set(self.loads)
        if checked:
            selected.add(col)
        else:
            selected.discard(col)

        self.loads = [c for c in self.cols if c in selected]
        self.errors.pop("load", None)

    def set_option(self, name: str, value: Any):
        if name == "header":
            self.header = max(0, min(19, int(value)))
        elif name == "encoding":
            if value in ENCODINGS:
                self.encoding = value
        elif name == "delimiter":
            if value in DELIMITERS:
                self.delimiter = value
        elif name == "save":
            self.save = bool(value)
        elif name == "allSheets":
            self.all_sheets = self.multi_sheet and bool(value)
        elif name == "allFiles":
            self.all_files = self.batch_multi_file and bool(value)
        else:
            raise ValueError(f"未知选项: {name}")

    def snapshot(self) -> dict:
        return {
            "date": self.date,
            "time": self.time,
            "asset": self.asset,
            "load": self.load,
            "loads": self.loads.copy(),
            "fmt": self.fmt,
        }

    def save_snapshot(self):
        self.pre_auto = self.snapshot()

    def undo(self):
        if self.pre_auto is None:
            return

        state = self.pre_auto
        self.date = state["date"]
        self.time = state["time"]
        self.asset = state["asset"]
        self.load = state["load"]
        self.loads = state["loads"].copy()
        self.fmt = state["fmt"]
        self.pre_auto = None
        self.errors.clear()
        self.warnings.clear()
        self.confidence = "已撤销智能识别"

    def smart(self) -> dict:
        try:
            return self.tools.smart_classify_columns(
                self.cols, self.sample
            ) or {}
        except Exception:
            log.exception("智能识别失败")
            return {}

    def initial_recommend(self):
        rec = self.smart()

        if "date_col" in rec:
            self.save_snapshot()
            self.apply_smart(rec)
            self.confidence = "已自动推荐（智能识别）"
            return

        history = None
        if self.cfg:
            history = self.cfg.recommend(self.fp, self.sheet, self.cols)

        if history:
            self.apply_history(history)
            if not self.warnings:
                self.confidence = "已自动推荐（历史配置匹配）"
            return

        missing = []
        if "date_col" not in rec:
            missing.append("日期列")
        if "load_col" not in rec:
            missing.append("负荷列")

        hint = "；".join(missing) or "日期列/负荷列"
        self.confidence = f"未找到推荐配置，请手动选择（缺少: {hint}）"

    def apply_smart(self, rec: Mapping):
        self.errors.clear()
        self.warnings.clear()

        fmt = rec.get("format_type", self.fmt)
        if fmt == "wide" and rec.get("transpose"):
            fmt = "wide_transposed"

        if fmt in FORMATS:
            self.set_format(fmt)

        for key, field in (
            ("date_col", "date"),
            ("time_col", "time"),
            ("asset_col", "asset"),
        ):
            value = rec.get(key)
            if value in self.cols:
                self.set_field(field, value)
            elif key in rec and not value and field != "date":
                self.set_field(field, "")

        if "load_col" in rec:
            loads = _as_columns(rec.get("load_col"))
            if self.multi:
                wanted = set(loads)
                self.loads = [c for c in self.cols if c in wanted]
            elif loads and loads[0] in self.cols:
                self.load = loads[0]

        if not self.time_enabled:
            self.time = ""

    def auto_recognize(self) -> bool:
        self.save_snapshot()
        rec = self.smart()

        if "date_col" in rec:
            self.apply_smart(rec)

            detail = {
                "long": "长表格式",
                "wide": "检测到多列时间点负荷，宽表格式",
                "wide_transposed": "检测到转置宽表，日期列已自动勾选为负荷数据",
                "accumulated": "检测到正向有功示数特征，将自动差分计算功率",
            }.get(self.fmt, "长表格式")

            self.confidence = (
                f"已自动推荐（智能识别）: 根据列名与数据样本推断（{detail}）"
            )
            return True

        self.date = next(
            (c for c in self.cols if "日期" in c or "date" in c.lower()),
            self.cols[0] if self.cols else "",
        )
        self.asset = next(
            (
                c for c in self.cols
                if "资产" in c or "户号" in c or "表号" in c
            ),
            "",
        )
        self.load = self.cols[1] if len(self.cols) > 1 else ""
        self.warnings.clear()
        self.confidence = "无法自动识别，已选常用字段，请核对。"
        return False

    def find_best_match(self, target: str) -> tuple[str, float]:
        if target in self.cols:
            return target, 1.0

        best = target
        score = 0.0

        for c in self.cols:
            ratio = SequenceMatcher(
                None, str(target).lower(), str(c).lower()
            ).ratio()
            if ratio > score:
                score = ratio
                best = c

        return (best, score) if score >= 0.90 else (target, 0.0)

    def _suggest(self, label: str, target: str):
        best, score = self.find_best_match(target)
        if score >= 0.90:
            self.warnings.append(
                f"{label} '{target}' → '{best}'（相似度 {score:.0%}）"
            )
        else:
            self.warnings.append(
                f"{label} '{target}' 在当前数据中不存在"
            )

    def apply_history(self, mapping: Mapping):
        self.errors.clear()
        self.warnings.clear()

        fmt = mapping.get("format_type", "long")
        if fmt == "wide" and mapping.get("transpose"):
            fmt = "wide_transposed"
        self.set_format(fmt if fmt in FORMATS else "long")

        for key, field, label in (
            ("date_col", "date", "日期列"),
            ("time_col", "time", "时间列"),
            ("asset_col", "asset", "资产列"),
        ):
            value = mapping.get(key)

            if value in self.cols:
                self.set_field(field, value)
            elif value:
                self._suggest(label, str(value))
            elif field != "date":
                self.set_field(field, "")

        loads = _as_columns(mapping.get("load_col"))

        if self.multi:
            available = set(self.cols)
            valid = set()

            for col in loads:
                if col in available:
                    valid.add(col)
                else:
                    self._suggest("负荷列", col)

            # 始终按当前文件列顺序恢复，而非历史配置顺序。
            self.loads = [c for c in self.cols if c in valid]

        elif loads:
            col = loads[0]
            if col in self.cols:
                self.load = col
            else:
                self._suggest("负荷列", col)

        if "header_row" in mapping:
            self.set_option("header", mapping["header_row"])

        if self.is_csv and "delimiter" in mapping:
            self.set_option("delimiter", mapping["delimiter"])

        if self.warnings:
            self.confidence = (
                "以下列未精确匹配，请手动确认: "
                + "；".join(self.warnings)
            )

    def last(self) -> bool:
        if not self.cfg:
            return False

        mapping = self.cfg.last_map()
        if not mapping:
            return False

        self.save_snapshot()
        self.apply_history(mapping)
        if not self.warnings:
            self.confidence = "已应用上次配置"
        return True

    def apply_visual(self, mapping: Mapping):
        self.save_snapshot()
        self.apply_smart(mapping)

        # Ultra v3.2: 文件记忆映射覆盖可视化识别结果。
        if self.initial_mapping:
            self.apply_smart(self.initial_mapping)

        self.confidence = "已应用可视化选列结果"

    def validate(self) -> dict[str, str]:
        errors = {}

        if not self.date.strip():
            errors["date"] = "日期列（必填）"

        if self.multi:
            if not self.loads:
                errors["load"] = "负荷列: 请至少勾选一列"
        elif not self.load.strip():
            errors["load"] = "负荷列（必填）"

        if self.transposed and not self.time.strip():
            errors["time"] = "时间列（转置宽表必填，作为转置索引列）"

        self.errors = errors
        return errors

    def warn_date(self):
        df = self.sample
        name = self.date.strip()

        if df is None or name not in df.columns:
            return

        try:
            values = df[name].dropna().head(20)
            if not len(values):
                return

            hits = sum(
                1 for v in values if self.tools.looks_like_date(str(v))
            )
            ratio = hits / len(values)
            if ratio < 0.3:
                log.warning(
                    "日期列「%s」仅%d%%匹配日期格式，可能选错但允许继续",
                    name, int(ratio * 100),
                )
        except Exception:
            log.exception("日期列样本校验失败，继续处理")

    def result(self) -> dict:
        errors = self.validate()
        if errors:
            raise ValueError(
                "以下字段尚未填写:\n\n"
                + "\n".join(f"• {v}" for v in errors.values())
                + "\n\n（已用红色边框标出）"
            )

        self.warn_date()

        result: dict[str, Any] = {
            "date_col": self.date.strip(),
            "time_col": self.time.strip() or None,
            "asset_col": self.asset.strip() or None,
            "load_col": (
                self.loads.copy()
                if self.multi
                else [self.load.strip()]
            ),
            "format_type": self.fmt,
            "header_row": self.header,
            "delimiter": self.delimiter if self.is_csv else ",",
            "convert_accumulated": self.fmt == "accumulated",
            "transpose": self.transposed,
        }

        if self.multi_sheet and self.all_sheets:
            result["__apply_to_all_sheets"] = True
            result["__base_mapping"] = deepcopy({
                k: v for k, v in result.items()
                if not k.startswith("__")
            })

        if self.batch_multi_file and self.all_files:
            result["__apply_to_all_files"] = True

        return result

    def persist(self, result: dict) -> str:
        if not self.cfg:
            return ""

        try:
            self.cfg.set_last_map(deepcopy(result))

            if self.save:
                pattern = re.sub(r"\d+", "*", os.path.basename(self.fp))
                if "*" not in pattern:
                    pattern = "*" + pattern + "*"

                if not self.cfg.add_map(
                    pattern, self.sheet, deepcopy(result)
                ):
                    return "配置保存失败，请检查磁盘空间或权限。"

        except Exception as exc:
            log.exception("保存字段映射失败")
            return f"配置保存失败: {exc}"

        return ""

    def view(self) -> dict:
        return {
            "filename": os.path.basename(self.fp),
            "sheet": self.sheet,
            "isCsv": self.is_csv,
            "multiSheet": self.multi_sheet,
            "batchMultiFile": self.batch_multi_file,
            "header": self.header,
            "encoding": self.encoding,
            "delimiter": self.delimiter,
            "columns": self.cols.copy(),
            "optionalColumns": [""] + self.cols,
            "format": self.fmt,
            "transposed": self.transposed,
            "multi": self.multi,
            "timeEnabled": self.time_enabled,
            "date": self.date,
            "time": self.time,
            "asset": self.asset,
            "load": self.load,
            "loads": self.loads.copy(),
            "datePreview": self.preview(self.date),
            "timePreview": self.preview(self.time),
            "assetPreview": self.preview(self.asset),
            "loadPreview": self.preview(self.load),
            "transposePreview": self.transpose_preview(),
            "confidence": self.confidence,
            "warnings": self.warnings.copy(),
            "errors": self.errors.copy(),
            "canUndo": self.pre_auto is not None,
            "save": self.save,
            "allSheets": self.all_sheets,
            "allFiles": self.all_files,
            "wideDetected": self.wide_detected,
            "hasSample": self.sample is not None and not self.sample.empty,
            "sampleError": self.sample_error,
        }
