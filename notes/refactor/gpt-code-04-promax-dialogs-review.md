# GPT 写代码 · 批 4 审查记录（pro_max 对话框模型 / 会话 / UI 逻辑）— 2026-12-26

- prompt：`notes/refactor/gpt-code-04-promax-dialogs-prompt.md`（dialog_models.py / dialog_sessions.py / ui_logic.py 全文）
- 回执：`notes/refactor/gpt-code-04-promax-dialogs.md`（APM-01..08，11 个「旧→新」代码块）
- 落地：`pro_max/dialog_models.py` / `dialog_sessions.py` / `ui_logic.py`

## 裁定

- 11/11 旧锚点在对应文件中唯一命中（count==1 才改）。
- `pytest -q` → 1336 passed；e2e_promax 8/8。
- 全收（8 条：导出/配置不对齐、对话框建议重复算、容量线兜底、月份匹配、导出 row 构造、make_folder 等）。
- 审注：与批 1 的 `has_billing` 修复（settings_model 无 summaries）同一文件 dialog_models.py，无冲突。
