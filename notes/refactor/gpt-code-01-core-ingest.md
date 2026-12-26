下面按**价值 / 回归风险**排序，给出 8 条可以独立落地的补丁。优先处理会导致**负荷曲线错误、累计示数误算、数据静默丢失**的问题，其次处理性能和健壮性。

审查基于你贴出的源码静态分析，未实际运行仓库的 1332 条测试及 Fusion/Ultra 对拍脚本。行号按贴出的源码估算，**以函数名和旧代码原文作为精确替换锚点**。

所有补丁均保持公开函数签名、返回结构、模块依赖方向不变，不调整转置宽表 → 普通宽表 → 长表的识别优先级。

## 一、改动总览

| 排名 | 编号 | 问题 | 性质 | 收益 | 回归风险 |
|---|---|---|---|---|---|
| 1 | ING-01 | `10:24:00` 被误识别成次日零点 | 正确性修复 | 极高 | 低 |
| 2 | ING-02 | `timestamp` 因包含 `amp` 被选为负荷列 | 自动识别修复 | 极高 | 低 |
| 3 | ING-03 | 文本型累计示数按字符串求最小值 | 正确性修复 | 极高 | 低 |
| 4 | ING-04 | 多资产累计示数共用跨天标记 | 正确性修复 | 极高 | 低 |
| 5 | ING-05 | 单列时间戳累计表被送进宽表分支 | 链路修复 | 极高 | 中低 |
| 6 | ING-06 | 宽表扫描逐行重复解析、排序全部时刻列 | 性能优化 | 高 | 极低 |
| 7 | ING-07 | 全 NaN / Inf 宽表产生虚假有效月份 | 正确性修复 | 高 | 低 |
| 8 | ING-08 | 扫描中途取消仍可能返回部分结果或原始示数 | 健壮性修复 | 高 | 低 |

---

# 【ING-01】修复 `24:00` 子串误匹配，避免正常时间被改成次日零点

**优先级：P0｜类型：Bug 修复｜建议立即合入**

### 【为什么】

位置：`_to_dt()`，约 L790–810。

当前判断：

```python
series.astype(str).str.contains(r'24:00', na=False)
```

这里匹配的是**任意位置的子串**，而不是小时字段。

例如带秒的真实采集数据：

| 输入 | 当前处理结果 | 正确结果 |
|---|---|---|
| `2026-07-01 10:24:00` | 07-02 00:00 | 07-01 10:24 |
| `2026-07-01 00:24:00` | 07-02 00:00 | 07-01 00:24 |
| `2026-07-31 23:24:00` | 08-01 00:00 | 07-31 23:24 |
| `2026-07-01 24:00` | 07-02 00:00 | 不变 |
| `2026-07-01 24:00:00` | 07-02 00:00 | 不变 |

对于一分钟采样、时间带秒的文件，可能每天有 24 个正常采样点被错误移动到次日零点。

更严重的是，后续 `_scan_long_chunk` 会对同一分钟的数据聚合求均值，使错误进一步被隐藏。

### 【改动】

**旧代码 →**

```python
        mask_24 = series.astype(str).str.contains(r'24:00', na=False)
```

**新代码 →**

```python
        # ING-01: 只匹配完整的日末时刻，不能把 10:24:00 中的
        # 分钟:秒误认成小时:分钟。兼容 24:00、24:00:00、
        # 24:00:00.000 及尾部空白。
        mask_24 = series.astype(str).str.contains(
            r'(?<![\d:])24:00(?::00(?:\.0+)?)?\s*\Z',
            na=False,
        )
```

保留下面已有的日期提取、分隔符归一化、次日偏移逻辑，不动 K5 的年月归属策略。

### 【风险】

行为变化仅限于此前错误命中 `24:00` 子串的输入。

需特别检查 `core.timegrid.resolve_24h_ym()` 是否也用了相同的宽松匹配。如果有，该函数也需要单独修复，否则 `prev_day` 模式的年月归属仍可能错误。

**建议测试：**

```text
2026-07-31 10:24:00       → 2026-07-31 10:24
2026-07-31 23:24:00       → 2026-07-31 23:24
2026-07-31 24:00          → 2026-08-01 00:00
2026/7/31 24:00:00        → 2026-08-01 00:00
2026.7.31 24:00:00.000    → 2026-08-01 00:00
2026-07-31 24:00:30       → NaT
```

