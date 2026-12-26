# LoomGrid 服务层深度审查 · 批 6b

本批建议落地 **8 条改动，编号 SRV-09～SRV-16**。优先解决会导致取错数据、算错容量、丢失任务结束事件的问题，其次处理内存控制和计算性能。

以下基于所提供的源码静态审查，行号按贴出的文件内容定位，以旧代码块为精确替换锚点。未实际运行仓库的 pytest、e2e 和对拍，因此回归部分列出建议验证项，不将其表述为已通过。

## 一、审查结论总览

| 编号 | 文件 | 核心问题 | 主要维度 | 优先级 | 改动风险 |
|---|---|---|---|---|---|
| SRV-09 | provider.py | 缓存键丢失负荷列顺序、遗漏跨日归属配置 | 正确性 | P0 | 低 |
| SRV-10 | provider.py | 宽表混用索引标签与位置，可能静默取错行 | 正确性 | P0 | 低 |
| SRV-11 | tasks.py | 终态与结束事件非原子提交，增量读取反复全表扫描 | 并发、性能 | P0 | 低 |
| SRV-12 | capacity.py | 满载容量把缺失侧、非有限侧当成有效配对 | 正确性 | P0 | 低 |
| SRV-13 | pvfeedback.py | 乱序重排发生在维度校验之前，可能静默丢列 | 正确性、健壮性 | P0 | 低 |
| SRV-14 | provider.py | LRU 同键覆盖重复计费，超大对象突破内存上限 | 内存、性能 | P1 | 中低 |
| SRV-15 | export.py | CSV 表头并集使用列表查重，宽表导出退化 | 性能 | P1 | 极低 |
| SRV-16 | loadsim.py | 光伏叠加重复构造相同月份的出力曲线 | 性能、可维护性 | P2 | 极低 |

**本批遵守的边界：**

- 不修改任何公开函数签名或类的公开方法签名。
- 不引入新依赖，不引入 UI 框架。
- 不修改 `DemandBasis` 枚举、容量与吞吐量的业务定义。
- 不修改 25 个行业模板、随机数生成器及随机数消费顺序。
- 不修改光伏返送的整格差分公式。
- 不修改任务事件名称、序号起点、返回结构。
- 不修改 `services/__init__.py`。

---

# SRV-09 · 修复缓存键丢失负荷列顺序及跨日归属配置

**优先级：P0｜风险：低｜涉及文件：`services/provider.py`**

### 【为什么】

位置：

- `DataProvider._cache_key`，约 L108–137
- `DataProvider._group_key`，约 L139–157
- `DataProvider._load_group_data`，约 L300–365

存在两个能够导致**缓存命中但结果错误**的问题。

#### 问题 A：`sorted(load)` 抹掉具有业务含义的列顺序

当前：

```python
load = tuple(sorted(load))
```

这意味着以下两个映射的缓存键相同：

```python
{"load_col": ["00:00", "00:15", "00:30"]}
{"load_col": ["00:30", "00:15", "00:00"]}
```

但在实际取数中：

- 普通宽表按 `load_cols` 选择数据。
- 累计宽表将 `load_cols` 传给差分函数。
- 长表在 `load_col` 为列表时直接取第一项。

尤其是长表：

```python
{"load_col": ["有功功率", "无功功率"]}
{"load_col": ["无功功率", "有功功率"]}
```

这两次实际读取的是**完全不同的物理量**，却可能复用同一份分组结果。

另外，混合整数列名和字符串列名时，`sorted()` 本身还可能抛出 `TypeError`。

#### 问题 B：遗漏 `midnight_24_belongs_to`

长表解析已经读取：

```python
midnight_24_belongs_to=mapping.get('midnight_24_belongs_to', 'auto'),
```

但缓存键未包含该字段。

用户调整 24:00 的日期归属策略后，可能继续命中旧结果。月末、年末数据尤其容易受影响。

这个配置属于**分组解析语义**，无需因此复制一份原始 DataFrame 文件缓存。

### 【改动】

分两处精确替换。

#### 替换 1：保留负荷列顺序

**旧代码：**

```python
        if isinstance(load, list):
            load = tuple(sorted(load))
```

**→ 新代码：**

```python
        if isinstance(load, list):
            # 列顺序参与取数语义：长表取首列，宽表按指定顺序选列、
            # 推算时间标签及执行累计示数差分，不能排序后作为缓存键。
            load = tuple(load)
```

#### 替换 2：将跨日归属策略加入分组缓存键

**旧代码：**

```python
        return (
            self._cache_key(summary.file_path, summary.sheet_name, summary.mapping),
            getattr(summary, 'month_str', None),
            getattr(summary, 'asset_value', None),
        )
```

