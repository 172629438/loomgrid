# 第 01 轮会诊 · 代笔稿（实为 deepseek-flash 所写 · 非 GPT-6.3 Astra）

> ⚠ **更正（2026-12-24 01:40）**：本文件原标题为「GPT-6.3 Astra 会诊 · 第 01 轮（重派 · 完成）」，
> 但核对子会话记录（`subagent-sessions/direct/2026-12-23T16-37-49-394Z_01a2a3c4-….jsonl`）发现：
> 01:25 重派之后每条 assistant 消息的 `model` 字段都是 **deepseek-flash**（不是 gpt-6.3-astra）。
> 所以这份 631 行的稿子**不是 GPT-6.3 Astra 写的**，是 deepseek-flash 代笔。
> 真正由 GPT-6.3 Astra（max）写的会诊见 `notes/refactor/gpt-session-02.md`。
> （另：本稿里写的 Pro Max 对拍 44/48 是当时的状态；之后已 48/48。）

| 项 | 值 |
|---|---|
| 实际执笔 | deepseek-flash（DeepSeek V4.1）— 2026-12-24 01:25–01:28 |
| 原标 | GPT-6.3 Astra（max）第 01 轮（误标，已更正） |
| 状态 | 代笔稿（可作参考稿；非 GPT 会诊） |
| 时间 | 2026-12-24 |
| 必读输入 | `notes/refactor/README.md` · `fusion-understanding.md` · `ultra-understanding.md` · `docs/Pro重构方案-v1.md` · `README.md` |
| 现状对照 | `docs/adr/0001..0004` · `pro/` v0.3 · `pro_max/` v0.1 · `baseline/parity-*.json` · `baseline/perf-*.json` |

> 说明：本会诊写于 ADR-0001..0004 定稿、Pro v0.3 / Pro Max v0.1 已落之后。
> 因此这份回执分两层：**§1–§8 是第一轮会诊的完整提案**；**§9 是对已定稿 ADR 的对抗性复核**
> （认可 / 修正 / 待拍板），逐条附代码位置。账本行号指 `fusion-understanding.md` /
> `ultra-understanding.md` 里的区间条目（账本覆盖 100%，`check_coverage.py` 已复核 rc=0）。

---

## 0. 结论（一页纸）

1. **坏的是「表现 + 编排」，不是「算法 + 业务」。** Fusion 的 9,533 行是 UI + 编排层
   （`core.* / services.* / plotting.*` 已在 118–216 行 import 进来）；Ultra 的 36,476 行把
   同一层再加上全部分析引擎塞进一个文件（96 类 / 271 函数 / 880 方法）。三个上帝类、三个
   200–421 行的 `_init_ui`、25+ 字段的 dict 口口相传、`dialog_event.wait()` 手工握手——都是这一层的事。
2. **好的是「已经单源的口径」和「有形状的状态机」。** 四阶段 `ProcessingThread`、`_dialog_handshake`
   的兜底回复、`_PreviewRenderScheduler` 的指纹缓存、`_combined_factor()` 的 DOD×效率单源、
   `EnergyStorageEngineer` 13 步、121 验证脚本 / 18 手算锚点——40 个版本攒下的资产，不能推倒。
3. **技术栈：QML + Qt Quick 6，与 Python 同进程（`QQmlApplicationEngine` + Facade）。**
   不是 Web（内容 Chromium + 外壳 Qt 两套视觉并排，用户已否「web 不好看」）；不是 Qt Widgets
   （QSS 做不到 GPU 合成 / 着色器 / 粒子 / 真模糊）。**单渲染管线**是硬约束。
4. **目标架构：冻结内核 + `views → bridge → pipeline → 冻结层` 单向链 + 共用 `lgui/` kit；**
   Pro Max 另加零 Qt 的 `pro_max/analysis/**` 与自己的 QML 屏；两线互不 import。
5. **已落地（实测）：** Pro 对拍 **48/48**，启动 **0.182s / 65.3MB**（Fusion 0.801s / 120.1MB）；
   Pro Max **44/48**，**0.180s / 66.0MB**（Ultra 1.032s / 148.4MB）；剩 4 项全在 A1 长表示数。
6. **本次会诊要修正的（§9）：** ① 预览仍主线程同步渲染（`pro/bridge/app.py:169` `renderPreview`）
   → 回植 `_PreviewRenderScheduler` 语义；② ADR-0001 §D9 锚点表与 `tools/parity_pro.py` 实锚
   有 5 处漂移；③ `pro/pipeline/requests.py` 实际在 `lgui/requests.py`；④ `ReplyChannel.ask`
   默认 600s ≠ 旧版 60s，要写明这是有意的语义变化；⑤ `scan_all(workers=len(files))` 无上限
   （Ultra `_default_scan_workers` 恒 1：单线程扫描避免 pandas 段错误）。
7. **下一步（§6）：** Pro 迁 ProfessionalWindow + 四个策略编辑 dialog + 模板/ETA；
   Pro Max 先落 `analysis/_units.py`（唯一 `combined_factor`）→ `analysis/engineer.py`（13 步）
   → 接 B01 锚点，再按 B 锚点顺序搬 §D2 的模块表。

---

## 1. 架构诊断

### 1.1 两条线共同的五个病灶

| # | 病灶 | 证据（账本） |
|---|---|---|
| 1 | 上帝类 + 巨型构造函数 | `PreviewDialog` 1,602 行（账本 54 行条目）· `ProfessionalWindow` 1,576 行 · `MainWindow` 1,224 行 · `MappingDialog` 813 行；`_init_ui` 421 / 349 / 200 行（旧方案 §1）——手写 `addWidget` 的必然形状 |
| 2 | 数据以 dict 口口相传 | `PreviewDialog._accept` 汇总 25+ 字段；`ExportConfirmDialog._on_accept` 返回 indices/multipliers/billings/highlight_flags 四张表（账本 68）。无契约、无类型，跨线程只靠约定 |
| 3 | 线程 ↔ UI 的手工握手 | `ProcessingSignals` 的 `*_request` → 主线程 handler → `thread.set_*_result(x)` → `dialog_event.set()`（账本 70 + 摘要 §二）；靠 `_dialog_handshake`（790–860）兜底「绝不让线程永久等」 |
| 4 | 两套主题打补丁 | QPalette（`build_light_palette` 7827–7858、`build_dark_palette` 7861–7888）+ QSS（`apply_global_stylesheet` 7891–7999）；`ui_dark_theme`（界面）与 `dark_theme`（图）是两个键（账本 摘要 四.8） |
| 5 | 修复注释不是测试 | 「40 个版本修出来的注释」= 隐式规格（账本 摘要 五）；Ultra 的 v3.2.x 补丁注释同样（Ultra 摘要 §五） |

### 1.2 两条线共同的六项资产（必须原样保留）

1. **四阶段状态机**（Fusion 7284–7775）：`_parse_and_map`（映射请求 + 60s 超时；`parity_pro.py` 注释给出 7423–7502）
   → `_scan_and_prepare`（7504–7574，`ThreadPoolExecutor` → `_scan_file_worker` → `GroupSummary.from_dict`）
   → `_preload_data`（7576–7584，`DataProvider` + `ThreadSafeCache`）→ `_preview_interaction`
   → `_export_confirm_interaction`（可 `return_preview` 循环）→ `_generate_charts`（7692–7717 args 组装）
   → `signals.generation_finished`。
2. **兜底回复不变量**：`_dialog_handshake`（790–860）——记账 → 异常兜底 → fallback 回复 →
   finally 清 `_dialog_active` 并恢复 UI 状态，根治 `dialog_event.wait()` 永久阻塞。
3. **预览渲染调度**：`_PreviewRenderScheduler`（2871–3017）——`QThreadPool(2)`、**参数指纹缓存**
   （LRU max 100）、`schedule_render` 指纹命中直接 emit、`clear_all_caches` / `clear_cache_for_index` /
   `cancel_all` / `allow_retry` / `cacheProgress`；`PreviewRenderTask`（2793–2869）多处 `_cancel_event` 检查。
