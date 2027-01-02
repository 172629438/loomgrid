# -*- coding: utf-8 -*-
"""负荷模拟端点：25 个行业模板 + 参数化曲线生成。

对应 Fusion 的「负荷模拟」对话框（`_open_simulation_dialog`）。

⚠️ 名字陷阱（务必看这里）
------------------------
本端点用的 25 个模板来自 ``services/loadsim.py``（原样搬自 Fusion 主程序）。
``algorithms/loadgen.py`` 里另有一套 **10 个**行业的 ``INDUSTRY_PARAMS``
（par / lf / cv / base_load + 省份基线），**是另一个引擎**，曲线形状不同。
混用会得到「有曲线但不像真实负荷」的结果，且不会报错。

seed 语义
--------
- 请求 ``seed=null``：端点**当场生成一个随机 seed** 并回显为 ``applied_seed``，
  再以该 seed 生成。这样「应用」后用户想复现同一条曲线时，凭 ``applied_seed`` 就能重来。
- 请求带 ``seed``：原样使用，``applied_seed`` 与它一致。
- 前端必须保证「预览」与「应用」传同一个 seed，否则两条曲线不一致 —— 用户会以为程序飘了。

服务层 ``generate_load_profile(cfg, seed=None)`` 在 ``seed=None`` 时仍走全局
``np.random``（与 Fusion 完全一致）；本端点不依赖那个分支，永远显式传 seed。
"""
from __future__ import annotations

import logging
import uuid

import numpy as np
from fastapi import APIRouter
from pydantic import BaseModel, Field

from api.routes_ingest import drop_sessions_where, get_session, put_session
from api.schemas import Envelope
from services.loadsim import INDUSTRY_TEMPLATES, generate_load_profile

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/simulate", tags=["simulate"])


def _err(code: str, message: str, detail: dict | None = None) -> dict:
    return Envelope(ok=False, error={"code": code, "message": message,
                                     "detail": detail}).model_dump()


class LoadSimRequest(BaseModel):
    industry: str = Field(description="行业模板名（GET /templates 的 key）；未知名称回退到电子制造")
    avg_power_kw: float = Field(default=500.0, gt=0, description="平均功率（kW）")
    daily_load_factor: float | None = Field(
        default=None, gt=0, le=1,
        description="日负荷率（平均/最大）。省略则用模板值")
    peak_valley_ratio: float | None = Field(
        default=None, gt=0, le=1,
        description="峰谷差率。省略则用模板值")
    weekend_factor: float | None = Field(
        default=None, gt=0, le=1,
        description="周末系数。省略则用模板值")
    noise_std: float = Field(default=0.05, ge=0, le=0.5,
                             description="随机噪声标准差比例；预览建议传 0")
    pv_kw: float = Field(default=0.0, ge=0, description="叠加光伏容量（kW），0=不叠加")
    n_days: int = Field(default=365, ge=1, le=366)
    n_points: int = Field(default=96, ge=24, le=288,
                          description="每日点数：24=小时，48=半小时，96=15 分钟")
    seed: int | None = Field(
        default=None,
        description="噪声随机种子。不传则端点生成一个并回显 applied_seed。"
                    "预览与应用必须传同一个 seed，否则两条曲线不一致。")


class TemplateItem(BaseModel):
    key: str
    name: str
    daily_load_factor: float
    peak_valley_ratio: float
    weekend_factor: float
    schedule: str
    morning_peak: list
    evening_peak: list
    noon_valley: list
    description: str = Field(description="数据来源标注（模板可信度依据）")


@router.get("/templates")
def list_templates():
    """25 个行业模板的展示用参数。不含生成逻辑。"""
    items = []
    for key, t in INDUSTRY_TEMPLATES.items():
        items.append(TemplateItem(
            key=key,
            name=t.get("name", key),
            daily_load_factor=float(t["daily_load_factor"]),
            peak_valley_ratio=float(t["peak_valley_ratio"]),
            weekend_factor=float(t["weekend_factor"]),
            schedule=str(t["schedule"]),
            morning_peak=list(t["morning_peak"]),
            evening_peak=list(t["evening_peak"]),
            noon_valley=list(t["noon_valley"]),
            description=str(t.get("source", "")),
        ).model_dump())
    return {"ok": True, "data": {"count": len(items), "templates": items}, "error": None}


