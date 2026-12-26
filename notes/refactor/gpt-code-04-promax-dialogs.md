建议本批落地 **8 条改动**。优先修复会导致错误配置、错误导出或界面状态与实际数据不一致的问题，再处理可以明确消除的重复计算。

以下均基于所给源码静态审查，旧代码块可作为对应文件内的精确替换锚点。**不修改公开签名、不增加第三方依赖、不引入 Qt、不改变正常输入下的返回字段及字段类型。** 涉及异常输入行为变化的地方单独标明。

由于没有实际仓库及测试执行环境，以下不声称已通过 1336 条 pytest、8 场景 E2E 或对拍。

## 一、改动总览

| 编号 | 文件 | 核心问题 | 收益 | 风险 |
|---|---|---|---|---|
| APM-01 | dialog_sessions.py | 历史映射完全失配却提示推荐成功 | 防止错误字段进入分析 | 低 |
| APM-02 | ui_logic.py | 快速模式容量线异常值、kVA 转换失败后口径混用 | 防止错误计费参数 | 中低 |
| APM-03 | dialog_models.py | 非法月份参与模拟源推荐 | 防止生成无效模拟配置 | 低 |
| APM-04 | dialog_sessions.py | 新建目录后覆盖标记仍指向旧目录 | 防止覆盖提示失真 | 低 |
| APM-05 | dialog_sessions.py | 文件重新读取后残留旧识别状态 | 修复会话状态污染 | 低 |
| APM-06 | ui_logic.py | Excel 汇总混入 Infinity 导致统计失真 | 提高异常数据容错 | 低 |
| APM-07 | dialog_models.py | 光伏月份匹配反复解析、双重遍历 | O(L×P) → 常规月份 O(L+P) | 低 |
| APM-08 | ui_logic.py | 最近文件更新反复规范化路径、重建列表 | O(A×(P+A)) → O(P+A) | 极低 |

---

# APM-01：历史字段完全失配时，不能仍提示配置匹配成功

**优先级：P0｜正确性 / 错误信息 / 性能**

### 【为什么】

`pro_max/dialog_sessions.py`

- `MappingSession._suggest()`
- `MappingSession.apply_history()`
- `MappingSession.initial_recommend()`

当前的 `_suggest()` 只在相似度达到 90% 时添加警告，而**完全找不到相似列时反而什么也不做**。

例如：

```python
self.cols = ["资产编号", "采集时间", "实际功率"]

history = {
    "date_col": "业务日期",
    "load_col": ["计量有功值"],
    "format_type": "long",
}
```

可能发生：

1. 旧日期列不存在。
2. 旧负荷列不存在。
3. 模糊匹配均低于 90%。
4. `self.warnings` 仍然为空。
5. `initial_recommend()` 显示：

```text
已自动推荐（历史配置匹配）
```

但实际 `date` 和 `load` 可能仍为 `populate()` 设置的首列默认值。

更严重的是，当前 `validate()` 主要校验非空，因此错误字段有机会直接进入分析流程。

同时，宽表历史映射恢复时：

```python
for col in loads:
    if col in self.cols:
```

在大量列精确匹配的常见情况下仍然执行列表线性查找，存在 O(n²) 问题。

### 【改动】

#### ① 完全不匹配时也记录警告

**旧代码 →**

```python
    def _suggest(self, label: str, target: str):
        best, score = self.find_best_match(target)
        if score >= 0.90:
            self.warnings.append(
                f"{label} '{target}' → '{best}'（相似度 {score:.0%}）"
            )
```

**新代码 →**

```python
    def _suggest(self, label: str, target: str):
        best, score = self.find_best_match(target)
        if score >= 0.90:
            self.warnings.append(
                f"{label} '{target}' → '{best}'（相似度 {score:.0%}）"
            )
        else:
            self.warnings.append(
                f"{label} '{target}' 在当前数据中不存在"
            )
```

#### ② 宽表历史映射精确查找改为集合索引

**旧代码 →**

```python
        loads = _as_columns(mapping.get("load_col"))

        if self.multi:
            valid = set()
            for col in loads:
                if col in self.cols:
                    valid.add(col)
                else:
                    self._suggest("负荷列", col)

            self.loads = [c for c in self.cols if c in valid]
```

**新代码 →**

```python
        loads = _as_columns(mapping.get("load_col"))

        if self.multi:
            available = set(self.cols)
            valid = set()

            for col in loads:
                if col in available:
                    valid.add(col)
                else:
                    self._suggest("负荷列", col)

            # 始终按当前文件列顺序恢复，而非历史配置顺序。
            self.loads = [c for c in self.cols if c in valid]
```

