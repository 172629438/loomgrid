## 逐条

### K1. 需量收益基准

- 两种口径是否都真实存在：

  都存在，但衡量的不是同一个经济指标。

  - **套利收益 − 全额需量费**：适用于调度优化目标、运营成本分析、不同储能调度方案之间的横向比较。它反映的是扣除剩余需量费后的净值，但不代表储能创造的收益。
  - **无储能账单 − 储能后账单**：适用于储能投资测算、项目收益分析、IRR、回收期计算以及向业主展示节省了多少钱。这才是通常意义上的储能增量收益。

  例如，无储能需量费为 10 万元，储能后为 8 万元，套利收益为 3 万元：

  | 口径 | 计算 | 结果 |
  |---|---|---:|
  | 当前口径 | 3 − 8 | −5 万元 |
  | 增量口径 | 3 + 10 − 8 | 5 万元 |

  储能实际上创造了 5 万元收益，不能因为企业原本就要承担的需量费而显示项目亏损。

- 建议：**共存，但增量口径作为正式收益口径。**

- 共存设计（参数名 / 默认值 / UI 标注 / 旧结果兼容）：

  ```python
  revenue_basis: Literal["incremental", "absolute"] = "incremental"
  ```

  建议 `optimal_dispatch_lp` 同时返回以下字段，而不是根据参数只计算其中一个：

  ```python
  {
      "energy_savings": ...,
      "baseline_demand_charge": ...,
      "actual_demand_charge": ...,
      "demand_savings": ...,
      "incremental_revenue": ...,
      "absolute_revenue": ...,
      "revenue": ...,
  }
  ```

  计算关系：

  ```python
  energy_savings = baseline_energy_bill - actual_energy_bill

  demand_savings = (
      baseline_demand_charge - actual_demand_charge
  )

  incremental_revenue = energy_savings + demand_savings

  absolute_revenue = energy_savings - actual_demand_charge
  ```

  `revenue_basis` 只决定 `revenue` 别名指向哪个字段。

  - UI 主指标：**储能增量收益**
  - UI 次指标：**扣除全额需量费后净值**
  - 财务模型：统一使用 `incremental_revenue`，不要依赖可切换的 `revenue` 别名。
  - 旧项目及旧版 API：保留 `absolute`。

  无储能与储能后账单必须使用相同的计费周期、需量窗口、历史最大需量、最低计费需量等规则。

  如果无储能基准是常数，LP 目标函数不必因此重写，通常只需要调整结果核算层。

- 对历史数字的影响：

  - `demand_rate = 0`：无影响。
  - `demand_rate > 0`：新收益相较旧收益增加一个无储能基准需量费。
  - 在其他约束和目标不变的情况下，最优调度曲线不变。
  - IRR、NPV、投资回收期等下游财务指标可能发生重大变化。

---

### K2. 积分语义

- 两种口径是否都真实存在：

  都真实存在，而且这是由**数据采集方式**决定的，不应该由用户凭喜好选择。

  - **区间平均功率**：电力交易结算数据、电表分时电量换算的功率、部分电网导出的 96 点负荷数据、EMS 周期平均数据。
  - **瞬时采样功率**：SCADA 实时采样、设备遥测、传感器监测、部分仿真生成的功率曲线。

  两者积分方式不同：

  | 时间 | 功率 |
  |---|---:|
  | 00:00 | 100 kW |
  | 01:00 | 300 kW |

  计算 `[00:00, 01:00)`：

  - 区间平均、起点标记：100 kWh。
  - 瞬时采样、线性插值：200 kWh。

  两个结果都可能正确，取决于原始数据的定义。

- 建议：**共存，作为数据集级属性，而不是算法级临时开关。**

- 共存设计（参数名 / 默认值 / UI 标注 / 旧结果兼容）：

  ```python
  sample_semantics: Literal[
      "interval_average",
      "instantaneous",
  ] = "interval_average"

  timestamp_position: Literal[
      "start",
      "end",
  ] = "start"
  ```

  `timestamp_position` 仅适用于区间平均数据。

  建议将 `spaces.segment_weights` 改成统一的时间权重入口，内部区分两种实现：

  ```python
  if sample_semantics == "interval_average":
      return interval_overlap_weights(...)
  else:
      return linear_interpolation_weights(...)
  ```

  区间平均的权重为：

  ```python
  weight_i = max(
      0,
      min(interval_end_i, segment_end)
      - max(interval_start_i, segment_start)
  )
  ```

  时间差统一转换成小时。

  瞬时采样使用分段线性插值及梯形积分，但要注意：

  - 查询区间落在两个采样点之间时，应在边界插值。
  - 不得无条件补齐最后一个采样点后的未知区间。
  - 计算 `min`、`max`、容量线截断后的面积时，要处理曲线穿越容量线的交点，不能仅对截断后的采样点做梯形积分。

  UI 在数据导入时提供：

  > 数据中的功率值代表什么？  
  > ○ 区间平均功率（适用于电表周期平均数据）  
  > ○ 瞬时采样功率（适用于实时监测数据）

  选择平均功率后，再显示：

  > 时间标签：区间起点 / 区间终点

  新项目默认区间平均、起点标记；有可靠来源元数据时自动识别，来源不明确时要求用户确认。不能仅凭一天有 96 个点就判定积分语义。

  旧项目保留原梯形实现，例如通过 `calculation_version="v1"` 复现，不追溯性地将旧数据全部认定为瞬时采样。