另外用完整的 1440 点分钟级序列验证：

- 解析后仍有 1440 个唯一时刻。
- 没有正常采样点被错误移动到次日。
- `auto` 和 `prev_day` 分别验证跨月行为。

---

# 【ING-02】禁止 `timestamp` 因命中弱关键词 `amp` 被识别为负荷列

**优先级：P0｜类型：Bug 修复｜建议立即合入**

### 【为什么】

位置：`_smart_classify_columns()`，约 L1020–1070。

当前弱负荷关键词：

```python
load_kw_weak = ['无功','电流','电压','amp']
```

判断方式是子串包含。

但：

```python
'amp' in 'timestamp'
```

结果是 `True`。

这与后续「弱负荷候选优先于累计列兜底」的逻辑组合后，会产生一个很隐蔽的错误。

例如：

```python
cols = ['timestamp', '总电量']
```

当前识别过程：

```text
timestamp
    → date_col
    → time_col
    → load_col_fallback（因为包含 amp）

总电量
    → accumulated_col
    → accumulated_hint = True

最终：
    load_col = timestamp
```

本应对总电量进行差分，结果却选中了时间戳列。

这种情况下，累计列识别本身没有失败，真正失败的是负荷列兜底顺序。

### 【改动】

只排除明确的 `timestamp` 误命中，不调整现有中英文负荷关键词的整体权重。

**旧代码 →**

```python
        elif any(k in cl for k in load_kw_weak) and not result.get('load_col'):
            result.setdefault('load_col_fallback', c)
```

**新代码 →**

```python
        elif (not result.get('load_col')
              and any(k in cl for k in load_kw_weak)
              and not ('timestamp' in cl
                       and not any(k in cl for k in ('无功', '电流', '电压')))):
            # ING-02: timestamp 含有子串 amp，但不是电流列。
            # 否则会抢在 accumulated_col 之前成为负荷兜底列。
            result.setdefault('load_col_fallback', c)
```

归一化后的 `Time_Stamp`、`Time-Stamp`、`TIME STAMP` 同样受到保护。

不修改：

- `load_kw_strong`
- `accumulated_kw`
- 强弱负荷候选优先级
- N9 无功/电流/电压候补机制
- I8 明确功率列不判累计的机制

### 【风险】

如果存在类似 `timestamp_amp` 的真实电流列名，且没有其他电流标识，该列将不再被视为弱负荷候选。

这是针对历史子串误判的有限行为变化。

**建议测试：**

| 列名 | 期望 `load_col` |
|---|---|
| `['timestamp', '总电量']` | `总电量` |
| `['Time_Stamp', '累计示数']` | `累计示数` |
| `['timestamp', 'Power']` | `Power` |
| `['timestamp', 'Amp']` | `Amp` |
| `['timestamp', 'A相电流']` | `A相电流` |
| `['时间戳', '无功功率', '正向有功功率']` | `正向有功功率` |
| `['timestamp']` | 不产生 `load_col` |

---

# 【ING-03】累计示数的日最小值必须基于数值列计算，而非原始字符串列

**优先级：P0｜类型：Bug 修复｜建议立即合入**

### 【为什么】

位置：`_convert_accumulated_to_power()`，约 L340–355。

当前先做了数值转换：

```python
load_num = pd.to_numeric(df[load_col], errors='coerce')
```

但随后计算每日最小值时，却重新使用了原始列：

```python
daily_min = df.groupby('__date__')[load_col].transform('min')
```

当 Excel、CSV 的累计示数被存成文本时：

```python
['9', '10', '100', '200']
```

按字符串排序：

```python
min(['9', '10', '100', '200'])
# '10'
```

按数值排序：

```python
min([9, 10, 100, 200])
# 9
```

此外，后面的判断：

```python
daily_min > load_num.median() * 0.3
```

可能直接变成：

```python
'10' > 15.0
```

触发 `TypeError`，导致整张累计示数表转换失败。

这是典型的**已经完成正确的类型转换，但后续没有使用转换结果**。

### 【改动 A：每日最小值复用数值序列】

**旧代码 →**

```python
        load_num = pd.to_numeric(df[load_col], errors='coerce')
        df['__date__'] = df['__ts__'].dt.date
        daily_min = df.groupby('__date__')[load_col].transform('min')
```

**新代码 →**

