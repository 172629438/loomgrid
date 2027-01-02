# -*- coding: utf-8 -*-
"""Ultra v3.2.10 分析层迁移补全符号（2026-12-25 迁入；2026-12-30 由 ultra_legacy 更名）。

`UltraAPI` 找不到的几个符号还只存在于 `apps/负荷曲线批量生成Ultra.py`
（`_compute_data_health_score` / `_recommend_display_params` / `estimate_dr_revenue` /
`_infer_dt_minutes` / DR_ 常量 / CAP_* / ECON_* / CHARGE_MODE_* / XFMR_POWER_FACTOR）。
这里按原语义搬过来供 UltraAPI 解析；不改算法，只做迁移。
"""

from __future__ import annotations

import logging
from datetime import datetime

import numpy as np

log = logging.getLogger(__name__)

# ── 常量（与 Ultra 原值一致）────────────────────────────────
CAP_MAX_POWER_KW = 1000         # 最大推荐功率上限
CAP_MIN_POWER_KW = 50           # 最小推荐功率
CAP_PEAK_VALLEY_RATIO = 0.70    # 峰谷差覆盖比例
CHARGE_MODE_MARKET = "现货市场"
CHARGE_MODE_ONE_CYCLE = "一充一放"
CHARGE_MODE_TWO_CYCLES = "两充两放"
DQ_HEALTH_ABORT_THRESHOLD = 60  # 数据健康分低于此值中止后续计算
ECON_SYSTEM_COST_PER_KWH = 750
ECON_VAT_RATE = 0.065
XFMR_POWER_FACTOR = 0.90
CAP_DAYS_PER_YEAR = 330
DR_DEFAULT_PRICE = 2.0

DR_SUBSIDY_DB = {
    "广东": {"dr_price": 3.5, "max_hours": 200, "note": "削峰响应,补贴上限200h/年"},
    "江苏": {"dr_price": 5.0, "max_hours": 150, "note": "实时需求响应,高价鼓励快速响应"},
    "浙江": {"dr_price": 4.0, "max_hours": 180, "note": "夏季尖峰时段响应,额外补贴2元/kWh"},
    "山东": {"dr_price": 3.0, "max_hours": 200, "note": "削峰填谷双向补贴"},
    "上海": {"dr_price": 4.5, "max_hours": 160, "note": "商业楼宇空调负荷聚合响应"},
}


def _get_operating_days():
    """年运行天数（原 Ultra：读 Config.app_settings.operating_days，缺省 330）。

    GPT 复审：固定 330 是回归。这里先试读 services.config.Config；读不到再用 330。
    """
    try:
        from services.config import Config

        # v3.2.31fix: 高级模式 CAP_DAYS_PER_YEAR 覆盖作为 app setting 缺省值。
        from core.advanced_params import get_param as _adv_get
        value = Config().app_set("operating_days", _adv_get("CAP_DAYS_PER_YEAR"))
        return int(value)
    except Exception:
        try:
            from core.advanced_params import get_param as _adv_get2
            return int(_adv_get2("CAP_DAYS_PER_YEAR"))
        except Exception:
            return CAP_DAYS_PER_YEAR


def _infer_dt_minutes(time_labels, n_points):
    """推断时间步长（分钟）。"""
    if n_points < 2 or len(time_labels) < 2:
        return 15.0
    try:
        def _parse(s):
            h, m = str(s).split(":")[:2]
            return int(h) * 60 + int(m)

        dt = abs(_parse(time_labels[1]) - _parse(time_labels[0]))
        if dt == 0:
            return 15.0
        return float(dt)
    except Exception:
        return 15.0


