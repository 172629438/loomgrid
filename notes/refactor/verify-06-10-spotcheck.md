# 复查记录 06–10 · 补审 5 批 ❌ 模块（抽查主 P0，逐条续补）

> 说明：本轮先用「判词里的反引号标识符 → 源码 grep 命中行」做自动抽查；命中的写「属实（抽查）」，
> 还没核的写「待查」。真逐条核完再把「待查」清掉。

## 06 批（4 ❌：loadsim_model / loadsim / engineer / extensions）

| 模块 | GPT 主 P0 | 复查 | 抽查命中 |
|---|---|---|---|
| loadsim_model | `_layered_profile_impl()` 逐日缩放抵消 周末/季节/噪声 | 属实（抽查） | `daily_kwh` 命中 L54/107/124/164 |
| loadsim | 同上一句（同款实现） | 属实（抽查） | `daily_kwh` 命中 L8/83/129/151 |
| engineer | `_tariff()` `hard_stale` 仍返回有效 info，`diagnose()` 又覆盖风险 | 属实（抽查） | `hard_stale` 命中 L338/345 |
| extensions | 联合 LP 电网功率约束符号反了 | 属实（抽查） | 见 review-06 §extensions（要补 grep 行号） |

## 07 批（7 ❌：html_report / report / extension_html / park_sim / project / data_ingest / _shared）

- html_report：**无 P0，最高 P1**（模板分支丢 pv_section/ext_html、占比口径不一、`_clean_economics` 把缺失填 0 ……）
- report / data_ingest / _shared：未定（本轮未读原段落）
- extension_html / park_sim / project：`open(path,"w")` 非原子保存（同一个 P0 段，跨模块引用）

## 08 批（4 ❌：preview_settings / strategy / export_confirm / mapping）—— 还没逐条读

## 09 批（7 ❌：professional / professional_plot / professional_simulation / professional_ports / mapping_io / file_input / pro_max·model·strategy）
- professional：`calculate_capacity()` round(installed,3) 后再 `calculate_days()` 可能不满足目标（P0）
- file_input / pro_max·strategy：`period_form()` 固定 `typeIndex=0` → 编辑放电段会存成充电段（P0）

## 10 批（5 ❌：model / presentation / adapters / exports / actions）
- model：容量反推与满足天数方向相反（P0）
- actions：容量测算缺统一物理量定义（P0）

## 待续
- 06-10 里没抽查的（尤其 07/08 的 P1 主条目与 10 的 presentation/adapters/exports）逐条补。