4. **单源口径**：`_combined_factor()` = DOD × 系统效率 = 0.95 × 0.93 = **88.35%**；容量反推 `÷k`、
   满足判定 `×k`，同参同源（账本 摘要 §三）；两种评估策略 `min_feasible` / `full_load` 按
   `est_combo.currentData()` 判，不看显示文本；规划模式 `two_two` / `one_one` 同理。
5. **同源不变式**：预览与导出共用 `_draw_curves_core` + `segment_weights`（图上面积 = 表里的数）。
6. **口径陷阱清单**（见 §3.5）——改代码前先对一遍；每一条都是被真实数据撞出来的。

### 1.3 Fusion（→Pro）专属 · 好

- 业务内核已抽出去：`core.models / core.timegrid / core.spaces / core.periods / core.ingest` +
  `plotting.*` + `services.config / services.provider` + `ui.window_state`（账本 118–216 行导入）。
  本文件因此只是 **UI + 编排**，复杂度不在算法在状态机与 40 个补丁。
- 控制器已分：`_GroupTreeController`（2499–2697）、`_PerGroupSettings`（2700–2790，idx 为键的
  per-group 倍率/容量线 + `undo_last_*`）、`_PreviewRenderScheduler`（三个 controller，摘要 五）。
- 模板体检 `_sanitize_template_settings`（3022–3070）：num/bool/text/highlight_mode/legend/颜色
  非法即回落默认；且「载模板前必须跑」「容量线要同时写进 settings_model」（摘要 四.3）。
- 拖放 UIPI 三件套：`_is_elevated` / `_relaunch_as_normal` / `_uipi_blocks_drop`（7781–7826）。
- 健壮性：`ThreadSafeCache`（890–917）、`_ManagedProcessPool`（6689–6704，取消时
  `shutdown(wait=False, cancel_futures=True)`）、`_execute_plot_tasks`（6707–6773，as_completed 收进度/ETA）。
- 17 个参数的 `HELP_TEXTS`（brief/detail）与 `HelpIcon`（608–654）——无障碍文案数据，要直搬。

### 1.4 Fusion（→Pro）专属 · 坏

- 三个上帝类：`PreviewDialog`（3073–4674，65 方法）、`ProfessionalWindow`（5108–6683，35 方法）、
  `MainWindow`（8220–9443，47 方法）；`MappingDialog` 813 行。
- `_init_ui` 421 / 349 / 200 行 —— 4,916 行含 Qt 调用（58.7%）（旧方案 §1）。
- 25+ 字段 dict 的两次交接：`PreviewDialog._accept` 的 result、`ExportConfirmDialog._on_accept`。
- 握手靠共享字段 + `dialog_event.wait()`：**没有 token，不知道谁在等谁**——所以才有 `_dialog_handshake`
  的手工兜底。
- 指纹字段是人工清单（倍率、容量线、显示选项、颜色、线宽、图例、暗色、periods tuple）：账本不变量 4
  明说「改任何影响出图的参数都要加进 `_compute_fingerprint`」——人肉维护。
- 修复注释 ≠ 回归测试（v2.3.x 的注释全在源码里）。

### 1.5 Ultra（→Pro Max）专属 · 好

- **分析层**（第 6 段 30688–36476）是一份可单测的纯函数家底：`EnergyStorageEngineer` 13 步
  `diagnose` + `sweep_capacity` 48 组（31136–31551）· `FinanceEngine`（31588–31653）·
  `scan_capacity`（31762–31833）· `StorageOptimizer` 四目标（31968–32179）· `ReportEngine`（31912–31960）·
  `solve_milp_capacity`（OR-Tools SCIP 全年，32840–33001）· `greedy_dispatch_annual`（34241–34372）·
  `optimal_dispatch_lp`（scipy.optimize.milp HiGHS，4T+n 变量、二值互斥、月峰值、终值闭环、time_limit=120，
  34376–34560）· `ForecastEngine`（7 模型竞赛 + 误差倒数集成，34715–35070）· `MPCController`（35121–35262）·
  结算/回收期（34609–35388）· `_run_extensions`（rainflow / SARIMA / 联合 LP / Arrhenius / FlexPower，36308–36393）。
- **性能基础设施**：延迟导入 `_get_pd` / `_init_matplotlib`（按 PID 重建防子进程继承 rcParams）·
  `_compute_cache_key` / `_get_or_compute`（64 上限 FIFO）· `_data_fingerprint` 16 位 · `_cached_milp_solve` ·
  `_run_milp_with_timeout` · `MemoryLimitedCache` · `_safe_plt_figure` ·
  `_win_boost_process_performance`（P-core 亲和、HIGH_PRIORITY_CLASS、禁功率节流）·
  `_init_render_worker`（OMP/MKL/OPENBLAS 线程数置 1）· `ProcessPoolExecutor(max_tasks_per_child=50)`。
- **预览调度升级版**：`_PreviewRenderScheduler`（13212–13630）——线程池取数 → 进程池出 PNG →
  QPixmap OrderedDict LRU；并发上限 4 + pending deque；指纹判复用；`cancel_distant` 聚焦；池崩溃 3 次重建；
  `set_cleaned_data` 先建后拆。
- **数据健壮性**：编码五级回退（BOM→chardet→列表→latin1）· 引擎优先级 calamine>pyxlsb>xlrd>openpyxl ·
  `_read_file_full` 按内存估块、>200MB 返 None · 宽表/转置宽表识别 · 示数差分 `_convert_accumulated_to_power`
  （`diff().shift(-1)` 归到起点、跨天标记、负跳变置 NaN）· `_screen_load_data_quality`（IQR 3×→MAD 10×→绝对值）·
  `_clean_asset_data_mad`（P50 中位日→欧氏距离→MAD）· `np.seterr(all='raise')`。
- **电价/政策**：`PROVINCE_TARIFF_DB` 33 区（1840–2209）· `calc_capacity_revenue`（114 号文，退坡 2026-2030
  100→60%，2410–2469）· `tariff_to_strategy`（3238–3298）。
- **13 个动效组件**（1 段）：RippleButton / GlowProgressBar / HslAnimator / Toast / ToastManager /
  AnimatedDialog / Anim / ParticleOverlay / WindowAnimator / SplashAnimation / BlueprintTransition /
  MappingProgressTransition / TourOverlay。

### 1.6 Ultra（→Pro Max）专属 · 20 条缺陷候选，按类归并

> 账本 §四 的 1–20 条，**静态读码推断，未运行**。归类后每一类给一个统一的处置方式（§9 待拍板）。

