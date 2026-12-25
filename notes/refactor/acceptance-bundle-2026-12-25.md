# 验收证据包 · 2026-12-25

> 由 `tools/acceptance_bundle.py` 生成；原始 JSON：`build_release/acceptance-latest.json`

## 代码状态
- commit: `d010559b20395e2ceca931c18c100a18f3cfa7fb`
- 工作区未提交改动: M core/conventions.py /  M pro_max/app_services.py /  M pro_max/bridge/app.py /  M pro_max/bridge/preview.py /  M pro_max/contracts.py /  M pro_max/pipeline/runner.py /  M pro_max/pipeline/stages.py /  M pro_max/ui_logic.py /  M tests/test_conventions.py

```
d010559 fix(review): 按 GPT 复审改 6 处——Runner wait 超时不再 deleteLater、K8 value=None 走清除分支、快速模式 kVA 折算、override 用 is None、source fallback 白名单、_get_operating_days 读 Config
 .../refactor/gpt-review-round-20261225-response.md | 31 +++++++++++++
 notes/refactor/gpt-review-round-20261225.md        | 54 ++++++++++++++++++++++
 pro/bridge/app.py                                  | 17 +++++--
 pro_max/analysis/_shared.py                        | 15 +++++-
 pro_max/analysis/ultra_legacy.py                   | 13 +++++-
 pro_max/pipeline/runner.py                         |  4 +-
 pro_max/preview_model.py                           |  4 +-
 pro_max/ui_logic.py                                | 14 ++++++
 8 files changed, 142 insertions(+), 10 deletions(-)
```

## 环境
- python: 3.12.9
- platform: Windows-10-10.0.19045-SP0
- machine: AMD64
- pyside6: 6.11.0
- qt: 6.11.0

## 测试命令与退出码

| 命令 | 退出码 | 耗时(s) | 日志尾 |
|---|---:|---:|---|
| `C:\Users\LENOVO\AppData\Local\Programs\Python\Python312\python.exe -m pytest tests -q` | 0 | 9.4 | -- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html / 1264 passed, 4 warnings, 199 subtests passed in 8.01s |
| `C:\Users\LENOVO\AppData\Local\Programs\Python\Python312\python.exe tools\e2e_pro.py` | 0 | 46.7 | E2E PRO: 8/8 PASS / report: C:\Users\LENOVO\.hanako\repos\loomgrid-audit\build_release\e2e_pro_report.json |
| `C:\Users\LENOVO\AppData\Local\Programs\Python\Python312\python.exe tools\e2e_promax.py` | 0 | 43.7 | E2E PRO MAX: 8/8 PASS / report: C:\Users\LENOVO\.hanako\repos\loomgrid-audit\build_release\e2e_promax_report.json |

## 真实点击 / fallback / 跳过统计（e2e 报告）

| 套件 | 场景 | 通过 | 真点(QTest) | fallback | 跳过/确认 | 失败场景 |
|---|---:|---:|---:|---:|---:|---:|
| e2e_pro | 8 | 8 | 14 | 0 | 0 | 0 |
| e2e_promax | 8 | 8 | 20 | 0 | 3 | 0 |

## 口径接线矩阵（自 koujing-landing.md）

| K1 `revenue_basis` | ✅ 已接 | `algorithms/dispatch.py::optimal_dispatch_lp`（旧有）；测试对过默认值一致 |
| K7 `eta_charge/eta_discharge` | ✅ 已接 | `algorithms/dispatch.py::greedy_dispatch_annual` 新增可选参数：两者都给 = split；都省略 = 旧口径（`eta_roundtrip` 开方）；只给一个 → ValueError |
| K2 | ✅ 已接 | `services.timeline.unify_time_resolution(..., timestamp_position='end', step_minutes=)`：终点标记先回移一个周期再对齐；默认 start 旧行为 |
| K3 | ✅ helper | `core.spaces.resolve_space_mode(...)`：geometric 走原算法，executable 未实装明确报 NotImplementedError（不冒充）|
| K4 | ✅ 已接 | `pro_max/analysis/demand.py`：`DemandConfig.demand_policy`（None=旧行为 / strict 拒粗采样）+ `calc_sliding_window(demand_policy=)`；`window_minutes` 默认 15 与口径一致 |
| K5 `midnight_24_belongs_to` | ✅ 已接 | `core.timegrid.resolve_24h_ym` → 两份 `_parse_long_to_standard` 的 `__ym__`；调用点读 `mapping.get('midnight_24_belongs_to','auto')`（默认 auto = 旧行为）|
| K6 `cycle_metric` / `efc_capacity_basis` | ✅ 已接 | `pro_max.analysis.extensions._run_extensions` 的 `rainflow["k6"]`（compute_cycles，SOC 增量估充/放电量）；`DEFAULT_EXT_CONFIG` + `source(default=)`；默认不绑 EXT_CONFIG → extensions 仍空 |
| K8 `capacity_basis` | ✅ 已接 | `pro_max.preview_model.make_billing(..., capacity_basis, transformer_kva, power_factor)` → `resolve_capacity_kw`；`GroupSettings.apply("bill", ...)` 透传；默认 active_kw 旧行为；UI 未开放；**UI/form 已开**：PreviewStrategyPanel 下拉（kW/kVA）+ transformer_kva/power_factor 条件字段 |
| K9 | ✅ 已接 | `algorithms.dispatch.optimal_dispatch_lp(allow_export=None\|False, export_limit_kw=)`：False→grid_out 上行界 0；未传=None 保旧行为 |
| K10 `negative_price_policy` | ✅ 已接 | `pro_max.analysis.settlement.settle_dispatch(..., price_policy="allow"|"clamp_zero")` → `apply_price_policy(buy_price)`；默认 allow 旧行为 |

## 问题裁决表索引
- 05–10 批：`notes/refactor/verify-01..04*.md`、`verify-05-pmax-analysis-a.md`、`verify-06-10-spotcheck.md`、`gpt-selfcheck-02.md`
- 11–14 批 P0：`verify-11-14-p0-review.md`（+ 2026-12-25 四条待补证收尾）
- 11–14 批 P1 主条 28：`verify-11-14-p1.md`（属实 15 / 部分 12 / 不属实 1）
- 走查 60：`verify-walkthrough-2026-12-25.md`、`verify-walkthrough-logic-2026-12-25.md`
- review-16 自查：`gpt-review-16-selfcheck-of-my-findings.md`

## 未解决异常 / 崩溃
- 本次运行所有命令退出码见上表；若 stderr 有尾行会记录在 JSON 的 `runs[].stderr_tail`。
- 已知历史：`ui_dialog_audit` 离屏 teardown 已在 0e522ba 修复；`--with-walkthrough` 未跑时不做判断。
