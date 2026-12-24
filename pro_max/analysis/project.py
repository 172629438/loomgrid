"""兼容 Ultra 2.15 / 2.25 / 2.28 的 .hproj 状态编解码。"""

from __future__ import annotations

import json
import logging
import os
import shutil
from datetime import datetime


log = logging.getLogger(__name__)

PROJECT_VERSION = "2.28"
SUPPORTED_VERSIONS = ("2.15", "2.25", "2.28")


def project_defaults() -> dict:
    return {
        "version": PROJECT_VERSION,
        "output_dir": "",
        "file_list": [],
        "global_multiplier": 1.0,
        "last_output_dir": "",
        "active_province": None,
        "title_template": "",
        "filename_template": "",
        "csv_encoding": "auto",
        "plot_options": {
            "highlight_mode": "none",
            "show_max_demand": False,
            "legend_position": "right",
            "mark_anomalies": False,
        },
        "mappings": {},
        "per_group_multiplier": {},
        "per_group_billing": {},
        "scan_workers": None,
        "quick_mode": False,
        "skip_animation": False,
    }


def build_project_state(
    *,
    file_list=(),
    output_dir="",
    global_multiplier=1.0,
    app_settings=None,
    active_province=None,
    mappings=None,
    last_mapping=None,
    per_group_multiplier=None,
    per_group_billing=None,
) -> dict:
    app = app_settings or {}
    state = project_defaults()

    state.update({
        "output_dir": output_dir,
        "file_list": [
            os.fspath(path)
            for path in file_list
            if path and os.path.isfile(path)
        ],
        "global_multiplier": global_multiplier,
        "last_output_dir": app.get("last_output_dir", ""),
        "active_province": active_province,
        "title_template": app.get("last_title_template", ""),
        "filename_template": app.get("last_filename_template", ""),
        "csv_encoding": app.get("last_csv_encoding", "auto"),
        "mappings": mappings or last_mapping or {},
        "per_group_multiplier": per_group_multiplier or {},
        "per_group_billing": per_group_billing or {},
        "scan_workers": app.get("scan_workers"),
        "quick_mode": app.get("quick_mode", False),
        "skip_animation": app.get("skip_animation", False),
    })

    for key, default in state["plot_options"].items():
        state["plot_options"][key] = app.get(key, default)

    return state


def resolve_output_dir(state: dict) -> str | None:
    for key in ("output_dir", "last_output_dir"):
        value = state.get(key)
        if value and os.path.isdir(value):
            return value
    return None


def save_project(state: dict, filepath) -> tuple[bool, str]:
    try:
        path = os.fspath(filepath)

        if os.path.exists(path):
            try:
                shutil.copy2(path, path + ".bak")
            except Exception:
                log.debug("项目备份失败", exc_info=True)

        payload = project_defaults()
        payload.update(state)

        payload["version"] = PROJECT_VERSION
        payload["saved_at"] = datetime.now().isoformat()
        payload["file_list"] = [
            os.fspath(fp)
            for fp in payload.get("file_list", [])
            if fp and os.path.isfile(fp)
        ]

        with open(path, "w", encoding="utf-8") as stream:
            json.dump(
                payload,
                stream,
                indent=2,
                ensure_ascii=False,
                default=str,
            )

        return True, f"项目已保存到 {os.path.basename(path)}"

    except Exception as exc:
        return False, str(exc)


def load_project(filepath) -> tuple[dict | None, str]:
    try:
        path = os.fspath(filepath)

        if not os.path.isfile(path):
            return None, "项目文件不存在"

        if os.path.getsize(path) == 0:
            return None, "项目文件为空,可能已损坏"

        try:
            with open(path, encoding="utf-8") as stream:
                raw = json.load(stream)
        except json.JSONDecodeError as exc:
            return None, f"项目文件格式错误: {exc}"

        if not isinstance(raw, dict):
            return None, "项目文件格式错误: 根元素应为JSON对象"

        if "version" not in raw:
            return None, "项目文件缺少版本号,可能已损坏"

        version = raw["version"]

        if version not in SUPPORTED_VERSIONS:
            log.warning(
                "项目文件版本 (%s) 与当前版本 (%s) 不匹配,"
                "部分设置可能无法正确恢复.",
                version,
                PROJECT_VERSION,
            )

        state = project_defaults()
        state.update(raw)

        loaded = []
        skipped = 0

        for fp in raw.get("file_list", []):
            if os.path.isfile(fp):
                loaded.append(fp)
            else:
                skipped += 1
                log.warning("项目加载:跳过不存在的文件 %s", fp)

        if skipped:
            log.warning("项目加载:%d 个文件不存在,已跳过", skipped)

        state["file_list"] = loaded
        return state, f"项目已加载({len(loaded)} 个文件)"

    except Exception as exc:
        return None, str(exc)