精确匹配部分的复杂度从 O(历史列数 × 当前列数) 降至 O(历史列数 + 当前列数)。

模糊匹配仍使用原来的 `SequenceMatcher`，保留阈值、候选顺序以及同分处理规则。

### 【风险】

低。主要变化是原来静默忽略的失配字段现在会显示警告。

刻意不自动采用模糊匹配结果，也不增加强制阻断，避免改变历史配置应用协议。

**回归测试：**

| 场景 | 预期 |
|---|---|
| 所有历史字段精确匹配 | `warnings == []` |
| 完全不存在的日期列 | 出现日期列不存在警告 |
| 完全不存在的负荷列 | 出现负荷列不存在警告 |
| 相似度 ≥90% | 保持原相似度提示 |
| 宽表历史配置列顺序与文件不同 | 按当前文件列顺序恢复 |
| 历史配置部分失配 | 不再显示无条件推荐成功 |
| 1000 列宽表全部精确匹配 | 映射结果与旧实现一致 |

---

# APM-02：快速模式容量线必须拒绝非有限值，禁止异常 kVA 降级为 kW

**优先级：P0｜正确性 / 计费口径 / 健壮性**

### 【为什么】

`pro_max/ui_logic.py` → `default_preview_settings()`

目前存在两个独立问题。

**问题一：`float()` 成功不代表数值有效。**

```python
float("inf") > 0
# True
```

因此如下历史配置：

```python
{
    "last_billing_enabled": True,
    "last_billing_value": "inf",
}
```

可能生成：

```python
{
    0: {"type": "capacity", "value": float("inf")}
}
```

除了影响后续分析，非有限数值还与本文件 `write_json(..., allow_nan=False)` 不兼容。

**问题二：kVA 转换失败后可能沿用未经转换的容量值。**

现有逻辑先读取 `last_billing_value`，再尝试换算。当 `transformer_kva` 无效、为零或者换算抛出异常时：

```python
except (TypeError, ValueError):
    pass
```

此时先前的 `billing_value` 仍旧有效。

对于明确声明为 `transformer_kva` 的配置，这意味着可能将其他口径遗留的值当成 kW 使用。

### 【改动】

**旧代码 →**

```python
    # 快速模式恢复保存的容量线（只在启用且值 > 0 时给分组兜底容量线）。
    billing_value = 0.0
    try:
        billing_value = float(str(cfg.get("last_billing_value") or "").strip() or 0)
    except (TypeError, ValueError):
        billing_value = 0.0
    # K8：保存的是 kVA 口径 → 先用同一套 helper 折成 kW 再给分组建容量线
    # （否则快速模式会把 kVA 数当 kW 当（GPT 复审 #02））。
    if cfg.get("capacity_basis") == "transformer_kva":
        try:
            from services.capacity import resolve_capacity_kw

            kva = float(cfg.get("transformer_kva") or 0)
            if kva > 0:
                billing_value = resolve_capacity_kw(
                    "transformer_kva", transformer_kva=kva,
                    power_factor=float(cfg.get("power_factor") or 0.9),
                ) or 0.0
        except (TypeError, ValueError):
            pass
    billing_on = bool(cfg.get("last_billing_enabled", False)) and billing_value > 0
    bill = {"type": "capacity", "value": round(billing_value, 2)} if billing_on else None
```

**新代码 →**

```python
    # 快速模式只接受有限、正数且口径明确的容量线。
    # kVA 换算失败时不得沿用其他口径的历史容量值。
    billing_value = 0.0

    if cfg.get("last_billing_enabled", False):
        if cfg.get("capacity_basis") == "transformer_kva":
            try:
                from services.capacity import resolve_capacity_kw

                kva = positive_float(
                    cfg.get("transformer_kva"), fallback=0.0
                )
                pf = float(cfg.get("power_factor", 0.9))

                if kva > 0 and math.isfinite(pf) and 0 < pf <= 1:
                    billing_value = positive_float(
                        resolve_capacity_kw(
                            "transformer_kva",
                            transformer_kva=kva,
                            power_factor=pf,
                        ),
                        fallback=0.0,
                    )
            except (TypeError, ValueError, OverflowError):
                billing_value = 0.0
        else:
            billing_value = positive_float(
                cfg.get("last_billing_value"), fallback=0.0
            )

    billing_value = round(billing_value, 2)
    bill = (
        {"type": "capacity", "value": billing_value}
        if billing_value > 0
        else None
    )
```

