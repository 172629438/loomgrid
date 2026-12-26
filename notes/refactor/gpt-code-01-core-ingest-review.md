# GPT 写代码 · 批 1 审查记录（core/ingest.py）— 2026-12-26

- prompt：`notes/refactor/gpt-code-01-core-ingest-prompt.md`（core/ingest.py 全文 + 任务书）
- 回执：`notes/refactor/gpt-code-01-core-ingest.md`（8 条 ING-01..08，首次 high effort + 8000 tokens 全花在 reasoning 上输出为空 → 改 effort medium / 24000 重跑成功）
- 落地：`core/ingest.py`；锁：`tests/test_gpt_code01_core_ingest.py`（4 条）

## 逐条裁定（都收了）

| 编号 | 内容 | 旧锚点是否命中 | 裁定 | 备注 |
|---|---|---:|---|---|
| ING-01 | `_to_dt` 的 `24:00` 子串匹配误伤 `10:24:00` → 改正则 `(?<![\d:])24:00...\Z` | ✓ | 收 | 新增锁 test_ing01：`10:24:00` 不再变成次日 00:00；`24:00` 仍回次日 00:00 |
| ING-02 | `timestamp` 含 `amp` 被 load_kw_weak 选中当负荷兜底列 | ✓ | 收 | 新增锁 test_ing02 |
| ING-03 | 文本型累计示数 `groupby('__date__')[load_col].min()` 按字典序 | ✓ | 收 | 改用 load_num（已 to_numeric）；锁 test_ing03（['9','10','100','200'] → 1 / 90 / 100 kW） |
| ING-04 | 多资产累计示数：全表 shift(-1) 跨天标记只覆盖一个资产 → 改为资产组内按 `__date__` 判（3 处 A/B/C 一起） | ✓×3 | 收 | 删除全局 `__crossday__` 计算，保留 `__date__` 到组内，末尾 drop 加 `__date__` |
| ING-05 | 时间戳同列（date_col==time_col）长表被 `_mapping_is_long_shape` 判成宽表 | ✓ | 收 | 新增锁 test_ing05（str load_col→True；list→False） |
| ING-06 | `_scan_wide_chunk` 每行重建 `_valid_time_cols(row.index)` 排序 | ✓×2 | 收 | 移到循环前 `vcols = _valid_time_cols(ldf.columns)`；`_file_asset` 懒解析 |
| ING-07 | 全 NaN/Inf 宽表产生虚假有效月份 | ✓ | 收 | `to_numpy(float64, na_value=nan)` + `isfinite` |
| ING-08 | 取消扫描时返回原始示数（未转换）给下游 | ✓ | 收 | 返回空 df（drop 临时列） |

## 我的复核

- 8/8 条旧锚点在 `core/ingest.py` 中**唯一命中**（用脚本 `count==1` 才 replace）。
- `python -m pytest tests -q` → **1332 passed**（含新 4 条锁）。
- e2e_pro 9/9 · e2e_promax 8/8（跑完见 acceptance）。
- 审注：ING-04 是这 8 条里唯一动数据语义的（多资产示数）——改后「组内跨天」比旧的全表 shift 更符合日重置表的物理；单资产结果应当与旧相同（有既有 I7 用例兜）。
- 未收/未改：无（8 条全收）。GPT 未做完整跑测的声明白纸黑字写在回执开头（「未实际运行仓库测试」）。