| 类 | 代表条目（账本 §四） | 处置建议（ADR-0003 §D5） |
|---|---|---|
| 结构错位 | 6：`@dataclass` 错位（31909 孤立装饰器套到 `ReportEngine`；`DemandCompareResult` 33990、`AnnualSettlement` 35265 未 dataclass → `compare_demand` 关键字构造 TypeError；34622 同类套到 `ForecastConfig`） | **修好**并记账（旧必崩） |
| 死代码 | 15：`Config.recommend` 第 3 层上界 0.55 < 0.75（永不可达）；4：`fit_algo_combo.currentData()` 恒 None → `fit_algorithm` 永远 'none'；`_show_algorithm_comparison` 并未调 `compare_demand` | **删 / 修**，记差异 |
| 口径打架 | 12：**DOD 三套**——`_recalc_spaces` 存 daily_need/DOD → `_calc_capacity_from_days` 再除一次 → `_check_day_satisfied` 又 `cap*dod/100` | **收成单一来源**；以文档口径为准，标红 |
| 键冲突 / 覆盖 | 17：`set_cleaned_data` 按 `month_str` 索引（无 asset）→ 同月多资产共用一份清洗数据，且 fingerprint 不含 `load_array/date_labels`；18：`asset｜month` 复合键与 `_extract_years` 的 `^(\d{4})-\d{2}$` 永不相交 → `available_years` 恒回退当年；16：`MappingDialog._apply_visual_mapping` 被 `_initial_mapping` 整体覆盖；19：「补全所有年份」只遍历 `_grid_widgets` | **修好**；修后补 3 条单测（同月多资产 / 跨年 / 用户点选不被覆盖） |
| 异常吞 / 静默 | 10：`_run_extensions` 里 `float('HH:MM')` ValueError 被外层吞（extensions 静默消失）；`str(t) in ('charge',…)` 对 `PeriodType(str, Enum)` 在 3.11+ 恒判 DISCHARGE；5：`_batch_init` 只在 finally 复位，`not self.all_summaries` 时 try 前早退 → 之后 `_navigate_to` / `_on_settings_changed` 静默短路 | **修好**；异常不许吞（`np.seterr(all='raise')` 的精神） |
| 必崩路径 | 1：`_run_sensitivity` 结果只有 step/peak/avg/daily_kwh，`_show_sensitivity_dialog` 读 `r[param_key]` → 必 KeyError；2：`_reset_defaults` 的 `self._initial_output_dir` 全文无赋值 → AttributeError；3：`_on_analyze_current` 调 `self._log`（不存在）；7：`_patched_open_settings` 末项 4 元组按 5 元解包 → ValueError，`bess_cost_mode` 是 QDoubleSpinBox 却调 `currentIndex()`；11：`_on_pv_algo_changed` 引用无赋值的 `left_layout/left_widget/splitter`；13：`_generate_charts` 在 manager is None 回退里把 `cancel_ev` 落进 `output_format` 位置参数 → TypeError（仅 mp.Manager 创建失败时） | **修好**并记账 |
| 逻辑退化 | 8：`StorageOptimizer.optimize` 的 cost_scenarios 循环每次把 best 清零 → 只用最后一档，`all_results` 从未写入；9：`_dispatch_greedy` 第三项写死 0.0 → 光伏充电量恒 0 | **修好**并记账（这两个会改数值） |
| 资源泄漏 | 14：`SplashAnimation.closeEvent` 不恢复 `gc.enable()`（构造时 `gc.disable()`）→ 永久关 GC | 回归钉：`gc.isenabled()` 断言 |
| 数据口径 | 20：`_load_all_data` 合并失败仍 `available_days += shape[0]` → 天数虚高 | 修好 + 对拍看差异 |

**这一节不是「修好清单」，是「搬之前先钉回归」的清单**：每条缺陷在搬迁前先补一个会红的单测
（红→绿），因为账本 §五 的原话是「每一条都是 regression 种子」。

---

## 2. 技术栈：QML + Qt Quick 6（同进程，单渲染管线）

### 2.1 选项矩阵

| 选项 | 判 | 理由（具体） |
|---|---|---|
| Qt Widgets 极致化 | ✗ | QSS 是 CSS 子集：没有 GPU 合成、着色器、粒子、真模糊；`_init_ui` 手写 `addWidget` 的根因不变（旧方案 §三） |
| Web（Electron / QWebEngine / 本地 HTTP） | ✗ | **结构性的两套视觉并排**：内容区 Chromium，外壳菜单栏/标题栏/滚动条/文件选择器/QMessageBox 是 Qt 原生；+Chromium 内核、HTTP、端口、外部进程（旧方案 §三）。用户已否：「web 不好看」 |
| **QML + Qt Quick 6（同进程）** | ✓ | 同一渲染管线；`MultiEffect.blur`、`ShaderEffect`、`ParticleSystem`、`states/transitions`、`Behavior/SpringAnimation`；`QQmlApplicationEngine` + 注册 bridge 对象，不走网络、无外部进程 |
| 原生 C++ / Rust 重写 | ✗ | 业务在 numpy/pandas/scipy/ortools 上；重写 = 把 40 版本 / 121 脚本 / 18 锚点的可信度归零；且实测启动/内存已优于旧版 |

### 2.2 为什么是 QML（四条）

1. **单套渲染管线**：窗口、菜单、对话框、内容区全由 Qt Quick 场景图绘制，没有「一半原生一半网页」。
2. **视觉能力够**：毛玻璃 `MultiEffect { blurEnabled: true }`；黑金发光 / 冰蓝玻璃用 `ShaderEffect` + 外发光；
   `ParticleSystem` 粒子；`Behavior` / `SpringAnimation` 有重量感的动效；`states` 切主题自动过渡。
3. **性能**：GPU 场景图；曲线走 matplotlib 出 PNG 经 `QQuickImageProvider` 上屏（**不在 QML 里重画曲线**——
   那会「图」「表」两个数）。
4. **稳定性 / 维护性**：无 HTTP、无端口、无外部进程、无 Chromium 内核；PyInstaller 单链路打包；
   声明式布局，不再在 400 行 `_init_ui` 里找控件。

### 2.3 代价与对策（不掩饰）

| 难点（旧方案 §三） | 对策 |
|---|---|
| 表格 `TableView` 自定义 delegate 麻烦 | `QAbstractListModel` + `TableView` + 虚拟滚动；**不**整表刷；1000+ 行只取可见行 |
| QML 绑定错误编译期不报 | 运行时 `qmlWarning` 拦截（CI 里算失败）+ `QT_QPA_PLATFORM=offscreen` 起引擎冒烟 |
| 中文排版 | 字体统一走 token：Microsoft YaHei UI / Segoe UI / JetBrains Mono（缺→Consolas）；行高 1.2 / 1.55 / 1.3 |
| 五档 DPI（本机 175%） | 100 / 125 / 150 / 175% 四档截图回归（ADR-0002 §8） |
| PySide6 6.11 | 版本钉 pyproject；打包要带 Qt Quick 模块与 qml 目录 |

### 2.4 一条否决：不把 `api/`（2,612 行 FastAPI）拉进 Pro

`api/` 是另一条「服务化」路线，继续留在仓库里不动；Pro 桌面版不依赖它（ADR-0001 §D3）。

---

## 3. 目标架构

### 3.1 总图

```
                   ┌─ pro/qml/**        Pro 的屏（轻量线：Fusion 等价物）
  lgui/ (共用 kit) ─┤
  主题 token · ReplyChannel · 桥基类 · 组件  └─ pro_max/qml/**   Pro Max 的屏（全量线：Ultra 等价物）
        ↑ 同一进程 · QQmlApplicationEngine · 注册 bridge 对象为 context property
  pro/bridge/**            pro_max/bridge/**
        ↓ 只下调，不回头（反向只有 Qt signal）
  pro/pipeline/**          pro_max/pipeline/**   （QThread Runner · 请求令牌 · workers · headless）
        ↓
  core/ · services/ · plotting/ · algorithms/      ← 冻结，一行不动
                                              ↑
                               pro_max/analysis/**  （零 Qt 的纯函数，ADR-0003 §D2）
```

**唯一的调用方向**：`qml → bridge → pipeline → core/services/plotting`；反向只有信号。
`pro/` 不依赖 `pro_max/`，`pro_max/` 也不 import `pro/`（ADR-0003 §D4）。

### 3.2 目录（✅=已建，⬜=待建）

