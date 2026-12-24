# 复查记录 11–14 · 44 模块（主条目抽查）

> 方法：取每模块 `### 路径` 下首个 `- **P0/P1｜…**` 问题项里反引号标识符 → 到对应源码 grep 命中行 → 记「属实（抽查）」/「待查」。


## 11 批（5 模块）

| 模块 | 判定 | 首条 | 级别 | grep 命中 | 判定结论 |
|---|---|---|---|---|---|
| pro_max/preview_model.py | ❌ | 全局容量无法完整往返保存 | P1 | global_billing@L476; billing_dict@L815; custom_billing@L484 | 属实（抽查） |
| pro_max/ui_logic.py | ❌ | 快速模式丢失已保存的容量配置 | P1 | defaults()@L40 | 属实（抽查） |
| pro_max/dialog_models.py | ❌ | 切换年份后，界面配置可能完全无效 | P1 | — | 待查（标识符未命中） |
| pro_max/dialog_sessions.py | ❌ | 清除专属容量后，显示值、有效值和导出值不一致 | P1 | self.bill@L101; billing_dict@L86 | 属实（抽查） |
| pro_max/preview_jobs.py | ❌ | 渲染计划不是完整的数据快照 | P1 | session.data_override(index)@L60; @dataclass(frozen=True)@L27 | 属实（抽查） |

## 12a 批（9 模块）

| 模块 | 判定 | 首条 | 级别 | grep 命中 | 判定结论 |
|---|---|---|---|---|---|
| pro/bridge/app.py | ❌ | Runner 生命周期未收口，可能持续占用内存 | P1 | self@L74; self._runner@L93 | 属实（抽查） |
| pro/bridge/preview_app.py | ❌ | 配置注入不完整 | P1 | super().__init__(parent)@L18; _cfg@L25 | 属实（抽查） |
| pro/bridge/preview_services.py | ❌ | 动态模块缓存不区分源文件路径 | P1 | _loomgrid_preview_legacy_api@L34 | 属实（抽查） |
| pro/bridge/preview_services_native.py | ❌ | 月份解析会将非法负数识别为合法月份 | P1 | 1@L4; 5@L18; 1..12@L37 | 属实（抽查） |
| pro/bridge/mapping.py | ❌ | 工作表缓存没有保存 `_mode`，识别行为会串表 | P1 | _mode@L184; _save_cache()@L373; _mode == "initial"@L491 | 属实（抽查） |
| pro/bridge/file_input.py | ❌ | 扫描完成先解除 scanning，再合并结果，存在信号重入丢文件 | P1 | _set_scanning(False)@L221; scanningChanged@L49; _app.busy@L119 | 属实（抽查） |
| pro/bridge/main_window.py | ❌ | 导入配置后快速模式显示与实际运行可能相反 | P1 | _quick_mode@L108 | 属实（抽查） |

## 12b 批（6 模块）

| 模块 | 判定 | 首条 | 级别 | grep 命中 | 判定结论 |
|---|---|---|---|---|---|
| pro/bridge/preview.py | ❌ | 专业窗口与预览窗口的参数同步链路不完整 | P1 | _professional_context()@L1198; s.settings@L465; settingsChanged@L210; _facade@L311 | 属实（抽查） |
| pro/bridge/professional.py | ❌ | `drawPreview()` 抢先执行防抖计算时没有更新 `_signature` | P1 | _signature@L67; model.recalculate()@L149 | 属实（抽查） |
| pro/bridge/professional_flow.py | ❌ | `_keep` 持续累积 `QQmlComponent` | P1 | _keep@L135; QQmlComponent@L14 | 属实（抽查） |
| pro/bridge/professional_jobs.py | ❌ | `start()` 启动失败后可能永久 busy | P1 | list(worker_args)@L153; finished@L25 | 属实（抽查） |
| pro/bridge/strategy.py | ❌ | 策略组保存成功后没有结束编辑会话 | P1 | _editor@L91; _editing_province@L92; original_name@L282 | 属实（抽查） |

## 13a 批（5 模块）

| 模块 | 判定 | 首条 | 级别 | grep 命中 | 判定结论 |
|---|---|---|---|---|---|
| pro_max/bridge/app.py | ❌ | 映射结果可能绑定到错误工作表 | P0 | sheets[0]@L1260; sheet@L1257; sheets@L1257 | 属实（抽查） |
| pro_max/bridge/auxiliary.py | ❌ | 月份匹配索引转换没有异常保护 | P1 | int(index)@L458; errorOccurred@L45 | 属实（抽查） |
| pro_max/bridge/analysis_bridge.py | ❌ | 诊断及容量扫描同步阻塞 GUI | P1 | — | 待查（标识符未命中） |

## 13b 批（4 模块）

| 模块 | 判定 | 首条 | 级别 | grep 命中 | 判定结论 |
|---|---|---|---|---|---|
| pro_max/bridge/preview.py | ❌ | 专业分析没有使用完整的预览有效数据 | P0 | session.data_override(idx)@L1837 | 属实（抽查） |
| pro_max/bridge/professional.py | ❌ | 防抖期间执行其他操作会漏掉参数派生计算 | P0 | _pending_options@L165; recalculate()@L345; calculate_capacity()@L692; configured@L695 | 属实（抽查） |
| pro_max/bridge/professional_link.py | ❌ | 专业快照始终以原始 provider 数据为基础，缺少完整覆盖协议 | P0 | context.provider.get_group_dat@L137; cleaned_data@L33; PreviewProfessionalContext@L19 | 属实（抽查） |
| pro_max/bridge/run_dialogs.py | ❌ | 映射刷新失败后仍可能确认旧列名 | P1 | cols@L561 | 属实（抽查） |

