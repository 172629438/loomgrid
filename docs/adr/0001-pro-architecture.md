# ADR-0001 · Pro 架构：内核不动，表现层重写

| 项 | 值 |
|---|---|
| 状态 | 已定稿 · 经 GPT 会诊复核 |
| 日期 | 2026-12-24 |
| 替代 | `apps/负荷曲线批量生成工具 Pro 融合版 (v2.3).py`（Fusion v2.3.40，9,533 行，SHA-256 `19002213…c703`） |
| 产出物 | `pro/` 包（新） + `docs/adr/0002-design-system.md` |
| 输入 | `notes/refactor/fusion-understanding.md` · `docs/Pro重构方案-v1.md` · `docs/深度理解报告.md` |

> **2026-12-27 实施现状（接手先读；以下正文为 2026-12-24 历史设计，按原样保留）**
>
> - 现行主线为 Pro / Pro Max v0.4 Beta（`pro/__init__.py`、`pro_max/__init__.py` 为 `0.4.0-beta`）。Pro 入口 `python -m pro` 已接 `PreviewAppBridge` 与 `ProfessionalFlow`（`pro/app.py`）；专业分析窗口 `pro/qml/ProfessionalWindow.qml`、`ProfessionalModeDialog.qml` 与策略管理 `pro/qml/strategy/` 已落地。
> - **§D3 状态表不是当前文件清单。** 表里标“待建”的桥多数已建，实际为：`pro/bridge/app.py`、`preview_app.py`、`file_input.py`、`mapping.py`、`preview.py`、`strategy.py`、`professional.py`、`professional_flow.py`、`professional_jobs.py`、`professional_owner.py`、`export_confirm.py`、`main_window.py`、`async_task.py`、`preview_services.py`、`preview_services_native.py`（另有 `__init__.py`）。对应关系：`files.py` → `file_input.py`（`FileInputBridge`）；`pro.py` → `professional.py` + `professional_flow.py`（`ProfessionalBridge` + `ProfessionalFlow`）；`export.py` → `export_confirm.py`（`ExportConfirmBridge`）；`mapping.py` / `strategy.py` / `preview.py` 与原表同名。
> - `pro/bridge/theme.py` 未单独拆出：主题切换仍在 `AppBridge`（`themeName` / `setTheme` / `toggleTheme` / `followSystemTheme`），`ui_theme`（`system` / `light` / `deep`，默认 `system`）持久化在 `services.config`，启动时 `pro/app.py` 按保存的偏好生成 `theme_map(bridge.themeName)`。`lgui/` 目前只有主题 token（`theme.py`）、`ReplyChannel`（`requests.py`）和 `e2e_hook.py`；没有独立的 22 组件库，QML 组件仍在 `pro/qml` 与 `pro_max/qml` 各自维护。
> - `pro/qml/views/**` 没有按原路径出现；界面已拆成独立 QML 文件：`Main.qml`、`MappingDialog.qml`、`PreviewDialog.qml`、`ExportConfirmDialog.qml`、`ProfessionalWindow.qml`、`ProfessionalModeDialog.qml`、`SimulationConfigDialog.qml`、`PVFeedbackDialog.qml`、`strategy/StrategyManager.qml`、`strategy/StrategyWindow.qml` 等。`contracts.py` 仍是 `RunSpec` / `PreviewSettings` / `ExportDecision`（未建 `PreviewSpec` / `ProSpec`）。
> - 两线共享 `core/`、`services/`、`plotting/`、`algorithms/`、`lgui/`；但 `pro/` 与 `pro_max/` 各自保留 `bridge/`、`pipeline/`、`model/` 等适配层，仍有复制分叉，尚未完全收敛。本文 §D4 请求令牌、§D5 状态机与 §D6 预览同源的约束仍以代码为准。
> - 2026-12-27 已核对：Pro 主题偏好已持久化（见上），对拍 `tools/parity_pro.py` 48/48 ALL GREEN。

---

## 1. 背景（数字全部实测）

### 1.1 Fusion 的实际形状