**→ 新代码：**

```python
        return (
            self._cache_key(summary.file_path, summary.sheet_name, summary.mapping),
            getattr(summary, 'month_str', None),
            getattr(summary, 'asset_value', None),
            # 24:00 的跨日归属影响长表解析、月份筛选及最终宽表，
            # 但不影响原始文件读取，因此只加入分组缓存键。
            summary.mapping.get('midnight_24_belongs_to', 'auto'),
        )
```

### 【风险】

主要风险是旧测试如果错误地将“负荷列排列不同”视为相同缓存键，需要修正测试断言。

建议增加：

| 测试场景 | 预期 |
|---|---|
| 长表 `load_col=["A","B"]` 改为 `["B","A"]` | 两次取得不同负荷列 |
| 累计宽表修改列排列 | 不复用旧分组结果 |
| 修改 `midnight_24_belongs_to` | 分组缓存未命中，重新解析 |
| 未指定跨日策略与显式 `"auto"` | 分组键相同 |
| 重复提交内容和顺序完全一致的 mapping | 正常命中缓存 |
| `load_col=[1, "02:00"]` | 构造缓存键不抛排序异常 |

不需要迁移持久化缓存，因为这里使用的是进程内缓存。

---

# SRV-10 · 修复宽表筛选混用索引标签与位置索引

**优先级：P0｜风险：低｜涉及文件：`services/provider.py`**

### 【为什么】

位置：`DataProvider._load_group_data` 普通宽表分支，约 L305–334。

当前逻辑：

```python
idxs = df.index[mask]
```

得到的是 **DataFrame 的索引标签**，随后却用：

```python
dser.iloc[i]
sub_df.iloc[idxs]
```

按**位置索引**取数据。

只有在索引恰好为连续、从零开始且未重排的 `RangeIndex` 时，两者才等价。

而该服务明确支持外部注入 DataFrame：

- `inject_raw_file()`
- `preload_file(..., df=...)`
- `preload_all_groups(..., preloaded_dfs=...)`

这些 DataFrame 很可能经过筛选、拼接、去重，未必保持默认索引。

典型反例：

```python
df.index = [1, 0]
```

如果筛选命中第一行：

```python
df.index[mask]  # 得到 1
df.iloc[1]      # 实际取到第二行
```

这比越界更加危险，因为**不报错，但读取了其他日期或资产的数据**。

如果索引为 `[100, 101]`，则会直接产生位置越界异常。

### 【改动】

**旧代码：**

```python
                    mask = (yms == s.month_str) & (asset_ser == s.asset_value)
                    idxs = df.index[mask]
                    if not len(idxs):
                        return None, f"未找到月份 '{s.month_str}' 且资产 '{s.asset_value}' 的数据"
                    dates = [_fmt_date(dser.iloc[i]) for i in idxs]
                    sub = sub_df.iloc[idxs]
```

**→ 新代码：**

```python
                    mask = (yms == s.month_str) & (asset_ser == s.asset_value)
                    # 下游使用 iloc，必须传位置索引，不能传 df.index 的标签。
                    # 外部注入的 DataFrame 可能保留非连续、重复或字符串索引。
                    idxs = np.flatnonzero(mask.to_numpy(dtype=bool, na_value=False))
                    if idxs.size == 0:
                        return None, f"未找到月份 '{s.month_str}' 且资产 '{s.asset_value}' 的数据"
                    dates = [_fmt_date(value) for value in dser.iloc[idxs]]
                    sub = sub_df.iloc[idxs]
```

### 【风险】

依赖 `mask` 为与原表行序一致的 pandas Series；当前两个筛选分量均来源于同一 DataFrame，符合该条件。

建议参数化覆盖：

```python
[
    [0, 1, 2],
    [10, 20, 30],
    [2, 0, 1],
    ["a", "b", "c"],
    [7, 7, 8],
]
```

对每种索引验证：

- 相同的原始行内容必须返回相同的 `load_array`。
- `date_labels` 与每行负荷严格对应。
- 不混入其他资产和月份。
- 无结果时保留原中文错误信息。
- 含缺失资产或日期的筛选行不应产生布尔转换异常。

**重点是验证数据内容，而不仅仅是验证 shape。** 错行时 shape 完全可能正确。

---

# SRV-11 · 原子提交任务终态和结束事件，消除增量读取全表扫描

**优先级：P0｜风险：低｜涉及文件：`services/tasks.py`**

### 【为什么】

位置：

- `TaskStore.finish`，约 L81–94
- `TaskStore.fail`，约 L95–105
- `TaskStore.events_since`，约 L106–113

