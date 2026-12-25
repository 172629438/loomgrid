# verify-11-14 原 P0 剩余两条 · 修复（2026-12-26）

## #2/#4 专业分析没拿到「预览有效数据」（resampled / cleaned 键不对）

- 发现：`preview._professional_context` 传的 `cleaned_data=s.cleaned` 是 **int 索引**键；
  而 `ProfessionalModel.set_cleaned_data` 查的是 `SourceGroup.key = "asset|month"` / `item.month`
  → 永远 miss；resampled 根本没传。
- 修：`PreviewSession.override_by_key()`（新）→ `{f"{asset_value}|{month_str}": data}`，
  口径同 `data_override`（clean_enabled 时 cleaned 优先，否则 resampled）；
  `preview._professional_context` 改传 `s.override_by_key()`。
- 测试：`tests/test_p1_fixes.py::ProfessionalOverrideKeyTests`。

## #3 防抖 100ms 竞态：pending 被别的 _submit_model 吃掉时漏派生

- 把 `_flush_parameters` 里的派生逻辑抽成 `ProfessionalBridge._apply_derived_options(candidate, changes)`；
  `_submit_model` 的 `pending` 路径现在会调它（以前只在 _flush_parameters 的 mutate 里做）；
  `_flush_parameters` 变成只触发一次 `_submit_model`（派生由 pending 路径统一做）。
- 无专门单测（ProfessionalBridge 需 QObject/worker）；逻辑上覆盖 `capacity_mode/estimate/charge_option/
  discharge_option/config_capacity/target_days` 的派生。

测试：pytest 1269 passed。