```python
        load_num = pd.to_numeric(df[load_col], errors='coerce')
        df['__date__'] = df['__ts__'].dt.date
        # ING-03: 必须按数值求最小值，文本型示数不能按字典序比较。
        daily_min = load_num.groupby(df['__date__']).transform('min')
```

### 【改动 B：删除循环内重复的时间差计算】

同一函数约 L395–405。

`delta_hours` 在上方已经计算过一次，两次计算之间 `times` 没有发生任何变化。

**旧代码 →**

```python
            raw_diff = loads.diff().shift(-1)
            delta_hours = times.diff().dt.total_seconds() / 3600.0
            delta_hours_shifted = delta_hours.shift(-1)
```

**新代码 →**

```python
            raw_diff = loads.diff().shift(-1)
            delta_hours_shifted = delta_hours.shift(-1)
```

这里不建议顺手把 `_first`、`_last` 全部替换为数值序列的 `groupby.first()/last()`。

因为对于首尾含有非法文本的数据：

```python
pd.to_numeric(group.first(), errors='coerce')
```

与：

```python
pd.to_numeric(series, errors='coerce').groupby(...).first()
```

语义并不完全一致：后者可能跳过转换后产生的 NaN，改变跨天回落判据。为了控制对拍差异，本批只修明确错误。

### 【风险】

正常数值型示数的输出应保持一致。

预期变化：

- 文本型合法数字不再因为类型比较而报错。
- 混合文本中的非法值在计算每日最低示数时按 NaN 处理。
- 不修改日重置判断的 `0.3`、`0.5` 阈值。

**建议测试：**

同一份累计曲线分别构造：

```python
[0, 5, 10, 15]
['0', '5', '10', '15']
['0', '5.0', '10.0', '15']
```

间隔均为 15 分钟，三组应得到相同结果：

```python
[20.0, 20.0, 20.0]
```

额外回归：

- 两天日重置示数。
- 日初基准非零的日累计表。
- 月度累计不回落表仍触发 `accumulated_error`。
- 单日累计表。
- 首尾含非法文本的示数表。

---

# 【ING-04】多资产累计示数必须在资产组内计算跨天边界

**优先级：P0｜类型：Bug 修复｜建议立即合入**

### 【为什么】

位置：`_convert_accumulated_to_power()`，约 L370–435。

当前逻辑顺序：

```text
全表按时间排序
    ↓
全表计算 __crossday__
    ↓
按资产分组
    ↓
资产组内计算示数差分
    ↓
使用全表跨天标记清除伪功率
```

问题是：**差分和跨天标记使用了不同的分组边界**。

例如：

| 时间 | 资产 | 累计示数 |
|---|---|---:|
| 07-01 23:45 | A | 100 |
| 07-01 23:45 | B | 200 |
| 07-02 00:00 | A | 0 |
| 07-02 00:00 | B | 0 |

全表的 `shift(-1)` 只会将其中一个资产的最后采样点标记为跨天。

另一个资产的跨天差分可能得到：

```python
(0 - 100) / 0.25
# -400 kW
```

虽然现有负跳变检查可能拦截这种情况，但它依赖中位数和阈值，并不能保证拦住所有跨天错误。

尤其是小量程表、稀疏数据和不同基准示数表。

### 【改动 A：删除全局跨天标记】

**旧代码 →**

```python
        # v2.3.3fix(I7): 标记跨天边界——日重置表 23:45→次日 00:00 的回落是正常现象。
        # shift(-1)：示数差归属到「起始时间」，所以跨天回落落在当天最后一个点上。
        df['__crossday__'] = df['__date__'].ne(df['__date__'].shift(-1))
        df = df.drop(columns=['__date__'])
```

**新代码 →**

```python
        # ING-04: 保留日期列到资产组内计算跨天边界。
        # 全表 shift(-1) 只能标记跨天前最后一条记录，
        # 多资产交错时会漏掉其他资产的日末采样点。
```

### 【改动 B：在资产组内计算跨天标记】

**旧代码 →**

```python
            if '__crossday__' in grp.columns:
                _cross = grp['__crossday__'].fillna(False).astype(bool)
                if _cross.any():
                    power[_cross] = np.nan
```

**新代码 →**

```python
            # v2.3.3fix(I7) + ING-04:
            # 差分和跨天判定必须使用相同资产、相同排序。
            # shift(-1) 保持差值归属于起始时间的既有约定。
            _dates = grp['__date__']
            _cross = _dates.ne(_dates.shift(-1))
            if _cross.any():
                power[_cross] = np.nan
```

