# LoomGrid Pro · 批 3 深度审查：管道 / 映射层

基于提供的三个文件进行静态审查，建议落地 **8 项改动**。其中有 3 项可以直接从现有代码推导出错误路径，其余主要是性能、健壮性和维护性改进。

优先保证以下约束：

- 不修改任何现有公开函数签名。
- 不修改 mapping、reply、summary、worker task 的数据协议。
- 不改变智能识别、历史匹配的优先级及相似度计算规则。
- 不引入新的第三方依赖。
- 不对未提供的 `core.ingest`、`workers`、`DataProvider` 实现作未经验证的假设。

**以下旧代码片段均按所提供源码逐字摘取，在各自文件中唯一定位。** 多处替换的条目需要配套应用。

由于当前没有完整仓库和测试执行环境，以下是静态审查及建议补丁，不声称已经通过 1336 条 pytest、9 个 e2e 场景或对拍。

## 一、优先级总览

| 编号 | 文件 | 问题 | 类型 | 价值 | 风险 |
|---|---|---|---|---|---|
| ALP-01 | runner.py | 全部数据加载失败时，失败列表自我 extend | 正确性 | 极高 | 极低 |
| ALP-02 | runner.py | 生成初始化期间取消可能丢失 | 正确性 | 高 | 低 |
| ALP-03 | stages.py + runner.py | 映射对话框重复获取每张表的列名 | 性能 | 高 | 中低 |
| ALP-04 | mapping.py | 宽表应用推荐存在多处 O(n²) | 性能 | 高 | 低 |
| ALP-05 | mapping.py | 带前后空格的真实列名被错误截断 | 正确性 | 高 | 低 |
| ALP-06 | mapping.py | best_match 重复转换、重复大小写处理 | 性能 | 中高 | 极低 |
| ALP-07 | runner.py | 对话框摘要重复构造及覆盖字段 | 可维护性 / 性能 | 中 | 极低 |
| ALP-08 | stages.py | 扫描取消检查过晚，且 timeout 实际无效 | 健壮性 | 中高 | 中 |

---

# ALP-01：修复全部加载失败时失败记录翻倍

**优先级：P0｜建议直接合入**

## 【为什么】

文件：`pro/pipeline/runner.py`

函数：`Runner._generate_charts()`、`Runner._after_generate()`

当前 `_generate_charts()` 在没有有效绘图任务时，返回的是实例自身的失败列表：

```python
return [], self.failed_tasks
```

而 `_after_generate()` 无条件执行：

```python
self.failed_tasks.extend(failed)
```

这时 `failed is self.failed_tasks`，等价于：

```python
failures = ["A", "B"]
failures.extend(failures)

# ["A", "B", "A", "B"]
```

这是一个可以直接确认的逻辑错误，不依赖外部模块实现。

例如，用户选择 10 个分组，全部加载失败：

- 实际失败：10 个。
- 完成页失败记录：20 条。
- `generate_report()` 收到的失败记录：20 条。

正常的部分失败场景反而不会触发，因而很容易被普通 e2e 漏掉。

## 【改动】

**旧代码 →**

```python
        if not tasks:
            self._log('无有效数据，流程结束')
            return [], self.failed_tasks
```

**新代码 →**

```python
        if not tasks:
            self._log('无有效数据，流程结束')
            # 加载失败已直接写入 self.failed_tasks；
            # 返回值只携带本次绘图 worker 新产生的失败项。
            return [], []
```

## 【风险】

极低。保持 `_generate_charts()` 的二元组返回形状不变，使其与正常绘图路径的失败记录归属一致。

建议增加测试：

| 场景 | 预期 |
|---|---|
| 3 个分组全部加载失败 | `failed_tasks` 长度为 3 |
| 2 个加载失败、1 个绘图失败 | 最终失败记录为 3 条 |
| 空 `selected_indices` | 失败记录为空 |
| 重试时所有数据加载失败 | 失败记录不翻倍 |

重点断言：

```python
assert len(runner.failed_tasks) == 3
assert len(finished_payload['failed']) == 3
```

同时检查 `generate_report()` 收到的失败列表。

**不建议**在 `_after_generate()` 中按错误文本去重，因为不同分组完全可能产生相同的错误描述。

---

# ALP-02：修复生成阶段取消事件的交接窗口

**优先级：P0｜建议直接合入**

## 【为什么】

文件：`pro/pipeline/runner.py`

函数：`Runner._generate_charts()`、`Runner.cancel()`

当前取消机制有两套事件：

- `self._cancel`：线程内取消事件。
- `self._mp_cancel`：进程池用的 Manager 事件。

问题是 `_generate_charts()` 在创建 Manager 之前，会串行加载全部分组数据：

```python
for orig_idx in self.selected_indices:
    summary = self.summaries[orig_idx]
    data = provider.get_group_data(summary)
```

整个循环完全不检查取消。

更严重的是存在下面这个确定的竞态窗口：

