# LoomGrid 模块深度进化 · 批 6b：services 的容量 / 负荷模拟 / 取数 / 导出 / 返送 / 任务队列

你是 LoomGrid Pro Max（PySide6+QML 的负荷曲线 + 储能分析平台）的资深工程师。
下面 7 个文件属于服务层（有状态、无界面，禁止 import 任何 UI 框架；分层规则见 AGENTS.md）：
- services/capacity.py   容量与吞吐量口径（DemandBasis 两值 + 日吞吐量独立字段）
- services/loadsim.py    负荷模拟：25 个行业模板 + 参数化曲线生成
- services/provider.py   DataProvider + MemoryLimitedCache（两层缓存、宽表取数）
- services/export.py     导出服务：出图、中间宽表、HTML 报告
- services/pvfeedback.py 光伏返送详情：逐日返送电量与最大返送功率
- services/tasks.py      任务队列：轻量任务表与事件流
- services/__init__.py   包导出（不要加逻辑）

仓库有 1349 条 pytest + e2e（9 + 8 场景）+ 对拍；改动必须保持公开签名/协议、不引入新依赖。
注意：loadsim 的 25 个行业模板口径、pvfeedback 的「整格差分」时间权重口径不要改。

## 任务：全面深度进化这 7 个文件
逐维度找「真问题 + 可落地代码级改进」：
1. 正确性 / 边界（空数据、异常值、缓存失效、并发、除零、负值…）
2. 性能（O(n²)、重复拷贝、重复构造、缓存键设计）
3. 健壮性 / 错误信息
4. 可维护性

## 输出格式
每一条：
- 【编号】SRV-09 之类（本批从 SRV-09 起，接批 6a 的编号）
- 【为什么】现状（文件名 + 函数 + 行号区间）
- 【改动】「旧代码 → 新代码」精确替换（旧文须与下文逐字一致、唯一）
- 【风险】改坏了测什么能兜住
最多 8 条，按价值/风险排序。不要重写整个文件、不要改公开签名、不要改业务口径、不要动 services/__init__.py 的导出集合。

---


## services/capacity.py（269 行）

```python
# -*- coding: utf-8 -*-
"""容量与吞吐量测算：把「日需求」和「日吞吐量」两个量纲分开。

为什么这个模块存在
------------------
原来这两件事都埋在 ProfessionalWindow 里，靠 `est_combo.currentText()` 的分支区分，
且其中一个（日吞吐）根本没实现——C3 那条待确认项说的「各段 min 之和」被记在
「月最小段总和」这个列名下，量纲对不上。

本模块把口径显式化：

    daily_demand      单位 kWh      回答「电池该装多大」
    daily_throughput  单位 kWh/天   回答「一天能搬多少能量」

**两者不可互换、不可比较。** 前者是单次容量，后者是一天累计吞吐。

口径定义（与界面现有两项一致，行为不变）
----------------------------------------
min_feasible  最小可行容量：min(所有段当日的值)
              每个时段都能操作所需的最小容量——瓶颈法
full_load     满载利用率：max(min(每个配对的充、放))
              挑一个时段让它跑满所需的容量——挑选法

段的选择逻辑
------------
原实现依赖下拉框文字（"合并充电段" / 段名 / 回退第一个），这里改成参数：
    mode="all"      所有段参与（对应界面 two_two）
    pick=<段名>     只取该段
    pick="merge"    合并前两段
    pick=None       回退到第一段（与界面默认分支一致）

⚠️ 接 API 时必须传 drop_zero_placeholders=True
----------------------------------------------------
compute_segmented_spaces 返回的四个列表里，每个段在非本方向那一侧是占位零。
不过滤的话 min_feasible 的 min(所有段) 与 full_load 的 max(min(每对)) 都恒为 0。

本模块的 drop_zero_placeholders 参数默认 **False**，仅仅是为了保持与 v2.3.9
界面行为一致（供对照与测试 E1 使用）。

**接进 API 时忘了传 True，接口就会返回我们刚修好的那个 0。**
阶段 2 的 /api/calc/capacity 必须显式传 True。
"""
from __future__ import annotations

from enum import Enum

import numpy as np

__all__ = [
    "DemandBasis",
    "relevant_segments",
    "daily_demand_series",
    "daily_throughput_series",
    "daily_throughput_kwh_per_day",
    "throughput_breakdown",
    "summarize_daily_demand",
]


class DemandBasis(str, Enum):
    """日需求容量的口径。两个都是 kWh，回答「装多大」。"""
    min_feasible = "min_feasible"   # 最小可行容量：min(所有段的值)
    full_load = "full_load"         # 满载利用率：max(min(每段的充,放))


def relevant_segments(charge_segs, discharge_segs, charge_labels, discharge_labels,
                      mode="all", charge_pick=None, discharge_pick=None):
    """按选择逻辑挑出参与容量评估的段。

    charge_segs / discharge_segs: list[np.ndarray]，每项形状 (n_days,)
    返回 (selected_charge, selected_discharge)，同样是 list[np.ndarray]

    mode="all" 且两个 pick 都为 None 时返回全部（对应界面 two_two）；
    只要给了 pick 就走选择分支，不会被 mode="all" 吞掉。
    """
    if mode == "all" and charge_pick is None and discharge_pick is None:
        return list(charge_segs), list(discharge_segs)

    def pick(segs, labels, choice):
        if not segs:
            return []
        if choice == "merge" and len(segs) >= 2:
            return [segs[0] + segs[1]]
        if choice in labels:
            idx = labels.index(choice)
            if idx < len(segs):
                return [segs[idx]]
        return [segs[0]]      # 回退：与界面默认分支一致

    return pick(charge_segs, charge_labels, charge_pick), \
        pick(discharge_segs, discharge_labels, discharge_pick)


def _n_days(charge_segs, discharge_segs) -> int:
    if charge_segs:
        return len(charge_segs[0])
    if discharge_segs:
        return len(discharge_segs[0])
    return 0


def daily_demand_series(charge_segs, discharge_segs,
                        basis: DemandBasis | str = DemandBasis.min_feasible,
                        drop_zero_placeholders: bool = False) -> np.ndarray:
    """逐日的需求容量（kWh）。口径见模块文档。

    drop_zero_placeholders 默认 False —— 与现有界面行为一致。

    ⚠️ 但这意味着：compute_segmented_spaces 返回的四个列表里，每个段在非本
    方向那一侧是**占位零**，不过滤的话 min_feasible 的 min(所有段值) 恒为 0，
    full_load 的 max(min(每对充放)) 也恒为 0——因为每对里总有一侧是占位零。
    这是 C3 待确认口径问题的实质，已在阶段 2 报告里单独列出。
    传 True 时会先剔除全零段再算，供对比验证用。
    """
    basis = DemandBasis(basis) if not isinstance(basis, DemandBasis) else basis
    if drop_zero_placeholders:
        charge_segs = [a for a in charge_segs if float(np.nansum(a)) != 0.0]
        discharge_segs = [a for a in discharge_segs if float(np.nansum(a)) != 0.0]
    n = _n_days(charge_segs, discharge_segs)
    out = np.zeros(n, dtype=float)
    if n == 0:
        return out

    for d in range(n):
        if basis is DemandBasis.min_feasible:
            vals = [float(arr[d]) for arr in charge_segs if d < len(arr)]
            vals += [float(arr[d]) for arr in discharge_segs if d < len(arr)]
            out[d] = min(vals) if vals else 0.0
        else:  # full_load
            # v2.3.24：只有两侧都有限的才配对。原用 max(len) 循环，
            # 单侧缺失的数补 inf，min(有限, inf)=有限 → 把不存在的循环
            # 当成候选。实测：充电 [100]、放电 [300, 280] → 原得 280，
            # 应为 100（唯一可配对的 (c1,d1) 只有 100）。
            # 主程序 _fill_daily_table 里是同一毛病，两处一起改。
            n_pairs = min(len(charge_segs), len(discharge_segs))
            best = 0.0
            for i in range(n_pairs):
                cv = float(charge_segs[i][d]) if d < len(charge_segs[i]) else float('inf')
                dv = float(discharge_segs[i][d]) if d < len(discharge_segs[i]) else float('inf')
                pair_min = min(cv, dv)
                if pair_min != float('inf'):
                    best = max(best, pair_min)
            out[d] = best
    return out


def summarize_daily_demand(charge_segs, discharge_segs,
                           basis: DemandBasis | str = DemandBasis.min_feasible,
                           target_days: int | None = None) -> dict:
    """把逐日需求汇总成一个数（供容量测算用）。

    target_days 给定时按「挑最好的 N 天」取值（与 calc_capacity_for_days 一致），
    否则给全期最大值。
    """
    series = daily_demand_series(charge_segs, discharge_segs, basis)
    if series.size == 0:
        return {"basis": DemandBasis(basis).value, "daily": [], "value_kwh": 0.0,
                "days": 0, "note": "无有效数据"}
    if target_days is not None and 0 < target_days <= series.size:
        sorted_vals = np.sort(series)
        value = float(sorted_vals[max(0, series.size - target_days)])
        note = f"取最好的 {target_days} 天"
    else:
        value = float(np.max(series))
        note = "取全期最大值"
    return {
        "basis": DemandBasis(basis).value,
        "daily": [round(float(x), 6) for x in series],
        "value_kwh": round(value, 6),
        "days": int(series.size),
        "note": note,
    }


def daily_throughput_series(charge_segs, discharge_segs) -> np.ndarray:
    """逐日的吞吐量（kWh/天）= min(当日总充, 当日总放)。

    为什么不是「逐段 min 再求和」
    ----------------------------
    原定义照搬了 C3 那句「各段 min(充电空间, 放电空间) 之和」，但按段索引配对时
    几乎恒为 0：现实中充电段和放电段是**不同时段**，同一个段的另一侧永远是占位零。
    而「一天能搬多少能量」的物理含义是：充进去的与能放出的，取瓶颈那侧。
    所以是「总量配总量」，不是「段配段」。

    单位是 kWh/天，因为它是**当天**的两个总量取小；多天场景请用
    daily_throughput_kwh_per_day() 取典型值，或自己按日读本函数的返回值。
    """
    n = _n_days(charge_segs, discharge_segs)
    out = np.zeros(n, dtype=float)
    if n == 0:
        return out
    total_c = np.zeros(n, dtype=float)
    total_d = np.zeros(n, dtype=float)
    for a in charge_segs:
        total_c += np.nan_to_num(np.asarray(a, dtype=float), nan=0.0)
    for a in discharge_segs:
        total_d += np.nan_to_num(np.asarray(a, dtype=float), nan=0.0)
    return np.minimum(total_c, total_d)


def daily_throughput_kwh_per_day(charge_segs, discharge_segs) -> float:
    """日吞吐量的典型值：逐日吞吐量的平均值（kWh/天）。"""
    series = daily_throughput_series(charge_segs, discharge_segs)
    if series.size == 0:
        return 0.0
    return round(float(np.mean(series)), 6)


def throughput_breakdown(charge_segs, discharge_segs) -> dict:
    """吞吐量的完整拆解：总量、逐日、瓶颈在哪侧。

    比一个裸数字有用：用户能看出自己是「充电不够」还是「放电不够」。
    """
    n = _n_days(charge_segs, discharge_segs)
    if n == 0:
        return {"total_charge_kwh": 0.0, "total_discharge_kwh": 0.0,
                "days": 0, "value_kwh_per_day": 0.0, "min_side": "none",
                "per_day": []}
    total_c = np.zeros(n, dtype=float)
    total_d = np.zeros(n, dtype=float)
    for a in charge_segs:
        total_c += np.nan_to_num(np.asarray(a, dtype=float), nan=0.0)
    for a in discharge_segs:
        total_d += np.nan_to_num(np.asarray(a, dtype=float), nan=0.0)
    per_day = np.minimum(total_c, total_d)

    sum_c = float(np.sum(total_c))
    sum_d = float(np.sum(total_d))
    if sum_c <= 0 and sum_d <= 0:
        min_side = "none"
    elif sum_c <= 0:
        min_side = "charge"      # 一整天没充进去，搬不动
    elif sum_d <= 0:
        min_side = "discharge"    # 一整天放不出，也搬不动
    elif sum_c < sum_d:
        min_side = "charge"       # 充电是瓶颈
    elif sum_d < sum_c:
        min_side = "discharge"    # 放电是瓶颈
    else:
        min_side = "balanced"

    return {
        "total_charge_kwh": round(sum_c, 6),
        "total_discharge_kwh": round(sum_d, 6),
        "days": int(n),
        "value_kwh_per_day": round(float(np.mean(per_day)), 6),
        "min_side": min_side,
        "per_day": [round(float(x), 6) for x in per_day],
    }


def resolve_capacity_kw(
    capacity_basis="active_kw",
    capacity_kw=None,
    transformer_kva=None,
    power_factor=0.9,
):
    """K8 容量线单位：active_kw → capacity_kw；transformer_kva → transformer_kva × power_factor。

    默认 active_kw + None → 返回 None（沿用原容量来源，不解释为零）。
    """
    if capacity_basis == "active_kw":
        return None if capacity_kw is None else float(capacity_kw)
    if capacity_basis == "transformer_kva":
        if transformer_kva is None:
            return None
        return float(transformer_kva) * float(power_factor)
    raise ValueError("capacity_basis 必须为 active_kw 或 transformer_kva")

```