### 【改动 C：同步清理临时日期列】

**旧代码 →**

```python
        df = df.drop(columns=['__ts__', '__crossday__'], errors='ignore')
```

**新代码 →**

```python
        df = df.drop(columns=['__ts__', '__date__', '__crossday__'], errors='ignore')
```

这三处需要一起合入。

### 【风险】

单资产结果应当保持一致。

多资产结果可能减少此前错误保留下来的日末伪差值。这属于明确的 Bug 修复，因为日重置示数的跨天差分没有物理意义。

**最重要的回归判据：分组等价性。**

对任意两个独立的日重置资产 A、B，应有：

```text
转换(A、B 混合表)
    ==
转换(A 单独表) + 转换(B 单独表)
```

比较时按资产及时间排序。

还要覆盖：

- 两个资产采样时间完全相同。
- 两个资产采样时间错开。
- A 有 96 个点，B 只有 48 个点。
- A 缺失最后一个时间点。
- 两个资产日初基准不同。
- 单资产原有 I7、I4、I5、I9 用例。

**边界说明：**本补丁只修正跨天标记，不改动上游全表级的月累计/日重置判别。不同资产混放日累计与月累计时，仍需后续定义拒绝策略，不能靠这条补丁宣称已经完整支持。

---

# 【ING-05】修复单列时间戳累计示数表的识别、路由和转换链路

**优先级：P0｜类型：Bug 修复｜建议联动合入**

### 【为什么】

涉及三个位置：

- `_detect_accumulated_pattern()`，约 L285–300。
- `_convert_accumulated_to_power()`，约 L330–340。
- `_mapping_is_long_shape()`，约 L1410。

这是一个跨函数契约不一致的问题。

`_smart_classify_columns` 明确允许：

```python
date_col == time_col
```

例如：

```python
['采集时间', '总电量']
```

自动识别结果可能是：

```python
{
    'date_col': '采集时间',
    'time_col': '采集时间',
    'load_col': '总电量',
    'format_type': 'accumulated',
}
```

但现有链路存在三处问题。

#### 问题一：路由错误

```python
return bool(tc) and tc != mapping.get('date_col') and not mapping.get('transpose')
```

同一个时间戳列会被判定为非长表，直接进入 `_scan_wide_chunk()`。

此时 `load_col` 是字符串：

```python
'总电量'
```

宽表分支却会执行：

```python
[c for c in load_cols if c in df.columns]
```

实际迭代的是：

```python
['总', '电', '量']
```

整表可能被直接跳过。

#### 问题二：累计检测重复拼接时间戳

```text
2026-07-01 00:15:00 2026-07-01 00:15:00
```

#### 问题三：正式转换同样重复拼接

导致大量 `NaT` 或解析结果不可靠。

而普通长表解析 `_parse_long_to_standard()` 已经正确处理了：

```python
if time_col and time_col != date_col:
```

累计链路应当遵循相同契约。

### 【改动 A：修复累计表路由】

**旧代码 →**

```python
def _mapping_is_long_shape(mapping):
    """判断 accumulated 映射的实际结构是长表还是宽表（同 Ultra）。"""
    tc = mapping.get('time_col')
    return bool(tc) and tc != mapping.get('date_col') and not mapping.get('transpose')
```

**新代码 →**

```python
def _mapping_is_long_shape(mapping):
    """判断 accumulated 映射的实际结构是长表还是宽表（同 Ultra）。"""
    tc = mapping.get('time_col')
    if not tc or mapping.get('transpose'):
        return False
    if tc != mapping.get('date_col'):
        return True
    # ING-05: 日期与时刻共用一个完整时间戳列时，
    # 单个负荷列仍是长表；多时刻负荷列仍走宽表。
    return isinstance(mapping.get('load_col'), str)
```

### 【改动 B：累计模式检测禁止重复拼接】

**旧代码 →**

```python
            if time_col and time_col in sub.columns:
                sub['__ts__'] = pd.to_datetime(
                    sub[date_col].astype(str) + ' ' + sub[time_col].astype(str),
                    errors='coerce'
                )
```

**新代码 →**