- 对历史数字的影响：

  **影响面非常大。**

  涉及充放电空间、分时电量、峰谷电量、负荷率、日月年电量以及所有依赖时间积分的收益计算。

  即使全天总电量接近，分时段电量也可能明显不同。不能直接替换算法后覆盖历史结果。

---

### K3. 容量口径

- 两种口径是否都真实存在：

  都真实存在，但分别属于两个分析层次。

  - **交流侧几何空间**：用于负荷分析、项目初筛、储能选型前的理论空间判断。不需要用户已经确定电池型号或容量。
  - **可执行充放电量**：用于项目设计、调度模拟、收益预测及实际运行计划，需要考虑设备参数和跨时段能量平衡。

  例如，某日理论充电空间为 1,000 kWh、放电空间为 900 kWh，但储能设备只有 200 kWh，且限制每日一次循环，那么实际可执行电量显然不可能直接等于几何空间。

- 建议：**共存，作为两个独立指标体系，而不是互斥算法。**

- 共存设计（参数名 / 默认值 / UI 标注 / 旧结果兼容）：

  ```python
  space_mode: Literal[
      "geometric",
      "feasible",
      "both",
  ] = "geometric"
  ```

  建议字段明确区分：

  ```python
  {
      "geometric_charge_space_ac_kwh": ...,
      "geometric_discharge_space_ac_kwh": ...,

      "feasible_charge_energy_ac_kwh": ...,
      "feasible_discharge_energy_ac_kwh": ...,
  }
  ```

  几何空间计算：

  ```python
  charge_space_kw = min(
      max(0, cap_kw - load_kw),
      charge_power_limit_kw,
  )

  discharge_space_kw = min(
      max(0, load_kw),
      discharge_power_limit_kw,
  )
  ```

  上述放电公式对应禁止反送场景；允许反送时按 K9 的并网约束调整。

  **几何空间不乘效率、不扣 DOD、不引入 SOC。**

  可执行方案则通过统一的调度模型计算：

  ```python
  soc_energy_next = (
      soc_energy
      + charge_kw * eta_charge * dt
      - discharge_kw / eta_discharge * dt
  )
  ```

  同时考虑：

  - 电池额定容量；
  - SOC 上下限及初末 SOC；
  - 充放电功率；
  - 充放电效率；
  - 循环次数或吞吐量限制；
  - 并网和反送电约束；
  - 跨时段能量平衡。

  DOD 如果已经通过 SOC 窗口体现，不得再额外乘一次。

  另外，必须区分：

  - **方案充放电量**：某个调度目标下实际求出的电量。
  - **最大可执行充放电量**：以最大化相应电量为目标求得的上限。

  经济最优方案未必追求最大放电量，不能把两者混称为“最大可执行容量”。

  UI 建议：

  | 页面 | 默认主展示 |
  |---|---|
  | 负荷分析 | 理论充放电空间（交流侧） |
  | 储能选型 | 理论空间 + 方案可执行电量 |
  | 收益测算 | 方案实际充放电量（模拟值） |
  | 调度模拟 | 方案实际充放电量（模拟值） |

  未输入设备参数时，可执行电量显示 `—`，不能用几何空间代替。

  旧数据保留原数值，统一标注为几何空间；如果旧实现涉及效率折算，则按原算法单独标注，不能直接改名为纯几何空间。

- 对历史数字的影响：

  - 仅调整名称和增加字段：历史数字不变。
  - 新增可执行方案：产生一套新数字，通常小于对应条件下的理论空间。
  - 如果原财务模型直接使用理论空间推算收益，则需要重新评估，原收益可能偏高。

---

### K4. 时间粒度与 15 分钟最大需量

- 两种口径是否都真实存在：

  都存在使用需求，但精度等级不同。

  - **按计费规则计算的 15 分钟最大需量**：用于正式电费核算、合同需量分析、需量收益测算。
  - **粗粒度数据估算的 15 分钟需量**：用于项目前期筛选、只有小时负荷数据时的可行性研究。

  但是，24 点或 48 点的区间平均数据无法唯一还原真实的 15 分钟最大需量。

  例如，某小时平均功率为 100 kW，实际四个 15 分钟平均功率可能是：

  ```text
  100, 100, 100, 100  → 最大需量 100 kW
    0,   0,   0, 400  → 最大需量 400 kW
  ```

  两组数据的小时平均值完全相同。

- 建议：**共存，但严格区分可核算值与估计值；禁止静默降级。**