| 层 | 行数 | 说明 |
|---|---:|---|
| `core/` | 2,690 | 空间、时段、摄取、模型、时间网格（**已经被抽出去**，Fusion 是 import 的） |
| `services/` | 3,345 | 配置、导出、容量、模拟、光伏反馈、任务、时间线、电价 |
| `plotting/` | 807 | 曲线、字体、命名 |
| `apps/…(v2.3).py` | 9,533 | **UI + 编排层**：41 个顶层节点（24 类 + 17 函数）、343 个方法 |
| `tests/` | 21,920（126 文件） | 现有回归 |

三个上帝类：`PreviewDialog` 1,602 行 · `ProfessionalWindow` 1,576 行 · `MainWindow` 1,224 行。
三个巨型构造函数：`PreviewDialog._init_ui` 421 行 · `ProfessionalWindow._init_ui` 349 行 · `MappingDialog._init_ui` 200 行。

### 1.2 所以重写的对象不是「算法」，是「表现 + 编排」

- 业务层（core/services/plotting）已被 40 个版本验证，**动它等于把可信度归零**。
- 痛苦集中在：用代码 `addWidget` 摆界面（4,916 行含 Qt 调用的 UI 代码）、
  线程↔UI 的五次对话框握手（`_dialog_handshake`）、25+ 字段的 `dict` 口口相传、
  QSS + QPalette 两套主题打补丁。

### 1.3 约束（硬）

1. **业务等价**：同一输入，数值与 Fusion v2.3.40 逐项一致（有对拍，见 §D9）。
2. **不引 Chromium**：小老板明确否过 Web 壳（「web 不好看」）。单渲染管线。
3. **不得劣于旧版**：启动、内存、预览首帧、导出吞吐（判据见 §D8）。
4. **配置兼容**：沿用现有 `services.config` 存储与 `ui.window_state`。
5. **不偷懒不简化**：旧有功能一个不得少。

---

## 2. 决策

### D1 · 表现层：QML + Qt Quick 6（与 Python 同进程）

- 选 QML（Qt Quick / Qt Quick Controls），`QQmlApplicationEngine` 加载 `pro/qml/Main.qml`。
- Python 侧只用 `QAbstractListModel` / `QObject` 暴露属性与槽；视图用声明式绑定。
- 不选 Qt Widgets 打磨：QSS 做不到真毛玻璃、GPU 合成动画、着色器、粒子；
- 不选 Web 壳：两套视觉并排（外壳原生 + 内容网页）必然割裂——这条 2026-11-10 已否。

### D2 · 三层，两层新写、一层冻结

```
┌──────────────────────────────────────────────┐
│ views   pro/qml/**   （声明式，不含业务）        │
│         + lgui/**（组件库/主题/桥基类，两线共用）  │
│         绑定 → 信号 ↔ 槽                         │
├──────────────────────────────────────────────┤
│ bridge  pro/bridge/**  （Facade / 表现模型）      │
│         状态、格式化、把用户意图翻译成一次调用     │
├──────────────────────────────────────────────┤
│ pipeline pro/pipeline/** （后台编排：线程/请求令牌）│
├──────────────────────────────────────────────┤
│ 既有资产：core/ · services/ · plotting/         │
│           「一行不改」                           │
└──────────────────────────────────────────────┘
```

**唯一的调用方向**：`qml → bridge → pipeline → core/services/plotting`；反向只有信号。

### D3 · 目录与模块地图（Pro ↔ Fusion 的承接关系）