这里有一个实际的 WebSocket 丢事件窗口，以及一个随任务规模增长的性能问题。

#### 问题 A：状态已经结束，但结束事件尚未入表

当前 `finish()` 在锁内更新：

```python
t["status"] = "done"
```

然后释放锁，再调用：

```python
self.emit(tid, "done", result)
```

两个动作之间，恰好可能出现以下时序：

| 时刻 | 后台任务线程 | WebSocket 线程 |
|---|---|---|
| T1 | 写入 result 和 done 状态 | |
| T2 | 释放锁 | |
| T3 | | 调用 `events_since()` |
| T4 | | 得到 `([], True)`，结束订阅 |
| T5 | 追加 done 事件 | |

最终表现：任务成功，文件已经生成，但客户端没有收到 `done` 事件。

`fail()` 同样存在这一问题。

现有锁已经是 `threading.RLock()`，可以直接在外层锁内调用 `emit()`，无需引入新的锁或修改事件协议。

#### 问题 B：增量读取每次遍历全部事件

当前：

```python
evs = [e for e in t["events"] if e["seq"] > seq]
```

事件序号由：

```python
len(t["events"]) + 1
```

产生，而且事件列表从不删除头部、从不跳号。

因此，序号和列表位置之间已经存在确定映射：

```python
events[seq:]
```

假设任务生成了 10,000 个事件，客户端每增加一个事件就读取一次，旧实现累计约检查 5,000 万个事件项。

直接切片只需复制新增项。

### 【改动】

共三处。

#### 替换 1：成功终态与 done 事件原子提交

**旧代码：**

```python
            t["result"] = result
            t["status"] = "done"
            t["updated_at"] = time.time()
        self.emit(tid, "done", result)
```

**→ 新代码：**

```python
            t["result"] = result
            t["status"] = "done"
            # RLock 允许 emit 重入；终态与结束事件必须一次对读者可见。
            # updated_at 由 emit 统一更新。
            self.emit(tid, "done", result)
```

#### 替换 2：失败终态与 stage.error 事件原子提交

**旧代码：**

```python
            t["status"] = "failed"
            t["error"] = error
            t["updated_at"] = time.time()
        # failed 直接透传，前端不用再拼一次
        self.emit(tid, "stage.error", {"error": error, "failed": failed or []})
```

**→ 新代码：**

```python
            t["error"] = error
            t["status"] = "failed"
            # 与 finish 一致：避免订阅端读到终态却遗漏最后一条事件。
            self.emit(tid, "stage.error", {"error": error, "failed": failed or []})
```

#### 替换 3：增量读取改为直接切片

**旧代码：**

```python
            evs = [e for e in t["events"] if e["seq"] > seq]
            return evs, t["status"] in ("done", "failed")
```

**→ 新代码：**

```python
            # seq 从 1 连续递增，事件列表只追加、不裁剪。
            # 已消费 seq 条，下一条恰好位于列表位置 seq。
            # 负游标沿用旧行为：回放全部事件。
            evs = t["events"][max(0, seq):]
            return evs, t["status"] in ("done", "failed")
```

### 【风险】

切片优化依赖两条现有不变量：

1. 序号从 1 连续递增。
2. 事件列表只追加，不进行头部裁剪或外部修改。

将来若改成有界事件环形缓冲区，需要重新引入基准序号，不能继续直接使用绝对序号切片。

建议验证：

| 测试 | 预期 |
|---|---|
| `events_since(tid, -1)` | 回放全部 |
| `events_since(tid, 0)` | 回放全部 |
| 已有 10 条事件，传入 `seq=9` | 只返回第 10 条 |
| `seq=10` 或 `seq=100` | 空列表 |
| 并发 `finish()` 与 `events_since()` | 看到终态时，相应未消费的 done 事件已经存在 |
| 并发 `fail()` 与 `events_since()` | 同上，事件为 stage.error |
| 失败事件包含多个 failed 项 | payload 结构不变 |
| 任务清理与结束并发 | 不发生结束状态和事件分离 |

并发回归建议使用 `threading.Event` 人为暂停 `emit()`，而不是依赖 `sleep()` 碰运气。

**范围说明：** 本条修复 `finish()/fail()` 与加锁读取之间的竞态；不擅自改变 `set_status()` 的现有自由状态设置协议。

---

# SRV-12 · 修复 full_load 当日缺失侧被误判为有效配对

**优先级：P0｜风险：低｜涉及文件：`services/capacity.py`**

### 【为什么】

位置：`daily_demand_series()` 的 `full_load` 分支，约 L126–144。

代码注释已经明确规定：

> 只有两侧都有限的才配对。

