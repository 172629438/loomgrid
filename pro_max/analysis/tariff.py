"""Ultra 省份电价、策略转换、外部覆盖与市场价格导入。"""

from __future__ import annotations

import json
import logging
import threading
from copy import deepcopy
from datetime import datetime
from pathlib import Path

import numpy as np

from . import tariff_data as _builtin
from .tariff_periods import (
    _canon_period_type,  # noqa: F401  # UltraAPI 兼容再导出
    _expand_overnight,  # noqa: F401
    _is_seasonal_periods,
    _normalize_periods,  # noqa: F401
    _to_hour,  # noqa: F401
    _valid_periods,  # noqa: F401
)
from .province_names import canonical_tariff_name


log = logging.getLogger(__name__)

TARIFF_DB_LAST_UPDATED = _builtin.TARIFF_DB_LAST_UPDATED
TARIFF_DB_UPDATE_INTERVAL_DAYS = _builtin.TARIFF_DB_UPDATE_INTERVAL_DAYS
TARIFF_DB_STALE_DAYS = _builtin.TARIFF_DB_STALE_DAYS

CHARGE_MODE_TWO_CYCLES = _builtin.CHARGE_MODE_TWO_CYCLES
CHARGE_MODE_ONE_CYCLE = _builtin.CHARGE_MODE_ONE_CYCLE
CHARGE_MODE_SPOT = _builtin.CHARGE_MODE_SPOT

PROVINCE_TARIFF_DB = deepcopy(_builtin.PROVINCE_TARIFF_DB)

_tariff_db_lock = threading.RLock()
_background_tariff_loaded = False
_background_tariff_event = threading.Event()

_DEFAULT_MARKET_PERIODS = (
    (0, 8, "valley"),
    (8, 11, "peak"),
    (11, 13, "flat"),
    (13, 17, "peak"),
    (17, 22, "peak"),
    (22, 24, "valley"),
)


def check_tariff_db_freshness():
    """超过 90 天软警告；超过 180 天硬门禁。"""
    try:
        with _tariff_db_lock:
            last_updated = TARIFF_DB_LAST_UPDATED

        updated = datetime.strptime(last_updated, "%Y-%m-%d")
        age = (datetime.now() - updated).days
        # v3.2.31fix: 高级模式可自定义过期/提醒阈值（默认 180 / 90 天）。
        from core.advanced_params import get_param
        _stale_days = int(get_param("TARIFF_DB_STALE_DAYS"))
        _warn_days = int(get_param("TARIFF_DB_UPDATE_INTERVAL_DAYS"))

        if age > _stale_days:
            return (
                True,
                True,
                f"电价数据库已 {age} 天未更新"
                f"(建议每{_warn_days}天更新),\n"
                "部分省份电价政策可能已变更,计算结果仅供参考.",
            )

        if age > _warn_days:
            return (
                True,
                False,
                f"电价数据库已 {age} 天未更新(>{_warn_days}天),建议核实最新电价政策.",
            )

        return False, False, ""

    except Exception:
        return False, False, ""


def _safe_get_tariff_db():
    """保留 Ultra 浅拷贝接口。"""
    with _tariff_db_lock:
        return dict(PROVINCE_TARIFF_DB)


def _safe_update_tariff_db(entries: dict):
    with _tariff_db_lock:
        PROVINCE_TARIFF_DB.update(entries)


def canonical_province_name(province) -> str:
    """UI 省名 / 别名 → tariff_data 规范键（如 浙江省→浙江、冀北→河北）。"""
    return canonical_tariff_name(province)


def _resolve_entry_locked(province):
    """在 live 库中解析省份条目：精确名优先，未命中再按 canonical 名查。"""
    raw = str(province or "").strip()
    if not raw:
        return "", {}

    entry = PROVINCE_TARIFF_DB.get(raw)
    if isinstance(entry, dict):
        return raw, entry

    key = canonical_tariff_name(raw)
    entry = PROVINCE_TARIFF_DB.get(key)
    if isinstance(entry, dict):
        return key, entry
    return key, {}


def _safe_get_tariff_province(province: str):
    with _tariff_db_lock:
        return _resolve_entry_locked(province)[1].copy()


def get_tariff_entry(province: str) -> dict:
    """返回 live 电价库中该省的条目副本（省名 canonical 解析；查不到返回 {}）。"""
    return _safe_get_tariff_province(province)


def get_tariff_prices(province: str):
    """返回 (peak, valley) 元/kWh；查不到或缺字段返回 None。"""
    info = _safe_get_tariff_province(province)
    if not isinstance(info, dict):
        return None
    peak = info.get("peak")
    valley = info.get("valley")
    if peak is None or valley is None:
        return None
    try:
        return float(peak), float(valley)
    except (TypeError, ValueError):
        return None