```text
Runner                              UI
──────────────────────────────────────────────
开始构建绘图任务
                                    点击取消
                                    self._cancel.set()
                                    _mp_cancel 此时仍为 None

创建 Manager
创建新的 mp_cancel（初始未设置）
self._mp_cancel = mp_cancel
使用未设置的 mp_cancel 开始绘图
```

即使最终 `_after_generate()` 能防止生成报告，也可能已经执行了大量用户明确要求取消的绘图任务。

另外，Manager 关闭后，`self._mp_cancel` 仍然引用失效的代理对象。

## 【改动】

### 2.1 分组加载期间响应取消

**旧代码 →**

```python
        for orig_idx in self.selected_indices:
            summary = self.summaries[orig_idx]
            data = provider.get_group_data(summary)
```

**新代码 →**

```python
        for orig_idx in self.selected_indices:
            if self.cancelled():
                return [], []
            summary = self.summaries[orig_idx]
            data = provider.get_group_data(summary)
```

### 2.2 创建 Manager 前再次检查

避免最后一个 `get_group_data()` 执行期间发生取消，却仍然启动 Manager。

**旧代码 →**

```python
        total = len(worker_args)
        self.progressMax.emit(total)
        self.progress.emit(0)
```

**新代码 →**

```python
        if self.cancelled():
            return [], []

        total = len(worker_args)
        self.progressMax.emit(total)
        self.progress.emit(0)
```

### 2.3 补齐取消事件交接，并释放代理引用

**旧代码 →**

```python
        self._mp_cancel = mp_cancel
        cancel_ev = mp_cancel if mp_cancel is not None else self._cancel
        try:
            paths, failed, failed_indexed, path_by_index = workers.run_plot_tasks(
                worker_args, cancel_ev, progress_queue, total,
                actual_workers=max(1, min(4, os.cpu_count() or 1)),
                log=self._log,
                progress=lambda c, t: self.progress.emit(c),
                eta=self.eta.emit,
                indices=indices)
        finally:
            if manager is not None:
                try:
                    manager.shutdown()
                except Exception:
                    pass
```

**新代码 →**

```python
        self._mp_cancel = mp_cancel
        cancel_ev = mp_cancel if mp_cancel is not None else self._cancel
        try:
            # 先发布进程事件，再检查线程事件，覆盖 Manager 创建期间的取消。
            if self.cancelled():
                return [], []

            paths, failed, failed_indexed, path_by_index = workers.run_plot_tasks(
                worker_args, cancel_ev, progress_queue, total,
                actual_workers=max(1, min(4, os.cpu_count() or 1)),
                log=self._log,
                progress=lambda c, t: self.progress.emit(c),
                eta=self.eta.emit,
                indices=indices)
        finally:
            self._mp_cancel = None
            if manager is not None:
                try:
                    manager.shutdown()
                except Exception:
                    pass
```

这里的关键是顺序：

```python
self._mp_cancel = mp_cancel
```

必须在最后一次 `self.cancelled()` 检查之前。

这样：

- 发布之前取消：由线程事件检查捕获。
- 发布之后取消：`cancel()` 能设置进程事件。
- Manager 初始化失败：仍沿用原有线程事件降级路径。

## 【风险】

低。只缩短取消之后的无效工作，不改变正常绘图路径。

建议测试：

1. `get_group_data()` 第一次调用时触发 `runner.cancel()`，后续分组不再加载。
2. 模拟 `mp.Manager()` 初始化期间取消，断言 `run_plot_tasks()` 未调用。
3. 正常绘图过程中取消，断言进程事件被设置。
4. `run_plot_tasks()` 抛出异常时，Manager 仍被关闭。
5. 正常结束和取消结束后，均满足：

```python
assert runner._mp_cancel is None
```

e2e 重点检查最终状态仍为 `cancelled`，且不发出成功完成信号。

---

# ALP-03：映射对话框复用列名读取结果，消除重复元数据读取

**优先级：P1｜高价值 I/O 优化**

## 【为什么】

文件：

- `pro/pipeline/stages.py`
- `pro/pipeline/runner.py`

函数：

- `columns_of()`
- `auto_mapping()`
- `Runner._ask_mappings()`

当前人工映射流程：

```python
cols = {s: stages.columns_of(fp, s) for s in sheets}
suggested = {s: stages.auto_mapping(fp, s) for s in sheets}
```

两者内部都调用了：

```python
get_columns_fast(...)
```

所以每张工作表的逻辑调用次数是：

| 操作 | 当前 | 改进后 |
|---|---:|---:|
| `get_columns_fast()` | 2 | 1 |
| `_sample_df()` | 1 | 1 |
| `_smart_classify_columns()` | 1 | 1 |

假设 30 个文件、每个文件 12 张表：

- 当前列名获取调用：720 次。
- 改进后：360 次。

实际磁盘 I/O 能减少多少取决于 `get_columns_fast()` 内部是否已经有缓存，但重复函数调用本身可以确定。

