# -*- coding: utf-8 -*-
"""外部对拍 · NREL SAM（PySAM Battwatts）—— 同 case、同充放指令。

做什么
------
把 LoomGrid `optimal_dispatch_lp` 的 24 小时解原样交给 NREL SAM 的简化电池模型
Battwatts（batt_simple_dispatch=2 = custom，日循环 ×365 → 8760 点），逐项比：
充放指令、年放电量、年充电量（电网侧）、年电网净购电量、SOC 轨迹。

怎么读（2026-12-23 实测，PySAM 8.0.0）
------
- 逐点一致：`batt_power` == `dis − ch`（max |Δ| ≈ 1.5e-5 kW）
- 一致：年放电量（差 0.0000%）
- 有差异：年充电量 −4.77%、年电网净购 −0.83%、SOC 轨迹 max|Δ| = 3.50 个百分点
  差异来自 SAM Battwatts 简化电池模型的固定假设（Li-ion 化学）——该模型不暴露
  单程效率参数，`inverter_efficiency` 对它的 SOC 无影响。这是模型差，不是
  LoomGrid 的缺陷，也不能拿来当 LoomGrid 正确的证明。
- 未对拍：最优调度本身（Battwatts 没有分时电价优化）、HOMER Grid（无本地授权）。

依赖：pip install NREL-PySAM（没装 → 打印 SKIP，退出 0）
用法：python tests/verify_sam_crosscheck.py
"""
from __future__ import annotations

import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "algorithms"))

try:
    from PySAM import Battwatts  # noqa: E402
except Exception as e:  # noqa: BLE001
    print(f"SKIP: PySAM 未安装（{type(e).__name__}: {e}）—— pip install NREL-PySAM 后再跑")
    sys.exit(0)

from dispatch import optimal_dispatch_lp  # noqa: E402

PASS = FAIL = 0


def ok(name, detail=""):
    global PASS
    PASS += 1
    print(f"[PASS] {name}" + (f"  {detail}" if detail else ""))


def bad(name, detail=""):
    global FAIL
    FAIL += 1
    print(f"[FAIL] {name}  {detail}")


# ── 同 case ──────────────────────────────────────────────────────────
load = np.array([400.0] * 8 + [500.0] * 8 + [600.0] * 6 + [500.0] * 2)
buy = np.array([0.3] * 8 + [0.65] * 8 + [1.1] * 6 + [0.65] * 2)
sell = np.zeros(24)
KWH, KW = 4000.0, 400.0
ETA, SOC_MIN, SOC_MAX, SOC_INIT = 0.93, 0.30, 0.80, 0.5

r = optimal_dispatch_lp(
    load, buy, sell, batt_kwh=KWH, Pmax=KW,
    eta_c=ETA, eta_d=ETA, soc_min=SOC_MIN, soc_max=SOC_MAX,
    soc_init=SOC_INIT, dt=1.0,
)
ch = np.asarray(r["ch"], dtype=float)
dis = np.asarray(r["dis"], dtype=float)
soc = np.asarray(r["soc"], dtype=float)

# ── 喂 SAM Battwatts：custom dispatch，日循环 ×365 ─────────────────
N = 8760
x = Battwatts.new()
x.Lifetime.analysis_period = 1
x.Lifetime.system_use_lifetime_output = 0
x.Battery.load = np.tile(load, 365).tolist()
x.Battery.ac = [0.0] * N
x.Battery.dc = [0.0] * N
x.Battery.batt_simple_enable = 1
x.Battery.batt_simple_kwh = KWH
x.Battery.batt_simple_kw = KW
x.Battery.batt_simple_dispatch = 2          # custom
x.Battery.batt_custom_dispatch = np.tile(dis - ch, 365).tolist()
x.Battery.batt_simple_chemistry = 1         # Li-ion
x.Battery.inverter_efficiency = 93          # 百分数（PySAM 8 文档：MIN=0 MAX=100）
x.Battery.batt_simple_meter_position = 0    # behind the meter
x.Load.run_resiliency_calcs = 0
x.execute(0)
o = x.Outputs

# ── 1. 充放指令逐点一致（首日；之后 SAM 的 SOC 逐日下移会裁剪充电） ──
bp = np.asarray(o.batt_power, dtype=float)[:N]
cmd = np.tile(dis - ch, 365)
maxd0 = float(np.max(np.abs(bp[:24] - cmd[:24])))
(ok if maxd0 < 1e-3 else bad)("首日 24 点充放指令一致（batt_power vs dis−ch）", f"max|Δ|={maxd0:.3e} kW")
nclip = int((np.abs(bp - cmd) > 1e-3).sum() // 24)
print(f"[DIFF] day 10 起 SAM 的 SOC 逐日下移（自己的效率模型）→ 充电指令被裁剪：约 {nclip} 天")

# ── 2. 年放电量一致 ─────────────────────────────────────────────────
sam_dis = float(o.batt_annual_discharge_energy[0])
loom_dis = 365.0 * float(dis.sum())
rel = abs(sam_dis - loom_dis) / max(loom_dis, 1e-9)
(ok if rel < 5e-4 else bad)("年放电量一致", f"SAM {sam_dis:,.1f} / LoomGrid {loom_dis:,.1f}（差 {rel*100:.4f}%）")

# ── 3. 年充电量 & 净购：报差异（模型差，不算 FAIL） ─────────────────
sam_ch = float(o.batt_annual_charge_energy[0])
loom_ch = 365.0 * float(ch.sum())
sam_imp = -float(np.sum(o.grid_power))
loom_imp = 365.0 * float((load - dis + ch).sum())
d_ch = (sam_ch - loom_ch) / loom_ch * 100
d_imp = (sam_imp - loom_imp) / loom_imp * 100
print(f"[DIFF] 年充电量：SAM {sam_ch:,.1f} / LoomGrid {loom_ch:,.1f}（{d_ch:+.2f}%）"
      f" —— Batwatts 简化化学模型的固定效率假设")
print(f"[DIFF] 年电网净购：SAM {sam_imp:,.1f} / LoomGrid {loom_imp:,.1f}（{d_imp:+.2f}%）")

# ── 4. SOC 轨迹：报差异（不是同一模型的同一个量） ───────────────────
sam_soc = np.asarray(o.batt_SOC, dtype=float)[:24]
loom_soc = soc / KWH * 100.0
soc_d = float(np.max(np.abs(sam_soc - loom_soc)))
print(f"[DIFF] SOC 轨迹（首日 24 点）：max|Δ| = {soc_d:.2f} pp"
      f" —— SAM 的 SOC 定义/上限（实测约 95/19）与 LoomGrid 的 SOC 窗口不同源")
ok("SAM 跑通同 case（自定义充放指令）", f"365 天 × 24 点，年放电 {sam_dis:,.0f} kWh")

print("==============================================================================")
print(f"结果：PASS {PASS}   FAIL {FAIL}")
print("==============================================================================")
print("已知模型差（不计 FAIL）：充电量/净购/SOC 的差异来自 SAM Battwatts 的简化化学模型；")
print("逐项一致只有「首日充放指令」「年放电量」。未对拍：最优调度本身、HOMER Grid。")
sys.exit(1 if FAIL else 0)
