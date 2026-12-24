## 逐模块结论

### core/ingest.py

- 判定：❌ 有 bug
- 依据：文件读取、表型识别和长表解析的整体分层合理，已有不少针对真实数据的防御性修复。但 `_convert_accumulated_to_power`、`_wide_row_accumulated_to_power`、`_mapping_is_long_shape` 和 `_to_dt` 仍存在能够直接改变负荷数值、日期归属或时间位置的错误，且部分错误不会阻止后续出图。
- 问题（若无写「无」）：

  **一、文件读取、编码、列名与映射**

  - **P1｜`_read_file_full`：所谓分块读取仍然可能造成内存峰值过高。**

    所有 chunk 最终保存在 `chunks` 列表中，再执行 `pd.concat`。因此这只是分块解析，不是真正的流式处理；拼接时原始块与结果表可能同时驻留内存。

    几百列、几十万行的负荷表，特别是大量 object 列，会明显放大这个问题。

    建议：
    - 扫描阶段真正按块聚合，不保留全部 DataFrame。
    - 加载阶段使用 `usecols`，只读取映射需要的列。
    - 示数表跨块保留每个资产的上一条有效示数。
    - 如果允许乱序输入，不能直接对任意块独立差分，必须先保证按资产、时间有序。

  - **P1｜`_read_file_full`：C 引擎坏行被静默跳过，数据完整率失真。**

    `on_bad_lines='skip'` 会造成原始行数、有效行数、丢弃行数无法闭合。即使后续 `_parse_long_to_standard` 的丢弃率为 0，也不能说明文件完整。

    此外，分块路径中只有构造 `reader` 的操作处于回退保护内，迭代 `for chunk in reader` 时发生的编码或解析异常不会触发相同的回退。

    建议将读取失败、坏行、日期无效、数值无效分别计数。生产环境至少提供严格读取模式，财务测算或需量分析默认不允许静默跳行。

  - **P1｜`_scan_file_worker`：缓存键不包含解析参数。**

    当前缓存键：

    ```python
    (fp, sheet)
    ```

    同一文件修改表头行、分隔符或编码后，可能仍复用旧 DataFrame。扫描函数还直接重新探测 CSV 编码，没有使用映射中可能存在的用户指定编码。

    建议：

    ```python
    cache_key = (
        fp, sheet, hrow, delimiter, encoding,
        os.stat(fp).st_mtime_ns,
    )
    ```

    编码、分隔符、表头行必须同时作用于预览、识别、扫描和正式加载。

  - **P1｜`_resolve_col`、`_safe_get_col`、`_scan_wide_chunk`：列名归一化并未真正贯通。**

    长表已经使用 `_resolve_col`，但宽表仍大量使用：

    ```python
    c in df.columns
    df[date_col]
    df[asset_col]
    ```

    因此日期列可能通过 worker 的归一化检查，却在宽表实际取列时报 `KeyError`；资产列匹配失败还可能退回文件名，造成多个资产合并。

    `_resolve_col` 本身也没有显式 `.strip()`，是否能消除首尾空格依赖外部 `_normalize_fullwidth_chars` 的实现。

    建议统一构建列名索引，所有分支只解析一次：

    ```python
    import unicodedata

    def canonical_col(c):
        return unicodedata.normalize("NFKC", str(c)).strip()
    ```

    保留原始列名用于取值。归一化后出现多个同名列时，必须报告歧义，不能自动选第一列。

  - **P1｜`_safe_get_col`：重复列处理存在提前返回漏洞。**

    前两个精确匹配分支直接 `return df[...]`，绕过了后面的 `isinstance(series, pd.DataFrame)` 判断。

    当真实列名重复时，返回值可能是 DataFrame 而不是 Series，后续 `.str`、日期解析和数值转换均可能失败。

    此外，模糊匹配阈值即使提高到 0.85，也不能保证“1号进线有功功率”和“2号进线有功功率”不会串列。

    建议正式计算只允许精确或等价归一化匹配；模糊匹配只供映射界面推荐。

  - **P2｜`get_columns_fast`、`_safe_read_excel`：空表和读取失败的返回语义不统一。**

    只有表头时保留真实列名是正确的；但 Excel 读取失败仍返回虚构的十个列名，CSV 失败却返回空列表。

    `_safe_read_excel` 使用 `if nrows:`，导致传入 `nrows=0` 时反而读取完整文件。

    建议：

    ```python
    if nrows is not None:
        kwargs["nrows"] = nrows
    ```

    读取失败、真正空表、只有表头应分别返回明确状态，不生成不存在的列名。

  - **P2｜`_detect_enc`、`_detect_csv_delimiter`：编码探测与分隔符探测相互独立。**

    `_detect_csv_delimiter` 固定使用 UTF-8 解码，`_detect_enc` 又直接接受 chardet 的结果，可能出现 GB18030 文件被误判、表头乱码或分隔符错误。

    建议使用同一份二进制样本，先确认编码，再探测分隔符，并校验解析后的列数及表头可读性。不能仅凭“解码没有异常”判定编码正确。

  **二、表型识别与列分类**

  - **P0｜`_smart_classify_columns`：累计提示是整表级的，却作用到了单个负荷列。**

    例如：

    | 日期 | 时间 | 负荷 | 累计电量(kWh) |
    |---|---|---:|---:|
    | 2026-01-01 | 00:00 | 500 | 10000 |
    | 2026-01-01 | 00:15 | 520 | 10125 |

    `load_col` 会选择“负荷”，但“累计电量”又设置 `accumulated_hint=True`。

    由于后续 `_load_named_power` 只认“功率”和 `kw`，不认“负荷”，最终可能把原本正确的功率列判为累计示数并差分。

    在储能测算中，这会把真实负荷变成负荷变化率，属于量纲错误。

    建议把判断绑定到实际选中的列：

    ```python
    selected = result.get("load_col")
    selected_is_energy = (
        selected is not None
        and selected == result.get("accumulated_col")
    )

    if selected_is_energy and not selected_is_power:
        result["format_type"] = "accumulated"
    ```

    更重要的是，将每个候选列的物理量、单位、方向分别记录，避免整表共享一个累计标记。

  - **P0｜`_smart_classify_columns`：区间电量与累计示数被混为一类。**

    出现 `kWh`、电量、电能等关键词就可能判为累计示数。但是工商业抄表数据中至少存在三种不同物理量：

    | 数据类型 | 原始单位 | 转换成功率 |
    |---|---|---|
    | 平均/瞬时有功功率 | kW | 不差分 |
    | 区间电量 | kWh | \(P_i=E_i/\Delta t_i\) |
    | 累计示数 | kWh | \(P_i=(E_{i+1}-E_i)/\Delta t_i\) |

    例如 15 分钟区间电量连续为 `[25,25,25]`，真实平均功率为 `[100,100,100] kW`，如果按示数差分就会得到 0。

    建议增加独立字段：

    ```python
    quantity_type = (
        "power"               # 功率
        # "interval_energy"   # 区间电量
        # "register_energy"   # 累计示数
    )
    ```

    不能仅凭 `kWh` 自动决定是否差分。单位明确但语义不明确时，应要求确认。

  - **P1｜`_smart_classify_columns`：无功、电流、电压可能优先于真实有功电能。**

    当前先将 `load_col_fallback` 提升为正式负荷列，再考虑 `accumulated_col`。

    因此“电流 + 正向有功电能”这种表可能最终选择电流，再把它当成累计数据。

    另一个隐蔽问题是 `'amp' in 'timestamp'` 为真，英文时间戳列可能误命中弱负荷词。

    建议：
    - 明确按有功功率、有功电能、其他测量量分级。
    - `amp`、`id`、`pf` 等英文缩写使用完整词或单位边界匹配。
    - 电压、电流、无功、功率因数不能无提示地作为 kW 负荷输入。

  - **P1｜`_smart_classify_columns`：正反向、进口出口、净负荷方向没有建模。**

    “反向有功”被放入累计关键词，而“反向有功功率”又可能作为普通功率列。

    对带光伏、储能的企业，正向购电、反向上网以及并网点净负荷不能互换。建议增加：

    ```python
    direction = "import"  # export / net
    ```

    并明确净负荷符号约定，例如：

    \[
    P_{\mathrm{grid}}=P_{\mathrm{import}}-P_{\mathrm{export}}
    \]

    原始方向未经确认时，不应自动取绝对值或统一判负值为异常。

  - **P1｜`_detect_accumulated_pattern`：单调性只能作为弱证据，现有判据误判风险高。**

    以下数据都可能被误判为累计示数：

    - 工厂逐步开机形成的连续爬坡负荷。
    - 高于 1000 kW、绝大部分时间保持平稳的负荷。
    - 夜间大量零值、白天少量阶跃的曲线。
    - 长时间恒定、仅一次启动的设备。

    `non_neg_ratio` 把零差值也算作上升证据，`max > 1000` 又与物理量无关。

    此外，检测没有按资产分组，对多资产交错的长表不可靠。

    建议联合使用列名、单位、分资产的有效时间序列、正增量比例、下降幅度、跨日连续性，并返回置信度。数值模式不应直接覆盖明确的功率语义。

  - **P1｜`_detect_wide_matrix`：只保留最长非递减时间段，乱序宽表会静默丢列。**

    例如：

    ```text
    日期, 00:00, 00:15, 01:00, 00:30, 00:45
    ```

    当前只选择最长非递减子段，而不是识别全部合法时间列后排序。

    同时，某个时间列前 100 行全部为空，或非数值比例超过 10%，也会被排除，导致原始时间轴发生变化。

    建议：
    - 时间列身份主要由表头决定。
    - 数值有效率作为可信度辅助，不作为直接删除时间槽的依据。
    - 保留缺点列为 NaN。
    - 收集所有有效列后按分钟排序，并同步重排负荷矩阵。

    现有“先转置宽表、再普通宽表、最后长表”的顺序应保留。

  - **P1｜`_detect_transposed_wide`：100 行样本限制会漏判高频转置宽表。**

    对 288 点、5 分钟间隔的转置表：

    \[
    (100-1)\times5=495\text{ 分钟}
    \]

    小于当前要求的 720 分钟，所以真实的完整日表也会识别失败。1440 点分钟级数据更明显。

    另一个边界是：单日转置表只有一列日期数据，`len(date_cols)>=2` 会直接拒绝。

    建议抽取覆盖全表的代表样本，而不是只取前 100 行：

    ```python
    idx = np.unique(
        np.linspace(0, len(df) - 1, min(len(df), 100), dtype=int)
    )
    sample = df.iloc[idx]
    ```

    若上游读取样本本身只有前 200 行，也需要相应扩大时间候选列的探测范围。单日表可以通过更严格的时刻序列及日期表头校验单独支持。

  - **P1｜`_detect_transposed_wide`：日期列识别仍有误判通道。**

    数值 dtype 保护只作用于表头日期解析失败后的内容探测分支。对于数字型表头、数字字符串、日期外形的业务编号，以及 object 类型的数字列，仍存在误识别风险。

    尤其是根据列内容识别出“日期列”后，`_scan_wide_chunk` 却又把原始列名当作日期解析，两者语义不一致。

    建议转置宽表要求日期主要由列名提供；如果日期实际存储在其他行，则应先进行表头重建，而不是仅根据列内日期比例判断。

  - **P1｜`_is_point_sequence`、`_time_labels_for_cols`：纯数字点序号的判定不充分。**

    当前只要求：

    ```python
    len(nums) >= 2 and max(nums) > 24
    ```

    没有验证连续性、唯一性、起点和终点。

    例如 `1..96` 缺失偶数列，剩下 48 个奇数序号，现有逻辑仍可能把它当作完整 48 点表，而不是缺失一半的 96 点表。

    同时：

    - `1..24` 无法进入序号分支。
    - `0..23` 与 `1..24` 的起止语义不同。
    - `_detect_wide_matrix` 没有直接使用该整组序号判定，可能在正式时间轴构造前就丢失部分序号列。

    建议完整序号至少满足：

    ```python
    nums = sorted(int(str(c).strip()) for c in cols)
    n = len(nums)

    complete = (
        n > 0
        and 1440 % n == 0
        and (
            nums == list(range(n))
            or nums == list(range(1, n + 1))
        )
    )
    ```

    对不连续序号，应结合原始采样频率恢复缺失位置；无法确认时要求用户指定，不能压缩时间轴。

  **三、日期、月份、时间轴解析**

  - **P0｜`_to_dt`：`24:00` 判断会误伤正常带秒时间。**

    当前：

    ```python
    mask_24 = series.astype(str).str.contains(r'24:00', na=False)
    ```

    以下合法时间同样包含 `24:00`：

    ```text
    2026-01-01 10:24:00
    2026-01-01 18:24:00
    ```

    它们都会被重写成次日 `00:00`。分钟级负荷表每天可能产生大量错误归日和重复时间。

    建议对完整时间字段做锚定匹配：

    ```python
    s = series.astype("string").str.strip()
    s = s.str.replace(r"[/.]", "-", regex=True)

    date24 = s.str.extract(
        r"^(\d{4}-\d{1,2}-\d{1,2})[ T]24:00(?::00(?:\.0+)?)?$",
        expand=False,
    )
    mask24 = date24.notna()

    dt = pd.to_datetime(s.mask(mask24), errors="coerce")
    dt.loc[mask24] = (
        pd.to_datetime(date24[mask24], errors="coerce")
        + pd.Timedelta(days=1)
    )
    ```

    实际合入时应置于统一日期格式归一化之后，并保持原有 `fmt` 参数支持。

  - **P0｜`_to_dt`、`_parse_long_to_standard`：`24:00` 的自然时间与业务归属没有区分。**

    把 `2026-01-31 24:00` 转为 `2026-02-01 00:00`，作为物理时间戳是正确的。

    但若原始数据表示的是 **区间结束时刻**，该点实际代表：

    ```text
    2026-01-31 23:45—24:00
    ```

    当前直接按照转换后的 `__dt__` 生成 `__ym__` 和 `__date__`，会把这段负荷放入 2 月。跨年时同样会进入下一年。

    需要明确三种时间语义：

    | 输入时间性质 | 标准化处理 |
    |---|---|
    | 区间起点 | 保持原时间 |
    | 区间终点 | 减去对应采样间隔 |
    | 累计电表示数时刻 | 先按真实时刻差分，再确定区间归属 |

    不能简单规定所有 `24:00` 一律属于前一天，也不能一律归入次日。

  - **P1｜`_extract_ym`、`_to_dt`：同一日期在扫描和正式解析阶段结果不一致。**

    典型情况：

    | 输入 | `_extract_ym` | `_to_dt` |
    |---|---|---|
    | `20260701` | 未知月份 | 可能正确解析 |
    | `260701` | 未知月份 | 纯六位整列时按 YYMMDD |
    | Excel 序列号 `45000` | 可解析 | 没有对应的显式 Excel 日期转换 |
    | `2026年7月份` | 可解析年月 | 完整日期解析不一定成功 |
    | `260701 00:15` | 不稳定 | 六位整列规则不再命中 |

    结果是扫描能找到月份但加载时丢行，或者扫描阶段直接漏掉整个月。

    建议统一为一个基础解析器，区分：

    ```text
    完整日期
    仅年月
    无年份月日
    Excel 日期序列
    YYMMDD / YYYYMMDD
    无效日期
    ```

    `_extract_ym` 应消费该解析器的结果，而不是独立维护另一套规则。

  - **P1｜`_extract_ym`：中文日期和兜底年月正则缺少日历合法性校验。**

    以下输入可能被返回为“有效月份”：

    ```text
    2026年13月
    2026-99
    2月31日
    4/31
    ```

    `_is_valid_ym` 只检查特殊字符串，没有验证月份实际范围。`_ym_valid_ratio` 因此也会高估命中率。

    建议使用真正的年月日构造进行校验：

    ```python
    def valid_ym(year, month):
        try:
            return datetime(int(year), int(month), 1).strftime("%Y-%m")
        except (TypeError, ValueError, OverflowError):
            return UNKNOWN_MONTH
    ```

    原始输入包含日期时，还应校验日号及闰年。

  - **P1｜无年份日期默认今年，无法可靠处理历史数据和跨年文件。**

    `12月31日 → 1月1日` 全部补同一年，会形成时间倒序。

    历史文件在不同年份重新运行，还可能生成不同月份、节假日和报告标题，缺乏可复现性。

    建议优先级为：用户指定年份 > 明确的文件/工作表年份 > 可验证的相邻日期推断 > 当前年份并强提示。

    扫描与加载必须共享同一个已确定的基准年份。对于跨年且没有任何年份信息的文件，不建议静默猜测。

  - **P1｜`_ym_valid_ratio`：前 20 行抽样及 Excel 序列号识别容易混淆表号。**

    20000～80000 的五位户号、设备编号都可能被当作 Excel 日期。

    如果宽表恰好是：

    ```text
    日期 | 户号 | 00:00 | 00:15 | ...
    ```

    且户号为 `45678`，当前优先验证紧邻负荷列左侧的列，可能用户号覆盖真实日期列。

    建议强日期表头优先于无语义的数字候选列，同时检查日期范围、唯一值数量、时间顺序及与已识别资产列是否冲突。

  **四、示数差分与宽表换算**

  - **P0｜`_convert_accumulated_to_power`、`_wide_row_accumulated_to_power`：长表、宽表的差分归属相反。**

    长表：

    ```python
    raw_diff = loads.diff().shift(-1)
    ```

    差值记在起始时间。

    宽表：

    ```python
    result_cols = sorted_cols[1:]
    ```

    差值记在结束时间。

    例如：

    | 时刻 | 示数(kWh) |
    |---|---:|
    | 00:00 | 100 |
    | 00:15 | 125 |
    | 00:30 | 175 |

    标准化为区间起点后应为：

    | 时刻 | 功率(kW) |
    |---|---:|
    | 00:00 | 100 |
    | 00:15 | 200 |

    当前宽表会整体右移 15 分钟。对峰谷交界、需量控制、储能充放电空间均有实际影响。

    如果统一采用区间起点语义，宽表建议改为：

    ```python
    values = vals.to_numpy(dtype=np.float64)
    dt = np.diff(hours_arr)

    if np.any(dt <= 0):
        raise ValueError("示数时间列重复或未严格递增")

    power = np.diff(values, axis=1) / dt[None, :]

    return pd.DataFrame(
        power,
        index=df.index,
        columns=sorted_cols[:-1],
    )
    ```

    还需要统一缺点、负跳变、最大允许间隔等规则，不能只改标签。

  - **P0｜`_mapping_is_long_shape`：合并时间戳的累计长表会被分派到宽表。**

    当前：

    ```python
    return bool(tc) and tc != mapping.get('date_col') ...
    ```

    但真实长表经常只有：

    ```text
    采集时间 | 电表示数
    ```

    此时 `time_col=None`，或与 `date_col` 指向同一列。worker 会把它判为累计宽表。

    更危险的是，宽表分支默认 `load_col` 可迭代；如果它是字符串，就会按字符遍历列名。

    建议将表结构与物理量彻底分开。短期兼容修复：

    ```python
    def _mapping_is_long_shape(mapping):
        if mapping.get("transpose"):
            return False

        load = mapping.get("load_col")
        if isinstance(load, str):
            return True

        return (
            isinstance(load, (list, tuple))
            and len(load) == 1
            and bool(mapping.get("date_col"))
        )
    ```

    更稳妥的长期方案是增加明确的 `shape_type`，不再由 `accumulated` 反推数据结构。

  - **P0｜`_convert_accumulated_to_power`：多资产跨日判断发生在分组之前。**

    以下操作都是全表级：

    ```python
    daily_min = df.groupby('__date__')[load_col].transform('min')
    df['__crossday__'] = df['__date__'].ne(
        df['__date__'].shift(-1)
    )
    ```

    之后才按资产分组差分。

    多资产交错时，某一天只有全表最后一条记录被标记为跨日，其他资产当天最后一个示数仍可能与次日首个示数差分。

    这不仅会产生负尖峰，还可能产生无法被负跳变规则发现的正向伪功率。

    建议所有判断都在资产内部进行：

    ```python
    for _, grp in df.groupby(asset_col, dropna=False, sort=False):
        grp = grp.sort_values("__ts__", kind="stable")

        ts = grp["__ts__"]
        e = pd.to_numeric(grp[load_col], errors="coerce")

        dt_h = (ts.shift(-1) - ts).dt.total_seconds() / 3600
        de = e.shift(-1) - e

        cross_day = ts.dt.normalize().ne(
            ts.shift(-1).dt.normalize()
        )

        valid = dt_h.gt(0) & dt_h.le(max_gap_hours)

        if reset_mode == "daily":
            valid &= ~cross_day

        power = de.div(dt_h).where(valid)
    ```

    无资产列时使用单组逻辑；日重置识别也必须在每个资产内部完成。

  - **P0｜`_convert_accumulated_to_power`：重复时间被人为赋予 3 分钟间隔。**

    当前：

    ```python
    safe_delta = delta_hours_shifted.clip(lower=0.05)
    ```

    `0.05 h = 3 min`。

    因此同一时刻两个示数相差 10 kWh，会被计算成：

    \[
    10/0.05=200\text{ kW}
    \]

    这是不存在的功率。真实的 1 分钟、2 分钟采样也会被压低。

    建议：

    ```python
    valid_dt = dt_h.gt(0) & dt_h.le(max_gap_hours)
    power = de.div(dt_h.where(valid_dt))
    ```

    差分前先处理重复示数：

    - 同资产、同时间、相同示数：去重。
    - 同资产、同时间、不同示数：标记冲突。
    - 存在明确采集顺序或修订版本时，按业务规则选择最后有效版本。
    - 不应把重复示数默认取均值后再差分。

  - **P0｜累计表识别与转换：连续累计示数被错误描述为“无法差分”。**

    月累计或长期累计示数恰恰可以通过相邻差分计算功率。只要电表连续、时间有效、单位明确，其公式与日累计完全相同。

    现有逻辑在判为非日重置后报错，并建议改用“长表”。如果用户照做，反而可能把累计示数当成功率。

    建议将模式分为：

    | 模式 | 跨日处理 |
    |---|---|
    | 连续累计 | 正常跨日差分 |
    | 日重置累计 | 重置边界不差分 |
    | 月重置累计 | 月重置边界不差分 |
    | 换表/计数器归零 | 标记异常或使用明确修正规则 |

    若产品暂不支持连续累计，应该明确提示“不支持该示数模式”，而不是引导用户按普通功率加载。

  - **P1｜`_convert_accumulated_to_power`：数值和时间尚未完成清洗就进入示数判断。**

    `daily_min` 使用原始 `load_col` 分组求最小值，而不是已转换的 `load_num`。文本示数可能发生字符串字典序比较，甚至在与浮点阈值比较时抛异常。

    同时，差分阶段直接调用 `pd.to_datetime`，没有复用后面的 `_to_dt`，因此中文日期、Excel 序列号、`24:00`、千分位示数等均可能在正式解析前丢失。

    合并时间戳场景下，`time_col == date_col` 还可能把同一时间戳拼接两次。

    建议处理顺序调整为：

    ```text
    列解析 → 文本清洗 → 时间统一解析 → 数值统一解析
    → 资产归一化 → 排序与去重 → 示数识别及差分
    ```

  - **P1｜两套示数转换：缺点和异常间隔处理不一致。**

    长表对超过 3 小时的间隔置空，宽表仅告警；对于 15 分钟正常采样中缺失 1 小时的情况，长表仍会计算跨缺口平均功率，并把它放在单个时间点。

    这个结果作为“该小时平均功率”可能正确，但不能再被当作普通 15 分钟点使用，否则电量积分和需量计算均会失真。

    建议根据预期采样粒度控制间隔，并保留区间长度及质量标记。缺点不应自动压缩。

    另外，96 个示数只能天然产生 95 个相邻区间。要得到完整的 96 个 15 分钟功率点，需要 97 个边界示数，或者可验证的次日首个连续示数。

  - **P1｜`_wide_row_accumulated_to_power`：重复时刻、负跳变和序号差分后的时间轴均有风险。**

    `00:00` 与 `0:00` 可能解析成同一分钟，产生 `diff_hours=0`，带来 `inf`。

    宽表也没有与长表一致的清零、换表处理。对于点序号列，96 个示数差分后剩余 95 列，若下游再次按剩余列数推算采样间隔，会触发错误或重新定义时间轴。

    建议在差分前生成一次不可变的原始分钟轴，差分后直接携带对应的区间起点分钟数，不再由剩余列数反推。

  **五、标准化、重复记录与扫描统计**

  - **P1｜`_parse_long_to_standard`：丢弃率没有包含差分阶段已经丢掉的记录。**

    `before = len(df)` 位于 `_convert_accumulated_to_power` 之后。

    因此时间解析失败、跨日重置、异常间隔等记录可能已经被删除，最终返回的 `ratio` 仍然很低。

    建议返回结构化质量统计，而不只是一个比率：

    ```python
    {
        "input_rows": ...,
        "invalid_datetime": ...,
        "invalid_value": ...,
        "duplicate_rows": ...,
        "invalid_interval": ...,
        "reset_boundary": ...,
        "output_points": ...,
    }
    ```

    正常差分边界与真正数据损坏应分开统计。

  - **P1｜`_scan_long_chunk`：同一分钟取均值不适用于全部业务场景。**

    对重复采集的同一功率测量值，均值是一种合理的可选策略。

    但以下情况不能使用相同规则：

    - 累计示数：应在差分前消除冲突。
    - 区间电量：不能默认均值。
    - 同一资产下的多个独立回路：可能需要求和。
    - 真实秒级数据：应按实际覆盖时长加权，而不是直接 `floor('min')` 后平均。

    建议将重复处理策略与 `quantity_type`、资产层级、采样周期绑定。默认保留重复数量和最大冲突差值。

  - **P1｜`_scan_wide_chunk`：全 NaN 行仍可能计为有效日期。**

    当前只检查 `arr.size == 0`，没有检查有效有限值。

    全 NaN 行执行 `np.nanmin/np.nanmax` 会产生告警，且可能使统计结果保留为 `inf/-inf`。日期却已经计入，前端看起来像有数据。

    建议：

    ```python
    arr = np.asarray(arr, dtype=np.float64)
    finite = np.isfinite(arr)

    if not finite.any():
        monthly_stats["__dropped__"] = (
            monthly_stats.get("__dropped__", 0) + 1
        )
        continue

    valid_arr = arr[finite]
    ```

    所有正式功率数据也应排除正负无穷值，不能仅使用 `dropna()`。

  - **P1｜`_scan_wide_chunk`：日期行数不等于有效天数。**

    当前每行执行：

    ```python
    monthly_stats[key]['date_count'] += 1
    ```

    同一天存在两行时会重复计数；与此同时，`dates` 又是集合，两者可能不一致。

    长表跨多个数据块独立累加日期数量也有相同隐患。

    建议最终统一使用：

    ```python
    date_count = len(stats["dates"])
    ```

    日期集合必须来自统一日期解析器，而不是再次通过 `pd.to_datetime(str(...))` 尝试解析。

  - **P1｜`_scan_wide_chunk`：转置表缺失映射列时可能把额外字段当成日期。**

    当前：

    ```python
    existing = [...] or list(df_temp.index)
    ```

    一旦所有映射日期名都不匹配，就退回整个转置索引，可能包含备注、区域、统计列等。

    正确处理应为明确报告映射失败，而不是扩大选择范围。

  - **P1｜`_scan_long_chunk` 与 `_scan_wide_chunk`：资产空值和负荷倍率口径不完全一致。**

    长表有资产列但资产值为空时，`_normalize_asset` 默认返回“未命名”；宽表则可能回退到文件名表号。

    另外，长表扫描固定传 `multiplier=1.0`，宽表扫描也未显式应用倍率。若前端将扫描最值当作正式 kW 数值展示，会与绘图结果不一致。

    建议统一资产兜底策略，并明确扫描统计是原始单位还是标准单位。

  - **P2｜`_scan_file_worker`：取消时可能返回部分统计结果。**

    子扫描函数检测到取消后直接 `return`，worker 在扫描结束后没有再次确认取消状态，可能将已经累计的部分月份作为成功结果返回。

    同时 `cancel_event.is_set()` 没有判空。

    建议：

    ```python
    if cancel_event is not None and cancel_event.is_set():
        return {"cancelled": True}
    ```

    在读取后、转换后、聚合后和最终返回前均应检查。

  - **P2｜`_translate_error`：具体错误原因被通用模板提前覆盖。**

    `KeyError` 已在字典循环中匹配返回，因此后面的专门列名提取分支不可达。

    `ValueError` 也会把日期非法、时间轴不完整、映射为空等原因统一翻译为数值转换失败。

    建议先处理有业务语义的异常，再处理通用异常类型。