```python
            if time_col and time_col != date_col and time_col in sub.columns:
                sub['__ts__'] = pd.to_datetime(
                    sub[date_col].astype(str) + ' ' + sub[time_col].astype(str),
                    errors='coerce'
                )
```

### 【改动 C：正式转换禁止重复拼接】

**旧代码 →**

```python
        dt_series = df[date_col].astype(str)
        if time_col:
            dt_series = dt_series + ' ' + df[time_col].astype(str)
        df['__ts__'] = pd.to_datetime(dt_series, errors='coerce')
```

**新代码 →**

```python
        dt_series = df[date_col].astype(str)
        if time_col and time_col != date_col:
            dt_series = dt_series + ' ' + df[time_col].astype(str)
        df['__ts__'] = pd.to_datetime(dt_series, errors='coerce')
```

此处刻意没有顺手把 `pd.to_datetime()` 替换成 `_to_dt()`。

虽然复用统一日期解析器有价值，但会同时改变无年份日期、中文日期、`24:00` 的累计差分行为，扩大对拍变化范围，不应混在本次路由修复中。

### 【风险】

这是八条中需要重点对拍的一条，因为 `_mapping_is_long_shape` 在 `__all__` 中，可能被其他模块直接调用。

建议锁定以下真值表：

| date_col | time_col | load_col | transpose | 期望长表 |
|---|---|---|---|---|
| 日期 | 时间 | 示数 | False | True |
| 采集时间 | 采集时间 | 示数 | False | True |
| 日期 | None | `[00:00, 00:15]` | False | False |
| 日期 | 日期 | `[00:00, 00:15]` | False | False |
| 日期 | 时间 | 示数 | True | False |
| 日期 | None | 示数 | False | False，保持旧行为 |

增加一条真实链路测试：

```python
df = pd.DataFrame({
    '采集时间': [
        '2026-07-01 00:00',
        '2026-07-01 00:15',
        '2026-07-01 00:30',
    ],
    '总电量': [0, 10, 25],
})
```

期望累计功率：

```python
[40.0, 60.0]
```

并验证：

```text
_smart_classify_columns
    → _mapping_is_long_shape
    → _scan_file_worker
    → _parse_long_to_standard
    → _convert_accumulated_to_power
```

完整链路不能返回 `no_valid_rows`。

---

# 【ING-06】将宽表时刻列识别与排序移出逐行循环

**优先级：P1｜类型：纯性能优化｜建议立即合入**

### 【为什么】

位置：`_scan_wide_chunk()`，约 L1200–1260。

当前在每一行都做：

```python
vcols = _valid_time_cols(row.index)
```

而 `_valid_time_cols()` 内部涉及：

- 判断是否为点序号列。
- 正则匹配数字列名。
- 全角及时间列名归一化。
- `_parse_min()`。
- 时刻排序。

但对于同一个 `ldf`：

```python
row.index
```

就是：

```python
ldf.columns
```

它不会随行变化。

假设：

```text
100 个资产
365 天
96 个采样点
```

就有 36500 行，每行重新解析同一套 96 个时刻列。

也就是约：

```text
3,504,000 次时刻列访问
36,500 次相同排序
```

这还没有计算正则、字符串归一化和 `_is_point_sequence` 的成本。

原本列识别部分复杂度约为：

```text
O(R × C log C)
```

完全可以降为：

```text
O(C log C)
```

整张表的数据读取和统计仍然是 `O(R × C)`，不宣称把整个扫描变成常数复杂度。

### 【改动 A：循环前计算一次时刻列与文件兜底资产】

**旧代码 →**

```python
    for idx, ym in yms.items():
        if cancel_event and cancel_event.is_set():
            return
```

**新代码 →**

```python
    # ING-06: 同一张表的时刻列及排序不随行变化。
    # 必须在转置/累计差分完成后识别，避免复用转换前列名。
    vcols = _valid_time_cols(ldf.columns)
    _file_asset = None

    for idx, ym in yms.items():
        if cancel_event and cancel_event.is_set():
            return
```

### 【改动 B：复用时刻列与兜底资产】

**旧代码 →**

```python
        if raw_vals is not None:
            asset_val = _normalize_asset(raw_vals[idx], fallback=_extract_asset_from_name(fp, sheet))
        else:
            asset_val = _extract_asset_from_name(fp, sheet)

        row = ldf.loc[idx] if not mapping.get('transpose') else ldf.iloc[idx]
        vcols = _valid_time_cols(row.index)
        if not vcols:
```