- 共存设计（参数名 / 默认值 / UI 标注 / 旧结果兼容）：

  ```python
  demand_window_minutes: int = 15

  demand_policy: Literal[
      "strict",
      "estimate",
  ] = "strict"

  demand_window_mode: Literal[
      "fixed",
      "rolling",
  ] = "fixed"
  ```

  `fixed` 表示固定结算区间，`rolling` 表示滑动窗口。真实项目应以当地计费规则为准；滑动窗口还需要明确实际滑动步长。

  建议返回：

  ```python
  {
      "max_demand_kw": ...,
      "demand_quality": "exact" | "estimated" | "unavailable",
      "source_interval_minutes": ...,
      "demand_window_minutes": 15,
      "estimation_method": ...,
  }
  ```

  判断规则：

  | 数据条件 | 严格模式 | 估算模式 |
  |---|---|---|
  | 可靠的计费需量记录 | 可直接采用 | 可直接采用 |
  | 5 分钟区间平均，边界对齐、数据完整 | 可聚合 | 可聚合 |
  | 15 分钟区间平均，与计费窗口一致 | 可核算 | 可核算 |
  | 15 分钟数据，但要求每分钟滑动 | 不可核算 | 可估算 |
  | 30 分钟区间平均 | 不可核算 | 可估算 |
  | 60 分钟区间平均 | 不可核算 | 可估算 |
  | 瞬时采样曲线 | 通常不可直接核算 | 可插值估算 |

  估算模式可默认采用：

  ```python
  demand_estimation_method = "piecewise_constant"
  ```

  即将粗粒度平均功率假定为区间内恒定功率，不引入未经证实的尖峰。

  **不能因为数据从 60 分钟变为 15 分钟，就将功率乘以 4。**

  UI：

  > 15 分钟最大需量（估计值）  
  > 原始数据粒度：60 分钟  
  > 估算假设：每小时内功率恒定，可能低估实际尖峰。

  严格模式下，数据不满足条件时：

  - 需量字段返回 `None` 或明确的不可核算状态；
  - 不阻止普通电量、负荷空间等其他分析；
  - 如果优化要求计算需量费，则明确拒绝该项计算，不得将未知需量费当作零。

  旧项目保留原算法，并标注“历史估算口径”；不能自动升级为精确值。

- 对历史数字的影响：

  - 24 点、48 点数据影响最大。
  - 部分 96 点数据如果时间语义或计费窗口不匹配，也会受影响。
  - 严格模式下，部分历史数字将由具体数值变为“不可核算”。
  - 需量收益、削峰幅度、建议储能功率及 LP 调度结果都可能变化。

---

### K5. 24:00 归属

- 两种口径是否都真实存在：

  都存在，但必须区分**物理时间、区间归属和报表标签归属**。

  - **归当日**：电表日报、月度结算报表、使用区间终点标记的负荷数据。例如 1 月 31 日 24:00 表示 `[23:45, 24:00)` 的平均功率，对应电量应归 1 月。
  - **归次日**：标准时间戳、数据库时间索引、实时采样和按自然日划分的事件记录。1 月 31 日 24:00 与 2 月 1 日 00:00 是同一个物理时刻。

  两种口径并不意味着存在两个不同的物理时刻。

- 建议：**共存，把 `_set_24h_belong` 接成真开关，但限制作用范围。**

- 共存设计（参数名 / 默认值 / UI 标注 / 旧结果兼容）：

  ```python
  midnight_24_belongs_to: Literal[
      "auto",
      "current_day",
      "next_day",
  ] = "auto"
  ```

  自动规则：

  | 数据语义 | 默认报表归属 |
  |---|---|
  | 区间平均，终点标记 | 当日 |
  | 区间平均，起点标记 | 次日 |
  | 瞬时采样 | 次日 |
  | 明确规定归属的供应商报表 | 遵循来源规则 |

  数据层建议同时保存：

  ```python
  {
      "raw_timestamp": "2026-01-31 24:00",
      "timestamp": "2026-02-01 00:00",
      "source_is_24h": True,
      "reporting_date": ...,
      "interval_start": ...,
      "interval_end": ...,
  }
  ```

  核心规则：

  1. 内部物理时间统一规范化为次日 `00:00`。
  2. `_set_24h_belong` 控制原始 `24:00` 标签的报表归属。
  3. 电量积分、计费时段和月度电量按实际时间区间交集计算。
  4. 不能对所有 `00:00` 记录统一减一天。
  5. 不能通过减一秒、减一毫秒来伪造物理时间。
  6. 同时出现 `24:00` 和次日 `00:00` 时，根据数据语义检查是否重复，不能直接累加。

  UI：

  > 24:00 标签归属  
  > ○ 自动（根据数据时间语义判断）  
  > ○ 归前一自然日，即标签所写日期  
  > ○ 归下一自然日

  对于已明确区间起止时间的数据，手动切换只能影响按标签分组的报表，不能改变物理区间对应的结算电量。

  旧项目保留历史分组行为；如果原始 `24:00` 信息在导入时已丢失，不得猜测哪些 `00:00` 原本是 `24:00`。

- 对历史数字的影响：

  - 主要影响跨日、跨月、跨年报表。
  - 可能影响日最大负荷、月最大需量、峰谷分时统计。
  - 数据覆盖完整且没有重复或遗漏时，整个分析周期总电量原则上不应因纯标签调整而变化。
  - 如果历史代码存在边界重复或遗漏，则修复后总量也可能变化。

---

### K6. EFC 定义

