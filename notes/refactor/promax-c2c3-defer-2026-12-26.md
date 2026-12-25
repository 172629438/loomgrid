# Pro Max 收尾 · C2 / C3 / E 台账（2026-12-26）

> 裁定：GPT-6.3 Astra 逐条判「做/不做」（`gpt-c2c3e-triage-2026-12-26.md` / prompt 同名）。
> Top 3 = C2-3（撤销一致性）、C2-6（计算语义）、D-3（任务隔离）—— 已全部落地。

## 做（有代码 + 测试）

| 项 | 做法 | 证据 |
|---|---|---|
| C2-3 / E1 K8 undo/redo 原子 | `SettingChange` 增 `form_before/form_after`；`apply_setting` 在 kVA 路径把 `capacity_basis/transformer_kva/power_factor` 落回 form 并记入 change；`history(undo/redo)` 先 `peek` 栈顶 change，`settings.undo/redo` 后 `form.update(change.form_before / form_after)` | `tests/test_p1_fixes.py::K8UiModelTests::test_undo_redo_restores_basis_kva_pf_atomically` |
| C2-6 / E6 demand 虚拟日期轴 | `app_services._demand`：`DemandConfig(window_type="sliding", demand_policy=...)` 显式固定——虚拟日期轴不接受按日历切窗（fixed）；只取 `max_demand`（不消费 monthly/daily）；docstring 写明 | `tests/test_app_services.py::test_demand_adapter` 仍过 |
| D-3 旧任务回调不污染新任务 | 新增 `tests/test_old_runner_callbacks.py`：假 Runner → 第二轮 `_start` 后旧 Runner `signalsBlocked()==True`，旧 `stateChanged/finishedRun/failedRun` 不改 `AppBridge.state`；新 Runner 信号照常。注意：**不建 QCoreApplication**（会让后续 `test_preview_qml` 的 `QApplication.instance()` 拿到 QCore 而不是 QApplication，pytest 直接崩） | 该测试 1 passed；pytest 全绿 |
| D-1 e2e 「真注入失败 → 重试失败项」 | `tools/e2e_pro.py` 新场景 `retryfail`：monkeypatch `pro.pipeline.workers.run_plot_tasks` 第一次返回 `([], ['图表失败: 注入失败'], [(0,'图表失败: 注入失败')], {})`（4 元组，C2-5 起），之后放行原函数；loop 里 `done && canRetryFailed` → `bridge.retryFailed()`。断言：`states` = … generating → done → starting → generating → done；第 2 次 `run_plot_tasks` 的 `indices == [0]`（只重试失败项）；PNG>=1 | `python tools/e2e_pro.py retryfail` → PASS 4.3s |
| **D-1 顺带抓出真 bug** | `AppBridge.retryFailed()` 读 `self._output_dir` —— 该属性从没被赋值 → 一调就 `AttributeError: 'PreviewAppBridge' object has no attribute '_output_dir'`。修：`__init__` 初始化 `self._output_dir = ""`，`_start` 里 `self._output_dir = output_dir`（已算默认目录后） | 同上 PASS |
| C2-5 / E4 #21 同名报告权威映射（2026-12-26 补做） | 导出端按组回传 `(summary, 实际落盘路径)`：`pro/pipeline/workers.py::run_plot_tasks(indices=)` 与 `pro_max/pipeline/workers.py::run_plot_tasks(indices=)` 新增 `path_by_index={orig_idx: path}`（4 元组）；`pro`/`pro_max` Runner 的 `paths_by_index` → `services.export.generate_report(..., produced=)`；`services/export.py::_produced_path_map` 先查 produced、未命中才回退 `_N` 后缀；`pro/pipeline/generation_report.py::render_generation_report(produced=)` + `_produced_rows` 同；`pro`/`pro_max` headless、`api/routes_export.py` 都传 produced | `tests/test_p1_fixes.py::ReportProducedMapTests`（4 条：两组同名且组序反了（produced 与 `_N` 相反）→ 报告行对应各自组；generation_report 同；无 produced 回退旧后缀；malformed 条目忽略） |

## 不做（GPT 裁定 / 原因）

| 项 | 结论 + 原因 |
|---|---|
| C2-1 AnalysisBridge 不实例化 | GPT：无既定消费入口，接入将新增产品面。`pro_max/bridge/analysis_bridge.py` 保留（有 diagnose/sweepCapacity/generateReport 的薄桥，日后有入口再用）。 |
| C2-2 K6 UI 开关 | 维持「显式传 `extensions_config` 才跑」（`enable_default_extensions()` 仅 opt-in）；文档注。 |
| C2-4 / E3 快照按组 | GPT：快照定位为 form 级全局配置记录（`.测算参数.json` 的 conventions = form 级）；不承诺逐组复现。 |
| C2-7 / E8 `_EXTRA_MODULES` 同名冲突清单 | GPT：暂无已知冲突，静态清单易漂移；出现实际冲突再定向治理。已有 `AnalysisLayerWiringTests` 断言 16 个符号可解析。 |
| C3-1 K1/K2/K7/K9/K10 真实入口 | GPT：不做——五项维持 kwargs，不为统一入口新增接线（已接的 K4/K5/K8 不变）。 |
| C3-2 K3 executable | 冻结：保留 `NotImplementedError`，UI 不提供选项。 |
| C3-3 T1–T10 全量差异基线 | GPT：保留现有 `DefaultEqualsLegacyTests`（4 条）；全量基线另立专项。 |
| C3-4 口径进缓存键 | GPT：未确认存在跨口径复用的结果缓存，不泛改键。 |
| C3-5 历史项目迁移带版本 | GPT：暂无明确迁移需求。 |
| E2 kVA 模式 syncEditors 回填 | 维持：全局容量单位语义，现有回填（`transformer_kva`）符合约定。 |
| E5 #28 dropped 只挂第一组 | 维持：`stages.scan_all` 遍历全列表，首组恒存在。 |
| E7 extensions 全局 bind | 维持显式 opt-in（`enable_default_extensions()` 不默认调）。 |
| E9 #03 非法年份字符串 / 旧 str 键 | 维持：现有调用只传合法 year 文本。 |
| D-2 关闭通知 / 意外弹窗 e2e | GPT：弹窗类 e2e 易引入环境依赖与波动（P2）；不做。 |

## C3 现状（未改的保持原样，供下一位接手）

- `core.conventions.resolve_conventions` + `UNSET` + `conventions_snapshot` 已在（`tests/test_conventions.py`）。
- 真实入口：K5（mapping `midnight_24_belongs_to`，`apply_conventions_to_mapping` 3 处）、K4（`preview.maxDemand` 的 `_convention_explicit`）、K8（form 链 `capacity_basis/transformer_kva/power_factor`）。
- 其余 K1/K2/K7/K9/K10 各自 kwargs（本轮不动）。