def estimate_dr_revenue(rated_power_kw, discharge_hours, province=None,
                        effective_days=120, dr_price_override=None):
    """估算需求响应年收益（Ultra v2.26 口径）。"""
    if dr_price_override:
        dr_price = dr_price_override
    elif province and province in DR_SUBSIDY_DB:
        dr_price = DR_SUBSIDY_DB[province]["dr_price"]
    else:
        dr_price = DR_DEFAULT_PRICE
        if province and province not in DR_SUBSIDY_DB:
            log.warning(
                "省份 '%s' 未收录DR补贴标准,使用默认值 %s 元/kWh,结果仅供参考",
                province, DR_DEFAULT_PRICE,
            )

    dr_capacity = rated_power_kw * discharge_hours  # kWh
    # v3.2.31fix: 年响应小时 = 有效天数 × 每次放电时长，且不得超过该省 max_hours 上限
    # （浙江 180h/年；原 120天×11h=1320h 把回收期 3.47 年压到 1.16 年）。
    annual_hours = float(effective_days) * float(discharge_hours)
    _max_hours = None
    if province and province in DR_SUBSIDY_DB:
        _max_hours = DR_SUBSIDY_DB[province].get("max_hours")
    if _max_hours is not None and annual_hours > float(_max_hours):
        annual_hours = float(_max_hours)
    dr_revenue = rated_power_kw * dr_price * annual_hours
    return {
        "dr_price": dr_price,
        "effective_days": effective_days,
        "annual_hours": round(annual_hours, 1),
        "discharge_per_event_kwh": dr_capacity,
        "annual_dr_revenue": round(dr_revenue, 0),
        "note": (
            f'基于{province or "默认"}DR补贴{dr_price}元/kWh×{annual_hours:g}h/年估算'
            + (f'（上限{_max_hours}h）' if _max_hours is not None else '')
        ),
    }


def _recommend_display_params(load_array, time_labels=None):
    """根据负荷数据特征推荐最优显示参数。"""
    if load_array is None or load_array.size == 0:
        return {"summary": "无有效数据"}

    arr = np.asarray(load_array, dtype=np.float64)
    if arr.ndim != 2:
        return {"summary": "数据格式不支持"}

    n_days, n_points = arr.shape

    p95 = float(np.nanpercentile(arr, 95))
    y_max = round(p95 * 1.1, -1)

    suggest_highlight = "none"
    if n_days >= 7:
        suggest_highlight = "weekend"

    daily_means = np.nanmean(arr, axis=1)
    cv = float(np.std(daily_means) / max(np.nanmean(daily_means), 1))
    suggest_fit = "none"
    fit_reason = ""
    if cv > 0.3 and n_days > 10:
        suggest_fit = "kmedoids"
        fit_reason = f"日负荷变异系数{cv:.1%},建议聚类拟合识别典型模式"
    elif cv > 0.15 and n_days > 5:
        suggest_fit = "percentile_envelope"
        fit_reason = f"日负荷波动适中(cv={cv:.1%}),建议分位数包络"

    parts = []
    if y_max > 0:
        parts.append(f"建议Y轴上限: {int(y_max)}")
    if suggest_highlight != "none":
        parts.append("建议开启周末高亮")
    if suggest_fit != "none":
        parts.append(fit_reason)

    return {
        "y_max": y_max,
        "suggest_highlight": suggest_highlight,
        "suggest_fit": suggest_fit,
        "cv": round(cv, 3),
        "summary": " | ".join(parts) if parts else "数据正常,使用默认设置即可",
    }