- 两种口径是否都真实存在：

  都真实存在，但**不能都叫 EFC**。

  - `n_full + 0.5 * n_half`：雨流计数中的循环事件数，适用于分析循环频率、循环深度分布和疲劳损伤。
  - `能量吞吐量 / (2 × 参考容量)`：等效全循环次数，适用于储能利用率、能量吞吐寿命、部分设备质保条件及资产运营分析。

  例如一块 100 kWh 电池，完成 10 次深度为 10% 的完整循环：

  | 指标 | 结果 |
  |---|---:|
  | 雨流循环事件数 | 10 次 |
  | 等效全循环 EFC | 1 次 |

  如果把前者直接叫 EFC，就会将浅循环的利用程度严重放大。

- 建议：**共存，但 EFC 的名称只保留给幅度加权或吞吐量口径。**

- 共存设计（参数名 / 默认值 / UI 标注 / 旧结果兼容）：

  ```python
  cycle_metric: Literal[
      "efc",
      "rainflow_count",
  ] = "efc"

  efc_capacity_basis: Literal[
      "rated",
      "usable",
  ] = "rated"
  ```

  `rainflow_count` 同时返回：

  ```python
  {
      "n_full": ...,
      "n_half": ...,
      "rainflow_cycle_count": ...,
      "efc": ...,
      "efc_capacity_basis": "rated",
      "cycle_depth_distribution": ...,
  }
  ```

  雨流循环事件数：

  ```python
  rainflow_cycle_count = n_full + 0.5 * n_half
  ```

  EFC 推荐使用电池侧双向能量吞吐量：

  ```python
  efc = (
      battery_charge_energy_kwh
      + battery_discharge_energy_kwh
  ) / (2 * reference_capacity_kwh)
  ```

  如果只有雨流分解结果，则可以使用：

  ```python
  efc = sum(
      cycle.count * cycle.depth_fraction
      for cycle in cycles
  )
  ```

  其中 `depth_fraction` 必须相对于相同的参考容量定义，`count` 为 `1` 或 `0.5`。

  不应直接将交流侧充放电量之和除以电池额定容量，否则充放电损耗会混入循环深度。

  **关于寿命估算：**

  | 寿命指标 | 建议使用 |
  |---|---|
  | 日历寿命 | 时间、温度、SOC 等日历老化模型 |
  | 简化循环寿命 | EFC，与厂商寿命口径保持一致 |
  | 精细循环寿命 | 雨流深度分布 + DOD 寿命曲线 |
  | 质保吞吐量 | 厂商合同具体定义 |
  | 综合寿命 | 日历老化与循环老化组合模型 |

  日历寿命本身不能用 EFC 或雨流循环次数直接计算。

  UI 同时展示：

  - 等效全循环次数 EFC（额定容量基准）
  - 雨流循环事件数（含半循环）
  - 平均循环深度（DOD）

  旧版 `efc` 字段保留在 v1 接口；新版将原值迁移为 `rainflow_cycle_count`。没有 SOC 序列、循环幅度或能量吞吐数据时，不能仅靠旧的循环事件数还原真实 EFC。

- 对历史数字的影响：

  - 满深度循环场景：两者基本一致。
  - 浅循环场景：新 EFC 可能显著下降。
  - 循环寿命、年等效循环次数、电池更换周期、全生命周期收益等均可能变化。
  - 历史报告不能只改字段名而不注明定义变化。

---

### K7. 效率定义

- 两种口径是否都真实存在：

  都真实存在。

  - **单向充放电效率**：适用于储能物理建模、SOC 更新、非对称充放电设备、调度优化。
  - **往返效率 RTE**：适用于设备规格书、项目投标、经济性初算、设备横向比较。

  当前几套默认参数实际代表的效率如下：

  | 当前实现 | 单向效率假设 | 对应往返效率 |
  |---|---:|---:|
  | `optimal_dispatch_lp` | 0.95 / 0.95 | 90.25% |
  | `spaces` | 0.93 / 0.93（若双向均采用） | 86.49% |
  | `simulate_daily_dispatch` | 往返 0.90 | 90.00% |
  | `greedy_dispatch_annual` | `sqrt(eta_roundtrip)` | 取决于输入 |

  这里不仅存在表达口径不同，还存在实际默认参数不一致。

- 建议：**输入口径共存，内部计算口径统一为单向效率 ηc、ηd。**

