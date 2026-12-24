## A. 结论：这是原逻辑的 bug，而且存在真实数据误判风险

**建议定性为 Ultra v3.2.10 遗留的格式识别缺陷，优先级 P1，应该修复。**

这不是 fixture 构造不合理，也不是 Pro Max 重构引入的问题，而是原始算法存在两个判定条件过于宽松、叠加后产生的误判。

### A1. 根因分析

| 判定环节 | 原逻辑 | 实际问题 |
|---|---|---|
| 时刻列判定 | `_parse_min` 的有效比例 ≥ 80% | 普通负荷数值可能恰好符合 HHMM 编码 |
| 日期列判定 | `pd.to_datetime(c)` 不抛异常 | 纯时刻字符串也能被解析为日期时间 |
| 格式优先级 | 转置宽表判定成功后直接覆盖已有结果 | 之前正确识别的日期列和宽表映射丢失 |
| 候选列数量 | 扫描前 20 列 | 增加了数值列碰巧满足时刻条件的机会 |
| 日期列数量 | 只需找到 2 个日期列 | 96 个纯时刻列名几乎必然满足这个条件 |

本质上，原算法混淆了两个概念：

- **可以解析成时刻** ≠ **这一列的语义是时刻**。
- **可以解析成 datetime** ≠ **这个列名包含日期信息**。

其中第二点是此次误判最直接、也最适合最小化修复的地方。

### A2. 对 fixture 的误判过程复盘

按你提供的源码，执行路径如下：

```text
cols = ['日期', '00:00', '00:15', ..., '23:45']

time_idx = 0
    time_col = '日期'
    日期值不能正常作为时刻解析
    → 跳过

time_idx = 1
    time_col = '00:00'
    sample = [0, 1000, 2000]

    0    → 00:00 → 0
    1000 → 10:00 → 600
    2000 → 20:00 → 1200

    valid_ratio = 3 / 3 = 1.0
    → 通过时刻列判定

    检查后续列名：
        pd.to_datetime('00:15') → 成功
        pd.to_datetime('00:30') → 成功
        ...
        pd.to_datetime('23:45') → 成功

    len(date_cols) = 95
    → 远大于要求的 2

    返回 transpose=True
    → 覆盖原本正确的宽表识别结果
```

因此，在你实测的解析环境下，这个 fixture 的误判是**确定性的，而不是偶发性的**。

另外有一个值得注意的细节：按照你贴出的调用处代码，覆盖后的内部结果应该是：

```python
{
    'date_col': '00:15',
    'time_col': '00:00',
    'load_col': ['00:15', '00:30', ..., '23:45'],
    'format_type': 'wide_transposed',
    'transpose': True,
}
```

而不是 `load_col='日期'`。如果 UI 最终显示 `load=日期`，说明调用处之后可能还有一次映射转换、默认值回填或控件赋值。建议顺手检查，但这不影响本次根因判断。

### A3. 对真实数据的误判概率

**风险不可忽略，尤其是短时间跨度、整数负荷、负荷相对平稳的宽表。**

影响风险的主要因素：

| 数据特征 | 风险 | 原因 |
|---|---|---|
| 只有 1～5 天的数据 | 高 | 样本少，容易整列碰巧符合时刻规则 |
| 负荷集中在 1000～1059 kW | 高 | 整数值可被解释为 10:00～10:59 |
| 负荷集中在 2000～2059 kW | 高 | 整数值可被解释为 20:00～20:59 |
| 负荷大量为 0 | 高 | 已实测 `'0'` 可被解析为有效时刻 |
| 多日同一时刻负荷较稳定 | 较高 | 某一列可能持续落在有效 HHMM 数值区间 |
| 负荷包含大量小数 | 取决于实现 | 取决于规范化函数如何处理小数形式 |
| 负荷分布较广、样本天数较多 | 通常较低 | 单列有效比例达到 80% 的机会通常减少 |
| 列名全部为 `HH:MM` | 放大风险 | 在当前 pandas 环境中，日期列判定几乎没有过滤作用 |

还可以用一个简化模型理解扫描前 20 列带来的风险放大。

设单个负荷值碰巧被解析为有效时刻的概率为 `p`，对于 3 行数据，因为要求有效比例 ≥ 80%，必须 3 行全部有效。

假设各个值独立，则单列误判概率为：

```text
q = p³
```

第一列是日期，剩下最多有 19 个负荷列参与时刻候选扫描，因此至少一列通过的概率为：

```text
P = 1 - (1 - p³)¹⁹
```