def _compute_data_health_score(data_dict):
    """计算单个负荷数据源的健康评分(0~100 -> A~F)。Ultra 原实现照搬。"""
    if data_dict is None or "load_array" not in data_dict:
        return {"score": 0, "grade": "F", "warnings": ["无有效负荷数据"]}
    arr = np.asarray(data_dict["load_array"], dtype=np.float64)
    if arr.ndim != 2 or arr.size == 0:
        return {"score": 0, "grade": "F", "warnings": ["数据维度异常"]}
    n_days, n_points = arr.shape
    warnings = []

    date_labels = data_dict.get("date_labels", [])
    points_per_day_est = n_points
    if date_labels:
        unique_dates = len(set(d[:10] for d in date_labels))
        if unique_dates > 0:
            pts_per_day = n_days / unique_dates
            if pts_per_day > n_points:
                points_per_day_est = int(round(pts_per_day))
    arr_std = np.nanstd(arr)
    if arr_std < 1e-9 or np.allclose(arr, arr[0, 0], atol=1e-6):
        return {"score": 0, "grade": "F",
                "warnings": ["数据方差为零(所有值相同或全为零),无法进行负荷分析.请检查数据源."]}

    date_labels = data_dict.get("date_labels", [])
    if date_labels:
        unique_dates = sorted(set(d.rsplit("/", 2)[0] if "/" in d else d[:10] for d in date_labels))
        if len(unique_dates) >= 2:
            try:
                d0 = datetime.strptime(unique_dates[0].replace("-", "/"), "%Y/%m/%d")
                d1 = datetime.strptime(unique_dates[-1].replace("-", "/"), "%Y/%m/%d")
                span_days = max((d1 - d0).days + 1, len(unique_dates))
            except Exception:
                span_days = max(len(unique_dates), n_days)
        else:
            span_days = n_days
    else:
        span_days = n_days
    completeness = min(n_days / max(span_days, 1), 1.0)
    completeness_score = completeness * 40
    if completeness < 0.7:
        warnings.append(f"数据覆盖仅 {completeness*100:.0f}%,可能缺少典型季节数据")

    if points_per_day_est >= 96:
        res_score = 20
    elif points_per_day_est >= 48:
        res_score = 15
        warnings.append(f"分辨率 {points_per_day_est}点/日(建议 >=96点)")
    elif points_per_day_est >= 24:
        res_score = 10
        warnings.append(f"低分辨率 {points_per_day_est}点/日,容量计算精度下降")
    else:
        res_score = 5
        warnings.append(f"极低分辨率 {points_per_day_est}点/日,不建议用于精确测算")

    anomaly_rate = 0
    for j in range(n_points):
        col = arr[:, j]
        valid = ~np.isnan(col)
        if valid.sum() < 3:
            continue
        q1, q3 = np.percentile(col[valid], 25), np.percentile(col[valid], 75)
        iqr = q3 - q1
        if iqr > 0:
            outlier_mask = (col < q1 - 3 * iqr) | (col > q3 + 3 * iqr)
            anomaly_rate += outlier_mask.sum()
    anomaly_pct = anomaly_rate / max(n_days * n_points, 1)
    anomaly_score = max(0, 25 - anomaly_pct * 250)
    if anomaly_pct > 0.05:
        warnings.append(f"检测到 {anomaly_pct*100:.1f}% 异常数据点")

    daily_points = np.sum(~np.isnan(arr), axis=1)
    if len(daily_points) > 1 and np.std(daily_points) < 1:
        stability_score = 15
    elif len(daily_points) > 1 and np.std(daily_points) / max(np.mean(daily_points), 1) < 0.1:
        stability_score = 10
    else:
        stability_score = 5
        if len(daily_points) > 1 and np.std(daily_points) > 0:
            warnings.append("每日采样点数不一致,可能存在数据缺口")

    total = completeness_score + res_score + anomaly_score + stability_score
    total = max(0, min(100, total))
    if total >= 90:
        grade = "A"
    elif total >= 75:
        grade = "B"
    elif total >= 60:
        grade = "C"
    elif total >= 40:
        grade = "D"
    else:
        grade = "F"

    return {"score": round(total), "grade": grade, "warnings": warnings,
            "details": {"completeness": round(completeness * 100), "resolution": n_points,
                        "anomaly_pct": round(anomaly_pct * 100, 1), "n_days": n_days}}

# ── v2.16 引擎模式元数据（Ultra 原值；HTML 报告 fallback 模板要 source("ENGINE_MODE_META")）──
ENGINE_MODE_META = {
    "basic": {
        "label": "基础模式(推荐日常使用)",
        "desc": (
            "旧版稳定算法,修复所有已知bug.列映射简洁快速,充放电空间计算直接."
            "适合:日常负荷曲线查看、快速充放电空间估算、单资产定性分析."
            "启动快、依赖少、结果稳定可复现."
        ),
        "icon": "🔹",
    },
    "professional": {
        "label": "专业模式(深度分析)",
        "desc": (
            "新版全栈算法,含11步储能诊断推理链、29省分时电价自动匹配、"
            "NPV/IRR经济模型、Monte Carlo风险模拟、5种曲线拟合算法."
            "适合:储能项目前期评估、投资决策支持、批量客户筛查、详细报告输出."
            "计算量大、启动稍慢、依赖完整."
        ),
        "icon": "🔮",
    },
}

