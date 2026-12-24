## 逐模块结论

### core/timegrid.py

- 判定：❌ 有 bug
- 依据：`_parse_min()`、`parse_flexible_time()`、`_normalize_time_column_name()` 三套解析逻辑的合法性判定不一致；`_expand_overnight()` 和 `_valid_periods()` 在午夜边界存在漏洞。
- 问题：
  - **P0｜非法时刻被解析为合法时刻，且可能参与积分。** `_parse_min()` 的冒号分支没有校验小时、分钟范围，例如：

    | 输入 | 当前结果 | 正确处理 |
    |---|---:|---|
    | `08:60` | 540 分钟，即 09:00 | 拒绝 |
    | `12:99` | 819 分钟，即 13:39 | 拒绝 |
    | `24:15` | 1455 分钟 | 拒绝 |
    | `-1:00` | 60 分钟（正则截取） | 拒绝 |
    | `24:00` | 1440 分钟 | 合法日终边界 |

    尤其是 `08:60`，下游的 `hours > 24` 检查根本拦不住。建议所有解析分支共用：

    ```python
    def _checked_minutes(h: int, m: int) -> int:
        if 0 <= h < 24 and 0 <= m < 60:
            return h * 60 + m
        if h == 24 and m == 0:
            return 1440
        return INVALID_MINUTES
    ```

    同时限制 `_TIME_HHMM_RE.search()` 的使用范围，避免从任意非法字符串中截取合法子串。

  - **P1｜`parse_flexible_time()` 允许超过 24 小时。** `24:30`、`24 30`、`2430` 都可能返回 `24.5`。应统一调用上述校验函数。
  - **P1｜纯数字时间存在歧义且两个入口结果不同。** `_parse_min("0015")` 返回 15 分钟，而 `parse_flexible_time("0015")` 先走浮点解析，返回 15 小时。应明确三、四位纯数字是否优先解释为 HMM/HHMM，并统一入口。
  - **P1｜T/P 点序号写死为 96 点。** `T48` 在 96 点数据中是 11:45，在 48 点数据中可能代表 23:30。当前始终按 15 分钟换算。若允许 24/48 点序号表头，必须通过数据集粒度解析，不能靠单个标签猜测。
  - **P1｜跨午夜可能产生零长度区间。** `22→0` 被拆成 `[22,24]` 和 `[0,0]`；`24→0` 甚至能通过当前校验。零长度区间可能导致后续冲突检测、段编号和容量统计异常。建议：

    ```python
    def _expand_overnight(periods):
        result = []
        for p in periods:
            s, e, t = p["start"], p["end"], p["type"]
            ranges = [(s, 24.0), (0.0, e)] if e < s else [(s, e)]
            for a, b in ranges:
                if b > a:
                    result.append({"start": a, "end": b, "type": t})
        return result
    ```

    同时在 `_valid_periods()` 中拒绝 `start == 24` 等不规范配置。
  - **P1｜24:00 月份归属开关没有实际作用。** `_set_24h_belong()` 仅修改变量，没有读取方。跨月电量、月最大需量可能和用户所选归属规则不一致。需要在日期与时刻组合阶段真正执行归属策略。
  - **P1｜`_parse_date_flexible()` 对非字符串输入可能崩溃。** `None`、整数 `20261001` 在 `if sep in date_str` 就可能抛 `TypeError`，尚未进入八位日期解析。应在入口处理空值、日期对象和数字日期。
  - **P2｜节假日缓存失效不完整。** `_set_holiday_available(False)` 不清缓存，已计算日期仍可能返回旧分类；无年份日期跨年后也会命中旧结果。此外，节假日库的 `is_holiday()` 通常包含普通休息日，若业务要求严格区分普通周末与法定节假日，应单独处理。
  - **P2｜`_fmt_time()` 的缓存键仍存在不一致。** 对带日期、秒数的字符串，`_parse_min()` 可能只缓存匹配出的 `HH:MM`，而 `_fmt_time()` 用原始完整键查询，导致格式化失败。
- 优化建议：
  - 内部统一采用整数分钟 `0～1440`，业务层尽量不直接用浮点小时做比较。
  - 解析函数返回分钟数，格式化函数直接根据分钟数生成标签，不依赖缓存副作用。
  - 将全角转换表提升为模块常量，避免热路径重复构造。
  - `LRUCache.put()` 更新已有键时补 `move_to_end()`，并校验 `maxsize`。

### core/spaces.py

- 判定：❌ 有 bug
- 依据：`compute_segmented_spaces()` 中充放电符号和主要面积公式基本正确，`calc_capacity_for_days()` 的排序方向也正确；但缺失数据、采样口径、预览一致性和返回契约存在严重问题。
- 问题：
  - **P0｜单个 NaN 会使整个时段、整天的空间归零。** 当前使用：

    ```python
    np.sum(power * seg_dt, axis=1)
    ```

    只要某天某个时段存在一个 NaN，该段求和就会变成 NaN，最终又被 `np.nan_to_num(..., nan=0.0)` 变成 0。

    例如，8 小时充电段有 100 kW 空间，仅一个采样点缺失，本应是约 800 kWh 或标记数据不足，当前可能直接变成 0 kWh。

    更严重的是，正负无穷还可能被 `nan_to_num` 转为极大有限数。

    建议显式计算有效覆盖率：

    ```python
    valid = np.isfinite(power)
    energy = np.sum(
        np.where(valid, power, 0.0) * seg_dt,
        axis=1,
    )
    covered = valid @ seg_dt
    duration = seg_dt.sum()

    complete = np.isclose(covered, duration)
    energy[~complete] = np.nan
    ```

    允许插值或部分覆盖时，再制定相应规则，不能直接把缺失等价为没有空间。

  - **P0｜积分权重没有区分瞬时功率与区间平均功率。** `segment_indices()` 包含结束点，`segment_weights()` 按梯形及边界补齐积分，这对瞬时采样有一定合理性，但不适用于所有电表数据。

    举例：96 点为左端标记的 15 分钟平均功率，放电段 `[00:00,01:00)`，只有 `01:00` 对应负荷为 100 kW，其余为 0。

    - 正确结果：0 kWh。
    - 当前结果：12.5 kWh，因为把 01:00 的半个间隔算进去了。

    应明确采样口径：

    | 数据类型 | 积分方式 |
    |---|---|
    | 区间起点标记平均功率 | `[t,t+Δt)` 与时段求交 |
    | 区间终点标记平均功率 | `[t-Δt,t)` 与时段求交 |
    | 瞬时采样功率 | 边界插值后梯形积分 |

    对区间平均功率，可以直接计算实际重叠时长：

    ```python
    weights = np.maximum(
        0.0,
        np.minimum(interval_end, s_end)
        - np.maximum(interval_start, s_start),
    )
    ```

  - **P0｜全部时间标签无效时违反四列表等长契约。** 当前返回：

    ```python
    return [empty], [empty], [], []
    ```

    长度分别为 `1、1、0、0`，直接违反 N4。建议抛出明确的 `ValueError`，不要把无有效时刻伪装为零空间。
  - **P1｜缺点会被自动扩大权重，单点甚至代表整个时段。** `segment_weights()` 在 `n == 1` 时直接给该点整个时段的权重。8 小时段只剩 1 个点、空间 100 kW，也可能算出 800 kWh。建议在积分前校验网格完整性及最大缺口，不能无限跨越缺失区间。
  - **P1｜时间标签数量、负荷列数、重复时间点没有严格校验。** 标签少于数据列时可能静默丢列，标签多于列时可能出现索引或广播错误；重复时刻会产生不可解释的权重。建议入口统一验证：

    ```python
    load_array = np.asarray(load_array, dtype=float)
    if load_array.ndim != 2:
        raise ValueError("负荷必须是二维数组")
    if load_array.shape[1] != len(time_labels):
        raise ValueError("时间标签与负荷列数不一致")
    if not load_array.size:
        raise ValueError("负荷数据为空")
    ```

    排序后再检查 `np.diff(hours) > 0`。

  - **P1｜预览曲线与正式测算并不总能对账。**

    | 场景 | 正式测算 | 预览 |
    |---|---|---|
    | Mode A 无容量线，放电 | 0 | 正负荷面积 |
    | 非充非放类型 | 0 | 按放电处理 |
    | 非法 mode | 0 | 可能按 B/C 处理 |
    | 部分 NaN | 整段可能归零 | 回积时仅缺失点归零 |

    应将逐点空间公式抽为唯一公共函数，预览和正式测算只在是否积分上区别。

  - **P1｜Mode B/C 的容量线约束实际上不生效。** 当前：

    \[
    P_{\mathrm{充}}=\min(P_{\mathrm{额定}},\max(-L,0))
    \]

    当 `cap > 0` 时：

    \[
    \max(cap-L,0)\geq\max(-L,0)
    \]

    所以后面的 `minimum(charge_space, cap_space)` 永远不会进一步限制充电。

    若 B/C 定义为仅吸收光伏返送，现有功率公式合理，容量约束是冗余代码；若希望允许谷电补充充电，则目前没有实现该业务。
  - **P1｜Mode B 与 C 完全相同。** 当前代码中不存在两者的计算差异。若产品定义了不同模式，例如需量、容量、爬坡约束，需要补充明确公式；本模块目前看不到爬坡率约束。
  - **P1｜跨午夜按同一行拼接，不是连续两个自然日。** `22→6` 当前计算的是当天 22～24 加当天 0～6。用于按自然日统计时段面积可以接受，但如果表示从当天晚上延续到次日早晨的一次充电，则应拼接 `D` 和 `D+1`，特别注意月底、年底和最后一天。
  - **P1｜容量反推对 NaN、负值和天数不足处理不完整。** `calc_capacity_for_days()` 的 `sorted[len-N]` 方向正确，但 `np.sort()` 会把 NaN 排到末尾，可能使建议容量变为 NaN 或偏大。`target_days` 非整数也可能导致索引异常。

    建议先统一有效样本：

    ```python
    mins = np.asarray(mins, dtype=float)
    mins = mins[np.isfinite(mins) & (mins >= 0)]

    if not isinstance(target_days, (int, np.integer)):
        raise ValueError("目标天数必须为整数")
    if not 1 <= target_days <= mins.size:
        raise ValueError("目标天数超过有效天数或不合法")

    idx = mins.size - target_days
    return float(np.partition(mins, idx)[idx])
    ```

  - **P1｜`calc_days_for_capacity()` 不支持普通列表，且未验证容量。** Python 列表直接和浮点数比较会报错；负容量会导致大量日期无条件满足。应先 `np.asarray`，检查有限值、非负值、维度和两侧长度。
  - **P2｜容量线与额定功率的异常值处理不统一。** `cap=0` 被当作未配置，负容量却可能参与计算，`rated_power=np.nan` 也可能进入计算。建议明确 `None` 表示未设置，其他值进行有限性和正数校验。
