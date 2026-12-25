# LoomGrid Pro Max 收尾 · C2 / C3 / E 的「做或不做的裁定」（2026-12-26）

你是评审。下面每条都是**已知现状**（已读码核实），给最终裁定：**[做]** 或 **[不做·写理由]**。
做的话给「最小改法」（一句话：改哪个文件/函数/做法）；不做的话给一句可写进台账的理由。
请尽量克制：不要开新面，本轮是收尾。

## C2

C2-1 **AnalysisBridge 未实例化**：`pro_max/bridge/analysis_bridge.py` 存在（`AnalysisBridge(QObject)`：`diagnose(request)`/`sweepCapacity(request)`/`generateReport(ctx, fmt)`/`clear()`；`_execute` 同步调 `EnergyStorageEngineer.diagnose(**params, api=self._api)`）。全仓 grep `AnalysisBridge` 只有它自己（无实例化、无 QML 入口）。要不要给它接一个入口？若要，挂哪（AppBridge 的属性？专业窗口里加「诊断」按钮？）。

C2-2 **K6 配置/UI 开关**：`pro_max/analysis/extensions.py` 有 `DEFAULT_EXT_CONFIG` 与 `enable_default_extensions()`（把 EXT_CONFIG bind 到 `_shared._BINDINGS`）；`EnergyStorageEngineer.diagnose(..., extensions_config=None)` 传 config 才跑 extensions。目前**没有人调用 `enable_default_extensions()`**，也没有 UI 开关。要不要加开关？还是保持「显式传入才跑」，只在文档写明？

C2-3 **K8 undo/redo 原子恢复 basis/kVA/PF**：现况 undo 只还原 billing 字典（`settings.apply('bill', ...)` 的 undo 栈）；form 字段 `capacity_basis / transformer_kva / power_factor` 在 `preview_model.initial_form`，`apply_setting` 在 basis=transformer_kva 时把传入的 value 当 kVA 折 kW；**undo 不还原这三个 form 字段**。

C2-4 **`.测算参数.json` 口径快照只 form 级**：`ui_logic.write_generation_reports` 写 `conventions: {version, effective}` 从 preview_settings 里的 form 级字段筛（`_generation_conventions_snapshot`）。**不是按组实际口径**（多组容量不同时只看 form 级）。

C2-5 **#21 同名报告**：`pro/pipeline/generation_report.py:57-62` 同名只索引首项；导出文件名 `_N` 后缀靠回查。当前有边界检查（越界回退 `?`）。

C2-6 **demand 适配器虚构日期轴**：`pro_max/app_services._demand(array, time_labels, demand_policy=None)` 用 `pd.date_range("2000-01-01", periods=n_days*n_points, freq=step)` 造等间隔 DatetimeIndex 再 `calc_demand(series, DemandConfig(demand_policy=...))`，只返回 `max_demand`。风险：跨日/月语义被虚构时间轴改写。

C2-7 **`UltraAPI._EXTRA_MODULES` 同名符号冲突清单**：`pro_max/analysis/_source.py` 的 UltraAPI._EXTRA_MODULES = [pro_max.analysis.{ultra_legacy,data_quality,tariff,tariff_data,extensions}]；没有「同名符号冲突/签名对照」清单。

## C3

C3-1 **K1/K2/K7/K9/K10 的真实消费入口**：`core.conventions.resolve_conventions` 已有；K4（demand_policy）与 K5（midnight_24_belongs_to）已在 `pro_max/bridge/app.py::_launch` resolve 后传入（K5 via `apply_conventions_to_mapping`；K4 via preview.maxDemand `_convention_explicit`）；K8 走 form 链。**K1 / K2 / K7 / K9 / K10 还各自 kwargs，未走 resolve**。要不要本轮给它们接真实入口（哪几个）？还是写「没有真实消费入口，维持现状」？

C3-2 **K3 executable**：仍 `NotImplementedError`（K3 冻结：UI 不提供选项、文档注「预留」）。
C3-3 **口径 T1–T10 全量差异基线**：没有集中基线（已有 DefaultEqualsLegacyTests 4 条）。
C3-4 **口径变化进缓存键**：没有。
C3-5 **历史项目迁移带版本**：没有。

## E · GPT 复审里 deferred 的条目（原文，来自 gpt-review-round-20261225-response.md 的「暂不改」）

E1 K8 undo/redo 原子恢复 basis/kVA/PF（=C2-3）
E2 kVA 模式 syncEditors 回填：现在同步 `transformer_kva`（不是 capacity_value）；form 级 basis/kVA 与 per-group billing 不完全一一对应——按「容量线单位是全局参数」简化口径。
E3 快照按组实际口径（=C2-4）
E4 #21 同名报告 `_N` 后缀（=C2-5）
E5 #28 dropped 只挂第一组：GPT 担心第一组被过滤丢信息；我们判断 `stages.scan_all` 遍历全列表「第一组恒存在」。
E6 demand 适配器虚构日期轴（=C2-6）
E7 extensions 全局 bind：`enable_default_extensions()` 只作显式 opt-in，不默认调。
E8 UltraAPI 模块顺序/同名符号对照（=C2-7）
E9 #03 非法年份字符串 / 旧 str 键迁移：非法串现在归 None（走 ALL 语义？）——现有调用只传合法 year 文本。

## 额外：同轮可做的测试补强（D）请顺带给优先级判断

D-1 e2e「真注入失败 → 重试失败项」场景（要造可控失败样本）。
D-2 「关闭通知」「意外弹窗」e2e 场景。
D-3 「旧任务回调不污染新任务」专门单测。

回复格式：每条一段（≤40 字），`【做】/【不做】 + 理由/改法`。最后加一行「必须做（Top 3）」。
