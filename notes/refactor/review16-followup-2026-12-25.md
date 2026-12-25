# gpt-review-16「我漏了什么」5 条 · 本轮落地（2026-12-25）

## 1. 历史测试可信度追溯 → fallback 严格模式

- `e2e_pro.py` 原本已有严格检查：notes 里出现「退回」「未找到」→ 该场景失败。
- `e2e_promax.py` 本轮补上同口径：notes 含 `fallback` → 失败（之前只是记录，不判失败）。
- 真点计数：`e2e_pro` 本轮在每次 QTest 点击成功后写 note（`... via QTest click`），e2e 报告里现在可统计「真点 / fallback」。

## 2. 完整 UI 闭环 + 拒绝分支

- `e2e_promax` 新增 `deny` 场景：addFiles → `clearFiles()` → `question` 信号 → **respond(False)** → 断言文件列表仍在 → 正常走完 → `done`。
  - 同一场景顺手验证「已消费的确认 token 二次 `respond(token, True)` 不生效」（`_questions.pop` 后不回放）。
- 现有真点（QTest）覆盖：e2e_pro 预览「确定」/确认「确定生成」/「返回预览窗口」/「取消」；e2e_promax「✔ 确认」「✅ 确定生成」「生成图表」「取消」。
- mapping 数据源仍是 fixture 真值（不走 UI 选列）；这是有意为之，**未**把这部分伪装成闭环。
- 未做：「关闭通知」「意外弹窗」专用场景（尚无对应路径）。

## 3. 生命周期不变量测试（两套 e2e 都加断言）

每条场景结束时断言：

| 不变量 | 断言 |
|---|---|
| 终态后 busy 释放 | `bridge.busy == False` |
| 终态后不再漂移 | 再 `processEvents` 10 轮后 `state == final_at_break` |
| done 只发一次 `finished` | `finished_count == 1`（非 done 必须 0；e2e_pro cancel/badonly 都不发） |
| 唯一终态 | e2e_pro 除 retry 外 `terminal == [终态]`；e2e_promax 正常路径允许 `done→reporting→done`（terminal=['done','done']）|
| failed→重试→done | retry：Pro `failed×1 + done×1`；Max `failed×1 + done×2` |
| 终态不重复 | e2e_pro 非 retry：`states.count(st) == 1` |

覆盖对应关系（review-16 建议 3 的 6 句）：
- 「每个任务只能产生一次最终结果」→ finished_count + 终态序列（上表）。
- 「最终结束后 busy 必须释放」→ busy 断言。
- 「失败后必须允许正常重试」→ 既有 retry 场景 + failed 终态断言。
- 「旧任务回调不能污染新任务」→ retry 状态序列 + 终态后稳定断言（无专门 mock 旧回调单测）。
- 「已消费的确认 token 不能重复生效」→ promax deny 场景二次 respond。
- 「清空后不能保留上一批任务的有效映射」→ deny 场景清空被拒（文件留）；至于清空成功后的状态由 retry 场景的 clearFiles 覆盖（重试前 clear）。

## 4. 计算正确性 golden cases

已在前轮 b3999dc 落地：`tests/test_golden_cases.py` 3 条（greedy 手算 / split 效率手算 / LP 两段电价套利 35 元），本轮无新增。

## 5. 统一验收证据包

- 新增 `tools/acceptance_bundle.py`：跑 `pytest tests -q` → `e2e_pro.py` → `e2e_promax.py`（`--with-walkthrough` 可加 `user_walkthrough.py`），收集：
  commit / 工作区状态 / Python+Qt+PySide6+OS / 每条命令退出码+耗时+日志尾 /
  e2e 报告里的真点-fallback-跳过-失败统计 / 口径接线矩阵（koujing-landing ✅ 行）/ 问题裁决表索引。
- 产出：`notes/refactor/acceptance-bundle-YYYY-MM-DD.md` + `build_release/acceptance-latest.json`。
- 2026-12-25 首次跑：pytest **1232 passed**、e2e_pro **8/8**、e2e_promax **8/8**（含 deny），三条命令退出码全 0。