- 优化建议：
  - Mode A 的 `max(cap-load,0)`、`max(load,0)` 在当前空间定义下方向正确；不建议重新给放电空间加容量线封顶。
  - 不要把效率直接乘入几何空间；空间、可用容量、实际吞吐量应分层计算。
  - `segment_weights()` 中间项可以向量化：

    ```python
    seg_dt[1:-1] = (sub_hours[2:] - sub_hours[:-2]) / 2
    ```

  - 删除大量 `space += np.zeros(n_days)` 无操作分支。
  - 相同时间网格、相同时段预计算切片与权重，跨月、跨资产复用。
  - 提供统一的有效性掩码，避免预览、容量反推、日统计各自决定 NaN 语义。

### core/models.py

- 判定：⚠ 有疑点
- 依据：数据类和默认值本身可以正常工作，但效率常量的业务语义、对象哈希以及配置复制存在隐患。
- 问题：
  - **P1｜储能效率常量口径冲突。** 本模块 `BESS_SYS_EFF_DEFAULT=0.93` 表示系统效率，而 `spaces.py` 还有充电效率 0.93、放电效率 0.93。

    如果两个 0.93 都是单向效率：

    \[
    \eta_{\mathrm{往返}}=0.93^2=86.49\%
    \]

    这与系统效率 93% 不是同一个参数。若后续又乘 DOD 或系统效率，可能重复扣损。建议分别命名为 `dod`、`eta_charge`、`eta_discharge`、`eta_roundtrip`，并明确哪些为输入、哪些为派生值。

  - **P1｜`GroupSummary` 是可变的可哈希对象。** `__hash__()` 依赖 `file_path/sheet_name/asset_value/month_str`，但这些字段都可修改。对象进入集合或作为字典键后再被修改，会破坏查找行为。建议冻结身份字段，或独立提供不可变 `group_id`。
  - **P2｜`GroupSummary.from_dict()` 缺字段会抛构造参数错误。** 虽然忽略了多余字段，但缺少必填字段时没有清晰提示，建议提前列出缺失字段。
  - **P2｜`PlotOptions.to_dict()` 的 `fit_types` 是引用，不是副本。** 外部修改返回字典里的列表可能反向修改原配置。建议使用 `list(self.fit_types)`。
  - **P2｜`PeriodType` 中业务方向与中文展示标签混在同一枚举。** `charge` 和 `充电(低谷)` 是两个不同的枚举值，会影响时段同向合并。
- 优化建议：
  - 将 `PeriodType` 收敛为两个规范业务值，中文标签通过映射生成。
  - 用 `dataclasses.asdict()` 或统一序列化函数减少字段重复维护。
  - 为 `GroupSummary` 引入类型标注、字段校验和不可变身份键。
  - 将储能参数独立为 `BatteryParameters`，在构造时统一校验范围。

### core/periods.py

- 判定：❌ 有 bug
- 依据：`_segment_periods()` 的同方向合并及异方向冲突检测思路正确，但类型标准化、浮点容差和跨午夜拆分不够可靠。
- 问题：
  - **P1｜同方向不同表示不能正确合并。** `charge` 与 `充电(低谷)` 在业务上相同，但 `ptype == current_type` 为假。相邻时会被拆成两段，重叠时甚至可能被判定为方向冲突。应在进入算法前标准化：

    ```python
    def normalize_period_type(t):
        if t in (PeriodType.CHARGE, PeriodType.CHARGE_LABEL):
            return PeriodType.CHARGE
        if t in (PeriodType.DISCHARGE, PeriodType.DISCHARGE_LABEL):
            return PeriodType.DISCHARGE
        raise ValueError(f"不支持的时段类型: {t!r}")
    ```

  - **P1｜`0.01` 小时容差高达 36 秒。** 不仅会把存在实际间隔的同向时段合并，还允许不同方向出现不足 36 秒的真实重叠。`_valid_periods()` 又按严格比较处理，导致 API 与 UI 行为不同。建议统一用整数分钟，或使用仅用于抵抗浮点误差的 `1e-9`。
  - **P1｜零长度午夜片段可能导致错误冲突。** `22→0` 和 `0→6` 本来可以无缝衔接，但 `_expand_overnight()` 额外产生的 `[0,0]` 会使结果受到原始配置顺序影响。应在展开阶段过滤零长度片段。
  - **P1｜非法方向会被标成放电。** 生成 `label` 时只判断是不是充电，否则一律标为放电，与 `spaces.py` 中未知类型不参与计算的规则冲突。
  - **P1｜跨午夜合并后丢失时间先后关系。** 跨午夜段被放在 `segments[0]`，但其 `start` 可能是 22，后续段的 `start` 却可能是 8、14。若 `capacity.py` 按返回顺序配对，可能得到错误循环关系。建议保留明确的业务日顺序和 `cycle_id`。
  - **P2｜未独立校验时段结构、范围和有限性。** API 直接调用本函数时，字符串、None、NaN、超出 24 小时的时段可能报错或静默生成异常段。
- 优化建议：
  - 将“校验、方向标准化、跨午夜展开、合并、编号”拆成五个明确步骤。
  - 先完成所有合并，再统一生成标签，消除两段重复编号代码。
  - 对时段合并增加幂等性测试：同一批时段调整顺序后，合并结果应一致。
  - 区分“用户原始段”和“计算段”，保留原始段 ID，方便后续循环配对。

### services/tou.py