当前修复只解决了**充放段数量不同**的问题：

```python
n_pairs = min(len(charge_segs), len(discharge_segs))
```

但没有解决**配对段内部天数不同**的问题。

例如：

```python
charge_segs = [np.array([100.0, 200.0])]
discharge_segs = [np.array([80.0])]
```

当前第二天：

```python
cv = 200.0
dv = float('inf')
pair_min = min(200.0, float('inf'))
```

结果为 `200.0`，即把第二天根本不存在的放电空间配成了有效循环。

另外，Python 的 `min()` 遇到 NaN 会出现顺序相关行为：

```python
min(100.0, float("nan"))  # 100.0
min(float("nan"), 100.0)  # nan
```

这会使充、放两侧交换后产生不对称的处理结果。

### 【改动】

**旧代码：**

```python
            n_pairs = min(len(charge_segs), len(discharge_segs))
            best = 0.0
            for i in range(n_pairs):
                cv = float(charge_segs[i][d]) if d < len(charge_segs[i]) else float('inf')
                dv = float(discharge_segs[i][d]) if d < len(discharge_segs[i]) else float('inf')
                pair_min = min(cv, dv)
                if pair_min != float('inf'):
                    best = max(best, pair_min)
            out[d] = best
```

**→ 新代码：**

```python
            best = 0.0
            for charge, discharge in zip(charge_segs, discharge_segs):
                # 段存在不代表当天存在；缺任意一侧都不能形成有效配对。
                if d >= len(charge) or d >= len(discharge):
                    continue
                cv = float(charge[d])
                dv = float(discharge[d])
                if not (np.isfinite(cv) and np.isfinite(dv)):
                    continue
                best = max(best, min(cv, dv))
            out[d] = best
```

### 【风险】

这是针对既有业务定义的实现修正，不改变满载利用率公式：

\[
D_d=\max_i\left(\min(C_{i,d},P_{i,d})\right)
\]

只允许当天两侧均存在且有限的配对成为候选。

以下行为保持：

- 非对称段数时，不配对多出来的单侧段。
- 没有有效配对时返回 `0.0`。
- `best` 初始值仍为零。
- 不修改 `min_feasible`。
- 不修改 `drop_zero_placeholders` 默认值。
- 不修改 `_n_days()` 的天数选择策略。

建议验证：

| 充电段 | 放电段 | full_load 预期 |
|---|---|---|
| `[[100,200]]` | `[[80]]` | `[80,0]` |
| `[[100]]` | `[[300],[280]]` | `[100]` |
| `[[100]]` | `[[NaN]]` | `[0]` |
| `[[NaN]]` | `[[100]]` | `[0]` |
| `[[100]]` | `[[+inf]]` | `[0]` |
| `[[100],[60]]` | `[[NaN],[50]]` | `[50]` |
| `[[100,200]]` | `[[80,250]]` | `[80,200]` |

另外，对所有正常、等长、有限的充放段生成随机输入，改动前后应完全一致。

---

# SRV-13 · 返送统计必须在乱序重排前校验时间轴长度

**优先级：P0｜风险：低｜涉及文件：`services/pvfeedback.py`**

### 【为什么】

位置：`pv_feedback()`，约 L94–114。

当前调用顺序：

1. 检查负荷数组为二维。
2. 乘倍率。
3. 解析时间标签。
4. 如果乱序，按标签生成索引并重排负荷列。
5. 计算时间权重。
6. 最后才检查标签数量与负荷列数。

问题在第 4 步：

```python
arr = arr[:, _idx]
```

如果标签比实际列数少，而且标签存在乱序，重排本身会直接**裁掉负荷数据列**，随后长度检查反而成功。

例如：

```python
load_array = [[-10.0, -20.0, -1000.0]]
time_labels = ["01:00", "00:00"]
```

重排索引为：

```python
[1, 0]
```

数组变成：

```python
[[-20.0, -10.0]]
```

最后一列 `-1000.0` 被静默删除，后续校验却通过。

反过来，如果时间标签更多，重排可能先抛 `IndexError`，根本到不了已有的业务错误提示。

### 【改动】

共两处。

#### 替换 1：提前校验原始输入形状

**旧代码：**

```python
    arr = np.asarray(load_array, dtype=float)
    if arr.ndim != 2:
        raise ValueError("load_array 必须是二维数组")
    arr = arr * float(multiplier)
```

**→ 新代码：**