| Pro 模块 | 职责 | 状态（v0.3 实况） | 承接 Fusion 的旧实现（账本行号） |
|---|---|---|---|
| `pro/__main__.py` | `python -m pro` 入口 | ✅ | `main()`（9447–9529） |
| `pro/app.py` | 启动装配：frozen 判定、依赖检查、日志、字体、engine 装载 | ✅ | `_app_dir` / `_asset_path` / `_check_and_install_dependencies`（67–282） |
| `pro/contracts.py` | 数据契约：`RunSpec` + 三个 kind（v0.6.1 P-06 删除了未引用的 `PreviewSettings`/`ExportDecision`；答复为 dict） | ✅ | PreviewDialog 的 25+ 字段 `result` dict；`ExportConfirmDialog._on_accept` 返回 |
| `pro/pipeline/stages.py` | 四阶段纯函数：`auto_mapping` / `build_mappings` / `scan_all` / `default_preview_settings` | ✅ | `ProcessingThread._parse_and_map` / `_scan_and_prepare` / `_preload_data`（7284–7775） |
| `pro/pipeline/runner.py` | `Runner(QThread)`：四阶段状态机 + `_ask_mappings`（映射问答） | ✅ | `ProcessingThread` |
| `lgui/requests.py` | **请求-应答令牌** `ReplyChannel`（不在 `pro/pipeline/requests.py`） | ✅ | `_dialog_handshake`（790–860）+ `ProcessingSignals`（776） |
| `pro/pipeline/workers.py` | 进程池绘图：`run_plot_tasks` / `ManagedProcessPool` | ✅ | `_ManagedProcessPool`、`_execute_plot_tasks` |
| `pro/pipeline/cache.py` | 共享缓存（线程安全） | ✅ | `ThreadSafeCache`（890–917） |
| `pro/pipeline/headless.py` | 无 Qt 全流程（对拍用，新增） | ✅ | — |
| `pro/bridge/app.py` | `AppBridge`：状态机、文件、主题、对话框路由、`renderPreview` | ✅（files/mapping/preview/export 暂都在这一个里） | `MainWindow`（8220–9443） |
| `pro/bridge/files.py` | `FilesBridge`：拖放列表、右键菜单、去重 | ⬜ 待建 | `FileListWidget`（8002–8179）、`DropOverlay`（8182–8216） |
| `pro/bridge/mapping.py` | `MappingBridge`：列映射/编码/分隔符/表头行/自动推荐 | ⬜ 待建（映射对话在 `runner._ask_mappings` + QML `mappingDlg`） | `MappingDialog`（1680–2492）、`ColumnRefreshTask`（864） |
| `pro/bridge/strategy.py` | `StrategyBridge`：时段/策略组/省份策略管理器 | ⬜ 待建 | `PeriodEditDialog`、`GroupPeriodEditDialog`、`ProvinceStrategyEditDialog`、`ChargeDischargeManagerDialog`（942–1676） |
| `pro/bridge/preview.py` | `PreviewBridge`：分组树、每组倍率/容量线、渲染调度 | ⬜ 待建（现为 QML `previewDlg` + `renderPreview`） | `PreviewDialog`（3073–4674）+ `_PreviewRenderScheduler` |
| `pro/bridge/pro.py` | `ProBridge`：专业分析（A/B/C 模式）、模拟配置 | ⬜ 待建 | `ProfessionalWindow`（5108–6683）、`ProfessionalModeDialog`、`SimulationConfigDialog`、`PVFeedbackDialog` |
| `pro/bridge/export.py` | `ExportBridge`：确认清单、批量改倍率/容量、输出目录 | ⬜ 待建（现为 QML `exportDlg`） | `ExportConfirmDialog`（6777–7280） |
| `pro/bridge/theme.py` | `ThemeBridge`：主题切换、token 下发给 QML | ⬜（现为 `AppBridge.setTheme`） | `build_light_palette` / `build_dark_palette` / `apply_global_stylesheet`（7827–7999） |
| `pro/imaging/provider.py` + `render.py` | `QQuickImageProvider`（`image://lgpreview/<key>.png`）+ `render_preview_png` | ✅ | `_draw_curves_core` + `_PreviewRenderScheduler` 的 LRU 指纹缓存 |
| `lgui/theme.py` | 主题 token（ADR-0002） | ✅ | — |
| `lgui/**` | **共用表现层 kit**：QML 组件库 + 桥基类 + `ReplyChannel`（Pro / Pro Max 共用） | 🟡 部分：token + ReplyChannel 已建；22 组件库未建 | 现有 15 个 widget/对话框的公共外观 |
| `pro/qml/Main.qml` | 主窗 + 三个对话框（`mappingDlg` / `previewDlg` / `exportDlg` 内联） | ✅ | `MainWindow` 的 `_init_ui` |
| `pro/qml/views/**` | Home / Mapping / Preview / Professional / Export 五屏 | ⬜ 待建（现全在 Main.qml 里） | 五个对话框（`_init_ui` 手写布局共 970+ 行） |

> 状态列以 2026-12-24 v0.3 的代码实况为准（✅ 已建 / 🟡 部分 / ⬜ 待建）。
> 会诊 C2 指出的漂移已按此表回写：`pro/pipeline/requests.py` → 实际在 `lgui/requests.py`；
> 7 个 `pro/bridge/*.py` 尚未拆出（目前都在 `bridge/app.py` + `Main.qml` 里）。