**新代码 →**

```python
        if _file_asset is None:
            _file_asset = _extract_asset_from_name(fp, sheet)
        if raw_vals is not None:
            asset_val = _normalize_asset(raw_vals[idx], fallback=_file_asset)
        else:
            asset_val = _file_asset

        row = ldf.loc[idx] if not mapping.get('transpose') else ldf.iloc[idx]
        if not vcols:
```

这里将文件名解析延迟到第一条合法月份记录，避免无有效月份的表格执行原本不会执行的文件名提取。

特意没有直接使用传入的 `fallback`，因为从现有代码无法证明该参数与 `_extract_asset_from_name(fp, sheet)` 的语义始终一致。贸然替换可能破坏 K2 资产归属。

### 【风险】

正常输入的统计输出应当逐字段完全一致：

```text
date_count
time_points
min_val
max_val
dates
yearless_samples
dropped_rows
asset_value
```

需要覆盖：

- 普通宽表。
- 转置宽表。
- 宽表累计差分后少一个时刻列。
- 1..96 点序号列。
- 非连续列名。
- 无效月份混合表。
- 全表没有有效时刻列。

**建议增加调用次数测试，而不是只看耗时：**

```python
with patch(
    'core.ingest._valid_time_cols',
    wraps=_valid_time_cols,
) as spy:
    _scan_wide_chunk(
        fp, sheet, mapping, df, fallback, stats
    )
    assert spy.call_count == 1
```

这样 CI 即使机器负载变化，也能稳定防止性能回退。

---

# 【ING-07】剔除全 NaN / 全 Inf 的宽表行，防止生成虚假月份和无穷极值

**优先级：P1｜类型：Bug 修复｜建议合入**

### 【为什么】

位置：`_scan_wide_chunk()`，约 L1250–1300。

当前只检查：

```python
if arr.size == 0:
```

但：

```python
arr = np.array([np.nan, np.nan, np.nan])
```

它的：

```python
arr.size
# 3
```

因此整行空负荷仍会进入月份统计。

随后：

```python
np.nanmin(arr)
np.nanmax(arr)
```

会产生：

```text
RuntimeWarning: All-NaN slice encountered
```

同时初始值：

```python
'min_val': np.inf
'max_val': -np.inf
```

有可能原样保留下来。

最终得到类似：

```python
{
    'month_str': '2026-07',
    'date_count': 31,
    'min_val': float('inf'),
    'max_val': float('-inf'),
}
```

这会导致：

- 空月份被认作有效月份。
- 缺失日期统计不真实。
- QML 坐标轴范围异常。
- 严格 JSON 序列化失败。
- Excel/CSV 中的 `inf` 误成为最大负荷。

与长表的 `dropna(subset=['__dt__', '__load__'])` 也不对称。

### 【改动 A：只保留有限数值参与统计】

**旧代码 →**

```python
        arr = row[vcols].values
        if arr.size == 0:
            monthly_stats['__dropped__'] = monthly_stats.get('__dropped__', 0) + 1
            continue
```

**新代码 →**

```python
        # ING-07: 有时刻列不等于有有效负荷。
        # 显式转换兼容 pandas nullable 数值列及 pd.NA。
        arr = row[vcols].to_numpy(dtype=np.float64, na_value=np.nan)
        arr = arr[np.isfinite(arr)]
        if arr.size == 0:
            monthly_stats['__dropped__'] = monthly_stats.get('__dropped__', 0) + 1
            continue
```

### 【改动 B：有限数组不再重复执行 NaN 判断】

**旧代码 →**

```python
        monthly_stats[key]['min_val'] = min(monthly_stats[key]['min_val'], np.nanmin(arr))
        monthly_stats[key]['max_val'] = max(monthly_stats[key]['max_val'], np.nanmax(arr))
```

**新代码 →**

```python
        monthly_stats[key]['min_val'] = min(monthly_stats[key]['min_val'], arr.min())
        monthly_stats[key]['max_val'] = max(monthly_stats[key]['max_val'], arr.max())
```

这里刻意保留：

```python
monthly_stats[key]['time_set'].update(vcols)
```

不改为只记录有值的时刻列。

因为现有 `time_points` 表示的是表格时间网格规模，若改为非空采样数，会影响前端对 96 点、288 点表的识别，属于另外一项产品语义变化。

