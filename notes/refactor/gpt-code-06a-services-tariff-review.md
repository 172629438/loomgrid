# GPT 写代码 · 批 6a 审查记录（services：tou / config / tariff_ledger / timeline）— 2026-12-26

- prompt：`notes/refactor/gpt-code-06a-services-tariff-prompt.md`（tou.py / config.py / tariff_ledger.py / timeline.py 全文）
- 回执：`notes/refactor/gpt-code-06a-services-tariff.md`（SRV-01..08，14 个「旧→新」代码块）
- 落地：`services/config.py` / `services/timeline.py` / `services/tou.py` / `services/tariff_ledger.py`
- 锁测：`tests/test_gpt_code06a_services_tariff.py`（7 条：SRV-01/02/03/04/05/06/07）
- 回执来源：`lg_gpt_stream.py` 直连 OpenAI `/v1/responses`（model=gpt-6.3-astra，effort medium，stream）；usage input 25208 / output 11555（reasoning 123）/ total 36763；elapsed 149s；回执 27,444 字符

## 逐条

| 编号 | 文件 | 内容 | 裁定 |
|---|---|---|---|
| SRV-01 | config.py | 备份恢复只做 json.load 不做 Schema 校验（坏备份挡住后面的好备份）；版本号类型没校验 → 恢复时走 `_validate_config_schema`，坏备份 continue | 收（锁：test_srv01） |
| SRV-02 | config.py | 无版本号的历史配置被 `_load` 提前标成 v14 → 迁移链跳过；改为 setdefault(0) 走迁移（备份恢复路径同样处理）+ setdefault 不再无条件 deepcopy | 收（锁：test_srv02） |
| SRV-03 | config.py | `save()` 没调用 Schema 校验（注释写着唯一入口）→ 写盘前校验，非法直接 return False；json.dump 加 allow_nan=False | 收（锁：test_srv03） |
| SRV-04 | timeline.py | `timestamp_position='end'` 的标签转换先改原数据再校验 → 异常后重试会二次偏移；改为局部副本、全月份校验通过才提交 | 收（锁：test_srv04） |
| SRV-05 | config.py | 并发数脏值（str/bool/float）min/max 抛 TypeError → `_worker_count` 归一成 1..8 整数，脏值回退默认 | 收（锁：test_srv05） |
| SRV-06 | tou.py | 跨午夜区间端点非法（<0 / >24 / NaN / bool）产生零长度区间 → 端点范围校验，零长度片段剔除 | 收（锁：test_srv06） |
| SRV-07 | tariff_ledger.py | `stale()` 传 datetime 会 TypeError（datetime−date）→ 先取 .date()；today 不可解析 → 保守判 stale | 收（锁：test_srv07） |
| SRV-08 | tou.py | 有谷段时仍合并平段/重复构造列表 → 有谷段跳过平段解析，chain 去临时列表 | 收 |

- 14/14 旧锚点在对应文件中唯一命中（count==1 才改）。
- `pytest -q` → 1362 passed（1355 + 7 新锁）；e2e 见 acceptance。
- 审注：SRV-02 改了「无版本号配置」的入口语义（会走迁移并存盘一次），既有 verify_config_migrate 口径一致；
  SRV-03 的 allow_nan=False 会把 NaN 值当失败——回执里提醒的「tuple 传参」问题经查无调用方触发（测试全绿）。
- 未收/未改：无（8 条全收）；回执「不建议直接改」的 4 条（陕西月份重复等）只留记录，不动数据。
