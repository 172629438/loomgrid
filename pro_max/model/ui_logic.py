"""LoomGrid Pro Max 工作台纯逻辑。

不得导入 PySide6。
不得导入旧应用包。
不得在模块加载阶段导入 pandas / numpy / matplotlib。
"""
from __future__ import annotations

import html
import json
import math
import os
import tempfile
import threading
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any

from core.conventions import conventions_snapshot
from lgui.theme import PALETTE_NAMES, normalize_palette


def _generation_conventions_snapshot(settings):
    """从 preview_settings 筛出口径字段 → conventions_snapshot（P1-4）。

    不能直接 conventions_snapshot(settings)：cfg 里的 transformer_kva=0.0 是「未设」语义，
    而 Conventions 的校验是「None 或 >0」。
    """
    preview = settings.get("preview_settings") or {}
    source = {}

    basis = preview.get("capacity_basis")
    if basis in ("active_kw", "transformer_kva"):
        source["capacity_basis"] = basis

    pf = preview.get("power_factor")
    if isinstance(pf, (int, float)) and not isinstance(pf, bool) and 0 < pf <= 1:
        source["power_factor"] = float(pf)

    if basis == "transformer_kva":
        kva = preview.get("transformer_kva")
        if isinstance(kva, (int, float)) and not isinstance(kva, bool) and kva > 0:
            source["transformer_kva"] = float(kva)

    try:
        return conventions_snapshot(source)
    except ValueError as exc:
        return {"error": str(exc)}


SUPPORTED_SUFFIXES = frozenset({".xlsx", ".xls", ".xlsm", ".xlsb", ".csv"})
MAX_BATCH_FILES = 200
LOG_LEVELS = ("info", "warning", "error", "title", "success")
ENCODINGS = (
    "auto", "utf-8", "utf-8-sig", "gb18030",
    "gbk", "gb2312", "latin1",
)
PROJECT_FORMAT = "loomgrid-pro-max-workbench"
PROJECT_VERSION = 1

OPTIONAL_PACKAGES = {
    "scipy": "scipy",
    "chardet": "chardet",
    "chinese_calendar": "chinesecalendar",
    "psutil": "psutil",
    "openpyxl": "openpyxl",
}


def defaults() -> dict[str, Any]:
    return {
        "quick_mode": False,
        "dark_theme": True,
        "ui_palette": "obsidian",   # 界面配色：obsidian 曜石黄铜 / jade 墨玉青 / copper 赤铜岩 / steel 冷钢蓝
        "density_mode": -1,   # 界面密度：-1 跟随设计系统 / 0 标准 / 1 紧凑（第 7 轮：原来只在 QML 局部变量，重启丢）
        "chart_dark_theme": False,
        "engine_mode": "basic",
        "scan_workers": 4,
        "plot_processes": 2,
        # 兼容旧配置键：v0.7 起它表示“启用界面动效”（粒子系统已移除）。
        "enable_particles": True,
        "skip_animation": False,
        "show_welcome": True,
        "debug": False,
        "auto_open_dir": True,
        "last_output_dir": "",
        "last_csv_encoding": "auto",
        "last_multiplier": 1.0,
        # 预览结束写回的容量线默认值（preview_model.persisted_settings）；
        # 旧 defaults 没这两个键 → validated_settings 白名单丢弃 → 快速模式拿不到（verify-11-14-p1 #02）。
        "last_billing_enabled": False,
        "last_billing_value": "",
        # K8 容量线单位（共存 P1-6）：active_kw | transformer_kva
        "capacity_basis": "active_kw",
        "transformer_kva": 0.0,
        "power_factor": 0.9,
        # 口径共存（P0-3）：用户显式覆盖的口径字典（键同 Conventions 字段名）；空 = 全默认/旧行为
        "conventions": {},
        "last_province_name": "",
        "highlight_enabled_default": True,
        "show_daily": True,
        "show_avg": True,
        "show_max_demand": False,
        "highlight_mode": "none",
        "weekday_color": "#4A7FB5",
        "weekend_color": "#D57363",
        "holiday_color": "#5A9E6F",
        "weekend_line_width": 0.8,
        "holiday_line_width": 1.2,
        "show_weekend_bg": False,
        "legend_position": "right",
        "mark_anomalies": False,
        "classify_by_asset": False,
        "last_title_template": "{table_no}_{year_month}_负荷曲线",
        "last_filename_template": "{table_no}_{year_month}_负荷曲线",
        "recent_files": [],
        "recent_output_dirs": [],
        "log_dir": "",
        "window_geometry": {},
        "last_session": {},
    }


