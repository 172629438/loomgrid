# GPT 写代码 · 批 4 审查记录（pro_max 对话框模型 / 会话 / UI 逻辑）— 2026-12-26

- prompt：`notes/refactor/gpt-code-04-promax-dialogs-prompt.md`（dialog_models.py / dialog_sessions.py / ui_logic.py 全文）
- 回执：`notes/refactor/gpt-code-04-promax-dialogs.md`（APM-01..08，11 个「旧→新」代码块）
- 落地：`pro_max/dialog_models.py` / `dialog_sessions.py` / `ui_logic.py`
- 锁测：`tests/test_gpt_code04_promax_dialogs.py`（4 条：APM-02 / 03 / 07 / 08）

## 逐条

| 编号 | 文件 | 内容 | 裁定 |
|---|---|---|---|
| APM-01 | dialog_sessions.py | 历史映射完全失配却提示「推荐成功」→ 失配时记警告；宽表历史映射查找改集合索引 | 收 |
| APM-02 | ui_logic.py | 快速模式容量线：非法值 / kVA 换算失败后口径混用 → 只接受有限正数，kVA 换算失败置 0 不回落旧值 | 收（锁：test_apm02） |
| APM-03 | dialog_models.py | 非法月份（2026-00 / 2026-13）参与模拟源推荐 → 正则限 01–12 | 收（锁：test_apm03） |
| APM-04 | dialog_sessions.py | 新建目录后覆盖标记仍指旧目录、首次重复预览 → 成功换目录后 refresh_paths，构造期只置空预览 | 收 |
| APM-05 | dialog_sessions.py | 重新读取样本残留旧识别状态 → 清 warnings / confidence / pre_auto | 收 |
| APM-06 | ui_logic.py | Excel 月度汇总混入 ±Inf → 只统计有限值，np.where 保原形状不改原数组 | 收 |
| APM-07 | dialog_models.py | 光伏月份匹配重复解析、双重遍历 O(L×P) → 首次出现索引，O(L+P) | 收（锁：test_apm07） |
| APM-08 | ui_logic.py | 最近文件更新反复规范化路径 O(A×(P+A)) → 线性 O(P+A) | 收（锁：test_apm08） |

- 11/11 旧锚点在对应文件中唯一命中（count==1 才改）。
- `pytest -q` → 1336 passed（当轮）；e2e_promax 8/8。
- 审注：APM-02 与批 1 的 `has_billing` 修复（settings_model 无 summaries）同一文件 dialog_models.py，无冲突。
- 未收/未改：无（8 条全收）。
