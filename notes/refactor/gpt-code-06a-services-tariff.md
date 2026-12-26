# LoomGrid · 批 6a 服务层深度审查

基于给出的四份源码，建议本批落地 **8 条改动：4 条配置服务、2 条电价推导、1 条时间分辨率、1 条政策台账**。

优先处理会造成配置静默丢失、错误恢复、计算输入污染的问题，其次处理异常值和重复计算。不调整电价政策数据，不改变充放电业务口径，不重排迁移链，不引入第三方依赖。

> **审查说明**：以下为静态源码审查，未实际运行仓库的 pytest、e2e、对拍及分层检查。行号以题面代码块首行为第 1 行估算，定位以逐字旧代码块为准。各替换块互不重叠，可以按编号顺序应用。

## 一、改动总览

| 编号 | 文件 | 核心问题 | 优先级 | 改动风险 |
|---|---|---|---|---|
| SRV-01 | config.py | 备份恢复不做 Schema 校验，坏备份阻断正常恢复 | P0 | 低 |
| SRV-02 | config.py | 无版本号的历史配置被误认成 v14，跳过迁移 | P0 | 中低 |
| SRV-03 | config.py | 保存前实际没有 Schema 校验，可能覆盖正常配置 | P0 | 中低 |
| SRV-04 | timeline.py | 终点标记转换提前修改原数据，异常后重试会二次偏移 | P0 | 中低 |
| SRV-05 | config.py | 并发数脏值导致 TypeError 或向下游传递非整数 | P1 | 低 |
| SRV-06 | tou.py | 未校验非法时刻，跨午夜拆分产生零长度区间 | P1 | 低 |
| SRV-07 | tariff_ledger.py | 非法日期和 datetime 参数造成日期运算崩溃 | P1 | 低 |
| SRV-08 | tou.py | 有谷段仍合并平段，重复构造列表且无关脏数据干扰推导 | P2 | 极低 |

---

# SRV-01：备份恢复必须执行与主配置一致的结构校验

**优先级：P0｜正确性、数据恢复、健壮性**

## 【为什么】

`services/config.py`：

- `_load()`，约 L305–338
- `_restore_backup()`，约 L340–358
- `_validate_config_schema()`，约 L55–116

主配置加载明确执行了 `_validate_config_schema(cfg)`，但备份恢复仅执行 `json.load()`。

这意味着只要 JSON 语法合法，即使结构完全错误，也会被认定为恢复成功。

例如备份目录中存在：

```text
config_20261105_120000_000001.json   ← 最新，内容为 []
config_20261104_120000_000001.json   ← 较旧，内容为正常配置
```

现有执行路径：

```text
主配置损坏
  → _restore_backup()
  → json.load() 成功返回 []
  → 日志记录恢复成功
  → __init__ 调用 self.cfg.setdefault(...)
  → AttributeError
  → 启动失败
```

第二份完全正常的备份根本没有机会被读取。

另一种更隐蔽的情况：

```json
{
    "config_version": 14,
    "app_settings": "broken"
}
```

同样会被当成有效备份，然后在后续配置初始化期间崩溃。

此外，当前 Schema 未校验版本号，`config_version: null`、`"14"` 等值会在 `_migrate()` 的 `< 14` 比较处触发 `TypeError`。主文件和备份都需要保护。

## 【改动】

### 替换 1/2：补齐版本号及旧策略容器的结构校验

**旧代码：**

```python
    if not isinstance(cfg, dict):
        return False
    price_strategies = cfg.get('price_strategies', {})
    if not isinstance(price_strategies, dict):
        return False
```

**→ 新代码：**

```python
    if not isinstance(cfg, dict):
        return False

    # 缺失版本号允许交给历史迁移链处理；
    # 显式提供的版本号必须能安全参与整数版本比较。
    version = cfg.get('config_version', 0)
    if (not isinstance(version, int)
            or isinstance(version, bool)
            or version < 0):
        return False

    # 旧版迁移会调用 old_strategies.update(...)。
    if ('charge_discharge_strategies' in cfg
            and not isinstance(cfg['charge_discharge_strategies'], dict)):
        return False

    price_strategies = cfg.get('price_strategies', {})
    if not isinstance(price_strategies, dict):
        return False
```

### 替换 2/2：恢复时跳过结构异常的备份

**旧代码：**

```python
                with open(os.path.join(self.BACKUP_DIR,bk),'r',encoding='utf-8') as f:
                    cfg = json.load(f)
                log.info(f"从备份 {bk} 恢复配置")
                self.restored_from_backup = True
                return cfg
            except Exception:
                log.debug(f"备份 {bk} 恢复失败", exc_info=True)
```

**→ 新代码：**

```python
                with open(os.path.join(self.BACKUP_DIR,bk),'r',encoding='utf-8') as f:
                    cfg = json.load(f)
                if not _validate_config_schema(cfg):
                    log.warning("备份 %s 结构校验失败，继续尝试更早的备份", bk)
                    continue
                log.info(f"从备份 {bk} 恢复配置")
                self.restored_from_backup = True
                return cfg
            except Exception:
                log.debug(f"备份 {bk} 恢复失败", exc_info=True)
```

## 【风险】

主要风险是误拒绝历史合法配置。因此这里只增加迁移实际依赖的基础类型约束：