复用已有 `positive_float()`，不重复实现有限数值解析。

另外解决一个边界问题：原来 `0.001 > 0` 可以通过检查，但两位小数格式化后实际生成的是 `0.0` 容量线。现在先舍入、再决定是否建立容量线。

### 【风险】

中低。这条有明确的异常配置语义收紧：

- 原来无效 kVA 参数可能回退历史值，现在不创建容量线。
- 原来显式 `power_factor=0` 会因 `or 0.9` 使用默认值，现在视为无效。
- 极小正数舍入为零后不创建容量线。

有效配置保持原有换算 helper 和返回结构。

**重点回归测试：**

| 输入 | 预期 `billing_dict` |
|---|---|
| 启用，active_kw，`"500"` | 每组 500.00 |
| 启用，active_kw，`"inf"` | `{}` |
| 启用，active_kw，`"nan"` | `{}` |
| 启用，active_kw，`"-1"` | `{}` |
| 启用，active_kw，`"0.001"` | `{}` |
| kVA=1000，PF=0.9 | 按 helper 得到 900 kW |
| kVA=0，历史值=1000 | `{}` |
| kVA=1000，PF=0 | `{}` |
| kVA=1000，PF=NaN | `{}` |
| 未启用，容量有效 | `{}` |

还应保留分组容量字典的独立性测试：

```python
result["billing_dict"][0]["value"] = 123
assert result["billing_dict"][1]["value"] != 123
```

---

# APM-03：模拟月份严格限定在 01～12，排除非法数据源

**优先级：P1｜正确性 / 边界 / 性能**

### 【为什么】

`pro_max/dialog_models.py` → `SimulationConfigModel.existing_months()`

当前正则表达式：

```python
rf"^{year}-(\d{{2}})$"
```

实际接受：

```text
2025-00
2025-13
2025-99
```

这些键会进入：

- `_source_options`
- `nearest`
- `find_best_source()`
- `auto_fill()`
- `collect_configs()`

例如：

```python
monthly_data = {
    "2025-00": {},
    "2025-13": {},
}
```

当前模型会认为该年度存在可用数据，并且可能生成：

```python
{
    "src": "00月",
    "strategy": "循环复制",
}
```

此外，当前实现对每个键都调用 `re.match()`。Python 虽然有正则缓存，但仍存在反复构造模式字符串、查找缓存等开销。

### 【改动】

**旧代码 →**

```python
    def existing_months(self, year: int | str) -> list[int]:
        result: list[int] = []

        for key in self.monthly_data:
            match = re.match(
                rf"^{year}-(\d{{2}})$",
                key,
            )

            if match:
                result.append(int(match.group(1)))

        return result
```

**新代码 →**

```python
    def existing_months(self, year: int | str) -> list[int]:
        result: list[int] = []
        pattern = re.compile(
            rf"{re.escape(str(year))}-(0[1-9]|1[0-2])"
        )

        # 保留 monthly_data 的插入顺序，供等距离源月份择优使用。
        for key in self.monthly_data:
            if not isinstance(key, str):
                continue

            match = pattern.fullmatch(key)
            if match is not None:
                result.append(int(match.group(1)))

        return result
```

这里使用 `fullmatch()` 而不是 `$`，避免尾部换行符等异常输入被意外接受。

同时使用 `re.escape()`，确保公开方法接收到字符串年份时按字面量匹配。

**刻意没有使用 `sorted(set(...))`**，因为源码明确要求保留月份插入次序作为等距离匹配的决胜规则。

### 【风险】

低。改变的主要是非法月份和非标准键的行为。

不增加永久月份缓存，因为 `monthly_data` 是外部传入的 `Mapping`，未承诺不可变。永久缓存可能导致后续数据变化不生效。

**回归测试：**

```python
data = {
    "2025-03": {},
    "2025-01": {},
    "2025-00": {},
    "2025-13": {},
    "2025-99": {},
    "2025-02-extra": {},
    "2025-04\n": {},
    "2024-12": {},
}
```

预期：

```python
assert model.existing_months(2025) == [3, 1]
assert model.existing_months("2025") == [3, 1]
```

并验证：

```python
assert model.find_best_source(2, [3, 1]) == 3
```

只有无效月份时：

```python
assert model.grid_snapshot()["rows"] == []
assert model.collect_configs() == {}
```

---

