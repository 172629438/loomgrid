"""Ultra 绘图标题、文件名模板兼容层。"""

from __future__ import annotations

import re
from functools import lru_cache
from importlib import import_module


@lru_cache(maxsize=None)
def _resolve_cleaner(private_name, public_name):
    for module_name in (
        "plotting.naming",
        "pro_max.plot.ultra_plot",
        "pro_max.plot.ultra_ingest",
    ):
        try:
            module = import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name == module_name:
                continue
            raise

        for name in (private_name, public_name):
            target = getattr(module, name, None)

            if callable(target):
                return target

    raise AttributeError(
        f"仓库命名模块未提供 {private_name} / {public_name}"
    )


def _clean_plot(value):
    cleaner = _resolve_cleaner("_clean_plot", "clean_plot")
    return cleaner(value)


def _sanitize_name(value):
    cleaner = _resolve_cleaner("_sanitize_name", "sanitize_name")
    return cleaner(value)


def parse_title_template(template, ctx):
    """仅替换 Ultra 支持的四个占位符；未知占位符保留。"""
    for key in ("year_month", "table_no", "asset", "sheet"):
        template = template.replace(
            f"{{{key}}}",
            str(ctx.get(key, "")),
        )

    return _clean_plot(template.strip())


def _clean_fabricated_year(ym: str) -> str:
    match = re.match(r"(0001|1900)-(\d{2})", ym)

    if match:
        return match.group(2)

    return ym


def generate_default_title(ctx):
    parts = []

    if ctx.get("table_no"):
        parts.append(f"表号{ctx['table_no']}")

    if ctx.get("asset"):
        parts.append(str(ctx["asset"]))

    year_month = _clean_fabricated_year(
        ctx.get("year_month", "")
    )

    parts.append(year_month)

    return "_".join(parts)


def generate_filename(template, ctx, ext=".png"):
    raw = parse_title_template(template, ctx)
    return _sanitize_name(raw) + ext