- 优化建议：

  1. **拆分表型和物理量。** 保留现有表型识别顺序，但将 `shape_type`、`quantity_type`、`unit`、`timestamp_role`、`direction` 独立存储。
  2. **统一日期解析入口。** `_extract_ym`、`_to_dt`、示数转换、宽表日期统计共用基础解析结果，避免一份数据解析四次。
  3. **时间列只解析一次。** `_scan_wide_chunk` 当前每一行都重新调用 `_valid_time_cols(row.index)`，对于几百列宽表重复成本很高；应在进入行循环前完成列排序、分钟映射和重复检查。
  4. **统一数值清洗。** 千分位、全角数字、空字符串、科学计数法、无穷值等处理应由长表、宽表、示数表共享。
  5. **减少 DataFrame 重复复制。** `_scan_long_chunk` 与 `_parse_long_to_standard` 连续解析、选取、复制同一批列；建议只做一次映射和一次受控复制。
  6. **避免逐单元格日志。** 无年份日期、非法日期、列清洗异常等按文件汇总数量，并保留前几个样例，否则大文件日志量可能超过正常计算成本。
  7. **集中生成时间轴。** 建议标准矩阵始终具有明确的分钟坐标和固定方向：行是日期，列是时刻。缺失值用 NaN 表达，不能通过删除时间列来改变采样频率。
  8. **避免链式赋值风险。** `df_clean = df.dropna(...).copy()` 后再创建派生列，兼容不同 pandas 版本及 Copy-on-Write 行为。