- 共存设计（参数名 / 默认值 / UI 标注 / 旧结果兼容）：

  ```python
  efficiency_mode: Literal[
      "one_way",
      "roundtrip",
  ] = "roundtrip"

  eta_roundtrip: float = 0.90

  eta_charge: float | None = None
  eta_discharge: float | None = None
  ```

  新项目默认往返效率 90%，作为统一的初始假设，不代表所有设备的实际效率。

  建议增加统一入口：

  ```python
  def resolve_efficiency(
      efficiency_mode,
      eta_roundtrip=None,
      eta_charge=None,
      eta_discharge=None,
  ):
      if efficiency_mode == "roundtrip":
          eta = eta_roundtrip ** 0.5
          return eta, eta

      return eta_charge, eta_discharge
  ```

  实际实现还应校验参数完整性、互斥性及 `0 < η ≤ 1`。

  转换关系：

  ```python
  eta_roundtrip = eta_charge * eta_discharge

  eta_charge = sqrt(eta_roundtrip)
  eta_discharge = sqrt(eta_roundtrip)
  ```

  后两式仅在假设充放电效率对称时成立。如果用户有真实单向效率，应优先使用真实值。

  内部所有算法统一：

  ```python
  battery_energy_in = ac_charge_energy * eta_charge

  battery_energy_out = ac_discharge_energy / eta_discharge
  ```

  已完成上述折算后：

  - SOC 更新不得再乘往返效率。
  - 交流侧充放电结算不得再次乘效率。
  - 收益核算不得再统一打一个 90% 折扣。
  - 几何空间不得提前扣减效率。

  同时要保证效率的测量边界一致，例如交流侧到电池侧，不能将电芯效率、PCS 效率和整站往返效率混用。

  UI：

  > 效率输入方式  
  > ○ 往返效率：90%  
  > ○ 分别输入充电效率、放电效率

  输入往返效率时，提示：

  > 按充放电对称假设换算，单向效率约为 94.87%。

  旧项目保留每个算法过去实际使用的默认效率和折算位置，通过 v1 适配器复现。不要直接将所有历史项目批量替换为 90%。

- 对历史数字的影响：

  - 原 LP 的 90.25% 调整到 90%，影响通常较小。
  - 原 0.93 单向口径若充放电均折算，统一后往返效率从 86.49% 变为 90%，影响相对明显。
  - 原本重复折减的模块修复后，收益可能明显上升。
  - 充电量、放电量、SOC、套利阈值、循环量和收益都会受影响。

---

### K8. 容量线 / 变压器容量

- 两种口径是否都真实存在：

  都真实存在，但属于不同物理量。

  - **kVA 视在容量**：变压器铭牌容量、部分供电合同容量、设备额定容量。
  - **kW 有功功率上限**：合同有功限额、EMS 控制限值、并网有功限制、负荷分析中的容量控制线。

  例如：

  ```text
  变压器容量：1000 kVA
  功率因数：0.90
  等效有功上限：900 kW
  当前有功负荷：850 kW
  ```

  直接相减得到 150 kW；按固定功率因数折算则只有 50 kW。

- 建议：**共存，输入层区分单位，内部根据物理约束统一处理。**

- 共存设计（参数名 / 默认值 / UI 标注 / 旧结果兼容）：

  ```python
  capacity_basis: Literal[
      "active_kw",
      "apparent_kva",
  ] = "active_kw"

  capacity_kw: float | None = None
  transformer_kva: float | None = None
  power_factor: float | None = None
  ```

  基础版本：

  ```python
  if capacity_basis == "active_kw":
      effective_cap_kw = capacity_kw

  elif capacity_basis == "apparent_kva":
      effective_cap_kw = transformer_kva * power_factor
  ```

  然后再计算：

  ```python
  headroom_kw = max(0, effective_cap_kw - load_kw)
  ```

  但必须明确，`kVA × 功率因数` 是**固定功率因数假设下的有功折算**，不是所有工况下真实的变压器剩余容量。

  如果有逐时无功功率数据，并假定储能不改变无功功率，更准确的约束为：

  ```python
  active_limit_kw = sqrt(
      max(0, transformer_kva**2 - reactive_power_kvar**2)
  )
  ```

  当无功功率本身已超过视在容量时，应另外报告越限，不能仅返回零空间。

  后续可扩展：

  ```python
  capacity_conversion: Literal[
      "fixed_pf",
      "reactive_profile",
  ] = "fixed_pf"
  ```

  UI 不建议默认放两个含义不明的容量输入框，而是：

  > 容量限制类型  
  > ○ 有功功率上限（kW）  
  > ○ 变压器视在容量（kVA）

  选择 kVA 后显示：

  > 变压器容量：____ kVA  
  > 功率因数：____  
  > 折算有功上限：____ kW（固定功率因数假设）

  功率因数建议要求明确输入或确认，不要静默假设为 1.0。

  如果项目同时存在变压器限制和合同有功限制，则应支持两个约束同时存在，最终取更严格的限制，而不是要求用户二选一。

  历史 `cap` 默认解释为 kW，维持现有计算行为。历史项目如果实际填的是 kVA，应提示用户确认并主动迁移，不能自动推断。

- 对历史数字的影响：

  - 原本填写有功上限的用户：无影响。
  - 原本将 kVA 直接当 kW 填写的用户：修正后充电空间通常减少。
  - 对接近容量上限的项目影响尤其大，可能改变储能选型、可执行功率及收益。
  - 对变压器安全约束也有直接影响。

---

### K9. 是否允许反送电

- 两种口径是否都真实存在：

  都真实存在。

  - **禁止反送、自发自用**：工商业用户侧储能、防逆流项目、无上网许可的储能项目。
  - **允许上网**：具备并网许可的储能、部分光储项目、市场化售电项目及允许反向功率的园区。

  需要注意，“自用优先”和“禁止反送”不是完全相同的约束。允许上网的项目也可以采取自用优先策略。

- 建议：**共存，默认禁止反送。**