- 不要求历史配置一定存在 `config_version`。
- 不强制历史策略已经具有 `groups`。
- 不修改迁移顺序。
- 不在此处限制版本号上界，避免擅自改变未来版本兼容政策。

建议覆盖：

| 测试输入 | 预期 |
|---|---|
| 最新备份为 `[]`，次新备份正常 | 恢复次新备份 |
| 最新备份为 `{"app_settings": null}` | 跳过 |
| 最新备份 `config_version: "14"` | 跳过 |
| 最新备份 `config_version: true` | 跳过 |
| 旧备份无版本号、包含历史月份策略 | 允许进入迁移 |
| 所有备份均不合法 | 回退至深拷贝默认配置 |
| 主配置和备份均正常 | 行为不变 |

这是本批最值得优先合入的恢复链修复。

---

# SRV-02：无版本号的历史配置不能默认标记为当前版本

**优先级：P0｜迁移正确性、历史兼容性**

## 【为什么】

`services/config.py`：

- `Config.__init__()`，约 L196–212
- `_load()`，约 L305–338
- `_migrate()`，约 L229–295

当前逻辑存在三处相互抵消的实现：

```python
old_version = self.cfg.get('config_version', 0)
```

迁移函数本意是将无版本号视为历史版本。

但 `_load()` 提前执行：

```python
cleaned['config_version'] = self.CONFIG_VERSION
```

而 `__init__()` 又会通过 `DEFAULT_CONFIG` 补齐版本号。

因此历史迁移链实际无法识别无版本号的旧配置。

例如：

```json
{
    "price_strategies": {
        "江苏旧策略": {
            "1": [
                {"start": 0, "end": 6, "type": "charge"}
            ]
        }
    },
    "active_strategy": "江苏旧策略"
}
```

现状：

1. Schema 校验通过。
2. `_load()` 将其标记成 v14。
3. `_migrate()` 跳过 `old_version < 14`。
4. 策略仍然是旧的月份字典结构。
5. `get_province_groups()` 读不到 `groups`。
6. 用户看到策略名称，但实际取不到充放电时段。

更严重的是：

```json
{
    "charge_discharge_strategies": {
        "旧策略": {
            "1": []
        }
    }
}
```

其历史策略可能完全没有被迁移进 `price_strategies`。

需要同时覆盖主配置和备份恢复路径，同时避免首次启动无文件时额外写盘。

## 【改动】

### 替换 1/2：正常加载路径保留历史版本语义

**旧代码：**

```python
                if 'config_version' not in cleaned:
                    cleaned['config_version'] = self.CONFIG_VERSION
                cleaned.setdefault('app_settings', {})
```

**→ 新代码：**

```python
                # 已存在的配置文件没有版本号，视为历史版本。
                # 不能提前标成当前版本，否则旧月份策略不会进入迁移链。
                cleaned.setdefault('config_version', 0)
                cleaned.setdefault('app_settings', {})
```

### 替换 2/2：备份恢复路径同样保留历史版本语义

此替换使用 SRV-01 未覆盖的初始化代码块。

**旧代码：**

```python
        self.cfg = self._load()
        with self._lock:
            for key, default_val in self.DEFAULT_CONFIG.items():
                # v2.3.9fix(P2-9): 深拷贝，避免实例与类属性共享同一个嵌套 dict
                self.cfg.setdefault(key, copy.deepcopy(default_val))
            self._migrate()
```

**→ 新代码：**

```python
        self.cfg = self._load()
        with self._lock:
            # 备份恢复不经过 _load() 的 cleaned 分支。
            # 非空历史配置缺版本号时，必须在补默认值之前标记为旧版本。
            if self.cfg and 'config_version' not in self.cfg:
                self.cfg['config_version'] = 0
            for key, default_val in self.DEFAULT_CONFIG.items():
                # v2.3.9fix(P2-9): 深拷贝，避免实例与类属性共享同一个嵌套 dict
                if key not in self.cfg:
                    self.cfg[key] = copy.deepcopy(default_val)
            self._migrate()
```

这里顺带消除了一个真实但较小的性能浪费：

```python
self.cfg.setdefault(key, copy.deepcopy(default_val))
```

Python 会在调用 `setdefault()` 之前计算所有实参，即使键已经存在，也会执行 `deepcopy()`。

改成显式缺键判断后，已经具备完整配置的实例不再无条件深拷贝整份默认 `app_settings`。

## 【风险】

**不要修改 `_migrate()` 内部任何迁移段的顺序。** 本条只修复进入现有迁移链的版本信息。

重点测试：

| 场景 | 预期 |
|---|---|
| 首次启动，无配置文件 | 不因迁移额外写盘、不生成备份 |
| 已存在无版本号旧月份配置 | 正确迁移至 `groups` |
| 已存在无版本号 `charge_discharge_strategies` | 正确并入新策略 |
| 无版本号但已经使用 `groups` | 不重复拆分 |
| 正常 v14 配置连续启动 10 次 | 迁移不新增备份 |
| 无版本号旧备份恢复 | 正确进入迁移 |
| 旧配置存在 `active_strategy` | 按原迁移逻辑补齐 `active_province` |

注意：已存在的无版本号空 JSON 对象 `{}` 会进行一次版本规范化，这是与首次启动没有文件不同的场景。

---

