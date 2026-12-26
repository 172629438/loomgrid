# 模块进化总表（2026-12-26 夜 · GPT 写代码 ×4 批 + UI 高级感）

| 模块 | 本轮做了什么 | 证据 | 结论 |
|---|---|---|---|
| **core** | GPT 写代码批 1：`core/ingest.py` ING-01..08 八条修复（24:00 子串、timestamp×amp、数值 min、多资产跨天、long_shape、时刻列移循环外、NaN 月份、cancel 空 df） | `gpt-code-01-core-ingest*.md`；`tests/test_gpt_code01_core_ingest.py` 4 条锁 | ✅ 已进化 |
| **algorithms** | GPT 写代码批 2：dispatch / milp / finance / battery，ALG-01..08（15 个替换块；购售互斥、IRR 有效域、rainflow 下溢、MILP 预提列…） | `gpt-code-02-algorithms*.md` | ✅ 已进化 |
| **pro** | GPT 写代码批 3：pipeline/runner、stages、model/mapping，ALP-01..08（17 块：failed 自乘翻倍、取消交接窗、O(n²) 推荐、空格列名…）；UI：Main/LgBtn/LgBtn size/LgBtn 禁用态/日志折叠 | `gpt-code-03-pro-pipeline*.md`；pytest 1336 | ✅ 已进化 |
| **pro_max** | UI：PreviewDialog palette（控件不再浅色）、页签选中态、179 块控件高度 40→34/32、13 窗 minimumHeight→560；GPT 写代码批 4：dialog_models/dialog_sessions/ui_logic APM-01..08 | `gpt-code-04-promax-dialogs*.md`；`ui-review` §10 | ✅ 已进化 |
| **plotting** | 本轮未动 | — | ⏳ 未做。理由：4 批 GPT 预算先给了 ingest/algorithms/pro/pro_max 三条最核心链路；plotting（curves/fonts/naming）动到全部出图消费方，要单独一批 |
| **services** | 本轮未动 | — | ⏳ 未做。理由：4 批预算按「数据入口 ingest → 算法 algorithms → 两条产品链路 pro / pro_max」排满；services 10 个文件共约 150KB 文本（tou.py 43K、config.py 32K、provider.py 20K、loadsim.py 19K），塞不进一批 prompt，需单独拆 6a/6b 两批，留到批 6 |
| **lgui** | theme：_CTL（ctlXs 26 / ctlSm2 28 / ctlSm 32 / ctlMd 34 / ctlLg 36 / ctlMin 32）、deep danger #EA5559、深/浅 token 微调、浅色线加深 | `lgui/theme.py`；`ui_contrast_audit.py` fails 0 | ✅ 已进化 |

## 下一轮清单

1. GPT 写代码批 5：plotting / services
2. （已补：tools/ui_button_sweep_welcome.py → button_sweep_promax_welcome.json 3/3）