# v3.1 储能系统默认参数常量（Ultra 原值；optimizer 的贪心回退要 BESS_EFF_RT）
BESS_EFF_CH = 0.95        # 充电效率(单方向)
BESS_EFF_DIS = 0.95       # 放电效率(单方向)
BESS_EFF_RT = 0.93        # 往返效率(充×放, 用于SOC递推)

# ── v2.17 告警静默（Ultra 原语义）──────────────────────────
def is_warning_muted(warning_type: str, config=None) -> bool:
    """检查告警是否已被用户静默。"""
    if config is None:
        return False
    try:
        return warning_type in config.app_set("muted_warnings", [])
    except Exception:
        return False


def mute_warning(warning_type: str, config) -> None:
    """静默指定类型的告警。"""
    try:
        muted = list(config.app_set("muted_warnings", []))
        if warning_type not in muted:
            muted.append(warning_type)
            config.set_app("muted_warnings", muted)
    except Exception as exc:
        log.debug("保存静默告警配置失败：%s", exc)


# ── v2.26 批量项目（Ultra 原语义）──────────────────────────
def batch_process_projects(project_dirs, output_base=None, skip_animation=True):
    """v2.26: 批量处理多个项目文件夹。

    每个项目文件夹应包含 *.xlsx/*.csv 负荷数据文件 + project_config.json（可选）。
    返回 {'success': [...], 'failed': [...]}。
    """
    import glob as _glob
    import json
    import os

    from services.config import Config

    results = {"success": [], "failed": []}
    for proj_dir in project_dirs:
        proj_name = os.path.basename(proj_dir.rstrip("/\\"))
        if not os.path.isdir(proj_dir):
            results["failed"].append(f"{proj_name}: 目录不存在")
            continue
        files = []
        for ext in ("*.xlsx", "*.xls", "*.csv", "*.xlsm"):
            files.extend(_glob.glob(os.path.join(proj_dir, ext)))
        if not files:
            results["failed"].append(f"{proj_name}: 无数据文件")
            continue
        out_dir = output_base or os.path.join(proj_dir, "output")
        os.makedirs(out_dir, exist_ok=True)
        try:
            config = Config()
            config.set_app("last_output_dir", out_dir)
            if skip_animation:
                config.set_app("skip_animation", True)
            cfg_path = os.path.join(proj_dir, "project_config.json")
            if os.path.exists(cfg_path):
                with open(cfg_path, encoding="utf-8") as f:
                    proj_cfg = json.load(f)
                if "province" in proj_cfg:
                    config.set_active_province(proj_cfg["province"])
            results["success"].append(f"{proj_name}: {len(files)}个文件→{out_dir}")
        except Exception as e:
            import traceback as _tb

            results["failed"].append(f"{proj_name}: {e}\n{_tb.format_exc()}")
    return results

# ── v2.27 孤儿临时文件清理（Ultra 原语义；多一个 roots 参数方便测试）──
def _cleanup_orphan_tempfiles(roots=None):
    """清理上次崩溃残留的 loadcurve_* 临时文件；返回清理个数。"""
    import glob as _glob
    import os
    import tempfile

    cleaned = 0
    search_dirs = list(roots) if roots else [tempfile.gettempdir()]

    for search_dir in search_dirs:
        try:
            for f in _glob.glob(os.path.join(search_dir, "loadcurve_*")):
                try:
                    os.remove(f)
                    cleaned += 1
                except OSError:
                    pass
            for sub in os.listdir(search_dir):
                sub_path = os.path.join(search_dir, sub)
                if os.path.isdir(sub_path):
                    for f in _glob.glob(os.path.join(sub_path, "loadcurve_*")):
                        try:
                            os.remove(f)
                            cleaned += 1
                        except OSError:
                            pass
        except Exception:
            pass

    if cleaned > 0:
        log.info("启动时清理了 %s 个残留临时文件", cleaned)

    return cleaned