# SRV-03：保存前真正执行 Schema 校验，防止坏数据覆盖最后一份正常配置

**优先级：P0｜持久化安全、数据完整性**

## 【为什么】

`services/config.py`：

- `_validate_config_schema()`，约 L55–116
- `Config.save()`，约 L360–379
- `add_group()`、`update_group()`、`save_strat()`，约 L560–660

Schema 校验器注释明确写着：

> 校验器是唯一入口（导入、载入、保存前都用它）

但实际 `save()` 没有调用它。

例如：

```python
cfg.add_group(
    "自建价区",
    "错误策略",
    [13],
    [{"start": 0, "end": 6, "type": "charge"}],
)
```

或者：

```python
cfg.cfg["price_strategies"]["江苏省"]["groups"][0]["periods"][0]["start"] = None
cfg.save()
```

当前都可能成功写入 JSON。

结果是：

```text
运行期间保存成功
  → 覆盖正常主配置
  → 下次启动 Schema 校验失败
  → 自动恢复旧备份
  → 用户近期其他正常设置跟着回滚
```

另外，Python 的 `json.dump()` 默认允许：

```python
float("nan")
float("inf")
```

序列化为非标准 JSON 的 `NaN`、`Infinity`。策略时刻能够被现有 Schema 拦住，但其他未逐字段校验的设置仍可能带入这些值。

## 【改动】

**旧代码：**

```python
    def save(self):
        with self._lock:
            try:
                tmp = self.FILE+'.tmp'
                with open(tmp,'w',encoding='utf-8') as f:
                    json.dump(self.cfg,f,ensure_ascii=False,indent=2)
                if os.path.exists(self.FILE):
```

**→ 新代码：**

```python
    def save(self):
        with self._lock:
            try:
                # 写临时文件和创建备份之前校验，避免坏配置覆盖正常配置。
                if not _validate_config_schema(self.cfg):
                    log.error("配置保存失败：结构校验未通过，原配置文件保持不变")
                    return False
                tmp = self.FILE+'.tmp'
                with open(tmp,'w',encoding='utf-8') as f:
                    json.dump(
                        self.cfg, f, ensure_ascii=False, indent=2,
                        allow_nan=False,
                    )
                if os.path.exists(self.FILE):
```

保留原有：

- `RLock`。
- 临时文件写入。
- 主文件备份。
- `os.replace()` 原子替换。
- `True/False` 返回协议。
- 异常日志处理。

## 【风险】

此条会拒绝以前能够序列化、但下次启动又无法正常读取的配置，这是预期行为。

需要特别检查实际调用方是否把合法策略月份或时段用 `tuple` 而不是 Schema 规定的 `list` 传入；旧 `json.dump()` 能把元组转换为数组，但保存前校验会拒绝元组。若仓库存在这种调用，应先在对应写入入口规范化为列表，而非放宽结构校验。

建议测试：

```python
before = Path(cfg.FILE).read_bytes()

cfg.cfg["app_settings"] = None
assert cfg.save() is False

assert Path(cfg.FILE).read_bytes() == before
```

还应覆盖：

- 月份为 `0`、`13`、`True`。
- 时刻为 `"8"`、`None`、`NaN`、`Infinity`。
- 合法端点 `0`、`24`。
- 任意设置含非有限浮点数时主文件不变。
- 校验失败不创建新备份。
- 合法配置正常保存、重载、对拍一致。
- 历史 v13 配置完成迁移后仍可保存。

**边界说明**：此补丁保证的是磁盘上的正常配置不被覆盖，不提供内存事务回滚。当前各写入方法先修改 `self.cfg` 再调用 `save()`，保存失败后内存状态仍可能需要调用方纠正。不要在本条中引入整份配置的事务式深拷贝，改动范围和性能代价都过大。

---

# SRV-04：时间轴先完整验证，再提交终点转换结果，防止失败重试重复偏移

**优先级：P0｜计算正确性、异常安全**

## 【为什么】

`services/timeline.py`：

- `unify_time_resolution()`，约 L35–106
- `timestamp_position == "end"` 分支，约 L49–62
- `_axis()`，约 L64–87

当前处理顺序为：

```text
遍历所有月份
    直接更新 data["time_labels"]

再遍历所有月份
    校验负荷矩阵和标签
    校验重复时间
    排序
```

假设输入：

```python
monthly_data = {
    "2025-12": {
        "time_labels": ["01:00", "02:00"],
        "load_array": np.array([[10.0, 20.0]]),
    },
    "2026-01": {
        "time_labels": ["01:00", "02:00"],
        "load_array": np.array([[30.0]]),
    },
}
```

调用：

```python
unify_time_resolution(
    monthly_data,
    timestamp_position="end",
    step_minutes=60,
)
```

第二个月矩阵与标签长度不一致，必然报错。

但第一个月的时间标签已经从：

```text
01:00、02:00
```

改为：

```text
00:00、01:00
```

调用方修复第二个月后复用原字典重试，第一个月又会往前移动一次：

```text
23:00、00:00
```

最终负荷曲线整体偏移一个采样周期，跨午夜及跨年数据尤其不容易肉眼发现。

另有一个性能问题：

```python
order = np.argsort(minutes, kind="stable")
arr = arr[:, order]
```

即使时间标签原本已经有序，也执行一次排序及高级索引矩阵复制。

## 【改动】