```python
    arr = np.asarray(load_array, dtype=float)
    if arr.ndim != 2:
        raise ValueError("load_array 必须是二维数组")

    # 必须在按时间标签重排列之前检查原始形状：
    # 标签较少时，高级索引会静默裁掉未被索引的负荷列。
    n_days, n_pts = arr.shape
    if len(time_labels) != n_pts:
        raise ValueError(f"time_labels 长度 {len(time_labels)} 与列数 {n_pts} 不一致")

    arr = arr * float(multiplier)
```

#### 替换 2：移除重复校验

**旧代码：**

```python
    dt = _dt_weights(time_labels)
    n_days, n_pts = arr.shape
    if dt.size != n_pts:
        raise ValueError(f"time_labels 长度 {dt.size} 与列数 {n_pts} 不一致")
```

**→ 新代码：**

```python
    dt = _dt_weights(time_labels)
```

### 【风险】

不触碰 `_dt_weights()`，以下业务口径完全保留：

- 首尾点整格差分。
- 中间点中心差分。
- 非法时间插补。
- 全部时刻无效时等分 24 小时。
- 倍率先于负值判断。
- 日期标签不足时的默认名称。
- 逐日及汇总保留三位小数。

建议验证：

| 场景 | 预期 |
|---|---|
| 3 列负荷、2 个有序标签 | ValueError |
| 3 列负荷、2 个乱序标签 | ValueError，不得静默裁列 |
| 2 列负荷、3 个乱序标签 | ValueError，不得抛 IndexError |
| 96 点完整乱序数据 | 与同步排序后的数据对拍一致 |
| 96 点全程 `-100 kW` | 2400 kWh |
| 96 点仅首点 `-100 kW` | 25 kWh |
| `(0,96)` 空天数数组，标签完整 | 返回空 daily，汇总为零 |
| `(2,0)` 空采样数组，标签为空 | 保持现有零值输出 |

特别保留“仅首点倒送”的对拍用例，防止后续优化误用 `seg_dt`。

---

# SRV-14 · 修复 MemoryLimitedCache 重复计费、超预算及重复深度扫描

**优先级：P1｜风险：中低｜涉及文件：`services/provider.py`**

### 【为什么】

位置：`MemoryLimitedCache.__init__ / put / remove / clear`，约 L45–86。

目前这个按内存限制的 LRU 存在三个相互关联的问题。

#### 问题 A：同键覆盖不扣减原对象大小

当前：

```python
self.cache[key] = value
self.current_memory += size
```

同一个 key 被连续写入两次：

```python
cache.put("A", df)
cache.put("A", df)
```

实际只保存一个 DataFrame，但 `current_memory` 可能累计计入两次。

真实场景中，并发未命中后重复读取同一文件，就可能触发这个问题。

结果包括：

- 无故淘汰其他有效文件。
- 缓存剩余空间被低估。
- 移除全部缓存项后，`current_memory` 仍可能大于零。

#### 问题 B：超大对象突破最大内存约束

当前淘汰条件：

```python
while self.current_memory + size > self.max_memory and self.cache:
```

如果单个对象超过 512 MB，最终会：

1. 清空所有已有缓存。
2. 因为缓存为空而退出 while。
3. 将超大对象写入缓存。

即既摧毁了已有有效缓存，又没有守住内存上限。

#### 问题 C：淘汰和移除时重新深度统计 DataFrame

当前 `_sizeof()`：

```python
obj.memory_usage(deep=True).sum()
```

对包含大量字符串、对象列的 DataFrame，这不是廉价操作。

每次淘汰都重新计算一次，而且计算发生在锁内。

更合理的做法是保存**写入时的计费大小**，淘汰时直接扣除原记录。

### 【改动】

采用独立的 `_sizes` 字典，不改变 `self.cache[key]` 中存储的对象类型，也不改变 `get()`、`items()` 的返回结构。

#### 替换 1：增加计费快照表

**旧代码：**

```python
        self.cache = OrderedDict()
        self.max_memory = max_memory_bytes
        self.current_memory = 0
        self._lock = threading.RLock()
```

**→ 新代码：**

```python
        self.cache = OrderedDict()
        self.max_memory = max_memory_bytes
        self.current_memory = 0
        # 记录写入时的计费大小；淘汰时不再深度扫描 DataFrame。
        # cache 仍直接保存原对象，保持 get/items 的返回协议。
        self._sizes = {}
        self._lock = threading.RLock()
```

#### 替换 2：修复覆盖、预算检查与 LRU 淘汰

**旧代码：**

```python
    def put(self, key, value):
        with self._lock:
            size = self._sizeof(value)
            while self.current_memory + size > self.max_memory and self.cache:
                oldest_key = next(iter(self.cache))
                old_val = self.cache.pop(oldest_key)
                self.current_memory -= self._sizeof(old_val)
            self.cache[key] = value
            self.current_memory += size
```

