<div align="center">

<img src="assets/loomgrid-icon-256.png" width="60" alt="LoomGrid 能量织境">

# LoomGrid

**工商业储能测算工作台**
<sub><i>C&amp;I Energy Storage Sizing Studio</i></sub>

<sub>把一条负荷曲线，织成一份能签的方案</sub>

<br>

**Pro / Pro Max · v1.0 Beta**　·　2027-01-02

<sub>全新 QML + Qt Quick 工作台 · 免安装 · 本地运行</sub>

**[下载 Pro · 258 MB](https://github.com/172629438/loomgrid/releases/tag/pro-v1.0-beta)**　·　**[下载 Pro Max · 418 MB](https://github.com/172629438/loomgrid/releases/tag/pro-max-v1.0-beta)**

[看工作台](#界面实拍)　·　[版本怎么选](#该用哪个版本)　·　[旧版下载](https://github.com/172629438/loomgrid/releases)

<br>

[![License](https://img.shields.io/badge/license-MIT%20%2B%20Anthropic%20exclusion-2f6b4f?style=flat-square)](LICENSE)
[![Pro v1.0 Beta](https://img.shields.io/badge/Pro-v1.0%20Beta-9a7b2e?style=flat-square)](https://github.com/172629438/loomgrid/releases/tag/pro-v1.0-beta) [![Pro Max v1.0 Beta](https://img.shields.io/badge/Pro%20Max-v1.0%20Beta-9a7b2e?style=flat-square)](https://github.com/172629438/loomgrid/releases/tag/pro-max-v1.0-beta)
[![verify](https://github.com/172629438/loomgrid/actions/workflows/ci.yml/badge.svg)](https://github.com/172629438/loomgrid/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-1f3a5f?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/PySide6-6.5%2B-1f3a5f?style=flat-square&logo=qt&logoColor=white)](https://www.qt.io/qt-for-python)
![Algorithms](https://img.shields.io/badge/algorithms-12_modules-2b2b2b?style=flat-square)
[![Accuracy](https://img.shields.io/badge/accuracy-18_anchors-c9a227?style=flat-square)](docs/ACCURACY.md)

<br>

**[在线完整介绍 ▸](https://172629438.github.io/loomgrid/)**　·　**[快速开始](#快速开始)**　·　**[该用哪个版本](#该用哪个版本)**　·　**[核心算法](#核心算法)**　·　**[怎么保证算得对](#怎么保证算得对)**　·　**[文档](#文档)**　·　**[参与贡献](CONTRIBUTING.md)**

<br>

<sub><b>BESS sizing tool for China's C&amp;I market</b> — feed it a load curve and the local time-of-use tariff, get capacity, dispatch, savings and payback. Free to use under a modified MIT-based licence (Anthropic excluded). Core sizing runs offline. 33 grid pricing zones built in.</sub>
<sub>A free alternative to HOMER Grid, NREL SAM and Excel for behind-the-meter storage sizing — if your project is in China.</sub>

</div>

<a href="https://172629438.github.io/loomgrid/"><img src="assets/readme/banner.png" alt="LoomGrid — 把一条负荷曲线，织成一份能签的方案（点图进在线版）"></a>

<div align="center"><sub><code>图版 00</code>　卷首 —— 点图进在线版。在那儿这张图是可交互的：鼠标移上去就能读出任意时刻的负荷、SOC 和电价；还有三引擎对拍、v1.0 Beta 界面实拍、四层架构图</sub></div>

---

<table>
<tr>
<td width="18%"><b>它做什么</b></td>
<td>读进一条负荷曲线和当地分时电价 → <b>装多大</b>、<b>怎么充放</b>、<b>几年回本</b></td>
</tr>
<tr>
<td><b>凭什么信</b></td>
<td><a href="docs/ACCURACY.md">18 个手算锚点</a> · <a href="docs/METHODOLOGY.md">口径说明书</a> · 121 个验证脚本 · 65 项 CI 断言</td>
</tr>
<tr>
<td><b>怎么用</b></td>
<td>下载免安装包、双击即用 · 或 <code>pip install loomgrid-algos</code>（只装算法层）</td>
</tr>
<tr>
<td><b>不许诺</b></td>
<td>不做微网 / 离网 / 多能互补——那是 HOMER 的主场</td>
</tr>
</table>

<img src="assets/readme/plate-01-day.png" alt="图版 01 — 一日：负荷 × 峰平谷电价 × 充放功率 × SOC（optimal_dispatch_lp 真解）">

<div align="center"><sub><code>图版 01</code>　一日 —— 2000 kWh / 400 kW 系统、<code>optimal_dispatch_lp</code> 对 96 点负荷的真实求解：充 3,032 kWh / 放 2,736 kWh，日省 ¥1,663，SOC 全程 8–95%。<b>不是手画的示意图。</b></sub></div>

<img src="assets/demo.webp" alt="充放策略演示（optimal_dispatch_lp 真解）">

<div align="center"><sub><code>图版 01 · 织入</code>　一天五段充放，SOC 全程在 8–95% 保护区间内 —— 每一帧都是 <code>algorithms/dispatch.py</code> 的 <code>optimal_dispatch_lp</code> 真跑出来的，不是手画的示意</sub></div>

---

<details>
<summary><b>目录（点开）</b></summary>

**先弄明白这东西是什么**
- [English summary](#english-summary)
- [这是什么](#这是什么)
- [和同类工具怎么选](#和同类工具怎么选)
- [该用哪个版本](#该用哪个版本)
- [快速开始](#快速开始)
- [从电表到方案](#从电表到方案)

**技术细节**
- [核心算法](#核心算法)
- [核心能力](#核心能力)
- [藏在细节里的设计](#藏在细节里的设计)
- [视觉与动效](#视觉与动效)
- [架构与设计](#架构与设计)
- [技术栈与环境](#技术栈与环境)

**凭什么信它的数**
- [怎么保证算得对](#怎么保证算得对)
- [已知边界](#已知边界)

**其余**
- [版本说明](#版本说明)
- [写给同行的话](#写给同行的话)
- [文档](#文档) · [口径说明书 METHODOLOGY](docs/METHODOLOGY.md) · [精度锚点 ACCURACY](docs/ACCURACY.md) · [ROADMAP](ROADMAP.md)
- [接下来](#接下来)
- [常见问题](#常见问题)
- [参与贡献](#参与贡献)
- [致谢](#致谢)
- [许可](#许可)

</details>

---

<details>
<summary><b>English summary（点开）</b></summary>

## English summary

**LoomGrid is a free, source-available desktop tool for sizing behind-the-meter battery storage in China's commercial & industrial market.**

If you are looking for a source-available alternative to HOMER Grid, HOMER Pro or NREL SAM, and your project is in China, the missing piece in those tools is the tariff. China has no national time-of-use file: every province defines its own peak / flat / valley segments, its own seasonal groupings, and its own prices. Practitioners rebuild that table from provincial NDRC notices, by hand, for every project.

LoomGrid ships **33 grid pricing zones built in**, and does the rest of the chain:

- **Input** — drag in an 8760-row load profile, or generate a synthetic one (25 industries × provincial baselines × equipment Markov chains × noise smoothing)
- **Sizing** — charge/discharge headroom under daily and segmented accounting; sensitivity sweep across six capacity points
- **Dispatch** — three engines on the same data: greedy, day-by-day simulation, and linear programming. Compare them; the disagreements are informative
- **Economics** — NPV / IRR / payback / LCOE, with demand charges, battery degradation, and the 114号文 capacity-price mechanism
- **Output** — dual-theme charts, Excel export, and a printable sizing report

No installer, no Python required: download a release archive, unzip, double-click. Source-available under a modified MIT-based licence (Anthropic excluded); see LICENSE for details. Core sizing needs no network: no account, no telemetry, no cloud. An online PV dataset is contacted only when you explicitly ask for it.

```text
pip install loomgrid-algos   # the twelve algorithm modules alone, no GUI
```

> **When you should use something else:** if your project needs multi-energy microgrid optimisation, off-grid architecture search, or hybrid PV+wind+diesel dispatch, HOMER is built for exactly that and does it better. If you need detailed PV performance modelling with weather files and module databases, NREL SAM covers far more ground. LoomGrid is deliberately narrow: one country, one application, done in full depth.

</details>

---

## 这是什么

> 一个储能工程师，为解放自己的重复劳动写出来的桌面工具。读进客户的用电曲线和当地分时电价，算清楚「装多大、怎么充放、能省多少、几年回本」。

不是演示 Demo。前身 Ultra 是 3.6 万行 Python + PySide6、99 个类；v0.4 Beta 起是 QML + Qt Quick 的新工作台。**不优雅，但真实**——包括走得通的路和绕过的弯。

### 你可能需要它，如果：

| 你的处境 | 这里有什么 |
|---|---|
| 刚接触储能测算，不知道容量怎么定 | 12 个可独立运行的算法模块，每个都能单独跑 |
| 想知道充放电空间到底怎么算 | `spaces.py`：给定曲线和电价时段，逐段算可充/可放 |
| 在选调度策略 | `dispatch.py`：贪心 / 逐日仿真 / 线性规划，三份实现同文件对照 |
| 要跟人解释「为什么是这个容量」 | `milp.py`：MILP 全局最优，含多设备选型与更换周期（Pro Max 线） |
| 想验证自己的经济模型 | `finance.py`：NPV / IRR / 回收期 / LCOE，IRR 有二分法兜底 |
| 需要一条像样的曲线做测试 | `loadgen.py`：25 行业 × 省份基线 × 设备 Markov × 噪声平滑 |

### 和手工做方案比，差在哪

| 环节 | 手工 | 用这个 |
|---|---|---|
| 拉 8760 行负荷、拆日期时间 | Excel 公式 + 手工拖 | 拖进去自动识别列 |
| 按省份拆峰平谷时段 | 查政策、手填时段表 | 选省份自动加载 33 个电网价区已整理的电价 |
| 算充放空间 | 逐时段列公式，或凭经验拍 | 逐日 / 分段两种口径自动算 |
| 试不同容量 | 改一个参数重算一遍 | 敏感性表一次出 6 个容量点 |
| 出图 | 手调坐标轴、配色 | 深浅双主题批量出图 |
| 结果对不对 | 靠经验 | pytest 全套 + 121 个验证脚本；其中 3 个纯算法脚本在 CI 跑 65 项断言 |

**它不替你做判断。** 峰谷价差取多少、循环按几次、需量按哪个口径——这些还得你自己定。工具的价值是把搬运那七成省下来，让你有时间想这三成。

---

## 和同类工具怎么选

先说清楚**它不是什么**——这样你才好判断要不要往下读。

|  | **LoomGrid** | HOMER Grid / Pro | NREL SAM | Excel 手工 |
|---|---|---|---|---|
| 授权 | 基于 MIT 修改的许可证（含特定主体排除条款），免费 | 商业授权 | 免费（NREL 出品） | 你已经有 |
| **中国分时电价** | **内置 33 个价区，带政策文号** | 需自建时段表 | 需自建时段表 | 手填 |
| 界面语言 | 中文 | 英文 | 英文 | — |
| 调度求解 | 贪心 / 逐日仿真 / LP / MILP，可互相对拍 | 专有多目标优化 | 内置模型（开源） | 公式，或凭经验拍 |
| 免安装 | 是（压缩包双击即用） | 否 | 否 | 视 Office 情况 |
| 覆盖范围 | 中国单体工商业项目 | 微网 / 离网 / 多能互补 | 光伏光热风电 + 财务建模 | 任何 |

**三条判断线：**

1. **项目在中国，只做单体工商业储能** → 用这个。HOMER 和 SAM 的中国电价要你自己一条条填，填错一段整份方案就是错的。
2. **项目要微网 / 离网 / 光柴储多能互补** → 用 HOMER。它在这件事上做了二十年，不逞强。
3. **项目以光伏为主，要详细发电量建模** → 用 NREL SAM。气象数据、组件库、遮挡模型它都全。

这个工具选的是**窄而深**：一个国家、一个场景，做到底。所以它敢把 33 个价区电价、114 号文容量电价、省级需量口径这些细碎东西全部内置——这些恰好是大工具不会替你做的。

---

## 该用哪个版本

两条产品线都已推出 **QML + Qt Quick 重构的新工作台**（v1.0 Beta）。前身名字保留：Fusion v2.3.40 → **Pro**，Ultra v3.2.10 → **Pro Max**。

| | **Pro** | **Pro Max** |
|---|---|---|
| 当前版本 | **v1.0 Beta** | **v1.0 Beta** |
| 路线 | 常规测算、日常工作流 | 高级分析、复杂测算 |
| 前身 | Fusion v2.3.40 | Ultra v3.2.10 |
| 源码 | `pro/` · `python -m pro` | `pro_max/` · `python -m pro_max` |
| 下载 | 258 MB · [pro-v1.0-beta](https://github.com/172629438/loomgrid/releases/tag/pro-v1.0-beta) | 418 MB · [pro-max-v1.0-beta](https://github.com/172629438/loomgrid/releases/tag/pro-max-v1.0-beta) |

**第一次用 → 从 Pro 开始。** 需要更完整的高级分析 → 看 Pro Max。

**正在交付的项目 →** v1.0 仍在 Beta 阶段。已有项目建议保留原版与配置，先用同一份数据复核关键结果，再决定是否迁移。

前代稳定选择（已有项目、迁移过渡）：[Fusion v2.3.40](https://github.com/172629438/loomgrid/releases/tag/fusion-v2.3.40) · [Ultra v3.2.10](https://github.com/172629438/loomgrid/releases/tag/ultra-v3.2.10)。新架构定稿见 `docs/adr/`。

<details>
<summary><b>点开看：Fusion / Ultra 时代的对比表与版本号史</b></summary>

> **命名（2026-12-24 起）**：两条线改名 —— **Fusion v2.3.40 → Pro**，**Ultra v3.2.10 → Pro Max**。
> 新名下的重构体在 `pro/`（入口 `python -m pro`）与 `pro_max/`（入口 `python -m pro_max`）：QML + Qt Quick 界面，
> 对拍 48/48 全绿（`tools/parity_pro.py` / `parity_pro_max.py`），启动 0.18s / 66 MB（旧版 0.80s / 1.03s）。
> 新名最新 Release（2027-01-02，**v1.0 Beta**）：[Pro v1.0 Beta](https://github.com/172629438/loomgrid/releases/tag/pro-v1.0-beta) · [Pro Max v1.0 Beta](https://github.com/172629438/loomgrid/releases/tag/pro-max-v1.0-beta)；上一个 Beta 见 [Pro v0.9 Beta](https://github.com/172629438/loomgrid/releases/tag/pro-v0.9-beta) · [Pro Max v0.9 Beta](https://github.com/172629438/loomgrid/releases/tag/pro-max-v0.9-beta)。下方表格里旧名（Fusion / Ultra）的链接仍可用。架构定稿见 `docs/adr/`。

**30 秒选完（前代 Fusion / Ultra 时代）**：

| 你的情况 | 用这个 |
|---|---|
| 明天要交方案，要稳 | **[Fusion v2.3.40](https://github.com/172629438/loomgrid/releases/tag/fusion-v2.3.40)** |
| 功能越多越好 | **[Ultra v3.2.10](https://github.com/172629438/loomgrid/releases/tag/ultra-v3.2.10)** |
| 想读源码，9.5k 行比 36k 行好读 | **[Fusion v2.3.40](https://github.com/172629438/loomgrid/releases/tag/fusion-v2.3.40)** |
| 想研究三层叠加引擎的完整实现 | **[Backup v2.29](https://github.com/172629438/loomgrid/releases/tag/backup-v2.29.0)** |
| 想看看真实项目的弯路长什么样 | **[Reference v2.29](https://github.com/172629438/loomgrid/releases/tag/reference-v2.29.0)** |
| 想看某个功能最早怎么写的 | **[Fusion v1.1 ~ v2.3.0](https://github.com/172629438/loomgrid/releases)** |

两个前代版本不是「新旧」，是**两条路线**：

<img src="assets/readme/plate-06-versions.png" alt="图版 06 — 两条路线：Fusion 求稳 / Ultra 求全">

<div align="center"><sub><code>图版 06</code>　两条路线 —— 一条求「稳」，一条求「全」；不是新旧，是取舍</sub></div>

| | **Fusion v2.3.40** | **Ultra v3.2.10** |
|---|---|---|
| 定位 | 稳定优先（当年生产推荐） | 功能最全 |
| 代码量 | 9,533 行 | 36,476 行 |
| 架构 | 另写一遍，流式处理 | 单文件全功能 |
| 吞吐 | Ultra 的三成 | 基准 |
| 内存占用 | 低 | 高 |
| MILP 全局规划 | — | ✓ |
| 四目标 Pareto | — | ✓ |
| 13 步综合诊断 | — | ✓ |
| 三层叠加负荷引擎 | 简化版 | 完整 |
| 13 个动效组件 | — | ✓ |
| 稳定性 | 高（跑得久） | 中（功能密度超过测试覆盖） |

> **关于版本号**：2026-10-28 做过一次版本序列重整。原 v3.2.2~v3.2.8 与 v2.3.1~v2.3.3 那些中间版本，源码从未提交进仓库、Release 上的包又打不开，按「每个版本必须有源码、必须有能打开的 exe」的标准撤销了版本号，最终代码统一重新发布为 **Ultra v3.2.2** 与 **Fusion v2.3.1**。原各版本的更新说明全部合并进新版本条目，逐条见 [CHANGELOG](CHANGELOG.md)。重整之后两条线继续迭代，前代为 **Fusion v2.3.40** 与 **Ultra v3.2.10**。

> **为什么稳定版推荐的是行数少的那个**：Ultra 功能密度更高——MILP、四目标 Pareto、13 步诊断、13 个动效组件、三层引擎回填都在里面，能力上限高，路径也多。Fusion 是另写一遍的轻量路线，吞吐是 Ultra 的三成但内存低、跑得久。这不是谁更好，是你要「稳」还是要「全」。

</details>

---

## 快速开始

**① 下载桌面版（不装环境）**

| 版本 | 下载 | 包体 |
|---|---|---:|
| **Pro v1.0 Beta** | [pro-v1.0-beta](https://github.com/172629438/loomgrid/releases/tag/pro-v1.0-beta) | 258 MB |
| **Pro Max v1.0 Beta** | [pro-max-v1.0-beta](https://github.com/172629438/loomgrid/releases/tag/pro-max-v1.0-beta) | 418 MB |

下载压缩包 → 完整解压 → 双击 `LoomGrid-Pro\LoomGrid-Pro.exe`（Pro Max 用 `LoomGrid-ProMax\LoomGrid-ProMax.exe`）。自带完整运行时，不装 Python 也能用。
`_internal\` 目录必须和 exe 保持同级，不要单独把 exe 拎出来。

还没决定下哪个？[**先去在线介绍看一眼界面和算法对比 →**](https://172629438.github.io/loomgrid/)

**② 从源码跑**

```bash
git clone https://github.com/172629438/loomgrid.git
cd loomgrid
pip install PySide6 numpy pandas scipy matplotlib \
            plotly seaborn openpyxl ortools

python -m pro            # Pro（前身 Fusion v2.3.40）—— QML + Qt Quick
python -m pro_max        # Pro Max（前身 Ultra v3.2.10）
```

按 `F1` 查看内置手册。

**③ 只看算法**（不装 GUI 依赖）

```bash
python examples/quickstart.py
```

零外部数据，七个步骤跑通全链路。

<details>
<summary><b>点开看：旧版 Fusion / Ultra 的下载与源码入口</b></summary>

到 [Releases](https://github.com/172629438/loomgrid/releases) 选你要的版本——**每个版本一个独立压缩包**，自带完整运行时，不需装 Python。

| 版本 | 适合 | 包体 |
|---|---|---|
| [**Fusion v2.3.40**](https://github.com/172629438/loomgrid/releases/tag/fusion-v2.3.40) | **正式做方案**，稳定优先选它 | 143 MB |
| [**Ultra v3.2.10**](https://github.com/172629438/loomgrid/releases/tag/ultra-v3.2.10) | 功能最全，要 MILP / Pareto / 诊断就上 | 282 MB |
| [Backup v2.29](https://github.com/172629438/loomgrid/releases/tag/backup-v2.29.0) | Ultra 历史快照，含三层叠加引擎原文 | 139 MB |
| [Reference v2.29](https://github.com/172629438/loomgrid/releases/tag/reference-v2.29.0) | 早期分支，含占位方法，**不要做正式方案** | 267 MB |
| [Fusion v1.1 ~ v2.3.0](https://github.com/172629438/loomgrid/releases) | 考古、版本对比 | 各 135 MB |

```bash
python "apps/负荷曲线批量生成Ultra.py"
```

</details>

---

## 核心算法

十二个模块从 3.6 万行主程序里剥离，标准是：不依赖 GUI、不依赖全局状态、能单独 import 就跑。

**不想下载 GUI 的话，算法层可以单独装：**

```bash
# PyPI 上装（3.2.5 起）
pip install loomgrid-algos

# 或直接从 GitHub 装
pip install git+https://github.com/172629438/loomgrid.git

# 需要 LP / MILP 时再补两个依赖
pip install scipy ortools
```

> PyPI：https://pypi.org/project/loomgrid-algos/ （3.2.5 已上架）

```python
from loomgrid_algos import dispatch

result = dispatch.optimal_dispatch_lp(
    load_kw=load, buy_price=buy, sell_price=sell,
    batt_kwh=2000.0, Pmax=500.0,
)
# 返回 dict：{ch, dis, soc, revenue, peak_demand, feasible, message}
# 另含原始账单字段：baseline_cost / operating_cost / energy_cost / demand_cost / buy_cost / sell_revenue ...
```

全部模块不依赖 GUI、不依赖全局状态；`import loomgrid_algos` 本身不做任何子模块导入，用哪个加载哪个。

| 模块 | 内容 | 行数 |
|---|---:|---:|
| [`periods.py`](algorithms/periods.py) | 电价时段归一化、类型词表映射、分段合并、价格序列 | 227 |
| [`spaces.py`](algorithms/spaces.py) | 充放电空间（逐日 / 分段两种口径） | 332 |
| [`dispatch.py`](algorithms/dispatch.py) | 贪心 / 逐日仿真 / 线性规划三种调度 | 750 |
| [`milp.py`](algorithms/milp.py) | MILP 容量规划（多设备选型 + 更换周期 + 需量电费） | 593 |
| [`finance.py`](algorithms/finance.py) | NPV / IRR / 回收期 / LCOE | 237 |
| [`loadgen.py`](algorithms/loadgen.py) | 三层叠加负荷生成引擎 | 275 |
| [`diagnostics.py`](algorithms/diagnostics.py) | 负荷指纹分析与行业匹配 | 379 |
| [`battery.py`](algorithms/battery.py) | rainflow 循环计数 + SOH 曲线 | 160 |
| [`sensitivity.py`](algorithms/sensitivity.py) | tornado 单因子敏感 + Monte Carlo | 77 |
| [`trace.py`](algorithms/trace.py) | 数字可溯源拆解（NPV / 调度） | 258 |
| [`pareto.py`](algorithms/pareto.py) | 效率曲线 + 容量 Pareto 扫描 | 70 |
| [`casefile.py`](algorithms/casefile.py) | case JSON 存取 / 校验 / run_case | 98 |
| [`algorithms_demo.py`](examples/algorithms_demo.py) | 不看源码先看效果：全部模块各调用一遍 | 285 |

> 12 个模块合计 3,540 行；加上 `_common.py`（540 行）与 `__init__.py`（66 行），`algorithms/` 共 **4,146 行**。

想直接看效果：`python examples/algorithms_demo.py`。用现场构造的数据把全部模块跑一遍，不需要准备任何外部文件，也不用先安装。

### 三个调度引擎同时跑同一组数据

<img src="assets/readme/plate-02-engines.png" alt="图版 02 — 三引擎对拍：LP / 逐日仿真 / 贪心">

<div align="center"><sub><code>图版 02</code>　三引擎对拍 —— 同一条负荷、同一套电价（0.90 元价差）、同一个 2000 kWh 系统，三种调度各跑一遍</sub></div>

同一条负荷、同一套电价（0.90 元价差）、同一个 2000 kWh 系统，三个引擎各跑一遍：

| 引擎 | 充 kWh | 放 kWh | 日套利 | 相对 LP |
|---|---:|---:|---:|---:|
| LP（线性规划） | 3,032 | 2,736 | ¥1,663 | 100% |
| 逐日仿真 | 2,189 | 1,653 | ¥1,199 | 72% |
| 贪心 | 0 | 38 | ¥11 | &lt;1% |

> 三种策略的充电许可与优化目标可能不同，本表用于解释策略差异，不代表同约束下的求解器性能排名。完整口径（初始 / 终止 SOC、效率、免费初始电量）见 [docs/METHODOLOGY.md](docs/METHODOLOGY.md)。

**差异不是实现细节，是场景不同。**

贪心几乎不动，因为它设计上就是「新能源消纳优先」——没有光伏或风电时，它不会主动从电网买电充电。用它算纯套利收益，会得到接近零的结果。

逐日仿真按时段规则执行，比 LP 少放 39.6%（2,736 → 1,653 kWh）、日套利少 27.9%（¥1,663 → ¥1,199）：它不做跨时段全局优化，只在每个时段按规则动作，所以错过了 LP 找到的「13:00–16:00 补一次充、16:00 再放到 20:00」这类跨段机会。

**这两个引擎返回的 SOC 单位还不一样**——逐日仿真返回百分比（0–100），贪心返回的值对不上容量（实测 1.6 量级，而容量是 2000 kWh）。所以对拍前得先把口径对齐，这也是为什么图里贪心的轨迹是用充放功率自己积分出来的。（这是 v3.2.10 时的口径现状；对拍脚本会先统一口径。）

`examples/quickstart.py` 会算出一条不那么漂亮的结论——**容量不是越大越好，而且这一组参数下大头都不划算**：

| 容量 | 回收期 | NPV（6% / 15 年） | 说明 |
|---:|---:|---:|---|
| 500 kWh | 3.7 年 | +49.6 万 | 日循环上限 484 kWh 能吃满 |
| 800 kWh | 6.5 年 | +20.0 万 | ← 拐点：从这一档开始装不满 |
| 1000 kWh | 9.3 年 | −5.4 万 | 超过日循环上限 484 kWh |
| 1500 kWh | 22.3 年 | −68.8 万 | |
| 2000 kWh | 73.1 年 | −132.3 万 | |
| 3000 kWh | 不可回收 | −259.2 万 | |

注意最后两列：这组参数（750 元/kWh、0.88 元价差、330 天）下，只有 500–800 kWh 两档 NPV 为正。
示例想说明的是「瓶颈在负荷侧」——峰段可削量与谷段余量把日循环锁在 484 kWh，
装得再大也只能闲置。真实项目把峰谷价差、投资单价、利用天数换成实测值后，拐点位置会变。

每个模块的**问题、输入输出、核心逻辑、参数含义、踩过的坑** → [`algorithms/README.md`](algorithms/README.md)

---

## 从电表到方案

一条电表曲线要走过的六段路。每一段都能停下来看 —— 中间结果可导出，图与表同源。

<img src="assets/readme/plate-05-flow.png" alt="图版 05 — 一条流水线：从电表到方案">

<div align="center"><sub><code>图版 05</code>　一条流水线 —— 从电表数据到一份能交的方案，六段路：认列 → 充放空间 → 调度 → 经济性 → 交付</sub></div>

---

## 核心能力

<table>
<tr><td width="20%"><b>数据接入</b></td><td>Excel/CSV 宽表批量读取 · 自动列类型识别（日期/时间/负荷/资产） · 跨文件映射规则复用</td></tr>
<tr><td><b>负荷处理</b></td><td>25 行业参数库 · 三层叠加模拟引擎 · 光伏降粒度对齐与净负荷合成 · 负荷指纹分析</td></tr>
<tr><td><b>储能测算</b></td><td>充放电空间（按容量/按需量两种电费模式） · 三套调度引擎 · MILP 精准规划 · 四目标 Pareto · 多场景扫描</td></tr>
<tr><td><b>经济诊断</b></td><td>NPV / IRR / LCOE / 动态回收期 · 月度电费结算对比 · 13 步综合诊断 · 循环退化建模</td></tr>
<tr><td><b>交付输出</b></td><td>Matplotlib 批量出图（深浅双主题） · HTML 报告与方案建议书 · 技术偏差表与配置清单</td></tr>
<tr><td><b>数据校验</b></td><td>导出清洗后的中间宽表（行=日期 / 列=时刻） · 在 Excel 里画折线图即可肉眼核对清洗结果 · 排查倍率错位、丢点、空值归零</td></tr>
</table>

---

## 藏在细节里的设计

下面这些不是功能列表上的条目。**它们都是被真实数据撞出来的**——某个客户的表打不开、某个省份的电价对不上、某次算出了一个不可能的负数——然后才补进去的一行行分支。

用的人不会注意到它们，除非它们不在。

### 零、高级模式：写死的工程参数交给你改

默认所有工程/经济参数用内置默认值。Pro Max「系统设置 → 高级模式参数…」打开高级模式后，可逐项自定义；
高级模式关闭时一律回落默认值（覆盖值保留，重新打开即生效）。参数落盘在 `column_mapping_config.json` 的
`app_settings.advanced_mode` / `app_settings.advanced_params`，读取入口 `core/advanced_params.py`
（`PARAM_SPECS` / `get_param` / `set_param` / `params_view`）。

| 分组 | 参数 | 默认 | 说明 |
|---|---|---|---|
| 容量与推荐 | `CAP_PEAK_VALLEY_RATIO` | 0.70 | 推荐功率 = 可削减峰谷差 × 本比例 |
| 容量与推荐 | `CAP_MIN_POWER_KW` / `CAP_MAX_POWER_KW` | 50 / 1000 | 推荐功率上下限（kW） |
| 容量与推荐 | `XFMR_POWER_FACTOR` | 0.90 | 充电功率上限 = 变压器容量 × 本系数 |
| 容量与推荐 | `DQ_HEALTH_ABORT_THRESHOLD` | 60 | 数据健康分低于此值中止计算 |
| 容量与推荐 | `CAP_DAYS_PER_YEAR` | 330 | 年运行天数 |
| 容量与推荐 | `BESS_DOD_DEFAULT` / `BESS_SOC_MIN` / `BESS_SOC_MAX` | 0.90 / 0.05 / 0.95 | 默认 DOD 与 SOC 区间 |
| 效率 | `BESS_EFF_CH` / `BESS_EFF_DIS` / `BESS_EFF_RT` | 0.95 / 0.95 / 0.93 | 单边充/放效率与往返效率 |
| 经济参数 | `ECON_SYSTEM_COST_PER_KWH` | 750 | 默认系统单价（元/kWh） |
| 经济参数 | `ECON_VAT_RATE` / `ECON_OM_RATE` / `ECON_INCOME_TAX_RATE` / `ECON_SALVAGE_RATE` | 0.065 / 0.025 / 0.25 / 0.05 | 增值税、年运维费率、所得税、残值率 |
| 经济参数 | `ECON_CALENDAR_LIFE_MAX` / `ECON_RATED_CYCLE_LIFE` | 15 / 6000 | 电池日历寿命上限 / 额定循环寿命 |
| 经济参数 | `ECON_REPLACEMENT_COST_RATIO` | 0.4 | 更换年扣减 = 系统投资 × 本比例 |
| 经济参数 | `CAP_PEAK_DURATION_H` | 5.0 | 114 号文容量电价：全年最长净负荷高峰持续小时数 |
| 经济参数 | `DR_DEFAULT_PRICE` | 2.0 | 需求响应默认单价（元/kWh） |
| 性能与缓存 | `MILP_TIMEOUT_S` | 60 | MILP 求解超时（秒） |
| 性能与缓存 | `MILP_CACHE_MAX` / `COMPUTE_CACHE_MAX` | 32 / 64 | MILP 结果缓存条数 / 统一计算缓存条数 |
| 数据与告警 | `TARIFF_DB_STALE_DAYS` / `TARIFF_DB_UPDATE_INTERVAL_DAYS` | 180 / 90 | 电价库过期硬门禁 / 软提醒阈值（天） |
| 统计拟合 | `CURVE_MIN_DAYS_CLUSTER` / `CURVE_MIN_DAYS_GMM` / `CURVE_MIN_DAYS_PERCENTILE` | 9 / 15 / 5 | 聚类 / GMM / 分位数包络的最少天数门槛 |
| 方案对比 | `PARETO_DISCOUNT_RATE` / `PARETO_LIFECYCLE_YEARS` / `PARETO_DEGRADATION` | 0.06 / 25 / 0.02 | 四目标对比的折现率 / 计算周期（年）/ 年衰减 |
| 预测与需量 | `FORECAST_HORIZON_HOURS` / `FORECAST_HISTORY_DAYS` / `FORECAST_FREQ_MINUTES` | 168 / 60 / 15 | 预测时长(h) / 历史天数 / 步长(分钟) |
| 预测与需量 | `DEMAND_WINDOW_MINUTES` | 15 | 需量滑窗时长（分钟） |
| Pro 端默认 | `PRO_DOD_PCT` / `PRO_SYS_EFF_PCT` | 95 / 93 | Pro 默认 DOD(%) / 系统效率（往返，%） |

> **效率口径共存**：`app_settings.eff_convention` = `rte`（默认：系统效率是往返 RTE，单边 = √系统效率）或 `oneway`（旧「单次因子」口径，单边 = 系统效率）。Pro Max「高级模式参数…」对话框可切换，Pro 的 `combined_factor` 与 ProMax `services.charge_efficiency/discharge_efficiency` 都按该口径换算。

### 一、读得进来：兼容多种现场电表格式

**编码五级回退**

```
utf-8-sig → gbk → gb18030 → gb2312 → latin1
```

现场导出的 CSV 编码五花八门：财务系统导 GBK，电表导 gb2312，老系统导 gb18030，还有人从网页复制粘进 Excel 存成 utf-8-sig。编码试错比报错好，所以一行不匹配就换下一个；最后一级的 `latin1` 几乎能解码任何字节，只能当兜底——解出来对不对，还要靠后面的列名匹配与预览核对。

**列名三级匹配**

强匹配（`有功功率` `需量` `load` `kw`）→ 弱匹配候补 → 全局相似度兜底。遇到没见过的列名，先用编辑距离算它跟已知列名的相似度，再让你确认。

**无功、电流、电压不会当负荷**

这是实际踩过的坑：一张电表导出表里同时有「正向有功功率」和「四象限无功功率」，两者列名都含“功率”，靠关键词很容易认错。所以在强匹配词表里把它们归为弱匹配，**优先级永远低于有功**。

**日期格式 100 倍加速**

常见格式先试一遍（`2026-10-01`、`2026/10/1`、`20261001`、Excel 序列号），都不中才退回通用的逐元素解析。实测两者差 100 倍——一張 3 万行的表，前者 0.2 秒，后者 20 秒。

**文件格式降级**

`.xlsx` 打不开试 `.xlsb`（二进制 Excel，用 `pyxlsb` 读），CSV 引擎失败就换通用引擎 + 自动分隔符探测。

### 二、少让人填：能自动的绝不让你点

**宽表和示数表不需要选时间列**

普通表格要你指定哪一列是时间，但宽表的列名本身就是时间点（`0:00` `0:15` `0:30`…），示数表则是第一列时间、第一行日期。程序认得出这两种结构，**直接把时间选择器置灰**，不用你选。

**映射规则会自己记住**

第一次给某类表指定了列对应关系，后续结构相同的文件自动套用，不再弹窗问。一批 30 个格式一致的文件，只需映射一次。

**列头直接点**

预览窗口里不用先选“要设成哪种列”再选列，而是**直接在表格列头上点**——点第一次设为日期，再点设为负荷，带颜色标识。比下拉框快一个量级。

**时间写法三兼容**

输入框提示是 `例: 08:30 / 8.5 / 8 30`。三种写法都认：`08:30`、`8.5`（小时小数）、`8 30`（空格分隔）。

**全屏核对模式**

图表区可以隐藏侧边栏，全屏显示。核数据的时候看的就是图，不需要一圈控件围着。

### 三、算得靠谱：模型失败也有后路

**IQR 为零时用 MAD**

异常值检测默认用四分位距（IQR）。但如果一天里 90% 的采样点数值完全相同，IQR 就是 0，上下界会收缩成一个点，把所有正常波动都判成异常。所以当 IQR=0 时自动改用 MAD（中位数绝对偏差）；MAD 也为 0（该列几乎恒定）时直接跳过异常判定，不硬判。

**没有 scipy 就降级**

层次聚类默认用 scipy 的 `linkage`。如果用户环境里没装 scipy，自动退回自写的贪心凝聚——聚出来的结果没那么优，**但不会直接报错不干活**。

**非省会城市用晴空指数**

光伏模拟需要当地辐照数据。库里只有 31 个省会城市，用户填了“苏州”“宁波”这种非省会城市时，不会直接报“无数据”，而是按城市纬度算晴空指数做估算。

**多模型竞赛**

负荷预测不是一个模型硬跑到底，而是 Holt-Winters / SARIMA / STL / 朴素法四个同时跑，按回测误差自动选最优，附带置信区间和一句行动建议。

**异常日自动标记**

基于 MAD 距离找出异常日（设备故障、停电、节假日），可以剔除或替换成中位日。不处理的话，一个停电日的零负荷会把整月的平均值拉低。

### 四、不静默：出错要看得见

**浮点异常不再被吞**

一行 `np.seterr(all='raise')`。默认行为是警告后继续算，结果就是一个 `inf` 或 `nan` 悄悄传下去，最后画出个空图。改成 raise 之后，示数表差分除零这类错误会当场抛出，带堆栈。

**配置文件原子替换**

写配置时先写临时文件，再 `os.replace` 原子替换。跨文件系统时 `os.replace` 可能失败，那就退回 `shutil.move`。正常流程下不会留下半个配置文件；跨文件系统回退 `shutil.move` 时无法保证原子性——这点在工控机上尤其要注意。

**可选依赖缺失时的降级**

`loguru` 缺失降级到标准 `logging`；`chinese_calendar` 缺失就跳过节假日识别；`scipy` 缺失降级算法；`pyxlsb` 缺失就只支持 xlsx。**一个库没装，不应该让整个程序起不来。**

**色盲友好配色**

默认色板用 Wong 2011（Nature Methods）那套：蓝 `#0072B2`、橙 `#E69F00`、灰——对红绿色弱也能区分。数据图不是设计图，可读性优先于好看。

---

## 视觉与动效

> 「我不想只做一个无聊的程序员。」

界面上确实做了不少花里胡哨的东西。这块代码占的比重不低，也是**最想听别人提意见**的地方。

### 界面实拍

新版截图来自 **Pro / Pro Max v1.0 Beta**：五张都是 Windows 175% 缩放下的真窗口实拍。注入 `wide_96.xlsx`（宽表 96 点）走完 映射 → 预览 → 生成。

#### 图版 07 · 工作台

<table>
<tr>
<td width="60%" valign="top"><img src="assets/screenshots/pro-main.png" alt="Pro v1.0 Beta 主工作台（完成态）"><br><sub><b>主工作台</b> —— 载入 wide_96.xlsx 的完成态：底部状态「生成完成」，处理日志 8 条 · 0 条错误</sub></td>
<td width="40%" valign="top"><img src="assets/screenshots/promax-professional.png" alt="Pro Max v1.0 Beta 专业分析"><br><sub><b>专业分析</b>（Pro Max）—— 月度充放电空间 · 储能容量规划</sub></td>
</tr>
</table>

#### 图版 08 · 接入与预览

<table>
<tr>
<td width="50%" valign="top"><img src="assets/screenshots/pro-mapping.png" alt="Pro v1.0 Beta 配置字段映射"><br><sub><b>配置字段映射</b> —— 宽表 96 个时间点、日期列自动识别</sub></td>
<td width="50%" valign="top"><img src="assets/screenshots/pro-preview.png" alt="Pro v1.0 Beta 负荷曲线预览"><br><sub><b>负荷曲线预览</b> —— 按表号 / 月份分组，预览后再生成</sub></td>
</tr>
</table>

#### 图版 09 · 交付

<table>
<tr>
<td colspan="2" align="center"><img src="assets/screenshots/pro-done.png" alt="Pro v1.0 Beta 生成完成" width="70%"><br><sub><b>生成完成</b> —— 图表 + 生成报告 + 明细表</sub></td>
</tr>
</table>

<details>
<summary><b>点开看：旧版界面实拍（Fusion / Ultra 时代，12 张）</b></summary>

下面这些图都是**真跑出来的**：脚本造一份连续 45 天的商业综合体模拟电表数据（45 天 × 96 点，工作日夜峰、周末降 28%、噪声 6%），注入程序，等渲染稳定后直接抓控件。不 P 图、不摆拍空界面。

整套流水线在 `tools/shot_lab.py`，改版后重跑一遍即可刷新全部截图。

#### 旧图版 · 数据接入

<table>
<tr>
<td width="50%" valign="top"><img src="assets/screenshots/ultra-main-imported.png" alt="Ultra 主界面"><br><sub><b>主工作台 · 导入后</b> —— 左侧文件列表、右侧日志与环形进度、底部快捷模式</sub></td>
<td width="50%" valign="top"><img src="assets/screenshots/ultra-data-preview.png" alt="数据预览"><br><sub><b>数据预览与列映射</b> —— 自动识别「表号 / 日期 / 时间 / 正向有功功率」等列，底部实时统计行数列数</sub></td>
</tr>
<tr>
<td colspan="2" align="center"><img src="assets/screenshots/ultra-pv-match.png" alt="光伏月份匹配" width="58%"><br><sub><b>光伏月份匹配</b> —— 负荷月份与光伏发电月份按表逐一对应</sub></td>
</tr>
</table>

#### 旧图版 · 负荷构造

<table>
<tr>
<td width="50%" valign="top"><img src="assets/screenshots/ultra-load-sim.png" alt="负荷模拟器"><br><sub><b>负荷曲线模拟器</b> —— 行业模板（电子制造 / 化工 / 数据中心等）、五项形态参数实时滑块、左侧调右图即时更新，附储能快速测算</sub></td>
<td width="50%" valign="top"><img src="assets/screenshots/ultra-park-sim.png" alt="园区负荷叠加"><br><sub><b>园区负荷叠加</b> —— 多个用能资产按行业与功率叠加成一条总负荷</sub></td>
</tr>
</table>

#### 旧图版 · 分析与出图

<table>
<tr>
<td width="38%" valign="top"><img src="assets/screenshots/ultra-sensitivity.png" alt="敏感性分析"><br><sub><b>敏感性分析</b> —— 电价、系统单价、效率、衰减率逐项拖动，右侧实时给出 IRR 与 NPV 变化</sub></td>
<td width="62%" valign="top"><img src="assets/screenshots/ultra-curve-dark.png" alt="负荷曲线-深色"><br><sub><b>负荷曲线 · 深色</b> —— 连续三日叠加、虚线为日均</sub></td>
</tr>
<tr>
<td colspan="2" align="center"><img src="assets/screenshots/ultra-curve-light.png" alt="负荷曲线-浅色"><br><sub><b>负荷曲线 · 浅色</b> —— 带均值线；同一组数据的双主题出图</sub></td>
</tr>
</table>

#### 旧图版 · Fusion

Fusion 是「稳定优先」那条线：原生控件、无装饰，把力气全用在读表与算账上。

<table>
<tr>
<td width="50%" valign="top"><img src="assets/screenshots/fusion-main-imported.png" alt="Fusion 主界面"><br><sub><b>主界面 · 导入后</b> —— 极简三区：文件列表 / 进度 / 日志，没有一层多余装饰</sub></td>
<td width="50%" valign="top"><img src="assets/screenshots/fusion-mapping.png" alt="Fusion 列映射"><br><sub><b>列映射</b> —— 自动识别数据格式（长表 / 正向有功示数表 / 宽表），四列映射一次填好，可保存为下次自动推荐</sub></td>
</tr>
<tr>
<td width="50%" valign="top"><img src="assets/screenshots/fusion-pro-mode.png" alt="Fusion 分析模式"><br><sub><b>专业分析模式选择</b> —— 需量管理/峰谷套利、纯光伏消纳、混合三种场景</sub></td>
<td width="50%" valign="top"><img src="assets/screenshots/fusion-period-manager.png" alt="Fusion 时段策略"><br><sub><b>充放时段策略管理</b> —— 按省份分组、按季节建策略组，用月份互斥避免重叠</sub></td>
</tr>
</table>

> 两处已知情况：Ultra 顶部大标题用了渐变画刷 + 扫光动效，静态帧抓下来是模糊的蓝带，真实运行时它是流动的；为了不因为截图去改产品外观，这一点没有处理。


</details>

### 动效设计原则

工作台的交互动效用于解释状态变化、提示操作结果并保持流程连续——**任何动画都不应阻塞用户输入**。旧版 13 个动效组件与分寸讨论见 [docs/旧版界面与动效设计.md](docs/旧版界面与动效设计.md)。

---

## 版本说明

现行版本是 **Pro / Pro Max v1.0 Beta**（`pro/` · `pro_max/`，见[该用哪个版本](#该用哪个版本)）。下面两张表是前代两条技术路线与历史快照。**判断版本看文件头部的 `ULTRA_VERSION`，不要看文件名**——历史上目录名当发布批次用过，`v1.4` 目录里装的是 v2.1。

### 前代版本（Fusion / Ultra）

| 文件 | 内部版本 | 行数 | 定位 | 状态 |
|---|---|---:|---|---|
| `apps/负荷曲线批量生成工具 Pro 融合版 (v2.3).py` | v2.3.40 | 9,533 | **生产推荐**，要结果稳就选它 | 稳定 |
| `apps/负荷曲线批量生成Ultra.py` | v3.2.10 | 36,476 | 功能最全（MILP / Pareto / 13 步诊断） | 稳定 |

> **为什么稳定版推荐的是行数少的那个？**
>
> Ultra 是功能最全的一条线：MILP 全局规划、四目标 Pareto、13 步诊断、13 个动效组件、三层叠加引擎回填。功能密度高，路径也多——GUI 点击路径至今没有自动化回归，交付前只做过靶向断言和抽样启动测试。
>
> Fusion 是另写一遍的轻量路线，只有 9,533 行，功能是 Ultra 的子集，但每条路径都跑了很久。二选一的时候：要「稳」选 Fusion，要「全」选 Ultra。
>
> Ultra 的问题不是设计错了，是还没打磨完。想一起打磨，非常欢迎——这正是这个仓库开源的意义。

### 历史快照

| 文件 | 版本 | 说明 |
|---|---|---|
| `legacy/备份程序.py` | v2.29+ | Ultra 历史快照，**保有三层叠加引擎原文**，主线丢了这功能时从它回填 |
| `legacy/参考程序.py` | v2.29 | 更早分支，含一批未实现的占位方法（见已知边界） |
| `legacy/` 下 12 个源文件 | v1.1 ~ v2.3 · Ultra v3.2.0/3.2.1/3.2.7/3.2.8 | 融合版 8 个版本的完整演进史，外加 4 份 Ultra 历史快照 |

<details>
<summary><b>点开看：各版本已知缺陷</b></summary>

| 版本 | 已知问题 |
|---|---|
| **v1.1 ~ v1.4** | 无储能测算能力；配置格式与后续不兼容；中文文件名在部分系统上乱码 |
| **v2.0 ~ v2.1** | 列映射只支持单文件，跨文件要重来；无 MILP |
| **v2.2** | 双引擎架构雏形，professional 引擎不稳定；配置迁移有丢失风险 |
| **v2.3（融合版）** | 流式处理，大批量吞吐只有 Ultra 三成；部分高级分析未实现 |
| **v2.29（参考程序）** | 含 10 个占位方法，内部用 `× 0.85`、`容量 × 750` 这类常数冒充测算结果，**不要用于正式方案** |
| **v3.2（Ultra）** | 单文件 3.5 万行技术债；GUI 点击路径无自动化回归；2 条已知未修问题见[缺陷修复报告](docs/缺陷修复报告.md) |

每个版本的演进脉络与缺陷细节 → [`legacy/README.md`](legacy/README.md) · [`docs/版本演进.md`](docs/版本演进.md)

</details>

---

## 写给同行的话

<details>
<summary><b>点开看：这个项目为什么存在</b></summary>

我不是程序员。我的本职是储能解决方案工程师。

这个程序是被逼出来的。日复一日的方案测算里，大量时间花在重复劳动上：拉 8760 行负荷数据、按省份拆分时段、用 Excel 拼公式、一遍遍核对需量。**一份方案里真正需要判断的部分可能不到三成，剩下七成是搬运和格式化。**

所以我把这些搬运写成了代码。

如果这个工具能帮到同类岗位的兄弟——哪怕只是把你从手工拉数据里解救出来一两个小时，让你有空去多学一点储能系统的真东西，把方案做得更透一点——那它就值了。

它也希望能帮到在开发同类系统的技术人员：`algorithms/` 下那全部模块，充放空间怎么算、三种调度怎么对照、MILP 怎么建模、IRR 不收敛怎么兜底，都是实际跑出来的，不是教科书推导。

但一个人的力量总是有限的。全栈开发加上深度测试，我确实快撑不住了，手上还有其他项目要做。所以选择了开源：

> **希望它帮到大家，也希望更多人来帮我把它改好。**
>
> 用下来哪里别扭、哪个数算得不对、哪个场景没覆盖到——提个 Issue 就行。行业里的真实场景，比任何算法设计都更能磨好一个工具。

</details>

<details>
<summary><b>点开看：这个项目是怎么写出来的（DeepSeek 与 Hana Agent）</b></summary>

**第一阶段：D 老师（DeepSeek 网页版免费对话），2026-05 ~ 2026-09**

最早就是我和 D 老师两个人，我提需求、他写代码，一段段贴过去、贴回来。`legacy/` 里 v1.1 到 v2.3 那八个融合版版本，基本就是这么聊出来的。

天花板很明确：**上下文窗口**。单文件涨到一万行之后，每次对话都要重新贴大段代码，聊到后面模型记不住前面的约定，改 A 处崩 B 处。

**第二阶段：[Hana Agent](https://openhanako.com) + DeepSeek API（2026-10 至今）**

Hana 是本地运行的 AI Agent 平台：能直接读写工作目录的文件、执行命令、跑测试、管理技能库，还有跨会话长期记忆。开发方式从「贴代码给它看」变成「它自己读文件、自己改、自己跑验证」。

这个仓库里能看到它干的具体活：算法模块的 AST 剥离与依赖闭包解析、31 条缺陷的逐条定位与修复、350 行死代码考古、无头渲染出的界面截图。

| 做 AI 辅助开发的痛点 | Hana 怎么解 |
|---|---|
| 网页对话记不住长上下文 | 本地文件系统 + 跨会话记忆，代码就在它眼睛底下 |
| 改完不知道对不对 | 能自己跑脚本验证，把实际输出贴回来 |
| 一个人维护不动大项目 | 能拆分任务、并行处理、写文档、做审计 |

**署名三个**：

> **需求、判断、业务知识** —— 我
> **v1.1 ~ v2.3 的代码实现** —— DeepSeek（网页版对话）
> **v3.0 之后的架构重构、缺陷审查、文档工程** —— Hana Agent + DeepSeek API

</details>

---

## 架构与设计

> **v1.0 Beta 的新工作台**：QML + Qt Quick 做界面，Python 做业务逻辑与测算；两条线分别从 `pro/` 与 `pro_max/` 启动。算法层 `algorithms/` 不变，仍可脱离界面单独跑。重构的设计取舍见 [`docs/adr/`](docs/adr/)。

下面两节讲的是前代 Fusion / Ultra 的架构，两条线不一样，分开说。

### Ultra：一个文件，四层

36,476 行、99 个类全在一个 `.py` 里，内部按四层组织——表现（主窗口、专业分析、对话框族、图表渲染）、编排（数据加载、列型识别、分组映射、计算调度）、领域（load / tariff / space / dispatch）、底座（配置、缓存、线程、日志）。

层与层之间只靠函数调用，不靠 import 边界。拷一个文件到装了 Python 的机器上就能跑：不用管包结构、不用管相对导入、不用管 `__init__.py`。

<img src="assets/readme/plate-03-architecture.png" alt="图版 03 — Ultra 四层结构：表现 / 编排 / 领域 / 底座">

<div align="center"><sub><code>图版 03</code>　四层：表现 / 编排 / 领域 / 底座。领域层不 import 任何 Qt 组件，<code>algorithms/</code> 那 12 个模块能脱离界面单跑就靠这一条</sub></div>

### Fusion：五个目录，依赖只向下

Fusion 是另写一遍的轻量路线，一开始就为了「读得动、改得动」。它没走单文件，按依赖方向拆开了：

| 目录 | 管什么 | 允许依赖 |
|---|---|---|
| `core/` | 数据摄入、纯数据模型、时段、充放空间、时间网格 | 标准库 + numpy/pandas |
| `services/` | 配置读写与迁移、数据源、容量测算、导出 | `core/` |
| `plotting/` | 曲线绘制、中文字体探测、文件名生成 | `core/` + matplotlib |
| `api/` | 把 core 与 services 暴露成 HTTP（Web 版） | `core/` `services/` `plotting/` |
| `apps/` | 两个主程序入口 | 以上全部 |

规则只有一条：**依赖只能向下，领域层不 import 任何 Qt 组件**。`algorithms/` 那 12 个模块能脱离界面单独跑，靠的就是这条。

代价也直接：Fusion 不能只拷一个 `.py`——`core/` `services/` `plotting/` 得整套带上。要单文件就下 Ultra 的包。

<details>
<summary><b>点开看：Ultra 为什么坚持单文件</b></summary>

**一半是强迫症。** 天秤座，看不得散落一地的文件。一个 `.py` 就是一个完整的东西，这个念头很难抗拒。

**另一半是实用。** 拷一个文件到任何装了 Python 的机器上就能跑。给同行发过去时，一个附件解决，不是一段「先建目录再 pip install」的说明。

**代价也说清楚**：36.5k 行堆在一个文件里，没有模块边界，IDE 跳转慢，两个人同时改会冲突。这是真实的技术债，不是美德。

所以 `algorithms/` 目录是这个理念的第一次让步——把能抽的都抽出去，剩下的 GUI 和业务编排继续维持单文件。Fusion 则直接把这条路走到底，拆成了五个目录。两条线由此分岔：一条求「一个文件拿得走」，一条求「一份代码看得懂」。

</details>

<details>
<summary><b>点开看：三个关键设计选择与理由</b></summary>

- **三套调度引擎并存**：不是冗余。贪心用于秒级预览，逐日仿真用于看 SOC 轨迹，LP 用于求最优。三者结果要能互相对照，这是验算手段。
- **MILP 作为可选替代**：快速排序法给出候选，MILP 在候选空间里求全局最优。没有 OR-Tools 时自动降级，不阻塞主流程。
- **领域层不依赖 GUI**：这是 `algorithms/` 能抽出来的前提。充放空间、调度、财务计算全部接受纯数据（DataFrame / dict / list），不碰任何 Qt 对象。

</details>

---

## 技术栈与环境

| 层 | 用什么 | 版本要求 |
|---|---|---|
| 语言 | Python | 3.10+（开发用 3.12 / 3.14） |
| GUI | PySide6（Qt 6） | 6.5+ |
| 数值 | numpy / pandas / scipy | — |
| 绘图 | matplotlib | 3.7+ |
| Excel | openpyxl | — |
| 优化求解 | OR-Tools | 可选，缺了自动降级到快速排序法 |
| 打包 | PyInstaller | 只在需要重新出 exe 时用 |

**不装 Python 也能用**：Releases 里的包自带完整运行时（Python + 全部依赖），解压即用——Fusion 压缩包 143 MB，Ultra 282 MB。

**只想跑算法部分**：算法层已上 PyPI：`pip install loomgrid-algos`（或源码：`pip install git+https://github.com/172629438/loomgrid.git`）；或者直接跑源码，numpy / pandas / scipy 三个就够，不用装 Qt。`examples/quickstart.py` 和 `examples/algorithms_demo.py` 都只需要这三个。

### 项目规模

<div align="center">

| 四份主程序 | 算法模块 | 历史快照 | 已修缺陷 | 验证脚本 |
|:---:|:---:|:---:|:---:|:---:|
| **110,017** 行 | **12** 个 | **12** 个 | **31** 条 | **121** 个 |
| Ultra 36,476 / Backup 32,215<br>Reference 31,793 / Fusion 9,533 | 4,146 行<br>均不依赖 GUI | v1.1 ~ v2.3.1<br>仅做考古 | 致命 5 / 高危 9<br>中危 11 / 低危 6 | 106 个进 CI<br>（3 脚本 65 断言） |

</div>

---

## 已知边界

- **`legacy/参考程序.py` 里有一批未实现的占位方法**。例如月度结算里的 `有储能电费 = 无储能电费 × 0.85`、快速测算里的 `投资 = 容量 × 750`。这些常数是当年为了先跑通界面拍的，不是测算结果。Ultra 里未采纳这些方法。
 - **测试**：pytest 全套（`python -m pytest tests -q`，总数随用例增删变化，以实跑输出为准）；另有 121 个 `verify_*.py` 单脚本验证（CI unit job 用 `tools/run_all_tests.py --core` 跑 106 个，algorithms job 另跑 3 个纯算法脚本共 65 项断言、含 12 项手算对拍），见 [`tests/`](tests/) 与[缺陷修复报告](docs/缺陷修复报告.md)。
- **测算依赖输入质量**。工具不校验外部数据真实性，列映射选错会一路错到底。
- **GUI 交互流程**：有 `tools/e2e_pro.py` / `tools/e2e_promax.py`（离屏端到端）与 `tools/ui_dialog_audit.py` / `tools/ui_button_sweep.py`（按钮巡检）；真实桌面上的点击路径仍以人工为准。
- **（前代）Ultra v3.2.10 功能最全，但路径也多**。MILP、Pareto、13 步诊断、13 个动效组件都在里面，稳定性不如 Fusion v2.3.40。正式交付优先用 Fusion（或 v1.0 Beta 的 Pro Max）。
- **`legacy/` 里的历史版本仅供考古**，配置格式与现役版本不兼容，不建议使用。

---

## 怎么保证算得对

工具类软件最怕的不是功能少，是**算错了还看起来像对的**。这个项目用四层办法防这件事。

<img src="assets/readme/plate-04-trust.png" alt="图版 04 — 怎么保证算得对：四道闸门">

<div align="center"><sub><code>图版 04</code>　四道闸门 —— 手算对拍 · 回归巡检 · 如实写未知 · 导出自查</sub></div>

### 一、能手算的，必须对得上

[`tests/verify_algorithms_math.py`](tests/verify_algorithms_math.py) 用**可以手算的样例**逐个对拍，共 12 项：

| 项目 | 手算期望 | 工具实得 |
|---|---:|---:|
| NPV：20 万 × 10 年 @ 8% | 1,342,016.28 | 1,342,016.28 |
| 扣 100 万投资后的 NPV | 342,016.28 | 342,016.28 |
| 静态回收期：100 万 / 20 万 | 5.00 年 | 5.00 年 |
| IRR（无衰减） | 15.0984% | 15.0984% |
| 充电空间（平坦 500 kW / 变压器 800 kVA） | 3000 kWh | 3000 kWh |
| 放电空间（峰段 5 h） | 2325 kWh | 2325 kWh |
| 负荷超变压器时的充电空间 | 0 | 0 |
| 24 小时价格序列逐点核对 | 谷/平/峰分段 | 逐点一致 |
| 跨午夜 22:00→6:00 拆分 | 8 小时 | 8 小时 |
| 两条空间计算路径一致性 | 相同 | 相同 |
| 无价差时 LP 收益 | 0 | 0 |
| 有价差时 LP 收益 | ≤ 384.75 | 370.89 |

跑法：

```bash
python tests/verify_algorithms_math.py
```

这张表本身也抓过虫。写它的时候我把期望值算错了三次（忘了 IRR 默认带 2% 衰减、Series 用日期做索引、初始 SOC 里那 250 kWh 是免费能量），每次都是我的测试错、程序对。**所以它不只验程序，也在验写测试的人。**

### 二、改过的地方，必须有回归

`tests/` 下现有 121 个验证脚本，覆盖历次修复的 31 条缺陷。CI 的 unit job 用 `tools/run_all_tests.py --core` 跑其中 106 个（离屏，ubuntu）；另有 3 个不依赖 PySide6 的纯算法脚本在 algorithms job 跑 64 项断言。剩下 15 个要真窗口/GUI 或起 HTTP 服务，`--core` 跳过、按需本地跑。每改一处测算相关代码就跑相关的几个，改坏了当场红。

### 三、算不出来的，如实写出来

[`docs/缺陷修复报告.md`](docs/缺陷修复报告.md) 里单列了一节「未验证的部分」：GUI 点击路径、模态对话框、非 Windows 平台。**没验的就是没验，不假装验过。**

### 四、不放心就自己看一眼：导出验证表

程序里有一个按钮叫 **「📤 导出中间宽表 (检查数据透视)」**，在「输出设置」标签页。

点它，会把当前分组**清洗后**的数据导成一张 Excel，并自动打开：

```
中间宽表_表号_年月.xlsx

        00:00   00:15   00:30   ...   23:45
10-01   512.3   508.1   505.7   ...   480.2
10-02   498.6   495.2   492.8   ...   476.5
...
```

**这张表就是程序内部真正在用的那份数据**——行是日期，列是时刻，每格一个采样点的负荷值（kW）。不管原件是长表、宽表还是累计示数表，程序把它洗成什么样，这张表就是什么样。

拿到它之后，可以做三件事验程序：

**一、画一条折线图看形状对不对**

选中整片数据 → 插入 → 折线图。曲线应与企业实际生产班次一致（多数工商业是白天高、夜里低）。如果出现：

- 锯齿状跳变 → 某几个采样点解析错了
- 突然归零 → 空值被当成 0 填进去了
- 平得像一条直线 → 某一列被重复读了

**二、挑一天跟原始表对一遍**

随便找一天，把原件里那 96 个点跟这张表同一行逐个对。数字应该一模一样——**如果差了一个固定倍数（比如都是 100 倍），说明互感器倍率没设置对**。这是实际项目里最常碰到的错。

**三、看有没有丢点**

一张完整的表：15 分钟粒度应该是 96 列，行数等于当月实际天数。少列说明某些时间点被跳过，少行说明某些日期没读到。行数列数不对，后面的充放空间和容量推荐全建在沙子上。

**为什么要专门做这个功能**

数据清洗是整个流程里**最容易出错、又最不容易发现**的一步。长表转宽表、示数表差分转功率、跨午夜拆分、缺采样点补齐——这些处理做错了，程序不会报错，只会安静地画出一条错误的曲线，然后基于它算出一个错误的容量。

**你看着这张表画出来的折线图，是最直观的核验手段之一。** 其他验证手段（单元测试、手算对拍）验的是算法本身，验不了「你这份数据到底读对没有」。

---

## 文档

| 文档 | 内容 |
|---|---|
| [**docs/METHODOLOGY.md**](docs/METHODOLOGY.md) | 口径说明书：每个公式、假设与边界（空间/容量/三引擎/月度需量/衰减/财务） |
| [docs/METHODOLOGY_EN.md](docs/METHODOLOGY_EN.md) | 英文摘要版 Methodology（核心公式与边界） |
| [**docs/ACCURACY.md**](docs/ACCURACY.md) | 公开精度页：18 个手算锚点与误差表（`tests/verify_accuracy.py` 可复算） |
| [ROADMAP.md](ROADMAP.md) | 路线图：可信层 → 数据护城河 → 模型深度 → 交付层 → 社区 |
| [`docs/深度理解报告.md`](docs/深度理解报告.md) | [历史·2026-10] 七层架构、端到端调用链、31 条风险清单（**行号已过期**，现行口径见 METHODOLOGY） |
| [`algorithms/README.md`](algorithms/README.md) | 12 个算法模块的原理、公式、参数含义与踩过的坑 |
| [`docs/版本演进.md`](docs/版本演进.md) | 四版本差异、特性迁移史、三次特性丢失与回填记录 |
| [`docs/缺陷修复报告.md`](docs/缺陷修复报告.md) | 31 条缺陷的定位、修法与验证证据（CI 65 项断言 + 121 个脚本） |
| [`tools/readme_paper/`](tools/readme_paper/README.md) | README 图版（纸本画册）的 HTML 源与重建脚本：`render_readme.py` / `render_demo.py` |
| [**loomgrid-tariffs**](https://github.com/172629438/loomgrid-tariffs) | 33 个电网价区分时电价、需量电费、分季节时段表，带政策文号出处（独立仓库，可单独引用） |

---

## 接下来

不是承诺，是方向。想参与的话这里有三个层次的入口。

### 已经在做

- **电价政策库持续校准** —— 33 个电网价区（分季节时段，带政策文号）是从公开政策整理的，政策一调就得跟。这块永远需要人
- **算法交叉验证** —— 用独立工具跑同一组数据，比对结果差异
- **边界场景覆盖** —— 脏数据、乱列名、跨年、多资产、光伏倒送

### 打算做

- **GUI 路径的自动化回归** —— 现有 `tools/e2e_pro.py` / `tools/e2e_promax.py`（离屏端到端）与按钮巡检，真实桌面点击仍偏人工。想用 pytest-qt 把主流程串起来，但模态对话框是硬骨头
- **Fusion 的分层收口** —— `core/` `services/` `plotting/` `api/` 四层已拆完，现在剩下的是 GUI 与业务编排还在 `apps/` 那两个入口文件里。下一步要不要把 GUI 也切出去，看它还能不能保持「一个文件拿得走」的好处
- **Ultra 的渐进拆分** —— `algorithms/` 已经拆出去了；数据加载层与配置层在 Fusion 那边已成了 `core/ingest.py` 与 `services/config.py`，Ultra 这边还没动。要不要把 Ultra 也往这个方向推，取决于单文件的价值还剩多少
- **行业参数库改成数据文件** —— 25 个行业的负荷特征现在写在代码里，挪成 YAML 之后，懂行业的人不用会 Python 也能贡献

### 想清楚但没动手

- **多语言界面** —— 目前只有中文。如果要，得先把所有硬编码字符串抽出来
- **把 Web 版当主线推** —— `api/` 下那套 FastAPI + 前端静态托管已经能跑（6 个路由 + WebSocket，验收是纯 curl 跑通全流程），但没对外推。桌面单文件的价值在「拷过去就能跑」，B/S 要丢掉这个优势。除非有多人协作的真实需求，否则先放着

---

## 常见问题

**v1.0 Beta 可以用于正式项目吗？**

可以拿来做测算，但它仍是 Beta：正式交付前请用同一份数据复核关键结果，或者拿旧版 Fusion / Ultra 对一遍。已有项目建议保留原版与配置，不要直接覆盖。

**Pro 和 Pro Max 的测算结果应该一致吗？**

两条线同源算法。同一份数据、同一组参数下，Pro（前身 Fusion）与 Pro Max（前身 Ultra）的分组摘要、数据签名、充放电空间、容量反推、综合系数、导出图与报告由 `tools/parity_pro.py` / `tools/parity_pro_max.py` 逐锚点对拍（A01–A12 × 4 场景，当前 48/48）。三个调度引擎（贪心 / 逐日仿真 / LP）的差异与口径见 `algorithms/README.md` 与 `examples/algorithms_demo.py`，不在上述 parity 脚本内；要是你复算出了对不上的数，请提 Issue 附上数据。

**Fusion / Ultra 的配置和项目文件能直接迁移吗？**

不保证直接兼容。先备份，再用同一份数据在新版里复核关键结果；映射配置一般能重新自动识别一次。

**两个版本能同时装吗？**

可以。两个包是独立目录（`LoomGrid-Pro\` 与 `LoomGrid-ProMax\`），互不干扰。

**为什么两个安装包都约 250 MB？**

两套都带同一套 Python + Qt/QML 运行时，差在 Python 代码层，不改变体积量级。

**遇到测算差异，应该提交什么？**

脱敏的原始文件、所用的映射配置、版本号、电价设置，以及对比的两个结果数字。能给的话附上导出验证表。

**为什么 Ultra 坚持单文件？**

一半强迫症（天秤座），一半实用——拷一个 `.py` 到装了 Python 的机器就能跑。代价写在[架构与设计](#架构与设计)里，不掩饰：36.5k 行没有模块边界，IDE 跳转慢。

Fusion 走了另一条：拆成 `core` / `services` / `plotting` / `api` 四层加 `apps` 入口，依赖只向下。代价是不能只拷一个文件，好处是改一处知道会影响哪一层。

**为什么 exe 有 143 MB？**

Python 运行时 + numpy + pandas + scipy + matplotlib + Qt 五件套，压成 zip 就是 143 MB（Ultra 因为多带 MILP 与 Pareto 求解链，282 MB）。这是 Python 打包程序的固有成本，不是塞了多余东西。

**为什么 SOC 下限定在 5%，不是 0% 或 10%？**

历史上三个值在打架：全局配置写 0%、贪心算法写 5%、日仿真和雨流计数写 10%。统一时选了 5%——LFP 电芯放空到 0% 会加速衰减，工商业储能产品普遍留 5% 保护带。这个选择直接影响推荐容量：同一日需求下，比按 0% 口径算出来的**安装容量约多 5.6%**。

**支持 Mac / Linux 吗？**

源代码可以跑——PySide6 本身就是跨平台的。但没有打包，也没在非 Windows 环境实测过。想用的话自己 `pip install` 后运行，遇到问题提 Issue。

**exe 被杀毒软件报了，怎么办？**

打包的 Python 程序没有代码签名，国内杀软偶尔误报（尤其是对 `python3xx.dll` 的启发式规则）。请先确认安装包来自本项目官方 Release，并核对 Release 说明里的 SHA-256；若仍有告警，请暂停运行并提 Issue，附上版本号与检测结果。源码就在仓库里，可以自己核对。

**启动要好几秒，正常吗？**

正常。首次启动要把 Python 运行时和依赖加载进内存，3–8 秒。如果超过 30 秒还没反应，大概率是杀软在扫 `_internal\` 里的几千个文件。

（上文说的「启动 0.18s / 66 MB」是源码直跑、热态、开发机的实测；打包版首次启动要解包运行时，两者测试条件不同，不能直接比。）

**界面中文显示成方框，或者导出的 CSV 乱码？**

两种不同的原因：界面方框是系统缺中文字体（装「微软雅黑」即可）；CSV 乱码是 Excel 默认用 GBK 打开 UTF-8 文件，导入时手动选 UTF-8。

**双击 exe 提示找不到模块？**

`_internal\` 目录必须和 exe 在同一层。只把 exe 复制到别处是跑不起来的。

**程序会把我的数据传出去吗？**

不会。核心测算完全离线：负荷数据、电价配置、测算结果全部留在本机。唯一的外链是 JRC PVGIS（欧盟光伏数据库）的公开接口——只有你主动点「获取光伏数据」时才会调用。

**为什么 Fusion 版功能比 Ultra 少？**

因为它是**另写一遍**，不是裁剪。9,533 行对 36,476 行，流式处理、内存占用低、启动快，代价是吞吐只有 Ultra 三成、部分高级分析没实现。想读主流程代码的话，它比 Ultra 好读得多。

**为什么有些历史版本反而是「坏」的？**

因为它们是真实的历史，不是整理过的示例。`Reference-v2.29` 里有 10 个用常数冒充测算结果的占位方法——当年为了先跑通界面这么写的，后来没删干净。留着是为了让人看到这个项目真实的成长过程，包括走过的弯路。

---

## 参与贡献

欢迎提 Issue、提 PR、提需求。具体见 [`CONTRIBUTING.md`](CONTRIBUTING.md)。

我最想要的三类帮助：

1. **电价政策的准确性** —— 33 个电网价区（分季节时段，带政策文号）是从公开政策整理的，但政策会调整。发现某省时段过时了，告诉我。
2. **算法的交叉验证** —— 如果你有独立的测算工具，跑同一组数据对一下结果，差异就是线索。
3. **真实场景的边界情况** —— 数据脏、列名乱、跨年、多资产、光伏倒送，这些真实世界的坑比算法本身更需要覆盖。

---

## 致谢

[DeepSeek](https://www.deepseek.com/)（代码实现） · [Hana Agent](https://openhanako.com)（开发环境） · [OR-Tools](https://developers.google.com/optimization)（MILP 求解器） · [JRC PVGIS](https://re.jrc.ec.europa.eu/)（光伏数据参考） · 所有提 Issue 和 PR 的同行

---

## 许可

[MIT License — with Anthropic Exclusion](LICENSE)。**源码公开、免费使用**：基于 MIT 修改，带特定主体排除条款——对所有个人和团体开发者开放，唯独 Anthropic 及其关联方、员工与代理除外；完整授权范围以 [LICENSE](LICENSE) 为准。用得上就拿去用，改了欢迎回来说一声。

---

<div align="center"><sub>· 卷末 ·　[回到卷首 ↑](#loomgrid)　·</sub></div>