这里**不建议**直接用：

```python
cols = list(sample_df.columns)
```

因为 `_sample_df()` 和 `get_columns_fast()` 并不保证对空表、重复表头、Excel 特殊列名采取完全相同的处理方式。样本读取失败时，列名识别也仍有可能成功。

正确做法是抽出一个私有的「已有列名 → 推荐映射」函数。

## 【改动】

### 3.1 stages.py：抽出推荐映射内部函数

**旧代码 →**

```python
    try:
        cols = get_columns_fast(fp, sheet if sheet != 'CSV文件' else None, hrow, 'auto', delimiter)
    except Exception:
        return None
    if not cols:
        return None
    rec = _smart_classify_columns(cols, _sample_df(fp, sheet, hrow, delimiter))
    if not rec or 'date_col' not in rec:
        return None
```

**新代码 →**

```python
    try:
        cols = get_columns_fast(fp, sheet if sheet != 'CSV文件' else None, hrow, 'auto', delimiter)
    except Exception:
        return None
    return _auto_mapping_from_columns(fp, sheet, cols, hrow, delimiter)


def _auto_mapping_from_columns(fp, sheet, cols, hrow=0, delimiter=','):
    """基于已读取的列名推荐映射，避免映射对话框重复获取表头。"""
    if not cols:
        return None

    sample = _sample_df(fp, sheet, hrow, delimiter)
    rec = _smart_classify_columns(cols, sample)
    if not rec or 'date_col' not in rec:
        return None
```

其下原有代码：

```python
    fmt = rec.get('format_type') or 'long'
```

及后续 mapping 组装全部保留，自然成为 `_auto_mapping_from_columns()` 的函数体。

特别注意，保留分类器现有调用约定：

```python
_smart_classify_columns(cols, sample)
```

没有：

- 对调参数。
- 使用未经确认的关键字参数。
- 在 `sample is None` 时提前退出。
- 将 `None` 替换为 `pd.DataFrame()`。
- 增加对 `load_col` 的强制存在性判断。
- 修改 `transpose` 和 `convert_accumulated` 的组装语义。

这些约束对保持旧推荐行为很重要。

### 3.2 runner.py：复用对话框已读取的列名

**旧代码 →**

```python
            cols = {s: stages.columns_of(fp, s) for s in sheets}
            suggested = {s: stages.auto_mapping(fp, s) for s in sheets}
```

**新代码 →**

```python
            cols = {s: stages.columns_of(fp, s) for s in sheets}
            suggested = {
                s: stages._auto_mapping_from_columns(fp, s, cols[s])
                for s in sheets
            }
```

## 【风险】

中低。

公开的 `auto_mapping()` 签名不变，`build_mappings()` 的调用方式不变。

需要关注三个兼容性细节：

1. `columns_of()` 会将列名容器转换成 `list`，应验证分类器不依赖其他容器类型。
2. 如果分类器会原地修改传入的列名列表，需要隔离对话框的 `cols[s]`；应先确认 `core.ingest` 实现。
3. 如果已有单测通过 monkeypatch `stages.auto_mapping` 拦截 `_ask_mappings()`，需要同步调整测试替身。

此外，原来第一次获取列名失败、第二次读取成功的偶发路径不再自动重试。若 `get_columns_fast()` 涉及不稳定的网络文件，需要单独考虑重试策略。

建议增加：

```python
assert get_columns_fast.call_count == len(sheets)
assert smart_classify.call_count == len(sheets)
```

以上断言针对所有工作表均有有效列名的情况。

对拍矩阵：

- 普通 CSV。
- 分号 CSV。
- 制表符 CSV。
- Excel 多工作表。
- 空工作表。
- 能读到列名、但样本读取失败。
- 长表、宽表、转置宽表、累计示数表。

特别需要验证：

```python
_smart_classify_columns(cols, None)
```

在原来会被调用的场景中仍然被调用。

---

# ALP-04：将宽表推荐应用的多处 O(n²) 降为 O(n)

**优先级：P1｜宽表场景重点优化**

## 【为什么】

文件：`pro/model/mapping.py`

函数：`MappingState.apply_record()`

当前宽表推荐有三处叠加的线性查找。

### 第一处：列名存在性判断

```python
if name in self.columns:
```

`self.columns` 是列表。每个负荷列都要扫描一次全部列。

### 第二处：负荷列去重

```python
if matched and matched not in loads:
    loads.append(matched)
```

每次都扫描当前已匹配列表。

### 第三处：推荐标记去重

```python
for name in self.form["load_list"]:
    self._mark("load_list", name)
```

而 `_mark()` 内部又有：

```python
if name not in values:
```

对于包含几百、几千个时间点列的转置宽表，这三处都会产生平方级查找。

设：

- `C`：当前工作表列数。
- `L`：推荐的负荷列数。

不考虑 fuzzy 模糊匹配时，当前复杂度约为：

```text
O(C × L + L²)
```