- 共存设计（参数名 / 默认值 / UI 标注 / 旧结果兼容）：

  ```python
  allow_export: bool = False

  export_limit_kw: float | None = None

  export_price: float | pd.Series | None = None
  ```

  统一定义：

  ```python
  grid_power = (
      net_load_kw
      + charge_kw
      - discharge_kw
  )
  ```

  其中 `net_load_kw` 为储能接入前的净负荷，已考虑现场光伏等发电。

  禁止反送：

  ```python
  grid_power >= 0
  ```

  允许反送：

  ```python
  grid_power >= -export_limit_kw
  ```

  如果允许反送但没有明确限额，应由项目并网条件决定是否允许不限额，不能静默认为无限制。

  支持上网后，结算必须拆开：

  ```python
  import_kw = max(grid_power, 0)
  export_kw = max(-grid_power, 0)

  energy_bill = (
      import_kw * buy_price
      - export_kw * sell_price
  ) * dt
  ```

  LP 优化中应使用相应决策变量及约束实现，尤其需要避免虚假的同时购售电和同时充放电。

  **允许上网不等于按购电价卖电。**

  如果没有提供上网电价，不能默认按零售购电价计算收益。对于没有签订上网交易合同的项目，应要求确认是否按零收益反送，或者禁止执行上网收益计算。

  另外，光伏项目需要后续区分两种约束：

  ```python
  export_scope: Literal[
      "site",
      "battery",
  ] = "site"
  ```

  - `site`：整个并网点禁止反送。
  - `battery`：允许原有光伏上网，但不允许储能增加反送。

  第二种场景需要明确能源流向或基准反送量，不能简单使用 `grid_power >= 0`。

  如果原始净负荷已经为负，站点禁止反送还需要考虑弃光、充电吸收等可行性；无法满足时应报告不可行。

  UI：

  > 并网模式  
  > ○ 禁止反送电（默认）  
  > ○ 允许反送电

  开启后显示上网功率限制、上网电价、并网约束范围。

  旧项目根据各算法原有实际约束复现。不能仅因为过去没有 `allow_export` 参数，就默认所有历史算法都禁止或都允许反送。

- 对历史数字的影响：

  - 原实现已经严格禁止反送的项目：新默认值基本不影响。
  - 原实现存在隐式反送的项目：禁止后放电量及套利收益可能下降。
  - 对低负荷、大储能、光储一体项目影响较大。
  - 允许反送后的收益取决于真实上网电价、并网限额和交易规则，不保证一定增加。

---

### K10. 负电价

- 两种口径是否都真实存在：

  都有真实场景，但要区分市场价格和用户最终结算价格。

  - **允许负电价结算**：电力现货市场、部分动态电价合同、具备市场化结算条件的储能项目。
  - **禁止负电价或设置零价下限**：部分零售合同、不允许负价传导的结算规则，以及不希望依赖负价收益的保守投资测算。

  负电价不是天然的异常数据。

  但“市场出现负电价”也不代表该用户必然按照负价购电。例如，市场电能量价格为负，叠加输配电费及其他费用后，实际购电价格仍可能为正。

- 建议：**共存，明确三种处理策略；算法内部统一支持有符号价格。**

- 共存设计（参数名 / 默认值 / UI 标注 / 旧结果兼容）：

  ```python
  negative_price_policy: Literal[
      "allow",
      "floor_zero",
      "reject",
  ] = "allow"
  ```

  | 参数值 | 处理方式 | 场景 |
  |---|---|---|
  | `allow` | 按有符号电价结算 | 市场化交易、真实动态电价 |
  | `floor_zero` | 负电价按零计算 | 合同零价下限、保守情景 |
  | `reject` | 发现负电价则拒绝计算 | 固定电价项目、数据质量校验 |

  统一价格预处理：

  ```python
  def normalize_price(price, policy):
      if policy == "allow":
          return price

      if policy == "floor_zero":
          return price.clip(lower=0)

      if policy == "reject":
          if (price < 0).any():
              raise ValueError("当前结算规则不允许负电价")
          return price
  ```

  单一价格政策应同时用于优化、模拟、基准账单和收益核算，避免 LP 按负价优化，报表却按零价结算。

  有独立购售电价格时，建议支持分别配置：

  ```python
  import_negative_price_policy = "allow"
  export_negative_price_policy = "allow"
  ```

  需要明确区分三个层次：

  ```python
  # 单价下限
  price = max(0, price)

  # 单时段费用下限
  interval_bill = max(0, energy * price)

  # 整个账期账单下限
  monthly_bill = max(0, sum(interval_bills))
  ```

  这三者不是同一个口径，不能混用。只有合同明确规定账期总费用不得为负时，才应另外引入：

  ```python
  billing_floor: float | None = None
  ```

  **开启负电价后，必须同步审查 LP 的物理约束。**

  负电价可能使模型从无意义的耗电行为中获利，例如：

  - 同一时段同时充电和放电；
  - 利用效率损耗制造额外用电量；
  - 同时购电和售电；
  - 在缺少合理终端 SOC 条件时过度充电。

  如果现有纯 LP 依赖正常正电价来保证不会同时充放电，则不能仅删除 `max(0, ...)` 就上线负电价。需要采用可证明有效的约束、必要时使用 MILP，或者明确限制求解器支持的场景。

  UI：

  > 负电价处理  
  > ○ 按实际有符号电价结算  
  > ○ 负电价按 0 元/kWh 处理  
  > ○ 检测到负电价时停止计算

  新项目默认 `allow`，前提是输入被确认为实际结算价格且求解器支持该场景；首次检测到负值时提示用户确认合同规则。未确认的项目不应静默计算负价收益。

  旧项目保留原截断发生的位置，通过 v1 兼容层复现；不能将所有历史截断统一解释成 `floor_zero`。

