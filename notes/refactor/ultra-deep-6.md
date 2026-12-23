30688-30825 | ScenarioComparisonDialog | 2~3 组储能配置并行调用 econ_calc_fn，按 IRR 高亮最优；全局单价/需量/年限共享；未勾选场景结果为 None
30828-30918 | SensitivitySliderPanel | 5 个滑块（峰谷价/单价/效率/衰减）值=slider×step，150ms QTimer 防抖后 emit；效率/衰减额外除 100 归一化
30922-31036 | _compute_data_health_score | 完整度40+分辨率20+异常率25(IQR三倍)+稳定性15 打 0~100 分对 A~F；用 行数/天数 推 points_per_day_est 避免列数越界
31039-31087 | _recommend_display_params | p95×1.1 取整得 y_max；≥7天建议周末高亮；日均 cv>0.3 推 kmedoids、>0.15 推分位包络
31136-31551 | EnergyStorageEngineer | 13 步 diagnose：健康分门禁→画像/需量/极端日/趋势/电价/空间/推荐(变压器+时长)/经济/风险/DR/摘要/扩展；sweep_capacity 枚举48组
31559-31581 | DataBus | QObject 单例事件总线，__new__ 缓存 _instance 并补调 QObject.__init__；publish→data_changed(str,payload)，subscribe 连接
31588-31653 | FinanceEngine | 统一 NPV/IRR/payback/折现回收期静态方法；NPV 含残值，IRR 牛顿200次并 clamp ±0.99，参数用 (investment, cashflow)
31656-31668 | calc_npv | 逐年 (1-deg)^(y-1) 折现求和；NaN/Inf 返 -inf；注意参数序是 (annual_cashflow, investment)，与 FinanceEngine 相反
31671-31732 | calc_irr | 牛顿200次→不收敛再 [-0.99,10] 二分兜底；无解/NaN/负现金流返回 None，不返回 nan
31735-31755 | calc_lcos | (投资+O&M向量NPV)/吞吐量NPV；非法 investment/throughput 返 inf；OM=固定比例+可变单价×吞吐
31762-31833 | scan_capacity | 遍历 0.5~6h 时长，功率=峰负荷×power_factor，生成 CapacityPlan 按 IRR 降序；末尾过滤 savings<=0 或 IRR 非有限的方案
31836-31848 | scan_capacity_multi_scenario | 三档 NREL 成本场景各跑 scan_capacity，返回 {场景名: [CapacityPlan...]}
31851-31871 | sensitivity_analysis | 仅 capex/savings 两种缩放参数均值处理，其它 param_name 直接 continue；逐点返 irr/payback/npv
31912-31960 | ReportEngine | ctx→text/html/markdown 三格式；_html 直接把 _text 换行换 <br>；类上那个 @dataclass 是 31909 错位来的
31968-32179 | StorageOptimizer | 扫参网格+四目标(NPV/回收期/利润/光伏利用)最优；_dispatch 先 MILP(月代表日 SCIP)再贪心；cost_scenarios 循环内 best 被重置
32182-32230 | show_optimize_dialog | 两种结果形态：多设备(每键含 best_npv)或四目标 dict，分别填 QTableWidget；字段全部 .get 容错
32234-32539 | LoadSimDialog | 行业模板+滑块/spin 双向绑定产 cfg；预览走 Agg 出典型日图；_on_bess_calc 简化测算；防抖每次新建 QTimer 不回收
32547-32669 | ParkSimDialog | 多资产(名/行业/功率)列表，逐个 generate_load_profile 后按列对齐累加，可叠光伏；结果含 asset_count/total_power
32672-32699 | WorkflowOrchestrator | QObject 单例；__new__ 里 DataBus.subscribe；_on_data_event 仅存最近 payload；request_analysis 发信号+publish
32714-32761 | match_fingerprint_to_industry | 有 features 时按 0.35/0.25/0.20/0.20 权重比 INDUSTRY_PARAMS 距离；否则 tag→key 查表；兜底 电子制造/50
32769-32775 | MilpDevice | 储能设备 dataclass：capacity、max_c_rate=0.5、price、eta_ch/eta_dis=0.95
32779-32800 | MilpConfig | MILP 配置 dataclass；devices/demands_price 默认 None，__post_init__ 兜底空容器，否则 solve_milp_capacity 必崩
32804-32817 | MilpResult | 求解结果 dataclass：objective/capacity/power/device_count/demands + 逐时 buy/export/charge/discharge/soc + status
32820-32830 | _no_storage_benefit | 无储能基准：正差×FiT − 负差×price − 按月最大差值×需量价，用 pandas query/groupby
32833-32837 | _safe_soc_normalize | capacity>1e-8 才除以容量，否则返回全零数组防除零
32840-33001 | solve_milp_capacity | ortools SCIP 全年 MILP：选型 Z/B_Z、需量 D、SOC 递推(放电≤SOC·ηd)、更换年计提、X_IN≤cons 堵套利；NPV/净利润双模式
33004-33135 | bridge_ultra_to_milp | monthly_data→datetime/consume/produce/FiT/price/month/hour 表；负负荷归光伏；支持 dict/tuple 时段与跨午夜；缺时段用 9-15/17-22
33141-33171 | profile_ultra | cProfile 包住 MainWindow 启动全链路，退出后把 top30 cumtime 写 ultra_profile.txt；无 test_data.xlsx 则仅启动
33208-33235 | load_array_to_series | (n_days,n_pts)+date/time 标签→DatetimeIndex Series；按 timestamp 排序；power_unit=MW 时 ×1000
33238-33271 | load_dict_to_series | 多月字典各自转 Series 后 concat，按索引去重排序；1D 数组先校验标签长度再 reshape
33274-33319 | periods_to_price_series | 时段 dict→(buy_price, price_type)；向量化分钟掩码，后写区间覆盖先写，含跨午夜处理
33326-33333 | DemandReport | 需量报告 dataclass：max_demand_kw、peak_timestamp、monthly_max、daily_max、window_series、demand_charge_monthly
33337-33347 | ScheduleReport | 调度报告 dataclass：充放功率、soc、grid_import、max_grid_import、三类费用、constraint_violations
33351-33358 | CapacityReport | 容量方案报告 dataclass：power/capacity/irr/payback/annual_savings/total_investment
33363-33366 | _parse_time_min | 简单把 "HH:MM" 拆成分钟数，无容错（紧接 t.strip().split(':') 越界会抛）
33383-33388 | DemandConfig | 需量配置 dataclass：window_minutes=15、window_type=sliding、demand_price、power_unit
33392-33399 | DemandResult | 需量结果 dataclass：max_demand、peak_timestamp、monthly_max/daily_max Series、window_series、config
33402-33404 | calc_fixed_window | power.resample(f"{w}min").mean().dropna()，前提 DatetimeIndex
33407-33425 | calc_sliding_window | 由 index 前两点差推 dt→window_steps，rolling(min_periods=1).mean()；非 DatetimeIndex 抛 TypeError，<2 点返回原值
33428-33482 | calc_demand | 单位换算→窗口序列→idxmax 取全局最大并按月(to_period)/日分组；空或全 NaN 返零结果
33485-33496 | calc_demand_charge | max_demand × demand_price（可覆盖 config），缺省回落到 result.config.demand_price
33499-33514 | compare_windows | 固定 vs 滑动窗口各算一次，返回差值/百分比；fixed 为 0 时 delta_pct 记 0
33517-33539 | analyze_from_series | calc_demand + charge + compare_windows 一站式，并拼中文 summary 文本
33564-33572 | BESSParams | 储能参数 dataclass：capacity、soc_min/max(kWh)、p_ch_max/p_dis_max、eta_ch/dis=0.95
33576-33586 | DispatchInput | 调度输入 dataclass：timestamps、load_forecast、buy_price、bess、initial_soc、demand_charge_rate、step_hours、terminal_soc_target、cycle_cost_rate
33590-33601 | DispatchResult | 调度输出 dataclass：充放功率、净功率、soc、grid_import、max_grid_import、energy/demand/total_cost、violations
33604-33695 | solve_user_side_bess | PuLP MILP：二进制互斥、SOC 递推、max_grid 需量项、循环成本；LpStatus!=Optimal 抛 RuntimeError；成本用 value() 重算
33698-33745 | solve_bess_arbitrage | 单市场套利 PuLP 最大化 Σprice·(dis−ch)·dt，soc_min=10%容量；非 Optimal 抛 RuntimeError
33748-33774 | _validate | DispatchInput 校验：长度一致、step>0、NaN/Inf、负负荷/负电价、容量>0、SOC 越界、功率非负
33803-33807 | CostScenario | 成本场景 Enum：conservative/moderate/advanced/manual
33811-33848 | NRELCostData | NREL ATB 2024 美元数据：pack/BOS 三档、fixed/variable O&M、寿命15、退化2%、RTE、usd_to_cny=7.2
33856-33870 | ITCConfig | IRA §48E ITC：base 30% +本土/能源社区各 +10%，total_rate 属性封顶 50%
33878-33892 | CapacityPlan | 方案 dataclass：power/capacity/duration/irr/npv/payback/savings/revenue/investment/lcos 及实际 capex
33896-33911 | InvestmentParams | 投资参数 dataclass：cost_scenario 默认 MODERATE（非 MANUAL 时走 NREL），discount 7%、life 15、degradation、exchange_rate、itc
33921-33930 | get_nrel_costs | 按场景取 pack/BOS 美元价×exchange_rate，返回 (元/kWh, 元/kW)
33933-33943 | resolve_investment_params | MANUAL 用用户 capex；否则取 NREL 值并强制用 _NREL_DATA 的 fixed/variable O&M（忽略 params 里的 O&M）
33946-33964 | get_nrel_cost_summary | 拼三档成本的中文文本摘要供 UI 使用
33971-33980 | calc_investment | capacity×capex_kwh + power×capex_kw，有 itc 时乘 (1-total_rate)
33983-33987 | calc_simple_payback | annual_savings<=0 返 inf，否则 investment/annual_savings
33990-34008 | DemandCompareResult | 类注解齐全却缺 @dataclass（那个装饰器错位跑到 31909），compare_demand 关键字构造会 TypeError
34011-34099 | compare_demand | numpy 手算滑动窗均值取 max 对比 pandas calc_demand，算差值/一致度；结束时关键字构造 DemandCompareResult → 当前会抛错
34102-34119 | format_demand_comparison | 拼需量对比文本，含前 6 个月度最大需量
34127-34134 | CycleReport | 循环报告 dataclass：等效全循环、cycle_depths/counts、年化、预估寿命、depth_distribution
34137-34218 | analyze_battery_cycles | rainflow.extract_cycles 提循环，按 range/capacity 算 DoD，Wöhler k=1.1 累计损伤；无库或无循环返回空报告
34221-34234 | format_cycle_report | 输出循环分析文本，缺 rainflow 库时提示安装
34241-34372 | greedy_dispatch_annual | 纯 Python 逐时贪心：可再生直供→余电充电→缺电放电→购电；v3.2.10 把弃电记账移出 SOC 满分支保证守恒；dt<=0 抛错
34376-34560 | optimal_dispatch_lp | scipy.optimize.milp(HiGHS)：4T+n 变量、二值互斥 y、SOC 递推+终值闭环、按月 peak、可选变压器约束；time_limit 120
34567-34579 | _infer_dt_minutes | 用前两个时间标签推分钟步长，0/不足2点/异常统统一 15 分钟
34582-34593 | _parse_min_stl | settlement 内部专用 HH:MM→分钟，失败记日志返回 INVALID_MINUTES
34609-34619 | SettlementPeriod | 单期结算 dataclass：前后电度/需量、需量节省、电度节省、总节省、bess_cycles
34629-34637 | ForecastConfig | 预测配置 dataclass：horizon 168h、history 60天、置信水平、auto_model、freq、分解/建议开关
34641-34712 | ForecastResult | 预测结果 dataclass：point/上下界/history/mape/rmse/decomposition/recommendations/scenarios；to_csv 导宽表、render_chart 返 QPixmap
34715-35070 | ForecastEngine | 多模型竞赛(naive/HW/SARIMA/STL/SES/XGB/Prophet)+误差倒数集成、节假日系数、行业模板冷启动、残差截面；异常一律吞成 1e9
35079-35093 | MPCConfig | MPC 配置 dataclass：horizon/控制间隔/容量/功率/SOC 界/效率/峰谷平电价/需量价/容量线
35097-35106 | MPCStep | 单步决策 dataclass：action、power_kw、energy_kwh、soc 前后、cost_saving、predicted_load、actual_load
35110-35118 | MPCResult | MPC 结果 dataclass：steps、总节省、总充/放量、削峰量、soc_trajectory、recommendations
35121-35262 | MPCController | 预测→MILP(SCIP,≤96步)→贪心两阶段；净负荷=负荷−光伏；MPCStep.cost_saving 写入的是累计 total_saving；_history 从不 append
35265-35273 | AnnualSettlement | 只有类注解、没有 @dataclass 也没有 __init__，实际不可实例化
35276-35279 | calc_demand_saving | (demand_before − demand_after) × demand_price
35282-35284 | calc_energy_saving | energy_cost_before − energy_cost_after
35287-35322 | calc_monthly_settlement | 由日均电价分峰/谷得价差，节省=吞吐×价差×参与比例(默认1.0)；v3.2fix 修了量纲，返回 SettlementPeriod
35325-35349 | calc_payback_timeline | 累计节省扫一遍，首次 ≥投资 记 payback_month；返回 cumulative_savings/remaining_investment
35383-35384 | _get_bess_setting | config_manager.app_set(key, _BESS_DEFAULTS.get(key,0))
35387-35388 | _set_bess_setting | config_manager.set_app(key, value)
35391-35417 | _extract_load_data | 依次取 monthly_data / _get_work_data / _last_data_provider+summaries 转 load_dict_to_series；失败返 (None,False,0)
35420-35451 | _run_demand_analysis | 调 analyze_from_series 弹需量/电费/滑动固定对比消息框，异常吞并弹 warning
35454-35487 | _run_bess_scheduler | 取前 96 点(隐含 15min 步长)、按省时段造价，组 DispatchInput 跑 PuLP，结果弹窗
35490-35519 | _run_capacity_planner | InvestmentParams 只填 capex_per_kwh 且 cost_scenario 默认 MODERATE→resolve 走 NREL，UI 手动 capex/cost_mode 实质被忽略
35522-35529 | _show_algorithm_comparison | 只读 parent._demand_summary['comparison_text'] 弹窗；并未调用 compare_demand
35531-35552 | _show_cycle_analysis | 均值日×30 跑 greedy(无 PV→不充放电)→rainflow；该路径通常必报「无有效循环」
35557-35591 | _patched_main_init | 包装 MainWindow.__init__：加「储能分析」菜单并在工具栏按按钮文本找位插入「储能」按钮
35599-35654 | _patched_open_settings | 往设置对话框插 BESS 参数组；fields 末项是 4 元组会解包 ValueError；bess_cost_mode 被造成 spin 却在保存时调 currentIndex()
35679-35759 | _rainflow_cycle_count | 自实现四峰谷法从 SOC 提半循环，DoD 分 5 桶，等效全循环=ΣDoD/2，吞吐=ΣDoD×容量；half_cycles 返计数不是列表
35764-35820 | _peak_predict_sarima | statsmodels SARIMAX(1,0,1)x(1,0,1,≤7) 拟合日峰值，预测 forecast_days 天+80%CI+Top3 天；异常置 status=error
35825-36031 | _joint_optimize_lp | scipy linprog(HiGHS) 3n+1 变量：SOC 递推、需量 max_grid 线性化、日终 SOC±20% 容忍、ch+dis≤P 弱互斥；事后校验 SOC 递推误差
36036-36122 | _estimate_degradation | Arrhenius 温度加速的日历+循环混合衰减(LFP/NMC)，逐 SOH 列表，SOH<0.70 记更换年；入参逐项钳位
36127-36194 | _sequential_plan | FlexPower 三阶段：按时段排充放窗口 → 每个放电窗内找需量峰并全局索引 → 输出日充放余量 0.8×容量
36199-36303 | _ext_html_section | 把 rainflow/peak_predict/joint_optimize/degradation/sequential_plan 结果拼成 HTML 表格，全用 .get 容错；一无所得时返空串
36308-36393 | _run_extensions | periods 归一→模拟 SOC→rainflow→SARIMA(需≥90天)→联合 LP(需 periods)→退化(按观测天数折算年循环)→序贯；读全局 EXT_CONFIG
36396-36443 | _simulate_soc_for_rainflow | 逐点按时段类型充放并夹到 [soc_min,soc_max]，只跑前 min(n_days,30) 天，返回 SOC 比例序列