可以改为：

```text
O(C + L)
```

关键是：**集合只用于查找，不用于输出顺序。**

最终 `load_list` 仍然按原工作表顺序生成。

## 【改动】

### 4.1 建立本次推荐使用的局部列名集合

**旧代码 →**

```python
        notes = []

        def resolve(value, label):
            name = str(value or "")

            if not name:
                return ""

            if name in self.columns:
                return name
```

**新代码 →**

```python
        notes = []
        column_set = set(self.columns)

        def resolve(value, label):
            name = str(value or "")

            if not name:
                return ""

            if name in column_set:
                return name
```

集合只在 `apply_record()` 生命周期内有效，不新增实例缓存，避免 `self.columns` 后续被替换时出现陈旧缓存。

### 4.2 负荷列去重与标记批量生成

**旧代码 →**

```python
        loads = []

        for name in load_names(record.get("load_col")):
            matched = resolve(name, "负荷列")

            if matched and matched not in loads:
                loads.append(matched)

        if self.multi:
            selected = set(loads)

            self.form["load_list"] = [
                c for c in self.columns if c in selected
            ]

            for name in self.form["load_list"]:
                self._mark("load_list", name)

        else:
            self.form["load_col"] = loads[0] if loads else ""
            self._mark("load_col", self.form["load_col"])
```

**新代码 →**

```python
        loads = []
        selected = set()

        for name in load_names(record.get("load_col")):
            matched = resolve(name, "负荷列")

            if matched and matched not in selected:
                selected.add(matched)
                loads.append(matched)

        if self.multi:
            # 输出仍按工作表原始列顺序；集合只负责成员判断。
            self.form["load_list"] = [
                c for c in self.columns if c in selected
            ]

            if self.form["load_list"]:
                # 与逐个 _mark() 一致：保持顺序，并去除重复列名。
                self.marks["load_list"] = list(
                    dict.fromkeys(self.form["load_list"])
                )

        else:
            self.form["load_col"] = loads[0] if loads else ""
            self._mark("load_col", self.form["load_col"])
```

这里没有直接写：

```python
self.marks["load_list"] = self.form["load_list"]
```

原因有两个：

1. 推荐标记与表单应当是两个独立列表，不能共享可变引用。
2. 原 `_mark()` 对重复名称有去重行为。

## 【风险】

低。

不改变 fuzzy 调用顺序，不改变 notes 生成顺序，不改变长表取第一个成功匹配负荷列的行为。

需要专门测试顺序：

```python
state = MappingState(
    columns=["日期", "P3", "P1", "P2"]
)

assert state.apply_record({
    "date_col": "日期",
    "format_type": "wide",
    "load_col": ["P2", "P1", "P1", "P3"],
})

assert state.form["load_list"] == ["P3", "P1", "P2"]
assert state.marks["load_list"] == ["P3", "P1", "P2"]
```

另测：

- 工作表自身存在重复列名。
- 空负荷列表不产生 `marks["load_list"]`。
- 两个历史列名 fuzzy 匹配到同一个实际列名。
- `undo()` 后恢复的表单、标记完全一致。
- `long` 模式仍使用首个有效负荷列。

性能测试建议覆盖 96、288、1000、5000 列。

注意：本项优化的是**精确匹配与去重**，不会消除模糊匹配本身的字符串相似度计算成本。

---

# ALP-05：修复真实列名前后包含空格时无法提交映射

**优先级：P1｜真实数据边界问题**

## 【为什么】

文件：`pro/model/mapping.py`

函数：`MappingState.result()`

当前列名的处理方式不一致：

- `__init__()`：保留原始列名。
- `set_field()`：按原始列名检查。
- `apply_record()`：按原始列名匹配。
- `result()`：对部分列名调用 `.strip()`。

例如 Excel 的列名是：

```python
[" 日期 ", "时间 ", " 负荷(kW)"]
```

界面可以成功选择：

```python
state.set_field("date_col", " 日期 ")
```

但提交时：

```python
date = str(form["date_col"] or "").strip()
```

变成：

```python
"日期"
```

随后却检查：

```python
if date not in self.columns:
```

因此一个从下拉框合法选中的真实列名，提交时反而被判定为不存在。

更隐蔽的情况是：

```python
["日期", " 日期 "]
```

用户选择第二列，提交时可能悄悄变成第一列。

这是比直接报错更严重的数据正确性问题。

修复原则：

1. 优先保留完全匹配的真实列名。
2. 原始值不匹配时，继续支持旧的 `.strip()` 容错。
3. 空字符串和纯空白仍视为未选择。

## 【改动】

### 5.1 日期列：增加局部规范化函数

**旧代码 →**

```python
        date = str(form["date_col"] or "").strip()

        if not date:
            raise MappingError("必须选择日期列！")
```

**新代码 →**