@router.post("/load")
def simulate_load(req: LoadSimRequest):
    """按模板生成负荷曲线。

    返回 ``applied_seed``：本次实际使用的随机种子。
    同参数 + 同 applied_seed 可完整复现这条曲线。
    """
    if req.industry not in INDUSTRY_TEMPLATES:
        log.info("模拟：未知行业 %r，回退到 电子制造", req.industry)
    # （P-opt 死代码清理：n_points 在 LoadSimRequest 里是 int（pydantic 已校验），
    #  `req.n_points % 1 != 0` 恒为 False，删掉。）
    applied_seed = int(req.seed) if req.seed is not None else int(np.random.randint(0, 2**31 - 1))

    cfg = {
        "industry": req.industry,
        "avg_power_kw": float(req.avg_power_kw),
        "noise_std": float(req.noise_std),
        "pv_kw": float(req.pv_kw),
        "n_days": int(req.n_days),
        "n_points": int(req.n_points),
    }
    # 只有显式传了才覆盖模板默认值 —— 传 None 表示「用模板自己的参数」。
    if req.daily_load_factor is not None:
        cfg["daily_load_factor"] = float(req.daily_load_factor)
    if req.peak_valley_ratio is not None:
        cfg["peak_valley_ratio"] = float(req.peak_valley_ratio)
    if req.weekend_factor is not None:
        cfg["weekend_factor"] = float(req.weekend_factor)

    try:
        data = generate_load_profile(cfg, seed=applied_seed)
    except Exception as exc:  # noqa: BLE001 - 生成失败要回可读原因，不是 500
        log.exception("模拟生成失败")
        return _err("SIM_GENERATE_FAILED", f"生成失败：{exc}")

    arr = np.asarray(data["load_array"], dtype=float)
    return {
        "ok": True,
        "data": {
            "industry": req.industry if req.industry in INDUSTRY_TEMPLATES else "电子制造",
            "requested_industry": req.industry,
            "load_array": arr.tolist(),
            "time_labels": list(data["time_labels"]),
            "date_labels": list(data["date_labels"]),
            "shape": list(arr.shape),
            "applied_seed": applied_seed,
            "config": cfg,
            "stats": {
                "min": float(np.min(arr)),
                "max": float(np.max(arr)),
                "mean": float(np.mean(arr)),
            },
        },
        "error": None,
    }


class ApplyRequest(BaseModel):
    """把一条已经生成好的模拟曲线存成一个 session，供 V4 / V3 使用。

    为什么由前端把数组传回来：数组刚由 `/load` 生成，再生成一遍可能与预览不同
    （除非前端把它当时的 seed 再传一次）。直接把预览那条传上来，能保证
    「屏幕上看到的就是落地的」——比依赖 seed 对齐少一步出错机会。
    """

    original_session_id: str = Field(
        description="被替换的真实 session。必传：用于清理同一来源的旧模拟、以及切回原始")
    load_array: list[list[float]]
    time_labels: list[str]
    date_labels: list[str]
    industry: str = Field(default="", description="行业模板名，写进 origin 供追溯")
    seed: int | None = Field(default=None, description="生成时的 applied_seed，写进 origin")
    asset: str | None = Field(default=None, description="展示名；缺省用行业名")


