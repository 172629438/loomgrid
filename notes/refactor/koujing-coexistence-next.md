# 口径共存 · 下一步（2026-12-25）

> 依据 `gpt-koujing-next-01.md`：现在做的是「算法层口径共存」，下一步应是「产品层口径共存」——
> 让已有口径可配置、可达、可验证、可追溯，同时旧项目结果不变。
> 小老板口径：**倾向口径共存，但共存就要做出对应的优化**。

## 决定（本轮落）

| 项 | 决定 |
|---|---|
| Conventions 入口 | **接**：新增 `core.conventions.resolve_conventions(settings=None, overrides=None, *, forced=None)` + `UNSET` 哨兵（区分「没传」与「显式 None」） |
| 来源优先级 | `forced`（系统硬约束） > `overrides`（显式调用） > 项目 settings（平铺字段） > `settings["conventions"]` > 历史默认 `Conventions()` |
| K6 | **保持显式启用**：不默认 bind 全局 `EXT_CONFIG`；由任务入口显式传 config（避免启用口径顺带启用整套 extensions） |
| K8 UI | **要加**（下一轮 P1-6：form 字段 + 持久化 + 按 capacity_basis 条件显示 transformer_kva/power_factor） |
| K3 executable | 保持 `NotImplementedError`；UI 不提供选项；文档注明「预留、未实现」；不得静默回退 geometric |
| 冲突规则 | 算法只消费 resolve 出来的 Conventions 快照，不再自行读配置 |

## 已落代码

- `core/conventions.py`: `UNSET`、`resolve_conventions(...)`、`__all__` 补两符号。
- `tests/test_conventions.py::ConventionsResolveTests` 4 条（默认一致 / 嵌套+平铺 / overrides+UNSET+显式 None+非法值 / forced 最高）。

## 还没做（下一轮清单）

1. P0-1 回归基线：补「默认=旧行为 / 显式旧口径 / 新口径 / 非法组合」差异样例测试（含跨口径耦合：K2×K4×K5 跨月需量窗口、K7×K9×K10 负价充放）。
2. P0-3 打通真实调用链：把 `resolve_conventions` 的结果在任务编排层/入口处构造好并传下去（现在各入口还是各拿各的 kwargs）。
3. P1-4 报告/结果元数据落「生效口径」快照（区分请求值 / 生效值 / 未启用项，K6 未跑不显示为已生效）。
4. P1-5 K6 显式启用入口（由任务入口传 config，`_run_extensions` 不再只靠 source("EXT_CONFIG")）。
5. P1-6 K8 UI（form/settings/条件校验）。
6. 口径变化进缓存键（缓存污染）；历史项目迁移带版本。

## 2026-12-25 追加：P1-5 已落一部分（K6 显式启用入口）

- `extensions.enable_default_extensions()`：bind_source(EXT_CONFIG=DEFAULT_EXT_CONFIG)（默认不绑）。
- `EnergyStorageEngineer.diagnose(..., extensions_config=None)`：传 config 时走 `extensions(raw, report, config=...)`。
- `_shared.source()` 加 DEFAULT_API 兜底（之前运行时没人 bind_source → 一调就 RuntimeError）。
- 同时把 pro_max preview_services 接上（`pro_max/app_services.py`，`pro_max/app.py` 传 services）→
  capabilities 的 clean / demand / resample / provinces / price_periods 等从 False 变 True。
- 见 `wiring-round-2026-12-25.md`。

## 2026-12-25 追加 2：P0-1 基线 / P1-4 快照 helper

- `tests/test_conventions.py::DefaultEqualsLegacyTests` 4 条：K9 allow_export=None == 缺省；K10 price_policy="allow" == 缺省；
  K4 demand_policy=None == 缺省；K2 timestamp_position="start" == 缺省（显式旧默认不改变旧行为）。
- `core.conventions.conventions_snapshot(settings, overrides, *, forced, applied)`：
  `{version, effective, requested?, applied?}`（applied 只记调用方报告已实际执行的口径字段名）。
- 测试：`ConventionsResolveTests.test_snapshot_shape`。