- 判定：❌ 有 bug
- 依据：`derive_periods()` 的有谷段分支基本符合谷充峰放要求，但无谷段分支与模块声明不完全一致，且省级配置存在多处可由源码直接确认的内部矛盾。
- 问题：
  - **P0｜部分省份时段表与自身备注明显冲突，会直接改变充放电空间。**

    | 价区 | 源码可确认的问题 | 影响 |
    |---|---|---|
    | 北京市 7/8 月 | 峰+尖合并后为 10～22，连续 12 小时；与备注中的基础峰段及尖峰调整说明不一致 | 放电时间可能明显偏大 |
    | 福建省 7/8/9 月 | 非夏季 12～15 为平段、15～20 为峰段；夏季却将 12～15 改为峰段、15～17 改为平段，与“仅叠加尖峰”矛盾 | 放电位置错误 |
    | 上海市 | 备注称尖峰为 7/8 月及 1/12 月，配置却包含 9 月尖峰、缺少冬季尖峰 | 尖峰分类、后续收益计算不可信 |
    | 安徽省 | 备注为月中起止执行尖峰，配置按整月且覆盖 9 月 | 无法准确反映日期级尖峰 |
    | 内蒙古（蒙西） | 夏季峰比价 1.54，备注为峰上浮 20%，应为 1.848，当前尖峰为 2.016 | 尖峰倍率不一致 |
    | 陕西 | 月份 1 同时出现在两个月份组中 | 后一个配置静默覆盖前一个 |

    以上是**源码内部一致性审查**，不代表已经核验地方正式政策。应根据正式文件逐条复核，尤其北京、福建，不能仅靠备注推断并自动修改生产数据。

  - **P1｜无谷段且价差不足时，峰段也被删除。** 模块声明为“峰时段全部用来放电”“价差不够则不充电”，但实际返回空列表。

    如果严格执行声明，应改为：

    ```python
    periods = [
        {"start": a, "end": b, "type": "discharge"}
        for a, b in peak
    ]

    if valley:
        charge_ranges = valley
    elif peak and peak_ratio - flat_ratio >= flat_spread_threshold:
        charge_ranges = flat
    else:
        charge_ranges = []

    return [
        {"start": a, "end": b, "type": "charge"}
        for a, b in charge_ranges
    ] + periods
    ```

    如果产品实际要求“没有套利循环就整套策略不启用”，则应修改业务说明，而不是让两个口径并存。

  - **P1｜0 倍率被误判为缺失。**

    ```python
    float(ratios.get("flat") or 1.0)
    ```

    合法的 0 会被替换为 1.0。峰价 0 也可能被替换成尖峰价。应区分 `None` 与 0，并检查 NaN、Inf。

  - **P1｜峰平价差是倍率差，不是实际套利收益。** `1.35-1.00>=0.35` 只表示比价满足阈值，无法说明扣除损耗、循环成本后一定盈利。当前代码不能直接用于判断零价、负价、现货价场景的经济性。
  - **P1｜仅同方向去重，未解决跨方向重叠。** 当 `sharp` 从 `flat` 中划出且无谷段时，平段充电和尖峰放电可能同时覆盖同一区间。应按优先级做区间差集，例如尖峰优先于平段，并最终验证充放电集合不相交。
  - **P1｜历史月份与政策生效日期脱钩。** `periods_for(province, month)` 不接受年份。新政策会直接应用到往年负荷，无法区分政策生效前后。涉及历史回算时必须使用完整日期。
  - **P1｜缺少政策和正常无策略共用 `[]`。** 贵州、未录入月份、错误省名、价差不足都返回空列表，调用方无法辨别是数据缺失还是策略结果为零。
  - **P1｜部分尖峰、深谷缺少对应比价。** 例如安徽尖峰、新疆深谷、蒙东/蒙西深谷。当前推导方向不受影响，但不能认为这些配置已经可以支持分时收益计算。
  - **P2｜`_months()` 多个月份共用同一个可变字典。** 修改一个月份的配置可能连带修改整个季节。重复月份也没有告警。
  - **P2｜`periods_for()` 不能正确识别 `"01"` 等月份字符串。** 当前直接 `str(month)` 查字典，应标准化为 `str(int(month))` 并校验 1～12。
- 优化建议：
  - 建立自动化电价数据校验器，至少检查：
    - 时间范围、零长度区间、跨午夜展开。
    - 价区月份重复和缺失。
    - 尖峰/深谷覆盖优先级。
    - 归一化后全天覆盖是否恰好 24 小时。
    - 充电与放电是否互斥。
    - 有时段但缺少对应倍率的情况。
  - 将政策数据从 Python 计算逻辑中独立为版本化 JSON/YAML。
  - 对日级、温度级、节假日级特殊政策单独建模。
  - 增加 `verified / provisional / incomplete` 状态，不能只靠 `note` 提醒调用者。
  - 江苏目前引用征求意见材料、甘肃使用明确注明待更新的倍率，应作为待复核数据管理。

### services/provider.py

- 判定：❌ 有 bug
- 依据：`DataProvider._group_key()` 漏掉资产、月份两个最重要的分组维度，`_cache_key()` 与 `_file_mtimes` 之间也存在明显的字段错位。这是整批模块中优先级最高的问题之一。
- 问题：
  - **P0｜分组缓存串月、串资产。** `_group_key()` 目前仅返回文件级 `_cache_key()`，完全没有包含：

    ```python
    summary.month_str
    summary.asset_value
    ```

    同一文件、相同 sheet 和列映射下，先读取 A 资产 1 月，再读取 B 资产 2 月，可能直接获得 A 资产 1 月的数据。

    后果包括：
    - 不同月份负荷曲线完全相同。
    - 不同资产共用相同负荷数据。
    - 容量测算、最大需量、返送统计全部串组。
    - 缓存错误信息也可能串组。

    **建议立即修改：**

    ```python
    def _group_key(self, summary: GroupSummary):
        file_key = self._cache_key(
            summary.file_path,
            summary.sheet_name,
            summary.mapping,
        )
        return (
            file_key,
            summary.month_str,
            summary.asset_value,
        )
    ```

  - **P0｜列顺序被缓存键错误忽略。** `_cache_key()` 中：

    ```python
    load = tuple(sorted(load))
    ```

    列顺序可能影响累计示数差分、时间标签对应关系及长表优先负荷列。尤其长表实际只取 `load_col[0]`，两种不同顺序可能命中相同缓存。

    应改为：

    ```python
    if isinstance(load, list):
        load = tuple(load)
    ```

  - **P1｜`fkey[-1]` 已经不是 mtime，而是 transpose。** `preload_file()`、`_load_group_data()` 都通过 `fkey[-1]` 存取修改时间，但当前元组末尾是转置标记。

    由于 mtime 已经进入完整缓存键，普通文件修改仍可能通过新键触发重新读取；不能据此认为所有文件更新都会失效。但额外的 `_file_mtimes` 校验已经名存实亡。

    建议删除重复的 `_file_mtimes`，或将文件标识改为有名称的不可变结构，使用 `st_mtime_ns` 和文件大小。
  - **P1｜`inject_raw_file()` 注入缓存不带版本且不会使已有缓存失效。** 同一文件重新注入新 DataFrame 后，已有 `_file_cache` 和 `_group_cache` 仍可能优先返回旧结果；文件修改后也可能重新取出旧注入数据。建议注入时递增数据版本并失效对应派生缓存。
  - **P1｜内存缓存账目错误，且并未真正限制内存。**
    - `MemoryLimitedCache.put()` 覆盖同一个 key 时，没有先扣除旧对象大小。
    - 单个对象大于最大容量时，清空缓存后仍会放进去。
    - `_raw_file_cache` 实际是普通字典，与模块注释中声明的内存限制缓存不一致。

    建议：

    ```python
    def put(self, key, value):
        size = self._sizeof(value)
        with self._lock:
            self.remove(key)
            if size > self.max_memory:
                return False

            while self.current_memory + size > self.max_memory:
                _, old = self.cache.popitem(last=False)
                self.current_memory -= self._sizeof(old)

            self.cache[key] = value
            self.current_memory += size
            return True
    ```

    更稳妥的是缓存插入时记录大小，避免对象后续变化导致内存计数失真。

  - **P1｜宽表将索引标签当作位置索引使用。**

    ```python
    idxs = df.index[mask]
    dates = [_fmt_date(dser.iloc[i]) for i in idxs]
    sub = sub_df.iloc[idxs]
    ```

    对非连续索引、非零起点索引或字符串索引，会选错行或越界。建议：

    ```python
    dates = dser.loc[mask].map(_fmt_date).tolist()
    sub = sub_df.loc[mask]
    ```

  - **P1｜长表“未命名”资产可能混入其他资产。** 当 `s.asset_value == '未命名'` 时，仅按月份筛选，没有限定资产字段。如果文件包含多个已命名资产与一个未命名资产，会在同一个透视表内混合并取均值。应统一标准化空资产后严格等值匹配。
  - **P1｜宽表 `convert_accumulated=True` 可能不实际执行差分。** 缓存键考虑了该开关，长表也考虑了，但宽表与转置宽表只判断 `format_type == 'accumulated'`。如果允许普通宽表勾选累计转换，当前开关不生效。
  - **P1｜累计示数差分后的时间标签依赖尾部截取。** `time_labels[-len(vcols):]` 假设只会丢弃最前面的点。如果中间存在无效列、列重排或差分后零列，就可能错位。尤其 `-0` 等于 `0`，零列场景反而保留全部标签。
  - **P1｜长表重新按照 `__dt__` 拆日期和时刻，缺少明确的 24:00 归属契约。** 若上游已把月底 24:00 转为次月 00:00，此处会按新自然日组织数据。具体是否已经错算还需结合未提供的 `core/ingest.py` 验证。
  - **P2｜缓存存在并发状态问题。** `_load_errors` 的成功删除和部分 `_file_mtimes` 写入未受同一把锁保护；`get_group_data()` 返回的缓存对象可被调用方原地修改。
