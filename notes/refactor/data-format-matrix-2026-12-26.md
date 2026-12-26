# 多格式负荷数据 → 全流程实测矩阵（2026-12-26）

工具：`tools/data_format_matrix.py`（`build_release/ui_review/data_format_matrix.json`）
口径：每种格式一份文件 → **自动映射**（`pro.pipeline.stages.build_mappings` → `core.ingest._smart_classify_columns`，
和 MappingDialog 的「智能识别」同源）→ 扫描（`scan_all`）→ 经 `services.provider.DataProvider`
取每组宽表 → 对比真值（天数 / 点数 / 峰值 / 总电量）。

真值（`tests/_e2e_fixtures.py`）：load[d][p] = d*1000+p（3 天 × 96 点 → 峰值 2095、总电量 301680）。

## 1. 矩阵结果（自动识别）

| # | 格式 | 文件 | 自动映射（format/date/time） | 组数 | 天数/点数 | 峰值 / 总电量 | 真值对比 | 结论 |
|---:|---|---|---|---:|---|---|---|---|
| 1 | 宽表 96 点 | wide_96.xlsx | wide / 日期 | 1 | 3 / 96 | 2095 / 301680 | ✅ exact | 过 |
| 2 | 宽表 48 点 | wide_48.xlsx | wide / 日期 | 1 | 3 / 48 | 2047 / 147384 | ✅ exact | 过 |
| 3 | 长表 · 首列「采集时间」 | long_basic.xlsx | **long / 采集时间 / 采集时间** | 1 | 3 / 96 | 2095 / 301680 | ✅ exact | **修后过**（原：自动映射未命中） |
| 4 | 宽表示数（日重置累计） | wide_accumulated.xlsx | wide / 日期 | 1 | 2 / 96 | **480 / 55680**（原值，未差分） | ❌ 不是功率 | 自动识别不认示数表 → 见 §2 |
| 5 | 转置宽表（半天 48 点） | wide_transposed.xlsx | —（未命中） | 0 | — | — | — | 见 §3 限制 |
| 6 | 转置宽表 · 全天 48 点（30min） | transposed_fullday_48.xlsx | wide_transposed / 2026-07-01 / 时刻 | 1 | 2 / 48 | 1047 / 50256 | ✅ exact | 过 |
| 7 | 无年份日期 | wide_yearless.xlsx | wide / 日期 | 1 | 2 / 96 | 1095 / 105120 | ✅ exact | 过（按 2026 年补，日志有提示） |
| 8 | 多资产（2 回路 × 长表） | long_two_assets.xlsx | long / 采集时间 | **2** | 3 / 96 | 2095 / 301680 | ✅ | 过（拆成 2 组） |
| 9 | 宽表 96 点 · CSV | wide_96.csv | wide / 日期 | 1 | 3 / 96 | 2095 / 301680 | ✅ exact | 过 |
| 10 | 长表 · CSV | long_96.csv | long / 采集时间 | 1 | 3 / 96 | 2095 / 301680 | ✅ exact | **修后过** |
| 11 | 脏数据 CSV（空行+缺列+乱码） | dirty_wide.csv | long / 日期（load_col 空） | 0 | — | — | — | ❌ 自动不中 → 手动宽表可扫（§4） |
| 12 | 中文年月（2026年7月/8月） | wide_cn.xlsx | wide / 日期 | 2 | 各 1 / 96 | 95 / 4560（第 1 组） | ✅ | 过（按月份拆 2 组，每组件 1 天是对的） |

> 说明：「中文年月」的 truth 是 2 天；检测成 2 组 × 1 天/96 点（7 月 1 天 + 8 月 1 天）→ 数值对。
> 「多资产」真值 = 全量 load；两组各为 offset 0 / 10000 的副本，第一组 2095 / 301680 对。

## 2. 累计示数（差分）：自动不认，手动选「正向有功示数表」能对

- 自动：`format_type=wide`（`_detect_wide_matrix` 命中在前，累加判定被跳过）→ 直接拿读数当功率（480/55680），**错的**。
- 手动（映射对话框选「正向有功示数表」→ `format_type=accumulated`）：
  **2 天 / 95 点 / 峰值 16.0 / 总电量 3040** —— step=4 kWh/15min → 4/0.25h=16 kW，
  95 点是首点无数可差被丢（fixture 既定口径）→ ✅ 与 `make_wide_accumulated` 的期望一致。