def normalize_path(path: str) -> str:
    if not path:
        return ""
    return os.path.abspath(os.path.normpath(os.path.expanduser(path)))


def path_key(path: str) -> str:
    return os.path.normcase(normalize_path(path))


def supported_file(path: str) -> bool:
    p = Path(path)
    return (
        not p.name.startswith("~$")
        and p.suffix.lower() in SUPPORTED_SUFFIXES
        and p.is_file()
    )


def human_size(size: int | None) -> str:
    if size is None or size < 0:
        return "未知"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def file_row(path: str) -> dict[str, Any]:
    try:
        size = os.path.getsize(path)
    except OSError:
        size = -1
    return {
        "path": path,
        "name": os.path.basename(path),
        "size": size,
        "sizeText": human_size(size),
        "status": "pending",
        "health": "",
        "healthDetail": "",
    }


def scan_paths(
    paths: list[str],
    existing: list[str] | None = None,
    *,
    limit: int = MAX_BATCH_FILES,
    huge_bytes: int | None = None,
    stop: threading.Event | None = None,
) -> dict[str, Any]:
    """递归扫描。

    只为前 limit 个候选保留明细，避免巨型目录造成列表内存膨胀。
    文件数量警告按候选数计算；去重在截取后执行。
    """
    seen = {path_key(p) for p in existing or []}
    rows: list[dict[str, Any]] = []
    huge: list[str] = []
    duplicates = 0
    total = 0
    errors: list[str] = []

    def stopped() -> bool:
        return stop is not None and stop.is_set()

    def on_error(exc: OSError) -> None:
        if len(errors) < 20:
            errors.append(str(exc))

    def accept(path: str) -> None:
        nonlocal duplicates, total

        if not supported_file(path):
            return

        total += 1
        if total > limit:
            return

        fp = normalize_path(path)
        key = path_key(fp)
        if key in seen:
            duplicates += 1
            return

        seen.add(key)
        row = file_row(fp)
        rows.append(row)

        if huge_bytes is not None and row["size"] > huge_bytes:
            huge.append(fp)

    for raw in paths:
        if stopped():
            break

        path = normalize_path(str(raw))
        if not path:
            continue

        if os.path.isdir(path):
            for root, dirs, names in os.walk(
                path, followlinks=False, onerror=on_error,
            ):
                if stopped():
                    break

                dirs.sort()
                names.sort()

                for name in names:
                    if stopped():
                        break
                    accept(os.path.join(root, name))
        else:
            accept(path)

    return {
        "rows": rows,
        "total": total,
        "duplicates": duplicates,
        "huge": huge,
        "overflow": total > limit,
        "errors": errors,
        "cancelled": stopped(),
    }


def update_recent(
    previous: list[str],
    additions: list[str],
    limit: int = 10,
) -> list[str]:
    # 后加入的路径优先；同一路径保留最后一次传入的原始文本。
    added_keys: set[str] = set()
    result: list[str] = []

    for path in reversed(additions):
        if not path:
            continue

        key = path_key(path)
        if key in added_keys:
            continue

        added_keys.add(key)
        result.append(path)

    if added_keys:
        # 仅移除被本次新增项覆盖的历史记录。
        # 不主动改变 previous 内其他重复项的既有语义。
        result.extend(
            path for path in previous
            if path_key(path) not in added_keys
        )
    else:
        result.extend(previous)

    return result[:limit]


