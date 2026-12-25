# Pro 完成页 / 失败明细 / 重试（GPT 设计 gpt-pro-completion-design-01.md）

## 已落（完成页 + 失败明细）

原来三层都是断的：`MainWindowTools.notify_generation_finished` **没人调用**、`Main.qml` 没实例化
`MainNoticeQueue.qml`、`generationDialogRequested` 没 QML 连接。

- `pro/qml/Main.qml`：
  - 实例化 `MainNoticeQueue { id: notices; tools: tools }`；
  - 新增统一通知 `Dialog`（`noticeDialog`）：显示 `notices.current.message`（可滚动/可复制），
    按 `kind` 显按钮：generation → 打开输出目录 / 复制路径 / 打开报告（有 report 时）/ 返回预览（canReturn 时）/ 关闭；
    question → 确认/取消；普通 → 关闭。按钮统一 `notices.resolve(action)`（字面量沿用 MainNoticeQueue 的 resolve）。
  - 用 `Connections { target: notices }` 接 logRequested / statusRequested / displayRequested / currentChanged(close) / closeRequested；
    删掉原来的 `Connections{target:tools; onLogRequested}`，避免日志被 append 两次。
- `pro/bridge/main_window.py::notify_generation_finished`：失败明细并进完成窗 message
  （`message = completion_text(...)` + `\n\n失败 N 项\n{failure_text(failed)}`），取消原来单独的 warningRequested 弹窗。
- 接线：`pro/app.py` 与 `tools/e2e_pro.py::EngineBundle` 都加 `bridge.finished → tools.notify_generation_finished(...)`。
- e2e_pro 新增断言：done 场景完成窗恰好 1 次（且文案含「图表已成功生成至」）；cancel / badonly 不弹。
- e2e_pro 8/8 PASS；pytest 1267 passed。

## 重试失败项（同日接着做）

- `pro/pipeline/workers.py::run_plot_tasks(..., indices=None)`：传 indices 时额外返回
  `failed_indexed=[(orig_idx, msg)]`；不传时返回形状不变（其他调用方不受影响）。
- `pro/pipeline/runner.py::_generate_charts`：带 indices 调 worker → `self.failed_indices` /
  `self.retry_context`；`_run` 顶部若 `spec.retry_context` → `_run_retry(ctx)` 直接进 generating
  （跳过 map/scan/preload/preview/confirm，不弹映射窗）；尾部抽出 `_after_generate` 共用。
- `pro/contracts.RunSpec.retry_context`（默认 None）。
- `pro/bridge/app.py`：`_retry_context`；`_on_finished` 存 `runner.retry_context` + `stateChanged`；
  `canRetryFailed` Property；`retryFailed()` Slot → `_start(self._output_dir, retry_context=ctx)`。
- `pro/qml/Main.qml` 完成窗：`app.canRetryFailed` 时显示「重试失败项」→ `notices.resolve("close"); app.retryFailed()`。
- 测试：`RetryFailedTests`（run_plot_tasks indices 长度不匹配抛 ValueError）；e2e_pro 断言正常场景 canRetryFailed False。
- 未做：e2e 层面「真注入失败 → 重试」的端到端场景（没有可控的失败样本）。