| 路径 | 状态 | 职责 → 旧实现（账本） |
|---|---|---|
| `lgui/theme.py` | ✅ | 双主题 token（ADR-0002）→ 旧 `DesignTokens` 的替身 |
| `lgui/requests.py` | ✅ | `ReplyChannel`（§3.4 契约 2）→ `_dialog_handshake`（790–860）的语义替身 |
| `pro/contracts.py` | ✅ | `RunSpec` / `PreviewSettings` / `ExportDecision` + 三个 KIND |
| `pro/pipeline/stages.py` | ✅ | 四阶段纯函数（`auto_mapping` / `scan_all` / `summary_to_dict` / `default_preview_settings`）→ `ProcessingThread` 7423–7717 |
| `pro/pipeline/runner.py` | ✅ | `Runner(QThread)` 四阶段状态机 → `ProcessingThread`（7284–7775） |
| `pro/pipeline/workers.py` | ✅ | 进程池绘图 → `_execute_plot_tasks`（6707–6773）+ `_ManagedProcessPool`（6689–6704） |
| `pro/pipeline/cache.py` | ✅ | `ThreadSafeCache` → 890–917 |
| `pro/pipeline/headless.py` | ✅ | 无 Qt 全流程（对拍用） |
| `pro/bridge/app.py` | ✅ | `AppBridge`（状态机、进度、ETA、取消、对话框路由、`renderPreview`）→ `MainWindow`（8220–9443） |
| `pro/imaging/provider.py` `render.py` | ✅ | `QQuickImageProvider`（`image://lgpreview/<key>.png`）+ `render_preview_png` → `PreviewRenderTask`（2793–2869） |
| `pro/qml/Main.qml` | ✅ | 主窗壳（35 KB，仍单文件，需拆 `views/**`） |
| `pro/bridge/files.py` `mapping.py` `strategy.py` `preview.py` `pro.py` `export.py` `theme.py` | ⬜ | ADR-0001 §D3 目标地图；**v0.3 只有 app.py**（映射在 runner 里问、主题在 app 里切）——详见 §9 修正 C2 |
| `pro/pipeline/requests.py` | ⬜（**实际不存在**） | ADR-0001 §D3 写它；实现落在 `lgui/requests.py`——以代码为准（§9 修正 C2） |
| `pro_max/analysis/**` | ⬜ | ADR-0003 §D2 的 17 行模块表（engineer / finance / scan / optimizer / report_engine / loadgen / milp / demand / dispatch / cost / settlement / forecast / mpc / extensions / montecarlo / health / explain） |
| `pro_max/analysis/_units.py` | ⬜（**建议新增**） | 唯一 `combined_factor()`、DOD 口径、时间步长换算——DOD 三套打架的收敛点 |
| `pro_max/plot/ultra_plot.py` | ✅（**保真桥**） | Ultra 绘图栈原样抽自 v3.2.10（`tools/extract_ultra_plot.py` 生成）——只为 A08 字节一致；见 §9 C7 |
| `pro_max/qml/Main.qml` | ✅ | 同 Pro 骨架的独立包；含映射/预览/导出确认三个对话框 |

### 3.3 一次运行的时序（数据流）

```
QML(Start) ─▶ AppBridge.start() ─▶ Runner(QThread).start()
  │
  ├─[1 map]     channel.ask('mapping', payload) ──▶ dialogRequested(token,kind,payload, queued)
  │                                                      ──▶ QML 对话框
  │            ◀── AppBridge.answer(token, data) ── channel.reply  ◀── 用户作答
  ├─[2 scan]    stages.scan_all(...) ─▶ ThreadPoolExecutor → _scan_file_worker → GroupSummary
  ├─[3 preload] DataProvider + ThreadSafeCache.inject_raw_file
  ├─[4 preview] channel.ask('preview', payload) ──▶ PreviewSettings
  ├─[4b confirm] channel.ask('export_confirm', …) ──▶ ExportDecision
  ├─[4c generate] workers.run_plot_tasks → ProcessPoolExecutor → _plot_single_worker → _plot_curves
  └─ generate_report → state 'done' ─▶ finishedRun(result)
```

- 反向只有信号：`stateChanged` / `progressChanged` / `logLine` / `dialogRequested` / `finished`。
- 预览图即时上屏：`PreviewImageProvider.put(png)` → `image://lgpreview/<key>.png` 绑定到 `Image.source`。
- 无 Qt 路径（对拍用）：`pro.pipeline.headless.run_headless(RunSpec)`。

### 3.4 关键接口（五张契约）

**契约 1 · 数据契约**（`pro/contracts.py`，跨线程/跨层只传这几种形状）

| 类型 | 字段（核心） | 来源 |
|---|---|---|
| `RunSpec` | files / output_dir / csv_encoding / header_row / delimiter / auto_mapping / mappings / use_mapping_dialog | `ProcessingThread.__init__` args |
| `PreviewSettings` | selected_indices · global_multiplier · per_group_multiplier/billing · billing_dict · title/filename_template · output_dir · classify_by_asset · highlight_flags · show_daily/avg/max_demand · highlight_mode · show_weekend_bg · legend_position · mark_anomalies · dark_theme | `PreviewDialog._accept` 的 25+ 字段 dict |
| `ExportDecision` | indices / multipliers / billings / highlight_flags / output_dir | `ExportConfirmDialog._on_accept` |

**契约 2 · 请求-应答令牌**（`lgui/requests.py` · `ReplyChannel`）

```
ask(kind, payload, timeout=600.0) -> answer | {TIMEOUT: True} | {CANCELLED: True}
reply(token, data) -> bool
cancel_all() · pending()
```
不变量：**I1** 每个 token 必有一份 reply（正常 / 超时 / 取消三路汇到同一处）；
**I2** 同一时刻只允许一个 outstanding token（新 `ask` 先把老的 CANCELLED）。
三个 kind：`KIND_MAPPING` · `KIND_PREVIEW` · `KIND_EXPORT_CONFIRM`。

**契约 3 · 四阶段纯函数**（`pro/pipeline/stages.py`，不 import Qt）

`file_sheets(fp)` · `columns_of(fp, sheet)` · `auto_mapping(fp, sheet)` · `build_mappings(files)` ·
`scan_all(mappings, shared_cache, workers, cancel_event, log, progress)` · `summary_to_dict(s)` ·
`default_preview_settings(summaries, output_dir)`。

**契约 4 · 状态机**（`AppBridge.state`，QML 用绑定判可见/可用）

```
idle → starting → mapping → scanning → preloading → preview → confirm → generating → done
                     ↘ failed / cancelled（任一步）
```
> 注：ADR-0001 §D5 的图缺 `preloading` 与 `starting`；以 `AppBridge._set_state` 的映射表为准（§9 C6）。

**契约 5 · 预览指纹**（必须与 `_PreviewRenderScheduler` 的字段全集一致）

`倍率 · 容量线 · 显示选项 · 颜色 · 线宽 · 图例 · 暗色 · periods tuple`（账本不变量 4）。
新增任何影响出图的字段 → 同时加指纹 + 加一条「同参数命中、改参失效」的测试。

**契约 6 · analysis 包**（Pro Max，零 Qt）

不许 `import PySide6`；只吃 numpy/pandas/scipy/ortools；返回 dataclass / ndarray；
**签名照抄账本（`已核实` 类型不许顺手改）**；随机入口必须收 `seed`（`generate_load_profile` 旧版
`seed=None` 用全局 `np.random`——对拍要显式传）。

### 3.5 不变量清单（改代码前先对一遍）

1. `charge_segments_dict / discharge_segments_dict / charge_labels / discharge_labels` **四个列表等长**；
   非本方向补零占位 → 进计算前必须 `_drop_zero_segments`，否则 `min` 恒 0。
