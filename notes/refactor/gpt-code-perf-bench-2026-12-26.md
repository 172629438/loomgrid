# GPT 写代码批 5/6 · 性能类条目轻量对照 bench — 2026-12-26

脚本：`tools/bench_gpt_code56.py`（可复跑：`python tools/bench_gpt_code56.py`）
方法：旧写法 = 回执里「旧代码」块的原样复刻，新写法 = 落地后的现行实现；`time.perf_counter`，每项跑 3 次取最小。单机 Python 3.12，非严谨 benchmark，只看数量级。

| 条目 | 场景 | 旧写法 | 新写法 | 倍数 |
|---|---|---:|---:|---:|
| SRV-15 export_csv 表头并集 | 3000 行 × 30 列 | 9.51 ms | 2.19 ms | ×4.3 |
| SRV-11 events_since | 5000 条事件，取尾部 30 | 0.08 ms | ~0.00 ms | ×265 |
| SRV-14 MemoryLimitedCache | 60 次 put，预算 5 个 DF | 17.07 ms | 8.27 ms | ×2.1 |
| PLT-08 降采样索引 | 365 日 × 2880 点 | 1.68 ms | 0.01 ms | ×196 |

结论：
- SRV-15 / SRV-11 / PLT-08 是实打实的热路径省一次遍历/一次 linspace，倍数在这套输入下成立。
- SRV-14 的收益来自「淘汰不再 `_sizeof(old_val)` 深扫」：这里 DataFrame 只有 2000 行所以只有 2 倍；真实宽表列更多时 `memory_usage(deep=True)` 更贵。
- 其余性能类条目（SRV-10 flatnonzero、ALG-08 列数组预提取、ING-06 列名排序外提等）没有单独 bench——它们改的是「循环里少做一次」，属于读代码即可判定的省，不编数字。