```python
        def selected_name(value):
            raw = str(value or "")
            stripped = raw.strip()

            if not stripped:
                return ""

            # 真实表头可能带空格；优先保留用户选择的精确列名。
            return raw if raw in self.columns else stripped

        date = selected_name(form["date_col"])

        if not date:
            raise MappingError("必须选择日期列！")
```

### 5.2 长表负荷列

**旧代码 →**

```python
            load = str(form["load_col"] or "").strip()

            if not load:
                raise MappingError("必须选择负荷列！")
```

**新代码 →**

```python
            load = selected_name(form["load_col"])

            if not load:
                raise MappingError("必须选择负荷列！")
```

### 5.3 时间列和资产列

**旧代码 →**

```python
            loads = [load]
            time = str(form["time_col"] or "").strip() or None

        asset = str(form["asset_col"] or "").strip() or None
```

**新代码 →**

```python
            loads = [load]
            time = selected_name(form["time_col"]) or None

        asset = selected_name(form["asset_col"]) or None
```

宽表的 `load_list` 原本就是从 `self.columns` 中筛选得到的，因此无需修改。

## 【风险】

低，但属于有意修复错误行为，应有明确回归测试。

```python
state = MappingState(
    columns=["日期", " 日期 ", "负荷", " 负荷 "],
    initial_format="long",
)

state.set_field("date_col", " 日期 ")
state.set_field("load_col", " 负荷 ")

result = state.result()

assert result["date_col"] == " 日期 "
assert result["load_col"] == [" 负荷 "]
```

还要覆盖：

| 输入情况 | 预期 |
|---|---|
| 空日期列 | 原有 MappingError |
| 日期列仅为空格 | 原有 MappingError |
| 原始列名确实带前后空格 | 保留原名 |
| 原始列名不带空格，恢复的表单值带空格 | 沿用旧 strip 容错 |
| `"日期"` 与 `" 日期 "` 同时存在 | 精确选择哪一列就返回哪一列 |
| 空可选时间列、资产列 | 返回 `None` |

对拍需要检查 downstream 的实际 DataFrame 列索引。若 `core.ingest` 读取数据时还会自行 strip，应同步核实其列名约定，但不建议在本批次擅自统一清洗全部列名。

---

# ALP-06：优化 best_match，保留旧版匹配分数与并列裁决

**优先级：P1｜低风险热点优化**

## 【为什么】

文件：`pro/model/mapping.py`

函数：`best_match()`

当前实现：

```python
columns = [str(c) for c in columns]
```

无论输入是否已经是字符串列表，都会重新构造完整列表。

但在主要调用链中：

```python
MappingState.__init__()
```

已经执行过：

```python
self.columns = [str(c) for c in columns]
```

所以大多数时候是重复转换。

另外，每个候选列都会重新执行：

```python
target.lower()
```

假设历史配置中有 300 个需要模糊匹配的负荷列，每次有 1000 个候选列，就可能出现约 30 万次针对目标字符串的重复小写转换。

更重要的是，优化不能破坏以下旧语义：

- 完全匹配优先于大小写不敏感匹配。
- 相同分数保留最先出现的列。
- 阈值使用 `>= 0.6`。
- `SequenceMatcher` 的参数顺序不变。
- 未达到阈值时返回 `(target, 0.0)`。

## 【改动】

**旧代码 →**

```python
    target = str(target or "")
    columns = [str(c) for c in columns]

    if target in columns:
        return target, 1.0

    best_score = 0.0
    best_col = None

    for col in columns:
        score = SequenceMatcher(
            None,
            target.lower(),
            col.lower(),
        ).ratio()

        if score > best_score:
            best_score = score
            best_col = col
```

**新代码 →**

```python
    target = str(target or "")

    # MappingState 的列名通常已经是字符串列表，避免重复构造。
    if not (
        isinstance(columns, (list, tuple))
        and all(type(c) is str for c in columns)
    ):
        columns = [str(c) for c in columns]

    if target in columns:
        return target, 1.0

    target_lower = target.lower()
    best_score = 0.0
    best_col = None

    for col in columns:
        score = SequenceMatcher(
            None,
            target_lower,
            col.lower(),
        ).ratio()

        if score > best_score:
            best_score = score
            best_col = col

            # 精确匹配已在上面检查；相似度 1.0 不可能再提高。
            if best_score == 1.0:
                break
```

后面的阈值与返回值逻辑保持不变。

这里保留对普通 iterable 和生成器的支持，没有直接写成：

```python
if target in columns:
```

然后再遍历任意输入，因为当 `columns` 是生成器时，前面的成员检查可能消耗掉它。

同时，`all(...)` 本身仍需一次线性扫描，因此这里主要避免的是列表分配、逐项字符串转换，以及重复的小写处理，而不是消除所有预扫描。建议用实际列数做微基准，不预设必然的加速倍数。

## 【风险】

极低。

特别不建议为了复用 `SequenceMatcher` 的内部索引而写成：

```python
SequenceMatcher(None, col.lower(), target_lower)
```