def positive_float(value: Any, fallback: float = 1.0) -> float:
    try:
        n = float(value)
        return n if math.isfinite(n) and n > 0 else fallback
    except (TypeError, ValueError, OverflowError):
        return fallback


def memory_estimate(
    total_bytes: int,
    available_bytes: int,
) -> dict[str, Any]:
    estimated = max(0, total_bytes) * 3.5
    return {
        "estimated": estimated,
        "available": max(0, available_bytes),
        "warn": available_bytes > 0 and estimated > available_bytes * 0.7,
    }


def price_age_months(version: str, now: datetime | None = None) -> int:
    current = now or datetime.now()
    try:
        stamp = datetime.strptime(version, "%Y-%m")
    except (ValueError, TypeError):
        return -1
    return (current.year - stamp.year) * 12 + current.month - stamp.month


def default_preview_settings(
    count: int,
    output_dir: str,
    settings: dict[str, Any],
    price_periods: dict | None = None,
) -> dict[str, Any]:
    """快速模式：使用保存的默认参数，不改变 UI 主题。"""
    cfg = defaults()
    cfg.update(settings or {})

    indices = list(range(max(0, count)))
    enabled = bool(cfg["highlight_enabled_default"])

    # 快速模式只接受有限、正数且口径明确的容量线。
    # kVA 换算失败时不得沿用其他口径的历史容量值。
    billing_value = 0.0

    if cfg.get("last_billing_enabled", False):
        if cfg.get("capacity_basis") == "transformer_kva":
            try:
                from services.capacity import resolve_capacity_kw

                kva = positive_float(
                    cfg.get("transformer_kva"), fallback=0.0
                )
                pf = float(cfg.get("power_factor", 0.9))

                if kva > 0 and math.isfinite(pf) and 0 < pf <= 1:
                    billing_value = positive_float(
                        resolve_capacity_kw(
                            "transformer_kva",
                            transformer_kva=kva,
                            power_factor=pf,
                        ),
                        fallback=0.0,
                    )
            except (TypeError, ValueError, OverflowError):
                billing_value = 0.0
        else:
            billing_value = positive_float(
                cfg.get("last_billing_value"), fallback=0.0
            )

    billing_value = round(billing_value, 2)
    bill = (
        {"type": "capacity", "value": billing_value}
        if billing_value > 0
        else None
    )

    return {
        "selected_indices": indices,
        "global_multiplier": positive_float(cfg["last_multiplier"]),
        "output_dir": output_dir,
        "show_daily": bool(cfg["show_daily"]),
        "show_avg": bool(cfg["show_avg"]),
        "show_max_demand": bool(cfg["show_max_demand"]),
        "highlight_mode": cfg["highlight_mode"],
        "weekday_color": cfg["weekday_color"],
        "weekend_color": cfg["weekend_color"],
        "holiday_color": cfg["holiday_color"],
        "weekend_line_width": cfg["weekend_line_width"],
        "holiday_line_width": cfg["holiday_line_width"],
        "show_weekend_bg": bool(cfg["show_weekend_bg"]),
        "legend_position": cfg["legend_position"],
        "mark_anomalies": bool(cfg["mark_anomalies"]),
        "dark_theme": bool(cfg["chart_dark_theme"]),
        "province_name": cfg["last_province_name"],
        "title_template": cfg["last_title_template"],
        "filename_template": cfg["last_filename_template"],
        "classify_by_asset": bool(cfg["classify_by_asset"]),
        "billing_dict": ({i: dict(bill) for i in indices} if bill else {}),
        "per_group_multiplier": {},
        "per_group_billing": {},
        "price_periods": dict(price_periods or {}),
        "highlight_flags": {i: enabled for i in indices},
        "fit_algorithm": "none",
        "enable_fit_overlay": False,
        "replace_with_fit": False,
    }