### 替换 1/3：将终点转换移到私有时间轴解析流程

**旧代码：**

```python
    if timestamp_position == "end":
        from core.timegrid import normalize_samples

        for data in monthly_data.values():
            labels = list(data["time_labels"])
            times = [_parse_min(t) for t in labels]
            shifted, _ = normalize_samples(
                times, times, sample_semantics=sample_semantics,
                timestamp_position="end", step_minutes=step_minutes,
            )
            data["time_labels"] = [
                "%02d:%02d" % divmod(int(round(m)) % 1440, 60)
                for m in shifted
            ]

    def _axis(data):
        arr = np.asarray(data["load_array"], dtype=float)
        labels = list(data["time_labels"])

        if arr.ndim != 2 or arr.shape[1] != len(labels):
            raise ValueError("负荷数组与时间标签数量不一致")

        minutes = np.asarray(
            [_parse_min(t) for t in labels],
            dtype=float,
        )

        if not np.isfinite(minutes).all():
            raise ValueError("存在非法时间标签")

        order = np.argsort(minutes, kind="stable")
        minutes = minutes[order]
        labels = [labels[i] for i in order]
        arr = arr[:, order]

        if len(minutes) >= 2 and np.any(np.diff(minutes) <= 0):
            raise ValueError("时间标签存在重复时刻")

        return arr, labels, minutes
```

**→ 新代码：**

```python
    if timestamp_position == "end":
        from core.timegrid import normalize_samples

    def _axis(data):
        arr = np.asarray(data["load_array"], dtype=float)
        labels = list(data["time_labels"])

        if arr.ndim != 2 or arr.shape[1] != len(labels):
            raise ValueError("负荷数组与时间标签数量不一致")

        times = [_parse_min(t) for t in labels]
        minutes = np.asarray(times, dtype=float)

        if not np.isfinite(minutes).all():
            raise ValueError("存在非法时间标签")

        # 只转换局部副本。所有月份校验通过之前，不修改调用方数据。
        if timestamp_position == "end" and labels:
            shifted, _ = normalize_samples(
                times, times, sample_semantics=sample_semantics,
                timestamp_position="end", step_minutes=step_minutes,
            )
            labels = [
                "%02d:%02d" % divmod(int(round(m)) % 1440, 60)
                for m in shifted
            ]
            if len(labels) != arr.shape[1]:
                raise ValueError("时间标签归一后与负荷数组长度不一致")
            minutes = np.asarray(
                [_parse_min(t) for t in labels],
                dtype=float,
            )
            if not np.isfinite(minutes).all():
                raise ValueError("存在非法时间标签")

        # 常规有序时间轴不需要排序；乱序时仍使用稳定排序。
        delta = np.diff(minutes)
        if np.any(delta < 0):
            order = np.argsort(minutes, kind="stable")
            minutes = minutes[order]
            labels = [labels[i] for i in order]
            arr = arr[:, order]
            delta = np.diff(minutes)
        else:
            # 保留原有返回矩阵与输入矩阵相互独立的行为。
            arr = arr.copy()

        if np.any(delta == 0):
            raise ValueError("时间标签存在重复时刻")

        return arr, labels, minutes
```

这里刻意保留 `arr.copy()`，而非直接复用 `arr`。原实现高级索引会创建独立矩阵，直接消除复制可能意外改变调用方持有原数组引用时的行为。

### 替换 2/3：校验错误携带月份定位信息

**旧代码：**

```python
    axes = {
        month: _axis(data)
        for month, data in monthly_data.items()
    }
```

**→ 新代码：**

```python
    axes = {}
    for month, data in monthly_data.items():
        try:
            axes[month] = _axis(data)
        except ValueError as exc:
            raise ValueError(f"月份 {month}：{exc}") from exc
```

保留异常类型以及原始错误文本，增加月份信息，排查跨年、多月份数据时特别有用。

### 替换 3/3：保留单点数据的终点标记转换行为

**旧代码：**

```python
    if len(ref_minutes) < 2:
        return monthly_data
```

**→ 新代码：**

```python
    if len(ref_minutes) < 2:
        # 原实现即使不重采样，也会对终点标记执行标签转换。
        if timestamp_position == "end":
            for month, data in monthly_data.items():
                data["time_labels"] = list(axes[month][1])
        return monthly_data
```

## 【风险】

本条不修改以下核心计算：

- `_edges()` 的区间边界推算。
- 使用点数最多月份作为参考轴。
- 完整日周期判断。
- 累计电量插值。
- 缺失时长判定。
- 非周期轴区间外最近有效功率延伸。
- `np.diff(e) / target_widths` 电量守恒计算。

性能方面，对于原本有序的时间轴，省去排序和列高级索引重排，但仍保留矩阵独立复制语义，不宣称消除全部矩阵复制。

建议至少覆盖：

| 测试场景 | 核心断言 |
|---|---|
| 后一个月份数组长度错误 | 前一个月标签、矩阵均未改变 |
| 后一个月存在重复时间 | 所有月份保持原输入状态 |
| 异常后修复并重试 | 与全新输入一次成功的结果相同 |
| 跨年 `2025-12`、`2026-01` | 不改变月份键，不重复偏移 |
| 终点标签含 `24:00` | 与原有效输入对拍一致 |
| 乱序时间轴 | 标签与负荷列同步排序 |
| 全空月份 | 不因时间转换额外崩溃 |
| 单点月份 | 保留原有常值填充行为 |
| 相同点数、不同时间轴 | 仍执行重采样 |
| 完整日不同相位 | 重采样前后总电量守恒 |
| 部分真实 NaN | 缺失传播与原实现一致 |