## services/loadsim.py（383 行）

```python
# -*- coding: utf-8 -*-
"""负荷模拟：25 个行业模板 + 参数化曲线生成。

**来源**：从 Fusion 主程序（``参考程序.py``）原样搬入，逻辑一字未改。
搬入原因：WinUI 版要复用同一套生成算法；在 C# 里重写会变成第三份实现，
且预览曲线与真实数据的形状会分叉。

命名注意（重要）：
    本模块的 25 个模板 = ``INDUSTRY_TEMPLATES``（daily_load_factor / peak_valley_ratio /
    schedule / month_factors / 早晚峰 / 午谷）。
    ``algorithms/loadgen.py`` 里另有一套 10 个的 ``INDUSTRY_PARAMS``
    （par / lf / cv / base_load + 省份基线），**是不同引擎**，不要混用。

与原文的唯一差异：
    ``generate_load_profile`` 多一个可选参数 ``seed``。
    ``seed=None`` 时仍用全局 ``np.random``，行为与 Fusion 一致；
    传 int 时用独立 ``RandomState``，同一 seed 可复现同一条曲线。

返回值形状：``{'load_array': (n_days, n_points), 'time_labels': [...],
'date_labels': [...], 'config': {...}, 'month_str': '2025-01'}``。
注意 ``month_str`` 是原文里的固定值，不代表真实月份。
"""

INDUSTRY_TEMPLATES = {
    # ── 连续流程工业(三班制) ── 引用源:贵州电网(2020)·连续性生产行业
    '电解铝': {
        'name': '电解铝',
        'daily_load_factor': 0.96,      # 日负荷率——贵州电网实测
        'peak_valley_ratio': 0.05,       # 峰谷差率——几乎无波动,电解槽不能停
        'weekend_factor': 0.98,          # 周末系数
        'schedule': 'three_shift',       # 三班连续
        'month_factors': [0.92,0.93,0.95,0.97,0.98,1.00,1.00,1.00,0.98,0.95,0.93,0.92],  # 季不均衡0.92
        'morning_peak': (8, 0.05),       # (时,相对增幅)——连续型几乎无峰
        'evening_peak': (20, 0.05),
        'noon_valley': (13, 0.02),
        'source': '贵州电网(2020)·电解铝连续生产',
    },
    '铁合金': {
        'name': '铁合金', 'daily_load_factor': 0.89, 'peak_valley_ratio': 0.15,
        'weekend_factor': 0.95, 'schedule': 'three_shift',
        'month_factors': [0.88,0.90,0.92,0.95,0.97,1.00,0.98,0.97,0.95,0.92,0.89,0.88],
        'morning_peak': (9, 0.08), 'evening_peak': (19, 0.10), 'noon_valley': (13, 0.04),
        'source': '贵州电网(2020)·铁合金',
    },
    '钢铁(电炉)': {
        'name': '钢铁(电炉)', 'daily_load_factor': 0.82, 'peak_valley_ratio': 0.30,
        'weekend_factor': 0.88, 'schedule': 'three_shift',
        'month_factors': [0.85,0.87,0.90,0.93,0.97,1.00,0.98,0.97,0.95,0.92,0.88,0.85],
        'morning_peak': (10, 0.15), 'evening_peak': (18, 0.12), 'noon_valley': (14, 0.08),
        'source': '清华大学(2024)·钢铁电炉负荷台阶',
    },
    '化工(连续)': {
        'name': '化工(连续)', 'daily_load_factor': 0.90, 'peak_valley_ratio': 0.12,
        'weekend_factor': 0.95, 'schedule': 'three_shift',
        'month_factors': [0.92,0.93,0.95,0.97,0.98,1.00,1.00,0.98,0.97,0.95,0.93,0.92],
        'morning_peak': (9, 0.06), 'evening_peak': (19, 0.06), 'noon_valley': (13, 0.04),
        'source': '配四手册·连续流程化工',
    },
    '造纸': {
        'name': '造纸', 'daily_load_factor': 0.85, 'peak_valley_ratio': 0.20,
        'weekend_factor': 0.90, 'schedule': 'three_shift',
        'month_factors': [0.88,0.89,0.92,0.95,0.97,1.00,0.98,0.97,0.96,0.93,0.90,0.88],
        'morning_peak': (9, 0.10), 'evening_peak': (18, 0.10), 'noon_valley': (13, 0.05),
        'source': '清华大学(2024)·造纸负荷台阶',
    },
    '水泥(粉磨)': {
        'name': '水泥(粉磨)', 'daily_load_factor': 0.68, 'peak_valley_ratio': 0.45,
        'weekend_factor': 0.70, 'schedule': 'two_shift',
        'month_factors': [0.75,0.78,0.82,0.88,0.93,1.00,0.97,0.95,0.92,0.88,0.82,0.75],
        'morning_peak': (7, 0.35), 'evening_peak': (14, 0.20), 'noon_valley': (12, 0.30),
        'source': '贵州电网(2020)+清华大学(2024)·水泥',
    },
    '纺织/印染': {
        'name': '纺织/印染', 'daily_load_factor': 0.88, 'peak_valley_ratio': 0.18,
        'weekend_factor': 0.92, 'schedule': 'three_shift',
        'month_factors': [0.88,0.90,0.92,0.95,0.97,1.00,0.98,0.97,0.96,0.93,0.91,0.88],
        'morning_peak': (8, 0.08), 'evening_peak': (18, 0.10), 'noon_valley': (13, 0.05),
        'source': '配四手册·纺织工业',
    },
    '制药(原料药)': {
        'name': '制药(原料药)', 'daily_load_factor': 0.82, 'peak_valley_ratio': 0.25,
        'weekend_factor': 0.88, 'schedule': 'three_shift',
        'month_factors': [0.90,0.91,0.93,0.95,0.97,1.00,0.98,0.97,0.95,0.93,0.91,0.90],
        'morning_peak': (9, 0.12), 'evening_peak': (18, 0.12), 'noon_valley': (13, 0.06),
        'source': '配四手册·制药+GMP环境',
    },
    '塑料/注塑': {
        'name': '塑料/注塑', 'daily_load_factor': 0.75, 'peak_valley_ratio': 0.30,
        'weekend_factor': 0.78, 'schedule': 'two_shift',
        'month_factors': [0.85,0.87,0.90,0.93,0.96,1.00,0.98,0.97,0.95,0.92,0.88,0.85],
        'morning_peak': (8, 0.20), 'evening_peak': (16, 0.15), 'noon_valley': (12, 0.12),
        'source': '配四手册·注塑',
    },
    '半导体封装': {
        'name': '半导体封装', 'daily_load_factor': 0.92, 'peak_valley_ratio': 0.10,
        'weekend_factor': 0.97, 'schedule': 'three_shift',
        'month_factors': [0.93,0.94,0.95,0.96,0.98,1.00,1.00,0.99,0.97,0.96,0.94,0.93],
        'morning_peak': (9, 0.05), 'evening_peak': (19, 0.05), 'noon_valley': (13, 0.03),
        'source': '产业特性·7×24洁净间供电',
    },
    # ── 离散制造(单/双班制) ── 引用源:河南电网(2017)·不连续生产行业
    '机械加工(单班)': {
        'name': '机械加工(单班)', 'daily_load_factor': 0.55, 'peak_valley_ratio': 0.65,
        'weekend_factor': 0.40, 'schedule': 'one_shift',
        'month_factors': [0.80,0.82,0.86,0.90,0.94,1.00,0.97,0.95,0.92,0.88,0.84,0.80],
        'morning_peak': (9, 0.60), 'evening_peak': (15, 0.20), 'noon_valley': (12, 0.50),
        'source': '配四手册+河南电网(2017)·单班制机械',
    },
    '机械加工(双班)': {
        'name': '机械加工(双班)', 'daily_load_factor': 0.72, 'peak_valley_ratio': 0.35,
        'weekend_factor': 0.60, 'schedule': 'two_shift',
        'month_factors': [0.82,0.84,0.87,0.91,0.95,1.00,0.97,0.95,0.93,0.89,0.85,0.82],
        'morning_peak': (8, 0.25), 'evening_peak': (14, 0.20), 'noon_valley': (12, 0.15),
        'source': '配四手册·双班制机械',
    },
    '电子制造': {
        'name': '电子制造', 'daily_load_factor': 0.78, 'peak_valley_ratio': 0.22,
        'weekend_factor': 0.75, 'schedule': 'two_shift',
        'month_factors': [0.88,0.89,0.91,0.93,0.96,1.00,0.98,0.97,0.95,0.92,0.90,0.88],
        'morning_peak': (9, 0.15), 'evening_peak': (16, 0.12), 'noon_valley': (12, 0.08),
        'source': '河南电网(2017)·电气电子制造',
    },
    '食品加工(双班)': {
        'name': '食品加工(双班)', 'daily_load_factor': 0.70, 'peak_valley_ratio': 0.38,
        'weekend_factor': 0.65, 'schedule': 'two_shift',
        'month_factors': [0.82,0.83,0.86,0.90,0.94,1.00,0.97,0.96,0.94,0.91,0.87,0.83],
        'morning_peak': (7, 0.28), 'evening_peak': (15, 0.18), 'noon_valley': (12, 0.20),
        'source': '配四手册·食品工业',
    },
    '汽车制造': {
        'name': '汽车制造', 'daily_load_factor': 0.65, 'peak_valley_ratio': 0.42,
        'weekend_factor': 0.55, 'schedule': 'two_shift',
        'month_factors': [0.78,0.80,0.84,0.89,0.93,1.00,0.96,0.94,0.91,0.87,0.82,0.78],
        'morning_peak': (9, 0.30), 'evening_peak': (16, 0.20), 'noon_valley': (12, 0.20),
        'source': '产业特性·冲焊双班+总装单班',
    },
    '矿山/选矿': {
        'name': '矿山/选矿', 'daily_load_factor': 0.72, 'peak_valley_ratio': 0.35,
        'weekend_factor': 0.82, 'schedule': 'three_shift',
        'month_factors': [0.84,0.85,0.88,0.92,0.95,1.00,0.97,0.95,0.93,0.90,0.86,0.84],
        'morning_peak': (9, 0.18), 'evening_peak': (18, 0.15), 'noon_valley': (13, 0.08),
        'source': '配四手册·矿山开采',
    },
    # ── 商业/公共建筑 ── 引用源:发改委(2019)省级典型曲线+JGJ16
    '数据中心': {
        'name': '数据中心', 'daily_load_factor': 0.95, 'peak_valley_ratio': 0.06,
        'weekend_factor': 0.98, 'schedule': 'three_shift',
        'month_factors': [0.72,0.74,0.78,0.82,0.88,0.95,1.00,0.98,0.90,0.82,0.76,0.70],  # HVAC季节性
        'morning_peak': (10, 0.04), 'evening_peak': (18, 0.03), 'noon_valley': (14, 0.02),
        'source': '贵州电网(2020)·大数据中心',
    },
    '商业楼宇': {
        'name': '商业楼宇', 'daily_load_factor': 0.58, 'peak_valley_ratio': 0.55,
        'weekend_factor': 0.80, 'schedule': 'commercial',
        'month_factors': [0.60,0.62,0.68,0.75,0.85,0.95,1.00,0.98,0.88,0.75,0.65,0.62],
        'morning_peak': (10, 0.45), 'evening_peak': (18, 0.35), 'noon_valley': (14, 0.30),
        'source': '发改委(2019)+JGJ16·商业建筑',
    },
    '办公楼宇': {
        'name': '办公楼宇', 'daily_load_factor': 0.50, 'peak_valley_ratio': 0.60,
        'weekend_factor': 0.30, 'schedule': 'commercial',
        'month_factors': [0.60,0.62,0.68,0.75,0.85,0.95,1.00,0.98,0.88,0.75,0.65,0.60],
        'morning_peak': (9, 0.50), 'evening_peak': (15, 0.30), 'noon_valley': (12, 0.35),
        'source': '发改委(2019)+JGJ16·办公建筑',
    },
    '医院': {
        'name': '医院', 'daily_load_factor': 0.70, 'peak_valley_ratio': 0.35,
        'weekend_factor': 0.82, 'schedule': 'commercial',
        'month_factors': [0.88,0.86,0.82,0.80,0.85,0.92,1.00,0.98,0.90,0.82,0.85,0.88],
        'morning_peak': (9, 0.22), 'evening_peak': (18, 0.18), 'noon_valley': (13, 0.12),
        'source': 'JGJ16·医疗建筑',
    },
    '酒店': {
        'name': '酒店', 'daily_load_factor': 0.55, 'peak_valley_ratio': 0.50,
        'weekend_factor': 0.90, 'schedule': 'commercial',
        'month_factors': [0.65,0.67,0.72,0.78,0.85,0.95,1.00,0.97,0.85,0.78,0.68,0.65],
        'morning_peak': (8, 0.35), 'evening_peak': (19, 0.40), 'noon_valley': (14, 0.25),
        'source': '配四手册·酒店',
    },
    '居民小区': {
        'name': '居民小区', 'daily_load_factor': 0.45, 'peak_valley_ratio': 0.50,
        'weekend_factor': 1.05, 'schedule': 'commercial',
        'month_factors': [0.70,0.68,0.58,0.48,0.52,0.72,0.95,1.00,0.82,0.55,0.62,0.75],
        'morning_peak': (8, 0.40), 'evening_peak': (20, 0.50), 'noon_valley': (13, 0.25),
        'source': '发改委(2019)·居民+河南电网(2017)',
    },
    # ── 特殊行业 ──
    '农业排灌': {
        'name': '农业排灌', 'daily_load_factor': 0.35, 'peak_valley_ratio': 0.85,
        'weekend_factor': 1.0, 'schedule': 'one_shift',
        'month_factors': [0.10,0.12,0.18,0.25,0.50,0.90,1.00,0.95,0.60,0.30,0.15,0.10],
        'morning_peak': (10, 0.80), 'evening_peak': (15, 0.50), 'noon_valley': (13, 0.40),
        'source': '贵州电网(2020)·农业电灌站',
    },
    '污水处理': {
        'name': '污水处理', 'daily_load_factor': 0.78, 'peak_valley_ratio': 0.28,
        'weekend_factor': 0.95, 'schedule': 'three_shift',
        'month_factors': [0.88,0.88,0.90,0.92,0.94,0.97,1.00,0.98,0.95,0.92,0.90,0.88],
        'morning_peak': (8, 0.12), 'evening_peak': (18, 0.15), 'noon_valley': (13, 0.10),
        'source': '配四手册·污水处理',
    },
    '冷链物流': {
        'name': '冷链物流', 'daily_load_factor': 0.85, 'peak_valley_ratio': 0.20,
        'weekend_factor': 0.92, 'schedule': 'three_shift',
        'month_factors': [0.90,0.88,0.85,0.82,0.85,0.92,1.00,0.98,0.90,0.82,0.86,0.90],
        'morning_peak': (9, 0.08), 'evening_peak': (18, 0.12), 'noon_valley': (14, 0.06),
        'source': 'RMI(2023)·冷库+除霜脉冲',
    },
}

def generate_load_profile(config=None, seed=None):
    """v2.29: 参数化生成全年15分钟精度人工负荷曲线。

    Args:
        config: dict或None。None时使用电解铝默认模板。
            关键字段:
            - industry: 行业模板名(默认'电子制造'),覆盖以下参数
            - avg_power_kw: 平均功率(kW),默认500
            - daily_load_factor: 日负荷率(0~1)
            - peak_valley_ratio: 峰谷差率(0~1)
            - weekend_factor: 周末系数(0~1)
            - schedule: 'one_shift'/'two_shift'/'three_shift'/'commercial'
            - month_factors: [12个]月系数
            - morning_peak: (时, 增幅) 早高峰位置和强度
            - evening_peak: (时, 增幅) 晚高峰位置和强度
            - noon_valley: (时, 降幅) 午间谷深
            - noise_std: 随机噪声标准差比例,默认0.05
            - pv_kw: 叠加光伏容量(kW),默认0(不叠加)
            - n_days: 天数,默认365
            - n_points: 每日点数,默认96(15min)

    Returns:
        dict: {'load_array': (n_days,n_points), 'time_labels': [...], 'date_labels': [...], 'config': config}
    """
    import numpy as np
    from datetime import datetime, timedelta

    # seed 语义（与 Fusion 完全对齐）：
    #   seed=None -> 用全局 np.random，每次不同（原行为）
    #   seed=int  -> 固定序列，同一个 seed 得到同一条曲线
    rng = np.random.RandomState(seed) if seed is not None else np.random

    # ── 默认配置 ──
    if config is None:
        config = {}
    industry = config.get('industry', '电子制造')
    template = INDUSTRY_TEMPLATES.get(industry, INDUSTRY_TEMPLATES['电子制造'])

    # 合并配置:用户配置覆盖模板默认值
    avg_power = config.get('avg_power_kw', 500.0)
    daily_load_factor = config.get('daily_load_factor', template['daily_load_factor'])
    peak_valley_ratio = config.get('peak_valley_ratio', template['peak_valley_ratio'])
    weekend_factor = config.get('weekend_factor', template['weekend_factor'])
    schedule = config.get('schedule', template['schedule'])
    month_factors = config.get('month_factors', template['month_factors'])
    morning_peak = config.get('morning_peak', template['morning_peak'])
    evening_peak = config.get('evening_peak', template['evening_peak'])
    noon_valley = config.get('noon_valley', template['noon_valley'])
    noise_std = config.get('noise_std', 0.05)
    pv_kw = config.get('pv_kw', 0.0)
    n_days = config.get('n_days', 365)
    n_points = config.get('n_points', 96)

    # ── 计算基准值 ──
    # 日负荷率 = 平均/最大 → 最大 = 平均/日负荷率
    peak_power = avg_power / max(daily_load_factor, 0.01)
    # 峰谷差率 = (峰值-谷值)/峰值 → 谷值 = 峰值*(1-峰谷差率)
    valley_power = peak_power * (1.0 - peak_valley_ratio)
    # v2.3.39：删掉 base_power = valley_power。
    # 它只赋值不用，但注释「基荷=谷值」会让人以为它参与了计算——
    # 实际基荷是通过下面 day_profile 归一化后，由
    # L312 的 valley_power + (peak-valley)*profile 重新映射回来的。

    # ── 生成日典型曲线(0~1归一化) ──
    t = np.linspace(0, 24, n_points, endpoint=False)
    day_profile = np.ones(n_points)  # 基荷=1

    # 早高峰(高斯峰)
    mp_h, mp_amp = morning_peak
    morning_gauss = mp_amp * np.exp(-0.5 * ((t - mp_h) / 1.5) ** 2)
    day_profile += morning_gauss

    # 晚高峰(高斯峰)
    ep_h, ep_amp = evening_peak
    evening_gauss = ep_amp * np.exp(-0.5 * ((t - ep_h) / 1.5) ** 2)
    day_profile += evening_gauss

    # 午间低谷(下凹)
    nv_h, nv_depth = noon_valley
    noon_dip = nv_depth * np.exp(-0.5 * ((t - nv_h) / 2.0) ** 2)
    day_profile -= noon_dip

    # 班制修正
    if schedule == 'one_shift':
        # 单班:8-17点外大幅衰减
        mask = (t < 7) | (t > 18)
        day_profile[mask] *= 0.3
        mask2 = (t >= 7) & (t < 8)
        day_profile[mask2] *= 0.6
        mask2 = (t > 17) & (t <= 18)
        day_profile[mask2] *= 0.6
    elif schedule == 'two_shift':
        # 双班:6-22点,凌晨衰减
        mask = (t < 5) | (t > 23)
        day_profile[mask] *= 0.4
    elif schedule == 'commercial':
        # 商业:6-22点
        mask = (t < 6) | (t > 22)
        day_profile[mask] *= 0.35

    day_profile = np.maximum(day_profile, 0.05)  # 最低5%保底

    # ── 缩放至目标峰谷范围 ──
    day_profile = day_profile / day_profile.max()  # 归一化到0~1
    day_profile = valley_power + (peak_power - valley_power) * day_profile

    # ── 生成全年数据 ──
    result = np.zeros((n_days, n_points))
    date_labels = []

    for day_idx in range(n_days):
        # 日期
        d = datetime(2025, 1, 1) + timedelta(days=day_idx)
        date_labels.append(d.strftime('%Y-%m-%d'))

        # 月系数
        mf = month_factors[d.month - 1]

        # 日类型
        weekday = d.weekday()
        if weekday >= 5:  # 周六日
            day_factor = weekend_factor
        else:
            day_factor = 1.0

        # 日曲线 = 月系数 × 日类型 × 典型曲线
        daily = day_profile * mf * day_factor

        # 随机噪声
        if noise_std > 0:
            noise = rng.normal(0, noise_std * avg_power, n_points)
            daily += noise

        daily = np.maximum(daily, 0.0)
        result[day_idx] = daily

    # ── 光伏叠加(可选) ──
    if pv_kw > 0:
        result = _add_pv_to_load(result, date_labels, pv_kw, n_points)

    time_labels = [f'{i*24*60//n_points//60:02d}:{i*24*60//n_points%60:02d}' for i in range(n_points)]

    return {
        'load_array': result,
        'time_labels': time_labels,
        'date_labels': date_labels,
        'config': config,
        'month_str': '2025-01',  # 全年数据
    }


def _add_pv_to_load(load_array, date_labels, pv_kw, n_points):
    """v2.29: 叠加简化光伏出力到负荷曲线上。"""
    import numpy as np
    load_array = load_array.copy()  # v3.2: 防御性拷贝
    t_day = np.linspace(0, 24, n_points, endpoint=False)
    # 简化的日光伏曲线:高斯形,峰值在12:30,宽度约6小时
    pv_profile = np.exp(-0.5 * ((t_day - 12.5) / 2.5) ** 2)
    pv_profile = pv_profile / pv_profile.max() * pv_kw
    # 日出/日落外归零
    pv_profile[(t_day < 5) | (t_day > 20)] = 0.0

    # 月调幅:夏季长冬季短
    month_pv_factor = [0.55,0.65,0.80,0.90,0.95,1.00,0.98,0.92,0.82,0.72,0.60,0.52]

    labels = date_labels
    for i in range(len(load_array)):
        m = int(labels[i][5:7]) if len(labels[i]) >= 7 else 1
        result = load_array[i] - pv_profile * month_pv_factor[m-1]
        # v3.1fix: 已通过传入.copy()避免副作用,调用方负责拷贝
        load_array[i] = result
    return load_array

```