# APM-04：新建输出目录后必须刷新覆盖标记，同时消除首次重复预览

**优先级：P1｜正确性 / 性能 / 状态一致性**

### 【为什么】

`pro_max/dialog_sessions.py` → `ExportSession.__init__()`、`ExportSession.make_folder()`

当前存在两个相关问题。

#### 问题一：新建目录后覆盖状态过期

```python
self.output_dir = path
```

执行后没有调用 `refresh_paths()`。

例如：

```text
原目录/
    资产A_2025-01.png   已存在

新目录/
    空
```

新建目录后：

```python
session.output_dir
```

已经是新目录，但：

```python
session.view(i)["overwrite"]
session.stats()["overwrite"]
```

仍可能显示旧目录的覆盖结果。

反过来，`exist_ok=True` 允许选择已存在的目录，如果新目录里已有同名文件，也可能漏报覆盖。

#### 问题二：首次创建会话时每行重复生成两次预览

构造函数中先执行：

```python
preview=self._preview(i)
```

随后：

```python
self.refresh_paths()
```

又执行：

```python
row.preview = self._preview(i)
```

涉及重复的：

- `_summary()`
- 上下文字典构建
- `generate_filename()`
- `sanitize_name()`

对于 N 个分组，首次打开执行 2N 次文件名生成。

### 【改动】

#### ① 构造阶段只初始化预览占位值

**旧代码 →**

```python
            self.rows[i] = ExportRow(
                index=i,
                asset=asset,
                month=month,
                preview=self._preview(i),
                mult_text=f"{self.effective_multiplier(i):.4f}",
                bill_text=self._effective_bill_text(i),
            )

        self.refresh_paths()
```

**新代码 →**

```python
            self.rows[i] = ExportRow(
                index=i,
                asset=asset,
                month=month,
                preview="",
                mult_text=f"{self.effective_multiplier(i):.4f}",
                bill_text=self._effective_bill_text(i),
            )

        # 统一生成文件名预览并检查覆盖，避免构造阶段重复生成。
        self.refresh_paths()
```

#### ② 成功切换目录后刷新路径状态

**旧代码 →**

```python
    def make_folder(self, name: str):
        if not name:
            raise ValueError("请输入文件夹名称")
        path = os.path.join(self.output_dir, name)
        os.makedirs(path, exist_ok=True)
        self.output_dir = path
```

**新代码 →**

```python
    def make_folder(self, name: str):
        if not name:
            raise ValueError("请输入文件夹名称")
        path = os.path.join(self.output_dir, name)
        os.makedirs(path, exist_ok=True)
        self.output_dir = path
        self.refresh_paths()
```

不改变现有文件夹名称及路径接受规则，避免顺带改变调用方可能依赖的路径语义。

### 【风险】

低。

依赖 `generate_filename()`、`sanitize_name()` 是正常的确定性工具函数；如果内部存在业务依赖的调用计数或副作用，需要单独确认。但按当前 `DialogTools` 设计，它们应是文件名生成工具。

**回归测试：**

1. 对 `generate_filename` 使用计数 spy，N 个分组初始化后调用 N 次。
2. 原目录存在同名文件，新建空目录后 `overwrite=False`。
3. 切换到已有同名文件的目录后 `overwrite=True`。
4. `classify=True` 时检查资产子目录。
5. `stats()["overwrite"]` 与各行覆盖标记一致。
6. 创建目录抛出 `PermissionError`，原 `output_dir` 不变。

---

# APM-05：重新读取样本时清除过期智能识别状态

**优先级：P1｜会话正确性 / 状态维护**

### 【为什么】

`pro_max/dialog_sessions.py` → `MappingSession.populate()`

当前重新读文件后会清理：

```python
self.errors.clear()
self._previews.clear()
```

并在 `initial=False` 时清理：

```python
self.pre_auto = None
```

但不会清理：

```python
self.confidence
self.warnings
```

于是可能出现如下操作链：

1. 第一次读 CSV，智能识别成功。
2. 用户修改表头行、编码或者分隔符。
3. 文件重新读取，列集合彻底变化。
4. 旧字段被重新对齐或者重置。
5. 界面仍显示“已自动推荐（智能识别）”。

甚至当新样本读取失败：

```python
ReadResult([], None, "读取失败")
```

旧的推荐成功信息仍可能存在。

另外，复用一个会话再次调用 `populate(..., initial=True)` 且新结果无列时，旧 `pre_auto` 也不会被清除。

### 【改动】