特别注意：文件头明确指出还存在另一份实现。若仓库主程序仍保留独立算法，本条提交前必须执行两份实现的对拍，并同步其对应逻辑；本答复不修改范围外文件。

---

# SRV-05：并发数配置必须返回合法整数，不能直接对脏值执行 min/max

**优先级：P1｜健壮性、配置兼容性**

## 【为什么】

`services/config.py`：

- `get_scan_workers()`，约 L735–740
- `get_plot_processes()`，约 L742–748

当前实现：

```python
return max(1, min(user_val, 8))
```

假定配置值已经是整数，但 `_validate_config_schema()` 并未约束这两个字段。

实际边界：

| 配置值 | 当前结果 |
|---|---|
| `"4"` | `TypeError` |
| `""` | `TypeError` |
| `[]` | `TypeError` |
| `{}` | `TypeError` |
| `True` | 可能被当作整数 1 |
| `2.5` | 返回浮点数 2.5 |
| `0` | 返回 1 |
| `99` | 返回 8 |
| `None` | 自动计算 |

在进程池、线程池构造期间，非整数并发数可能进一步产生难以关联到配置文件的异常。

两个 getter 还完全重复了一段逻辑，容易出现只修复其中一处的情况。

## 【改动】

**旧代码：**

```python
    def get_scan_workers(self):
        user_val = self.app_set('scan_workers')
        if user_val is not None:
            return max(1, min(user_val, 8))
        return _default_scan_workers()

    def get_plot_processes(self):
        user_val = self.app_set('plot_processes')
        if user_val is not None:
            return max(1, min(user_val, 8))
        return _default_plot_processes()
```

**→ 新代码：**

```python
    def _worker_count(self, key, default_factory):
        """读取并发数；合法值限制在 1-8，脏值回退自动计算。"""
        value = self.app_set(key)
        if value is None:
            return default_factory()

        if isinstance(value, int) and not isinstance(value, bool):
            count = value
        elif isinstance(value, float) and value.is_integer():
            count = int(value)
        elif isinstance(value, str):
            try:
                count = int(value.strip())
            except ValueError:
                count = None
        else:
            count = None

        if count is None:
            log.warning("配置项 %s 的并发数无效，使用自动计算值", key)
            return default_factory()

        return max(1, min(count, 8))

    def get_scan_workers(self):
        return self._worker_count('scan_workers', _default_scan_workers)

    def get_plot_processes(self):
        return self._worker_count('plot_processes', _default_plot_processes)
```

设计要点：

- 允许兼容历史数字字符串，例如 `"4"`。
- 允许 JSON 中的整数型浮点数 `4.0`。
- 拒绝 `True`、`False`。
- 拒绝非整数浮点数，不静默截断 `2.9 → 2`。
- `NaN`、正负无穷不会通过 `is_integer()`。
- 只有回退时才计算默认并发数。
- 不主动改写配置，不额外触发保存。

## 【风险】

保持既有范围 `1–8` 和自动计算函数不变。

建议参数化覆盖：

```python
[
    (1, 1),
    (4, 4),
    (8, 8),
    (0, 1),
    (-5, 1),
    (100, 8),
    (" 4 ", 4),
    (4.0, 4),
]
```

另外通过 monkeypatch 将默认计算函数固定返回 `3`，验证：

```python
[
    None,
    True,
    False,
    "",
    "abc",
    [],
    {},
    2.5,
    float("nan"),
    float("inf"),
]
```

上述均返回整数 `3`。

两条公共 getter 都要运行同一组测试，避免仅修复扫描并发数、遗漏绘图进程数。

---

# SRV-06：跨午夜区间拆分剔除零长度片段，同时拒绝非法时刻

**优先级：P1｜电价推导正确性、边界**

## 【为什么】

`services/tou.py`：

- `_merge_intervals()`，约 L31–66
- `derive_periods()`，约 L69–118

当前跨午夜处理：

```python
elif b < a:
    flat_iv.append((a, 24.0))
    flat_iv.append((0.0, b))
```

当遇到恰好位于午夜的端点时，会制造空区间：

```python
(22, 0)  → (22, 24) + (0, 0)
(24, 6)  → (24, 24) + (0, 6)
(24, 0)  → (24, 24) + (0, 0)
```

其中前两种表示合法的非零时段，但并没有必要制造额外空区间；第三种没有任何实际时长，却可能在首尾重组后产生：

```python
[(24.0, 0.0)]
```

进一步导致：

```python
if valley:
```

错误判断为存在有效谷段，影响无谷段价差分支。

另一个问题是没有约束时刻范围：

```python
_merge_intervals([(-2, 6)])
_merge_intervals([(8, 26)])
_merge_intervals([(8, float("inf"))])
```

会输出非法电价时段。

而 NaN 更隐蔽：

```python
b > a
b < a
```

当 `a` 或 `b` 为 NaN 时，两次比较均为假，非法时段被静默丢弃，可能把本来有谷段的策略误判成无谷段。

## 【改动】