`SequenceMatcher.ratio()` 在部分输入下与参数顺序有关。调换顺序有可能改变历史匹配结果。

回归用例：

```python
assert best_match("A", ["a", "A"]) == ("A", 1.0)

assert best_match("a", ["A", "a"]) == ("a", 1.0)

assert best_match("负荷", []) == ("负荷", 0.0)

assert best_match("123", [123, 456]) == ("123", 1.0)

assert best_match(
    "日期",
    (c for c in ["资产", "日期"]),
) == ("日期", 1.0)
```

建议再做一次旧版与新版的随机差分测试：

```python
assert old_best_match(target, columns) == best_match(
    target, columns
)
```

覆盖：

- 中文。
- 英文大小写。
- 数字列名。
- 重复列名。
- 相似度并列。
- 相似度接近阈值。
- 长度超过 200 的字符串，确保没有改变 `SequenceMatcher` 默认 `autojunk` 行为。

---

# ALP-07：消除对话框摘要的二次复制及重复字段覆盖

**优先级：P2｜零业务语义变化的清理**

## 【为什么】

文件：

- `pro/pipeline/runner.py`
- `pro/pipeline/stages.py`

函数：

- `Runner._dialog_summaries()`
- `summary_to_dict()`

`summary_to_dict()` 已经包含：

```python
'asset_value': s.asset_value,
'month_str': s.month_str,
'sheet_name': s.sheet_name,
```

并且每次调用都返回新字典。

但 `_dialog_summaries()` 又执行：

```python
item = dict(stages.summary_to_dict(summary))
```

随后把相同三个字段重新赋值。

也就是每个分组当前执行：

1. 构建摘要字典。
2. 复制整个摘要字典。
3. 再覆盖三个已有字段。
4. append。

如果扫描得到 10000 个分组，就有 10000 次完全多余的字典复制和 30000 次重复覆盖。

同时，这还造成 DTO 字段定义分散在两个模块中的维护负担。

## 【改动】

文件：`pro/pipeline/runner.py`

**旧代码 →**

```python
        result = []
        for summary in self.summaries:
            item = dict(stages.summary_to_dict(summary))
            item['asset_value'] = summary.asset_value
            item['month_str'] = summary.month_str
            item['sheet_name'] = summary.sheet_name
            result.append(item)
        return result
```

**新代码 →**

```python
        return [stages.summary_to_dict(s) for s in self.summaries]
```

`_dialog_summaries()` 本身保留，继续作为预览和确认的数据适配入口。

## 【风险】

极低。

前提是 `stages.summary_to_dict()` 维持当前所示的「每次创建新字典」契约。

建议添加结构测试：

```python
items = runner._dialog_summaries()

assert items == [
    stages.summary_to_dict(s)
    for s in runner.summaries
]
```

以及契约字段测试：

```python
assert {
    "file_path",
    "file_name",
    "sheet_name",
    "asset_value",
    "month_str",
    "date_count",
    "time_points",
    "min_val",
    "max_val",
} == set(items[0])
```

再验证调用之间不存在共享字典：

```python
first = runner._dialog_summaries()
second = runner._dialog_summaries()

assert first[0] is not second[0]
```

这里**不建议**进一步把对话框摘要永久缓存到 Runner 实例，因为 QML 应答往返中的可变对象所有权尚未得到验证。保留当前 `_preview_confirm_loop()` 内一次生成、多次复用的方式即可。

---

# ALP-08：修复 scan_all 只有任务完成后才能响应取消的问题

**优先级：P1｜建议独立提交并做并发回归**

## 【为什么】

文件：`pro/pipeline/stages.py`

函数：`scan_all()`

当前实现：

```python
for fut in as_completed(futures):
    if cancel_event is not None and cancel_event.is_set():
```

这里存在两个容易被忽略的问题。

### 问题一：正在执行的扫描可能收不到取消

`as_completed()` 在没有任何任务完成时会一直等待。

如果只有一个任务：

```text
主扫描线程进入 as_completed()
         ↓
worker 开始读取大文件
         ↓
用户点击取消
         ↓
Runner._cancel 已设置
         ↓
scan_all() 仍在等待任务完成
         ↓
worker 自己的 ce 始终没有被设置
```

如果 worker 依赖自己的 `ce` 实现协作式取消，就可能形成“等待 worker 完成之后才能通知 worker 取消”的错误时序。

### 问题二：120 秒超时实际上不起作用

```python
res = fut.result(timeout=120)
```

进入此处的 future 已经由 `as_completed()` 判定为完成。

因此这里的 `timeout=120` 不是实际的扫描超时保护。

### 设计选择

保留原有：

- `ThreadPoolExecutor`。
- 每个 task 独立的 `threading.Event()`。
- worker task tuple。
- 正常路径的 `as_completed()` 完成顺序。
- 进度回调。
- `summaries.sort()`。
- 上下文管理器等待运行中线程正常退出的语义。

只在调用方提供取消事件时，使用一个轻量监视线程将全局取消传播至 worker 的局部取消事件。