关键不变量 / 陷阱

1. 装饰器错位成串：31909 的孤立 @dataclass 被套到 ReportEngine 头上，连锁导致 33990 的 DemandCompareResult 与 35265 的 AnnualSettlement 都没有 @dataclass；而 compare_demand:34031 用 DemandCompareResult(original_max_kw=0.0) 关键字构造，必然 TypeError（需量对比入口只要有真实数据就会炸，_show_algorithm_comparison 绕开了它）。
2. 34622 还有一个孤立的 @dataclass，使 34629 ForecastConfig 被 dataclass 装饰两次（本次阅读未见报错，但属同类遗留，修 31909 时要一起理）。
3. _patched_open_settings:35619-35628 的 fields 最后一项 ("项目寿命 (年)","bess_project_life",1,30) 只有 4 元，而 35630 的 for 按 5 元解包 → ValueError；即使补成 5 元，35644-35647 的 save 回调又对 bess_cost_mode 的 QDoubleSpinBox 调 .currentIndex() → AttributeError。
4. 单位投资参数被静默忽略：_run_capacity_planner:35505 只传 capex_per_kwh，InvestmentParams.cost_scenario 默认 MODERATE → resolve_investment_params:33938 走 NREL 分支；UI 设置里的 bess_capex_per_kwh 和 bess_cost_mode 在这条路径完全不生效（要 MANUAL 才生效，而这条路径从不传）。
5. StorageOptimizer.optimize:31992-32010：cost_scenarios 循环把 best 写在循环体内且每次清零，退出循环后只用最后一轮 best；all_results 定义了从未写入 → 多设备比选在 optimize() 路径名义存在、实际只算最后一档成本；compare_devices() 另起循环才有真实效果。
6. _dispatch_greedy:32176-32179 算完 dpv 但 return 里第三项写死 0.0 → 光伏充电量恒 0，下游 pv_utilization 恒 0（MILP 路径正常）。
7. 同名不同参数序：calc_npv(annual_cashflow, investment, …) 与 FinanceEngine.npv(investment, annual_cashflow, …) 相反，scan_capacity:31801、sensitivity_analysis:31869 用的是对的那种，但跨模块调用极易传反。
8. _run_extensions:36332-36334 的 periods 归一化用 float(s)/float(e)，'HH:MM' 字符串会残留 ValueError 并被 diagnose:31452 的 try 整体吞掉（extensions 静默消失）；同时 36333 用 str(t) in ('charge','valley','充电') 判定，PeriodType(str,Enum) 在 py3.11 走 str(Enum) 得到 'PeriodType.CHARGE' → 会被误判为 DISCHARGE。
9. sweep_capacity 对 diagnose 打 8×6=48 次，而 diagnose 每次都跑 extensions（SARIMA/rainflow/linprog）→ 这份扫描的真实耗时是数十秒到分钟级，不只是 48 次轻量经济计算。
10. 其它小口径不一致：diagnose:31279 的 note 漏 f 前缀会露出字面量 {TARIFF_DB_STALE_DAYS}；diagnose:31407 查询 'market_prices_imported' 但该 key 从未写入 → 现货省份提示恒真；_compute_data_health_score:31035 details['resolution'] 仍用列数 n_points 与 points_per_day_est 不一致；MPCController.feedback 依赖的 self._history 从未 append → 在线学习永不触发，MPCStep.cost_saving 填的是累计 total_saving。

覆盖范围与未验
- 已用 read 逐段读完 30688–36476（含 36476），无跳读。
- 顶层节点清单自建：grep '^class ' 完整覆盖本段（38 个类）；grep '^(class|def) ' 输出在 35679 因 30KB 截断，其后 8 个 def（_rainflow_cycle_count 至 _simulate_soc_for_rainflow）由通读逐行确认。notes/refactor/ultra-inventory.json 是 63.9KB 单行 JSON，read 有 50KB 单行上限、exec_command 被只读授权拦下，因此没能直接取它的 top_nodes 作交叉核对（节点数 100：38 类 + 62 函数）。
- 未验：未运行任何代码，上述 TypeError/ValueError/AttributeError 均为静态推断（依据是 AST 级语法事实：无 @dataclass 的类、元组长度与解包数、Attribute 名称）；PeriodType(str, Enum) 的 str() 行为按 Python 3.11+ 推断，3.10 及以下不成立；_patched_open_settings 里 suppress 的 import 来源、Qt 别名 Qt.AlignCenter 在 PySide6 的可用性未在公司代码外核实。
- 待父代理裁决：是否需要把 1–3 类（@dataclass 错位、settings fields 元组、cost_scenario 默认值覆盖）分别立成独立修复项。