### pro_max/plot/ultra_plot.py

- 判定：❌ 有 bug
- 依据：`_calc_sliding_window_demand` 存在明确的窗口端点错误，`_draw_curves_core` 使用序号而非真实时刻作横轴，并将平段误画为放电段；此外，拟合替换路径存在确定的未初始化变量异常。上述问题会使图形和业务计算即使成功输出也可能不可信。
- 问题（若无写「无」）：

  **一、绘图入口、矩阵校验与输出**

  - **P0｜`_draw_curves_core`：`replace_with_fit=True` 时 `too_many` 未初始化。**

    `too_many` 只在以下分支赋值：

    ```python
    if show_daily and not replace_with_fit:
        too_many = ...
    ```

    后面却执行：

    ```python
    if show_daily and too_many:
    ```

    当 `show_daily=True`、`replace_with_fit=True` 时会触发 `UnboundLocalError`。

    建议：

    ```python
    too_many = False
    draw_daily = show_daily and not replace_with_fit

    if draw_daily:
        too_many = (
            n_dates > max_legend_dates
            and highlight_mode not in ("grouped", "none")
        )

    # ...

    if draw_daily and too_many:
        ...
    ```

    另外，只有真正生成有效拟合曲线后，才应隐藏原始每日曲线。拟合失败时必须回退，不能出现空图。

  - **P1｜`_draw_curves_core`：矩阵维度保护不完整，自动截断可能掩盖数据错位。**

    当前只处理天数与日期长度不一致，没有完整验证：

    - `load_array.ndim == 2`
    - `len(time_labels) == n_times`
    - `len(day_types) == n_dates`
    - 日期与曲线的对应关系
    - 是否存在有效有限值

    `day_types` 比实际日期少时，简单切片无法补齐，后续 `day_types[i]` 依旧可能越界。

    `dates=[]` 且启用特定高亮模式时，还可能访问 `dates[0]`。

    建议在绘图入口做强校验：

    ```python
    load = np.asarray(load_array, dtype=np.float64)

    if load.ndim != 2:
        raise ValueError("负荷矩阵必须为二维数组")

    n_days, n_points = load.shape

    if not n_days or n_points < 2:
        raise ValueError("没有足够的负荷数据")

    if len(dates) != n_days or len(time_labels) != n_points:
        raise ValueError("日期、时间轴与负荷矩阵维度不一致")

    if not np.isfinite(load).any():
        raise ValueError("负荷矩阵没有有效数值")
    ```

    宁可显式失败，也不要在无法证明对应关系时自动截断。

  - **P1｜`_plot_single_worker`：倍率可能重复应用，且缺少数值类型保护。**

    当前：

    ```python
    load = np.asarray(data['load_array']) * multiplier
    ```

    摄入层 `_parse_long_to_standard` 已经支持倍率。如果调用链中两层同时应用，倍率会平方。

    此外，整型数组乘较大的整数倍率可能发生整数溢出；字符串/object 数组也可能产生意外结果。

    建议统一在标准化层完成单位换算和倍率处理，绘图层只消费标准 kW：

    ```python
    load = np.asarray(data["load_array"], dtype=np.float64)
    ```

    若必须由绘图层做倍率，至少记录 `multiplier_applied` 和标准单位，并校验倍率有限性。是否已经实际重复应用，还需要结合 provider 调用代码确认。

  - **P1｜`_plot_single_worker`：电价时段按月份获取的兼容性不足。**

    当前：

    ```python
    periods = price_periods.get(str(int(m)), [])
    ```

    只支持字符串 `"1"`，不能兼容 `"01"`、整数 `1` 等键。月份缺失时静默返回空时段，用户可能误以为该月没有峰谷。

    无效月份、`未知月份`、非标准 `month_str` 也可能在 `int(m)` 处失败。

    建议在配置加载时统一成整数月份 `1..12`，提前校验覆盖范围；跨年政策变化时使用年月或生效日期版本，而不是只使用月份数字。

  - **P2｜`_plot_curves`：输出文件处理整体正确，但仍有边界。**

    `mkstemp + os.replace` 和 worker 的 `O_EXCL` 原子占位思路正确，能有效避免批量出图互相覆盖。

    尚存在：
    - 直接传入 `"a.png"` 时，`os.path.dirname(outpath)` 为空字符串，`os.makedirs('')` 会失败。
    - 创建临时文件发生在确保目录存在之前。
    - 临时文件创建失败后回退固定 `.tmp` 名，降低并发安全性。
    - 保存期间取消，保存成功后仍可能替换正式文件。
    - `output_format` 未显式限制支持格式。

    建议统一先创建输出目录：

    ```python
    out_dir = os.path.dirname(os.path.abspath(outpath))
    os.makedirs(out_dir, exist_ok=True)

    fd, tmp_path = tempfile.mkstemp(
        suffix=ext,
        prefix="loadcurve_",
        dir=out_dir,
    )
    os.close(fd)
    ```

    保存后、替换前再检查一次取消标记。

  **二、滑动窗口需量计算**

  - **P0｜`_calc_sliding_window_demand`：窗口多包含了一个采样区间。**

    这是绘图栈中最值得优先修复的业务错误。

    当前左边界收缩条件：

    ```python
    while right > left and hours[right] - hours[left] > window_hours:
        left += 1
    ```

    但是累计能量又计算到了 `right + 1`，即包含当前点对应的完整后续区间。

    对标准 15 分钟采样、15 分钟需量窗口：

    | 时间 | 负荷(kW) |
    |---|---:|
    | 00:00 | 0 |
    | 00:15 | 100 |
    | 00:30 | 0 |

    当前结果：

    ```text
    00:00 → 0
    00:15 → (0 + 100) / 2 = 50
    00:30 → (100 + 0) / 2 = 50
    ```

    最终最大需量为 **50 kW**，正确值应为 **100 kW**。

    对不同采样频率：

    | 采样间隔 | 15 分钟窗口应包含 | 当前稳定阶段可能包含 |
    |---|---:|---:|
    | 1 分钟 | 15 点 | 16 点 |
    | 5 分钟 | 3 点 | 4 点 |
    | 15 分钟 | 1 点 | 2 点 |
    | 30 分钟 | 无法精确恢复 | 1 点 |
    | 60 分钟 | 无法精确恢复 | 1 点 |

    对标准等间隔、区间平均功率矩阵，建议采用如下快速路径。前提是已经验证时间轴完整、严格递增且等间隔：

    ```python
    def regular_window_demand(load, step_min, window_min=15):
        a = np.asarray(load, dtype=np.float64)

        if a.ndim != 2:
            raise ValueError("负荷矩阵必须为二维")

        if step_min <= 0 or window_min <= 0:
            raise ValueError("采样间隔与需量窗口必须为正")

        if window_min < step_min:
            raise ValueError("采样粒度不足，无法还原指定窗口需量")

        if window_min % step_min:
            raise ValueError("非整倍数窗口需采用区间积分")

        k = int(window_min // step_min)
        n_days, n_points = a.shape

        daily = np.full(n_days, np.nan)

        if n_points < k:
            return np.nan, daily

        finite = np.isfinite(a)
        values = np.where(finite, a, 0.0)

        sums = np.pad(
            np.cumsum(values, axis=1),
            ((0, 0), (1, 0)),
        )
        counts = np.pad(
            np.cumsum(finite, axis=1, dtype=np.int64),
            ((0, 0), (1, 0)),
        )

        energy_sum = sums[:, k:] - sums[:, :-k]
        valid_count = counts[:, k:] - counts[:, :-k]

        means = np.where(
            valid_count == k,
            energy_sum / k,
            np.nan,
        )

        valid_days = np.isfinite(means).any(axis=1)
        daily[valid_days] = np.nanmax(
            means[valid_days], axis=1
        )

        maximum = (
            float(np.nanmax(daily))
            if valid_days.any()
            else np.nan
        )
        return maximum, daily
    ```

    这里保留了线性复杂度，并杜绝了不足整窗、缺点窗口和多算一个采样区间的问题。

  - **P0｜`_calc_sliding_window_demand`：不足完整窗口的平均值也参与最大需量。**

    例如 5 分钟采样：

    ```text
    90, 0, 0, 0
    ```

    首个时间点只有 5 分钟数据，当前就可能得到 90 kW 的候选需量。

    但完整 15 分钟窗口最大平均负荷为：

    \[
    (90+0+0)/3=30\text{ kW}
    \]

    对时间窗口不足、窗口内有 NaN 的情况，不能将有效部分重新归一化后当作完整需量。

    正确公式应为：

    \[
    D(t)=\frac{1}{W}
    \sum_iP_i\cdot
    \left|[t_i,t_{i+1})\cap[t-W,t)\right|
    \]

    其中 \(W\) 和区间长度使用一致的时间单位，且有效覆盖时长必须达到要求。

    不规则时间轴应使用区间积分或重采样，不应只修改双指针的 `>` 为 `>=` 就认为所有情况都已修复。

  - **P0｜48 点、24 点数据被当作可精确计算 15 分钟最大需量。**

    30 分钟或 60 分钟平均功率不能唯一恢复 15 分钟需量。

    例如同一个 30 分钟平均功率为 100 kW，真实内部可能是：

    ```text
    100, 100
    ```

    也可能是：

    ```text
    0, 200
    ```

    两者对应的最大 15 分钟需量完全不同。

    当前函数将其退化为逐点最大值，作为展示性估算尚可，但不能直接标记为“当月最大需量”。

    建议：
    - 96 点：在输入确为 15 分钟区间平均功率时可直接使用。
    - 288 点：按完整 15 分钟窗口计算。
    - 48/24 点：展示“30/60 分钟平均负荷最大值”，或明确标注为粗粒度估算。
    - 计费需量应以实际电表的需量周期、滑差步长及计费规则为准。

  - **P1｜`_calc_sliding_window_demand`：缺点、重复时刻、无效时刻处理不可靠。**

    当前：

    ```python
    dts_clipped = np.clip(dts, 1e-12, window_hours)
    ```

    会导致：
    - 重复时间被赋予极小但非零的伪时长。
    - 大缺口被压缩成窗口宽度。
    - 无效时间标记 `9999` 被当作真实分钟数。
    - 最后一个区间直接复制前一个间隔，可能超出当日边界。
    - `24:00` 若作为终点边界，也可能被当作新的功率区间起点。

    建议在业务计算前验证：

    ```python
    if np.any(minutes == INVALID_MINUTES):
        raise ValueError("存在无法识别的时间点")

    if np.any(np.diff(minutes) <= 0):
        raise ValueError("时间轴存在重复或非递增时刻")
    ```

    允许乱序时，应先对时间轴和矩阵同步排序，再校验间隔。缺失的采样槽应显式补 NaN。

  - **P1｜`_calc_sliding_window_demand`：负荷方向、空数据、全 NaN 的语义不明确。**

    `max_avg=0.0` 会使全负负荷得到 0，而不是实际最大负值。

    这是否正确取决于业务口径：

    - 购电需量：通常只考虑取电方向，应明确采用相应的电表计量规则。
    - 有符号净负荷最大值：应保留负值。
    - 反向上网最大功率：应单独计算。

    另外，空数据返回 0、单点返回最大值但 `daily_max` 全 NaN、全 NaN 时 `np.nanmax` 告警，接口行为不一致。

    建议“无可计算数据”统一返回 NaN，0 只代表真实有效的零需量。

  - **P1｜`_draw_curves_core`：最大需量窗口硬编码为 15 分钟，图例未说明计算条件。**

    调用 `_calc_sliding_window_demand` 时没有传递用户配置的窗口参数，且没有区分固定窗口、滑动窗口、实际电表需量与估算值。

    建议：

    ```python
    window_min = opts.get("demand_window_minutes", 15)
    ```

    图例至少应显示：

    ```text
    15分钟滑动平均最大值：XXX kW
    ```

    只有已确认输入范围为完整自然月、计量规则相符时，才标记为当月最大需量。

  **三、时间轴、峰谷平时段与中午平段**

  - **P0｜`_draw_curves_core`：平段被误画为放电高峰。**

    当前：

    ```python
    color = (
        CHARGE_BG
        if p["type"] in (...)
        else DISCHARGE_BG
    )
    ```

    即所有非充电时段都使用放电背景，包括：

    ```text
    flat
    平段
    未知类型
    ```

    这与 `_normalize_periods` 的注释明确冲突。

    例如：

    ```text
    08:00—11:00 高峰
    11:00—13:00 平段
    13:00—17:00 高峰
    ```

    当前图上可能呈现为 08:00—17:00 连续放电区，直接误导储能策略判断。

    建议：

    ```python
    period_colors = {
        "charge": ColorConst.CHARGE_BG.value,
        "discharge": ColorConst.DISCHARGE_BG.value,
    }

    shown_types = set()

    for p in _expand_overnight(periods):
        typ = p["type"]
        color = period_colors.get(typ)

        if color is None:
            continue

        if p["end"] <= p["start"]:
            continue

        ax.axvspan(
            p["start"] * 60,
            p["end"] * 60,
            color=color,
            alpha=0.44,
            zorder=0,
        )
        shown_types.add(typ)
    ```

    上述代码配合真实分钟横轴使用。若产品希望显示平段，应使用独立的中性色及独立图例，而不是复用放电颜色。

    **在提供的源码中，没有看到其他专门的中午平段业务计算逻辑。** 因此目前能确定的是背景渲染有错，不能据此认定其他模块的中午平段充放电空间公式是否正确。

  - **P1｜`_normalize_periods`：电价峰谷直接等同于充放电策略，业务语义过于强。**

    谷价时段通常适合充电，高峰时段通常适合放电，但不是必然关系。

    例如：
    - 高峰时段可能因 SOC 不足而不放电。
    - 中午平段可能因光伏富余而充电。
    - 谷段也可能受需量上限限制。
    - 尖峰时段与普通峰段可能需要不同策略。

    建议将“电价时段背景”和“实际储能充放电策略”分开。若只是电价库数据，图例宜标记“低谷/高峰”，而不是直接宣称“充电/放电”。

  - **P1｜`_to_hour`、`_expand_overnight`：非法时间被静默转为凌晨 0 点。**

    `_to_hour` 对格式错误、空值、布尔值直接返回 `0.0`，可能人为扩大充放电范围。

    同时：
    - `12:90` 会被换算为 13.5 小时。
    - `25:00` 未被拒绝。
    - `HH:MM:SS` 声称支持秒，实际忽略秒。
    - NaN 和 Inf 缺少有限性校验。
    - `start == end` 是全天还是空时段未定义。
    - 重叠、冲突时段会重复绘制。

    `e < s` 拆分为跨午夜两段的基本方向是正确的，但前提是端点真实有效。

    建议统一转换为 `[0,1440]` 的分钟数，非法端点明确抛错，跨日拆分后再进行排序、合并和重叠检查。

  - **P0｜`_draw_curves_core`：横坐标按点数推算，而不是按真实时间绘制。**

    当前：

    ```python
    x = np.arange(n_times)
    pp = n_times / 24.0
    ```

    对完整、等间隔、从 00:00 起点的 96/48/24 点表，基本成立。

    但是下列输入均会错误：

    - 95 点，缺失任意一个 15 分钟点。
    - 96 点，实际从 `00:15` 到 `24:00`。
    - 97 个边界点，包含 `00:00` 与 `24:00`。
    - 只导出白班 `08:00—18:00`。
    - 不等间隔采样。
    - 时间标签乱序。

    特别是需量函数内部可能对时间排序，但绘图函数没有同步排序，导致需量计算与曲线显示甚至不是同一时间顺序。

    建议改为真实分钟横轴：

    ```python
    minutes = np.asarray(
        [_parse_min(t) for t in time_labels],
        dtype=np.int64,
    )

    if np.any((minutes < 0) | (minutes > 1440)):
        raise ValueError("时间标签无效")

    order = np.argsort(minutes, kind="stable")
    minutes = minutes[order]
    load_array = load_array[:, order]

    if np.any(np.diff(minutes) <= 0):
        raise ValueError("存在重复时间点")

    x = minutes

    ax.set_xlim(0, 1440)
    ticks = np.arange(0, 1441, 60)
    ax.set_xticks(ticks)
    ax.set_xticklabels(
        [f"{m // 60:02d}:00" for m in ticks],
        rotation=45,
    )
    ```

    缺失的时间区间还需要断线处理，否则即使横轴位置正确，Matplotlib 仍可能在两个远距离有效点之间画出不存在的连续曲线。

  - **P1｜`_draw_curves_core`：时段背景截断在最后一个采样点，而非 24:00。**

    当前：

    ```python
    xe = min(_hour_x(p["end"], pp), n_times - 1)
    ```

    对 96 点起始时间序列，最后一个点是 23:45，但最后一个负荷区间覆盖至 24:00。

    背景截断在 23:45，会使日末 15 分钟在图上消失。24 点表则可能少展示最后 1 小时的时段覆盖。

    建议使用真实区间边界 `[0,1440]`，需要表达区间平均功率时可使用阶梯线，并在明确区间长度的条件下补绘末端边界。

  **四、日期、周末、节假日、标题与文件名**

  - **P1｜`_get_day_type`：普通周末与法定节假日可能无法正确区分。**

    `chinese_calendar.is_holiday` 在常用实现中的含义包括非工作日，并不等于“法定节假日”。

    当前：

    ```python
    if is_workday(dt):
        return 'weekday'
    if is_holiday(dt):
        return 'holiday'
    ```

    启用节假日时，普通周六、周日也可能全部被归类为 holiday，导致 `weekend` 类别几乎失效。

    建议使用节假日详情区分：

    ```python
    from chinese_calendar import (
        get_holiday_detail,
        is_workday,
    )

    if is_workday(dt):
        return "weekday"

    is_off, holiday_name = get_holiday_detail(dt)

    if is_off and holiday_name is not None:
        return "holiday"

    if dt.weekday() >= 5:
        return "weekend"

    return "weekday"
    ```

    具体仍应确认项目采用的日历库版本及节假日定义。

    调休周末应优先识别为工作日；日历库不可用或超出支持年份时，应在报告中提示已降级，而非仅记录 debug。

  - **P1｜`_get_day_type`：跨年缓存清理设计不能保证生效。**

    函数使用 `@lru_cache`，但年份检查在函数体内部。跨年后，若输入仍是相同的无年份字符串，例如 `"01-01"`，缓存命中会直接返回旧结果，函数体根本不会执行。

    建议将日期解析与日类型缓存拆开：

    ```python
    @lru_cache(maxsize=4096)
    def _day_type_by_date(dt, enable_holiday):
        ...

    def _get_day_type(raw, enable_holiday=False):
        dt = parse_date(raw, base_year=...)
        if dt is None:
            return "unknown"
        return _day_type_by_date(dt, enable_holiday)
    ```

    直接以真实 `date` 对象作为缓存键，不需要在函数内部按当前年份清缓存。

  - **P1｜`_parse_date_flexible`：日期对象、空值和错误日期处理不足。**

    `datetime.strptime` 失败后继续执行：

    ```python
    if sep in date_str:
    ```

    若传入 `datetime.date`、`Timestamp`、整数、`None`，可能抛 `TypeError`。

    此外，无法解析的日期最终默认工作日，会把未知数据混入工作日曲线。

    建议显式支持 `datetime/date` 类型，其他输入先做安全字符串归一化，非法日期返回 `unknown` 或拒绝出图。

  - **P2｜`parse_title_template`、`generate_default_title`：标题清洗规则与日期真实性不一致。**

    - 自定义模板没有执行 `_clean_fabricated_year`。
    - 默认模板可能生成“表号未命名_未命名_2026-01”。
    - `_clean_fabricated_year` 只凭年份 `1900` 判断为伪造日期，可能误删真实历史年份。
    - 未知模板变量会原样残留。
    - 多次 `.replace()` 可能二次替换资产名称内部的模板标记。
    - `_clean_plot` 会删除换行符，不利于多行标题排版。

    建议模板使用一次正则替换，变量白名单校验，并由日期解析层提供 `year_inferred` 标志，而不是绘图阶段猜测年份真假。

  - **P2｜`_sanitize_name`：Windows 文件名边界仍需补强。**

    文件名截断使用 `...` 可能产生尾点，Windows 对尾点和尾空格处理存在问题；分类目录的清洗和截断也可能让不同资产落到同一文件夹。

    建议清理尾部空格、点及保留名称，并对截断后的资产目录加入稳定短标识，避免不同资产名称碰撞。

  **五、曲线平均、异常标记与图例排版**

  - **P1｜`_draw_curves_core`：平均负荷计算维度正确，但样本覆盖率没有展示。**

    对形状 `(n_days, n_points)`：

    ```python
    np.nanmean(load_array, axis=0)
    ```

    这是正确的逐时刻跨日平均。

    问题是某个时间点只有 1 天有效，另一个时间点有 31 天有效，两者在平均曲线上拥有相同的视觉可信度。

    建议同时统计：

    ```python
    valid_counts = np.isfinite(load_array).sum(axis=0)
    ```

    覆盖率不足的时间点可置空或降低透明度。全 NaN 列应避免直接触发 `Mean of empty slice` 告警。

  - **P1｜`_draw_curves_core`：负值异常的定义不符合所有工商业场景。**

    当前：

    ```python
    anomaly_mask = load_array < -1e-6
    ```

    但图例写的是“异常值(零/负)”，实际并未标记零值。

    对带光伏和储能的并网点，负负荷可能是正常反送电，不应自动叫异常。

    建议按数据类型定义：

    | 数据语义 | 负值处理 |
    |---|---|
    | 正向购电功率 | 可标记为异常 |
    | 并网点净功率 | 标记为反送电 |
    | 储能双向功率 | 按充放电符号解释 |
    | 无功功率 | 按约定方向解释 |

    阈值也应结合计量精度或容量设置，而不是对所有场景固定 `1e-6 kW`。

  - **P1｜`_draw_curves_core`：降采样可能消除真正的功率峰值。**

    `n_times > 300` 后使用：

    ```python
    np.linspace(..., 300, dtype=int)
    ```

    对 1440 点分钟级曲线，持续 1～2 分钟的尖峰很可能完全消失。

    结果可能出现“最大需量线很高，但实际曲线上看不到峰值”的情况。

    此外，如果真实缺失点没有被抽中，降采样会直接跨过缺失区间画连续线。

    建议使用分桶保留极值的降采样方法：

    - 每个时间桶保留最小值和最大值。
    - 保留峰谷时段边界。
    - 保留 NaN 断点。
    - 需量、平均负荷、异常检测始终基于未降采样矩阵。

  - **P1｜`_draw_curves_core`：超过 50000 个线段后直接停止绘制后续日期。**

    当前：

    ```python
    if total_segs + n_segs > max_segments:
        too_many = True
        break
    ```

    例如每条曲线降采样后约 299 段，超过约 167 天就会停止绘制后面的日期。

    但平均曲线、需量仍使用全部日期，图例又宣称“每日曲线(n_dates 条)”，形成统计口径不一致。

    建议使用每一天一条 polyline 的 `LineCollection`，而不是将每两个点拆为一段：

    ```python
    segments = [
        np.column_stack((x, row))
        for row in load_array
    ]

    lc = LineCollection(
        segments,
        colors=day_colors,
        linewidths=day_widths,
        alpha=0.75,
    )
    ax.add_collection(lc)
    ```

    对实际缺失区域应保留 NaN 或拆成连续有效片段。若仍需限制天数，应明确采用代表性抽样，并标明“展示 X/Y 天”。

  - **P1｜周末背景和汇总图例存在业务表达错误。**

    当前只要存在任何周末或节假日：

    ```python
    ax.axvspan(0, n_times - 1, ...)
    ```

    就把整张日内时间轴染灰。

    因为横轴是一天内的时间，并不是日期，所以整张背景不能表达哪几条曲线属于周末。

    同时：
    - `highlight_mode='none'` 时，即使有 31 天仍逐日生成图例。
    - 非 grouped 的高亮模式，少量日期时只给第一天生成日期图例。
    - 曲线过多时汇总图例固定用工作日颜色，可能与实际曲线不符。
    - `periods` 非空就同时展示充电和放电图例，哪怕实际只有一种。
    - 周末背景图例可能在没有实际周末数据时仍出现。

    建议周末通过线色、透明度或独立子图表达；图例仅由真实绘制的曲线和时段生成。

  - **P2｜标题与图例排版缺少长度适配。**

    固定 `16×8` 画布、右侧图例和 `bbox_inches='tight'` 对一般月度曲线可用，但面对几十个日期图例、长资产名称和多条拟合曲线时，输出图幅可能异常扩张。

    建议：
    - 日期超过阈值时默认分类汇总。
    - 长标题按实际渲染宽度换行。
    - 优先保留业务图例，合并同类日期。
    - 多行底部图例计算预留高度。
    - 不依靠 `tight_layout` 自动解决所有文字冲突。

  **六、坐标轴、容量线与多轴**

  - **P1｜`_draw_curves_core`：容量线可能混用 kVA 与 kW。**

    当前直接：

    ```python
    ax.axhline(y=bill['value'], ...)
    ```

    如果 `bill['value']` 是变压器容量 kVA，而负荷曲线是有功功率 kW，两者不能直接视为相同量纲。

    有功功率与视在功率关系为：

    \[
    P=S\cdot PF
    \]

    例如 1000 kVA 变压器，在功率因数 0.9 的假设下，对应有功负荷约 900 kW，而非必然等于 1000 kW。

    应明确容量字段究竟是：

    - 变压器额定容量 kVA；
    - 有功功率限制 kW；
    - 合同最大需量 kW；
    - 运行安全阈值 kW。

    没有明确的换算依据时，不应把 kVA 当成 kW 容量上限直接画在同一纵轴。

  - **P1｜`_draw_curves_core`：纵轴完全依赖自动缩放，缺少业务范围约束。**

    当前没有显式设置 `ylim`，也没有显示物理单位。

    在以下场景中可读性会明显下降：

    - 一个离群负值把正常负荷压成窄带。
    - 容量线远高于实际负荷。
    - 多项式拟合出现极端外推。
    - 全部负荷接近常数。
    - 同一资产不同月份自动范围差异过大，难以横向比较。

    建议默认纵轴标为：

    ```python
    ax.set_ylabel("有功负荷（kW）")
    ```

    提供“自动范围”“包含零基线”“跨月统一范围”“手动范围”等模式。范围应同时考虑原始有限值和有效业务参考线；若允许裁剪异常值，必须明确显示超限提示，不可无提示隐藏峰值。

  - **P2｜多轴：当前所给代码没有真正的多轴实现。**

    绘图入口只建立一个 `ax`，未看到 `twinx()`、`secondary_yaxis()` 或独立的第二坐标轴范围管理。

    因此当前所有业务线实际上共享一个纵轴。若未来叠加 SOC、电价、电量或储能功率：

    - kW 功率可共享主轴。
    - SOC 使用独立百分比轴。
    - 电价使用独立元/kWh 轴或分面。
    - kWh 电量与 kW 功率不能直接共用同一刻度。
    - 多轴图例需要合并所有轴的 handles。
    - 同时显示正负功率时应保留零基准线。

    没有必要为同单位的平均负荷、容量线和需量线分别创建纵轴。

  **七、拟合、聚类与代表日计算**

  - **P0｜`compute_fitted_curves` 与 `_draw_curves_core`：删除全 NaN 时间列后，拟合曲线恢复位置错误。**

    拟合入口：

    ```python
    arr = arr[:, valid_cols]
    ```

    绘图恢复：

    ```python
    padded[:curve_len] = curve
    ```

    假设原始曲线：

    ```text
    00:00  00:15  00:30  00:45
      10     NaN     30     40
    ```

    删除全 NaN 列后得到 `[10,30,40]`，当前会恢复成：

    ```text
    10, 30, 40, NaN
    ```

    而不是：

    ```text
    10, NaN, 30, 40
    ```

    所有缺失列之后的拟合值都会向前错位。

    建议保留原始位置掩码：

    ```python
    full = np.full(original_n_points, np.nan)
    full[valid_cols] = curve
    ```

    最好在 `compute_fitted_curves` 返回之前统一恢复原始维度，不让绘图层猜测拟合算法删除过哪些列。

  - **P1｜`_compute_fits`：矩阵说明错误，移动平均开关与边界处理也有问题。**

    源码注释称矩阵是 `(n_timepoints, n_days)`，但实际调用传入的是 `(n_days, n_points)`。

    当前 `np.nanmean(y, axis=0)` 与实际绘图输入匹配，因此计算方向本身是正确的，错误在文档。

    其他问题：

    - 仅选择 `moving_avg` 时不会计算。
    - 选择二次或三次拟合反而自动附加移动平均。
    - `np.convolve(..., mode='same')` 默认边界外补零，会压低首尾功率。
    - 存在 NaN 时，卷积和高斯平滑可能扩大缺失区域。
    - 多项式拟合未按真实分钟坐标进行。

    建议独立判断 `"moving_avg" in types`，并采用有效值与有效权重分别卷积的方式，避免边缘被无端拉低。

  - **P1｜`_fit_kmedoids`：缺失数据越多，距离反而可能越小。**

    当前欧氏距离使用 `np.nansum`。

    如果两天没有任何共同有效时间点，差值全 NaN，`np.nansum` 会返回 0，反而意味着两条曲线完全一致。

    建议按共同有效点计算归一化距离：

    \[
    d_{ij}=
    \sqrt{\frac{\sum_{t\in V_{ij}}(P_{it}-P_{jt})^2}
    {|V_{ij}|}}
    \]

    对共同覆盖率不足的曲线拒绝计算或标记不可比较。全 NaN 日应在拟合入口排除。

    空簇重新选择中心时，还要避免选择已有中心，并以“距离最近中心最远”作为补充原则。

  - **P1｜`_fit_gmm`：常数曲线、缺失值及参数估计存在数值错误。**

    多天曲线完全相同或所有距离为 0 时：

    ```python
    probs = dists / (dists.sum() + 1e-10)
    ```

    会产生全零概率，`rng.choice(..., p=probs)` 报概率和不为 1。

    此外：
    - 缺失处理发生在初始化中心之后。
    - 部分 NaN 行没有完整预处理。
    - 均值更新的分子跳过 NaN，分母仍使用整个分量的 `nk`，导致缺失列均值偏低。
    - 返回的 GMM 标签是 EM 权重，而元数据中的权重又通过最近中心重新计算，两者可能不一致。

    建议初始化前完成缺失值策略；常数曲线退化为单一均值曲线。若保留缺失值，均值和方差必须使用逐特征有效责任度之和作为分母，直接返回 EM 的权重与后验分类结果。

  - **P1｜`_fit_svd_reconstruct`：重构曲线的业务含义与实际公式不符。**

    当前先对数据中心化，再对重构矩阵按天求均值：

    ```python
    recon = mean_curve + reconstructed_centered.mean(axis=0)
    ```

    对正常中心化矩阵，重构后的跨日均值理论上仍接近零，因此最终通常只是原始均值曲线。

    `PC1` 曲线使用：

    ```python
    mean_curve + S[0] / sqrt(n_days) * Vt[0]
    ```

    可以解释为沿第一主成分方向偏移约一个标准差的模式，但主成分符号并不唯一，不能直接当作典型日。

    另外，恒定数据会导致：

    ```python
    np.sum(S**2) == 0
    ```

    引发方差解释率除零。

    建议：
    - 总方差接近零时直接返回均值曲线。
    - 对每一天分别重构，再选择代表日。
    - 或展示“均值 ± 第一主成分模式”，并明确其统计含义。
    - 不要将中心化重构结果再次简单按天平均后称为新的代表负荷曲线。

  - **P0｜`_fit_ahc_dtw`、`_fit_dtw_kmedoids`：超过 200 天的降采样可能无限递归。**

    当前：

    ```python
    if n_days > 200:
        step = max(1, n_days // 200)
        arr_sample = arr[::step]
        return _fit_...(arr_sample, ...)
    ```

    当 `n_days=365` 时：

    ```python
    step = 365 // 200  # 1
    ```

    新数组仍有 365 天，递归条件永远成立，最终触发 `RecursionError`。

    201～399 天均直接存在这个问题，更大的样本也可能在递归后落入该区间。

    建议无递归地限制样本数量：

    ```python
    if n_days > 200:
        idx = np.linspace(
            0, n_days - 1, 200, dtype=int
        )
        arr = arr[idx]
        n_days = len(arr)
    ```

    但业务上更推荐按月份、工作日、周末、节假日分层采样。若展示簇占比，应将全部原始日期重新分配到训练得到的代表簇，而不是把样本占比直接当作全年占比。

  - **P1｜`_fit_ahc_dtw`：只要某天缺一个点，就用整条均值曲线覆盖该日。**

    当前：

    ```python
    nan_mask = np.any(np.isnan(arr), axis=1)
    arr[nan_mask] = col_means
    ```

    一天 96 点只缺 1 点，其他 95 个真实值也被全部删除，严重破坏典型日选择。

    函数直接调用时，`np.asarray` 还可能与调用者共享底层数组。

    建议：

    ```python
    arr = np.array(load_array, dtype=np.float64, copy=True)

    missing = ~np.isfinite(arr)
    col_means = np.nanmean(
        np.where(missing, np.nan, arr),
        axis=0,
    )

    arr = np.where(missing, col_means[None, :], arr)
    ```

    对全缺失列、缺失率过高的日期应独立处理，不能无条件填零。参与聚类的插补数据也不应直接冒充完整实测日。

  - **P1｜`_fit_dtw_kmedoids`、`_dtw_distance`：NaN 防护不一致，且 DTW 时间规整可能改变峰谷业务含义。**

    AHC-DTW 至少进行了缺失处理，但 DTW-Kmedoids 没有对应保护，NaN 会传播到距离矩阵和中心选择。

    此外，默认 10% 的时间规整窗口，对于 96 点表约为 9 个采样点，即约 135 分钟。上午高峰与中午平段附近的负荷可能被当成相似形态。

    对普通曲线形态分析可以接受，但用于储能选型及峰谷价值分析时，应限制跨电价边界规整，或者采用明确的时间偏移惩罚。

  - **P1｜`_auto_select_k`、`compute_fitted_curves`：自动簇数绕过了前面的防过拟合限制。**

    前面设置：

    ```python
    max_k = n_days // 3
    ```

    或 GMM 的：

    ```python
    max_k = n_days // 5
    ```

    后续自动选簇却再次使用：

    ```python
    max_k=min(8, n_days - 1)
    ```

    因此 6 天数据仍可能自动选择过多簇。

    而且 `k <= n_days // 3` 只能保证平均每簇至少 3 天，不能保证每个实际簇都至少 3 天。

    建议自动选簇与手动选簇共享上限，并对最终各簇有效样本数量做真实检查。`_draw_curves_core` 还需要将 `auto_k` 配置传入拟合入口。

  - **P1｜聚类权重和评分指标可能误导业务解释。**

    `compute_fitted_curves` 对 K-medoids、AHC-DTW 等算法返回均等权重：

    ```python
    [1.0 / len(curves)] * len(curves)
    ```

    例如 30 天分为 25 天正常生产、5 天停产，真实占比应为 83.3% 和 16.7%，而不是各 50%。

    若这些权重用于代表日加权、年度电量或收益测算，将产生显著偏差。

    `_davies_bouldin_index` 还存在如下问题：

    ```python
    if centroid_dist > 0 and intra_dists[i] > 0:
    ```

    当某个簇为单一数据点时，簇内距离为零，但仍应考虑另一个簇的离散度；现有逻辑会低估 DBI。

    建议直接返回真实聚类标签、簇大小、权重和计算距离口径。DTW 模型的评价指标应尽可能采用一致的距离体系。

  - **P2｜`_fit_percentile_envelope`：分位数公式正确，但不应将逐点 P90 当作真实典型日。**

    `np.nanpercentile(arr, percentile, axis=0)` 是正确的逐时刻分位数计算。

    但逐时刻 P90 可能分别来自不同日期，拼成的曲线不一定真实出现过，也不意味着其日总电量或储能收益位于 P90。

    建议图例明确显示“逐时刻 P90 包络”，不要直接称为“90% 保证率典型日”。非整数分位值的标签也不应直接通过 `int(percentile)` 截断。

  - **P2｜`compute_fitted_curves`：部分拟合配置和防护逻辑实际不生效。**

    - `show_fit_clusters` 已读取但未使用。
    - SVD 的条件 `nc_user > max_comp and nc_user < 1` 在 `max_comp >= 1` 时不可同时成立。
    - 拟合失败通常只返回空数组和日志，没有明确传播到绘图结果。
    - `fit_meta` 被计算出来，但绘图阶段没有消费警告和样本覆盖信息。

    建议让业务计算返回明确的 `status`、`warnings`、`coverage`、`effective_days`，渲染层据此决定是否展示拟合曲线及回退提示。

- 优化建议：

  1. **分离业务计算和渲染。** 在进入 Matplotlib 前完成日期分类、分钟轴转换、平均负荷、最大需量、拟合结果和时段展开。`_draw_curves_core` 只负责画图。
  2. **复用标准时间解析器。** 当前绘图模块维护独立 `_parse_min`，与摄入层、Settlement 层存在规则漂移风险。应尽量直接接收标准整数分钟轴。
  3. **修正 `_parse_min` 的宽松兜底。** `_TIME_HHMM_RE.search` 对含额外