### 仍未做
- P0-3 真实入口传 param（resolve 出来的 Conventions 还没被传入各入口）。
- P1-6 K8 UI（form 字段 + 持久化 + 条件显示）。
- P1-4 还没把快照写进报告/结果元数据（只落了 helper）。

## 2026-12-25 追加 3：P1-6 K8 UI 已落

- `pro_max/preview_model.py`：`initial_form` 增 `capacity_basis`（默认 active_kw）/`transformer_kva`/`power_factor`；
  `set_field` 校验（basis 枚举、kva 0..1e7、pf 0.01..1）；`apply_setting` 在 basis=transformer_kva 时把传入的
  数值当 kVA → `settings.apply('bill', ..., capacity_basis='transformer_kva', transformer_kva=value, power_factor=...)`
  → `make_billing` 折成 kW；`persisted_settings` 写这三个键。
- `pro_max/ui_logic.py::defaults()` 补三键（validated_settings 白名单才收）。
- `pro_max/qml/PreviewStrategyPanel.qml`：计费容量线组加「容量线单位」下拉（kW / kVA）；kVA 模式下显示
  transformer_kva 与 power_factor 输入，隐藏 kW 的 capacity 输入；applyValue 取对应编辑器。
- 测试 `tests/test_p1_fixes.py::K8UiModelTests` 5 条（默认 active_kw / 校验 / 1000kVA×0.9=900 / 默认行为不变 / persisted 键）。
- 仍待：把快照写进报告（P1-4 后半）；P0-3 真实入口传参。

## 2026-12-25 追加 4：P1-4 后半（.测算参数.json 落口径快照）

- `pro_max/preview_model.result()` 加 `capacity_basis / transformer_kva / power_factor` 三个字段。
- `pro_max/ui_logic.write_generation_reports` 的 `.测算参数.json`：
  - `preview_settings` 白名单加 capacity_basis / transformer_kva / power_factor；
  - 新增 `conventions: {version, effective}`（`_generation_conventions_snapshot` 从 preview_settings 筛口径字段，
    避开 cfg 里 transformer_kva=0.0 的「未设」语义与 Conventions 的 >0 校验冲突）。
- 测试：`K8UiModelTests.test_result_carries_basis_fields`、`ConventionsSnapshotMetaTests`。

## 2026-12-25 追加 5：P0-3 真实入口传参（GPT 设计 gpt-p03-design-01.md）

GPT 推荐：首批只接 K4 + K5，其余 K 延期（K8 保持 form 链；K2/K1/K7/K9/K10 等真实消费入口）。

- `pro_max/ui_logic.defaults()` 加 `conventions: {}`（validated_settings 收 dict）。
- `pro_max/bridge/app.py::_launch`：每次任务启动 `resolve_conventions(self._cfg)` → `self._conventions`（不可变快照，任务内复用）；
  另记 `_convention_explicit`（只包含显式写过的键 —— 默认 `Conventions.demand_policy="strict"` 不等价旧 None）。
- K5：`core.conventions.apply_conventions_to_mapping(mapping, conv)`（非 auto 才 `setdefault`；已有值优先）；
  三处：`_dialog_answer` mapping 回复、`answer()` KIND_MAPPING、`RunSpec.midnight_24_belongs_to` → `stages.build_mappings(midnight_24_belongs_to=)`（自动映射路径）。
- K4：`app_services._demand(array, time_labels, demand_policy=None)` → `DemandConfig(demand_policy=...)`；
  `pro_max/bridge/preview.py::maxDemand` 仅当 `_convention_explicit` 有 `demand_policy` 时才传（默认不传，旧行为）。
- 测试 `P03WiringTests` 3 条。pytest 1267 passed。

## 2026-12-26 C2 / C3 / E 收尾

- C2-3 K8 undo/redo 原子恢复（SettingChange.form_before/after）、C2-6 demand 虚拟日期轴只做 sliding、D-3 旧回调单测、D-1 e2e retryfail（顺带修 retryFailed 的 `_output_dir` AttributeError）→ `promax-c2c3-defer-2026-12-26.md`
- C1 capabilities 6 位 False 判定 → `promax-c1-capabilities-2026-12-26.md`
- GPT 裁定（做/不做逐条）：`gpt-c2c3e-triage-2026-12-26.md`