| 假设单值有效概率 p | 单列通过概率 | 19 列至少一列通过概率 |
|---:|---:|---:|
| 10% | 0.1% | 1.9% |
| 20% | 0.8% | 14.2% |
| 30% | 2.7% | 40.6% |
| 40% | 6.4% | 71.5% |
| 50% | 12.5% | 92.1% |

这只是说明风险放大机制的理论示例，不是实际生产误判率。真实负荷存在显著的跨天、跨时刻相关性，不能直接套用独立分布假设；准确误判率需要基于真实历史文件回放统计。

但已经足以说明：**不能把它当成仅存在于人工 fixture 中的边缘问题。**

---

## B. 最小、安全的修复 patch

### B1. 推荐修复策略

**只修改 `_detect_transposed_wide` 内部的日期列判定，明确排除纯时刻列名。**

不要修改：

- `_parse_min`
- `_normalize_time_column_name`
- `_smart_classify_columns_basic` 的判定顺序
- `valid_ratio >= 0.8`
- `scan_limit`
- accumulated 的优先级
- 原有日期字符串解析及 `_extract_ym` 兜底逻辑

理由是这些函数和规则可能被其他格式共用，扩大修改范围会引入不必要的回归风险。

此次修复只需要确立一条明确的语义约束：

> 纯时刻列名不包含日期信息，因此不能作为转置宽表的日期列候选。

### B2. 直接替换后的完整函数

文件：

```text
pro_max/analysis/ultra_ingest_extra.py
```

确保文件顶部已有：

```python
import re
```

然后完整替换 `_detect_transposed_wide`：

```python
def _detect_transposed_wide(df: 'pd.DataFrame', cols, max_sample=100):
    """
    检测转置宽表：时刻在行，日期在列。

    修复：
    pd.to_datetime('00:15') 等纯时刻字符串也可能解析成功，
    导致普通宽表的时刻列名被误认为日期列。

    在日期列候选判定前排除纯时刻列名，避免将普通宽表
    误识别成转置宽表。
    """
    if len(cols) < 3:
        return None

    sample = df.head(max_sample)
    scan_limit = min(20, len(cols))

    for time_idx in range(scan_limit):
        time_col = cols[time_idx]
        time_vals = sample[time_col].dropna().apply(
            lambda x: _parse_min(_normalize_time_column_name(str(x)))
        )

        if len(time_vals) == 0:
            continue

        valid_ratio = (time_vals != INVALID_MINUTES).mean()

        if valid_ratio >= 0.8:
            date_cols = []

            for c in cols[time_idx + 1:]:

                # FIX: 纯时刻列名不包含日期信息。
                # pd.to_datetime('00:15') 可能自动补入当天日期，
                # 不能仅凭解析成功就将其视为日期列。
                # 同时跳过后续 _extract_ym 兜底判定。
                if re.fullmatch(
                    r'\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?',
                    str(c).strip()
                ):
                    continue

                try:
                    _get_pd().to_datetime(c, errors='raise')
                    date_cols.append(c)
                    continue
                except Exception:
                    pass

                top_vals = sample[c].dropna().head(5)

                try:
                    if _get_pd().api.types.is_numeric_dtype(top_vals):
                        continue
                except Exception:
                    pass

                if top_vals.apply(_extract_ym).notna().any():
                    date_cols.append(c)

            if len(date_cols) >= 2:
                return {
                    'date_cols': date_cols,
                    'time_col': time_col,
                    'transpose': True,
                }

    return None
```

### B3. 实际核心变更（最小 diff）

如果希望保持与 Ultra 原源码尽可能一致，实际上只需要新增以下一处判断：

```diff
         if valid_ratio >= 0.8:
             date_cols = []
             for c in cols[time_idx+1:]:
+                # FIX: 纯时刻列名不是日期列，避免普通宽表误识别为转置宽表
+                if re.fullmatch(
+                    r'\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?',
+                    str(c).strip()
+                ):
+                    continue
                 try:
                     _get_pd().to_datetime(c, errors='raise')
                     date_cols.append(c)
                     continue
```

这就是推荐合入的实际变更。

### B4. 为什么使用这个正则

```python
r'\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?'
```

它匹配纯时刻形态，而不是尝试判定这个时刻是否合法。