> **没有 `pro/api/`**：`api/`（2,612 行 FastAPI）是另一条「服务化」路线，Pro 桌面版不依赖它；它继续留在仓库里不动。

### D4 · 交互契约：一次一单（single outstanding request）

旧实现：处理线程 `dialog_event.wait()` ↔ 主线程弹框 → `thread.set_*_result(x)` → `dialog_event.set()`；
`_dialog_handshake` 保证异常时也有 fallback 回复。

新实现（语义照抄，机制换掉）：

```
pipeline 线程                                         Qt 主线程 / QML
   │  req = channel.ask(kind, payload)   ← 阻塞等 reply
   ├─ signal dialogRequested(token, kind, payload) ──────►  打开对应弹层
   │                                                    用户作答 → bridge.answer(token, data)
   └─◄ reply 到达（或 watchdog 超时 → fallback） ◄──── reply(token, data)
```

- `token` 即 `itertools.count()` 的整数；QML 的应答入口是 `bridge.answer(token, data)`，取消是 `bridge.cancelDialog(token)`。
- **不变量 I1**：任一 `open()` 的 token 必有一份 reply（正常、异常、超时三路都汇到同一处）。——等价于旧的 `_dialog_handshake`「绝不让线程永久等」。
- **不变量 I2**：同一时刻只有一个 outstanding token；新的 `ask()` 先取消老的（`Cancelled`）。
- **超时**：`ReplyChannel.ask(timeout=600)` —— 600s 是「等用户作答」的时限（旧 `_parse_and_map` 的 60s 是 token 未设计时的权宜）；超时按 I1 返回 `{'__timeout__': True}`，由调用方决定终止。
- 取消：`Runner.cancel()` 只 set 一个 `threading.Event`（同旧 `cancel()` 的三连 set）。

### D5 · 状态机：单一 `AppState`，QML `states:` 驱动

```
idle → starting → mapping → scanning → preloading → preview → confirm → generating → done
                                                                                 ↘ failed / cancelled
```

> 以 `pro/bridge/app.py` 的 `_set_state` 字符串为准（会诊 C6：初稿漏了 `starting` / `preloading`）。

- `AppState` 是一个 `Enum`，`AppBridge.state` 是 `Property(str)`（QML 可见）。
- 旧 `_set_ui_state(idle|processing|dialog_open)` 的「按钮可用性表」→ 改写成视图里的
  `enabled: app.state === 'previewing'` 这类声明式绑定，**不再集中在一处 if/else**。
- `failed` 必带 `errorText`（沿用 `_translate_error` 的映射表）。

### D6 · 预览与图表：仍是 matplotlib 出 PNG，经 `QQuickImageProvider` 上屏

- **同源不变式**（账本第 5 条）：预览与导出都走 `plotting.curves._draw_curves_core` + `segment_weights`。
  不允许 QML 重画曲线——那会「图」和「表」两个数。
- 缓存：`_PreviewRenderScheduler` 的指纹字段**全集**必须进 `fingerprint()`：
  倍率、容量线、显示选项、颜色、线宽、图例、暗色、periods tuple（新增字段同步加）。
- 线程：`_PreviewRenderScheduler` 的语义保留（QThreadPool(2) + LRU max 100 + 指纹命中直发）。

### D7 · 配置兼容：不新开配置路径

- 直接复用 `services.config` 的存储文件、键名、迁移链（`config_migrate` 的 20 → v20 迁移在 core/services 里，不动）。
- `ui.window_state` 仍负责 geometry / splitter；Pro 新增的布局状态（如侧栏折叠）**写入同一份配置的新键**，
  不出 second config。
- 旧 Fusion 与 Pro 可并存读同一配置：改键名就是无声迁移事故。

### D8 · 性能预算（判据，不是口号）

| 指标 | 判据 | 测法 |
|---|---|---|
| 冷启动到可交互 | ≤ Fusion v2.3.40（同机，3 次中位） | 启动打点：进程起 → `Main.qml` `Component.onCompleted` |
| 空闲 RSS | ≤ 旧版 | 启动后静置 30s 读 `psutil.Process().memory_info().rss` |
| 预览首帧（W1 96 点） | ≤ 旧版 | 同一基线输入，同一参数，打点 |
| 切换组响应 | < 50 ms（命中指纹缓存时 < 16 ms） | 从点击到 `PreviewBridge.imageUrl` 变 |
| 导出吞吐 | 不低于旧版 −2% | 同一输入，计时 3 次中位 |
| 动效帧率 | 平均 ≥ 55 fps，无 > 32 ms 长帧 | QML `FrameAnimation` 打点 |