## services/provider.py（395 行）

```python
# -*- coding: utf-8 -*-
"""数据提供：把扫描结果变成可取用的宽表，并做两层缓存。

本模块从 Fusion v2.3.9 单文件原样搬出，逻辑一字未改。
搬移依据：tools/analyze_class.py DataProvider —— 基类空、无 Qt 引用，
8 个实例属性全是缓存（file_cache / file_mtimes / group_cache / load_errors
/ raw_file_cache / enc / lock / max_group_cache），跨方法共享，整类搬不移拆。

缓存分两层，别混：
  _raw_file_cache  MemoryLimitedCache  按内存占用淘汰，存原始 DataFrame
  _group_cache     OrderedDict LRU     按条数淘汰，存加工后的宽表

inject_raw_file 是外部注入入口（ProcessingThread 预加载后把 DataFrame 塞进来，
避免重复读盘）。它只写 _raw_file_cache，与 _group_cache 无关——
两个调用方之间不该有状态串用，这条在搬移后要单独验（见阶段报告）。
"""
from __future__ import annotations

import logging
import os
import sys
import threading
from collections import OrderedDict

import numpy as np
import pandas as pd

from core.ingest import (
    _extract_asset_from_name, _extract_ym, _mapping_is_long_shape, _normalize_asset,
    _parse_long_to_standard, _read_file_full, _time_labels_for_cols, _valid_time_cols,
    _wide_row_accumulated_to_power,
)
from core.models import GroupSummary
from core.timegrid import _clean_series, _fmt_date, _fmt_time, _parse_min

log = logging.getLogger(__name__)

__all__ = ["DataProvider", "MemoryLimitedCache"]


DATA_CACHE_MAXSIZE = 60

FILE_CACHE_MAX_MEMORY = 512 * 1024 * 1024

class MemoryLimitedCache:
    """基于内存占用的 LRU 缓存，用于存储 DataFrame 等大对象"""
    def __init__(self, max_memory_bytes=FILE_CACHE_MAX_MEMORY):
        self.cache = OrderedDict()
        self.max_memory = max_memory_bytes
        self.current_memory = 0
        self._lock = threading.RLock()

    @staticmethod
    def _sizeof(obj):
        if isinstance(obj, pd.DataFrame):
            return obj.memory_usage(deep=True).sum()
        return sys.getsizeof(obj)

    def get(self, key):
        with self._lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key]
            return None

    def put(self, key, value):
        with self._lock:
            size = self._sizeof(value)
            while self.current_memory + size > self.max_memory and self.cache:
                oldest_key = next(iter(self.cache))
                old_val = self.cache.pop(oldest_key)
                self.current_memory -= self._sizeof(old_val)
            self.cache[key] = value
            self.current_memory += size

    def remove(self, key):
        """安全移除缓存项，维护内存计数"""
        with self._lock:
            if key in self.cache:
                old_val = self.cache.pop(key)
                self.current_memory -= self._sizeof(old_val)

    def clear(self):
        with self._lock:
            self.cache.clear()
            self.current_memory = 0

    def __contains__(self, key):
        with self._lock:
            return key in self.cache

    def items(self):
        with self._lock:
            return list(self.cache.items())

class DataProvider:
    def __init__(self, enc='auto'):
        self.enc = enc
        self._group_cache = OrderedDict()
        self._max_group_cache = DATA_CACHE_MAXSIZE
        self._file_cache = MemoryLimitedCache(max_memory_bytes=FILE_CACHE_MAX_MEMORY)
        self._lock = threading.RLock()
        self._file_mtimes = {}
        self._load_errors = {}
        self._raw_file_cache = {}

    @staticmethod
    def _cache_key(fp, sheet, mapping):
        fmt = mapping.get('format_type', 'long')
        date_col = mapping.get('date_col', '')
        load = mapping.get('load_col', '')
        time_col = mapping.get('time_col') or ''
        # v2.3.8fix: 原为 mapping.get('hrow', 0)，但实际读文件用的是
        # mapping.get('header_row', 0)（L178 / L223）。两个键名不一致，
        # 于是「改表头行」永远不影响缓存键 → 改完仍拿到旧缓存。
        hrow = mapping.get('header_row', mapping.get('hrow', 0))
        delimiter = mapping.get('delimiter', ',')  # v2.3fix: 分隔符加入缓存键
        # v2.3.27：上面那轮修了 hrow/delimiter，但漏了三个字段。
        # `_load_group_data` 实际读 9 个字段，缓存键只盖了 6 个。实测后果：
        #   勾上 convert_accumulated（累计示数差分）→ 数值全相等
        #   （命中旧缓存，差分根本没做）；清缓存后结果才变。
        #   asset_col / transpose 同理。
        # 这三个都会改变返回的数据，必须进键。
        asset_col = mapping.get('asset_col') or ''
        convert_acc = bool(mapping.get('convert_accumulated', False)
                           or mapping.get('format_type') == 'accumulated')
        transpose = bool(mapping.get('transpose', False))
        if isinstance(load, list):
            load = tuple(sorted(load))
        mtime = 0
        try:
            mtime = os.path.getmtime(fp)
        except Exception:
            pass
        return (fp, sheet, fmt, date_col, load, time_col, mtime, hrow, delimiter,
                asset_col, convert_acc, transpose)

    def _group_key(self, summary: GroupSummary):
        """v2.3.8fix: 分组缓存键必须包含列映射。

        原键是 (文件, 工作表, 月, 资产)，不含 mapping。后果：同一个 provider
        实例在用户改过列映射后再取同一分组，直接命中旧缓存——
        **列换了、图不变、测算不变**，而且没有任何提示。

        _cache_key 已经包含 format_type / date_col / load_col / time_col /
        mtime / header_row / delimiter，直接复用它。

        v2.3.34fix: 还得包含月份与资产——同一个文件同一张映射会拆出多个月份/资产的分组，
        只用文件级键会让它们抢同一个缓存槽（跨月/跨资产串数据）。
        """
        return (
            self._cache_key(summary.file_path, summary.sheet_name, summary.mapping),
            getattr(summary, 'month_str', None),
            getattr(summary, 'asset_value', None),
        )

    def get_group_data(self, summary: GroupSummary):
        key = self._group_key(summary)
        with self._lock:
            if key in self._group_cache:
                self._group_cache.move_to_end(key)
                return self._group_cache[key]
        data, error_msg = self._load_group_data(summary)
        if data:
            with self._lock:
                while len(self._group_cache) >= self._max_group_cache:
                    self._group_cache.popitem(last=False)
                self._group_cache[key] = data
            if key in self._load_errors:
                del self._load_errors[key]
            return data
        else:
            if error_msg:
                with self._lock:
                    self._load_errors[key] = error_msg
            return None

    def get_load_error(self, summary: GroupSummary):
        key = self._group_key(summary)
        with self._lock:
            return self._load_errors.get(key, "未知加载错误")

    def preload_file(self, file_path, sheet_name, mapping, df=None):
        fkey = self._cache_key(file_path, sheet_name, mapping)
        with self._lock:
            if fkey in self._file_cache and self._file_mtimes.get(fkey) == fkey[-1]:
                return
            if fkey in self._file_cache:
                self._file_cache.remove(fkey)
                self._file_mtimes.pop(fkey, None)
        if df is not None:
            # v2.3fix: 写入缓存操作移入锁内
            with self._lock:
                self._file_cache.put(fkey, df)
                self._file_mtimes[fkey] = fkey[-1]
            return
        try:
            df_read = _read_file_full(file_path, sheet_name if sheet_name != "CSV文件" else None,
                                      mapping.get('header_row', 0), self.enc, mapping.get('delimiter', ','))
            with self._lock:  # v2.3fix: 写入缓存操作加锁
                self._file_cache.put(fkey, df_read)
                self._file_mtimes[fkey] = fkey[-1]
        except Exception as e:
            log.error(f"预加载文件失败 {file_path}/{sheet_name}: {e}")

    def preload_all_groups(self, summaries, preloaded_dfs=None):
        unique = {}
        for s in summaries:
            fkey = self._cache_key(s.file_path, s.sheet_name, s.mapping)
            if fkey not in unique:
                unique[fkey] = (s.file_path, s.sheet_name, s.mapping)
        for fkey, (fp, sname, mapping) in unique.items():
            key = (fp, sname)
            if preloaded_dfs and key in preloaded_dfs:
                self.preload_file(fp, sname, mapping, df=preloaded_dfs[key])
            else:
                self.preload_file(fp, sname, mapping, df=None)

    def inject_raw_file(self, fp, sheet, df):
        with self._lock:
            self._raw_file_cache[(fp, sheet)] = df

    def _load_group_data(self, s: GroupSummary, cancel_event=None):
        mapping = s.mapping
        fkey = self._cache_key(s.file_path, s.sheet_name, mapping)
        with self._lock:
            df = self._file_cache.get(fkey)
            if df is not None and self._file_mtimes.get(fkey) != fkey[-1]:
                self._file_cache.remove(fkey)
                df = None
        if df is None:
            raw_key = (s.file_path, s.sheet_name)
            with self._lock:
                cached_df = self._raw_file_cache.get(raw_key)
            if cached_df is not None:
                df = cached_df
                self._file_cache.put(fkey, df)
                self._file_mtimes[fkey] = fkey[-1]
            else:
                try:
                    df = _read_file_full(
                        s.file_path,
                        s.sheet_name if s.sheet_name != "CSV文件" else None,
                        mapping.get('header_row', 0),
                        self.enc,
                        mapping.get('delimiter', ',')
                    )
                    # v2.3fix: 缓存写入加锁
                    with self._lock:
                        self._file_cache.put(fkey, df)
                        self._file_mtimes[fkey] = fkey[-1]
                except Exception as e:
                    return None, f"读取文件失败: {e}"
        if cancel_event and cancel_event.is_set():
            return None, None
        try:
            date_col = mapping['date_col']
            time_col = mapping.get('time_col')
            asset_col = mapping.get('asset_col')
            if mapping.get('format_type') in ('wide', 'wide_transposed', 'accumulated') and not (
                    mapping.get('format_type') == 'accumulated' and _mapping_is_long_shape(mapping)):
                load_cols = mapping['load_col']
                if not isinstance(load_cols, list):
                    load_cols = [str(load_cols)]
                if mapping.get('transpose'):
                    trans_time_col = mapping.get('time_col')
                    if trans_time_col not in df.columns:
                        return None, f"缺少时间列 {trans_time_col}"
                    df_for_trans = df.copy(deep=True)
                    if df_for_trans[trans_time_col].duplicated().any():
                        log.warning(f"转置宽表时间列 {trans_time_col} 存在重复值，将聚合取均值。文件: {s.file_path}, 工作表: {s.sheet_name}")
                        num_cols = df_for_trans.select_dtypes(include=np.number).columns.tolist()
                        group_cols = [trans_time_col]
                        df_for_trans = df_for_trans.groupby(group_cols, as_index=False)[num_cols].mean()
                    df_trans = df_for_trans.set_index(trans_time_col).transpose()
                    yms = pd.Series(df_trans.index).apply(_extract_ym)
                    vcols = _valid_time_cols(df_trans.columns)
                    if not vcols:
                        return None, "转置后未找到有效时间列"
                    idxs = yms.groupby(yms).groups.get(s.month_str)
                    if idxs is None:
                        return None, f"未找到月份 '{s.month_str}' 的数据"
                    dates = list(df_trans.index[idxs])
                    ldf = df_trans[vcols].apply(pd.to_numeric, errors='coerce').values[idxs]
                    _tl_cols = list(vcols)   # v2.3.9fix(P2-15): 差分前的列，用于推算标签
                    if mapping.get('format_type') == 'accumulated':
                        ldf_df = pd.DataFrame(ldf, index=dates, columns=vcols)
                        ldf_df = _wide_row_accumulated_to_power(ldf_df, vcols)
                        vcols = list(ldf_df.columns)
                        ldf = ldf_df.values
                    # v2.3.9fix(P2-15): 点序号列名（1..96）按 24h/点数 推算标签；
                    # 除不尽时返回明确错误，不再让下游报「日期无法识别」。
                    time_labels, _tl_err = _time_labels_for_cols(_tl_cols)
                    if _tl_err:
                        return None, _tl_err
                    if len(time_labels) > len(vcols):
                        time_labels = time_labels[-len(vcols):]
                    return {'date_labels': dates, 'load_array': ldf, 'time_labels': time_labels,
                            'month_str': s.month_str, 'table_no': s.asset_value or '未命名',
                            'asset': s.asset_value, 'sheet': s.sheet_name}, None
                else:
                    needed = [date_col] + ([time_col] if time_col else []) + ([asset_col] if asset_col else []) + load_cols
                    if any(c not in df.columns for c in needed):
                        missing = [c for c in needed if c not in df.columns]
                        return None, f"缺少列: {missing}"
                    dser = _clean_series(df[date_col])
                    sub_df = df[load_cols].copy().apply(pd.to_numeric, errors='coerce')
                    _tl_cols = list(load_cols)   # v2.3.9fix(P2-15): 差分前的列，用于推算标签
                    if mapping.get('format_type') == 'accumulated':
                        sub_df = _wide_row_accumulated_to_power(sub_df, load_cols)
                        load_cols = list(sub_df.columns)
                    yms = dser.apply(_extract_ym)
                    if asset_col and asset_col in df.columns:
                        asset_ser = df[asset_col].apply(lambda x: _normalize_asset(x))
                    else:
                        # v2.3.1fix: 必须与 _scan_wide_chunk 的兜底保持同源。
                        # 扫描阶段用的是 _extract_asset_from_name，这里旧代码写死 '未命名'，
                        # 两边对不上就会整表筛空，报「未找到月份…且资产…的数据」。
                        asset_ser = pd.Series(
                            _extract_asset_from_name(s.file_path, s.sheet_name),
                            index=df.index)
                    mask = (yms == s.month_str) & (asset_ser == s.asset_value)
                    idxs = df.index[mask]
                    if not len(idxs):
                        return None, f"未找到月份 '{s.month_str}' 且资产 '{s.asset_value}' 的数据"
                    dates = [_fmt_date(dser.iloc[i]) for i in idxs]
                    sub = sub_df.iloc[idxs]
                    vcols = _valid_time_cols(sub.columns)
                    if not vcols:
                        return None, "没有有效的时间列（无法识别 HH:MM 格式的列头）"
                    time_labels, _tl_err = _time_labels_for_cols(_tl_cols)
                    if _tl_err:
                        return None, _tl_err
                    if len(time_labels) > len(vcols):
                        time_labels = time_labels[-len(vcols):]
                    arr = sub[vcols].values
                    return {'date_labels': dates, 'load_array': arr, 'time_labels': time_labels,
                            'month_str': s.month_str, 'table_no': s.asset_value or '未命名',
                            'asset': s.asset_value, 'sheet': s.sheet_name}, None
            else:
                load_col = mapping['load_col']
                if isinstance(load_col, list):
                    if not load_col:
                        return None, "负荷列列表为空"
                    load_col = load_col[0]
                needed = [date_col, load_col] + ([time_col] if time_col else []) + ([asset_col] if asset_col else [])
                if any(c not in df.columns for c in needed):
                    missing = [c for c in needed if c not in df.columns]
                    return None, f"缺少列: {missing}"
                sub_df = df[needed].copy()
                convert_accumulated = mapping.get('convert_accumulated', False) or mapping.get('format_type') == 'accumulated'
                df_clean, dropped_ratio = _parse_long_to_standard(
                    sub_df, date_col, time_col, load_col, 1.0, asset_col, cancel_event, convert_accumulated,
                    fallback_asset=_extract_asset_from_name(s.file_path, s.sheet_name),
                    midnight_24_belongs_to=mapping.get('midnight_24_belongs_to', 'auto'),
                )
                if df_clean.empty:
                    return None, "解析后无有效数据（可能日期或负荷列格式不正确）"
                if dropped_ratio > 0.2:
                    log.info(f"长表解析丢弃 {dropped_ratio:.1%} 行，请检查日期格式：{s.file_path}/{s.sheet_name}")

                if asset_col and '__asset__' in df_clean.columns:
                    asset_series = df_clean['__asset__']
                    grp = df_clean[(df_clean['__ym__'] == s.month_str) & (asset_series == s.asset_value)] if s.asset_value and s.asset_value != '未命名' else df_clean[df_clean['__ym__'] == s.month_str]
                    if grp.empty and s.asset_value != '未命名':
                        return None, f"资产号 '{s.asset_value}' 在月份 '{s.month_str}' 无数据"
                else:
                    grp = df_clean[df_clean['__ym__'] == s.month_str]
                if grp.empty:
                    return None, f"月份 '{s.month_str}' 无数据"
                grp_clean = grp[['__dt__', '__load__']].copy()
                grp_clean['__d__'] = grp_clean['__dt__'].dt.date
                grp_clean['__t__'] = grp_clean['__dt__'].dt.floor('min').dt.time
                grp_agg = grp_clean.groupby(['__d__', '__t__'])['__load__'].mean().reset_index()
                piv = grp_agg.pivot(index='__d__', columns='__t__', values='__load__')
                dates = [d.strftime('%Y-%m-%d') if hasattr(d, 'strftime') else _fmt_date(d) for d in piv.index]
                scols = sorted(piv.columns, key=_parse_min)
                time_labels = [_fmt_time(x) for x in scols]
                arr = piv[scols].values
                return {'date_labels': dates, 'load_array': arr, 'time_labels': time_labels,
                        'month_str': s.month_str, 'table_no': s.asset_value or '未命名',
                        'asset': s.asset_value, 'sheet': s.sheet_name}, None
        except Exception as e:
            log.error(f"提取分组数据失败 {s.file_path}/{s.sheet_name}/{s.month_str}: {e}", exc_info=True)
            return None, str(e)

    def clear(self):
        with self._lock:
            self._group_cache.clear()
            self._file_cache.clear()
            self._file_mtimes.clear()
            self._load_errors.clear()
            self._raw_file_cache.clear()


```