| 列名 | 是否排除 | 说明 |
|---|---|---|
| `'00:00'` | 是 | 标准时刻 |
| `'0:00'` | 是 | 单位小时 |
| `'00:15'` | 是 | 15 分钟点位 |
| `'23:45'` | 是 | 标准时刻 |
| `'24:00'` | 是 | 电力数据常见日末点位 |
| `'08:00:00'` | 是 | 含秒 |
| `'08:00:00.000'` | 是 | 含毫秒 |
| `' 08:00 '` | 是 | 首尾空格 |
| `'2026-07-01'` | 否 | 继续走原日期判定 |
| `'2026/07/01'` | 否 | 继续走原日期判定 |
| `'2026-07-01 00:00:00'` | 否 | 包含完整日期 |
| `pd.Timestamp('2026-07-01')` | 否 | 保留原来的 Timestamp 支持 |
| `'20260701'` | 否 | 保留原来的紧凑日期支持 |
| `'2026年7月1日'` | 否 | 保留原来的日期及兜底判定 |
| `'1000'` | 否 | 不改变原来的纯数字列名处理规则 |

使用 `re.fullmatch` 而不是 `re.search` 很重要。

否则：

```python
'2026-07-01 00:00:00'
```

也有可能因为包含时刻部分而被误排除，从而破坏合法的转置宽表。

另外，这个正则刻意不严格限制小时、分钟的数值范围。即使是 `'25:00'`，它虽然不是合法时刻，但同样没有日期信息，没有理由拿它当日期列候选。

### B5. 修复后，哪个判断挡住了此次误判

仍然使用原 fixture：

```text
time_col = '00:00'

time_vals = [0, 600, 1200]
valid_ratio = 1.0

→ 仍然通过时刻候选判定
```

但进入日期列扫描后：

```text
'00:15' → re.fullmatch 成功 → continue
'00:30' → re.fullmatch 成功 → continue
'00:45' → re.fullmatch 成功 → continue
...
'23:45' → re.fullmatch 成功 → continue

date_cols = []

len(date_cols) >= 2
→ False
```

其余候选时刻列也一样，最终：

```python
_detect_transposed_wide(...) is None
```

调用处：

```python
if trans:
```

不再进入，原先已经识别正确的宽表结果得到保留：

```python
{
    'format_type': 'wide',
    'date_col': '日期',
    'load_col': ['00:00', '00:15', ..., '23:45'],
}
```

**无需修改调用处，也无需调整格式识别的优先级。**

### B6. 为什么不推荐其他修复方案

| 备选方案 | 是否推荐 | 原因 |
|---|---|---|
| 排除纯时刻列名作为日期列 | **推荐** | 直接修复根因，修改范围最小 |
| 如果已经有 `date_col` 就不检测转置 | 不推荐 | 真正转置宽表也可能被初步分类器赋予 `date_col` |
| 禁止纯数字值作为时刻 | 不推荐 | 会破坏合法的 HHMM 数字编码转置宽表 |
| 将有效比例从 80% 提升到 95% | 不推荐 | 当前 fixture 是 100%，仍然会误判 |
| 要求至少 4 行或 10 行 | 不推荐 | 会破坏合法的小样本转置宽表 |
| 要求时刻必须递增且等间隔 | 不推荐作为本次修复 | 可能破坏缺点、乱序、不规则时间间隔数据 |
| 限制只能第一列作为时刻列 | 不推荐 | 转置表前面可能存在序号、表号、设备编号等字段 |
| 修改 `_parse_min` | 不推荐 | 属于共享基础解析函数，回归影响范围大 |
| 日期列必须严格匹配 `YYYY-MM-DD` | 不推荐 | 会破坏原有其他日期字符串格式的支持 |

需要说明的是，本 patch 是针对**冒号分隔的纯时刻列名**的最小修复，不声称消除所有可能的转置宽表误判。纯数字时间列名、特殊时刻字符串等其他形态如果以后有真实误判样本，建议单独立项处理，而不是在本次补丁中扩大规则。

---

## C. 建议增加 5 条回归单测

建议同时覆盖底层 `_detect_transposed_wide` 和上层 `_smart_classify_columns_basic` 两个层次。

底层验证检测器不再误报，上层验证最终格式映射确实正确。

### C1. 测试矩阵

| 编号 | 测试输入 | `_detect_transposed_wide` 期望 | 最终智能识别期望 |
|---|---|---|---|
| T1 | 3 天 × 96 点普通宽表，原始 fixture | `None` | `wide`，日期列为 `日期`，96 个负荷列 |
| T2 | 96 个时刻 × 3 个日期的真正转置宽表 | 返回 `transpose=True` | `wide_transposed`，日期列正确 |
| T3 | 使用 HHMM 纯数字时刻值的真正转置宽表 | 返回 `transpose=True` | `wide_transposed`，保留数字时刻兼容性 |
| T4 | 日期、时间、负荷三列长表 | `None` | `long`，三列映射正确 |
| T5 | 原有已确认可识别的累计示数表 | 在主分类流程中不应被转置检测覆盖 | 保持原有 `accumulated` 识别结果 |