#### ① 将样本相关的临时状态集中失效

**旧代码 →**

```python
        self.cols = list(result.columns)
        self.sample = result.sample
        self.sample_error = result.sample_error
        self.errors.clear()
        self._previews.clear()

        first = self.cols[0] if self.cols else ""
```

**新代码 →**

```python
        self.cols = list(result.columns)
        self.sample = result.sample
        self.sample_error = result.sample_error

        # 样本已经替换：识别结论、警告、撤销快照和列预览全部失效。
        self.errors.clear()
        self.warnings.clear()
        self.confidence = ""
        self.pre_auto = None
        self._previews.clear()

        first = self.cols[0] if self.cols else ""
```

#### ② 删除重复的撤销快照清理分支

**旧代码 →**

```python
        if initial and self.cols:
            self.initial_recommend()
        elif not initial:
            # 不让旧样本的撤销快照重新引入已消失的列名。
            self.pre_auto = None
```

**新代码 →**

```python
        if initial and self.cols:
            self.initial_recommend()
```

`initial_recommend()` 如果实际进行新的智能识别，仍会通过 `save_snapshot()` 建立属于新样本的撤销快照。

### 【风险】

低。

重新加载后不再保留旧样本的推荐文案。这是状态修复，不改变用户已经选择且在新列集合中仍然存在的字段。

不会引入额外的智能识别调用。

**回归测试：**

```python
session.confidence = "已自动推荐（智能识别）"
session.warnings = ["旧列名不匹配"]
session.save_snapshot()

session.populate(
    ReadResult(["新日期", "新功率"], None),
    initial=False,
)

view = session.view()

assert view["confidence"] == ""
assert view["warnings"] == []
assert view["canUndo"] is False
```

追加覆盖：

- 重新加载后仍存在的列选择保持不变。
- 重新加载后消失的列不允许通过 `undo()` 恢复。
- 样本读取失败时旧置信度消失，`sampleError` 保持新错误。
- `initial=True` 新智能推荐可以重新建立撤销快照。
- `wideDetected` 仍按当前样本计算。

---

# APM-06：Excel 月度汇总仅统计有限负荷值

**优先级：P1｜数值正确性 / 报告健壮性**

### 【为什么】

`pro_max/ui_logic.py` → `write_generation_reports()`

当前判断：

```python
if not array.size or not np.isfinite(array).any():
    continue
```

只保证至少存在一个有限数值，但并没有排除其他无穷大值。

而：

```python
np.nanmean()
np.nanmax()
np.nanmin()
```

仅忽略 NaN，不忽略正负 Infinity。

例如：

```python
array = np.array([
    [10.0, 20.0, np.inf],
    [30.0, np.nan, -np.inf],
])
```

当前逻辑可能得到：

```text
均值：NaN
峰值：Infinity
谷值：-Infinity
```

这些不是有效的负荷统计值。写入 Excel 时可能出现空单元格、无效数值或者运行时警告，具体取决于写入实现。

### 【改动】

**旧代码 →**

```python
            array = np.asarray(data["load_array"], dtype=float)
            if not array.size or not np.isfinite(array).any():
                continue

            monthly.append([
                safe_cell(getattr(summary, "month_str", "")),
                int(array.shape[0]) if array.ndim == 2 else 1,
                round(float(np.nanmean(array)), 1),
                round(float(np.nanmax(array)), 1),
                round(float(np.nanmin(array)), 1),
            ])
```

**新代码 →**

```python
            array = np.asarray(data["load_array"], dtype=float)
            if not array.size:
                continue

            finite = np.isfinite(array)
            if not finite.any():
                continue

            # 保持原数组形状及既有 nan 统计口径。
            # 仅异常数据需要复制，避免修改 provider 持有的原始数组。
            values = array
            if not finite.all():
                values = np.where(finite, array, np.nan)

            monthly.append([
                safe_cell(getattr(summary, "month_str", "")),
                int(array.shape[0]) if array.ndim == 2 else 1,
                round(float(np.nanmean(values)), 1),
                round(float(np.nanmax(values)), 1),
                round(float(np.nanmin(values)), 1),
            ])
```

这条选择保留 `np.nanmean` 而不是将所有有限值压平后 `mean()`，目的是尽量保持原有数值归约路径，减少对拍中浮点舍入差异。

正常全有限数组不会复制负荷数组。

### 【风险】

低。仅改变包含 Infinity 的异常数据统计结果，仍按原始数组行数计算天数。