2. 所有分支按 `currentData()` / `currentIndex()`，**不许用 `currentText()`**（v2.3.16 起）。
3. `_sanitize_template_settings` 在载模板前跑；模板容量线要同时写 `settings_model`。
4. 指纹字段全集（契约 5）。
5. 预览与导出同一套 `_draw_curves_core` + `segment_weights`。
6. 任何弹窗走 `_dialog_handshake`（新：走 ReplyChannel，必须回 reply）。
7. 窗口 geometry / splitter 走 `ui.window_state`（config_manager 为钥匙）。
8. **`ui_dark_theme`（界面）与 `dark_theme`（图）是两个键**，不能混。
9. 拖放：MainWindow `setAcceptDrops(True)` + `_disable_child_drops()`；`DropOverlay` 鼠标穿透。
10. 管理员权限会拦拖放（UIPI）→ `_is_elevated` / `_relaunch_as_normal`。
11. `_parse_month_num` 解析失败返回 None → 跳过该月并 log.error，**不猜 1 月**。
12. `_unify_time_resolution` 用 `np.interp` 插到最密一侧，边界用最近有效值（**不用 NaN**，否则 nansum 当 0）。
13. 无容量线：Mode A 必须有 `billing.value`，否则充电空间全 0（`_recalc_spaces` 会 log warning）。
14. 综合系数 `k = DOD × 系统效率` 单源；容量反推 `÷k`、满足判定 `×k`。
15. Ultra 侧：`compute_segmented_spaces` 与 algorithms 同源（v3.2.10）；`_parse_min` 失败 = `INVALID_MINUTES=9999`；
    `_infer_dt_minutes` 异常回退 15；`np.seterr(all='raise')` 要保留。

---

## 4. 性能策略

### 4.1 预算（判据，不是口号 · ADR-0001 §D8）

| 指标 | 判据 | 已测 |
|---|---|---|
| 冷启动到可交互 | ≤ Fusion（3 次中位） | **0.182s vs 0.801s**（Pro 已过） |
| 空闲 RSS | ≤ 旧版 | **65.3MB vs 120.1MB** |
| 预览首帧（W1 96 点） | ≤ 旧版 | 待打点表 |
| 切换组响应 | < 50ms；命中指纹 < 16ms | 待打点 |
| 导出吞吐 | ≥ 旧版 −2% | 待打点 |
| 动效帧率 | 均 ≥55fps，无 >32ms 长帧 | 待测 |
| Pro Max 对照 | 同判据 | **0.180s / 66.0MB vs 1.032s / 148.4MB** |

### 4.2 七条手段（按性价比）

1. **延迟导入**：`pro/bridge/app.py:16-17` 的注释——窗口起来之前不付 ~50MB / 0.8s；
   照抄 Ultra 的 `_get_pd` / `_init_matplotlib`（按 PID 重建）。
2. **Splash 盖启动**：Splash 期间后台静默做延迟导入（ADR-0004 §3.1）。
3. **指纹缓存**：`_PreviewRenderScheduler` 语义（`QThreadPool(2)` + LRU 100 + 指纹命中直发）。
4. **进程池边界**：导出 `ProcessPoolExecutor(initializer=_init_render_worker, max_tasks_per_child=50)`；
   子进程里 OMP/MKL/OPENBLAS 线程数置 1；取消用 `mp.Manager().Event()`。
5. **线程池**：预览 `QThreadPool(2)`；扫描线程数**设上限**（§9 C5）。
6. **数据缓存**：`DataProvider` 三级缓存（分组 LRU / 文件缓存 + mtime 失效 / raw 文件）·
   `ThreadSafeCache` 注入 · `_compute_cache_key` 统计量指纹 · `_data_fingerprint` 16 位 · `_cached_milp_solve`。
7. **向量化**：滑动窗口需量 `_calc_sliding_window_demand`（cumsum 双指针）；
   日期格式快路径（`2026-10-01` / `20261001` / Excel 序列号先试，README：实测差 100 倍）。

### 4.3 反模式（禁令）

- 不在 QML 里逐行回调 Python（列表用 model，一行一次回调是 n×）。
- **不在主线程渲染**（当前 `renderPreview` 就是反例 → §9 C1）。
- 不重算「与上次相同」的渲染（必须过指纹）。
- 不整表刷（`QAbstractListModel`）。
- 不在 UI 线程做文件扫描。
- 不每次保存整份配置（Ultra `Config` 几乎每个 set 都整文件 save() 的历史）

---

## 5. UI / 设计系统（ADR-0002 是定稿，这里是提要）

- **双主题**：`deep`（黑金发光，夜色里的仪器）· `light`（极简冰蓝玻璃，白昼的纸面）；可切；同一套 token。
- **颜色**：`bg.base/panel/raised` · `line.subtle/strong` · `text.primary/secondary/tertiary` · `accent`（金 `#E3B341` / 冰蓝 `#1F6FB2`）·
  `success/warning/danger/info`；**正文 ≥4.5:1，大字 ≥3:1**；`text.tertiary` 是下限不许再淡；
  金/蓝是「引」不是大面积底色；语义色不当装饰。数据色 `series.1..6` 只在绘图与图例里用。
- **字阶** 8 档：10.5 / 12.5 / 14.5 / 16 / 18 / 22 / 28 / 34；数字 `tabular-nums` 右对齐。
- **栅格**：间距 4 8 12 16 24 32 48（不许生值）；圆角 4/8/12/16/full；密度 compact 28 / cozy 36。
- **六态**：rest · hover · pressed · focus-visible（2px accent 环 + 2px 偏移）· disabled（opacity .45 仍 ≥3:1）· loading。
- **22 个组件** v1：Button / IconButton / Input / Select / Checkbox·Radio·Switch / SegmentedControl / Tabs /
  Slider / Tree（三态复选）/ Table（虚拟滚动）/ Card / Dialog / Drawer / Toast / Tooltip / ProgressBar /
  Spinner / Skeleton / Badge·StatusPill / EmptyState / HelpTip（对应旧 `HelpIcon`）/ DropZone（对应旧 `DropOverlay`）。
- **文案**：说人话 + 给出路；进度写具体的（「解析 12/48 个文件」）。
- **验收闸门**：对比度扫描 · 焦点 Tab 可达 · 主流程纯键盘 · 双主题各 5 张截图 · 100/125/150/175% 无破版 · reduced-motion。

### 5.1 Pro Max 的动画与交互设计原则（ADR-0004 提要 + 会诊补强）

**三条铁律**
1. 动效答三问：从哪来 / 发生了什么 / 下一步去哪；答不出删。
2. 只动 `transform` 与 `opacity`（合成器只扛这两个）；不改 `width/height/x/y` 的逐帧补间。
3. 60fps 底线（均 ≥55，无 >32ms 长帧）；`reduced-motion` 全归零（关动画不关反馈）。

**编排**：启动（Splash 0→1.2s：底线→楼线→版本号→主窗首屏 stagger）·
三种转场（Blueprint 空闲→处理；映射进度 FLIP；结果揭幕 stagger + count-up + 描线）· 微交互（按压 -1px、hover 描边、
focus 环 120ms 淡入、拖拽抬起 scale 1.02、Toast 右上 320ms）。

**旧 13 个动效组件的去向**：RippleButton→Button 的 ripple 态（MultiEffect+ShaderEffect）；
GlowProgressBar+HslAnimator→ProgressBar 的 glow 变体（仅 deep）；ParticleOverlay/WindowAnimator→
只在「首启」与「分析完成」两刻用（`enabled:false` 穿透，不常驻）；Toast/ToastManager→lgui Toast（≤3 条）；
Anim→QML `NumberAnimation`/`SpringAnimation`/`Behavior`；AnimatedDialog→lgui Dialog 进出（dur-3）；
SplashAnimation→§3.1 启动编排；BlueprintTransition → 蓝图转场；MappingProgressTransition → 映射进度转场；
TourOverlay → 首启 3 步引导；DataBus / WorkflowOrchestrator → 删，改 QML 信号。

**交互**：键盘（Ctrl+O / Ctrl+Enter / Esc / F1 / Ctrl+1..4 高亮 / ←→ 翻组 / Ctrl+滚轮缩放）·
拖拽（整窗，2px accent 边 + 8% 淡光）· 忙碌四件套（进度+计数+ETA+取消，缺一不可）·
三模式 A/B/C 用 SegmentedControl（不可用时禁用 + Tooltip 说明缺什么）·
**诊断 13 步**：14 节点竖向进度轴，每步「标题 + 一句话结论」，gate 不过轴变黄停在那一步并给「为什么停 + 怎么补」·
数据可视只用三种动效：描线一次 / 柱条长大 / 关键指标 count-up。
**不做**：3D 旋转、粒子暴风雪、持续跳动（抖动的数字会被当成 bug）。
**降级**：`reduced-motion` 读 `SystemParametersInfo(SPI_GETCLIENTAREAANIMATION)`；信息不只靠颜色；动效不阻塞操作。
**回归钉**：进出 Splash 后 `gc.isenabled()` 为真（旧版 `SplashAnimation.closeEvent` 没恢复 `gc.enable()` 的事故）。