### C2. 可直接运行的底层 pytest 测试代码

建议新增：

```text
tests/test_transposed_wide_detection.py
```

```python
import pandas as pd

from pro_max.analysis.ultra_ingest_extra import (
    _detect_transposed_wide,
)


def _time_points():
    return [
        f"{minute // 60:02d}:{minute % 60:02d}"
        for minute in range(0, 24 * 60, 15)
    ]


def _detect(df):
    return _detect_transposed_wide(
        df,
        list(df.columns),
        max_sample=100,
    )


def test_normal_wide_not_detected_as_transposed():
    """
    T1: 回归测试。

    负荷值 0、1000、2000 恰好可以被解释为时刻，
    但 HH:MM 列名不能被解释成日期列。
    """
    points = _time_points()

    df = pd.DataFrame(
        [
            [f"2026-07-{day + 1:02d}"]
            + [day * 1000 + point for point in range(96)]
            for day in range(3)
        ],
        columns=["日期"] + points,
    )

    assert df.shape == (3, 97)

    result = _detect(df)

    assert result is None


def test_real_transposed_wide():
    """
    T2: 真正的转置宽表。

    第一列为字符串时刻，其余列名为日期。
    """
    points = _time_points()

    dates = [
        "2026-07-01",
        "2026-07-02",
        "2026-07-03",
    ]

    df = pd.DataFrame({
        "时刻": points,
        dates[0]: list(range(96)),
        dates[1]: list(range(1000, 1096)),
        dates[2]: list(range(2000, 2096)),
    })

    result = _detect(df)

    assert result is not None
    assert result["transpose"] is True
    assert result["time_col"] == "时刻"
    assert result["date_cols"] == dates


def test_transposed_wide_numeric_hhmm():
    """
    T3: 保留原有 HHMM 数字时刻兼容性。

    防止通过禁止数字时刻的方式错误修复 T1。
    """
    dates = [
        "2026-07-01",
        "2026-07-02",
    ]

    df = pd.DataFrame({
        "时刻": [
            1000, 1015, 1030, 1045,
            1100, 1115, 1130, 1145,
        ],
        dates[0]: [
            3200, 3210, 3220, 3230,
            3240, 3250, 3260, 3270,
        ],
        dates[1]: [
            4200, 4210, 4220, 4230,
            4240, 4250, 4260, 4270,
        ],
    })

    result = _detect(df)

    assert result is not None
    assert result["transpose"] is True
    assert result["time_col"] == "时刻"
    assert result["date_cols"] == dates


def test_long_table_not_detected_as_transposed():
    """
    T4: 标准长表不应被误识别为转置宽表。
    """
    points = _time_points()

    df = pd.DataFrame({
        "日期": ["2026-07-01"] * 96,
        "时间": points,
        "负荷": list(range(1000, 1096)),
    })

    result = _detect(df)

    assert result is None
```

以上四条测试只依赖你已经给出的 `_detect_transposed_wide` 函数签名。

运行：

```bash
pytest -q tests/test_transposed_wide_detection.py
```

其中 T1 是本次最关键的红绿回归测试：

```text
原始逻辑：FAIL（在你实测的 pandas 环境下）
修复逻辑：PASS
```

T2、T3、T4 则是防止修复过度的兼容性测试。

### C3. T5：累计示数表的测试方法

累计示数表应该测试**上层分类入口**，而不是要求底层 `_detect_transposed_wide` 单独识别示数表。

因为现有源码明确规定了：

```python
if not _classify_check_accumulated(...):
    trans = _detect_transposed_wide(...)
```

这意味着 accumulated 对转置检测具有优先权。

建议使用项目中已经能够正确识别的 accumulated fixture，不重新猜测累计示数算法所依赖的字段名、最小样本量和增长规则。

输入形态例如：

| 日期 | 时间 | 电表示数 |
|---|---|---:|
| 2026-07-01 | 00:00 | 10000.0 |
| 2026-07-01 | 00:15 | 10002.5 |
| 2026-07-01 | 00:30 | 10005.1 |
| 2026-07-01 | 00:45 | 10007.8 |
| … | … | … |

期望：

```python
assert result["format_type"] == "accumulated"
assert not result.get("transpose", False)
```

如果你们的现有测试入口已经封装了智能识别调用，建议再加一个 `monkeypatch`，直接验证不会进入转置检测：