- → 结论：**示数表不是「自动识别」能覆盖的形态，走 UI 的手动选项**。待改（可选）：宽表矩阵也做累加判定。

## 3. 转置宽表：全天 48 点自动能认，半天（<12h）不会认

- 自动 `_detect_transposed_wide` 要求时刻列覆盖 ≥12 小时（`_span >= 720` 分钟，防止把累积读数误当时刻）。
- `make_wide_transposed(48)` 取 `TIMES_96[:48]` = 00:00–11:45，跨度 705 分钟 < 720 → 判定跳过（自动映射未命中）。
- 补的「全天 48 点（00:00–23:30）」：跨度 1410 → 命中 `wide_transposed` → 2 天 / 48 点 / 1047 / 50256 = 真值 ✅。
- 手动选「转置宽表」对半点表也能扫对：2 天 / 48 点 / 1047 / 50256 ✅。
- → 不属 bug：这是「防误判」的保守阈值（注释里 v2.3.9fix C9 有记录）。半天表请在映射对话框手动选「转置宽表」。

## 4. 脏数据（空行 + 缺列 + 乱码行）

- 文件：表头 + 正常行(day0) + 空行 + `乱码行,xxx,yyy,`（缺列）。
- 自动：`_detect_wide_matrix` 能给出 (日期, load 列) 但 `_smart_classify_columns` 的「样本验证」拼错
  → 日期抽样命中 1/2 = 50% < 60% → 回落到 long，load_col 空 → 扫描报「未找到所需列」→ 0 组。
- 手动选「宽表」+ 选日期/96 列：扫描 **1 组 / 1 天 / 96 点 / max 95 / sum 4560** —— 就是 day0 的正确曲线；
  乱码行被跳过（日志：「1 行的日期无法识别，已跳过」）✅。
- 注：被 `xxx/yyy` 污染的那两列（00:00、00:15）自动宽表检测会剔除（numeric ratio 0.5 < 0.9）→ 自动路即使强行认宽表也会少 2 点；
  手动选全 96 列后扫出来是 96 点（扫描端对非数值 coerce）→ 说明「手动宽表」这条路是对的。

## 5. 本次改动

| 改动 | 文件 | 测试 |
|---|---|---|
| `date_kw` 补 `采集时间 / 采集日期 / 记录时间 / 数据时间`（+ 注释说明）→ 长表首列「采集时间」自动识别 date_col（并同时是 time_col，datetime 合并列） | `core/ingest.py::_smart_classify_columns` | `tests/test_data_format_matrix_fixes.py`（3 条：采集时间命中 date_col / 日期优先不打架 / auto_mapping 端到端） |

之前 `date_kw = ['日期','date','时间戳','timestamp']` → '采集时间' 只命中 time_kw → 没有 date_col → `auto_mapping` 返回 None → 整文件跳过。
修后：长表 xlsx / csv、多资产长表（采集时间 + 资产列）全部自动命中并对上真值。

## 6. 全流程（Pro / Pro Max）核对

- `tools/e2e_pro.py`：9/9（normal / resume / quick / cancel / batch / badfile / badonly / retry / retryfail）——
  含 wide/long、坏文件混批、纯坏数据、重试。
- `tools/e2e_promax.py`：8/8（同上 + deny）—— 映射→预览→确认→生成 全链路。
- 本轮 data_format 的自动识别走的是与 MappingDialog 同一函数（`_smart_classify_columns`），
  e2e 走的是显式 mapping；两条合起来覆盖「自动识别」+「全流程」。
- 新回归 `python -m pytest tests -q` → 1328 passed（含新增 3 条）。

## 7. 遗留（写明）

1. 示数表自动识别（宽表行列累加判定）：未做，走 UI 手动「正向有功示数表」。
2. 转置 <12h 不自动认：沿用旧阈值，不放开。
3. 脏数据自动不中：手动宽表可扫。如要自动兜底，需放宽「样本日期命中比 0.6」——有把「户号」误判成日期的旧坑（v2.3.8 注释），暂不动。