- 优化建议：
  - 文件缓存键只包含读文件所需字段；分组缓存键额外包含资产、月份、完整解析配置及数据版本。
  - 文件名、sheet、表头、编码、分隔符等作为读取键，避免相同文件仅因业务映射变化而重复缓存多个原始 DataFrame。
  - 缓存返回数组使用只读视图，或明确规定调用方需要复制后修改。
  - 长表可直接使用 `pivot_table(..., aggfunc="mean")`，减少一层中间对象。
  - 本模块实际上是**负荷数据提供器，而不是电价数据提供器**；没有实际电价序列加载逻辑可审。

### services/capacity.py

- 判定：❌ 有 bug
- 依据：区分单次容量和日吞吐量的方向正确，但 `daily_demand_series()` 依赖全零值猜测占位段，`summarize_daily_demand()` 又无法开启过滤，导致核心容量结果可能恒为 0 或被高估。
- 问题：
  - **P0｜默认计算可能恒为 0，汇总函数也没有提供修复入口。** 上游返回结构通常为：

    ```python
    charge_segs = [array([100]), array([0])]
    discharge_segs = [array([0]), array([80])]
    ```

    对应一个真实充电段、一个真实放电段。

    当前默认结果：

    | 口径 | 当前结果 | 按业务定义预期 |
    |---|---:|---:|
    | min_feasible | 0 | 80 |
    | full_load | 0 | 80 |
    | daily_throughput | 80 | 80 |

    而 `summarize_daily_demand()` 内部调用 `daily_demand_series()` 时，没有传递 `drop_zero_placeholders=True`，调用方无法通过汇总接口解决这个问题。

  - **P0｜`drop_zero_placeholders=True` 仍然会误删真实零空间段。** 当前用：

    ```python
    float(np.nansum(a)) != 0.0
    ```

    判断是否为占位段。

    以下两种情况不能混为一谈：

    - 原本就不是充电段，因此充电侧占位为 0。
    - 确实是充电段，但整个月没有任何充电空间。

    例如两个真实充电段分别为 100、0，放电段为 80。`min_feasible` 应为 0，过滤后却可能得到 80，极端情况下甚至在完全没有放电能力时给出正容量。

    **必须基于时段方向过滤，而不是基于数值过滤：**

    ```python
    def directional_segments(segments, charge, discharge):
        if not (len(segments) == len(charge) == len(discharge)):
            raise ValueError("时段和空间列表长度不一致")

        cs, ds = [], []
        for seg, c, d in zip(segments, charge, discharge):
            t = seg["type"]
            if t in (PeriodType.CHARGE, PeriodType.CHARGE_LABEL):
                cs.append(np.asarray(c, dtype=float))
            elif t in (PeriodType.DISCHARGE, PeriodType.DISCHARGE_LABEL):
                ds.append(np.asarray(d, dtype=float))
        return cs, ds
    ```

    方向过滤应发生在 `relevant_segments()` 选择、合并之前。

  - **P0｜天数不足时反而返回全期最大容量。** `summarize_daily_demand()` 中：

    ```python
    if target_days is not None and 0 < target_days <= series.size:
        ...
    else:
        value = float(np.max(series))
    ```

    例如只有 30 天数据，用户要求满足 330 天，当前返回 30 天里最大的容量。这不是保守估算，而是把无法满足的要求变成最激进推荐。

    建议：

    ```python
    if target_days is None:
        value = float(np.max(series))
    elif not 1 <= target_days <= series.size:
        raise ValueError(
            f"目标 {target_days} 天，只有 {series.size} 个有效日"
        )
    else:
        k = series.size - target_days
        value = float(np.partition(series, k)[k])
    ```

    同时校验整数类型及有效天数，而不是数组总长度。

  - **P1｜`relevant_segments()` 合并和默认选择可能选到占位段。** `merge` 取前两个数组，并不保证是两个真实同方向段；指定不存在的标签还会静默回退第一个。建议先按方向筛选，再执行标签选择；无效标签应返回明确错误。
  - **P1｜`full_load` 只按数组索引配对，不保证是一个真实充放电循环。** 谷、峰、谷、峰以外的配置，尤其一充两放、跨午夜、多充一放，不能直接把第 i 个充电段和第 i 个放电段视为物理配对。建议引入显式 `cycle_id` 或按时间顺序进行可行性校验。
  - **P1｜单侧缺失仍可能返回正的 `min_feasible`。** 例如只有充电段 100，没有放电段，当前可返回 100。若指标代表完整充放循环能力，结果应为不可评估或 0；若允许单侧设备选型，应单独定义指标。
  - **P1｜各段天数不一致时计算可能错误。** `_n_days()` 仅取第一个数组长度，`full_load` 对缺失日期仍然补 `inf`。`min(100, inf)` 又会把不存在的那一侧当作可行。吞吐量函数还可能出现 NumPy 广播导致单日数据重复，或直接报错。应验证所有段长度一致且日期对齐。
  - **P1｜NaN 处理不统一。** Python 的 `min()` 遇到 NaN 时可能受参数顺序影响；`np.nansum()` 会把全 NaN 段当成全零段；吞吐量又将 NaN 当 0。应采用明确的有效日掩码。
  - **P1｜日吞吐量公式是理想空间上限，不一定是实际可搬电量。**

    当前：

    \[
    E_{\mathrm{day}}=\min(\sum E_c,\sum E_d)
    \]

    对于不考虑效率、储能容量、SOC、充放电顺序的日空间指标是合理的，但若作为实际放电量则可能高估。

    例如当天先放电 100 kWh、后充电 100 kWh，初始 SOC 为 0 时，真实当天放电可能为 0，而当前结果为 100 kWh。

  - **P2｜`throughput_breakdown()` 的瓶颈判定可能误导。** 两天充电空间 `[100,0]`，放电空间 `[0,100]`，全期总量相等，当前标记 `balanced`，但每天实际吞吐均为 0。建议补充逐日瓶颈、不可运行天数和匹配率。
  - **P2｜`min_feasible` 的名称和解释方向不够准确。** 在“容量越小越容易满足”的前提下，所有段的最小值实际上是满足全部段所允许的**最大可利用容量**，并不是物理上最小可行安装容量。
