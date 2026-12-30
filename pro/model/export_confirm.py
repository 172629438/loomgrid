"""生成确认清单的纯业务模型。

不依赖 Qt。
所有业务操作均以原始 summary idx 为标识，不使用可见表格行号。
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from .preview_settings import (
    MULTIPLIER_MAX,
    MULTIPLIER_MIN,
    valid_capacity,
    valid_multiplier,
)


FilenameGenerator = Callable[[str, dict[str, Any]], str]
NameSanitizer = Callable[[str], str]

DUPLICATE_STATUS = "同名，将自动加序号"

# 与模板/预览输入共用同一边界（pro.model.preview_settings）。
BATCH_MULT_MIN = MULTIPLIER_MIN
BATCH_MULT_MAX = MULTIPLIER_MAX


def _clean_billing_map(value: Mapping | None) -> dict[int, dict]:
    result: dict[int, dict] = {}

    for key, billing in int_key_map(value).items():
        if not isinstance(billing, Mapping):
            continue

        number = valid_capacity(billing.get("value"))

        if number is None:
            continue

        item = dict(billing)
        item["value"] = number
        result[key] = item

    return result


def int_key_map(value: Mapping | None) -> dict[int, Any]:
    """兼容直接 Python 字典以及经过 QVariantMap 的字符串键。"""
    if not value:
        return {}
    return {int(k): v for k, v in value.items()}


def wire_map(value: Mapping | None) -> dict[str, Any]:
    """用于跨越 QVariantMap 边界的索引字典。"""
    if not value:
        return {}
    return {str(k): v for k, v in value.items()}


@dataclass(slots=True)
class ExportRow:
    idx: int
    asset: str
    raw_asset: str
    month: str
    sheet: str

    checked: bool = True
    marked: bool = False
    highlight: bool = True

    multiplier_text: str = ""
    billing_text: str = ""

    custom_multiplier: bool = False
    custom_billing: bool = False

    path_preview: str = ""
    status: str = ""

    @property
    def custom(self) -> bool:
        return self.custom_multiplier or self.custom_billing


class ExportConfirmSession:
    """一次导出确认会话。

    相对于 Runner 的输入数据，本会话保有独立副本。
    取消或返回预览不会污染预览阶段的设置。
    """

    def __init__(
        self,
        payload: Mapping[str, Any],
        generate_filename: FilenameGenerator,
        sanitize_name: NameSanitizer,
    ) -> None:
        self._generate_filename = generate_filename
        self._sanitize_name = sanitize_name

        self.summaries = list(payload.get("summaries") or [])
        self.original_indices = [
            int(i) for i in (payload.get("selected_indices") or [])
        ]

        self.filename_template = str(
            payload.get("filename_template")
            or "{table_no}_{year_month}_负荷曲线"
        )
        self.title_template = str(
            payload.get("title_template")
            or "{table_no}_{year_month}_负荷曲线"
        )

        self.output_dir = str(payload.get("output_dir") or "")
        self.initial_output_dir = self.output_dir

        self.classify = bool(
            payload.get("classify_by_asset", payload.get("classify", False))
        )

        global_multiplier = valid_multiplier(
            payload.get("global_multiplier", 1.0)
        )
        self.global_multiplier = (
            1.0 if global_multiplier is None else global_multiplier
        )

        self.per_group_multiplier = {}

        for key, value in int_key_map(
            payload.get("per_group_multiplier")
        ).items():
            number = valid_multiplier(value)

            if number is not None:
                self.per_group_multiplier[key] = number

        self.per_group_billing = _clean_billing_map(
            payload.get("per_group_billing")
        )
        self.billing_dict = _clean_billing_map(
            payload.get("billing_dict")
        )

        flags = payload.get("highlight_flags")

        if flags is None:
            self.highlight_flags = {
                idx: True for idx in self.original_indices
            }
        else:
            self.highlight_flags = {
                k: bool(v)
                for k, v in int_key_map(flags).items()
            }

        self.only_custom = False
        self._anchor: int | None = None

        self.rows: list[ExportRow] = []
        self._by_idx: dict[int, ExportRow] = {}

        self._populate()

    # ------------------------------------------------------------------
    # 初始化和基础查询
    # ------------------------------------------------------------------

    def _populate(self) -> None:
        for idx in self.original_indices:
            if not 0 <= idx < len(self.summaries):
                raise ValueError(f"无效的分组索引: {idx}")

            if idx in self._by_idx:
                raise ValueError(f"重复的分组索引: {idx}")

            summary = self.summaries[idx]

            raw_asset = str(summary.get("asset_value") or "")

            row = ExportRow(
                idx=idx,
                asset=raw_asset or "未命名",
                raw_asset=raw_asset,
                month=str(summary.get("month_str") or ""),
                sheet=str(summary.get("sheet_name") or ""),
                highlight=self.highlight_flags.get(idx, True),
                custom_multiplier=idx in self.per_group_multiplier,
                custom_billing=idx in self.per_group_billing,
            )

            row.multiplier_text = self._formatted_multiplier(idx)
            row.billing_text = self._formatted_billing(idx)

            self.rows.append(row)
            self._by_idx[idx] = row

            self._update_row_preview(row)

    def row(self, idx: int) -> ExportRow:
        return self._by_idx[int(idx)]

    def effective_multiplier(self, idx: int) -> float:
        return self.per_group_multiplier.get(
            idx,
            self.global_multiplier,
        )

    def effective_billing(self, idx: int) -> dict | None:
        if idx in self.per_group_billing:
            return self.per_group_billing[idx]

        return self.billing_dict.get(idx)

    def _formatted_multiplier(self, idx: int) -> str:
        return f"{self.effective_multiplier(idx):.4f}"

    def _formatted_billing(self, idx: int) -> str:
        billing = self.effective_billing(idx)

        if not billing:
            return ""

        return f"{float(billing['value']):.2f}"

    @property
    def visible_rows(self) -> list[ExportRow]:
        if not self.only_custom:
            return list(self.rows)

        return [row for row in self.rows if row.custom]

    @property
    def total_count(self) -> int:
        return len(self.rows)

    @property
    def checked_count(self) -> int:
        return sum(row.checked for row in self.rows)

    @property
    def marked_count(self) -> int:
        return sum(row.marked for row in self.rows)

    @property
    def custom_multiplier_count(self) -> int:
        return sum(row.custom_multiplier for row in self.rows)

    @property
    def custom_billing_count(self) -> int:
        return sum(row.custom_billing for row in self.rows)

    @property
    def stats_text(self) -> str:
        return (
            f"共 {self.total_count} 张图表"
            f" | 自定义倍率: {self.custom_multiplier_count} 张"
            f" | 自定义容量: {self.custom_billing_count} 张"
        )

    # ------------------------------------------------------------------
    # 独立的行选择与生成勾选
    # ------------------------------------------------------------------

    def pick(
        self,
        idx: int,
        ctrl: bool = False,
        shift: bool = False,
    ) -> None:
        row = self.row(idx)
        visible = self.visible_rows
        visible_ids = [item.idx for item in visible]

        if idx not in visible_ids:
            return

        if shift and self._anchor in visible_ids:
            start = visible_ids.index(self._anchor)
            end = visible_ids.index(idx)

            lo, hi = sorted((start, end))

            if not ctrl:
                self.clear_marks()

            for item in visible[lo:hi + 1]:
                item.marked = True

            return

        if ctrl:
            row.marked = not row.marked
        else:
            self.clear_marks()
            row.marked = True

        self._anchor = idx

    def clear_marks(self) -> None:
        for row in self.rows:
            row.marked = False

    def set_checked(self, idx: int, value: bool) -> None:
        self.row(idx).checked = bool(value)

    def set_highlight(self, idx: int, value: bool) -> None:
        value = bool(value)
        self.row(idx).highlight = value
        self.highlight_flags[idx] = value

    def select_all(self) -> None:
        for row in self.rows:
            row.checked = True

    def deselect_all(self) -> None:
        for row in self.rows:
            row.checked = False

    def invert(self) -> None:
        for row in self.rows:
            row.checked = not row.checked

    def set_only_custom(self, value: bool) -> None:
        self.only_custom = bool(value)

    # ------------------------------------------------------------------
    # 路径预览
    # ------------------------------------------------------------------

    def _update_row_preview(self, row: ExportRow) -> None:
        context = {
            "year_month": row.month,
            "table_no": row.asset,
            "asset": row.asset,
            "sheet": row.sheet,
        }

        filename = self._generate_filename(
            self.filename_template,
            context,
        )

        if self.classify:
            subdir = (
                self._sanitize_name(row.raw_asset)
                if row.raw_asset
                else "其他"
            )
            preview = os.path.join(subdir, filename)
        else:
            preview = filename

        row.path_preview = preview

        full_path = os.path.join(
            self.output_dir,
            preview.replace("/", os.sep),
        )

        row.status = (
            DUPLICATE_STATUS
            if os.path.exists(full_path)
            else ""
        )

    def set_output_dir(self, path: str) -> None:
        """只设置目录。300ms 防抖由 Qt Bridge 管理。"""
        self.output_dir = str(path)

    def refresh_paths(self) -> None:
        for row in self.rows:
            self._update_row_preview(row)

    def create_folder(self, name: str) -> str:
        if not name:
            raise ValueError("请输入文件夹名称")

        new_dir = os.path.join(self.output_dir, name)
        os.makedirs(new_dir, exist_ok=True)

        self.output_dir = new_dir
        return new_dir

    # ------------------------------------------------------------------
    # 单元格编辑
    # ------------------------------------------------------------------

    def edit(self, idx: int, field: str, text: str) -> bool:
        row = self.row(idx)

        if field == "multiplier":
            value = valid_multiplier(text)

            if value is None:
                row.multiplier_text = self._formatted_multiplier(idx)
                return False

            self.per_group_multiplier[idx] = value
            row.multiplier_text = str(text)
            row.custom_multiplier = True

        elif field == "billing":
            text = str(text).strip()

            if not text:
                self.per_group_billing.pop(idx, None)
                row.billing_text = ""
                row.custom_billing = False

            else:
                value = valid_capacity(text)

                if value is None:
                    row.billing_text = self._formatted_billing(idx)
                    return False

                self.per_group_billing[idx] = {
                    "type": "capacity",
                    "value": value,
                }

                row.billing_text = text
                row.custom_billing = True

        else:
            raise ValueError(f"未知编辑字段: {field}")

        self._update_row_preview(row)
        return True

    # ------------------------------------------------------------------
    # 批量修改
    # ------------------------------------------------------------------

    def _marked_rows(self, reset: bool = False) -> list[ExportRow]:
        rows = [row for row in self.rows if row.marked]

        if rows:
            return rows

        if reset:
            raise ValueError("请先选中要重置的行")

        raise ValueError("请先选中要修改的行")

    def batch_multiplier(self, value: float) -> None:
        rows = self._marked_rows()

        try:
            if isinstance(value, bool):
                raise TypeError
            value = float(value)
        except (ValueError, TypeError) as exc:
            raise ValueError("请输入有效的倍率值") from exc

        if not math.isfinite(value) or not (
            BATCH_MULT_MIN <= value <= BATCH_MULT_MAX
        ):
            raise ValueError("倍率必须在 0.01 到 10000000.00 之间")

        # 对应旧 QDoubleSpinBox 的默认两位小数精度。
        value = float(f"{value:.2f}")

        for row in rows:
            self.per_group_multiplier[row.idx] = value

            row.multiplier_text = f"{value:.4f}"
            row.custom_multiplier = True

            self._update_row_preview(row)

    def batch_billing(self, text: str) -> bool:
        rows = self._marked_rows()
        text = str(text).strip()

        if text:
            value = valid_capacity(text)

            if value is None:
                # 旧版批量容量遇到非法输入时跳过，不写入。
                return False
        else:
            value = None

        for row in rows:
            if value is None:
                self.per_group_billing.pop(row.idx, None)
                row.billing_text = ""
                row.custom_billing = False

            else:
                row.billing_text = f"{value:.2f}"

                # 表格显示是旧版确认结果的最终取值来源。
                self.per_group_billing[row.idx] = {
                    "type": "capacity",
                    "value": float(row.billing_text),
                }
                row.custom_billing = True

            self._update_row_preview(row)

        return True

    def reset_custom(self) -> None:
        rows = self._marked_rows(reset=True)

        for row in rows:
            idx = row.idx

            if idx in self.per_group_multiplier:
                self.per_group_multiplier.pop(idx, None)

                row.multiplier_text = f"{self.global_multiplier:.4f}"
                row.custom_multiplier = False

            if idx in self.per_group_billing:
                self.per_group_billing.pop(idx, None)

                # 旧版 _reset_custom 明确将容量单元格清空。
                row.billing_text = ""
                row.custom_billing = False

            self._update_row_preview(row)

    # ------------------------------------------------------------------
    # 会话结果
    # ------------------------------------------------------------------

    def result(self, ensure_directory: bool = True) -> dict[str, Any]:
        indices: list[int] = []
        multipliers: dict[int, float] = {}
        billings: dict[int, dict] = {}

        for row in self.rows:
            if not row.checked:
                continue

            idx = row.idx
            indices.append(idx)

            multiplier = valid_multiplier(row.multiplier_text)

            if multiplier is None:
                multiplier = valid_multiplier(
                    self.effective_multiplier(idx)
                )

            if multiplier is None:
                multiplier = self.global_multiplier

            multipliers[idx] = multiplier

            text = row.billing_text.strip()

            if text:
                bill_value = valid_capacity(text)

                if bill_value is None:
                    continue

                billings[idx] = {
                    "type": "capacity",
                    "value": bill_value,
                }

        if not indices:
            raise ValueError("请至少勾选一项")

        if ensure_directory and not os.path.isdir(self.output_dir):
            os.makedirs(self.output_dir, exist_ok=True)

        return {
            "indices": indices,
            "multipliers": multipliers,
            "billings": billings,
            "output_dir": self.output_dir,
            "highlight_flags": dict(self.highlight_flags),
        }

    def return_result(self) -> dict[str, Any]:
        """返回预览只提交高亮，不提交其他临时编辑。"""
        return {
            "__return_to_preview__": True,
            "highlight_flags": dict(self.highlight_flags),
        }


def apply_confirm_billings(
    selected_indices: list[int],
    billings: Mapping | None,
    per_group_billing: dict[int, dict],
    billing_dict: dict[int, dict],
) -> None:
    """把确认清单中的完整容量结果应用到 Runner。

    关键：确认清单中明确为空的容量，不能在生成时因为
    billing_dict 的回退逻辑而再次出现。
    """
    confirmed = int_key_map(billings)

    for idx in selected_indices:
        idx = int(idx)

        if idx not in confirmed:
            per_group_billing.pop(idx, None)
            billing_dict.pop(idx, None)

    for idx, billing in confirmed.items():
        per_group_billing[idx] = dict(billing)