## services/export.py（268 行）

```python
# -*- coding: utf-8 -*-
"""导出服务：出图、中间宽表、HTML 报告。

从 UI 类里抽出来的，原来分别是：
  PreviewDialog._export_midwide
  MainWindow._generate_report
  ProcessingThread._generate_charts（出图编排）

抽的原则：**只吃参数，不吃 self**。原来依赖的 self.current_index / self.all_summaries /
self.output_dir / self.progress_bar / self._thread 全部改成显式入参。

这一步顺带是「services 是否真能脱离 UI」的实测：
如果某处发现参数拿不到、只能从 UI 里捞，那说明数据流还有断点——
在阶段 2 发现比在阶段 4 便宜得多。
"""
from __future__ import annotations

import csv
import html as html_mod
import logging
import os
import re
from datetime import datetime

import numpy as np
import pandas as pd

from core.models import GroupSummary
from plotting.curves import _plot_curves, _reserve_output_path
from plotting.naming import _sanitize_name, generate_filename, parse_title_template

log = logging.getLogger(__name__)

# 默认模板必须与主程序一致（L2855 / L2871 处的 QLineEdit 初始值）：
# 用 API 和不传模板的用户，拿到的文件名该跟界面里跑出来的一模一样。
# 只在这里定义一份，api 层从这里 import，不要各写各的。
DEFAULT_TITLE_TEMPLATE = "{table_no}_{year_month}_负荷曲线"
DEFAULT_FILENAME_TEMPLATE = "{table_no}_{year_month}_负荷曲线"

__all__ = ["export_midwide", "generate_report", "plot_group",
           "export_csv", "DEFAULT_TITLE_TEMPLATE", "DEFAULT_FILENAME_TEMPLATE"]


def export_midwide(summary: GroupSummary, data: dict, output_dir: str) -> str:
    """把某个分组的宽表导出成 xlsx，返回文件路径。

    data 来自 DataProvider.get_group_data(summary)。
    """
    os.makedirs(output_dir, exist_ok=True)
    mstr = (summary.month_str or "").replace("-", "")
    # v2.3.8fix: 资产名必须消毒。原为直接用 summary.asset_value，
    # 而资产列的值由 _normalize_asset 处理——只 strip + 空值替换，不做字符过滤。
    # 用户表里写 `A/B栋` 就会往路径里插斜杠（目录不存在 → OSError，
    # 或目录恰好存在 → 文件被写到意外子目录）。plot_group 走了 _sanitize_name，
    # 只有这条中间宽表漏了，两处不一致。
    asset = _sanitize_name(summary.asset_value or "未命名")
    filepath = os.path.join(output_dir, f"中间宽表_{asset}_{mstr}.xlsx")
    df = pd.DataFrame(data["load_array"],
                      index=data["date_labels"],
                      columns=data["time_labels"])
    df.index.name = "日期"
    df.to_excel(filepath)
    return filepath


def plot_group(summary: GroupSummary, data: dict, output_dir: str,
               title_template: str | None = None,
               filename_template: str | None = None,
               plot_options: dict | None = None,
               billing: dict | None = None,
               price_periods: list | None = None,
               multiplier: float = 1.0) -> str:
    """给一个分组画一张图，返回 PNG 路径。

    与界面上的出图走同一个 _plot_curves，只是把参数显式传进来。
    """
    os.makedirs(output_dir, exist_ok=True)
    # v2.3.39：删掉 asset / month 两个局部变量。
    # 它们赋值后没用到——下面用的是 ctx 字典里的同名键，
    # 留着会让人误以为这两行参与了后续计算。

    load = np.asarray(data["load_array"], dtype=float)
    if multiplier and multiplier != 1.0:
        load = load * float(multiplier)

    # 模板渲染必须走 plotting.naming（主程序原样实现），不要自己再写一遍：
    #   · 占位符是 year_month / table_no / asset / sheet 四 个
    #   · 逐字 replace，未知占位符原样保留（用 .format() 会 KeyError）
    #   · 文件名要过 _sanitize_name（非法字符 / Windows 保留名 / 长度截断）
    # 自己写一份的后果：资产名 "A/B栋" 会往路径里插斜杠，"CON" 在 Windows 写不进去。
    ctx = {
        "year_month": summary.month_str or "",
        "table_no": summary.asset_value or "未命名",
        "asset": summary.asset_value or "未命名",
        "sheet": summary.sheet_name or "",
    }
    title = parse_title_template(title_template or DEFAULT_TITLE_TEMPLATE, ctx)
    fname = generate_filename(filename_template or DEFAULT_FILENAME_TEMPLATE, ctx)
    outpath = os.path.join(output_dir, fname)

    # v2.3.15fix: 同资产同月、不同 sheet 会算出同一个文件名，原实现直接覆写。
    # 桌面版出图路径（_plot_single_worker）有原子占位会自动加 _1 后缀，
    # 但本函数直接调 _plot_curves，没走那道——两条路径行为不一致，而这里是会覆盖的那条。
    # 实测：同资产同月两个 sheet → 目录里只剩 1 个 png。
    outpath, _reserve_err = _reserve_output_path(outpath)
    if _reserve_err:
        raise OSError(_reserve_err)

    _plot_curves(list(data["date_labels"]), load, list(data["time_labels"]),
                 title, outpath, opts=plot_options, bill=billing, periods=price_periods)
    return outpath


def _generation_name_index(summaries, filename_template):
    """同名文件 -> [summary, ...]（按 summaries 出现顺序）。

    同资产同月、不同 sheet 会算出同名（见 plot_group 的 _reserve_output_path 注释）；
    文件名顺延 `_1` / `_2` 后，靠 `_match_generation_summary` 取回对应那一个。
    """
    tpl = filename_template or DEFAULT_FILENAME_TEMPLATE
    index = {}
    for s in summaries or []:
        ctx = {
            "year_month": s.month_str or "",
            "table_no": s.asset_value or "未命名",
            "asset": s.asset_value or "未命名",
            "sheet": s.sheet_name or "",
        }
        index.setdefault(generate_filename(tpl, ctx), []).append(s)
    return index


def _match_generation_summary(base, index):
    group = index.get(base)
    if group:
        return group[0]
    stem, ext = os.path.splitext(base)
    match = re.match(r"^(.*)_(\d+)$", stem)
    if match:
        cand = index.get(match.group(1) + ext)
        pos = int(match.group(2))
        if cand and 0 <= pos < len(cand):
            return cand[pos]
    return None


def _produced_path_map(produced):
    """C2-5：导出端回传的权威映射 {basename(实际落盘路径): summary}。

    出图时 outpath 就是 `_reserve_output_path` 返回的实际路径（带 `_1`/`_2` 顺延），
    由 workers.run_plot_tasks 的 path_by_index 按组带回来。报告优先用它，
    不再靠 `_N` 后缀反推是哪一组。
    """
    out = {}
    for item in produced or []:
        try:
            summary, path = item
        except (TypeError, ValueError):
            continue
        if path:
            out[os.path.basename(str(path))] = summary
    return out


def generate_report(paths: list[str], failed: list, summaries: list[GroupSummary],
                    output_dir: str, filename_template: str | None = None,
                    produced=None) -> str:
    """生成批量出图的 HTML 报告，返回文件路径。

    与原 MainWindow._generate_report 的逻辑一致，只是把 self.output_dir /
    self._thread.all_summaries / self._log 换成了显式参数。

    `produced`（可选）：`[(summary, actual_path), ...]` —— 导出端按组回传的权威
    文件→组映射（C2-5）。命中的行直接用那一组；未命中的才回退到 `_N` 后缀反查。

    注意 html 变量名：本模块用 html_mod 别名，因为函数内有局部变量 html。
    原程序曾因此抛 UnboundLocalError（v2.3.7 引入，v2.3.9 修）。
    """
    os.makedirs(output_dir, exist_ok=True)
    report_path = os.path.join(output_dir, "生成报告.html")
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    success_count = len(paths)
    fail_count = len(failed)
    total = success_count + fail_count

    body = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>负荷曲线生成报告</title>
<style>
body {{ font-family: 'Microsoft YaHei', sans-serif; margin: 40px; }}
h1 {{ color: #333; }}
.success {{ color: green; }}
.failure {{ color: red; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 20px; }}
th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
th {{ background-color: #4CAF50; color: white; }}
tr:nth-child(even) {{ background-color: #f2f2f2; }}
</style>
</head>
<body>
<h1>负荷曲线批量生成报告</h1>
<p>生成时间: {now}</p>
<p>输出目录: {html_mod.escape(str(output_dir))}</p>
<p>成功 <span class="success">{success_count}</span> 张，失败 <span class="failure">{fail_count}</span> 张，总计 {total} 张。</p>
"""

    if success_count > 0:
        body += ("<h2>成功列表</h2><table><tr><th>序号</th><th>文件名</th>"
                 "<th>表号</th><th>月份</th><th>源文件</th></tr>")
        # 同名（同资产同月不同 sheet）不再只认第一个：先看导出端回传的权威映射
        # （produced，C2-5），没有记录时才按 `_N` 顺延名回查。
        name_index = _generation_name_index(summaries, filename_template)
        produced_map = _produced_path_map(produced)
        for i, p in enumerate(paths, 1):
            info = {}
            base = os.path.basename(p)
            matched = produced_map.get(base)
            if matched is None:
                matched = _match_generation_summary(base, name_index)
            if matched is not None:
                info = {"asset": matched.asset_value, "month": matched.month_str,
                        "file": os.path.basename(matched.file_path)}
            body += (f"<tr><td>{i}</td>"
                     f"<td>{html_mod.escape(base)}</td>"
                     f"<td>{html_mod.escape(str(info.get('asset', '?')))}</td>"
                     f"<td>{html_mod.escape(str(info.get('month', '?')))}</td>"
                     f"<td>{html_mod.escape(str(info.get('file', '?')))}</td></tr>")
        body += "</table>"

    if fail_count > 0:
        body += "<h2>失败列表</h2><ul>"
        for f in failed:
            body += f"<li class='failure'>{html_mod.escape(str(f))}</li>"
        body += "</ul>"

    body += "</body></html>"

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(body)
    log.info(f"生成报告已保存至: {report_path}")
    return report_path


def export_csv(rows: list[dict], output_dir: str, name: str = "导出.csv") -> str:
    """把结构化行导成 CSV（供空间表等使用）。"""
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, name)
    if not rows:
        open(path, "w", encoding="utf-8-sig", newline="").close()
        return path
    # v2.3.24：fieldnames 取**所有行**的键并集，不能只取 rows[0]。
    # csv.DictWriter 遇到 fieldnames 里没有的键会抛
    # ValueError: dict contains fields not in fieldnames。
    # 实测：第一行 {月份, 充电空间}、第二行多一个 {容量建议} → 整次导出崩。
    # 保序：按首次出现顺序，让表头顺序稳定可预期。
    fields = []
    for r in rows:
        for k in r:
            if k not in fields:
                fields.append(k)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(rows)
    return path

```