- 优化建议：
  - 废弃基于数值猜测占位段的方式，改用带 `type、label、cycle_id、energy、valid_mask` 的结构。
  - 验证数据后用矩阵计算：

    ```python
    c = np.stack(charge_segs)
    d = np.stack(discharge_segs)

    minimum = np.minimum(c.min(axis=0), d.min(axis=0))
    ```

    `full_load` 则应在业务配对确定后再向量化。

  - 抽取一个公共的 `_daily_totals()`，供三个吞吐量接口复用。
  - 将目标天数反推统一委托给 `core.spaces` 中的统一实现。
  - 输出至少增加有效天数、缺失天数、目标是否可满足、计算口径。

### services/loadsim.py

- 判定：❌ 有 bug
- 依据：`generate_load_profile()` 的峰值和谷值反推公式本身正确，但实际曲线只按最大值归一化，无法保证用户输入的平均功率、负荷率和峰谷差率；日期与月份元数据也不一致。
- 问题：
  - **P1｜生成曲线不满足指定平均功率。** 当前：

    \[
    P_{\max}=\frac{P_{\mathrm{avg}}}{LF}
    \]

    \[
    P_{\min}=P_{\max}(1-r)
    \]

    这两条公式正确。但后续曲线：

    ```python
    day_profile = day_profile / day_profile.max()
    day_profile = valley_power + (
        peak_power - valley_power
    ) * day_profile
    ```

    没有约束曲线均值，因此生成的平均功率不一定是输入值。季节和周末系数还会进一步改变全年平均功率。

    必须先明确输入的 `avg_power_kw` 是典型工作日均值、全年负荷均值，还是光伏叠加后的净负荷均值。

  - **P1｜峰谷差率无法达到设定值。** 当前归一化只除最大值，没有减最小值，且此前还强制曲线大于等于 0.05，所以归一化曲线几乎不可能真正达到 0，最终谷值必然偏高。

    若仅要求匹配峰谷边界，应采用：

    ```python
    span = np.ptp(day_profile)
    if span > 1e-12:
        normalized = (
            day_profile - day_profile.min()
        ) / span
    else:
        normalized = np.ones_like(day_profile)

    day_profile = (
        valley_power
        + (peak_power - valley_power) * normalized
    )
    ```

    注意：此修改仅修正峰谷范围，平均功率仍需额外校准。

  - **P1｜部分行业模板的目标参数在数学上无法同时满足。** 必须满足：

    \[
    1-r\le LF\le1
    \]

    对非恒定曲线，实际要求更严格。

    例如：

    | 模板 | LF | 峰谷差率 r | 理论最低负荷率 |
    |---|---:|---:|---:|
    | 电子制造 | 0.78 | 0.22 | 0.78 |
    | 居民小区 | 0.45 | 0.50 | 0.50 |

    电子制造若真正达到峰值，均值必然高于谷值，无法精确达到 0.78；居民小区则直接违反均值不得低于最小值的约束。

    建议将模板参数标记为“形态参考值”，或增加参数可行性校验及校准规则。

  - **P1｜负荷率为 0 或负数时被静默替换为 0.01。** 例如输入平均功率 500 kW、负荷率 0，可能推导出 50000 kW 的峰值。虽然避免了除零，却制造了错误结果，应拒绝非法参数。
  - **P1｜零点数、负天数、非法月系数会崩溃。** `n_points=0` 在 `day_profile.max()` 就会报错；负天数无法创建数组；`month_factors` 不足 12 项会在运行到相应月份时才报错。

    建议在入口统一校验：

    ```python
    if n_points not in (24, 48, 96):
        raise ValueError("每日点数仅支持 24、48、96")
    if not isinstance(n_days, int) or n_days <= 0:
        raise ValueError("模拟天数必须为正整数")
    if not 0 < daily_load_factor <= 1:
        raise ValueError("日负荷率应在 (0, 1] 内")
    if not 0 <= peak_valley_ratio <= 1:
        raise ValueError("峰谷差率应在 [0, 1] 内")
    if len(month_factors) != 12:
        raise ValueError("月系数必须包含12项")
    ```

    若产品允许其他粒度，应至少要求点数为正整数且可精确映射到分钟，并检查所有数值有限。

  - **P1｜`month_str` 固定为 2025-01。** 365 天数据被标记为 1 月，若直接传给按月电价或容量分析，会导致全年使用错误月份策略。建议增加 `start_date` 并按真实日期拆分月度数据。
  - **P1｜班制说明与实际边界不一致。** 双班制说明为 6～22 点，实际仅在 `<5` 或 `>23` 时衰减；商业及单班也存在边界是否包含端点的问题。应明确班制时间表，而不是混用注释和条件。
  - **P2｜噪声可能破坏峰谷值、最大需量和行业特性。** 当前所有行业都默认使用平均功率 5% 的独立噪声。对于电解铝等低波动行业，随机噪声可能比模板峰谷差本身还大。
  - **P2｜默认模板描述冲突。** 文档称 `None` 使用电解铝，实际使用电子制造。未知行业也会静默回退电子制造，容易使用户误以为选定模板生效。
- 优化建议：
  - 将曲线生成拆为形态生成、峰谷映射、平均功率校准、日历缩放、噪声、光伏六个步骤。
  - 光伏使用 `净负荷=原始负荷-光伏出力`，方向正确，应保留负值以支持返送分析。
  - 24/48/96 点时间标签现有计算在完整等分网格下正确。
  - 日期系数和光伏月系数可通过 NumPy 广播批量生成。
  - 保留现有 `RandomState` 的 seed 可复现行为，避免优化时无意改变已有回归样本。
  - 在结果中增加生成后实际均值、负荷率、峰谷差率，方便验证输入目标与输出偏差。

### services/pvfeedback.py

- 判定：❌ 有 bug
- 依据：`pv_feedback()` 采用负功率绝对值计算返送电量，先乘倍率再统计，方向正确；主要问题在 `_dt_weights()` 对非法时间、重复点、不完整网格及端点的处理。
- 问题：
  - **P0｜非法时间可能制造几十倍的虚假返送电量。** `_parse_min()` 失败返回 9999，除以 60 后约为 166.65 小时。本模块没有像 `spaces.py` 那样检查非法时刻。

    排序后非法点落到最后，`dt[-1]` 可能变成约 143 小时。若该点为 -100 kW，仅一个无效点就可能多算约 14300 kWh。

    应在计算权重前严格检查：

    ```python
    minutes = np.asarray(
        [_parse_min(t) for t in time_labels],
        dtype=float,
    )

    if minutes.size != arr.shape[1]:
        raise ValueError("时间标签与负荷列数不一致")

    if (
        not np.isfinite(minutes).all()
        or np.any(minutes < 0)
        or np.any(minutes > 1440)
    ):
        raise ValueError("存在非法采样时刻")
    ```

  - **P1｜时间标签长度检查发生在排序之后，可能静默丢列。** 标签少于数据列且恰好乱序时，`arr[:, _idx]` 会先裁掉未被索引的列，随后长度检查反而通过。必须在排序之前检查。
  - **P1｜`_dt_weights()` 的端点总时长并不总是正确。** 文档称两个积分方法整段总量相同，但这只在部分特定网格下成立。

    | 时间序列 | 当前权重总和 | 预期覆盖 |
    |---|---:|---:|
    | 00:00～23:45，96 点 | 24h | 24h |
    | 00:15～24:00，96 点 | 24h | 24h |
    | 00:00～24:00，97 点 | 24.25h | 24h |
    | 00:00～08:00，33 点 | 8.25h | 8h |

    所以文档中“整段总量相同”的结论不能普遍成立，应区分区间数据和瞬时采样数据。

  - **P1｜缺点会使相邻点自动承担缺失时长。** 缺少一小时数据时，算法可能把缺失部分全部分配给两侧负荷，造成无法察觉的高估或低估。
  - **P1｜NaN 被当作无返送，Inf 会污染统计。** `row < 0` 对 NaN 返回 False，全 NaN 数据可被报告成没有返送；`-inf` 则可能得到无限电量。建议区分无返送和数据不可用。
  - **P1｜倍率允许负值、NaN、Inf。** 负倍率会将正常用电翻转成返送；如果确实需要电流方向修正，应单独提供方向参数，而不是复用计量倍率。
  - **P2｜单个采样点返回零电量，但可能有非零最大返送功率。** 当前 `n==1` 的 `dt` 为 0，建议明确为覆盖不足，或要求提供已知采样间隔。