**→ 新代码：**

```python
    def put(self, key, value):
        with self._lock:
            size = int(self._sizeof(value))

            # 覆盖写入先撤销旧计费；重新插入也会将该键更新为最近使用。
            if key in self.cache:
                self.cache.pop(key)
                self.current_memory -= self._sizes.pop(key)

            # 单个对象放不下时不缓存，也不淘汰其他仍可复用的对象。
            # 若为同键更新，上面的旧值必须移除，避免继续返回过期内容。
            if size > self.max_memory:
                return

            while self.current_memory + size > self.max_memory and self.cache:
                oldest_key, _ = self.cache.popitem(last=False)
                self.current_memory -= self._sizes.pop(oldest_key)

            self.cache[key] = value
            self._sizes[key] = size
            self.current_memory += size
```

#### 替换 3：移除和清空同步维护计费表

**旧代码：**

```python
    def remove(self, key):
        """安全移除缓存项，维护内存计数"""
        with self._lock:
            if key in self.cache:
                old_val = self.cache.pop(key)
                self.current_memory -= self._sizeof(old_val)

    def clear(self):
        with self._lock:
            self.cache.clear()
            self.current_memory = 0
```

**→ 新代码：**

```python
    def remove(self, key):
        """安全移除缓存项，维护内存计数"""
        with self._lock:
            if key in self.cache:
                self.cache.pop(key)
                self.current_memory -= self._sizes.pop(key)

    def clear(self):
        with self._lock:
            self.cache.clear()
            self._sizes.clear()
            self.current_memory = 0
```

### 【风险】

需要明确计费语义：缓存计量使用**对象写入时的估算大小**，而不是持续跟踪外部对 DataFrame 的原地修改。

这比旧实现更稳定，因为旧实现写入和删除时分别测量，也无法正确追踪中途原地扩容。

另一个需要注意的边界：超预算对象仍能由调用方正常使用，只是不进入该 LRU。若调用者完全依赖 `preload_file(..., df=...)` 传入一份无法从文件重新读取的超大 DataFrame，需要单独验证其后续取数路径。

推荐使用固定大小的替身测试，避免真的构造 512 MB 数据。

例如测试中：

```python
cache = MemoryLimitedCache(max_memory_bytes=100)
cache._sizeof = lambda value: value
```

覆盖以下序列：

| 操作序列 | 预期 |
|---|---|
| `put("A", 40)` 两次 | 内存 40，仅一个 A |
| `put("A", 40)` → `put("A", 60)` | 内存 60 |
| A=40、B=40，覆盖 A=50 | 内存 90，B 不被淘汰 |
| A=40、B=40，访问 A，再写 C=30 | 淘汰 B |
| A=40，再写 B=150 | 保留 A，不缓存 B |
| A=40，覆盖 A=150 | 不保留过期 A |
| 对不存在的 key 执行 remove | 无异常，计费不变 |
| 重复 clear | 计费为零、两个字典均为空 |
| 多线程重复覆盖同一个 key | 最终计费等于一个对象的大小 |

每次操作后建议检查：

```python
assert cache.current_memory == sum(cache._sizes.values())
assert set(cache.cache) == set(cache._sizes)
assert 0 <= cache.current_memory <= cache.max_memory
```

最后一个断言针对非负预算配置。

**补充说明：** 这条只修复实际的 `MemoryLimitedCache`，不声称整个 DataProvider 已实现 512 MB 总内存限制。源码中的 `_raw_file_cache` 实际是普通字典，并不受这个预算控制。

---

# SRV-15 · CSV 导出表头并集消除二次复杂度查重

**优先级：P1｜风险：极低｜涉及文件：`services/export.py`**

### 【为什么】

位置：`export_csv()`，约 L249–266。

现有实现为了解决异构行表头缺失的问题，正确地选择了所有行的键并集，并保留首次出现顺序。

但是实现使用列表查重：

```python
if k not in fields:
```

列表中的成员检查是线性扫描。

设：

- `R`：行数。
- `C`：每行平均字段数。
- `U`：所有唯一字段数。

字段收集阶段最坏复杂度为：

\[
O(R \times C \times U)
\]

在每行字段基本相同、列数较多的宽表中，接近：

\[
O(R \times C^2)
\]

例如 365 行、96 个采样字段，仅构造表头就可能产生大量重复字符串比较。

Python 现有字典已经提供插入顺序保证，可以直接使用 `dict.fromkeys()` 按首次出现顺序去重。

### 【改动】

**旧代码：**

```python
    fields = []
    for r in rows:
        for k in r:
            if k not in fields:
                fields.append(k)
```

**→ 新代码：**