---

## 6. 分阶段迁移路径

| 阶段 | 内容 | 出口判据 | 状态 |
|---|---|---|---|
| 0 冻结基线 | 两个 SHA-256 · `check_coverage.py` 100% · 121 验证脚本 / 126 测试存档 | 账本并集 == 1..N；SHA 锁死 | ✅ |
| 1 骨架 + 对拍 + 性能 | `lgui/` kit · `pro/` v0.1 四阶段 Runner · `pro_max/` 同骨架 | `tools/parity_pro.py` **48/48**；`tools/perf_pro.py` 过 | ✅ |
| 2 对话框迁移 | v0.2 预览 + 导出确认 + 预览图（`pro/imaging`）→ v0.3 映射（`Runner._ask_mappings`） | 48/48 不回退；QML 对话框全走通 | ✅ |
| 3 **Pro：专业分析** | `ProfessionalWindow`（5108–6683）三种 A/B/C 模式 → `ProBridge`；`ProfessionalModeDialog` / `SimulationConfigDialog` / `PVFeedbackDialog` | 新增 A13+ 锚点（容量反推/满足天数/经济性）全绿 | ⬜ 下一步 |
| 4 **Pro：策略编辑 + 模板 + ETA** | `PeriodEditDialog` / `GroupPeriodEditDialog`（30 步撤销）/ `ProvinceStrategyEditDialog` / `ChargeDischargeManagerDialog`；模板导入导出；`_sanitize_template_settings` | 时段/策略配置往返等价（读旧配置写出同形） | ⬜ |
| 5 **Pro Max：analysis/** | 先 `_units.py` → `engineer.py`（13 步）→ 接 B01；再按 B 顺序：finance/scan → milp → dispatch → demand → settlement → forecast → mpc → extensions → montecarlo → health → loadgen → optimizer → report_engine → explain | 每模块：先红后绿一个 B 锚点（B01–B10） | ⬜ |
| 6 Pro Max 屏 | 专业分析 A/B/C 三模式 · 预测 · MPC · 诊断报告 · 负荷模拟 / 园区 · 方案对比 · 诊断 13 步轴 | 对拍 48/48；ADR-0004 动效闸门 | ⬜ |
| 7 收尾 | 打包（两个 exe）· 体积 / 启动 / 内存实测 · 旧 UI 删除 · 文档 / 命名 | 全量回归 + 体积预算 | ⬜ |

**核心原则**：业务内核冻结，UI 层新建，两者通过一层薄适配器对接；**每阶段结束 121 验证脚本必须全绿**。

---

## 7. 业务等价对拍方案

### 7.1 Pro 的 12 锚点（以 `tools/parity_pro.py` 实现为准；⚠ ADR-0001 §D9 表有漂移，见 §9 C1）

| # | 锚点 | 比对方式 | 容差 |
|---|---|---|---|
| A01 | 分组摘要（asset/month/date_count/time_points/min_val/max_val） | JSON 逐键 | 精确 |
| A02 | 分组数据签名（load_array 形状 / 总 / 首末值） | tuple 序列 | 1e-9 |
| A03 | 充电空间（`compute_segmented_spaces` mode A, cap=500 的 charge 段） | 逐日数组 | 1e-9 |
| A04 | 放电空间 | 逐日数组 | 1e-9 |
| A05 | 容量反推 `calc_capacity_for_days` @ target ∈ {1,2,3} | 3 个标量 | 1e-9 |
| A06 | 满足天数 `calc_days_for_capacity` @ 100/300/500 | 3 个标量 | 精确 |
| A07 | 综合系数 DOD 0.95 × 系统效率 0.93 | 标量 | 1e-12 |
| A08 | 图片指纹 PNG 的 SHA-256（按文件名排序） | 字节 | 精确 |
| A09 | 导出文件名清单 | 有序列表 | 精确 |
| A10 | 导出文件大小 | 逐文件字节 | 精确 |
| A11 | 报告关键字段（「成功 N 张 / 失败 M 张 / 总计 K 张」） | 正则抽取 | 精确 |
| A12 | 文件数（PNG 数 + 报告数） | 计数 | 精确 |

- **4 个场景**：W1 宽表 96 点 · L1 长表 96 点 · T1 转置宽表 · A1 长表示数。
- 两侧：Fusion 侧**真跑**它的 `ProcessingThread`（三个对话框信号自动应答）；Pro 侧跑
  `pro.pipeline.headless.run_headless`（无 Qt）。
- 状态：**48/48 全绿**（`baseline/parity-pro-2026-12-24.json`，`all_ok: true`，12.4s）。

### 7.2 Pro Max 的锚点

- 继承上面 12 条 × 4 场景 = 48；当前 **44/48**（`baseline/parity-pro-max-2026-12-24.json`）。
- 剩 4 项全在 **A1 长表示数**：A01（`time_points: 96 != 95`、`min_val: -1520.0 != 16.0`）、
  A02（`shape[1]: 96 != 95`、`sum: 1520 != 3040`、`last: nan != 16`）、A08（图片 SHA 不同）、A10（103972 != 91020）。
- 根因（`pro_max/README.md:40-46`）：Ultra 的 `_convert_accumulated_to_power` 用 `diff().shift(-1)`
  口径（归到起点，96 点，首点 −1520）；core 口径 95 点。**这条路径 UI 上走不到**（长表 + `convert_accumulated`
  在 UI 恒为 False）。要完全对齐得再搬 Ultra 的 `_scan_long_chunk`。
- 再加 Ultra 独有的 **B01–B10**（ADR-0003 §D7）：B01 13 步 diagnose（1e-9/精确）· B02 scan_capacity 前 20 ·
  B03 solve_milp_capacity（1e-6）· B04 greedy_dispatch_annual · B05 optimal_dispatch_lp · B06 calc_demand ·
  B07 ForecastEngine（钉种子）· B08 calc_monthly_settlement / payback_timeline · B09 _estimate_degradation ·
  B10 _rainflow_cycle_count。**B 锚点尚未落**（analysis/ 未动工）。

### 7.3 对拍纪律

1. **对拍脚本必须真跑旧版**（Fusion 的 `ProcessingThread`；Ultra 的 `ProcessingThread`），不是人脑对照。
2. **先红后绿**：每搬一个模块，先把锚点写红（对着旧值算），再搬到绿。
3. **随机性钉种子**：`generate_load_profile`（旧 `seed=None` 用全局 `np.random`）、`ForecastEngine`、
   `run_monte_carlo`——显式传 seed；不收 seed 的写明「不纳入数值对拍，只拍结构」。
4. **容差分级**：1e-12 系数 · 1e-9 数组 · 1e-6 求解器 · 字节精确（PNG 指纹 / 文件名 / 计数）。
5. **差异必须登记**（ADR-0003 §D5 三类：可用路径等价 / 旧必崩已修 / 口径打架以文档为准并标红）。
6. **全绿才算**；差异清单必须为空（除已登记项）。

### 7.4 缺口（直说）

- Pro：`ProfessionalWindow`（三种模式）没有锚点 → 阶段 3 必须补；
- Pro Max：B01–B10 一个都没落；A1 4 项挂着；
- A08 是 PNG 字节相等：同 matplotlib 版本 + 同字体才成立——要在 `baseline/env.json` 锁版本。
- `tools/parity_pro_max.py` 的 12 锚点和 `parity_pro.py` 一样存在与 ADR 的漂移。

---

## 8. 风险清单

| # | 风险 | 证据 | 缓解 |
|---|---|---|---|
| R1 | 指纹漏字段 → 错图**不报错** | 账本不变量 4；Ultra 缺陷 17（fingerprint 不含 load_array/date_labels） | 指纹字段表写进测试：同参命中 / 改参失效；新增出图参数必须同时加指纹与测试 |
| R2 | 主线程同步渲染卡 UI | `pro/bridge/app.py:169` `renderPreview` `@Slot(..., result=str)` 里直接 `render_preview_png` | §9 C1：异步 scheduler（QThreadPool(2) + 指纹 LRU + generation token） |
| R3 | 多线程扫描踩 pandas 段错误 | Ultra 3323–3324 `_default_scan_workers` 恒返回 1（注释：单线程扫描避免 pandas 段错误）vs `runner.py:177` `workers=max(1, len(files))` | 设上限 2–4 + 压测 |
| R4 | 超时语义变了 | 旧 `_parse_and_map` 60s 超时 → 整任务中止；`ReplyChannel.ask` 默认 600.0 | 写明这是有意的「等用户」；保留可配 timeout；文档化 |
| R5 | 20 条 Ultra 缺陷修 vs 不修 | 修了改变数值（#8/#9/#20） | ADR-0003 §D5：逐条登记「旧表现 / 新表现 / 为什么」 |
| R6 | DOD 三套口径打架 | 账本 §四 12 | `analysis/_units.py` 唯一 `combined_factor()`；grep 拒散落 `*0.95` |
| R7 | 配置兼容 | ADR-0001 §D7：改键名 = 无声迁移事故 | 沿用 `services.config` 存储/键名/迁移链；新状态写入同一份配置的**新键** |
| R8 | 字体/中文排版 | 字体链缺 JetBrains Mono 回退 Consolas；中文 YaHei UI | 走 token；字体缺失有 fallback |
| R9 | 五档 DPI 破版 | 本机 175% | 100/125/150/175 截图回归 |
| R10 | QML 绑定错误编译期不报 | 旧方案 §三 | `qmlWarning` 拦截 + offscreen 冒烟，CI 算失败 |
| R11 | GC 永久被关 | Ultra 缺陷 14（`SplashAnimation.closeEvent` 不恢复 `gc.enable()`） | 回归钉：`gc.isenabled()` |
| R12 | 打包体积 / Qt Quick 依赖 | 旧方案：QML +30MB | 体积预算；PyInstaller 带 Qt Quick 模块与 qml 目录；frozen 下 `_asset_path` 等价物 |
| R13 | 进程池取消 | Ultra 缺陷 13：manager is None 回退里 `cancel_ev` 落进 `output_format` 位置参数 → TypeError | 修好；取消路径单测 |
| R14 | 内存回退 | Ultra 148MB vs Pro Max 66MB | 不回归：`perf_pro_max.py` 进 CI |
| R15 | 双轨并行 | 旧 UI 保留到收尾（旧方案 阶段 4） | 任何阶段可回退 |
| R16 | `np.seterr(all='raise')` 丢失 | Ultra L150 | 启动时设置并断言 |
| R17 | 占位零列表 | Fusion 不变量 1 | `_drop_zero_segments` 相关测试 |
| R18 | 时间分辨率统一 | Fusion 摘要 §三（np.interp，边界最近值） | 保留；加回归 |
| R19 | 模型竞赛 / 随机 | ForecastEngine、Monte Carlo | 钉 seed；只拍结构 |
| R20 | `pro_max/plot/ultra_plot.py` 长期双份绘图栈 | 96KB 保真桥 | 限期收敛（§9 C7） |

---

## 9. 对 ADR-0001..0004 的对抗性复核

### 9.1 认可（不动）

- **D1 QML + Qt Quick 6 同进程**：三个替代方案（Widgets / Web / 原生重写）逐个否掉的理由都成立（§2）。
- **D2 三层 + 冻结内核**：`core/services/plotting` 一行不改是这轮重构最大的保险。
- **D4 请求令牌**：`ReplyChannel` 的 I1/I2 把 `_dialog_handshake` 的语义从「装饰器兜底」升级成「类型化契约」，对。
- **D6 同源 PNG + `QQuickImageProvider`**：不许 QML 重画曲线——保持「图 = 表」。
- **D7 配置兼容、D8 性能预算、D9 对拍**、**ADR-0003 D2 分析包独立、D5 缺陷原则**：都认可。

### 9.2 修正单（逐条附位置）

| # | 发现 | 位置 | 建议 |
|---|---|---|---|
| C1 | ADR-0001 §D9 锚点表与 `tools/parity_pro.py` 实际锚点 **5 处漂移**：A05 的 target（ADR 写 30/60/90，代码是 1/2/3）；A08（ADR 写「预览图 PNG SHA」→ 代码是导出 PNG 指纹）；A10（ADR「导出数据表逐格 1e-9」→ 代码「导出文件大小」）；A11（ADR「月度汇总」→ 代码「报告关键字段」）；A12（ADR「报告 HTML 关键字段」→ 代码「文件数」） | `docs/adr/0001-pro-architecture.md:167-181` vs `tools/parity_pro.py:14-25` | **以代码为准回写 ADR 的表**（或补一条注明）；不可让 ADR 与脚本讲两个故事 |
| C2 | ADR-0001 §D3 地图写 `pro/pipeline/requests.py`、`pro/bridge/{files,mapping,strategy,preview,pro,export,theme}.py` —— **实际只有 `lgui/requests.py` 与 `pro/bridge/app.py`**（映射在 `runner._ask_mappings`，主题在 `app.setTheme`） | `docs/adr/0001-pro-architecture.md:82-94` vs `pro/` 目录 | 给 D3 表加「状态」列（已建/待建）；把 `requests.py` 改为 `lgui/requests.py`；`respond` 命名对齐实现（`answer` / `cancelDialog`） |
| C3 | `ReplyChannel.ask` 默认 `timeout=600.0`，旧 `_parse_and_map` 是 **60s 超时 → 整任务中止** | `lgui/requests.py:37` vs 账本 70 | 在 ADR 写明「600s = 等用户，不答算超时」；把超时值做成可配（`timeout` 参数已有）并在 UI 上给「对话框仍在等待」的状态 |
| C4 | `renderPreview` 是**主线程同步**调用 `render_preview_png`（matplotlib 出图） | `pro/bridge/app.py:169-198`；`pro/imaging/render.py:14` | 立刻回植 `_PreviewRenderScheduler` 语义：`QThreadPool(2)`、指纹 LRU 100、命中直发、`cancel_all`、有「代次」 token 防乱序；`renderPreview` 改异步（返回 requestId，图到了发 `previewReady(url)`） |
| C5 | `scan_all(workers=max(1, len(files)))` **无上限**；Ultra `_default_scan_workers` 恒为 1（「单线程扫描避免 pandas 段错误」） | `pro/pipeline/runner.py:175-178` vs `ultra-understanding.md:146`（3323–3324 行） | 设上限（如 `min(4, max(2, cpu//2))`）并做 48 文件压测；写进 ADR D8 的测法里 |
| C6 | 状态机术语漂移：ADR D5 的 `Idle → Preparing → Mapping? → Scanning → Previewing ⇄ (ExportConfirm? → Generating) → Done`，实现是 `idle/starting/mapping/scanning/preloading/preview/confirm/generating/done/failed/cancelled` | `docs/adr/0001...:121-131` vs `pro/bridge/app.py:250-261` | 以实现的枚举为准，回写 ADR 的 AppState 图（少 `preloading`、`starting`） |
| C7 | `pro_max/plot/ultra_plot.py`（96KB）是 Ultra 绘图栈原样抽出的**保真桥**，只为 A08 字节一致；长期是「两份绘图栈」 | `pro_max/README.md:32-33` · `pro_max/plot/ultra_plot.py` | 标注「临时保真桥，限期收敛」：要么把 Ultra 的差异并入 `plotting/curves`（一个来源），要么在 A08 上登记差异后删桥 |
| C8 | `pro_max/README.md:48`：预览图仍用 `plotting.curves._draw_curves_core`（未换 ultra_plot 版）——两处渲染源不一致 | `pro_max/imaging/render.py` | 统一到同一个 `_draw_curves_core` 后再上屏 |
| C9 | 工作区有 `__pycache__` 入库风险（pro/、pro_max/ 下 `.pyc`） | `pro/` `pro_max/` 目录里有 `__pycache__/*.pyc` | 确认 `.gitignore` 已覆盖 `__pycache__/`；别把 `.pyc` 提交 |
| C10 | ADR-0003 §D2 的模块表数一数**是 17 行**（CHANGELOG 里写 16 模块） | `docs/adr/0003-pro-max-architecture.md:48-66` | 统一说法（17），并加 `_units.py` 一行 |

### 9.3 会诊新增（ADR 里没有、建议补的）

1. **`tests/verify_ui_contract.py`**：offscreen 起 `QQmlApplicationEngine` → 断言无 `qmlWarning`、
   断言 `Runner` 状态序列 `starting→mapping→scanning→preloading→preview→confirm→generating→done`、
   断言 `ReplyChannel` 的 I1/I2（超时/取消/正常三路都回）。
2. **`tests/verify_pro_regressions.py`**：把 Fusion 的 40 版本修复注释 + Ultra 的 20 条缺陷 → 每条第 1 个单测。
3. **对拍补锚点 A13+（Pro 阶段 3 起）**：`ProfessionalWindow` 三模式、容量反推 `calc_capacity_for_days`、
   满足天数、经济性（NPV/IRR/payback）、模板往返（模板导入 → 导出同一个 JSON）。
4. **把 `HELP_TEXTS`（17 参数 brief/detail）与 `_translate_error` 映射表做成单一数据文件**
   （`lgui/copy_zh.py` 或 `core/texts.py`）——重构里不能重写文案。
5. **`analysis/_units.py` 先落**：唯一 `combined_factor()`、`dod` 口径、时间步长换算；
   一个 grep 规则拒绝在 `analysis/**` 散落 `0.95` / `0.93`。
6. **指纹字段的「反例测试」**：`test_fingerprint_covers_every_draw_param`——枚举 `PlotOptions` 的字段名，
   断言每个字段在 fingerprint 里出现（防止不变量 4 被破坏）。

### 9.4 待父代理拍板

1. **A1 长表示数 44/48 怎么收**：(a) 搬 Ultra 的 `_scan_long_chunk` 对齐到 48/48；(b) 登记差异、把 A1 之外的部分视为通过。
   建议 (a) 并同时记账（ADR-0003 D5「死路修好并记账」；这条路径 UI 恒不可达，可只在 headless 层对齐）。
2. **20 条缺陷中「修了会改数值」的三条（#8 #9 #20）**：是「以修后为准 + 标红差异」还是「保持旧数值」？建议按 D5.3：以文档口径为准、标红差异。
3. **`pro_max/analysis/**` 是否进 loomgrid-algos 3.x**（ADR-0003 §4 待决）。

---

## 附录 A · 首次派出（第 01 轮 · 00:37）失败记录与恢复记录（原文）

# GPT-6.3 Astra 会诊 · 第 01 轮（未完成 · 网络中断）

> 时间：2026-12-24 00:37–00:41（GMT+8）
> 状态：**失败**。子代理在第一次模型调用就断连，未产生任何内容。

## 派出配置

| 项 | 值 |
|---|---|
| 子代理 | `hana-artisan`（写权限，负责落盘） |
| 模型 | `openai/gpt-6.3-astra` |
| 思考深度 | `max` |
| 产物目标 | `notes/refactor/gpt-session-01.md`（本轮未生成） |

## 任务书（原文要点）

读三份材料并给出第一轮架构会诊：

1. `notes/refactor/fusion-understanding.md`（Fusion v2.3.40 逐行账本，9,533 行）
2. `notes/refactor/ultra-understanding.md`（Ultra v3.2.10 逐行账本，36,476 行）
3. `docs/Pro重构方案-v1.md`（2026-11-10 旧版 Pro 重构方案）

输出：架构诊断 / 技术栈选型 / 模块划分 / 性能与 UI 策略 / 分阶段迁移路径 / 业务等价对拍方案。

## 失败证据

子会话 `subagent-sessions/direct/2026-12-23T16-37-49-394Z_01a2a3c4-…jsonl` 两次 `openai-responses` 调用均为网络错误：

```
16:40:21  Connection error.: Client network socket disconnected before secure TLS connection was established (ECONNRESET)
16:41:42  Request timed out.: Connect Timeout Error (attempted address: api.openai.com:443, timeout: 10000ms)
```

## 网络诊断（2026-12-24 00:40–00:50 实测）

| 路径 | 结果 |
|---|---|
| 直连 `api.openai.com:443` | `SSLError: UNEXPECTED_EOF_WHILE_READING`（3 次重试全失败） |
| 系统代理 `127.0.0.1:7890`（FlClash，mixed-port） | 同上 |
| 代理访问 `google.com` / `github.com` | 正常（204 / 200） |
| 代理访问 `chatgpt.com` / `auth.openai.com` / `platform.openai.com` | 全部 `SSLEOFError` |
| 代理访问 `api.deepseek.com` | 401（正常连通） |

FlClash 规则：无 openai 专项规则，落到 `MATCH,CyberGuard`。CyberGuard 为 select 组。

逐节点试（FlClash GUI 手动切）：

| 节点 | 延迟测试 | google/github | api.openai.com |
|---|---:|---|---|
| 🇯🇵 日本 12（原选中） | 193 ms | 通 | SSL EOF |
| 🇯🇵 日本 13 | 183 ms | 通 | SSL EOF |
| 🇯🇵 日本 09 / 10 | 365/343 ms（缓存） | 全挂 | 全挂 |
| 🇯🇵 日本 05 | 290 ms | 时通时断 | 时断/超时 |
| 🇯🇵 日本 08 | 313 ms | 全挂 | 全挂 |
| 🇸🇬 新加坡 01 | 412 ms | 全挂 | 全挂 |
| 🇸🇬 新加坡 03 | 270 ms | 全挂 | 全挂 |

结论：**问题在出口节点到 `*.openai.com` 这一段链路**；同一节点访问其它境外站点正常。
22:39 做 key 验证时是通的（`/v1/models` 200），之后该出口对 OpenAI 断开——成因在机场侧或线路侧，
本地代理配置无改动空间。已把 FlClash 节点选回原选中项 日本 12，其它状态未动。

## 下一步

- 网络恢复后按**同一任务书**重派第 01 轮（子代理线程仍在：`subagent-1798043869257-j28alw`）。
- 复派前先跑一次连通性探针：`/v1/models` 经 `127.0.0.1:7890` 返回 200 才算可发。

---

## 恢复记录（2026-12-24 01:24–01:27）

- 01:20 探针在 30 分钟里等到一次短暂恢复（`OPENAI_OK` 401）。
- 01:24 在 FlClash 里把配置从 **CyberGuard(1)** 切到 **1778409902943（🚀 起飞）** —— 
  `api.openai.com/v1/models` 返回 401（可达，未带 key）且 google/github 也通。
  （期间试过 CyberGuard 300GB 那份：OpenAI 仍 SSL EOF / reset，不行。）
- 01:27 重派第 01 轮会诊（同 thread `subagent-1798043869257-j28alw` → task `subagent-1798046700767-red8ra`）。
- ⚠ FlClash 当前配置停在 **🚀 起飞**（原为 CyberGuard(1)）；若要恢复原配置，在 FlClash「配置」页点回 CyberGuard(1)。

---

*（本次重派于网络恢复后完成，正文见上；本附录为原文，未改一字。）*