额外成本是一次 `finite.all()` 布尔归约；含 NaN 或 Infinity 的数组会额外分配一个浮点数组。若报告数据规模极大，需要在基准测试中关注这部分成本。

**回归测试：**

| 输入 | 均值 | 峰值 | 谷值 |
|---|---:|---:|---:|
| `[10,20,30]` | 20 | 30 | 10 |
| `[10,NaN,30]` | 20 | 30 | 10 |
| `[10,+Inf,30]` | 20 | 30 | 10 |
| `[10,-Inf,30]` | 20 | 30 | 10 |
| `[NaN,+Inf,-Inf]` | 跳过 | 跳过 | 跳过 |
| 空数组 | 跳过 | 跳过 | 跳过 |

还需要验证：

```python
assert np.array_equal(
    original_array,
    array_before_export,
    equal_nan=True,
)
```

确保报告过程不会污染分析引擎持有的数据。

---

# APM-07：光伏月份匹配建立首次出现索引，消除双重重复解析

**优先级：P2｜性能 / 可维护性**

### 【为什么】

`pro_max/dialog_models.py` → `PVMonthMatchModel.auto_match()`

当前实现对每个负荷月份：

1. 遍历全部光伏月份，寻找精确匹配。
2. 如果找不到，再次遍历全部光伏月份寻找最近月份。
3. 每次遍历都调用 `_pv_number()`。
4. 多年数据中的相同月份重复执行整个计算。

例如：

```python
load_months = [
    "2023-01",
    "2024-01",
    "2025-01",
]
```

三次需要的月份匹配结果相同，但目前会计算三次。

此外，月份距离相同的情况下原实现使用：

```python
if distance < best_distance:
```

因此必须保留 `self.pv_months` 中首次出现的候选值，不能简单按月份数字排序后重新匹配。

还要注意两个现有协议：

- 自动匹配保留 PV 项原始类型。
- 手动匹配使用字符串。

### 【改动】

**旧代码 →**

```python
    def auto_match(self) -> None:
        self._match_map.clear()

        for load_month in self.load_months:
            load_number = self._load_number(load_month)

            best = None

            for index, pv_month in enumerate(self.pv_months):
                pv_number = self._pv_number(pv_month)

                if pv_number == load_number:
                    best = index
                    break

            if best is None:
                best_distance = 999

                for index, pv_month in enumerate(
                    self.pv_months
                ):
                    pv_number = self._pv_number(pv_month)
                    distance = abs(pv_number - load_number)

                    if distance < best_distance:
                        best_distance = distance
                        best = index

            if best is not None:
                self._match_map[load_month] = (
                    self.pv_months[best]
                )
```

**新代码 →**

```python
    def auto_match(self) -> None:
        self._match_map.clear()

        # 按需解析 PV 月份，保留精确匹配时提前终止的行为。
        pending = iter(self.pv_months)
        first_by_number: dict[int, Any] = {}
        resolved: dict[int, Any] = {}

        for load_month in self.load_months:
            load_number = self._load_number(load_month)

            if load_number not in resolved:
                if load_number not in first_by_number:
                    for pv_month in pending:
                        pv_number = self._pv_number(pv_month)
                        first_by_number.setdefault(pv_number, pv_month)

                        if pv_number == load_number:
                            break

                if load_number in first_by_number:
                    resolved[load_number] = first_by_number[load_number]
                else:
                    # 此时 PV 候选已全部解析。
                    # dict 插入顺序保留原先等距离时的首次命中规则。
                    nearest = min(
                        first_by_number,
                        key=lambda n: abs(n - load_number),
                        default=None,
                    )

                    if (
                        nearest is not None
                        and abs(nearest - load_number) < 999
                    ):
                        resolved[load_number] = first_by_number[nearest]

            if load_number in resolved:
                self._match_map[load_month] = resolved[load_number]
```

### 优化说明

这里采用**按需构建索引**，而不是进入函数就解析所有光伏月份。

原因是旧实现存在精确匹配提前停止的语义：

```python
load_months = ["2025-01"]
pv_months = ["01", "bad"]
```

原实现找到 `"01"` 后不会解析 `"bad"`。如果简单全量预解析，原本能够打开的对话框反而会因无关尾部数据而失败。

新实现保留这个行为。

设：

- L：负荷月份数量；
- P：光伏月份数量；
- U：不同的负荷月份编号数量；
- V：不同的光伏月份编号数量。

对于合法月份：