```python
    # dict 按首次插入顺序保序，哈希去重避免宽表反复线性扫描表头。
    fields = list(dict.fromkeys(k for row in rows for k in row))
```

### 【风险】

本条风险极低，因为字段本身就是字典键，已经满足可哈希要求。

保留：

- 所有行的键并集。
- 字段首次出现的顺序。
- 缺失字段补空字符串。
- UTF-8 BOM 编码配置。
- 空列表分支。
- 现有 CSV 转义及换行行为。

建议验证：

```python
rows = [
    {"月份": "2025-01", "充电空间": 100},
    {"容量建议": 80, "月份": "2025-02"},
    {"放电空间": 60, "充电空间": 90},
]
```

预期表头：

```python
["月份", "充电空间", "容量建议", "放电空间"]
```

再对以下样本执行新旧导出文件逐字节对拍：

- 空行集合。
- 单行。
- 字段顺序存在差异的多行。
- 96 点、288 点宽表。
- 中文、双引号、逗号、单元格换行。
- 后续行新增字段。

复杂度改善只针对表头收集阶段，`csv.DictWriter` 的实际序列化开销仍然存在，不应将其宣传为整个导出流程等比例加速。

---

# SRV-16 · 光伏叠加按月份复用出力向量，避免逐日重复构造

**优先级：P2｜风险：极低｜涉及文件：`services/loadsim.py`**

### 【为什么】

位置：`_add_pv_to_load()`，约 L363–383。

当前光伏叠加过程：

```python
result = load_array[i] - pv_profile * month_pv_factor[m-1]
```

其中：

- `pv_profile` 对整次生成固定。
- `month_pv_factor` 对整次生成固定。
- 同一个月份的光伏调幅向量完全一致。

因此，相同的乘法和临时数组构造被每一天重复执行。

以全年 365 天为例：

- 旧实现计算 365 次月调幅光伏向量。
- 实际只需要计算最多 12 种向量。

还有一处维护性问题：函数开头已经执行了防御性拷贝：

```python
load_array = load_array.copy()
```

但末尾注释仍声称由调用方负责拷贝，和真实实现不一致。

不建议为了优化而直接删除这次防御性拷贝，也不建议改写随机噪声生成流程。最安全的优化是只复用月调幅向量。

### 【改动】

**旧代码：**

```python
    labels = date_labels
    for i in range(len(load_array)):
        m = int(labels[i][5:7]) if len(labels[i]) >= 7 else 1
        result = load_array[i] - pv_profile * month_pv_factor[m-1]
        # v3.1fix: 已通过传入.copy()避免副作用,调用方负责拷贝
        load_array[i] = result
    return load_array
```

**→ 新代码：**

```python
    # 同月份的光伏调幅向量完全一致；按需计算，每月最多构造一次。
    # 缓存仅在本次调用内有效，不跨配置、容量或采样精度共享。
    monthly_pv = {}
    for i in range(len(load_array)):
        label = date_labels[i]
        m = int(label[5:7]) if len(label) >= 7 else 1
        if m not in monthly_pv:
            monthly_pv[m] = pv_profile * month_pv_factor[m - 1]
        # load_array 已在函数入口防御性拷贝，不修改调用方原数组。
        load_array[i] = load_array[i] - monthly_pv[m]
    return load_array
```

### 【风险】

本条刻意不采用全年二维广播矩阵，避免额外创建一个 `(n_days, n_points)` 大小的光伏矩阵。

同时没有使用：

```python
load_array[i] -= monthly_pv[m]
```

因为私有函数若被传入整数数组，原地浮点减法可能触发 NumPy 类型转换异常；保留原来的“先减、后赋值”行为更加稳妥。

以下均不变：

- 25 个行业模板及全部系数。
- `np.random.RandomState(seed)`。
- `seed=None` 的全局随机数行为。
- 每日噪声抽样次数及顺序。
- 光伏高斯曲线中心和宽度。
- 日出日落归零条件。
- 月调幅系数。
- 允许负荷扣除光伏之后出现负值。
- `'month_str': '2025-01'` 的历史返回协议。

建议对拍矩阵：

| 参数 | 测试取值 |
|---|---|
| industry | 全部 25 个模板 |
| seed | `0`、`42`、`2025` |
| n_days | `0`、`1`、`31`、`32`、`365`、`366` |
| n_points | `24`、`48`、`96`、`288` |
| pv_kw | `0`、`100`、`1000` |
| noise_std | `0`、`0.05` |

核心断言优先使用精确比较：

```python
np.testing.assert_array_equal(
    old_result["load_array"],
    new_result["load_array"],
)
```

以及：