实现手段（按性价比）：延迟导入（matplotlib 首次用到才 `import`，照抄 Ultra 的 `_get_pd` / `_init_matplotlib` 做法）、
模型视图分离（`QAbstractListModel` 而非整表刷）、指纹缓存、worker 池、避免 QML 里逐行 Python 回调。

### D9 · 等价对拍（≥10 锚点，全部机器可判）

固定 4 个基线场景（`tests/_e2e_fixtures.py` 已有素材，不新造数据）：
**W1 宽表 96 点 · L1 长表 96 点 · T1 转置宽表 48 点 · A1 长表示数**。
统一参数：容量线 cap=500、DOD 0.95、系统效率 0.93，时段 4 段（谷充/峰放/平充/峰放）。

> 下表是 **`tools/parity_pro.py` 当前实现**的锚点（以代码为准；早先草稿里的 A02/A10/A11/A12 已改为这里写的定义）。

| # | 锚点 | 比对方式 | 容差 |
|---|---|---|---|
| A01 | 分组摘要（asset / month / date_count / time_points / min_val / max_val） | JSON 逐键 | 精确 |
| A02 | 数据签名（load_array 的 shape / 总和 / 首末值） | 逐键 | 1e-9 |
| A03 | 充电空间（`compute_segmented_spaces(mode A, cap=500)` 的 charge 段） | 逐段数组 | 1e-9 |
| A04 | 放电空间（同上 discharge 段） | 逐段数组 | 1e-9 |
| A05 | 容量反推（`calc_capacity_for_days` @ target ∈ {1,2,3}） | 3 个标量 | 1e-9 |
| A06 | 满足天数（`calc_days_for_capacity` @ 100/300/500） | 3 个标量 | 精确 |
| A07 | 综合系数 k = DOD 0.95 × 系统效率 0.93 | 标量 | 1e-12 |
| A08 | 导出 PNG 的 SHA-256（按文件名排序） | 字节 | 精确 |
| A09 | 导出文件名清单 | 有序列表 | 精确 |
| A10 | 导出文件大小（字节） | 逐文件 | 精确 |
| A11 | 报告 HTML 关键字段（成功 / 失败 / 总计 张数） | 正则抽取 | 精确 |
| A12 | 文件数（PNG + 报告） | 精确 | 精确 |

- 入口：`tools/parity_pro.py`：Fusion 侧**真跑它的 `ProcessingThread`**（三段信号自动应答），Pro 侧跑 `pro.pipeline.headless.run_headless`；
  输出 `baseline/parity-pro-<日期>.json`；任一锚点不过 → 退出码 1。
- 判据：**全绿**才算业务等价；截图对比只是辅助。

---

## 3. 后果

**收益**：UI 层从「4,916 行含 Qt 的代码」变成声明式视图 + 薄桥；改一个控件不用在 400 行里找位置；
材质/动效/主题有了统一 token 体系；core/services/plotting 与 126 个测试原样继续有效。

**代价**：QML 的学习与调试成本（绑定错误编译期不报，要跑起来看）；
表格类（`TableView`）自定义 delegate 比 QTableWidget 麻烦；DPI 要逐档验（本机 175%）。

**不做**：不重写 core/services/plotting；不引 Web/Chromium；不把 `api/` 拉进来；不拆 `services/`。

---

## 4. 待决（回填）

1. ~~GPT-6.3 Astra（max）第 01 轮会诊未完成（网络）~~ → **已回**：`notes/refactor/gpt-session-02.md`
   （2026-12-24 02:37，直连 /v1/responses · reasoning.effort=max · 60,864 字 · resp id resp_06483d40…）。
   会诊结论：路线认可，但「业务等价」「共享内核」「渲染管线」「性能达标」四条的定义要再收紧——待逐条对。
2. 基线场景的 W1/L1/T1/A1 用哪份样例 → 已用 `tests/_e2e_fixtures.py` 现有夹具（不新造数据）。