| 项目 | 原实现 | 新实现 |
|---|---:|---:|
| PV 月份解析次数 | 最坏约 2LP | 至多 P |
| 精确匹配 | O(LP) | O(L+P) |
| 最近月份匹配 | O(LP) | O(UV) |
| 总复杂度 | O(LP) | O(L+P+UV) |

正常月份编号只有 1～12，`U` 和 `V` 均不超过 12。

### 【风险】

低，但这条应重点做旧新版本差分测试。

保留了以下现有行为：

- 原始 PV 数据类型。
- 精确匹配优先。
- 同距离按原候选顺序取第一个。
- 绝对月份距离，不擅自改成跨年环形距离。
- 原有 `999` 距离限制。
- 空候选返回未匹配。
- 原来的异常月份解析函数。

**回归测试：**

```python
model = PVMonthMatchModel(
    ["2024-02", "2025-02"],
    [1, 3],
)

assert model.confirm([True, True]) == {
    "2024-02": 1,
    "2025-02": 1,
}
```

另外测试：

| 场景 | 预期 |
|---|---|
| PV 候选为空 | `matched == "?"` |
| 相同月份来自不同年份 | 取原排序中的第一个 |
| 候选月份编号顺序不是自然月份顺序 | 保持旧版本择优规则 |
| 自动匹配 PV 为整数 | 返回整数 |
| 手动匹配 PV 为整数 | 仍返回字符串 |
| 手动匹配后重新自动匹配 | 清除人工覆盖并重新计算 |
| 精确匹配后尾部存在非法 PV 值 | 不额外解析该尾部 |
| 累计多年负荷月份 | 每个 PV 候选最多解析一次 |

---

# APM-08：最近文件更新线性化，避免重复路径规范化

**优先级：P2｜性能 / 纯逻辑优化**

### 【为什么】

`pro_max/ui_logic.py` → `update_recent()`

当前实现：

```python
for path in additions:
    ...
    result = [p for p in result if path_key(p) != key]
    result.insert(0, path)
```

每次新增路径都会：

1. 遍历整个当前列表。
2. 对每个旧路径重新执行 `path_key()`。
3. `path_key()` 继续执行：
   - `expanduser()`
   - `normpath()`
   - `abspath()`
   - `normcase()`
4. 重新分配列表。
5. 在列表头部插入元素。
6. 最终才截断到 `limit`。

例如已有 10 条最近文件，一次导入 200 个不同文件：

```text
10 + 11 + ... + 209 = 21,900
```

仅重新检查旧条目就可能调用 21,900 次路径规范化，虽然最终只保留 10 项。

还有一个容易忽略的兼容点：

> 原实现只会移除与新增路径重复的旧记录，不会主动清洗 `previous` 中其他已经存在的重复项。

因此不能直接通过全局 `seen` 对所有历史路径去重，否则会改变旧协议。

### 【改动】

**旧代码 →**

```python
    result = list(previous)
    for path in additions:
        if not path:
            continue
        key = path_key(path)
        result = [p for p in result if path_key(p) != key]
        result.insert(0, path)
    return result[:limit]
```

**新代码 →**

```python
    # 后加入的路径优先；同一路径保留最后一次传入的原始文本。
    added_keys: set[str] = set()
    result: list[str] = []

    for path in reversed(additions):
        if not path:
            continue

        key = path_key(path)
        if key in added_keys:
            continue

        added_keys.add(key)
        result.append(path)

    if added_keys:
        # 仅移除被本次新增项覆盖的历史记录。
        # 不主动改变 previous 内其他重复项的既有语义。
        result.extend(
            path for path in previous
            if path_key(path) not in added_keys
        )
    else:
        result.extend(previous)

    return result[:limit]
```

### 优化说明

设：

- P 为原历史记录数量。
- A 为新增路径数量。

| 项目 | 原实现 | 新实现 |
|---|---:|---:|
| 路径规范化 | O(A×(P+A)) | O(P+A) |
| 重建结果列表 | 最多 A 次 | 1 个主结果列表 |
| 头部插入 | A 次 | 0 次 |
| 最新加入项优先 | 保留 | 保留 |
| 原始路径展示形式 | 保留 | 保留 |
| 平台路径大小写规则 | 保留 | 保留 |

前述 10+200 的例子，规范化调用从最多约 22,100 次降低到 210 次。这里是调用次数推导，不是实际耗时跑分。

### 【风险】

极低。只依赖原公开签名中的 `list[str]` 可以反向遍历。