## services/pvfeedback.py（145 行）

```python
# -*- coding: utf-8 -*-
"""光伏返送详情：逐日返送电量与最大返送功率。

**来源**：从 Fusion 主程序的 ``PVFeedbackDialog._refresh`` 原样搬入，
逻辑未改。搬入原因与 ``services/loadsim.py`` 相同：算法只能有一份实现，
进度条上的数、界面上列的数、将来报告里的数必须是同一套。

⚠️ **时间权重与 spaces.seg_dt 不是同一套，勿混用**
--------------------------------------------------
这里用的是**整格差分**（照 Fusion）：

    dt[0]   = h[1] - h[0]
    dt[-1]  = h[-1] - h[-2]
    dt[i]   = (h[i+1] - h[i-1]) / 2

而 ``core/spaces.py`` 的 ``seg_dt`` 是**首尾靠时段边界补齐**：

    seg_dt[0]  = (h0 + h1)/2 - s_start
    seg_dt[-1] = s_end - (h[-1] + h[-2])/2

**准确的差异在哪里**（实测，见 tests/verify_pv_feedback.py）：
两者对同一条时段的**总和都对齐**（0–8 点都是 8.0 h），
差的是**单点分配**：pv 首点 0.25 h，seg 首点 0.125 h。

所以：
- 算「整段总量」时两者结果相同，看不出错；
- 算「部分区间」（比如只有几个点倒送）时，首尾点的能量会算得不一样，
  **而两个数字都“看起来合理”** —— 这类差异不会报错，只能靠口径文档拦住。

**结论**：返送电量必须用本文件的 dt；也不要把本文件的 dt 拿去替代 seg_dt。
两个量在业务上相关（用户会拿返送量和充电空间对比），口径必须各自照抄各自的来源。

名词：**返送 = 负荷为负 = 电往电网倒送**。本模块统计的是「倒送出去多少」，
不是「能存下多少」—— Fusion 里也没有「可存电量」这个字段。
"""
from __future__ import annotations

import logging

import numpy as np

from core.timegrid import _normalize_time_column_name, _parse_min

log = logging.getLogger(__name__)


def _dt_weights(time_labels: list[str]) -> np.ndarray:
    """每个采样点代表的时长（小时）。整格差分，与 Fusion 一致。"""
    mins = np.array([_parse_min(_normalize_time_column_name(str(t)))
                     for t in time_labels], dtype=float)
    # v3.2.5fix: 非法时刻以前直接 /60 → 9999/60=166.65h 进入差分，制造巨额虚假电量。
    # 非法标签不能当真实时刻：用最近的有效时刻插补（全无效时等分 24h）。
    valid = (mins >= 0) & (mins <= 1440)
    if len(mins) and not valid.all():
        if not valid.any():
            return np.full(len(mins), 24.0 / max(len(mins), 1))
        _idx = np.arange(len(mins))
        mins = np.interp(_idx, _idx[valid], mins[valid])
    hours = mins / 60.0
    n = hours.size
    dt = np.zeros(n, dtype=float)
    if n >= 2:
        dt[0] = hours[1] - hours[0]
        dt[-1] = hours[-1] - hours[-2]
        for i in range(1, n - 1):
            dt[i] = (hours[i + 1] - hours[i - 1]) / 2.0
    dt = np.maximum(dt, 0.0)
    return dt


def _is_sorted_hours(time_labels: list[str]) -> bool:
    """时刻是否单调递增。"""
    hours = [_parse_min(_normalize_time_column_name(str(t))) / 60.0
             for t in time_labels]
    return all(hours[i] <= hours[i + 1] for i in range(len(hours) - 1))


def pv_feedback(load_array, time_labels, date_labels, multiplier: float = 1.0):
    """逐日返送统计。

    Args:
        load_array: (n_days, n_points) 原始负荷（kW）
        time_labels: 采样点时刻标签
        date_labels: 每日日期标签
        multiplier: 倍率。Fusion 是**先乘倍率再算**——用户把倍率从 1.0 调到 2.0，
            负荷翻倍，返送量也该翻倍。漏乘会让数字停在旧值。

    Returns:
        dict：total_energy_kwh / max_power_kw / daily[] / negative_points /
              has_negative
    """
    arr = np.asarray(load_array, dtype=float)
    if arr.ndim != 2:
        raise ValueError("load_array 必须是二维数组")
    arr = arr * float(multiplier)

    # v2.3.35：时刻乱序时 dt 会被 clip 成 0，返送量静默少算。
    # 实测（96 点全程倒送 100 kW）：正常 2400 kWh，乱序 2325 kWh，**少 3.12%**。
    # 原因是 _dt_weights 的 `np.maximum(dt, 0.0)`：负的差分被抹成 0。
    # 这里先按时刻排序（load_array 列同步排），从根上避免。
    _hours = [_parse_min(_normalize_time_column_name(str(t))) / 60.0
              for t in time_labels]
    if any(_hours[i] > _hours[i + 1] for i in range(len(_hours) - 1)):
        _idx = sorted(range(len(_hours)), key=lambda i: _hours[i])
        log.warning("时刻不是递增顺序，已按时间重排后统计返送（原顺序会让 dt 被截成 0）")
        arr = arr[:, _idx]
        time_labels = [time_labels[i] for i in _idx]

    dt = _dt_weights(time_labels)
    n_days, n_pts = arr.shape
    if dt.size != n_pts:
        raise ValueError(f"time_labels 长度 {dt.size} 与列数 {n_pts} 不一致")

    daily = []
    total_energy = 0.0
    max_power = 0.0
    neg_points = 0

    for d in range(n_days):
        row = arr[d]
        neg = row < 0
        cnt = int(np.count_nonzero(neg))
        neg_points += cnt
        if cnt == 0:
            energy = 0.0
            peak = 0.0
        else:
            energy = float(np.sum(np.abs(row[neg]) * dt[neg]))
            peak = float(np.max(np.abs(row[neg])))
        total_energy += energy
        max_power = max(max_power, peak)
        daily.append({
            "date": date_labels[d] if d < len(date_labels) else f"第 {d + 1} 天",
            "energy_kwh": round(energy, 3),
            "max_power_kw": round(peak, 3),
        })

    return {
        "total_energy_kwh": round(total_energy, 3),
        "max_power_kw": round(max_power, 3),
        "negative_points": neg_points,
        "has_negative": neg_points > 0,
        "daily": daily,
    }

```

