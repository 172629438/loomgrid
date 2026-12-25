**兼容原则：**旧入口新增 kwarg 未传时走原逻辑，显式传入 `Conventions` 时才启用对应口径；默认与旧行为冲突的地方不偷偷切换。下文标「新增」的是建议建立的精确函数名，非声称仓库已有。未提供的合法枚举不擅自补造。

### K2｜采样语义
- **接线**：`core.timegrid.normalize_samples`（新增），`sample_semantics`、`timestamp_position`；ingest 后调用。
- **兼容**：默认区间平均、起点标记，旧数据不平移、不插值。
- **作用**：统一转换为左闭右开区间；终点标记回移一个采样周期，瞬时值按指定规则积分。
- **测试**：15min 终点标记的 00:15、100kW，归入 00:00–00:15，电量25kWh。

### K3｜空间定义
- **接线**：`core.spaces.compute_spaces`（新增），`space_mode`；`algorithms.spaces` 共用此分派。
- **兼容**：`geometric` 原样调用现有充放电空间算法。
- **作用**：在空间计算入口分派，非几何模式不得冒充几何结果。
- **测试**：`geometric` 与旧函数逐元素相等；其他模式须核对枚举定义及可用算法后才能实接。

### K4｜需量口径
- **接线**：`demand.calc_sliding_window`，`demand_policy`、`demand_window_minutes`，后者映射至 `DemandConfig.window_minutes`。
- **兼容**：保留原 rolling 和 `window_type`；未传窗口时尊重已有配置。
- **作用**：rolling 前校验采样分辨率；`strict` 禁止粗粒度数据伪造细粒度需量。
- **测试**：60min 采样计算15min需量，显式 `strict` 报错，旧调用结果不变。

### K5｜24:00 归属
- **接线**：`core.timegrid.resolve_24h_month`（新增），`midnight_24_belongs_to`；ingest、time_fit 共用。
- **兼容**：`auto` 保留各入口原判断，不激活原来无人读取的布尔量。
- **作用**：解析24:00时保留原始日期，独立确定结算月份，不篡改物理时间轴。
- **测试**：1月31日24:00，两种显式归属分别计入1月、2月，时间戳相同。

### K6｜循环次数
- **接线**：`algorithms.battery.compute_cycles`（新增），`cycle_metric`、`efc_capacity_basis`。
- **兼容**：默认 EFC、额定容量；旧统计公式不同则保留旧入口。
- **作用**：统计层选择循环算法及容量分母，禁止重复计入 K7 效率。
- **测试**：额定100kWh，电池侧完整充放各80kWh，额定基准 EFC=0.8。

### K8｜容量口径
- **接线**：`services.capacity.resolve_capacity_kw`（新增），`capacity_basis`、`capacity_kw`、`transformer_kva`、`power_factor`。
- **兼容**：默认有功容量；`capacity_kw=None` 回退原容量来源，不解释为零。
- **作用**：统一换算有功上限，供空间和调度共同消费。
- **测试**：变压器1000kVA、功率因数0.9，解析结果900kW。

### K9｜反送电
- **接线**：`optimal_dispatch_lp`，`allow_export`、`export_limit_kw`、`export_price`。
- **兼容**：若旧 LP 允许反送，显式默认 `False` **会改变行为**，故未传用哨兵保留旧路径。
- **作用**：禁止时 `grid_out==0`；允许时约束反送上限，反送收入独立于 K1 节电收益。
- **测试**：构造有利可图的反送场景，禁止时反送为零，允许且限10kW时不超过10kW。

### K10｜负电价
- **接线**：`optimal_dispatch_lp` 及 `settlement_extra.apply_price_policy`（新增），`negative_price_policy`。
- **兼容**：`allow` 保留原始负价；旧入口维持原处理。
- **作用**：目标函数和结算前统一处理价格；**不直接删除** `max(0,峰谷差)`，负价与负价差不是同一口径。
- **测试**：购电价−0.2元/kWh、固定购电10kWh，`allow` 下购电成本为−2元。