```python
import pro_max.analysis.ultra_ingest_extra as ingest


def test_accumulated_has_priority(monkeypatch):
    # 使用项目中已验证的累计示数 fixture
    df = make_accumulated()

    def unexpected_transposed_detection(*args, **kwargs):
        raise AssertionError(
            "累计示数表已识别成功，不应继续调用转置宽表检测"
        )

    monkeypatch.setattr(
        ingest,
        "_detect_transposed_wide",
        unexpected_transposed_detection,
    )

    # 替换为项目现有的智能识别测试入口
    result = classify_dataframe(df)

    assert result["format_type"] == "accumulated"
    assert not result.get("transpose", False)
```

这里的 `make_accumulated()` 和 `classify_dataframe()` 是项目测试适配点；由于没有提供完整的分类入口签名及累计示数 fixture 名称，不建议凭空构造调用参数。

### C4. 建议在现有 E2E 中强化 T1 的断言

除了检测格式，还要验证映射完整性，防止以后出现“格式对了，但列映射错了”的回归。

```python
expected_load_cols = [
    f"{minute // 60:02d}:{minute % 60:02d}"
    for minute in range(0, 24 * 60, 15)
]

assert result["format_type"] == "wide"
assert result["date_col"] == "日期"

assert not result.get("transpose", False)

assert len(result["load_col"]) == 96
assert list(result["load_col"]) == expected_load_cols
assert "日期" not in result["load_col"]
```

如果 E2E 已经进入 ingest 后的标准化数据阶段，还建议断言：

```text
总点数 = 3 × 96 = 288
第 1 天首点 = 0
第 1 天末点 = 95
第 2 天首点 = 1000
第 2 天末点 = 1095
第 3 天首点 = 2000
第 3 天末点 = 2095
```

这样可以同时防止数据转置错误、日期错位、首列丢失和点位顺序错误。

---

## D. 已修复两处缺陷复核

### D1. `ultra_ingest_extra.py` 补充 `import re`

**结论：修复正确，可以合入。** 原来引用 `re.match`、`re.findall` 却未导入 `re`，属于确定性的缺失依赖缺陷；如果外围存在宽泛的 `except Exception`，还可能表现为静默识别失败而不是直接报错。

### D2. `_plot_single_worker` 使用原子文件占位

**结论：核心修复正确，`O_CREAT | O_EXCL` 解决了原来 `exists → 写入` 的 TOCTOU 竞态问题，可以合入；建议再修正非重名异常被误报为重名冲突，以及显式指定普通文件权限这两个细节。**

当前代码：

```python
except OSError:
    break
```

会把以下异常全部错误解释成“文件名冲突已达上限”：

- 输出目录不存在；
- 输出目录权限不足；
- 磁盘空间不足；
- 路径过长；
- 文件系统异常。

建议直接交给已有的外层异常处理器。

原子占位部分推荐替换为：

```python
outpath = os.path.join(out_dir, fname)

# 重名自动加序号：原子占位，避免多进程竞争覆盖
base, ext = os.path.splitext(outpath)
reserved = None

for counter in range(1000):
    cand = (
        outpath
        if counter == 0
        else f"{base}_{counter}{ext}"
    )

    try:
        fd = os.open(
            cand,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            0o666,
        )
    except FileExistsError:
        continue

    # 先记录占位文件，确保后续异常也能进入 finally 清理
    reserved_path = cand
    os.close(fd)

    reserved = cand
    break

if reserved is None:
    return False, "文件名冲突已达上限，无法生成: " + outpath

outpath = reserved
```

其余成功和失败清理逻辑保持原样：

```python
if success:
    reserved_path = None
    return True, outpath

return False, "绘图函数返回失败"
```

```python
except Exception as e:
    return False, _translate_error(type(e), str(e))

finally:
    if reserved_path:
        with suppress(Exception):
            os.remove(reserved_path)
```

前提是实际绘图函数直接写入已经占位的 `outpath`，不会因为文件已存在而再次改名或拒绝覆盖自己的占位文件。

---

## 最终审查结论

| 编号 | 问题 | 审查结论 | 建议 |
|---|---|---|---|
| P1 | 普通宽表误识别为转置宽表 | 确认原算法缺陷 | 增加纯时刻列名排除判断 |
| D1 | 缺失 `import re` | 修复正确 | 直接合入 |
| D2 | 多进程绘图重名覆盖 | 核心修复正确 | 合入并完善非冲突异常处理 |

**本次 ingest 推荐只增加一处 `re.fullmatch(...): continue` 判断，不调整任何共享解析函数、识别阈值或分类优先级。**

这符合 Pro Max 从 Ultra 重构迁移时应遵循的原则：修复已经证实的错误行为，最大限度保留原有格式兼容性，不借机重写整套智能识别算法。