### 【风险】

这是明确的统计口径修复：

> 一行至少存在一个有限负荷值，才算有效日期。

因此，以下表格的对拍结果**应该发生变化**：

| 行内容 | 旧行为 | 新行为 |
|---|---|---|
| `[NaN, NaN]` | 计入日期 | 丢弃 |
| `[Inf, NaN]` | 可能出现无穷极值 | 丢弃 |
| `[0, 0]` | 有效 | 有效 |
| `[10, NaN]` | 有效 | 有效 |
| `[-5, 20]` | 有效 | 有效 |
| `[10, Inf]` | 最大值 Inf | 最大值 10 |

注意：显式转成 `float64` 会使大于 `2**53` 的整数失去精确表示。正常工商业功率范围不会接近该值，但如果仓库使用超大整数做边界对拍，需要单独验证。

**建议测试：**

- 整月 31 行全部 NaN，应返回 `no_valid_rows`。
- 某天全 NaN，其他日期正常，`date_count` 减一。
- 真实零负荷日必须保留。
- 含负功率的储能充放电曲线必须保留。
- `pd.Float64Dtype()` 和 `pd.NA`。
- 转置宽表全空日期列。
- 用 `pytest -W error` 验证不再触发 `All-NaN slice`。

---

# 【ING-08】取消扫描时禁止返回原始累计示数或半成品统计结果

**优先级：P1｜类型：健壮性修复｜建议合入**

### 【为什么】

涉及：

- `_convert_accumulated_to_power()`，约 L380。
- `_scan_file_worker()`，约 L1420–1460。

当前有两个独立的取消漏洞。

#### 漏洞一：累计转换取消时直接返回尚未转换的 df

```python
if cancel_event and cancel_event.is_set():
    return df
```

这时：

- 可能尚未转换任何资产。
- `new_load` 可能只填充了部分资产。
- `df[load_col]` 仍是原始累计示数。
- `df` 可能仍包含 `__ts__`、`__date__` 等临时列。

但调用者 `_parse_long_to_standard()` 只检查：

```python
df.attrs.get('accumulated_error')
```

取消不是错误，所以它可能继续把原始示数作为普通功率处理。

这与 P1-8「不能把转换失败后的原始示数当成功率」的防线相冲突。

#### 漏洞二：worker 只在进入扫描前检查一次取消状态

内部 `_scan_wide_chunk()`、`_scan_long_chunk()` 检测到取消后直接 `return`。

但 worker 在它们返回之后仍然会执行：

```python
dropped = monthly_stats.pop('__dropped__', 0)
```

随后可能：

- 返回 `no_valid_rows`。
- 返回已扫描一部分月份的 summaries。
- 让用户误以为整个文件已经完成扫描。

而 worker 已经具有明确的取消返回协议：

```python
{'cancelled': True}
```

应该统一使用。

### 【改动 A：累计转换取消时返回空结果，禁止泄漏原始示数】

**旧代码 →**

```python
        for _, grp in (df.groupby(group_cols) if group_cols else [((), df)]):
            if cancel_event and cancel_event.is_set():
                return df
            grp = grp.sort_values('__ts__')
```

**新代码 →**

```python
        for _, grp in (df.groupby(group_cols) if group_cols else [((), df)]):
            if cancel_event and cancel_event.is_set():
                # ING-08: 此时 load_col 仍是累计示数，禁止交给下游当成功率。
                return df.iloc[:0].drop(
                    columns=['__ts__', '__date__', '__crossday__'],
                    errors='ignore',
                )
            grp = grp.sort_values('__ts__')
```

返回空 DataFrame，保留正式业务列结构。

现有 `_parse_long_to_standard()` 已具备：

```python
if date_series.empty:
    return pd.DataFrame(), 1.0
```

因此无需新增异常类型或改变公开返回协议。

### 【改动 B：worker 在扫描结束后再次检查取消】

**旧代码 →**

```python
            _scan_long_chunk(fp, sheet, normative, df, fallback, monthly_stats, cancel_event)
        dropped = monthly_stats.pop('__dropped__', 0)
```

**新代码 →**

```python
            _scan_long_chunk(fp, sheet, normative, df, fallback, monthly_stats, cancel_event)
        # ING-08: 内层扫描可能因取消提前返回。
        # 禁止发布部分月份统计，也不能将取消误报为无有效数据。
        if cancel_event.is_set():
            return {'cancelled': True}
        dropped = monthly_stats.pop('__dropped__', 0)
```

