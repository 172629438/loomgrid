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