**旧代码：**

```python
    flat_iv = []
    for a, b in intervals:
        a, b = float(a), float(b)
        if b > a:
            flat_iv.append((a, b))
        elif b < a:                 # 跨午夜
            flat_iv.append((a, 24.0))
            flat_iv.append((0.0, b))
    if not flat_iv:
        return []
```

**→ 新代码：**

```python
    flat_iv = []
    for a, b in intervals:
        if isinstance(a, bool) or isinstance(b, bool):
            raise ValueError(f"电价时段端点不能是布尔值：({a!r}, {b!r})")
        try:
            a, b = float(a), float(b)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(
                f"电价时段端点必须是数值：({a!r}, {b!r})"
            ) from exc

        # 同时拒绝负数、超过 24 的端点、NaN 和正负无穷。
        if not (0.0 <= a <= 24.0 and 0.0 <= b <= 24.0):
            raise ValueError(
                f"电价时段端点必须在 0 至 24 之间：({a!r}, {b!r})"
            )

        if b > a:
            flat_iv.append((a, b))
        elif b < a:                 # 跨午夜，只保留正时长片段
            if a < 24.0:
                flat_iv.append((a, 24.0))
            if b > 0.0:
                flat_iv.append((0.0, b))
    if not flat_iv:
        return []
```

没有改动后续：

```python
flat_iv.sort()
```

以及：

- 相邻区间合并。
- 重叠区间去重。
- `1e-9` 浮点容差。
- 首尾相接重新合成跨午夜区间。
- 峰与尖峰的合并规则。
- 谷与深谷的合并规则。

## 【风险】

唯一需要特别确认的是午夜等价表示的下游兼容性：

```python
(22, 0)
```

规范化后可能输出：

```python
(22.0, 24.0)
```

两者覆盖的实际时刻相同，但字典中的 `end` 字面值不同。现有内置表已经大量使用 `24` 作为终点，因此这与既有端点协议一致，仍应通过下游对拍确认。

推荐测试：

| 输入 | 预期合并结果 |
|---|---|
| `[]` | `[]` |
| `[(0, 24)]` | `[(0.0, 24.0)]` |
| `[(0, 0)]` | `[]` |
| `[(24, 24)]` | `[]` |
| `[(24, 0)]` | `[]` |
| `[(22, 0)]` | `[(22.0, 24.0)]` |
| `[(24, 6)]` | `[(0.0, 6.0)]` |
| `[(22, 6)]` | `[(22.0, 6.0)]` |
| `[(22, 24), (0, 6)]` | `[(22.0, 6.0)]` |
| `[(10, 12), (12, 14)]` | `[(10.0, 14.0)]` |
| `[(17, 23), (19, 21)]` | `[(17.0, 23.0)]` |
| 非有限值、负时刻、超过 24、布尔值 | `ValueError` |

必须额外对拍所有内置价区的全部月份。

---

# SRV-07：台账过期判断统一日期类型，非法日期保守视为待核验

**优先级：P1｜健壮性、政策核验可靠性**

## 【为什么】

`services/tariff_ledger.py`：

- `_as_date()`，约 L32–36
- `stale()`，约 L69–81

当前实现：

```python
elif isinstance(today, str):
    today = _as_date(today)
return (today - d).days > max_age_days
```

存在两个稳定可复现的异常。

### 情况一：非法日期字符串

```python
stale("江苏省", today="2026-02-30")
```

`_as_date()` 返回 `None`，后面变成：

```python
None - datetime.date(...)
```

抛出 `TypeError`。

### 情况二：传入 datetime

```python
stale("江苏省", today=datetime.datetime.now())
```

`datetime.datetime` 与 `datetime.date` 不能直接做这里需要的日期差运算，同样会触发 `TypeError`。

这个场景在定时核验、导出及调用方使用当前时间时很容易发生。

对于台账核验，已有语义是：

```text
价区不存在 → True
checked 缺失 → True
checked 非法 → True
```

参考日期无法解析时也应保守地提示需要核验，而不是让整批台账查询中断。

## 【改动】

**旧代码：**

```python
    if today is None:
        today = _dt.date.today()
    elif isinstance(today, str):
        today = _as_date(today)
    return (today - d).days > max_age_days
```

**→ 新代码：**

```python
    if today is None:
        today = _dt.date.today()
    elif isinstance(today, _dt.datetime):
        # datetime 是 date 的子类，必须先判断。
        today = today.date()
    elif isinstance(today, str):
        today = _as_date(today)

    if not isinstance(today, _dt.date):
        # 无法建立可靠的核验基准日，保守标记为待核验。
        return True

    return (today - d).days > max_age_days
```

这里不修改：

- 缺失价区的返回值。
- 缺失 `checked` 的返回值。
- `checked` 的解析规则。
- `>` 而不是 `>=` 的过期边界。
- `lookup()` 的当前版本台账语义。
- `ledger()` 的返回结构。

## 【风险】

新增行为仅针对此前会异常的非法输入。

建议覆盖：

```python
checked = datetime.date(2026, 11, 4)
```

