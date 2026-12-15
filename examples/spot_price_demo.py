# -*- coding: utf-8 -*-
"""市场化电价示例（v3.2.12）：把任意「现货价」序列直接喂给 optimal_dispatch_lp。

buy_price / sell_price 是任意长度 T 的数组，不要求分时时段。
这里用一条「示意」现货价（不是真实市场价格，仅演示接口）：

    python examples/spot_price_demo.py

背景：发改办价格〔2025〕1656 号（2026-03-01 起，9 地市场化用户不再执行固定分时电价）
→ 直接参与市场交易的项目需要传现货/中长期价格曲线，而不是固定峰平谷。
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "algorithms"))

import dispatch  # noqa: E402

N = 96
DT = 0.25
hours = np.arange(N) * DT

# 一条 96 点「现货价」示意曲线：半夜低、傍晚尖峰、午后小谷
spot = (0.35
        + 0.55 * np.exp(-((hours - 19.0) ** 2) / 6.0)      # 傍晚尖峰
        - 0.15 * np.exp(-((hours - 13.0) ** 2) / 9.0)      # 午后小谷
        + 0.05 * np.sin(hours / 24 * 2 * np.pi * 2))

load = 500.0 + 250.0 * np.sin((hours - 6) / 24 * 2 * np.pi) ** 2
sell = spot * 0.8          # 上网价（示意）：现货价的 80%

r = dispatch.optimal_dispatch_lp(
    load_kw=load, buy_price=spot, sell_price=sell,
    batt_kwh=1000, Pmax=500,
    eta_c=0.95, eta_d=0.95, soc_min=0.05, soc_max=0.95,
    soc_init=0.05, dt=DT,
)

print(f"现货场景示意：可行={r.get('feasible')}")
if r.get("feasible"):
    print(f"  日收益 {r['revenue']:.2f} 元")
    print(f"  充 {np.sum(r['ch']) * DT:.0f} kWh / 放 {np.sum(r['dis']) * DT:.0f} kWh")
    print(f"  期末 SOC {r['soc'][-1]:.0f} kWh（= 期初）")
print("注：价格是示意值，不是真实市场数据。")
