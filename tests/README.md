# 验证脚本

**121 个脚本**，全部是**独立可运行**的：`python tests/<脚本名>.py`，不依赖 pytest，
不需要先安装这个项目。脚本自己会把仓库根加进 `sys.path`。

每个脚本末尾打印 `PASS n / FAIL m`，**退出码 0 = 全过**。

注意：有 14 个测试/探针脚本引用 `baseline/_inputs/` 的样例 xlsx（13 个 `verify_*.py` + `probe_preview_payload.py`；已被 .gitignore 排除，不入库）——干净 clone 上缺样例的脚本会打印 `找不到 … 输入` / `文件不存在：` 而退出 1（`run_all_tests.py --core` 标 ENV）。

## 三层结构

| 层 | 脚本 | 验什么 |
|---|---|---|
| **端到端** | `verify_e2e_forms`、`verify_e2e_consistency`、`verify_e2e_capacity` | 8 种数据形态走完整链路；同一真值跨形态逐元素相等；容量口径手算对拍 |
| **领域回归** | `verify_capacity`、`verify_invariants`、`verify_daily_throughput`、`verify_est_strategy`、`verify_scan_drop`、`verify_month_parse` … | 每个修过的问题一个脚本，防止复现 |
| **接口/环境** | `verify_api`、`verify_wiring*`、`verify_gui_*` | 起真实 uvicorn / 真实窗口 |

端到端的样本真值库在 `_e2e_fixtures.py`（下划线前缀，不会被 `verify_*.py` 的 glob 收录）。
设计思路：**先造一份真值，再派生成各种文件形态**，这样跨形态一致性才有基准。

## 先跑这三个

刚 clone 下来，想确认「这套代码在我机器上是好的」：

```bash
pip install numpy pandas scipy
python tests/verify_invariants.py
python tests/verify_algorithms_math.py
python tests/verify_pipeline.py
```

三个都退出码 0，说明算法层、数理口径、端到端链路都通。加起来约 10 秒。

## 全套一键跑

```bash
python tools/run_all_tests.py           # 全部
python tools/run_all_tests.py --core    # 跳过需要 HTTP/真实窗口的
```

`tests/README.md` 里那段 heredoc 在 PowerShell 5.1 与 cmd 下都跑不了，
`tools/run_all_tests.py` 是 Windows 可用的等价物。
需要 HTTP/窗口的脚本失败时标 `ENV` 而不是 `FAIL`——环境缺失不该被误读成代码回归。

## 全部清单

### 纯算法（无需 Qt，CI algorithms job 直接跑）

| 脚本 | 断言 | 验什么 |
|---|---:|---|
| `verify_invariants.py` | 27 | 物理不变量：能量守恒、SOC 边界、NPV↔IRR 自洽、空间口径交叉 |
| `verify_algorithms_math.py` | 12 | 数理公式：手算对拍，每个公式有推导对照 |
| `verify_alg_parity.py` | 25 | 三个调度引擎在同一组数据下的行为差异是否在预期内；含 6 项已演进差异的数值验证 |

合计 64 项断言，每个脚本退出码 0 才叫过。

另有 pytest 套件（含 `test_*.py` 与 `verify_*.py` 之外的新增回归）：`python -m pytest tests -q`（总数随用例增删变化，以实跑输出为准）。pytest 套件与上面的 121 个独立脚本并存，互不替代。

这三个的共同点是：**从不 import 主程序**。前两个直接 `import`
`algorithms/` 下的模块，`alg_parity` 只对源码做 `ast.parse`。

### 需要 PySide6 或外部数据（unit job 离屏跑大部分）