| `today` | `max_age_days` | 预期 |
|---|---:|---|
| `checked` | 365 | False |
| `checked + timedelta(days=365)` | 365 | False |
| `checked + timedelta(days=366)` | 365 | True |
| `"2026-02-30"` | 365 | True |
| `""` | 365 | True |
| `datetime.datetime(2027, 11, 5, 12, 0)` | 365 | True |
| 合法 ISO 日期字符串 | 365 | 与 date 输入相同 |
| `None` | 365 | 使用当前系统日期 |
| 未知价区 | 365 | True |

还应覆盖跨年、闰年日期差，确保仍使用实际日历天数，不手工计算年份差。

---

# SRV-08：有谷段时完全跳过平段解析；使用迭代器消除临时列表拼接

**优先级：P2｜性能、业务隔离、可维护性**

## 【为什么】

`services/tou.py`：

- `derive_periods()`，约 L88–116
- `services/config.py::_builtin_groups()`，约 L490–514

现有电价推导：

```python
valley = _merge_intervals(list(...) + list(...))
peak = _merge_intervals(list(...) + list(...))
flat = _merge_intervals(...)
ratios = ...
```

无论最终是否有谷段，都会：

1. 构造谷段列表副本。
2. 构造深谷列表副本。
3. 拼接新的列表。
4. 构造峰段列表副本。
5. 构造尖峰列表副本。
6. 拼接新的列表。
7. 遍历、浮点转换、排序、合并平段。

但业务已经明确：

> 有谷段时，平段一律不参与。

题面内置的绝大多数有效月份都具有谷段或深谷段。因此，绝大部分情况下平段合并完全没有实际用途。

而且这不只是性能问题。

例如：

```python
tou = {
    "valley": [(0, 6)],
    "peak": [(16, 22)],
    "flat": [("bad", 16)],
}
```

明明只需要谷充峰放，却会因为完全不参与策略的平段异常而推导失败。

`Config._builtin_groups()` 每次还会遍历月份逐一调用 `derive_periods()`，进一步放大重复工作。

## 【改动】

### 替换 1/3：引入标准库迭代器工具

**旧代码：**

```python
from __future__ import annotations

__all__ = ["derive_periods", "PROVINCE_TOU", "list_provinces", "periods_for"]
```

**→ 新代码：**

```python
from __future__ import annotations

from itertools import chain

__all__ = ["derive_periods", "PROVINCE_TOU", "list_provinces", "periods_for"]
```

`itertools` 是 Python 标准库，不增加依赖。

### 替换 2/3：消除时段列表拼接，延迟获取平段及比价信息

**旧代码：**

```python
    valley = _merge_intervals(list(tou.get("valley") or []) +
                              list(tou.get("deep") or []))
    peak = _merge_intervals(list(tou.get("peak") or []) +
                            list(tou.get("sharp") or []))
    flat = _merge_intervals(tou.get("flat") or [])
    ratios = tou.get("ratios") or {}

    periods = []
```

**→ 新代码：**

```python
    # 两侧分别合并；chain 避免复制各段列表后再次拼接。
    valley = _merge_intervals(chain(
        tou.get("valley") or (),
        tou.get("deep") or (),
    ))
    peak = _merge_intervals(chain(
        tou.get("peak") or (),
        tou.get("sharp") or (),
    ))

    periods = []
```

### 替换 3/3：只有无谷段且峰平价差达标时才解析平段

**旧代码：**

```python
    # 无谷段：评估峰平价差，够大才用平段充电
    peak_ratio = float(ratios.get("peak") or ratios.get("sharp") or 0)
    flat_ratio = float(ratios.get("flat") or 1.0)
    if peak_ratio - flat_ratio >= flat_spread_threshold:
        for a, b in flat:
```

**→ 新代码：**

```python
    # 无谷段：评估峰平价差，够大才用平段充电。
    # 有谷段时不解析平段和比价；价差不足时也无需合并平段。
    ratios = tou.get("ratios") or {}
    peak_ratio = float(ratios.get("peak") or ratios.get("sharp") or 0)
    flat_ratio = float(ratios.get("flat") or 1.0)
    if peak_ratio - flat_ratio >= flat_spread_threshold:
        flat = _merge_intervals(tou.get("flat") or ())
        for a, b in flat:
```

## 【风险】

`chain()` 按原有顺序遍历两个时段序列，`_merge_intervals()` 本身只遍历一次输入，因此与原列表拼接的时段集合一致。

**没有修改任何正常输入的充放电决策条件。**

| 场景 | 应保持的行为 |
|---|---|
| 有谷、有峰、有平 | 谷充峰放，平段不参与 |
| 有深谷、无普通谷 | 深谷充电 |
| 尖峰与峰重叠 | 合并后仅放电一次 |
| 深谷与谷重叠 | 合并后仅充电一次 |
| 有谷、无比价 | 正常谷充峰放 |
| 无谷、价差不足 | 空策略 |
| 无谷、价差达到阈值 | 平充峰放 |
| 无谷、只有尖峰比价 | 保留原尖峰比价回退逻辑 |
| 有谷、平段数据异常 | 不再干扰有效谷峰推导 |
| 空字典 | `[]` |

性能验证可对 `_merge_intervals()` 做调用计数：

```text
有谷月份：原 3 次 → 新 2 次
无谷且价差不足：原 3 次 → 新 2 次
无谷且价差达标：原 3 次 → 新 3 次
```

峰、谷两侧还各自消除了输入列表复制和拼接。

实际耗时收益需要基准测试确认，不建议仅凭调用次数宣称整体加速百分比。

