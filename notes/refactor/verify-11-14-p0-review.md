# 11–14 原 P0 · 逐条读码结论（2026-12-25）

gpt-selfcheck-03 把 36 条主条全撤了（「待补证」），并列出 8 个原 P0 优先补证。逐条读码结果：

| # | 模块 | 原 P0 主条 | 读码结论 |
|---|---|---|---|
| 1 | `pro_max/bridge/app.py` | 映射结果可能绑定错误工作表（`sheets[0]`） | **待补证（口径）**：`_decode_run_dialog` 在 payload 无 `sheet` 时取 `sheets[0]`；Pro Max 的 MappingDialog 没有切表入口，只有「应用到所有工作表」开关 → 多表文件不勾 allSheets 时只映射首表。是设计边界还是 bug 取决于产品口径。 |
| 2 | `pro_max/bridge/preview.py` | 专业分析没有使用完整预览有效数据（`data_override`） | **部分成立**：`_professional_context()` 传了 `cleaned_data=s.cleaned`，ProfessionalModel.set_cleaned_data 确实会用；但 `data_override` 的另一半「精度转换」(`s.resampled`) 没传 → 专业分析看不到重采样结果。待口径确认后修。 |
| 3 | `pro_max/bridge/professional.py` | 防抖期间执行其他操作会漏掉参数派生计算 | **待补证**：有 `_pending_options` / `_flush_parameters` / `set_option` 的防抖链，未读透其与 calculate_capacity 的时序。 |
| 4 | `pro_max/bridge/professional_link.py` | 专业快照以原始 provider 数据为基础，缺覆盖协议 | **部分成立**（同 #2）：raw provider + cleaned_data；resampled 没进。 |
| 5 | `pro/pipeline/runner.py` | 生成中取消后仍 set done | **属实，已修**（a08f39c）：`_generate_charts()` 返回后加 `if self.cancelled(): → cancelled` |
| 6 | `pro/pipeline/workers.py` | 取消时 `shutdown(wait=False)` 后 Runner 立即 manager.shutdown | **属实（风险），已修**：`ManagedProcessPool.__exit__` 取消分支也 `shutdown(wait=True, cancel_futures=True)`（worker 在 cancel_event 检查点很快退出），不等的话 worker 还会去摸已关的 Manager 代理 |
| 7 | `pro_max/pipeline/runner.py` | 同 5 | **属实，已修**（a08f39c） |
| 8 | `pro_max/pipeline/workers.py` | 同 6 | **已修**（同上） |

## 统计

- 属实并已修：4 条（#5 #6 #7 #8）
- 部分成立、待口径：2 条（#2 #4）
- 待补证：2 条（#1 #3）

其余 28 条 P1 主条：gpt-selfcheck-03 全部撤回待补证，本轮未逐条读码。

## 2026-12-25 · 4 条「待补证」收尾（读码结论）

| # | 原 P0 主条 | 收尾结论 | 证据 |
|---|---|---|---|
| 1 | `pro_max/bridge/app.py` 映射绑定错工作表 | **行为属实 · 属产品口径**（不是代码 bug）：`_dialog_answer` 回复的 `"sheet"` 恒为 `sheets[0]`（app.py:1305），runner 只在 `apply_all_sheets` 为真时铺全表、否则 `ans.get('sheet')` 必是首表（runner.py:133-136）。Pro Max MappingDialog 只有「多工作表 → 应用到所有工作表」一个复选（MappingDialog.qml:587-591），没有选表入口。不勾 → 只映射首表。 | app.py:1254-1269, 1294-1309；runner.py:129-139；MappingDialog.qml:587-591 |
| 2 | `pro_max/bridge/preview.py` 专业分析未用完整有效数据 | **属实（缺口）**：`_professional_context()` 只传 `cleaned_data`（preview.py:554）；`ProfessionalLink._snapshot` 只消费 `context.cleaned_data`（professional_link.py:243）。`PreviewSession.data_override` 的 `resampled` 分支（preview_model.py:1175-1179）在专业分析侧没有对应传递通道。触发：只做「精度转换」(applyPrecision → set_resampled) 不做清洗 → 专业分析仍用 provider 原始数据。 | preview.py:535-556；professional_link.py:137-154, 243-245；preview_model.py:1175-1179 |
| 3 | `pro_max/bridge/professional.py` 防抖期间漏派生计算 | **属实（竞态成立）**：`_submit_model` 默认 `accept_pending=True` 会把 `_pending_options` 应用到 candidate 后清空（professional.py:332-348, 371-373），但 `_requires_recalc`（378-388）不含 `capacity_mode/estimate/charge_option/discharge_option/config_capacity/target_days`；这些键触发的 `calculate_capacity()` / `configured` / `satisfied_days` 归零只在 `_flush_parameters`（685-706）做。setParameter 后 100ms（professional.py:208） 内点「重算/经济」等 _submit_model 操作 → pending 被吞、派生步骤没跑。 | professional.py:314-375, 378-388, 676-712 |
| 4 | `pro_max/bridge/professional_link.py` 快照缺覆盖协议 | **同 #2**（同一根因）：快照 = provider.get_group_data + cleaned_data，无 resampled。 | professional_link.py:126-248 |

> 2/4 是同一件事（resampled 层）；3 是竞态型，可复现窗口 100ms（professional.py:208）（`_param_timer` 间隔）。4 条都只给结论，未改码（1 是产品口径、2/4 涉新数据通道、3 属交互时序）。
