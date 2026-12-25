原则：**默认路径保持旧逻辑，新口径显式启用，helper 只在一个层级调用。** 以下未确认的函数名按调用位置定位，不虚构入口。

### K2｜采样语义
- **改哪**：`services/timeline.py` 时间轴构建入口，原始时间、数值解析后，重采样前。
- **怎么改**：透传 `sample_semantics`、`timestamp_position`、`step_minutes` 给 `normalize_samples`；默认组合若与旧逻辑不等价，保留旧路径，避免重复重采样。
- **怎么测**：默认输出逐点回归；同一负荷用起点、终点时间戳表示，归一后时间轴及总电量一致。

### K3｜空间模式
- **改哪**：`core/spaces.py` 空间计算公共入口；`algorithms/spaces.py` 上层调用处透传。
- **怎么改**：加 `space_mode='geometric'`，计算前调用 `resolve_space_mode`，几何算法不动。
- **怎么测**：默认结果完全一致；`executable` 明确抛 `NotImplementedError`，不得静默降级。

### K5｜24:00 归月
- **改哪**：`core/ingest.py` 的 `mask_24` 分支；`pro_max/analysis/time_fit.py` 原归月常量判断处。
- **怎么改**：加 `midnight_24_belongs_to='auto'`，保留原始日期供 `resolve_24h_month` 判断；仅改变归属月，不改变物理时间戳。确认 auto 与旧常量一致。
- **怎么测**：覆盖月末、年末、闰日 24:00；检查归属月、分月电量及默认回归。

### K6｜循环次数
- **改哪**：`algorithms/battery.py` 两个 `rainflow_count*` 的返回字典组装处，或其上层能量统计入口。
- **怎么改**：**不建议直接替换雨流 EFC**。若只有 SOC/循环深度，缺少真实充放电量，应在上层调用 `compute_cycles`；保留原 `efc` 字段语义，新指标单列。
- **怎么测**：旧雨流结果不变；固定充放电量，分别验证额定、可用容量分母及不同指标。

### K8｜容量基准
- **改哪**：`pro_max` 生成 `billing_dict`、调用 `per_group_billing` 前的容量参数组装处。
- **怎么改**：增加 `capacity_basis`、`transformer_kva`、`power_factor`，调用 `resolve_capacity_kw`；默认沿用原 kW，计费函数内部仍只接收 kW。
- **怎么测**：原容量账单不变；1000 kVA × 0.9 与直接传 900 kW 的账单一致，防止重复折算。

### K10｜负电价策略
- **改哪**：`pro_max/analysis/settlement.py` 结算入口，电价序列确定后、首次金额计算前。
- **怎么改**：加 `price_policy='allow'`，调用 `settlement_extra.apply_price_policy`；所有结算分项共用处理后的价格，不修改原始输入。
- **怎么测**：正、零、负混合电价，默认账单完全一致；其他策略按 helper 契约验证金额或异常。