@router.post("/apply")
def apply_simulation(req: ApplyRequest):
    """把模拟曲线存成内存 session。

    语义（与 Fusion 一致）：
      * 原真实 session **不动**，只新建一个模拟 session；
      * 同一 `original_session_id` 下只保留 **一个** 模拟 session（先清旧的再建）。
        用户连点三次「应用」不能遗下三份，否则内存泄漏且 `get_session` 里分不清哪个是当前的。
      * 切回原始 = 前端把 current_session_id 换回 original_session_id，不是删掉模拟。
    """
    if not get_session(req.original_session_id):
        return _err("SIM_ORIGINAL_NOT_FOUND",
                    f"被替换的 session 不存在：{req.original_session_id}")

    # v3.2.31fix（F-API-05）：参差行让 np.asarray 抛 ValueError → 原本 500 INTERNAL_ERROR。
    try:
        arr: np.ndarray = np.asarray(req.load_array, dtype=float)
    except (TypeError, ValueError) as exc:
        return _err("SIM_INVALID_ARRAY", f"load_array 不是规则数值矩阵：{exc}")
    if arr.ndim != 2 or arr.size == 0:
        return _err("SIM_INVALID_ARRAY", "load_array 必须是二维非空数组")
    if not bool(np.all(np.isfinite(arr))):
        return _err("SIM_INVALID_ARRAY", "load_array 含 NaN/Inf，请清掉再应用")
    if arr.shape[1] != len(req.time_labels):
        return _err("SIM_INVALID_ARRAY",
                    f"列数 {arr.shape[1]} 与 time_labels 长度 {len(req.time_labels)} 不匹配")
    if arr.shape[0] != len(req.date_labels):
        return _err("SIM_INVALID_ARRAY",
                    f"行数 {arr.shape[0]} 与 date_labels 长度 {len(req.date_labels)} 不匹配")
    # S-04：apply 的数组会常驻内存——设上限（400 天 × 1440 点、共 40 万点）
    if arr.shape[0] > 400 or arr.shape[1] > 1440 or arr.size > 400_000:
        return _err("SIM_INVALID_ARRAY",
                    f"load_array 过大（{arr.shape[0]}×{arr.shape[1]}）；上限 400 天×1440 点、共 40 万点")

    # ④ 同一来源只留一个模拟 session
    dropped = drop_sessions_where(
        lambda s: s.get("source") == "simulated"
        and s.get("root_session_id") == req.original_session_id)

    month_str = (req.date_labels[0][:7] if req.date_labels and len(req.date_labels[0]) >= 7
                 else "—")
    asset = (req.asset or req.industry or "模拟负荷")
    sid = uuid.uuid4().hex

    group = {
        "file_path": "",
        "sheet_name": "",
        "asset_value": asset,
        "month_str": month_str,
        "date_count": int(arr.shape[0]),
        "time_points": int(arr.shape[1]),
        "min_val": float(np.min(arr)),
        "max_val": float(np.max(arr)),
        "mapping": {},
    }

    payload = {
        "path": "",
        "sheet": "",
        "source": "simulated",
        "origin": {
            "industry": req.industry,
            "seed": req.seed,
            "n_days": int(arr.shape[0]),
            "n_points": int(arr.shape[1]),
            "original_session_id": req.original_session_id,
        },
        "root_session_id": req.original_session_id,
        "mapping": {},
        "groups": [group],
        "simulated_data": {
            "load_array": arr,
            "time_labels": list(req.time_labels),
            "date_labels": list(req.date_labels),
            "month_str": month_str,
            "asset": asset,
        },
    }
    put_session(sid, payload)

    log.info("模拟 session %s 建立：%s · %d 天 × %d 点（替换 %s，清掉旧模拟 %d 个）",
             sid, req.industry or "未命名", arr.shape[0], arr.shape[1],
             req.original_session_id, dropped)

    return {
        "ok": True,
        "data": {
            "session_id": sid,
            "group_count": 1,
            "month_str": month_str,
            "asset": asset,
            "origin": payload["origin"],
            "dropped_previous": dropped,
        },
        "error": None,
    }


@router.post("/revert")
def revert_simulation(body: dict):
    """丢弃模拟、回到原始 session。

    前端本来只需要把 current_session_id 换回 original 即可；这个端点存在的意义是
    **可以回收内存**，以及让日志里留下一笔「什么时候退的」。
    """
    original = str(body.get("original_session_id") or "")
    if not original:
        return _err("SIM_ORIGINAL_REQUIRED", "original_session_id 必传")
    dropped = drop_sessions_where(
        lambda s: s.get("source") == "simulated" and s.get("root_session_id") == original)
    log.info("模拟回退：original=%s，清掉 %d 个模拟 session", original, dropped)
    return {"ok": True, "data": {"original_session_id": original,
                             "dropped": dropped}, "error": None}