## 14 批（15 模块）

| 模块 | 判定 | 首条 | 级别 | grep 命中 | 判定结论 |
|---|---|---|---|---|---|
| pro/pipeline/generation_report.py | ❌ | 不同源文件、工作表或分组生成同名文件时，索引固定保留首项 | P1 | — | 待查（无标识符） |
| pro/pipeline/headless.py | ❌ | `per_group_multiplier`、`per_group_billing`、`billing_dict`、`h | P1 | per_group_multiplier@L65; per_group_billing@L66; billing_dict@L67; highlight_flags@L73 | 属实（抽查） |
| pro/pipeline/quick_mode.py | ❌ | `build_regeneration_settings()` 未保留 `fit_types`，重新生成可能丢失已选择的 | P1 | — | 待查（标识符未命中） |
| pro/pipeline/runner.py | ❌ | 生成期间取消后，`_generate_charts()` 返回，`_run()` 未再次检查取消状态，仍生成报告、设置  | P0 | _generate_charts()@L226; _run()@L152; done@L237; finishedRun@L51 | 属实（抽查） |
| pro/pipeline/stages.py | ❌ | `_sample_df()` 读取 CSV 未传 `delimiter`，而 `get_columns_fast()`  | P1 | delimiter@L57 | 属实（抽查） |
| pro/pipeline/workers.py | ❌ | 取消时进程池 `shutdown(wait=False)` 不能停止已经运行的任务，随后 Runner 立即关闭 Man | P0 | — | 待查（标识符未命中） |
| pro_max/pipeline/headless.py | ❌ | 分组字典键未经整数归一化，JSON 载入后分组倍率、容量、高亮可能被静默忽略 | P1 | — | 待查（无标识符） |
| pro_max/pipeline/runner.py | ❌ | 确认清单已清除容量时，`_apply_export_decision()` 仅在 `billings` 为真时执行增量更 | P0 | billings@L308; per_group_billing@L65; billing_dict@L66; or@L13 | 属实（抽查） |
| pro_max/pipeline/stages.py | ❌ | 模块导入时直接修改 `services.provider` 的解析函数，同进程加载两版时，Pro、Fusion 也可能受 | P1 | — | 待查（标识符未命中） |
| pro_max/pipeline/ultra_provider.py | ❌ | 全局 monkey patch 并不具备「只影响 Pro Max」的代码级隔离保证 | P1 | — | 待查（无标识符） |
| pro_max/pipeline/ultra_scan.py | ❌ | 工作表级 `dropped` 被复制到每个分组摘要，配合当前 `stages.scan_all()` 会重复输出同一批丢 | P1 | dropped@L66 | 属实（抽查） |
| pro_max/pipeline/workers.py | ❌ | 取消时非等待式关闭进程池，Runner 随后关闭 Manager，未完成的子进程可能继续写文件或访问失效代理，与 Pro | P0 | — | 待查（无标识符） |

## 统计

❌ 模块 36：命中 27、未命中 5、无条目 4

## 未命中 / 无标识符的 9 个（待手动看）

- pro_max/dialog_models.py — 切换年份后界面配置可能无效
- pro_max/bridge/analysis_bridge.py — 诊断及容量扫描同步阻塞 GUI
- pro/pipeline/generation_report.py — 同名文件索引固定保留首项
- pro/pipeline/quick_mode.py — `build_regeneration_settings()` 未保留 `fit_types`
- pro/pipeline/workers.py — 取消时 `shutdown(wait=False)` 不停止已运行任务（P0）
- pro_max/pipeline/headless.py — 分组字典键未整数归一化
- pro_max/pipeline/stages.py — 模块导入时改 services.provider 解析函数
- pro_max/pipeline/ultra_provider.py — 全局 monkey patch 无隔离
- pro_max/pipeline/workers.py — 取消时非等待式关进程池（P0）


## GPT 自查（gpt-selfcheck-03.md）

- 36 条主条：**同意 0 / 同意（降级）0 / 反驳 0 / 撤回 36** → 全部「待补证」（不等于 36 条都没问题）。
- GPT 的说法：标识符 grep 命中只能证明相关标识符存在，证明不了「遗漏类 / 时序类 / 生命周期类」缺陷成立；
  建议把「属实（抽查）」改称「定位成功（语义待核验）」。
- 它列的 8 个原 P0（虽撤回、但优先补证）：pro_max/bridge/app.py、pro_max/bridge/preview.py、pro_max/bridge/professional.py、
  pro_max/bridge/professional_link.py、pro/pipeline/runner.py、pro/pipeline/workers.py、pro_max/pipeline/runner.py、pro_max/pipeline/workers.py。

## 我读源码坐实的一条 P0：生成中取消 → 仍 done

`pro/pipeline/runner.py::_run()`：`paths, failed = self._generate_charts()` → `generate_report(...)` → `_set_state('done')` → `finishedRun.emit(...)`，
中间**没有** `if self.cancelled(): return`；`_generate_charts()` 里 `workers.run_plot_tasks(...)` 返回后也不查取消。
Pro 的 AppBridge `_on_state` 直接 `_set_state(state)`（没有 cancelling 拦截）→ 取消后最终状态被设成 done。
`pro_max/pipeline/runner.py::_run()` 同款（pro_max AppBridge 有 cancelling 不覆盖 state，但 `_terminal` 仍会被置成 done）。

**已修**：两个 runner 在 `_generate_charts()` 返回后加

```python
if self.cancelled():
    self._log('已取消，不再生成报告')
    self._set_state('cancelled')
    return
```
