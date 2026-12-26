# GPT 写代码 · 批 6b 审查记录（services：capacity / loadsim / provider / export / pvfeedback / tasks）— 2026-12-26

- prompt：`notes/refactor/gpt-code-06b-services-data-prompt.md`（7 个文件全文）
- 回执：`notes/refactor/gpt-code-06b-services-data.md`（SRV-09..16，14 个「旧→新」代码块）
- 落地：`services/provider.py` / `services/tasks.py` / `services/capacity.py` / `services/pvfeedback.py` / `services/export.py` / `services/loadsim.py`
- 锁测：`tests/test_gpt_code06b_services_data.py`（6 条：SRV-09 ×2 / 11 / 12 / 13 / 14）
- 回执来源：`lg_gpt_stream.py` 直连 OpenAI `/v1/responses`（model=gpt-6.3-astra，effort medium，stream）；usage input 21639 / output 10035（reasoning 83）/ total 31674；elapsed 127s；回执 22,524 字符
- perf bench：SRV-11 / SRV-14 / SRV-15 → `notes/refactor/gpt-code-perf-bench-2026-12-26.md`（×265 / ×2.1 / ×4.3）

## 逐条

| 编号 | 文件 | 内容 | 裁定 |
|---|---|---|---|
| SRV-09 | provider.py | `_cache_key` 把 load 列表 sorted 后当缓存键（列顺序变了仍命中旧缓存）；把 `midnight_24_belongs_to`（24:00 归属）补进分组键 | 收（锁：test_srv09 ×2） |
| SRV-10 | provider.py | 宽表筛选 mask 取 `df.index[mask]` 再 `iloc` → 非连续/重复/字符串索引错位 → `np.flatnonzero` 位置索引 | 收 |
| SRV-11 | tasks.py | finish/fail 的终态与结束事件分两次加锁；`events_since` 每次全表扫 events → 同锁内 emit、`events[max(0,seq):]` 切片 | 收（锁：test_srv11） |
| SRV-12 | capacity.py | full_load 用 min(len) 配对、缺侧填 inf 当有效配对 → 逐对 zip，缺任一侧跳过、非有限跳过 | 收（锁：test_srv12） |
| SRV-13 | pvfeedback.py | 先按时间标签重排再验长度 → 标签少时高级索引静默裁列 → 形状校验提到重排前 | 收（锁：test_srv13） |
| SRV-14 | provider.py | MemoryLimitedCache：同键覆盖重复计费；单对象超大仍被放入；淘汰时 `_sizeof` 深度扫描 → `_sizes` 记账、超大对象不缓存 | 收（锁：test_srv14） |
| SRV-15 | export.py | CSV 表头并集用 `k not in fields` 线性查重 O(n·m) → `dict.fromkeys` 保序去重 | 收 |
| SRV-16 | loadsim.py | 光伏叠加每条日曲线都乘一遍 `pv_profile*factor` → 按月复制缓存复用 | 收 |

- 14/14 旧锚点在对应文件中唯一命中（count==1 才改）。
- `pytest -q` → 1368 passed（1362 + 6 新锁）；e2e 见 acceptance。
- 审注：SRV-09 改缓存键（load 顺序参与）——对已有缓存无影响（进程内）；SRV-11 `events_since` 依赖 seq 连续递增这个前提，已在回执里注明。
- 未收/未改：无（8 条全收）；回执「刻意不做的高风险改动」不动。
