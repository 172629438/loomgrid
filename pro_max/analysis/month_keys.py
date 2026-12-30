"""Pro Max 月份键 / 日期文本解析的统一口径。

支持：
- 工作数据键：`asset|2025-01`、`asset|2025/01`（asset 可含 "-"）
- 月份标签：`2025-01`、`2025/01`、`202501`、`2025-1`、`01`、`1`、`1`
- 日期文本：`2025-01-01`、`2025/1/1 00:00:00`、`20250101` → `YYYY-MM`

旧实现用 `split("-")[1]` / `[:7]`，在合法资产名或斜杠日期上会抛错或错月。
"""

from __future__ import annotations

import re

_MONTH_DASHED = re.compile(r"^(\d{4})[-/](\d{1,2})$")
_MONTH_COMPACT = re.compile(r"^(\d{4})(\d{2})$")
_MONTH_PLAIN = re.compile(r"^(\d{1,2})$")
_DATE_PREFIX = re.compile(
    r"^\s*(\d{4})[-/.](\d{1,2})(?:[-/.]\d{1,2})?(?:[ T].*)?$"
)
_DATE_COMPACT = re.compile(r"^(\d{4})(\d{2})(\d{2})?$")


def month_from_value(value) -> int:
    """从月份标签 / 工作数据键里取 1..12 的月份；无法识别抛 ValueError。"""
    if isinstance(value, bool):
        raise ValueError(f"无法识别月份：{value!r}")
    if isinstance(value, int):
        if 1 <= value <= 12:
            return value
        raise ValueError(f"月份超出范围：{value}")

    text = str(value).strip()
    if "|" in text:
        text = text.rsplit("|", 1)[-1].strip()

    match = _MONTH_DASHED.match(text)
    if match is not None:
        month = int(match.group(2))
    else:
        match = _MONTH_COMPACT.match(text)
        if match is not None:
            month = int(match.group(2))
        else:
            match = _MONTH_PLAIN.match(text)
            if match is None:
                raise ValueError(f"无法识别月份：{value}")
            month = int(match.group(1))

    if not 1 <= month <= 12:
        raise ValueError(f"月份超出范围：{value}")
    return month


def try_month_from_value(value) -> int | None:
    try:
        return month_from_value(value)
    except (TypeError, ValueError):
        return None


def year_month_key(value) -> str:
    """日期 / 月份文本 → 规范 `YYYY-MM`；无法识别时返回去空白后的原文。"""
    text = str(value).strip()

    match = _DATE_PREFIX.match(text)
    if match is not None:
        month = int(match.group(2))
        if 1 <= month <= 12:
            return f"{int(match.group(1)):04d}-{month:02d}"

    match = _DATE_COMPACT.match(text)
    if match is not None:
        month = int(match.group(2))
        if 1 <= month <= 12:
            return f"{match.group(1)}-{month:02d}"

    return text


__all__ = [
    "month_from_value",
    "try_month_from_value",
    "year_month_key",
]