注意新增判断必须与 `dropped` 同级，使长表和宽表都受到保护。

### 【改动 C：文件读取前也检查取消，避免继续读取排队的大文件】

**旧代码 →**

```python
    mapping = mapping_dict
    try:
        ext = os.path.splitext(fp)[1].lower()
        hrow = mapping.get('header_row', 0)
```

**新代码 →**

```python
    mapping = mapping_dict
    try:
        if cancel_event.is_set():
            return {'cancelled': True}
        ext = os.path.splitext(fp)[1].lower()
        hrow = mapping.get('header_row', 0)
```

保留已有的读取完成后取消检查。

这样覆盖：

```text
任务排队期间取消
    ↓
文件读取期间取消
    ↓
累计转换期间取消
    ↓
普通长表/宽表遍历期间取消
```

该补丁不声称能立即中断 `pd.read_excel()` 或正在执行的 `pd.read_csv()`；要实现真正的读取中断，需要另外设计分块读取和取消传播机制。

### 【风险】

仅改变 `cancel_event.is_set()` 为真时的输出。

正常扫描对拍应完全一致。

**建议测试：**

| 取消时机 | 期望结果 |
|---|---|
| worker 启动前 | `{'cancelled': True}`，不读取文件 |
| 读取完成后 | `{'cancelled': True}` |
| 宽表扫描第 10 行 | 不返回部分 summaries |
| 长表扫描第二个资产组 | 不返回第一个资产的部分结果 |
| 累计转换第二个资产组 | 不返回原始累计示数 |
| 正常扫描完成 | 与旧版一致 |

尤其建议用确定性的 mock，而不是在测试里 `sleep()`：

```python
def fake_scan(fp, sheet, mapping, df, fallback, stats, cancel_event):
    stats[('2026-07', 'A')] = {
        'date_count': 1,
        'min_val': 10,
        'max_val': 20,
        'time_set': {'00:00'},
    }
    cancel_event.set()
```

将其替换到 `_scan_wide_chunk`，然后验证 worker 最终返回取消协议，而非半成品结果。

---

# 二、建议合入顺序与对拍判据

不建议八条混成一个提交。按照你当前有历史版本对拍、1332 条 pytest 的情况，最好拆成四个可独立回滚的提交。

| Commit | 包含补丁 | 对拍要求 |
|---|---|---|
| `perf(ingest): cache wide time columns` | ING-06、ING-03B | 正常数据严格零差异 |
| `fix(ingest): guard timestamp parsing and classification` | ING-01、ING-02 | 仅允许明确错误时间戳及误分类样本变化 |
| `fix(ingest): correct accumulated meter conversion` | ING-03A、ING-04、ING-05 | 单资产标准示数零差异，新增异常样本按物理判据验证 |
| `fix(ingest): reject invalid rows and cancelled results` | ING-07、ING-08 | 有效数据零差异，空行和取消结果按新契约验证 |

## 三、对拍时必须锁定的历史不变量

这八条补丁均不应破坏以下已有机制：

| 历史保护 | 回归要求 |
|---|---|
| C1 | 无法识别的采样点不得被无提示丢弃 |
| N6 | 数值负荷列不能被当成日期列 |
| C9 | 时刻列唯一率、跨度判据不变 |
| J1 | 转置宽表识别优先级不变 |
| J2 | 无功率列时累计列仍可作为负荷列 |
| J4 | 日期、时间分列的累计长表仍走长表 |
| I3 / I5 | 月度累计保护逻辑与阈值不变 |
| I4 | 差分仍归属于起始时间 |
| I7 | 日重置表跨天差值必须置空 |
| I8 | 明确功率列不因单调性而误判累计 |
| I9 | 单日累计示数仍允许转换 |
| K2 | 扫描、加载的兜底资产来源一致 |
| K5 | `24:00` 物理时间与业务归月策略分离 |
| P2-8 | 长表重复分钟仍按均值聚合 |
| P2-15 | 点序号列仍使用 24 小时均分规则 |

**最值得先落地的是 ING-01、ING-04、ING-06。**前两条解决的是输出看起来正常、实际时间或功率已经错误的数据可信度问题；第三条则是在不改业务算法的前提下，直接消除宽表扫描中最明显的一组重复工作。