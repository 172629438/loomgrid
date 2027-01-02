"""Pro Max B1: 文件读取、表格识别、标准化及负荷指纹兼容入口。"""

from __future__ import annotations

from functools import lru_cache
from importlib import import_module
from typing import Any


_INGEST_MODULES = (
    "pro_max.analysis.ingest_helpers",
    "pro_max.plot.ultra_ingest",
    "core.ingest",
)

_DIAGNOSTIC_MODULES = (
    "algorithms.diagnostics",
)

_INGEST_API = (
    # B1-01: 文件读取
    "_detect_csv_delimiter",
    "_detect_enc",
    "_get_excel_engine",
    "_safe_read_excel",
    "_safe_excel_sheets",
    "get_columns_fast",
    "_read_file_full",
    "_read_excel_full",
    "_read_excel_chunked",
    "_finalize_df_columns",
    "_scan_file_worker",

    # B1-02: 宽表、转置及累计示数
    "_detect_wide_matrix",
    "_detect_transposed_wide",
    "_wide_row_accumulated_to_power",
    "_convert_accumulated_to_power",

    # B1-03: 列分类、格式检测
    "_smart_classify_columns",
    "_smart_classify_columns_basic",
    "_detect_file_format_type",
    "_detect_accumulated_pattern",
    "_detect_accumulated_pattern_basic",
    "_classify_check_accumulated",

    # B1-04: 长表标准化及辅助函数
    "_parse_long_to_standard",
    "_audit_dropped_rows",
    "_normalize_asset",
    "_clean_series",
    "_safe_get_col",
    "_to_dt",
)

_DIAGNOSTIC_API = (
    "analyze_load_fingerprint",
    "match_fingerprint_to_industry",
)

__all__ = [
    *_INGEST_API,
    *_DIAGNOSTIC_API,
    "resolve_ingest_backends",
]


@lru_cache(maxsize=None)
def _resolve(name: str) -> tuple[str, Any]:
    if name in _INGEST_API:
        candidates: tuple[str, ...] = _INGEST_MODULES
    elif name in _DIAGNOSTIC_API:
        candidates = _DIAGNOSTIC_MODULES
    else:
        raise AttributeError(name)

    for module_name in candidates:
        try:
            module = import_module(module_name)
        except ModuleNotFoundError as exc:
            # 仅跳过候选模块自身（或其父包）不存在的情况。
            # 若模块内部缺失依赖，必须透出真实错误。
            if exc.name == module_name or (
                exc.name and module_name.startswith(exc.name + ".")
            ):
                continue
            raise

        target = getattr(module, name, None)
        if callable(target):
            return module_name, target

    raise AttributeError(
        f"未找到数据层接口 {name!r}，已检查: "
        + ", ".join(candidates)
    )


def __getattr__(name: str) -> Any:
    _, target = _resolve(name)

    # 后续访问直接命中模块命名空间。
    globals()[name] = target
    return target


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


def resolve_ingest_backends(
    *,
    include_helpers: bool = False,
) -> dict[str, str]:
    """返回实际接口来源，供启动检查、落盘审查和对拍使用。"""
    if include_helpers:
        names: tuple[str, ...] = (*_INGEST_API, *_DIAGNOSTIC_API)
    else:
        names = (
            "_detect_csv_delimiter",
            "_detect_enc",
            "_get_excel_engine",
            "get_columns_fast",
            "_read_file_full",
            "_scan_file_worker",
            "_detect_wide_matrix",
            "_detect_transposed_wide",
            "_wide_row_accumulated_to_power",
            "_convert_accumulated_to_power",
            "_smart_classify_columns",
            "_smart_classify_columns_basic",
            "_detect_file_format_type",
            "_parse_long_to_standard",
            *_DIAGNOSTIC_API,
        )

    return {name: _resolve(name)[0] for name in names}
