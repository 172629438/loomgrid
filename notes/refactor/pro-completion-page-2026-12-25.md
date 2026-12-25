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

## 还没做：重试失败项（GPT 的方向）

GPT 建议：Runner 在 mapping 确认后保存可重放任务快照（源文件 / 原分组标识 / 已确认 mapping / 生成参数），
失败时收集对应快照；`_on_finished` 缓存 `retry_tasks`，暴露 `canRetry` / `retryFailed()`；
`RunSpec` 加可选 `retry_tasks` → 新 Runner 直接进生成循环跳过 `_ask_mappings`；完成窗加重试按钮（绑本轮任务标识，防旧通知误重试）。

障碍：`pro/pipeline/workers.py::run_plot_tasks` 的 failed 是字符串（不带 orig index），
`_generate_charts` 的 `failed_tasks` 无边索引关联 → 要先给 worker 返回带 index 的失败信息（review-14 也提过 P2）。
→ 这一项另开一轮做（需要动 workers 的失败返回格式 + Runner 快照）。
