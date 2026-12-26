# GPT 写代码 · 批 2 审查记录（algorithms）— 2026-12-26

- prompt：`notes/refactor/gpt-code-02-algorithms-prompt.md`（dispatch / milp / finance / battery 全文）
- 回执：`notes/refactor/gpt-code-02-algorithms.md`（ALG-01..08，15 个「旧→新」代码块）
- 落地：`algorithms/dispatch.py` / `milp.py` / `finance.py` / `battery.py`
- 锁测：`tests/test_gpt_code02_algorithms.py`（5 条：ALG-01 / 02 / 04 / 06 / 07）

## 逐条

| 编号 | 文件 | 内容 | 裁定 |
|---|---|---|---|
| ALG-01 | milp.py | bridge_ultra_to_milp 丢日内时间，自动 dt 推不出来 → 写逐时刻时间戳（纳秒） | 收 |
| ALG-02 | dispatch.py | NaN 负荷 → SOC 轨迹虚假归零 | 收 |
| ALG-03 | milp.py | 同时刻可购+售 → 虚假套利 → 加购售互斥 | 收（中高风险，回归已过 1336） |
| ALG-04 | finance.py | IRR Newton 可能收敛到 < −100% 伪根 → 限制有效域 | 收 |
| ALG-05 | milp.py | 求解异常被报成不可行 | 收 |
| ALG-06 | dispatch.py | 非法效率静默替换 / 除零 | 收 |
| ALG-07 | battery.py | rainflow 转折点乘法下溢漏计 | 收 |
| ALG-08 | milp.py | 逐时 pandas 行对象分配 → 列数组预提取 | 收 |

- 15/15 旧锚点在对应文件中唯一命中（脚本校验 `count==1` 才换）。
- `pytest -q` → 1336 passed（无回归）；e2e 见后续。
- 审注：ALG-03 是唯一改正常数值的（购售互斥）；GPT 在回执里给了数学依据（同一时刻 buy & sell 同价时无成本套利），回归全绿；记录下来，若与旧对拍有数值分叉以它为第一嫌疑。
