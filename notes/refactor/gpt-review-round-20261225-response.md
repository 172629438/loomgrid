# GPT 复审（本轮全部改动）· 回应（2026-12-25）

> 输入：`gpt-review-round-20261225.md`（把 088f8ab→a696df3 的改动摘要发 GPT-6.3 Astra 复核）
> 下面只记「已改」与「暂不改 + 原因」。

## 已按复审改的

| GPT 指出的 | 处理 |
|---|---|
| #06 Runner：`wait(2000)` 超时后仍 `deleteLater`，可能销毁运行中的 QThread | `pro/bridge/app.py`：`still_running = not old_runner.wait(2000)`；还在跑就不 deleteLater → `finished.connect(deleteLater)`；否则 deleteLater |
| K8：`value=None` 清除分支与 kVA 模式内部传 None 混淆 | `preview_model.apply_setting`：条件加 `value is not None`（None 直接走 `settings.apply(..., None)` 的清除语义） |
| #02 快速模式恢复容量丢失 kVA 口径 | `ui_logic.default_preview_settings`：cfg.capacity_basis=="transformer_kva" 时用 `resolve_capacity_kw` 折 kW 再用 |
| override 用真值判断（数组真值会抛） | `pro_max/pipeline/runner.py`：`data = self.data_overrides.get(orig_idx); if data is None: …` |
| DEFAULT_API fallback 改变缺失绑定的异常契约 | `_shared.source`：`_SOURCE_FALLBACK` 白名单（_parse_min / _normalize_time_column_name / _expand_overnight / PeriodType / BESS_SOC_MIN / BESS_SOC_MAX），其余未绑仍抛 |
| `_get_operating_days` 固定 330 是回归 | `ultra_legacy._get_operating_days`：试读 `services.config.Config().app_set("operating_days", 330)`，读不到才 330 |

## 暂不改（记下来，下一步/下一轮）

- **K8 undo/redo 原子恢复 basis/kVA/PF**：basis 是 form 级（不是 per-group），undo 仍只还原 billing 字典；要原子得把 SettingChange 扩到 basis 维度——设计变动大，记下。
- **kVA 模式 syncEditors 回填**：我们现在同步 `transformer_kva`（不是 capacity_value）；但 form 级 basis/kVA 与 per-group 的 billing 不完全一一对应——按「容量线单位是全局参数」的简化口径，记下。
- **E 快照按组实际口径**：`.测算参数.json` 的 conventions 只记 form 级，不是每组；accept 为已知局限。
- **#21 同名报告 `_N` 后缀**：已带边界检查（越界回退 `?`）；「由导出端维护 文件名→组 ID 映射」是长期正解，未做。
- **#28 dropped 只挂第一组**：GPT 担心第一组被过滤丢信息；`stages.scan_all` 是遍历全列表，「第一组」恒存在，暂不改。
- **demand 适配器虚构日期轴**：只取 `max_demand`，跨日/月语义不参与（`calc_demand` 的 monthly_max 会在非整天采样下有偏差）；记风险。
- **extensions 全局 bind**：`enable_default_extensions()` 只作显式 opt-in，不默认调。
- **UltraAPI 模块顺序/同名符号对照**：没做「同名冲突清单」；已用 `AnalysisLayerWiringTests` 断言 16 个符号能从 DEFAULT_API 取到。
- **#03 非法年份字符串 / 旧 str 键迁移**：非法串现在归 None（走 ALL 语义？）— 现有调用只传合法 year 文本。

## 测试

1264 passed（改动后的全量：pytest 1264、e2e 两套 8/8）。
