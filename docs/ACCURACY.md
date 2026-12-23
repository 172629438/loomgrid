# LoomGrid · 精度锚点（Accuracy）

> 公开精度页 · v3.2.12（2026-12-15）
> 底稿：`tests/verify_accuracy.py`（一条命令复算全部 18 项：`python tests/verify_accuracy.py`）
> 方法学：`docs/METHODOLOGY.md`

**怎么读这张表**：每一行都是一个 anchor case——「手算怎么来」写在名字里，「工具算出多少」「差多少」两列是实测。
误差为 0 的说明工具有能力复现这个手算值；上界比较的（D2/E2）写「界−实得」。

| # | 锚点（手算依据） | 期望 | 实得 | 误差 |
|---|---|---:|---:|---:|
| A1 | 充电空间 (800−500)×8h | 2,400.0000 | 2,400.0000 | 0 |
| A2 | 放电空间 500×5h（几何口径不封顶·不乘η） | 2,500.0000 | 2,500.0000 | 0 |
| A3 | 峰段负荷 500 > 容量线 300 → 放电仍 2500 | 2,500.0000 | 2,500.0000 | 0 |
| A4 | 负荷 900 > 容量线 800 → 充电空间 0 | 0 | 0 | 0 |
| A5 | 跨午夜 22→6 拆两段总长 8h | 8.0000 | 8.0000 | 0 |
| B1 | 24h 价格序列总和（8×0.3+6×1.1+10×0.65） | 15.5000 | 15.5000 | 0 |
| B2 | 峰段点数 | 6 | 6 | 0 |
| C1 | NPV 20万/10年@8% − 100万 = Σ 折现 − 100万 | 342,016.2798 | 342,016.2798 | 5.8e−11 |
| C2 | IRR 100万→20万×10年 | 15.0984% | 15.0984% | 0 |
| C3 | 静态回收期 100万/20万 | 5.0000 | 5.0000 | 0 |
| C4 | LCOE 100万 / 200万 kWh | 0.5000 | 0.5000 | 0 |
| D1 | 无价差 → 收益 0 | 0 | −0.0000 | 0 |
| D2 | 有价差收益 ≤ 上界 450×0.95×0.9 = 384.75 | ≤ 384.75 | 370.89 | 界−实得 13.86 |
| E1 | 月度需量给出 2 个 peak 键（month_index） | 2 | 2 | 0 |
| E2 | 月度峰 ≤ demand_limit | ≤ 1000 | 539.5 | — |
| F1 | LFP 第5年 SOH = 1−(0.012×5+0.000025×365×5) | 89.4 | 89.4 | 0 |
| F2 | NMC 第5年 SOH < LFP 第5年 | 89.4 | 83.7 | 化学体系差 |
| G1 | loadgen daily_kwh 硬约束（12000） | 12000 | 12000 | 0 |

**说明**

- **A 组**用的就是用户 2026-11-10 给的几何定义（充电=容量线−负荷围成面积；放电=负荷与 X 轴围成面积），
  v2.3.40 之后 `algorithms/spaces.py` 与 `core/spaces.py` 同口径。
- **D2** 是「上界比较」不是等式：MILP 的实际收益必 ≤ `可用容量×ηd×价差`，实测 370.89 离上界 384.75 的
  13.86 差额 = 往返效率损耗（ηc×ηd）与互斥/闭环约束的自然后果。
- **F1** 的 0.012 / 0.000025 是 `_estimate_degradation` 的 LFP 标定系数（见 METHODOLOGY §7.1）。

**外部对拍（第二层）**

- 第一轮 2026-12-23 · NREL SAM（PySAM 8.0.0 Battwatts）→ 见下节。
- HOMER Grid：未做（无本地授权）。
- 上述 18 项是**内部手算锚点**（第一层：算式对不对），不是外部软件的交叉验证（第二层）。

---

## 外部对拍 · 第一轮（2026-12-23 · NREL PySAM 8.0.0 Battwatts）

脚本：`tests/verify_sam_crosscheck.py`（依赖 `pip install NREL-PySAM`，没装 → SKIP）

同 case：24 h 负荷 11,800 kWh/日 × 365 · 电价 0.30 / 0.65 / 1.10 元 · 电池 4,000 kWh / 400 kW ·
eta 0.93 · SOC 30–80% · LP 解（充 2,090.3 / 放 1,807.9 kWh/日）原样作为 custom dispatch 喂给 SAM。

| 比什么 | SAM | LoomGrid | 差 |
|---|---:|---:|---:|
| 首日 24 点充放指令 | batt_power | dis − ch | max\|Δ\| = 1.5e−5 kW（一致） |
| 年放电量 | 659,890.8 | 659,890.8 | 0.0000% |
| 年充电量（电网侧） | 726,579.4 | 762,967.7 | −4.77% |
| 年电网净购 | 4,373,688.6 | 4,410,076.9 | −0.83% |
| SOC 轨迹（首日） | — | — | max\|Δ\| = 3.50 pp |

**读法**：逐项一致的只有「首日充放指令」与「年放电量」。充电量/净购/SOC 的差异来自
SAM Battwatts 的简化化学模型（Li-ion 固定假设、不暴露单程效率参数）——**不是 LoomGrid 的缺陷**，
也不能反过来当 LoomGrid 正确的证明。**未对拍**：最优调度本身（Battwatts 没有分时电价优化）、
HOMER Grid（无本地授权）。

---

## English

**Accuracy anchors.** All 18 anchor cases are hand-calculated and reproducible with
`python tests/verify_accuracy.py`. They cover: geometric charge/discharge space
(no cap on discharge, no efficiency applied to space), time-of-use price series,
NPV/IRR/payback/LCOE identities, MILP dispatch bounds, monthly demand peaks,
Arrhenius+cycle SOH, and the `daily_kwh` normalization constraint.
Internal anchors only — external cross-checks against SAM / HOMER are on the roadmap.