相比直接替换为 `wait(..., FIRST_COMPLETED)`，这个方案避免改变批量同时完成时的 future 消费机制，对既有对拍更友好。代价是每次可取消扫描增加一个短生命周期线程。

## 【改动】

### 8.1 增加可取消的完成迭代器

**旧代码 →**

```python
def scan_all(mappings, shared_cache=None, workers=1, cancel_event=None,
             log=None, progress=None):
```

**新代码 →**

```python
_CANCEL_POLL_SECONDS = 0.1


def _scan_completed(futures, cancel_events, cancel_event):
    """保持 as_completed 的消费方式，同时及时向 worker 传播取消。"""
    if cancel_event is None:
        yield from as_completed(futures)
        return

    stopped = threading.Event()

    def propagate_cancel():
        while not stopped.is_set():
            if cancel_event.is_set():
                for ce in cancel_events.values():
                    ce.set()
                for fut in futures:
                    fut.cancel()
                return
            stopped.wait(_CANCEL_POLL_SECONDS)

    watcher = threading.Thread(
        target=propagate_cancel,
        name='LoomGridScanCancel',
        daemon=True,
    )
    watcher.start()
    try:
        yield from as_completed(futures)
    finally:
        stopped.set()
        watcher.join()


def scan_all(mappings, shared_cache=None, workers=1, cancel_event=None,
             log=None, progress=None):
```

### 8.2 提交任务前检查取消，接入监视器

**旧代码 →**

```python
    if not tasks:
        return summaries, notes

    with ThreadPoolExecutor(max_workers=max(1, int(workers))) as executor:
        futures = {executor.submit(_scan_file_worker, t): (t[0], t[1]) for t in tasks}
        for fut in as_completed(futures):
            if cancel_event is not None and cancel_event.is_set():
                for ce in cancel_events.values():
                    ce.set()
                executor.shutdown(wait=False, cancel_futures=True)
                break
```

**新代码 →**

```python
    if not tasks or (cancel_event is not None and cancel_event.is_set()):
        return summaries, notes

    with ThreadPoolExecutor(max_workers=max(1, int(workers))) as executor:
        futures = {executor.submit(_scan_file_worker, t): (t[0], t[1]) for t in tasks}
        completed = _scan_completed(futures, cancel_events, cancel_event)
        for fut in completed:
            if cancel_event is not None and cancel_event.is_set():
                for ce in cancel_events.values():
                    ce.set()
                executor.shutdown(wait=False, cancel_futures=True)
                completed.close()
                break
```

### 8.3 去掉无效超时参数

**旧代码 →**

```python
            try:
                res = fut.result(timeout=120)
            except Exception as e:
```

**新代码 →**

```python
            try:
                # as_completed 只产出已完成的 future，此处无需再次设置超时。
                res = fut.result()
            except Exception as e:
```

### 8.4 确保回调异常等路径也及时释放监视线程

为了避免 `progress()`、`log()` 或摘要转换抛异常时依赖生成器自动回收，建议配套使用 `contextlib.closing`。

**旧代码 →**

```python
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
```

**新代码 →**

```python
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack, closing
```

同时，将 **8.2 的新代码最终采用下面这个版本**，即该处实际只需执行一次替换：

```python
    if not tasks or (cancel_event is not None and cancel_event.is_set()):
        return summaries, notes

    with ExitStack() as stack:
        executor = stack.enter_context(
            ThreadPoolExecutor(max_workers=max(1, int(workers)))
        )
        futures = {executor.submit(_scan_file_worker, t): (t[0], t[1]) for t in tasks}
        completed = stack.enter_context(closing(
            _scan_completed(futures, cancel_events, cancel_event)
        ))
        for fut in completed:
            if cancel_event is not None and cancel_event.is_set():
                for ce in cancel_events.values():
                    ce.set()
                executor.shutdown(wait=False, cancel_futures=True)
                break
```

`ExitStack` 按逆序释放资源，先关闭完成迭代器和监视线程，再退出线程池。

## 【风险】

中。这是本批次唯一建议单独做并发验证的改动。

**该改动提供的是及时传播协作式取消，不是强制终止 Python 线程，也不是硬性 120 秒超时。**

如果底层正在不可中断地执行 Excel 解压、文件系统读取或第三方库调用，仍然需要等待它返回。保留等待运行中线程结束的行为，可以避免已取消的 worker 在 Runner 完成后继续写入共享缓存。

必须增加以下确定性的并发测试。

### 测试 A：单任务阻塞期间取消

模拟 worker：

```python
def fake_worker(task):
    ce = task[4]
    started.set()

    if not ce.wait(timeout=3):
        raise AssertionError("worker 未收到取消")

    return []
```

测试顺序：

1. 另一个线程执行 `scan_all()`。
2. 等待 `started`。
3. 设置全局 `cancel_event`。
4. 断言 worker 在测试截止时间之前收到自己的 `ce`。
5. 断言扫描结束。