def get_tariff_periods(province: str, month: int | None = None) -> list:
    """返回该省指定月份的原始时段列表（live 库、canonical 省名、季节按月选择）。"""
    info = _safe_get_tariff_province(province)
    raw = info.get("periods") if isinstance(info, dict) else None
    if not raw or not isinstance(raw, list):
        return []
    if _is_seasonal_periods(raw):
        selected = _select_month_periods(raw, month)
        return list(selected or [])
    return list(raw)


def get_tariff_demand_price(province: str, default: float = 30.0) -> float:
    """该省需量电价（元/kW/月）；缺省或非法时返回 default。"""
    info = _safe_get_tariff_province(province)
    try:
        value = float(info.get("demand"))
    except (TypeError, ValueError):
        return float(default)
    if value <= 0:
        return float(default)
    return value


def _select_month_periods(raw_periods, month=None):
    if not raw_periods:
        return []

    if not _is_seasonal_periods(raw_periods):
        return raw_periods

    selected_month = 1 if month is None else month

    for months, periods in raw_periods:
        if selected_month in months:
            return periods

    return raw_periods[0][1]


def tariff_to_strategy(
    province: str,
    month: int | None = None,
    as_of: str | None = None,
) -> list:
    """省份电价时段转为 Ultra 充放电策略。

    as_of（'YYYY-MM-DD'，v0.6.1 D-07）：按这一天的视角判断 effective_from 是否已生效
    （None = 今天）。测 2027 年收益时传 as_of='2027-01-01' 即按新政口径。
    """
    info = _safe_get_tariff_province(province)

    if not info or "periods" not in info:
        return []

    effective_from = info.get("effective_from")

    if effective_from:
        try:
            eff_date = datetime.strptime(effective_from, "%Y-%m-%d")
            _ref = (datetime.strptime(str(as_of)[:10], "%Y-%m-%d")
                    if as_of else datetime.now())

            if _ref < eff_date:
                log.warning(
                    "%s电价策略生效日期为%s,as_of=%s 尚未生效,"
                    "计算结果可能偏离现行政策",
                    province,
                    effective_from,
                    _ref.strftime("%Y-%m-%d"),
                )
        except ValueError:
            pass

    mode = info.get("mode", CHARGE_MODE_TWO_CYCLES)
    periods = _select_month_periods(info["periods"], month)

    strategy = []

    for start, end, ptype in periods:
        segments = (
            ((start, 24), (0, end))
            if start > end
            else ((start, end),)
        )

        for seg_start, seg_end in segments:
            if ptype in ("valley", "deep_valley"):
                action = "charge"

            elif ptype == "peak":
                action = "discharge"

            elif ptype == "flat":
                if mode == CHARGE_MODE_TWO_CYCLES:
                    action = "charge" if seg_start < 12 else "discharge"
                else:
                    action = "charge"

            else:
                # 与 Ultra 原始 tariff_to_strategy 一致：
                # 未识别电价类型不生成策略时段。
                continue

            strategy.append((seg_start, seg_end, action))

    return strategy


def get_province_presets(month: int | None = None) -> dict:
    with _tariff_db_lock:
        return {
            province: tariff_to_strategy(province, month)
            for province in PROVINCE_TARIFF_DB
        }


def _validate_tariff_periods(periods) -> bool:
    """校验平铺或按月份分层结构；不在此处做覆盖率和重叠检查。"""
    if not periods or not isinstance(periods, list):
        return False

    def valid_flat(items):
        return (
            isinstance(items, list)
            and bool(items)
            and all(
                isinstance(p, (list, tuple))
                and len(p) == 3
                and not isinstance(p[0], (list, tuple, dict))
                and not isinstance(p[1], (list, tuple, dict))
                and isinstance(p[2], str)
                for p in items
            )
        )

    if _is_seasonal_periods(periods):
        return all(
            isinstance(group, (tuple, list))
            and len(group) == 2
            and isinstance(group[0], (tuple, list))
            and bool(group[0])
            and valid_flat(group[1])
            for group in periods
        )

    return valid_flat(periods)


def _external_search_paths():
    filename = "price_strategies.json"

    return (
        Path(__file__).resolve().parent / filename,
        Path.cwd() / filename,
        Path.home() / ".powercurve" / filename,
    )


def _load_external_tariff_db(search_paths=None):
    """加载第一个有效外部库；支持 _metadata.updated。"""
    global TARIFF_DB_LAST_UPDATED

    if search_paths is None:
        search_paths = _external_search_paths()

    for raw_path in search_paths:
        path = Path(raw_path)

        if not path.is_file():
            continue

        try:
            with path.open(encoding="utf-8") as stream:
                external_db = json.load(stream)

            if not isinstance(external_db, dict) or not external_db:
                continue

            updated = None
            metadata = external_db.get("_metadata")

            if isinstance(metadata, dict) and "updated" in metadata:
                try:
                    candidate = str(metadata["updated"])
                    datetime.strptime(candidate, "%Y-%m-%d")
                    updated = candidate
                except (ValueError, TypeError):
                    pass

            entries = {}

            for pname, pdata in external_db.items():
                if pname.startswith("_"):
                    continue

                if not isinstance(pdata, dict):
                    log.warning("省份 '%s' 电价数据格式无效,跳过", pname)
                    continue

                if (
                    "periods" in pdata
                    and not _validate_tariff_periods(pdata["periods"])
                ):
                    log.warning(
                        "省份 '%s' 时段格式无效,跳过.请检查 periods 格式.",
                        pname,
                    )
                    continue

                entries[pname] = pdata

            with _tariff_db_lock:
                if updated is not None:
                    TARIFF_DB_LAST_UPDATED = updated

                PROVINCE_TARIFF_DB.update(entries)

            log.info(
                "已加载外部电价策略: %s (%d个省份)",
                path,
                len(entries),
            )
            return True

        except Exception as exc:
            log.warning("外部电价策略加载失败 %s: %s", path, exc)

    return False


