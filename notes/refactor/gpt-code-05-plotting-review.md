# GPT 写代码 · 批 5 审查记录（plotting：curves / fonts / naming）— 2026-12-26

- prompt：`notes/refactor/gpt-code-05-plotting-prompt.md`（curves.py / fonts.py / naming.py / __init__.py 全文）
- 回执：`notes/refactor/gpt-code-05-plotting.md`（PLT-01..08，21 个「旧→新」代码块）
- 落地：`plotting/curves.py` / `plotting/fonts.py` / `plotting/naming.py`
- 锁测：`tests/test_gpt_code05_plotting.py`（6 条：PLT-01 ×2 / 02 / 04 / 06 / 08）
- 回执来源：`lg_gpt_stream.py` 直连 OpenAI `/v1/responses`（model=gpt-6.3-astra，effort medium，stream）；usage input 9346 / output 14119（reasoning 275）/ total 23465；elapsed 180s；回执 35,344 字符
- perf bench：PLT-08 → `notes/refactor/gpt-code-perf-bench-2026-12-26.md`（365 日×2880 点：1.68 ms → 0.01 ms）

## 逐条

| 编号 | 文件 | 内容 | 裁定 |
|---|---|---|---|
| PLT-01 | curves.py | 偶数窗口移动平均输出多 1 个点（pad=w//2 → 卷积长度 n+2·⌊w/2⌋−w+1）；n=5..7 时 w=min(5,n//4)=1 静默不出曲线 → 左 w//2 右 w−1−left 的 edge pad；w 下限 2 | 收（锁：test_plt01 ×2） |
| PLT-02 | naming.py | Windows 保留名补 CONIN$/CONOUT$/COM¹ 等；多重扩展名按第一个点判保留名；尾点/尾空格清掉；截断后再查保留名；max_len<1 抛 ValueError | 收（锁：test_plt02） |
| PLT-03 | curves.py | 绘图 worker：makedirs 异常逃逸破坏任务返回协议；相对路径 dirname 为空时 makedirs 失败；清理异常被静默 | 收 |
| PLT-04 | curves.py | np.nanmean 全 NaN 列告警；Inf 污染均值与最大需量；平均曲线与拟合重复扫描矩阵 → `_finite_column_mean` + 共享 avg | 收（锁：test_plt04） |
| PLT-05 | curves.py | 时间标签按位置对齐（Series 非默认索引原来会错位）；日期标签不足给明确 ValueError | 收 |
| PLT-06 | fonts.py | `__all__ = [...]` 多一个逗号 → 变成嵌套元组 | 收（锁：test_plt06） |
| PLT-07 | fonts.py | 每次 _find_cjk_font 都调 fontManager.__init__() 重建全局索引（丢 addfont）；命中字体时 CJK_FONT_MISSING 不复位 | 收 |
| PLT-08 | curves.py | 每条日曲线循环里重建 linspace 索引 → `_downsample_indices` 共享 | 收（锁：test_plt08） |

- 21/21 旧锚点在对应文件中唯一命中（count==1 才改）。
- `pytest -q` → 1355 passed（1349 + 6 新锁）；e2e 见 acceptance。
- 审注：PLT-01 是确定的长度错（n_times=96 用 w=5 没事，n=8/16 等 w 为偶时会 ValueError: x and y must have same first dimension）；
  PLT-02 是行为收紧（`_sanitize_name` 输出可能与旧值不同但更合规），既有 naming 测试全绿。
- 未收/未改：无（8 条全收）。