这是旧代码最容易失败的场景。

### 测试 B：取消时仍有大量排队任务

- `workers=1`。
- 100 个任务。
- 第一个任务阻塞。
- 触发取消。
- 确认没有必要继续执行全部 100 个任务。

### 测试 C：正常路径一致性

- `cancel_event=None`。
- `cancel_event` 已提供但不触发。
- `workers=1` 和 `workers=4`。
- 混合成功、异常、跳过、日期丢弃。

比对：

```python
summaries
notes
progress_calls
```

其中并发场景的日志顺序应按原测试契约处理，不能把原本不保证的线程完成顺序误当作确定顺序。

### 测试 D：资源释放

- `progress()` 主动抛异常。
- `log()` 主动抛异常。
- 正常完成。
- 用户取消。

结束后检查不存在残留的 `LoomGridScanCancel` 线程。

---

# 二、本批次刻意不改的地方

以下几个位置看上去也有优化空间，但缺少上游或下游协议，目前直接修改反而可能破坏对拍。

| 位置 | 暂不修改的理由 |
|---|---|
| `auto_mapping()` 要求 `load_col` 非空 | 未提供 `_smart_classify_columns()` 的完整返回契约，不能断定所有格式都必须在此阶段有非空负荷列 |
| `_sample_df()` 失败后直接停止推荐 | 分类器可能支持只依赖列名识别，不能擅自禁止 `_smart_classify_columns(cols, None)` |
| `auto_mapping()` 吞掉所有分类器异常 | 会把真实编程错误伪装成“无法识别”，改变现有异常传播语义 |
| `_ask_mappings()` 的 `apply_all_files` | 当前直接复用前一个文件的 sheet 映射，跨工作表名称时值得专项审查，但复用规则需要对照旧版 Fusion |
| `MappingState.snapshot()` 的 deepcopy | `form`、`marks` 含嵌套列表，直接换成浅复制可能破坏撤销隔离 |
| `pack_mapping_reply()` 的 deepcopy | 涉及 QML 应答边界及 `__base_mapping`，没有完整所有权契约前不应移除 |
| `Runner._run()` 的 `files = list(spec.files)` | 可能承担运行开始时冻结输入快照的职责，不宜只为了少一次 list 复制而移除 |
| `summary_to_dict()` 的 NaN / Inf 清洗 | 可能改变 QML、JSON 和对拍中的数值语义，需要统一序列化协议 |
| 扫描结果增加额外排序键 | 当前只按月份、资产排序，新增文件名或工作表排序会改变相同分组键的相对顺序及后续分组索引 |

另外，`pack_mapping_reply()` 中的 `encoding` 明明独立传递，但所给 `_ask_mappings()` 并未消费它，而 preload 使用的是 `spec.csv_encoding`。这是一个值得跟踪的跨层协议疑点。由于没有提供 Bridge、扫描 worker 和 DataProvider 的编码传递实现，本批次不建议直接把 encoding 塞进 mapping，避免破坏明确写在文档里的旧协议。

---

# 三、建议合入顺序与验收门槛

建议拆成 4 个独立 commit，便于失败时定位和回退。

| Commit | 包含编号 | 验收重点 |
|---|---|---|
| 1. Fix runner failure accounting | ALP-01、ALP-07 | 失败记录、完成页 payload、摘要 DTO |
| 2. Optimize mapping resolution | ALP-04、ALP-05、ALP-06 | 映射字段、推荐标记、撤销、相似度对拍 |
| 3. Reuse mapping column metadata | ALP-03 | 列名读取次数、分类器调用约定、CSV / Excel 对拍 |
| 4. Harden cooperative cancellation | ALP-02、ALP-08 | 初始化取消、扫描取消、绘图取消、资源释放 |

## 最终验收清单

| 项目 | 通过标准 |
|---|---|
| 既有 pytest | 1336 条全部通过 |
| 既有 e2e | 9 个场景全部通过 |
| 原有正常数据对拍 | mapping、summary、分组索引、绘图参数一致 |
| 全部加载失败 | 失败记录不再翻倍 |
| 真实带空格表头 | 返回用户实际选择的列名 |
| 智能分类调用约定 | 参数顺序、样本为空时的行为不变 |
| 负荷列推荐 | 顺序、去重、marks、undo 保持一致 |
| 映射列名获取 | 每个有效工作表仅调用一次 `get_columns_fast()` |
| 扫描取消 | 不需要先完成一个任务才能通知运行中的 worker |
| 生成取消 | 不再因 Manager 初始化产生取消丢失 |
| 资源生命周期 | 无残留监视线程、无失效 Manager 事件引用 |

**综合建议：ALP-01、ALP-04、ALP-06、ALP-07 是本批次最适合优先落地的低风险补丁；ALP-03 是最值得做实际 I/O 基准的优化；ALP-02 和 ALP-08 则应作为完整的取消链路修复一起验收。**