# 模块进化总表（2026-12-26 夜 · GPT 写代码 ×6 批 + UI 高级感）

| 模块 | 本轮做了什么 | 证据 | 结论 |
|---|---|---|---|
| **core** | GPT 写代码批 1：`core/ingest.py` ING-01..08 八条修复（24:00 子串、timestamp×amp、数值 min、多资产跨天、long_shape、时刻列移循环外、NaN 月份、cancel 空 df） | `gpt-code-01-core-ingest*.md`；`tests/test_gpt_code01_core_ingest.py` 4 条锁 | ✅ 已进化 |
| **algorithms** | GPT 写代码批 2：dispatch / milp / finance / battery，ALG-01..08（15 个替换块；购售互斥、IRR 有效域、rainflow 下溢、MILP 预提列…） | `gpt-code-02-algorithms*.md`；`tests/test_gpt_code02_algorithms.py` 5 条锁 | ✅ 已进化 |
| **pro** | GPT 写代码批 3：pipeline/runner、stages、model/mapping，ALP-01..08（17 块：failed 自乘翻倍、取消交接窗、O(n²) 推荐、空格列名…）；UI：Main/LgBtn/LgBtn size/LgBtn 禁用态/日志折叠 | `gpt-code-03-pro-pipeline*.md`；`tests/test_gpt_code03_pro_pipeline.py` 4 条锁 | ✅ 已进化 |
| **pro_max** | UI：PreviewDialog palette（控件不再浅色）、页签选中态、179 块控件高度 40→34/32、13 窗 minimumHeight→560；GPT 写代码批 4：dialog_models/dialog_sessions/ui_logic APM-01..08 | `gpt-code-04-promax-dialogs*.md`；`tests/test_gpt_code04_promax_dialogs.py` 4 条锁；`ui-review` §10 | ✅ 已进化 |
| **plotting** | GPT 写代码批 5：curves / fonts / naming，PLT-01..08（偶数窗口移动平均长度错、n=5..7 w=1 静默不出、Windows 保留名、全 NaN 告警、`__all__` 嵌套元组、共享降采样索引…） | `gpt-code-05-plotting*.md`；`tests/test_gpt_code05_plotting.py` 6 条锁 | ✅ 已进化 |
| **services** | GPT 写代码批 6a：tou / config / tariff_ledger / timeline，SRV-01..08（备份恢复 Schema、无版本号迁移、save 前校验、timeline 半改、并发数脏值、跨午夜端点…）；批 6b：provider / tasks / capacity / pvfeedback / export / loadsim，SRV-09..16（缓存键列顺序、24:00 归属键、位置索引、events_since、full_load 配对、pv_feedback 形状校验、MemoryLimitedCache 计费…） | `gpt-code-06a-*.md`、`gpt-code-06b-*.md` 及各自 review；`tests/test_gpt_code06a_services_tariff.py` 7 条 + `tests/test_gpt_code06b_services_data.py` 6 条锁 | ✅ 已进化 |
| **lgui** | theme：_CTL（ctlXs 26 / ctlSm2 28 / ctlSm 32 / ctlMd 34 / ctlLg 36 / ctlMin 32）、deep danger #EA5559、深/浅 token 微调、浅色线加深 | `lgui/theme.py`；`ui_contrast_audit.py` fails 0 | ✅ 已进化 |

## 状态

- 7/7 模块全部 ✅ 已进化（GPT 写代码 6 批 + UI 高级感），无「未做」。
- 锁测合计：ING 4 + ALG 5 + ALP 4 + APM 4 + PLT 6 + SRV 13 = 36 条，`pytest -q` → 1368 passed。
- 已清：`tools/ui_button_sweep_welcome.py` → `button_sweep_promax_welcome.json` 3/3。