- 优化建议：
  - 时间只解析一次，排序后的小时数组直接传给权重函数。
  - 归一后的完整等间隔区间数据可直接使用 `dt=24/n_points`，但不能对缺点数据基于剩余点数重新均分全天。
  - 对确认有效的数据进行向量化：

    ```python
    feedback = np.maximum(-arr, 0.0)
    daily_energy = feedback @ dt
    daily_peak = feedback.max(axis=1)
    ```

  - 返送电量与可吸收充电空间是不同业务指标，但同一计量数据的时间含义应一致。保留历史算法时建议明确标记为兼容口径。

### services/export.py

- 判定：❌ 有 bug
- 依据：`plot_group()` 的倍率判断、`export_midwide()` 的输出命名和 `generate_report()` 的结果关联存在不一致，可能造成图表与原始数据不符或导出覆盖。
- 问题：
  - **P1｜倍率为 0 时图表不会执行倍率变换。**

    ```python
    if multiplier and multiplier != 1.0:
    ```

    传入 `0` 时图表仍使用原负荷，而 `pv_feedback()` 会把数据乘为 0。应在公共入口统一校验倍率并明确 0 是否合法：

    ```python
    factor = float(multiplier)
    if not np.isfinite(factor) or factor <= 0:
        raise ValueError("倍率必须是有限正数")
    load = load * factor
    ```

  - **P1｜中间宽表会覆盖同名文件。** `export_midwide()` 仅按资产和月份命名，同资产同月不同 sheet、不同源文件可能覆盖。PNG 已经使用 `_reserve_output_path()`，XLSX 也应采用同样的原子占位或唯一命名机制。
  - **P1｜中间宽表和出图使用的倍率口径不一致。** 出图允许倍率，中间宽表直接输出原数组。若中间宽表定义为原始数据，这是合理的，但应标注为倍率前数据；若作为出图验算表，则应支持同一倍率。
  - **P1｜报告无法正确关联自动加后缀后的文件。** `plot_group()` 可能生成 `xxx_1.png`，而 `generate_report()` 仅与原始模板文件名全等比较。因此第二张同名图片可能显示 `?`，或者因模板碰撞关联到错误的源文件。建议出图时直接保留 `path → summary` 关系。
  - **P1｜CSV 输出文件名、宽表月份字段没有统一的输出路径约束。** 如果这些参数可由外部调用提供，应验证输出文件始终位于指定目录，并统一文件名清理规则。
  - **P2｜绘图失败后可能留下空占位文件。** `_reserve_output_path()` 成功后，若 `_plot_curves()` 抛错，当前服务层没有清理逻辑。应使用异常清理或临时文件完成后原子替换。
  - **P2｜CSV 和 Excel 对外部文本的单元格类型缺少控制。** 若导出内容包含用户提供的文本字段，建议保证其按普通文本写出，同时保留真正的负功率、负价格为数值类型。
- 优化建议：
  - `generate_report()` 当前对每个路径遍历所有 summaries，复杂度为 `O(文件数×分组数)`。使用实际导出结果映射可降至线性。
  - CSV 字段并集可用保序字典：

    ```python
    fields = list(dict.fromkeys(
        k for row in rows for k in row
    ))
    ```

  - 报告当前使用 HTML 转义，处理方向正确。
  - 建议报告附带倍率、数据单位、日期范围、有效天数及电价策略版本，使结果可追溯。

### services/timeline.py

- 判定：❌ 有 bug
- 依据：`unify_time_resolution()` 仅根据列数决定是否插值，没有验证实际时间轴一致性，也没有保证能量守恒；`np.interp()` 的缺失数据处理和原地修改会进一步影响测算。
- 问题：
  - **P0｜线性插值不能保证区间平均功率的电量守恒。** 以 24 点小时平均功率升采样为 96 点为例：

    - 00:00 对应 100 kW。
    - 01:00 及后续均为 0 kW。
    - 原始第一个小时电量为 100 kWh。

    当前线性插值结果为：

    ```text
    00:00  100
    00:15   75
    00:30   50
    00:45   25
    ```

    对应：

    \[
    (100+75+50+25)\times0.25=62.5\text{ kWh}
    \]

    在这个例子中，全天电量直接少了 37.5%。

    对完整、对齐、等间隔的区间平均功率，应使用保持功率的升采样：

    ```python
    old_points = arr.shape[1]
    if max_points % old_points != 0:
        raise ValueError("无法进行整数倍升采样")

    factor = max_points // old_points
    new_arr = np.repeat(arr, factor, axis=1)
    ```

    这只适用于时间区间已经正确对齐的平均功率。瞬时采样则仍可使用线性插值；非整倍数网格应使用区间交叠重采样。

  - **P0｜相同点数不等于相同时间轴。** 当前只要 `arr.shape[1] == max_points` 就跳过。

    以下两个数据集都为 96 点：

    - A：00:00～23:45。
    - B：00:15～24:00。

    它们可能分别是起点、终点标记，或者确实存在 15 分钟偏移。当前不会进行任何校验，可能使同一时段跨月错位。

  - **P1｜只选择点数最多的月份作为参考，未保证它是合法标准网格。** 97 点含双端点、错误重复列、额外异常时刻，可能成为所有月份的参考轴。应从确认过的采样口径构造标准网格。
  - **P1｜内部 NaN 没有被正确识别或处理。** 当前只对 `valid` 做过滤以取得首末有效值，实际传给 `np.interp()` 的仍是包含 NaN 的原始 `row`。内部缺失会传播到新网格。
  - **P1｜补齐边缘可能把真实缺失误当成有效负荷。** 例如用户仅上传 08:00～18:00 数据，当前有可能把 08:00 的值回填至午夜、18:00 的值补到日终，凭空生成长时间负荷。应限制边界填补最大跨度。
  - **P1｜非法、乱序和重复时刻没有处理。** `np.interp()` 要求输入横坐标递增，当前没有排序和严格单调校验，9999 分钟哨兵还可能进入插值。
  - **P1｜原地修改可能污染 `DataProvider` 缓存。** 如果 `monthly_data` 直接引用缓存返回的字典，第一次统一粒度后，后续原始数据查询也可能拿到修改后的数组。
  - **P2｜单点数据可能被扩展成全天恒定负荷。** 应区分“已知整日恒定功率”和“仅采集到一个有效点”，默认不能将后者视为前者。
- 优化建议：
  - 不以最大列数作为唯一标准，改为明确的 `target_grid`。
  - 为不同采样类型分别提供能量守恒重采样和瞬时曲线插值。
  - 原始数组、标准化数组分开保存，保留来源网格和插值标记。
  - 对重采样前后执行日用电量核对，并设置相对/绝对误差阈值。
  - 修复文档中 `compute_segmented_spaces` 使用 `np.nansum` 的过时描述，当前源码实际使用 `np.sum` 后整体归零。

### services/tariff_ledger.py

- 判定：⚠ 有疑点
- 依据：作为当前版本政策元数据查询工具基本可用，但 `lookup()` 不按年份选择政策，`usable` 和 `has_periods` 不能反映真实的测算可用性，`stale()` 存在输入边界问题。
- 问题：
  - **P1｜`lookup()` 的 year 仅用于输出，不参与政策匹配。** 查询 2023 年和 2026 年同一个月份会得到同一套时段。模块文档已注明只维护当前版，因此不是隐蔽实现错误，但 API 形态容易造成历史查询误解。建议返回：

    ```python
    {
        "requested_year": year,
        "policy_basis": "current_version",
        "historical_verified": False,
    }
    ```

    正式历史回算应支持政策生效时间区间。

  - **P1｜`usable=bool(months)` 过于宽松。** 西藏只录入部分月份，且丰水期只有充电方向，仍可能被标记为可用。应该分别提供：

    - `has_month_data`
    - `has_charge_periods`
    - `has_discharge_periods`
    - `usable_for_cycle`
    - `usable_for_pricing`
    - `coverage_complete`

  - **P1｜`has_periods=True` 不等于可以完成套利。** 同样，只有谷段、没有峰段时也会返回 True。调用方不能仅凭此字段启动容量或收益测算。
  - **P1｜`stale()` 可能因非法日期崩溃。** `today="非法日期"` 会被 `_as_date()` 转成 None，随后执行 `None - d`。传入 `datetime.datetime` 和 `datetime.date` 混合也可能报错。
  - **P1｜未来核验日期会被当作长期有效。** 若 `checked > today`，日期差为负，当前直接返回 False。应将未来核验日期标记为数据异常，而非已核验。
  - **P2｜月份先查询后转整数。** `lookup(..., "01")` 先执行 `periods_for()`，可能取得空列表，最终输出却显示 `month=1`。应先规范参数再查询。