```python
assert old_result["time_labels"] == new_result["time_labels"]
assert old_result["date_labels"] == new_result["date_labels"]
assert old_result["month_str"] == new_result["month_str"]
```

对于 `seed=None`，分别在新旧实现调用前保存并恢复相同的全局 NumPy RNG 状态，再执行对拍。

---

# 二、七个文件的覆盖情况

| 文件 | 本批处理 | 保持不动的关键边界 |
|---|---|---|
| `capacity.py` | SRV-12 | 两种 DemandBasis、日吞吐量独立口径、占位零默认策略 |
| `loadsim.py` | SRV-16 | 25 个模板、随机数语义、所有曲线系数 |
| `provider.py` | SRV-09、10、14 | 公开取数协议、分组返回字段、原始 DataFrame 返回对象 |
| `export.py` | SRV-15 | HTML 报告映射、命名模板、出图协议、CSV 字段顺序 |
| `pvfeedback.py` | SRV-13 | 整格差分、时间插补、负值统计与舍入 |
| `tasks.py` | SRV-11 | 任务状态名称、事件类型、序号和 payload 格式 |
| `__init__.py` | 不改 | `__all__ = ["config", "provider", "capacity"]` |

## 三、本批刻意不做的高风险改动

源码中还有几处需要结合仓库其他调用方确认，暂不塞进这 8 条可直接替换的补丁中。

| 观察项 | 暂不改动的原因 |
|---|---|
| `provider.py` 中 `_file_mtimes[fkey] = fkey[-1]` 实际保存的是 `transpose`，不是 mtime | 当前 `_cache_key` 自身已包含 mtime，不能简单认定修改下标就修复了整个文件失效链路；还需同时考虑原始注入缓存及重新注入语义 |
| `_raw_file_cache` 是普通字典，与模块文档所说的 `MemoryLimitedCache` 不一致 | 改为有限缓存可能让仅存在于内存中的外部注入数据被淘汰，需核查 ProcessingThread 生命周期和重新读取能力 |
| `capacity.py` 以 `np.nansum(a) != 0` 识别占位零 | 正负抵消、全 NaN、全零真实业务段如何区分，需要结合 `compute_segmented_spaces` 输出契约决定 |
| `loadsim.py` 未全面验证负功率、零点数、异常月系数 | 直接新增严格参数限制可能改变既有配置兼容性，尤其不能按文档机械限制周末系数不超过 1，居民小区模板本身为 1.05 |
| `export_midwide()` 同名文件直接覆盖 | 改为自动顺延会改变重复导出时的文件路径和覆盖行为，需要确认调用方是否依赖稳定文件名 |
| `TaskStore.get()` 返回内部可变任务字典 | 直接深拷贝会引入事件列表重复复制成本，也可能改变使用实时引用的调用方行为，需要检查 API 读取方式 |

这些不是已经解决的问题，也不建议在缺少调用方契约的情况下顺手修改。

---

# 四、建议合入顺序及回归门禁

建议拆成三个独立提交，方便发现对拍差异后快速定位。

### Commit 1：数值与取数正确性

```text
SRV-09  provider 缓存键
SRV-10  provider 宽表位置索引
SRV-12  capacity 有效配对
SRV-13  pvfeedback 维度校验
```

重点验证：

- 正常输入的容量数值对拍。
- 月末 24:00 归属切换。
- 非标准 pandas 索引。
- 全部光伏返送口径对拍。

### Commit 2：并发与缓存一致性

```text
SRV-11  tasks 终态事件原子提交
SRV-14  MemoryLimitedCache 内存计费
```

重点验证：

- WebSocket 结束事件不丢失。
- 多线程重复写入。
- LRU 淘汰顺序。
- 超预算对象和预加载注入链路。

### Commit 3：等价性能优化

```text
SRV-15  CSV 表头保序哈希去重
SRV-16  光伏月调幅向量复用
```

重点验证：

- CSV 文件逐字节对拍。
- 25 个行业模板固定 seed 逐元素对拍。
- 全局随机数消费顺序不变。

最终执行仓库既有门禁：

```bash
python tools/check_layering.py
python -m pytest -q
```

然后执行仓库已有的两组 e2e（9 + 8 场景）及对拍套件。

**验收原则：已有 1349 条 pytest 不应因正常数据输出变化而修改预期；新增测试专门覆盖本批发现的错误输入、缓存碰撞、索引错位及并发窗口。**

8 条中最值得优先合入的是 **SRV-09、SRV-10、SRV-11、SRV-12、SRV-13**：它们处理的都是程序可能继续正常运行、却向用户提供错误数据或不完整结果的问题，比单纯的性能提升更重要。