保留 `return result[:limit]`，因此不会顺带改变 `limit=0` 以及负数切片的现有行为。

**回归测试：**

```python
assert update_recent(
    ["a", "b", "c"],
    ["b", "d", "b"],
) == ["b", "d", "a", "c"]
```

```python
assert update_recent(
    ["a", "a", "b"],
    ["c"],
) == ["c", "a", "a", "b"]
```

```python
assert update_recent(
    ["a", "b"],
    ["", ""],
) == ["a", "b"]
```

```python
assert update_recent(
    ["a", "b"],
    ["c", "d"],
    limit=0,
) == []
```

额外覆盖：

- 相对路径与绝对路径等价。
- 包含 `..` 的路径。
- Windows 大小写等价路径。
- Linux 大小写不同路径。
- 同一等价路径以不同原始文本重复新增，保留最后一次传入的文本。
- `previous` 和 `additions` 均不被修改。

---

# 二、本批刻意不建议动的地方

以下几处看起来也有优化空间，但在没有调用链及兼容性测试源码的前提下，不建议混入本批。

| 位置 | 暂不修改的原因 |
|---|---|
| `ProfessionalModeModel.has_billing()` 双重遍历 | `summary` 为 `Any`，可能不可哈希，还依赖相等对象与重复对象的匹配语义。直接改成字典索引容易漏掉重复摘要对应的计费配置。 |
| `SimulationConfigModel._refresh_grid()` 重建网格 | 切换年份和切换平均曲线是否应保留人工编辑，属于旧版交互语义问题，需要先对拍确认。 |
| `SimulationConfigModel.collect_configs()` 全年份处理 | 当前只收集已构建的网格，与提示中“补全所有年份”可能不一致，但未提供下游配置扩展逻辑，不能直接断定如何复制不同年份的源月份。 |
| `PVFeedbackModel.refresh()` 全量 NumPy 矢量化 | 原算法对 NaN、负值筛选及非均匀时间步长有明确数值行为，全矩阵矢量化可能引入额外内存峰值和浮点归约差异。 |
| `ExportSession.result()` 直接使用未格式化原始倍率 | 当前导出使用界面显示文本，包含四位倍率、两位容量精度语义。绕过显示文本会改变对拍结果。 |
| `scan_paths()` 提前截断扫描 | 源码明确要求按全部候选计算 `total`，先截取再去重；达到 limit 就停止会破坏现有协议。 |
| `MappingSession.find_best_match()` 交换 `SequenceMatcher` 参数以复用索引 | `SequenceMatcher.ratio()` 并非在所有输入下都对称，交换参数可能改变 90% 阈值附近结果。 |

以上不是认定这些实现都没有问题，而是它们需要比当前三份源码更多的业务约束来安全修改。

---

# 三、推荐合入与验证顺序

建议分成三个独立提交，便于对拍失败时定位。

### Commit 1：状态及配置正确性

```text
APM-01  历史字段失配警告
APM-03  非法模拟月份过滤
APM-04  输出路径覆盖状态
APM-05  映射样本状态失效
```

重点跑：

- 字段映射智能识别、历史配置、撤销。
- 模拟补全、切换年份、季节推荐。
- 导出确认、新建文件夹、覆盖提示。

### Commit 2：数值与报告健壮性

```text
APM-02  容量线有限性及口径保护
APM-06  Excel 汇总有限数值过滤
```

重点跑：

- 快速模式容量线恢复。
- kVA/kW 换算及计费口径。
- 正常数据 Excel 结果逐单元格对拍。
- NaN、Infinity、空数组专项测试。

### Commit 3：纯性能优化

```text
APM-07  光伏月份匹配索引
APM-08  最近文件更新线性化
```

建议直接做旧新实现的随机差分测试，不只依赖固定样例。尤其是月份等距离选择和历史路径重复记录。

最终再执行完整 1336 条 pytest、8 场景 E2E 和原有对拍。

**本批预期边界：**

- 公开函数/方法签名变化：**0**
- 新增第三方依赖：**0**
- 新增 Qt 依赖：**0**
- 新增模块级重量导入：**0**
- 正常输入下返回字段增删：**0**
- 需要重点审核的异常输入语义变化：**APM-01、02、03、06**
- 可明确消除的重复计算：**APM-01、04、07、08**

其中最值得优先合入的是 **APM-01 和 APM-02**。它们修复的是程序可能正常运行、界面也未报错，但实际分析配置已经错误的问题，这类问题比显式异常更难通过用户反馈及时发现。