- 优化建议：
  - `_as_date()` 显式处理字符串、`date`、`datetime`，非法日期给出明确错误。
  - `max_age_days` 应校验为非负整数。
  - 台账增加生效日期、失效日期、适用用户类型、证据等级、复核状态等机器可读字段。
  - `stale` 只反映复核时间，不应作为政策是否仍有效的唯一判断依据。

### services/tasks.py

- 判定：❌ 有 bug
- 依据：`TaskStore` 使用锁保护内部列表的思路正确，但 `finish()`、`fail()` 的状态更新与事件写入不是原子操作，`get()` 和 `events_since()` 也会泄露内部可变对象。
- 问题：
  - **P1｜客户端可能永远收不到结束事件。** 当前 `finish()` 的顺序是：

    ```text
    获取锁 → 写 result → status=done → 释放锁
        → 再调用 emit("done")
    ```

    如果 WebSocket 在中间调用 `events_since()`，就可能取得“任务已结束，但没有 done 事件”的结果，从而提前退出。

    `fail()` 同样存在这个竞态。

    已使用 `RLock`，可以将事件写入放在同一锁内：

    ```python
    def finish(self, tid: str, result: dict) -> None:
        with self._lock:
            t = self._tasks.get(tid)
            if not t or t["status"] in ("done", "failed"):
                return

            t["result"] = result
            self.emit(tid, "done", result)
            t["status"] = "done"
            t["updated_at"] = time.time()
    ```

    `fail()` 应做同样处理。

  - **P1｜`get()` 返回内部字典引用，锁释放后可被任意修改。** 调用方可以直接改变 `status`、清空事件列表、修改结果，绕过任务状态管理。建议返回快照，并避免普通状态查询复制完整事件列表。
  - **P1｜事件 payload、result 共享调用方对象。** `emit()` 保存原始 payload 引用，后续如果调用方继续修改该字典，已发布的历史事件也会变化。应在写入时保存快照。
  - **P1｜缺少任务状态机。** 允许 `done→running`、`failed→done`、重复 finish 等状态覆盖。应限制合法迁移：

    ```text
    pending → running → done
                      → failed
    pending → failed
    ```

    同时终态应幂等，不能再接受普通进度更新。

  - **P2｜增量事件读取每次都扫描整个列表。** 当前：

    ```python
    [e for e in t["events"] if e["seq"] > seq]
    ```

    由于事件序号连续、从 1 开始且当前没有删除历史事件，可以直接：

    ```python
    evs = t["events"][max(0, seq):]
    ```

    再根据需要复制事件对象。

  - **P2｜TTL 清理不完整。** 只有创建任务时触发清理，且只清理终态任务。后台线程异常退出而没有调用 `fail()` 时，`running` 任务可能永久驻留。
  - **P2｜事件列表无上限。** 长时间任务或大量日志会持续增长内存。需要按任务设置日志数量或字节上限，并在截断时保留独立递增序号。
- 优化建议：
  - 将更新状态、写入事件、保存结果封装为单一事务方法。
  - 状态查询与事件查询分开，避免轮询时复制大量历史事件。
  - TTL、超时和耗时计算优先使用 `time.monotonic()`，展示时间继续使用 `time.time()`。
  - 增加任务心跳、异常兜底、终态幂等以及周期性清理。
  - 多进程部署时，当前内存任务表不会跨进程共享，应明确限制单进程运行或引入共享存储。

## 全局问题

### 1. P0｜缺少统一的数据契约，时间轴已经成为系统性风险

当前各模块对同一份负荷数据有不同假设：

| 模块 | 时间处理方式 |
|---|---|
| `timegrid.py` | 解析到分钟，部分非法时刻可通过 |
| `spaces.py` | 闭端点切片、梯形权重、边界补齐 |
| `pvfeedback.py` | 首尾完整间隔、中间平均间隔 |
| `timeline.py` | 按最高点数线性插值 |
| `provider.py` | 按日期、时刻透视，取重复时刻均值 |
| `loadsim.py` | 从 00:00 开始的等间隔点 |

**核心问题不是某一种积分方式一定错误，而是系统根本不知道输入点代表什么。**

建议统一建立负荷数据结构：

```python
@dataclass
class LoadDataset:
    power_kw: np.ndarray
    dates: list
    minutes: np.ndarray
    interval_minutes: int
    sample_kind: str      # interval_start / interval_end / instant
    valid_mask: np.ndarray
    multiplier: float = 1.0
    multiplier_applied: bool = False
```

至少建立以下强制契约：

- 功率统一为 kW，能量统一为 kWh。
- 24、48、96 点分别对应 60、30、15 分钟。
- 明确起点标记、终点标记、瞬时采样。
- 时间必须严格递增，不得重复。
- 缺失值不能默认为真实零功率。
- 24:00 作为日终边界，不得未经业务规则直接丢失或跨月重复。
- 重采样必须保留原始时间轴和数据质量标记。

### 2. P0｜空间、可用容量、安装容量、实际吞吐量混用风险很高

当前代码实际计算的主要是**负荷曲线的几何空间**，不是完整的储能设备选型和可执行运行方案。

建议统一以下定义。

设：

- \(L_t\)：净负荷，正值购电、负值返送，kW。
- \(P_c,P_d\)：交流侧充电、放电功率，均为非负数。
- \(P_{\mathrm{lim}}\)：允许的并网有功功率上限，kW。
- \(E_{\mathrm{nom}}\)：电池额定安装容量，kWh。
- \(DOD\)：允许使用的电池容量比例。
- \(\eta_c,\eta_d\)：单向充放电效率。

**并网功率：**

\[
P_{\mathrm{grid},t}=L_t+P_{c,t}-P_{d,t}
\]

这意味着：

- 充电增加并网负荷。
- 放电减少并网负荷。
- 光伏返送已经体现为负净负荷。

**交流侧充电空间：**

\[
E_c=\sum_t\max(P_{\mathrm{lim}}-L_t,0)\Delta t
\]

**不允许储能主动返送时的交流侧放电空间：**

\[
E_d=\sum_t\max(L_t,0)\Delta t
\]

如果存在额定功率限制，则应逐点限制功率后再积分。

**单次循环、以电池内部可用能量为基准时：**

\[
E_{\mathrm{usable,max}}
=
\min\left(
\eta_c E_c,\frac{E_d}{\eta_d}
\right)
\]

对应能够完成该循环的额定容量上界：

\[
E_{\mathrm{nom,max}}
=
\frac{
\min(\eta_c E_c,E_d/\eta_d)
}{DOD}
\]

而理想情况下可实际对外放出的交流侧电量上界为：

\[
E_{\mathrm{out,max}}
=
\min(E_c\eta_c\eta_d,E_d)
\]

上述公式仍未引入完整的多时段 SOC 约束。

**不能简单把充电空间、放电空间、DOD、系统效率全部相乘或全部相除。** 必须先确定每个量位于交流侧还是电池侧。

### 3. P0｜尚未形成完整的储能运行可行性模型

当前模块没有看到以下约束的完整实现：

\[
SOC_{t+1}
=
SOC_t+\eta_c P_{c,t}\Delta t
-\frac{P_{d,t}\Delta t}{\eta_d}
\]

并且需要：

\[
SOC_{\min}\le SOC_t\le SOC_{\max}
\]

\[
0\le P_{c,t}\le P_{c,\max}
\]

\[
0\le P_{d,t}\le P_{d,\max}
\]