def _async_load_external_tariff():
    global _background_tariff_loaded

    try:
        _load_external_tariff_db()
    except Exception:
        log.exception("异步加载外部电价失败")
    finally:
        _background_tariff_loaded = True
        _background_tariff_event.set()


def wait_for_external_tariff(timeout=None):
    """批量计算及测试可显式等待外部库加载完成。"""
    return _background_tariff_event.wait(timeout)


def _parse_market_json(path):
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream)

    entries = {}

    if isinstance(data, list):
        for entry in data:
            prov = entry.get("province", "")

            if prov:
                entries[prov] = {
                    key: value
                    for key, value in entry.items()
                    if key != "province"
                }

        return entries, {
            "count": len(entries),
            "provinces": list(entries),
            "format": "json",
        }

    if isinstance(data, dict) and "province" in data:
        prov = data.pop("province")
        entries[prov] = data

        return entries, {
            "province": prov,
            "data": data,
            "format": "json",
        }

    return {}, {"error": "无法识别的文件格式"}


def _parse_market_csv(path):
    import pandas as pd

    df = pd.read_csv(path, encoding="utf-8")
    df.columns = [str(c).lower() for c in df.columns]

    cols = list(df.columns)
    entries = {}

    if "province" in cols and "peak" in cols:
        for _, row in df.iterrows():
            prov = str(row.get("province", "")).strip()

            if not prov:
                continue

            periods_raw = row.get(
                "periods",
                row.get("periods_json", "[]"),
            )

            try:
                periods = (
                    json.loads(periods_raw)
                    if isinstance(periods_raw, str)
                    else periods_raw
                )
            except (TypeError, ValueError):
                periods = list(_DEFAULT_MARKET_PERIODS)

            entries[prov] = {
                "peak": float(row.get("peak", 1.0)),
                "valley": float(row.get("valley", 0.3)),
                "flat": float(row.get("flat", 0.6)),
                "periods": periods,
                "mode": str(row.get("mode", CHARGE_MODE_TWO_CYCLES)),
                "note": str(row.get("note", "CSV导入")),
            }

        return entries, {
            "count": len(df),
            "format": "csv",
        }

    if "hour" in cols or "time" in cols:
        price_candidates = [
            c for c in cols
            if c not in ("hour", "time")
        ]

        if not price_candidates:
            return {}, {
                "error": "未找到价格列,请确保CSV包含price列或其他价格数据列"
            }

        price_col = price_candidates[0]
        prices = df[price_col].values
        prov_name = path.stem

        entries[prov_name] = {
            "peak": float(np.max(prices)),
            "valley": float(np.min(prices)),
            "flat": float(np.median(prices)),
            "demand": 25,
            "periods": list(_DEFAULT_MARKET_PERIODS),
            "mode": CHARGE_MODE_TWO_CYCLES,
            "note": f"96点价格曲线导入({path.name})",
        }

        return entries, {
            "province": prov_name,
            "format": "csv_curve",
        }

    return {}, {"error": "无法识别的文件格式"}


def _import_market_prices_inner(filepath: str) -> dict:
    path = Path(filepath)
    ext = path.suffix.lower()

    if ext == ".json":
        entries, result = _parse_market_json(path)

    elif ext == ".csv":
        entries, result = _parse_market_csv(path)

    else:
        return {"error": "无法识别的文件格式"}

    if "error" in result:
        return result

    # 先完整解析，最后一次性提交。
    # 解析失败时数据库尚未修改，不需要清库恢复。
    if entries:
        _safe_update_tariff_db(entries)

    log.info("已导入市场化电价: %s -> %s", filepath, result)

    return result


def import_market_prices(filepath: str) -> dict:
    try:
        return _import_market_prices_inner(filepath)
    except Exception:
        log.exception(
            "市场化电价导入失败,已保留内置数据: %s",
            filepath,
        )
        return {
            "error": "导入失败,内置电价数据已回滚.请检查文件格式是否正确."
        }


# 保留 Ultra 的后台加载行为。
_ext_tariff_thread = threading.Thread(
    target=_async_load_external_tariff,
    daemon=True,
    name="ext-tariff",
)
_ext_tariff_thread.start()