| 脚本 | 断言 | 验什么 | 额外依赖 |
|---|---:|---|---|
| `verify_pipeline.py` | 43 | 端到端：负荷 → 电价 → 空间 → 调度 → 财务，全链路串通 | `importlib` 加载主程序 |
| `verify_feature_sync.py` | 5 | 两个现役版本的特性是否同步 | `importlib` 加载主程序 |
| `verify_feature_restore.py` | 15 | 历史上丢失过的特性是否仍在位（防回退） | `importlib` 加载主程序 |
| `verify_algorithms_deep.py` | 25 | 套利调度、用户侧最优调度、MILP 容量规划 | PySide6（用 `importlib` 加载整个主程序） |
| `verify_gui_flow.py` | 24 | GUI 主流程点击链路 | PySide6 + 显示器 |
| `verify_gui_signal.py` | 26 | 信号连接是否正确、无重复触发 | PySide6 + 显示器 |
| `verify_gui_smoke2.py` | 10 | 对话框冒烟 | PySide6 + 显示器 |
| `verify_report.py` | 28 | 报告生成与导出 | PySide6（部分路径） |
| `verify_provider.py` | 14 | DataProvider 缓存：注入路径、两层缓存隔离、clear 语义、错误隔离、内存淘汰 | pandas + openpyxl（无 Qt） |
| `verify_wide_detect.py` | 17 | 宽表日期列判定：_is_valid_ym 谓词、_extract_ym 关键值、两种列序（日期在前/户号在前）下 date_col 与 load_col 都不错 | 无（pandas） |
| `verify_wiring.py` | 16 | 接线：upload → inspect → mapping，真实 uvicorn + 真实 HTTP | 需 fastapi/uvicorn |
| `verify_excel_e2e.py` | 23 | Excel 端到端：真 datetime 日期列 → upload / inspect / mapping / spaces / export → PNG。验证 Excel 读取路径，以及 C8 补年份不被 datetime 误触发 | 需 openpyxl / fastapi / uvicorn |
| `verify_wiring_e2e.py` | 11 | 端到端：upload → inspect → mapping → export/run → WebSocket → PNG 落盘（校验魔数） | 需 fastapi/uvicorn/websockets |
| `verify_capacity.py` | 20 | 容量口径：min_feasible / full_load 定义、日吞吐量、段选择、占位零影响 | 无（纯 numpy） |
| `verify_segment_filter.py` | 9 | 占位零过滤：two_two 过滤后非零、one_one 不被破坏、选错方向边界 | PySide6（offscreen） |
| `verify_api.py` | 34 | API 层：起真实 uvicorn，验证 health / ingest / preview(含 bin) / calc 两端点 / 错误路径 | fastapi + uvicorn + matplotlib |
| `verify_export_async.py` | 16 | 异步导出：立即返回 task_id、WebSocket 四阶段事件、状态轮询、真实 PNG 与报告 | fastapi + uvicorn + websockets + matplotlib |
| `verify_e2e.py` | — | 真实 Excel 文件的读取链路 | 样例数据 |
| `verify_ingest.py` | — | 数据摄入与分析引擎模式切换 | 样例数据 |
| `verify_fixes_batch1.py` | 12 | 第一批缺陷修复的回归 | — |
| `verify_fixes_batch2.py` | 13 | 第二批缺陷修复的回归 | — |
| `sweep_algorithms3.py` | — | 算法函数批量扫描（探索性，非断言） | — |

## 一条命令全跑

```bash
python - <<'PY'
import pathlib, subprocess, sys
fails = []
for p in sorted(pathlib.Path("tests").glob("verify_*.py")):
    rc = subprocess.run([sys.executable, str(p)]).returncode
    print(f"{p.name:34s} rc={rc}")
    if rc:
        fails.append(p.name)
sys.exit(1 if fails else 0)
PY
```

（Windows 的 cmd 不支持 heredoc，用 PowerShell 或写成 .py 文件跑。）

## CI

`.github/workflows/ci.yml` 的 algorithms job 跑上表「纯算法」那 3 个，两个 Python 版本
（3.10 / 3.12）各一遍；unit job 用 `tools/run_all_tests.py --core` 跑 121 个 verify 中的
**106 个**（ubuntu、offscreen、装 PySide6 与图形库）；另有 lint + doc numbers、
pytest（windows, offscreen）与 wheel 构建/内容检查 job。pytest job 另用
`python tools/coverage_audit.py --report-only --check 50` 把八包总覆盖率 50% 设为硬门槛。

剩下 15 个（`run_all_tests.py` 的 `NEEDS_ENV` 名单）**不进 CI**：要真窗口/显示器或
起 HTTP 服务（uvicorn），无头 runner 上容易因环境差异飘红——一个会训练人忽略红叉的 CI，
比没有 CI 更糟。本地要跑它们：`python tools/run_all_tests.py`（不带 `--core`）。

## 打包产物验证（v0.8 Pro / Pro Max）

`python tools/pack_ui_exe.py pro` / `pro_max` 打包后会自动把 `assets/fonts` 复制到产物根 `fonts/`，并做启动冒烟（出窗、存活、WM_CLOSE、退出码 0）；任一失败返回非 0。
发行包默认不含 e2e 脚本；本地要做冻结包 e2e，先用 `python tools/pack_ui_exe.py pro --with-e2e` 重打开发包，再跑 `python tools/exe_deep_test.py pro --with-e2e`。
`python tests/verify_packaged_exe.py [pro|pro_max|all] [--with-e2e]` 是产物闸门入口（内部复用 `tools/exe_deep_test.py`）；旧 Fusion 产物检查已随 Fusion 线退出主入口而移除。

## 加新脚本的约定

1. 文件名 `verify_<主题>.py`
2. 自己处理 `sys.path`，不依赖调用方的工作目录
3. 用 `check(name, cond, detail)` 计数，末尾打印汇总
4. **失败时 `sys.exit(1)`**——否则 CI 看不出红
5. 不写文件到仓库（临时文件用 `tempfile`）