\[
P_{c,t}P_{d,t}=0
\]

还应明确：

- 初始 SOC。
- 期末 SOC 是否恢复。
- 是否允许跨日储能。
- 是否允许储能反送电网。
- 是否允许谷电与光伏混合充电。
- 设备倍率和额定功率限制。

当前 `daily_throughput_series()` 可以继续作为快速筛选的**理想日空间上限**，但不建议直接标注为“实际每日可放电量”或用于正式收益承诺。

### 4. P1｜需量、容量、爬坡、倍率需要分开定义

需要特别区分以下概念：

| 名称 | 单位 | 正确含义 |
|---|---|---|
| 最大需量 | kW | 规定需量计量窗口内的最大平均有功功率 |
| 变压器容量 | kVA | 视在功率容量 |
| 并网有功功率限制 | kW | 允许从电网获取的有功功率上限 |
| 储能额定功率 | kW | PCS 或系统充放电功率上限 |
| 储能额定容量 | kWh | 电池额定能量 |
| 储能倍率 | C | 额定功率与额定能量的比值，量纲为 h⁻¹ |
| 计量倍率 | 无量纲 | 电表一次侧/二次侧换算系数 |
| 爬坡率 | kW/min | 功率随时间变化的限制 |

当前 `billing.get("value")` 未体现单位和计费类型。

若输入的是变压器容量，例如 1000 kVA，不能无条件当作 1000 kW 使用。至少需要考虑功率因数，或在可获取无功数据时使用：

\[
P_{\max,t}=\sqrt{S_{\max}^2-Q_t^2}
\]

储能功率倍率则为：

\[
C_{\mathrm{rate}}=\frac{P_{\mathrm{rated}}}{E_{\mathrm{nom}}}
\]

例如 1000 kW / 2000 kWh = 0.5C，不能用计量倍率替代。

此外，24 点或 48 点负荷不能通过简单升采样恢复真实的 15 分钟最大需量。报告应标注原始粒度，避免把估计值当作真实计费需量。

### 5. P1｜分时策略不等于套利收益，实际电价和负电价尚无完整实现

已提供的 `tou.py` 主要负责时段及比价推导，`provider.py` 实际负责负荷加载，没有看到完整的价格序列、账单计算或现金流模型。

若按单位交流侧充电电量计算，简化套利毛利为：

\[
\pi_{\mathrm{per\ input\ kWh}}
=
p_d\eta_c\eta_d-p_c
\]

其中：

- \(p_c\)：充电购电价格，元/kWh。
- \(p_d\)：放电所避免的购电价格，元/kWh。

考虑循环损耗成本后，还应减去相同能量基准下的折损费用。

应避免采用：

```python
profit = (peak_price - valley_price) * capacity
```

作为完整储能收益模型。

尤其是：

- 谷价为 0：不能做峰谷价比除法。
- 谷价为负：充电可能产生收益。
- 峰价为负：放电减少负价购电，反而可能降低收益。
- 光伏充电：充电机会成本可能是放弃的上网电价，而不是谷电价。
- 尖峰、深谷：需要实际价格及适用日期。
- 需量收益：应单独根据储能前后的计费需量差额计算，不能重复计入电量套利。

建议经济性计算优先使用价格差和实际现金流，不依赖价格比值。

### 6. P1｜缺失值、真实零值、无配置、无有效数据没有统一语义

当前系统至少存在以下不同含义的 0：

| 场景 | 当前可能得到 | 正确语义 |
|---|---:|---|
| 负荷真实为零 | 0 | 有效数据 |
| 没有充电空间 | 0 | 有效计算结果 |
| 非本方向占位段 | 0 | 不参与计算 |
| 数据缺失 | 0 | 不可用或估计值 |
| 没有配置容量线 | 0 | 缺少计算参数 |
| 所有时间标签非法 | 0 | 输入错误 |
| 目标天数不足 | 0 或最大值 | 目标不可满足 |
| 没有电价政策 | 空列表 | 政策数据缺失 |

这是容量推荐结果容易“看起来合理，实际上错误”的主要原因。

建议统一返回状态：

```python
{
    "status": "ok",
    "value_kwh": 800.0,
    "valid_days": 28,
    "total_days": 31,
    "coverage_ratio": 0.967,
    "warnings": [],
    "estimated": False,
}
```

并定义 `invalid_input`、`insufficient_data`、`missing_policy`、`not_applicable` 等状态。数值为 0 只表示经有效计算后结果确实为 0。

### 7. P1｜建议建立跨模块数值回归测试，而不仅是单函数测试

建议至少纳入以下验收样例：

| 测试 | 输入 | 期望结果 |
|---|---|---|
| 全天能量 | 恒定 100 kW，24/48/96 点 | 均为 2400 kWh |
| 充电空间 | 负荷 200 kW，容量线 500 kW，8h | 2400 kWh |
| 放电空间 | 正负荷 300 kW，4h | 1200 kWh |
| 光伏返送 | -100 kW，持续 6h | 600 kWh |
| 功率约束 | 返送 100 kW，额定 50 kW，6h | 300 kWh |
| 跨午夜 | 22→6，恒定 100 kW | 800 kWh |
| 仅到午夜 | 22→0，恒定 100 kW | 200 kWh，无额外零段 |
| 容量反推 | `[10,20,30,40,50]`，满足 4 天 | 20 kWh |
| 重复容量 | `[10,20,20,30]`，满足 3 天 | 20 kWh |
| 天数不足 | 30 个有效日，要求 330 天 | 明确不可满足 |
| 占位段 | 充 `[100,0]`、放 `[0,80]`，按方向标记 | 80 kWh |
| 真实零段 | 真实充电段 100、0，真实放电段 80 | 瓶颈容量为 0 |
| 缓存分组 | 同文件 A/B 资产、1/2 月 | 四组数据分别正确 |
| 采样重排 | 时间乱序后同步重排功率 | 能量不变 |
| 重采样 | 24→48→96 点区间平均功率 | 全天电量守恒 |
| 非法时间 | `08:60`、`24:15`、非法字符串 | 拒绝或明确告警 |
| 月末边界 | 1 月 31 日 24:00 | 按配置归属且只计一次 |
| NaN | 单点缺失、整日缺失、整月缺失 | 不伪装成真实零空间 |
| 倍率 | 同一负荷倍率从 1 改为 2 | 计量功率、返送电量同比变化 |
| 预览对账 | 同一负荷、策略、参数 | 曲线回积等于正式表格 |
| 任务结束 | 并发查询任务终态 | 结束事件和终态同时可见 |

以上结论基于所提供源码的静态审查及可直接推导的数值反例，未执行仓库测试；`core/ingest.py`、绘图实现、API 调用链和地方政策原文未提供，因此对应上游转换、最终效率应用及政策真实性仍需单独验证。

## 最值得改的 Top 5（按收益）

| 排名 | 优先级 | 改动 | 主要收益 | 预计改造成本 |
|---:|---|---|---|---|
| 1 | P0 | 修复 `DataProvider._group_key()`，加入月份、资产及完整映射维度 | 消除跨月、跨资产串数据，保护所有下游测算 | 很低 |
| 2 | P0 | 使用时段方向过滤占位段，修复容量汇总和目标天数不足 | 消除恒为 0、真实零段被删除、天数不足反而推荐最大容量 | 低至中 |
| 3 | P0 | 统一时间轴和采样语义，实现能量守恒重采样及积分 | 同时修复 24/48/96 点、跨午夜、返送量、时段空间和月度比较 | 中至高 |
| 4 | P0 | 建立公共数据质量校验，统一 NaN、Inf、非法时间和缺点处理 | 消除整段归零、虚假巨额返送、缺失数据伪装成有效结果 | 中 |
| 5 | P1 | 明确交流侧空间、电池侧容量、效率、DOD、SOC 和实际吞吐量的计算边界，并核验省级策略数据 | 使容量建议和后续套利收益具备物理可解释性与业务可信度 | 中至高 |

**优先顺序建议：先保证数据取对，再保证时间算对，再保证容量口径对，最后做收益与设备可行性。前四项完成之前，不建议将当前结果直接作为正式储能投资测算或设备选型依据。**