---

# 二、另外发现但本批不建议直接修改的事项

以下为审查边界说明，不计入上述 8 条改动，也不建议未经业务确认就混入本批提交。

## 1. 陕西月份重复定义是确定存在的数据维护问题

`services/tou.py::PROVINCE_TOU["陕西"]`：

```python
((1, 2, 3, 4, 5, 6, 9, 10, 11), {
```

后面又出现：

```python
((1, 12), {
```

当前 `_months()` 使用：

```python
out[str(m)] = tou
```

所以 1 月先被写入普通峰谷策略，再被冬季含尖峰策略覆盖。

最终运行结果是冬季策略，目前并不必然算错，但存在隐式覆盖。

不建议本批直接把 `_months()` 改成遇到重复月份就抛异常，否则模块导入阶段会立即失败。应先核对政策和数据定义，再单独引入内置数据完整性测试。

## 2. 不建议直接给 `periods_for()` 或 `_builtin_groups()` 添加 `lru_cache`

当前返回对象包含可变的：

```python
list[dict]
```

直接缓存会造成：

```python
a = periods_for("江苏省", 1)
a[0]["start"] = 99

b = periods_for("江苏省", 1)
```

如果复用缓存对象，第二次调用也可能得到被污染的值。

同时 `PROVINCE_TOU` 是公开导出的可变字典，现有测试若通过 monkeypatch 替换政策数据，缓存会引入失效问题。

本批采用 SRV-08 的惰性解析更稳妥，避免为少量月份数据引入缓存一致性问题。

## 3. 不建议把 `timeline.py` 改回 `np.interp()` 直接插值负荷值

当前实现虽然逐行循环，但插值对象是累计电量和累计缺失时长，而不是瞬时功率。

这是保证以下语义的重要基础：

- 不同粒度的区间平均功率重采样。
- 完整日能量守恒。
- 时间错相处理。
- 真实缺失值不被误填。

没有可靠的性能基准前，不应为了所谓向量化直接创建：

```python
源时间点数 × 目标时间点数
```

的稠密重叠矩阵。高分辨率下可能把当前接近线性的工作内存扩大到平方级。

## 4. 台账 `lookup(year, month)` 不能自行解释成历史政策查询

目前 `year` 是查询结果中的年份标记，不是政策版本选择器。

因此：

```python
lookup("江苏省", 2024, 1)
lookup("江苏省", 2026, 1)
```

可能返回相同政策时段。这与模块说明中的“只有当前版”一致。

不能仅凭 `checked` 时间判断政策生效日期，更不能擅自根据 `year` 屏蔽某一年的策略。真正的历史台账需要有效期和政策版本数据，已经超出本批范围。

---

# 三、建议的合入与验收顺序

## 第一组：配置持久化与恢复安全

```text
SRV-01 → SRV-02 → SRV-03
```

三条一起验证，因为它们覆盖同一条生命周期：

```text
加载
  → 校验
  → 历史版本识别
  → 原有迁移链
  → 保存
  → 备份
  → 恢复
```

最重要的验收标准不是“启动不报错”，而是**历史策略数据和最近一次正常配置均未静默丢失**。

## 第二组：电价推导

```text
SRV-06 → SRV-08
```

先修复区间边界，再做惰性计算优化。

建议合入前后对所有 33 个内置价区、12 个月逐项输出基准结果，总计：

```text
33 × 12 = 396 组
```

不仅比较时段覆盖，还比较完整返回结构：

```python
{
    "start": ...,
    "end": ...,
    "type": ...,
}
```

重点覆盖：

- 江西半小时端点及深谷。
- 北京尖峰与峰段拼接。
- 山西尖峰与峰段重叠。
- 新疆深谷嵌套。
- 吉林跨午夜分段合并。
- 黑龙江半小时跨午夜。
- 贵州全部缺失月份。
- 西藏部分月份缺失。
- 宁夏比价为空。
- 陕西 1 月、12 月。

## 第三组：时间分辨率

```text
SRV-04
```

独立提交，单独执行时间轴、电量守恒、V4/V5 消费端对拍，特别关注输入异常后复用同一字典重试。

## 第四组：局部健壮性

```text
SRV-05 → SRV-07
```

两个改动互不依赖，适合参数化测试。

## 最终验收

至少执行：

```bash
python tools/check_layering.py
python -m pytest -q
```

并沿用仓库现有入口执行两组 e2e（9 + 8 场景）以及数值对拍。

| 验收项 | 要求 |
|---|---|
| 分层检查 | 无新增违规 |
| 原有 1349 条 pytest | 全部通过 |
| 新增边界回归用例 | 全部通过 |
| e2e 9 + 8 场景 | 全部通过 |
| 396 组内置电价月度对拍 | 正常输入结果一致 |
| 时间分辨率对拍 | 正常输入数值及 NaN 分布一致 |
| v14 原有迁移顺序 | 零调整 |
| 公开函数签名 | 零变化 |
| 返回字典字段 | 零变化 |
| 新增第三方依赖 | 0 |
| 新增 UI 框架 import | 0 |

**综合建议：本批 SRV-01～04 属于优先修复项，SRV-05～07 属于可靠性增强，SRV-08 属于业务口径清晰且风险很低的性能优化。** 八条均为局部替换，不需要重写文件或重新设计服务层架构。