## services/tasks.py（140 行）

```python
# -*- coding: utf-8 -*-
"""任务队列：给异步端点用的轻量任务表与事件流。

为什么不用 Celery / RQ
--------------------
这是单机服务，任务量是一次导出几十张图，不是分布式队列。引入 broker 是负担。
这里只要三件东西：任务状态、事件序列、过期清理。

事件流怎么给 WebSocket
--------------------
任务跑在后台线程，WebSocket 在 asyncio 事件循环里。两者之间不做跨线程队列
（容易出竞态），而是让任务把事件 append 到一个带锁的列表，ws 端按序号增量读。
对外仍是推送语义：前端订阅后立刻收到回放，之后持续收到新事件。

事件类型（四阶段固定，与 ProcessingThread 的顺序一致）
--------------------------------------------------
  stage.parse    文件解析与映射
  stage.scan     数据扫描
  stage.preload  缓存预加载
  stage.generate 图表生成
  progress       每完成一张图
  log            普通日志
  stage.error    出错（payload 里的 failed 直接透传，前端不用再拼）
  done           结束
"""
from __future__ import annotations

import threading
import time
import uuid

__all__ = ["TaskStore", "TASK_STORE"]


class TaskStore:
    def __init__(self, ttl_seconds: int = 3600):
        self._tasks: dict[str, dict] = {}
        self._lock = threading.RLock()
        self.ttl = ttl_seconds

    def create(self, kind: str = "export") -> str:
        tid = uuid.uuid4().hex
        with self._lock:
            self._tasks[tid] = {
                "id": tid,
                "kind": kind,
                "status": "pending",
                "events": [],          # [{"seq": n, "type": ..., "payload": {...}, "t": ts}]
                "result": None,
                "error": None,
                "created_at": time.time(),
                "updated_at": time.time(),
            }
        self.cleanup()
        return tid

    def get(self, tid: str) -> dict | None:
        with self._lock:
            return self._tasks.get(tid)

    def set_status(self, tid: str, status: str) -> None:
        with self._lock:
            t = self._tasks.get(tid)
            if t:
                t["status"] = status
                t["updated_at"] = time.time()

    def emit(self, tid: str, etype: str, payload: dict | None = None) -> None:
        with self._lock:
            t = self._tasks.get(tid)
            if not t:
                return
            t["events"].append({
                "seq": len(t["events"]) + 1,
                "type": etype,
                "payload": payload or {},
                "t": time.time(),
            })
            t["updated_at"] = time.time()

    def finish(self, tid: str, result: dict) -> None:
        with self._lock:
            t = self._tasks.get(tid)
            if not t:
                return
            # 先写 result 再改 status：反过来会出现「status 已是 done、
            # result 还是 None」的极短窗口，前端轮询恰好落进去就拿到空结果
            # （表现为「0 张成功」而图已在磁盘上）。
            # 读的一方以 status 为信号，就必须保证 status 变更时 result 已就位。
            t["result"] = result
            t["status"] = "done"
            t["updated_at"] = time.time()
        self.emit(tid, "done", result)

    def fail(self, tid: str, error: str, failed: list | None = None) -> None:
        with self._lock:
            t = self._tasks.get(tid)
            if not t:
                return
            t["status"] = "failed"
            t["error"] = error
            t["updated_at"] = time.time()
        # failed 直接透传，前端不用再拼一次
        self.emit(tid, "stage.error", {"error": error, "failed": failed or []})

    def events_since(self, tid: str, seq: int) -> tuple[list[dict], bool]:
        """返回 (增量事件, 任务是否已结束)。"""
        with self._lock:
            t = self._tasks.get(tid)
            if not t:
                return [], True
            evs = [e for e in t["events"] if e["seq"] > seq]
            return evs, t["status"] in ("done", "failed")

    def cleanup(self) -> int:
        """清掉超过 ttl 的任务。返回清理数。

        _TASKS 原来是个裸 dict、只增不减；改成异步后任务会更多，
        不定期清会吃内存。这里在每次 create 时顺带扫一遍。
        """
        now = time.time()
        dead = []
        with self._lock:
            for tid, t in self._tasks.items():
                if t["status"] in ("done", "failed") and now - t["updated_at"] > self.ttl:
                    dead.append(tid)
            for tid in dead:
                self._tasks.pop(tid, None)
        return len(dead)

    def stats(self) -> dict:
        with self._lock:
            by_status: dict[str, int] = {}
            for t in self._tasks.values():
                by_status[t["status"]] = by_status.get(t["status"], 0) + 1
            return {"total": len(self._tasks), "by_status": by_status}


TASK_STORE = TaskStore()

```

## services/__init__.py（21 行）

```python
# -*- coding: utf-8 -*-
"""服务层：有状态、无界面。不得 import 任何 UI 框架。

分层规则见仓库根 AGENTS.md「分层依赖禁令」，用 tools/check_layering.py 校验。

已完成搬入：
    config.py    Config 的 45 个业务方法（配置读写、迁移链、校验、模板管理）
    provider.py  DataProvider + MemoryLimitedCache（两层缓存、宽表取数）
    capacity.py  容量与吞吐量口径（DemandBasis 两值 + 日吞吐量独立字段）

窗口几何那 4 个方法不在这里——它们是界面状态，归 ui/window_state.py。

待定：
    pipeline.py  ProcessingThread 的接口形态推迟到阶段 2，由 API 需求决定。
                 理由：API 是这个模块的消费者，消费者决定接口，
                 现在拍脑袋定签名，到阶段 2 大概率要返工。
"""
from __future__ import annotations

__all__ = ["config", "provider", "capacity"]

```