def validated_settings(raw: dict) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("配置根节点必须是对象")

    result = defaults()

    for key, base in result.items():
        if key not in raw:
            continue

        value = raw[key]

        if isinstance(base, bool):
            if type(value) is not bool:
                raise ValueError(f"{key} 必须是布尔值")
        elif isinstance(base, int):
            if type(value) is not int:
                raise ValueError(f"{key} 必须是整数")
        elif isinstance(base, float):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError(f"{key} 必须是有效数值")
        elif isinstance(base, str):
            if not isinstance(value, str):
                raise ValueError(f"{key} 必须是字符串")
        elif isinstance(base, list):
            if not isinstance(value, list) or not all(
                isinstance(p, str) for p in value
            ):
                raise ValueError(f"{key} 必须是路径列表")
        elif isinstance(base, dict) and not isinstance(value, dict):
            raise ValueError(f"{key} 必须是对象")

        result[key] = value

    if not 1 <= result["scan_workers"] <= 32:
        raise ValueError("并行处理线程数必须在 1~32 之间")

    if not 1 <= result["plot_processes"] <= 8:
        raise ValueError("绘图进程数必须在 1~8 之间")

    if result["engine_mode"] not in ("basic", "professional"):
        raise ValueError("无效的引擎模式")

    if result["density_mode"] not in (-1, 0, 1):
        raise ValueError("无效的界面密度模式（只允许 -1 / 0 / 1）")

    if result["ui_palette"] not in PALETTE_NAMES:
        # 配色是外观偏好：非法/旧版本值回退默认，不拖累整份配置校验失败。
        result["ui_palette"] = normalize_palette(result["ui_palette"])

    if result["last_csv_encoding"] not in ENCODINGS:
        raise ValueError("无效的 CSV 编码")

    if result["last_multiplier"] <= 0:
        raise ValueError("倍率必须大于 0")

    if result["highlight_mode"] not in (
        "none", "weekend", "holiday", "grouped",
    ):
        raise ValueError("无效的高亮模式")

    result["recent_files"] = result["recent_files"][:10]
    result["recent_output_dirs"] = result["recent_output_dirs"][:10]

    session = result["last_session"]
    if session:
        paths = session.get("files", [])
        if not isinstance(paths, list) or not all(
            isinstance(p, str) for p in paths
        ):
            raise ValueError("会话文件列表无效")

    return result


def atomic_write_text(path: str | Path, text: str) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp = tempfile.mkstemp(
        prefix=".loomgrid-",
        suffix=".tmp",
        dir=target.parent,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, target)
    finally:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass


def write_json(path: str | Path, data: Any) -> None:
    atomic_write_text(
        path,
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        ),
    )


def read_json(path: str | Path) -> dict:
    with open(path, encoding="utf-8-sig") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError("JSON 根节点必须是对象")
    return value


def session_state(
    files: list[str],
    output_dir: str,
    settings: dict,
) -> dict:
    return {
        "files": list(files),
        "output_dir": output_dir,
        "quick_mode": bool(settings.get("quick_mode", False)),
        "province": settings.get("last_province_name", ""),
        "strategy": settings.get("strategy"),
        "saved_at": datetime.now().isoformat(timespec="seconds"),
    }


def restorable_files(state: dict) -> list[str]:
    seen = set()
    result = []

    for path in state.get("files", []):
        if not isinstance(path, str) or not supported_file(path):
            continue
        key = path_key(path)
        if key not in seen:
            seen.add(key)
            result.append(normalize_path(path))

    return result


def project_document(
    files: list[str],
    output_dir: str,
    settings: dict,
    mappings: dict,
) -> dict:
    """Pro Max 工作台项目格式，不冒充 Ultra 的未提供格式。"""
    excluded = {
        "window_geometry", "last_session",
        "recent_files", "recent_output_dirs", "log_dir",
    }
    return {
        "format": PROJECT_FORMAT,
        "version": PROJECT_VERSION,
        "files": list(files),
        "output_dir": output_dir,
        "settings": {
            k: v for k, v in settings.items() if k not in excluded
        },
        "mappings": dict(mappings),
    }