- 对历史数字的影响：

  - 无负电价数据：原则上无影响。
  - 有负电价数据：购电费、上网收益、最优充放电时段、循环次数可能明显变化。
  - 原本存在负价截断的收益模型可能低估负价充电收益。
  - 如果同时修复虚假充放电行为，部分原优化结果反而可能下降。

---

## 汇总表

| 口径 | 决定 | 新参数名 | 默认值 | 影响面 |
|---|---|---|---|---|
| K1 需量收益基准 | 共存，增量收益为正式指标 | `revenue_basis` | `"incremental"` | 高：需量收益、IRR、NPV、回收期 |
| K2 积分语义 | 共存，数据集级配置 | `sample_semantics`、`timestamp_position` | `"interval_average"`、`"start"` | 极高：所有时间积分、空间、电量、收益 |
| K3 容量口径 | 共存，独立指标体系 | `space_mode` | `"geometric"` | 中高：产品展示、选型、收益预测 |
| K4 时间粒度 | 共存，严格区分核算与估算 | `demand_policy`、`demand_window_minutes`、`demand_window_mode` | `"strict"`、`15`、`"fixed"` | 高：需量、削峰、功率选型 |
| K5 24:00 归属 | 共存，物理时间统一 | `midnight_24_belongs_to` | `"auto"` | 中：跨日、月、年统计 |
| K6 EFC 定义 | 共存，EFC 名称唯一化 | `cycle_metric`、`efc_capacity_basis` | `"efc"`、`"rated"` | 高：循环寿命、质保、生命周期收益 |
| K7 效率定义 | 输入共存，内部统一单向效率 | `efficiency_mode`、`eta_roundtrip`、`eta_charge`、`eta_discharge` | `"roundtrip"`、`0.90` | 高：SOC、电量、效率损耗、收益 |
| K8 容量线单位 | 共存，明确物理单位 | `capacity_basis`、`capacity_kw`、`transformer_kva`、`power_factor` | `"active_kw"` | 高：容量空间、储能选型、越限风险 |
| K9 反送电 | 共存，默认禁止反送 | `allow_export`、`export_limit_kw`、`export_price` | `False` | 高：调度可行性、放电量、上网收益 |
| K10 负电价 | 共存，统一有符号价格处理 | `negative_price_policy` | `"allow"`，需满足结算及求解条件 | 高：电费、套利、调度物理可行性 |

**总体结论：10 条全部建议共存，但不是给用户增加 10 个随意切换的算法开关。**

其中：

| 共存类型 | 对应条目 | 设计原则 |
|---|---|---|
| 同时输出多个指标 | K1、K3、K6 | 两种指标都有独立价值，应尽可能同时计算 |
| 根据数据真实语义选择 | K2、K5、K8 | 应由数据来源和物理定义决定，不是用户偏好 |
| 精度等级共存 | K4 | 可以估算，但必须披露估算性质 |
| 输入方式共存、内部统一 | K7 | 多种输入表达，只有一套物理计算 |
| 真实业务规则共存 | K9、K10 | 根据并网合同、电价合同和实际交易条件决定 |

---

## 建议的实现顺序（哪些先做、哪些先只加「口径标注」）

### 第一阶段：先建立版本兼容机制，并修正误导性名称

**优先级：P0。先做这一阶段，不改变历史计算结果。**

建议全局增加：

```python
calculation_version: Literal["v1", "v2"] = "v2"
```

| 场景 | 处理方式 |
|---|---|
| 历史保存项目 | 自动识别为 v1 |
| 历史 API 调用 | 旧接口保留 v1 行为 |
| 新建项目 | 默认 v2 |
| 用户主动升级旧项目 | 使用 v2 重新计算，保留原结果 |
| 历史报告 | 不自动覆盖 |
| 新旧结果对比 | 展示差异及对应口径变化 |

重点是：**v1 要复现过去真实执行的算法，而不是根据今天的理解重新解释过去的算法。**

第一批只做标注或增加兼容字段：

| 条目 | 立即处理 |
|---|---|
| K1 | 原 `revenue` 标为“扣除全额需量费后净值” |
| K3 | 原空间指标去掉“实际可放电量”等误导性描述 |
| K4 | 粗粒度需量标为“估计值” |
| K6 | 原循环数标为“雨流循环事件数” |
| K7 | 显示每个算法实际采用的单向及往返效率 |
| K8 | 原容量输入框明确标注“当前按 kW 计算” |
| K9 | 披露当前算法是否实际限制反送 |
| K10 | 披露当前负电价截断规则 |

这些改动的投入相对较低，但能立即降低用户误读结果的风险。

---

### 第二阶段：统一时间轴与数据语义

