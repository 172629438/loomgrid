## 1. K5 定案：只改 `__ym__`，不改物理时间

| 字段 | `auto` / `next_day` | `prev_day` |
|---|---|---|
| 原始输入 | 2025-12-31 24:00 | 同左 |
| `__dt__` | 2026-01-01 00:00 | 同左 |
| `__ym__` | 2026-01 | **2025-12** |
| `__date__` / `__d__` | 2026-01-01 | 同左 |
| `__t__` | 00:00 | 同左 |

**年份取原始日期的年份，不能取 `__dt__.year` 拼 helper 返回的月份。**

注意：按此定义，12 月的 `load_array` 可以包含次年 1 月 1 日的物理日期行。这是“只改归月”的必然结果。不要改成 12 月 31 日 00:00，否则会与当天零点错误聚合。

## 2. 具体改法

### ① `core/timegrid.py`：新增共享归月函数

建议保留现有 `resolve_24h_month`，增加 Series 级封装，两个 ingest 共用。

```python
def resolve_24h_ym(dt, combined, mode="auto"):
    if mode not in ("auto", "next_day", "prev_day"):
        raise ValueError("非法24:00归属口径")

    ym = dt.dt.strftime("%Y-%m")
    if mode != "prev_day":
        return ym

    import pandas as pd
    mask = (
        combined.astype(str).str.contains(
            r"(?<!\d)24:00(?::00)?\s*$", na=False
        )
        & dt.notna()
        & dt.dt.day.eq(1)
    )
    if mask.any():
        src = dt[mask] - pd.Timedelta(days=1)
        ym.loc[mask] = src.map(
            lambda d: f"{d.year:04d}-"
                      f"{resolve_24h_month(d.date(), mode):02d}"
        )
    return ym
```

只处理跨月的原始 24:00。原始日期可由物理时间减一天准确还原，无须改变 `_to_dt` 返回签名，也不会误伤正常次日 00:00。

### ② 两份 `_parse_long_to_standard` 都改

- `core/ingest.py`
- `pro_max/plot/ultra_ingest.py`

签名末尾追加 `midnight_24_belongs_to="auto"`。

在 L492 / L258 的 `__dt__` 赋值后增加：

```python
df['__ym__'] = resolve_24h_ym(
    df['__dt__'], combined, midnight_24_belongs_to
)
```

删除原 L508 / L271 的 `__ym__` 赋值，避免覆盖。`__date__` 原样保留。放在 dropna 前可确保索引对齐。

### ③ `pro_max/pipeline/ultra_provider.py`

适配器签名在 `fallback_asset=None` 后追加新参数，调用 `_ultra_parse` 时透传：

```python
midnight_24_belongs_to=midnight_24_belongs_to
```

同时，**两侧扫描入口及 `services/provider.py` 加载调用点必须传入同一口径**，建议使用扫描任务保存的配置快照。D/E 的分组、过滤、pivot 无须改。

### ④ Ultra `_to_dt` 的既有差异

Ultra L336 只认补零连字符日期，确实与 core 不一致。建议另拆兼容性修复，同步 core 的日期归一及提取逻辑。

不要混入本次严格默认回归补丁，否则 Ultra 原本丢弃的斜杠日期会恢复，默认结果也会变化。

## 3. 旧开关：本轮不接管

**只接新参数，不将旧布尔自动映射为 `prev_day`。**

- 新配置缺省值固定 `"auto"`。
- 保留旧 setter、config L210 和 time_fit 兼容层。
- 不给 core 补 getter，不改变 owner 查找结果。
- G 所示仅为兼容层，未见实际归月消费点，本轮不改。

否则历史配置中的 `True` 会从原本不生效变成生效，破坏默认回归。

## 4. 测试判据

以下两份 parser 均跑：

| 输入 | auto / next_day | prev_day |
|---|---|---|
| 2026-04-30 24:00 | 2026-05 | 2026-04 |
| 2025-12-31 24:00 | 2026-01 | 2025-12 |
| 2024-02-29 24:00 | 2024-03 | 2024-02 |

第四条做集成回归：同时输入 `12-31 24:00` 和 `01-01 00:00`，负荷分别为 10、20。默认同月同分钟聚合为 15；`prev_day` 分属两个月，分别为 10、20。断言扫描与加载一致，三个模式的 `__dt__` 完全相同，缺省参数与改前基线一致。