def validate_project(doc: dict) -> dict:
    if (
        doc.get("format") != PROJECT_FORMAT
        or doc.get("version") != PROJECT_VERSION
    ):
        raise ValueError("不是受支持的 Pro Max 工作台项目格式")

    files = doc.get("files")
    if not isinstance(files, list) or not all(
        isinstance(p, str) for p in files
    ):
        raise ValueError("项目文件列表无效")

    if not isinstance(doc.get("output_dir", ""), str):
        raise ValueError("项目输出目录无效")

    if not isinstance(doc.get("mappings", {}), dict):
        raise ValueError("项目映射配置无效")

    validated_settings(doc.get("settings", {}))
    return doc


class LogBuffer:
    """有界日志队列。过滤只作用于展示，不影响磁盘记录。"""

    def __init__(self):
        self._pending = deque()
        self._history = deque(maxlen=2000)
        self._lock = threading.Lock()
        self._idle = 0
        self.dropped = 0

    def append(self, message: str, level: str = "info") -> None:
        if level not in LOG_LEVELS:
            level = "info"

        stamp = datetime.now().strftime("%H:%M:%S")
        lines = str(message).splitlines() or [""]

        with self._lock:
            for line in lines:
                self._pending.append({
                    "time": stamp,
                    "level": level,
                    "message": line,
                })

            if len(self._pending) > 5000:
                while len(self._pending) > 3000:
                    self._pending.popleft()
                    self.dropped += 1

    def flush(self, limit: int = 50) -> list[dict]:
        batch = []
        with self._lock:
            for _ in range(min(limit, len(self._pending))):
                batch.append(self._pending.popleft())

            self._history.extend(batch)
            self._idle = 0 if batch else self._idle + 1

        return batch

    @property
    def interval(self) -> int:
        return 100 if self._idle <= 5 else 500

    def history(self, level: str = "全部") -> list[dict]:
        with self._lock:
            return [
                dict(item)
                for item in self._history
                if level == "全部" or item["level"] == level
            ]

    @property
    def pending(self) -> int:
        with self._lock:
            return len(self._pending)