**优先级：P0。顺序为 K2 → K5 → K4。**

建议建立统一时间处理模块，而不是让 `spaces`、LP、日报、月报各自处理时间。

示意结构：

```text
core/
    time_axis.py
        normalize_timestamps()
        resolve_interval_bounds()
        interval_overlap_weights()
        linear_interpolation_weights()
        resolve_reporting_date()

    demand.py
        validate_demand_resolution()
        calculate_max_demand()
        estimate_max_demand()
```

这一阶段解决：

1. 数据点代表的物理含义。
2. 起点和终点标签。
3. 24:00 的规范化与报表归属。
4. 时间交集与梯形积分。
5. 15 分钟需量的可计算性与精度等级。

这是整个系统的计算基础。如果时间轴没有统一，后面的效率、SOC、空间、收益即使公式正确，也可能仍然算错。

---

### 第三阶段：统一设备物理参数与约束

**优先级：P0。顺序为 K7 → K8 → K9 → K3。**

建议建立统一储能设备及并网约束对象：

```python
@dataclass
class StorageConfig:
    capacity_kwh: float
    charge_power_kw: float
    discharge_power_kw: float

    eta_charge: float
    eta_discharge: float

    soc_min: float
    soc_max: float
    soc_initial: float
```

```python
@dataclass
class GridConfig:
    capacity_kw: float | None = None
    transformer_kva: float | None = None
    power_factor: float | None = None

    allow_export: bool = False
    export_limit_kw: float | None = None
```

让以下模块共享同一套物理定义：

```text
optimal_dispatch_lp
simulate_daily_dispatch
greedy_dispatch_annual
spaces
```

`spaces` 中的纯几何分析只读取它需要的功率、容量线及并网参数，不强行引入电池效率和 SOC。

这一阶段结束后，才建议正式增加 K3 的可执行电量指标，否则各算法可能又生成一套彼此不一致的“可执行结果”。

---

### 第四阶段：统一电费结算、负电价及收益归因

**优先级：P0/P1。顺序为 K10 → K1。**

建立统一账单核算模块：

```text
core/
    billing.py
        normalize_price()
        calculate_energy_bill()
        calculate_demand_charge()
        calculate_baseline_bill()
        calculate_actual_bill()
        calculate_incremental_revenue()
```

核心原则：

```python
baseline_bill = calculate_bill(
    baseline_grid_power,
    tariff_config,
)

actual_bill = calculate_bill(
    dispatched_grid_power,
    tariff_config,
)

incremental_revenue = baseline_bill - actual_bill
```

两份账单使用同一个 `tariff_config`，相同电价处理、需量规则、时间窗口和账期。

同时完成：

- 购电和售电价格拆分；
- 负价结算策略；
- 负价场景下 LP 物理约束审查；
- 能量收益和需量收益拆分；
- 增量收益与全额扣费净值双输出。

K1 的增量字段本身可以提前实现，但正式接入财务模型，建议等时间与结算规则统一之后再做。

---

### 第五阶段：循环寿命及生命周期财务模型

**优先级：P1。处理 K6。**

建议依次完成：

1. 原雨流循环数更名。
2. 输出雨流循环深度分布。
3. 增加额定容量基准 EFC。
4. 增加可用容量基准 EFC。
5. 将日历老化和循环老化分开。
6. 更新寿命、更换周期及现金流模型。

K6 的字段纠正应该在第一阶段就做，但生命周期数字重算应放在真实 SOC、效率及调度结果统一之后。

---

### 第六阶段：建立口径回归测试

建议至少建立以下 10 个固定测试样例，作为以后算法修改的验收基线：

| 编号 | 测试场景 | 预期结果 |
|---|---|---|
| T1 | 基准需量费 10 万、实际需量费 8 万、套利 3 万 | 增量收益 5 万，全额扣费净值 −5 万 |
| T2 | 00:00=100、01:00=300，积分 `[00:00,01:00)` | 区间平均起点口径 100 kWh，瞬时线性口径 200 kWh |
| T3 | 理论空间大于电池可用容量，限制一次循环 | 可执行电量受 SOC、效率和循环约束 |
| T4 | 60 分钟平均数据计算 15 分钟需量 | 严格模式不可核算，估算模式明确标注 |
| T5 | 1 月 31 日 24:00，15 分钟终点标记 | 对应区间电量归 1 月，物理时间规范化为 2 月 1 日 00:00 |
| T6 | 10 次 10% 深度完整循环 | 雨流循环事件数 10，EFC 1 |
| T7 | 交流侧充电 100 kWh，单向效率均为 0.95，完成能量闭环 | 交流侧放电 90.25 kWh |
| T8 | 1000 kVA、固定功率因数 0.9、负荷 850 kW | 折算有功上限 900 kW，剩余空间 50 kW |
| T9 | 负荷 50 kW，储能拟放电 100 kW，无其他电源 | 禁止反送时最多放电 50 kW；允许时按并网限额执行 |
| T10 | 购电 100 kWh，结算电价 −0.2 元/kWh | `allow` 为 −20 元，`floor_zero` 为 0 元，`reject` 拒绝计算 |

此外，每一项测试都应增加一个 **v1 历史结果复现测试**，保证