def write_generation_reports(
    result: dict,
    settings: dict,
    source_files: list[str],
    *,
    summaries=None,
    provider=None,
    version: str = "",
) -> dict:
    """生成报告。三个文件独立失败，不阻止已成功生成的图表。"""
    output = Path(result["output_dir"])
    output.mkdir(parents=True, exist_ok=True)

    paths = list(result.get("paths") or [])
    failed = list(result.get("failed") or [])
    summaries = list(summaries or [])

    now = datetime.now().isoformat(timespec="seconds")
    response: dict[str, Any] = {"report": "", "meta": "", "excel": "", "errors": []}

    def esc(value):
        return html.escape(str(value), quote=True)

    try:
        report = output / "生成报告.html"
        parts = [
            '<!doctype html><html lang="zh-CN"><meta charset="utf-8">',
            "<title>负荷曲线生成报告</title>",
            "<style>",
            "body{font-family:sans-serif;margin:36px}",
            "table{border-collapse:collapse;width:100%}",
            "td,th{padding:8px;border:1px solid #aaa;text-align:left}",
            "</style><body>",
            "<h1>负荷曲线批量生成报告</h1>",
            f"<p>生成时间：{esc(now)}</p>",
            f"<p>输出目录：{esc(output)}</p>",
            f"<p>成功 {len(paths)} 张，失败 {len(failed)} 张，"
            f"总计 {len(paths) + len(failed)} 张。</p>",
        ]

        if paths:
            parts.append(
                "<h2>成功列表</h2><table>"
                "<tr><th>序号</th><th>文件名</th></tr>"
            )
            for index, path in enumerate(paths, 1):
                parts.append(
                    f"<tr><td>{index}</td>"
                    f"<td>{esc(os.path.basename(str(path)))}</td></tr>"
                )
            parts.append("</table>")

        if failed:
            parts.append("<h2>失败列表</h2><ul>")
            parts.extend(f"<li>{esc(item)}</li>" for item in failed)
            parts.append("</ul>")

        parts.append("</body></html>")
        atomic_write_text(report, "".join(parts))
        response["report"] = str(report)
    except Exception as exc:
        response["errors"].append(f"HTML 报告失败：{exc}")

    try:
        meta = output / ".测算参数.json"
        preview = settings.get("preview_settings") or {}

        write_json(meta, {
            "version": version,
            "generated_at": now,
            "output_dir": str(output),
            "total_charts": len(paths),
            "failed": len(failed),
            "province": settings.get("last_province_name", ""),
            "strategy": settings.get("strategy", ""),
            "quick_mode": bool(settings.get("quick_mode")),
            "multiplier": preview.get("global_multiplier", 1.0),
            "source_files": [
                os.path.basename(p) for p in source_files
            ],
            "preview_settings": {
                key: preview[key]
                for key in (
                    "highlight_mode", "show_daily", "show_avg",
                    "show_max_demand", "dark_theme",
                    "title_template", "filename_template",
                    "classify_by_asset", "fit_algorithm",
                    "enable_fit_overlay", "replace_with_fit",
                    # K8 容量线单位（共存 P1-6）
                    "capacity_basis", "transformer_kva", "power_factor",
                )
                if key in preview
            },
            # P1-4：口径快照（version / effective）
            "conventions": _generation_conventions_snapshot(settings),
        })
        response["meta"] = str(meta)
    except Exception as exc:
        response["errors"].append(f"参数 sidecar 失败：{exc}")

    if provider is None or not summaries:
        return response

    try:
        import numpy as np
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill

        def safe_cell(value):
            text = str(value)
            if text.startswith(("=", "+", "-", "@")):
                return "'" + text
            return text

        book = Workbook()
        monthly = book.active
        monthly.title = "月度汇总"
        monthly.append([
            "月份", "天数", "日均负荷(kW)", "峰值(kW)", "谷值(kW)",
        ])

        for summary in summaries:
            data = provider.get_group_data(summary)
            if not data:
                continue

            array = np.asarray(data["load_array"], dtype=float)
            if not array.size:
                continue

            finite = np.isfinite(array)
            if not finite.any():
                continue

            # 保持原数组形状及既有 nan 统计口径。
            # 仅异常数据需要复制，避免修改 provider 持有的原始数组。
            values = array
            if not finite.all():
                values = np.where(finite, array, np.nan)

            monthly.append([
                safe_cell(getattr(summary, "month_str", "")),
                int(array.shape[0]) if array.ndim == 2 else 1,
                round(float(np.nanmean(values)), 1),
                round(float(np.nanmax(values)), 1),
                round(float(np.nanmin(values)), 1),
            ])

        exported = book.create_sheet("导出清单")
        exported.append(["文件名", "表号", "月份", "源文件"])

        for path in paths:
            exported.append([
                safe_cell(os.path.basename(str(path))), "", "", "",
            ])
        for item in failed:
            exported.append([safe_cell(f"(失败){item}"), "", "", ""])

        for sheet in (monthly, exported):
            for cell in sheet[1]:
                cell.font = Font(bold=True)
                cell.fill = PatternFill("solid", fgColor="E8EDF2")
            sheet.column_dimensions["A"].width = 24

        target = output / "储能分析明细表.xlsx"

        fd, tmp = tempfile.mkstemp(
            dir=output, prefix=".loomgrid-", suffix=".xlsx",
        )
        os.close(fd)
        try:
            book.save(tmp)
            os.replace(tmp, target)
        finally:
            try:
                os.unlink(tmp)
            except FileNotFoundError:
                pass
            book.close()

        response["excel"] = str(target)
    except Exception as exc:
        response["errors"].append(f"Excel 明细失败：{exc}")

    return response
