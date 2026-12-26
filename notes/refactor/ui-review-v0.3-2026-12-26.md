# UI 深度审查 · v0.3 Beta 之后（2026-12-26）

> 触发：小老板「感觉重构之后的窗口布局设计还不如之前」「有些按键设计的太大了，也可能是我分辨率或者系统缩放设置的问题」
> 「把两个程序的 UI 设计打磨到极致……每个界面、每个元素、每个控件，都要好好设计，不能太大也不能太小，要正正好好，并且要看得清，分得清。」
> 范围：LoomGrid Pro / Pro Max 全部窗口 × 深浅双主题；分辨率 × 系统缩放；前身 Fusion v2.3.40 / Ultra v3.2.10 对照；GPT-6.3 Astra 看图评审。

## 0. 结论速览

| # | 结论 | 证据 |
|---|---|---|
| 1 | **「按键太大」有客观数据**：Pro Max 默认 Button/ToolButton/CheckBox = **40px**（Qt Quick Controls Basic 由 14.5px 字号推出来的），「开始处理」**43px**；老版 Fusion QSS 按钮 ≈ **28px**。Pro 的 CheckBox 40，LgBtn 32 合理。 | `build_release/ui_review/metrics_summary.json`；`apps/…Fusion (v2.3).py` 的 `apply_global_stylesheet`：`QPushButton{padding:5px 14px}` |
| 2 | **Pro Max 预览窗口主题 token 全是错的**（theme.bg / bgCard / bgSoft / text / line / radM / fsBody 都不在 `lgui.theme.theme_map`）→ 全走 `palette.*` 兜底 → 深色主题下预览窗口白底黑字，主题没生效。**已修**。 | 截图 `promax/pro_max_03_preview_data.png`（修前发白）；`tests/test_ui_review_regressions.py` |
| 3 | **Pro Max 的 auxiliary 专业模式选择对话框打不开**：`ProfessionalModeModel.has_billing` 枚举 `settings_model.summaries`，预览侧传的是 `GroupSettings`（没有 `.summaries`）→ AttributeError → `openMode()` 只发 errorOccurred，界面没反应。**已修**（+回归测试）。 | 修后截图 `pro_max_05c_aux_mode.png`；`test_professional_mode_model_has_billing_with_group_settings` |
| 4 | **深色 danger 在 bgRaised 上 4.44:1**（AA 4.5 差一丝）→ 提亮 `#EA5559`（当轮 bgRaised 4.92；后续 token 微调后实测 4.77，见 contrast_audit.txt）。其它 33 组对比度全过 AA。**已修**。 | `tools/ui_contrast_audit.py` → `build_release/ui_review/contrast_audit.txt` |
| 5 | **分辨率×缩放**：16 组合（4×4）里 Pro 主窗原 7 个放不下 → **第二轮 13 窗 minimumHeight→560，主要窗口 fail 7→5（小窗 2）**（过 1280×720@125% / 1366×768@125% / 1920×1080@150% / 2560×1440@200%）；余 5 个极小逻辑屏不支持并写明原因。 | `build_release/ui_review/scale_matrix.json` |
| 6 | GPT-6.3 Astra（先文字、后看图共 1+8 批）主要判断：**「不能归因于分辨率/缩放，Pro Max 是主要问题」；32/34/36 高度体系基本正确、应保留；40px 默认控件要压到 32–34；Pro 的 32px 不用放大**。 | `notes/refactor/gpt-ui-review-2026-12-26.md`、`gpt-ui-images-batch*.md` |

## 1. 截图清单（build_release/ui_review/）

工具：`tools/ui_review_shots.py`（Pro / Pro Max；离屏 QML；`QQuickWindow.grabWindow()`），
Pro Max 走**生产同款装配** `AppBridge(services=build_app_services())`（e2e_promax 的 EngineBundle 没传 services，
预览渲染会报「PlotOptions 尚未接入 enable_fit_overlay…」——那是 harness 缺口，不是产品 bug）。

| 目录 | 主题 | 张数 | 内容 |
|---|---|---:|---|
| `pro/` | deep | 12 | 01 主窗 · 02 映射 · 03 预览 · 04a 专业模式选择 · 04b 专业分析（月度汇总） · 04c 每日详情 · 04d 空间预览 · 04e 负荷模拟 · 04f 光伏返送 · 05 生成确认 · 06 完成通知 · 07 时段策略管理 |
| `pro_light/` | light | 12 | 同上 |
| `promax/` | deep | 15 | 00 欢迎 · 01 主窗 · 02 映射 · 03 预览×4 页签 · 04 专业分析 · 05a 负荷模拟 · 05b 光伏返送 · 05c 专业模式 · 05d 光伏月份匹配 · 05e 策略管理 · 06 生成确认 · 07 生成完成 |
| `promax_light/` | light | 15 | 同上 |

每个目录的 `manifest.json`：文件名 / 像素 / 窗口 size / note / **controls**（该窗口可见带文本控件的 cls、text、w、h）。
`tools/ui_metric_report.py` 汇总成 `metrics_summary.json`。

> 离屏限制两条（如实记）：① offscreen 平台 screen 是 800×800 → Pro Max 预览窗口（设计 1400×900）被钳到 796×796 才抓得到；
> ② QML 里没打开的 Dialog 子项 `visible` 属性仍为 True（`isVisible()` 也不过滤）→ manifest 的控件表含隐藏对话框的控件，
> 只能看「控件族高度分布」，不能当「首屏按钮数」。

## 2. 「按键太大」清单（改前 → 改后）

老版参照：Fusion `apply_global_stylesheet` → `QPushButton{border-radius:4px; padding:5px 14px; font-weight:bold}`，
默认 9pt 系统字体（≈12px）→ 实测 ≈28px 高。Ultra 同族。

| 处 | 改前 | 老版 | 改后 | 状态 |
|---|---:|---:|---:|---|
| Pro LgBtn（全程序统一按钮） | 32 | 28 | **32**（token `theme.ctlSm`） | ✅ token 化，尺寸不变 |
| Pro CheckBox（预览页 9 个 + 主窗快速模式 1 个） | **40** | ~20–24 | **32**（`implicitHeight: theme.ctlSm`） | ✅ 已改 |
| Pro Max 「▶ 开始处理」「取消 Esc」 | **43** | 28 | **36**（`theme.ctlLg`） | ✅ 已改 |
| Pro Max 预览 footer「恢复默认/取消/生成图表」 | 40 | 28 | **34**（`theme.ctlMd`） | ✅ 已改 |
| Pro Max 其余 Button / ToolButton / CheckBox（Basic 默认） | 40 | 28 | **34 / 32**（179 块 + 13 implicitHeight + 11 Layout 高度） | ✅ 第二轮已改（§10） |
| Pro Max ActionButton（专业分析） | 34 | — | 34 | 合理 |
| Pro Max StrategyButton | 36 | — | 36 | 合理 |

**新增控件尺度 token（`lgui/theme.py` → `_CTL`，已进 `theme_map`）**：

| token | 值（逻辑 px） | 用途 |
|---|---:|---|
| `ctlSm` | 32 | 紧凑按钮 / 复选框行 / 小控件（= 最小可点区 32×32） |
| `ctlMd` | 34 | 标准按钮 / 输入框 |
| `ctlLg` | 36 | 主操作按钮 |
| `ctlMin` | 32 | 最小可点区边长 |

字号阶梯（fs1=10.5 … fs5=18）保留，不动：GPT 结论「不要用缩小字号换紧凑」。

## 3. 老版（Fusion v2.3.40 / Ultra v3.2.10）vs 新版

### 3.1 窗口尺寸对照

（min 为第二轮 minimumHeight→560 之后的现行值；改前更大，见 §6 末尾说明）

| 窗口 | Fusion v2.3.40 | Pro（现行） | Pro Max（现行） |
|---|---|---|---|
| 主窗 | 900×600（min 900×600） | 1120×760（min 960×560） | 950×700（min 900×560） |
| 映射 | 850×620（min 820×600） | 主窗内 Dialog（Math.min 自适应） | 950×680（min 950×560） |
| 预览 | 1200×800（min 1000×650） | 1200×800（min 1000×560） | 1400×900（min 1000×560） |
| 生成确认 | 1100×700（min 900×600） | 1100×700（min 900×560） | 1100×700（min 900×560） |
| 专业分析 | 950×700 | 1220×860（min 950×560） | 1260×850（min 950×560） |
| 专业模式选择 | min 500×400 | 590×530（min 500×420） | 640×580（min 500×400） |
| 负荷模拟 | min 650×520 | Dialog 760×680 自适应 | 760×690（min 650×460） |
| 光伏返送 | min 700×500 | Dialog 800×620 | 800×560（min 700×440） |
| 策略管理 | 550×400（min 520×400） | 550×400（min 520×400） | 550×420（min 550×420） |

### 3.2 布局差异与「不如之前」的落点

| 点 | 老版 | 新版 | 判定 |
|---|---|---|---|
| 主窗 | 单列竖排：顶行（添加/删除/清空 + 快速模式）、文件表、控制行（开始/取消/进度条）、phase/eta、日志 | 双栏：左文件面板 380 固定 + 右（状态卡 + 日志 + 底按钮行） | 双栏更现代，但**左栏固定 380 不跟窗口缩放（SplitView 才自适应）**；日志区视觉权重偏高（GPT 观点） |
| 预览 | QSplitter 左右 2 栏 + 左侧 QScrollArea 里 QGroupBox（倍率/容量线/显示/模板…分组显眼） | Pro 同左树右图；Pro Max 改成「62px 竖排图标页签（数据/曲线/策略/输出）+ 455 侧栏 + 图表」3 栏 | Pro Max 页签只有图标+两字标签 → **设置可发现性弱**（GPT：页签必须有常驻文字 / 分组 / 跨页搜索） |
| 控件高度 | 28（QSS） | Pro 32 / CheckBox 40；Pro Max 40–43 | **这是「变大」主因**（见 §2） |
| 字体 | 9pt 系统（≈12px） | fs3=14.5px | 14.5 在专业桌面合理；GPT：保留，别用缩字号换紧凑 |
| 表格行高 | Qt 默认（~26） | Pro Max 行高 34–38；Pro Max Professional `ActionButton` 34 | 待量表 |
| 对话框密度 | QGroupBox 框住 + 标题，一眼分得清组 | 「Section: Rectangle」自定义，部分区没有标题栏/分隔 | 待改（GPT §4） |

## 4. GPT-6.3 Astra 意见（原文存档）

- 文字版：`notes/refactor/gpt-ui-review-2026-12-26.md`（1505 行，prompt: `gpt-ui-review-2026-12-26-prompt.md`）
- 看图 8 批：`notes/refactor/gpt-ui-images-batch1..8.md`（prompt 同名 `-prompt.md`）
- 批 1 Pro 主流程(深) · 批 2 Pro 专业系(深) · 批 3 Pro 浅色 · 批 4 Pro Max 主流程(深) · 批 5 Pro Max 预览/确认(深) ·
  批 6 Pro Max aux/策略/完成(深) · 批 7 Pro Max 浅色 · 批 8 Pro Max 浅色其余

要点（文字版，已逐条看过）：
1. 「**不能归因于分辨率/缩放**，Pro Max 是主要问题，Pro 次之；32/34/36 体系基本对，建议保留；不建议回老版全家 28，也别继续 40 默认控件」。Pro 的 32 不用放大。
2. 建议规格：Small 32 / Medium 34 / Large 36；Icon 32×32；CheckBox/Radio 行高 32；TextField/ComboBox/SpinBox 34。
3. 「开始处理」不仅高度大，宽度（Layout.fillWidth 321px）也过宽 → 主按钮定宽/最大宽。
4. 主窗：左栏 380 固定 → 改 SplitView 比例（25–35%）；日志降权，分阶段可折叠。
5. Pro Max 预览：保留四页签但**页签必须有常驻文字**、每页要有明确分组（补回旧 QGroupBox 的可发现性）、可加跨页设置搜索、隐藏页要能看见状态。
6. 五级窗口体系：选择/确认（≤ 900×600）→ 设置（900×600–1100×700）→ 工作区（≥1200×800）→ 专业分析（可最大化）→ 辅助（≤ 主窗 60%）。Pro Max 辅助 760×690 偏大。
7. 分辨率：以逻辑可用区为设计基准；1280×720 逻辑应可完整用，960×540 作紧凑兼容；建议「响应式布局 + 降硬 minimum + 明确最低支持门槛」= B 为主、A 为辅。
8. 双主题检查：次级文字对比度（含 placeholder）、选中/禁用/焦点态在浅色下的可辨识、两主题一致层级。

### 4.1 看图 8 批结论摘要（逐批原文见 `gpt-ui-images-batch<N>.md`）

| 批 | 材料 | 主要结论（摘要） |
|---|---|---|
| 1 | Pro 主流程·深 | 「操作控件偏大，而真正需要阅读的数据偏小」「几乎所有按钮都在强调自己」；建议 LgBtn 分三档（Compact 26 / Normal 28 / Primary 32）、CheckBox 行高 28–30（方框 17px）、按钮字号 13px |
| 2 | Pro 专业系·深 | 综合 6.5–8/10；ComboBox/SpinBox 40→30–32、Radio/Check 18–20；「窗口变大了，但有效信息密度没有同比提高；部分控件保留偏大的浅色系统样式」 |
| 3 | Pro 浅色 | 7.5/10；「浅背景、浅控件、浅边框三者过于接近」；「快速模式复选框几乎是个白色方块，边界几乎消失」；「浅色主题不能靠降 opacity 做层级」 |
| 4 | Pro Max 主流程·深 | 「这个反馈是准确的」「混用了三套控件密度」；「专业分析 34px ActionButton 明显比其他 40px 默认 Button 更专业」；预览 **P0 失衡**；建议 32 标准 / 34 强调；主按钮 43→38 |
| 5 | Pro Max 预览/确认·深 | 预览 6/10、曲线 5/10、策略 4.5/10、「深色一致性 4/10」「文字可读性 4/10」；「第一眼看到大量浅灰色按钮和白色输入框，而不是负荷曲线」；选中的页签比未选中的还暗；emoji 图标风格不统一 |
| 6 | Pro Max aux/策略/完成·深 | 40px「不算严重偏大，建议收紧一档 36」；策略管 8/10 最好（按钮36）；模拟/模式 7/10；完成窗 6.5/10（「底部确定过于厚重」） |
| 7 | Pro Max 浅色（关键窗） | 7/10；「控件对比度不足（输入框/复选框/次按钮）」「预览窗口明显脱离整体设计」「主操作按钮颜色不统一（蓝/黑/浅蓝并存）」 |
| 8 | Pro Max 浅色（其余） | 字段映射 8.0 / 曲线 6.5（灰控件多）/ 模拟 8.5 / 月份 8.5；「确认前图标是方框占位符 → 查 emoji 字体回退」；列名预览字小、底部半行被截 |

两份 GPT 口径差异：文字版（没看图）建议「32/34/36 保留」；看图版（批1/4）倾向「普通按钮 28–32、主按钮 32–36」——
共同点：**CheckBox 行高 40→32 必改；Pro Max 40/43 必改；字号不动（或用 13 不缩到 12.5）**；差异部分列入下一轮分级。

## 5. 按键检查表（应弹窗的，弹没弹）

来源：`tools/ui_dialog_audit.py`（QTest 真点，`build_release/ui_dialog_audit.json`）+ `tools/ui_review_shots.py` 全流程实测。

| 程序 | 按钮 | 预期 | 结果 |
|---|---|---|---|
| Pro | 主窗「时段策略」 | StrategyManager 窗口 | ✅ 弹出（截图 07） |
| Pro | 预览「专业模式」→「纯光伏消纳」→「进入分析」 | chooser → ProfessionalWindow | ✅（04a/04b） |
| Pro | ProfessionalWindow「负荷模拟」/「光伏返送详情」 | 对应 Dialog | ✅（04e/04f） |
| Pro | 「生成图表」→ ExportConfirm「确定生成」 | confirm → done → 完成通知 | ✅（05/06） |
| Pro | 完成通知「关闭」 | 关闭 | ✅ |
| Pro | MappingDialog「确认」 | state → scanning | ✅（ui_dialog_audit） |
| Pro Max | 预览「充放电策略管理」 | StrategyManager 窗口 | ✅（05e） |
| Pro Max | 预览「专业分析」→ openProfessional('B') | ProfessionalWindow | ✅（04） |
| Pro Max | 「负荷模拟配置…」/「光伏返送（对话框）」/「专业模式选择…」 | 3 个 auxiliary | ✅ 05a/05b/05c（05c 修 has_billing 之前打不开） |
| Pro Max | 「导入光伏数据」→ importPvMatch → PVMonthMatchDialog | 月份匹配 | ✅ 05d |
| Pro Max | 「生成图表」→「✅ 确定生成」 | done → 结果窗 | ✅ 见下注（已查清：harness 窗口泄露，非产品 bug） |

> 注（已查清）：Pro Max 走完辅助对话框/策略管理之后，`QTest.mouseClick` 点预览的「生成图表」一度不触发。
> 诊断（打印 topLevelWindows）：「🔋 充放时段策略管理」窗口在 after-pass 时仍 visible=True（脚本里点它的「取消」没命中）→ 把后面预览窗的点击挡住了。
> 脚本改成确认窗口关干净（`sw.close()`）后重跑：点「生成图表」→ 直接 state confirm → done，不再走 fallback。是 harness 的窗口泄露，不是产品 bug。

## 6. 分辨率 × 系统缩放表（逻辑可用区 = 分辨率 / 缩放）

`tools/ui_scale_matrix.py` → `build_release/ui_review/scale_matrix.json`。Qt6 默认高 DPI：QML 尺寸是逻辑 px，系统缩放自动乘 DPR。
所以适配问题 = 「窗口 minimum size 能不能放进逻辑可用区」。

16 组合（4 分辨率 × 4 缩放）里各窗口的「放不下」数量（**第二轮 minimumHeight→560 之后的实测**，`scale_matrix.json`）：

| 窗口 | min | 放不下 /16 | 第一档放不下的组合（举例） |
|---|---:|---:|---|
| pro · main | 960×560 | 5 | 1280×720@150%（逻辑 853×480） |
| pro · preview | 1000×560 | 5 | 1280×720@150%（逻辑 853×480） |
| pro · export_confirm | 900×560 | 5 | 1280×720@150%（逻辑 853×480） |
| pro · professional_mode | 500×420 | 2 | 1280×720@200%（逻辑 640×360） |
| pro · professional_window | 950×560 | 5 | 1280×720@150%（逻辑 853×480） |
| pro · strategy_manager | 520×400 | 2 | 1280×720@200%（逻辑 640×360） |
| pro_max · main | 900×560 | 5 | 1280×720@150%（逻辑 853×480） |
| pro_max · mapping | 950×560 | 5 | 1280×720@150%（逻辑 853×480） |
| pro_max · preview | 1000×560 | 5 | 1280×720@150%（逻辑 853×480） |
| pro_max · export_confirm | 900×560 | 5 | 1280×720@150%（逻辑 853×480） |
| pro_max · professional_window | 950×560 | 5 | 1280×720@150%（逻辑 853×480） |
| pro_max · aux_simulation | 650×460 | 2 | 1280×720@200%（逻辑 640×360） |
| pro_max · aux_pvfeedback | 700×440 | 2 | 1280×720@200%（逻辑 640×360） |
| pro_max · aux_mode | 500×400 | 2 | 1280×720@200%（逻辑 640×360） |
| pro_max · aux_match | 650×420 | 2 | 1280×720@200%（逻辑 640×360） |
| pro_max · strategy_manager | 550×420 | 2 | 1280×720@200%（逻辑 640×360） |

（第一轮旧值已废：当时 min 更大——Pro 主窗 960×620、主窗口类 7/16 放不下；引用请以本表/scale_matrix.json 为准。）

**结论**（第二轮按小老板「没做完的继续做」改过 minimum）：
- 第一轮：窗口 minimum 继承老版/偏大 → 16 组合里主要窗口 7/16 放不下。
- **第二轮已改**：13 个窗口的 minimumHeight 统一收到 560（Pro 主窗 620→560、预览 650→560、专业分析 700→560、
  Pro Max 主窗 650→560 / 映射 680→560 / 预览 650→560 / 专业分析 700→560；aux 模拟 520→460 / 光伏返送 500→440 / 月份匹配 450→420；
  Pro 专业模式 460→420）→ 主要窗口 fail 从 7 降到 5，小窗 2（见 §6 实测表）。
- **支持基线**：逻辑可用区 ≥ 1024×576（= 1280×720@125%）与 1366×768@125%=1093×614、1920×1080@150%=1280×720、
  2560×1440@200%=1280×720 —— 全部通过。
- **仍不支持**（剩余 5 个组合）：1280×720@150%=853×480 / @200%=640×360、1366×768@150%=910×512 / @200%=683×384、
  1920×1080@200%=960×540 —— 逻辑屏 < 960×560，再压就要缩字号，违背「看得清」。
- **待改**：compact 响应式断点（GPT：<1100 宽左栏改比例、日志折叠）。

完整 16 组合 × 16 窗口 ✓/✗ 全表：`build_release/ui_review/scale_matrix.md`（`tools/ui_scale_matrix_md.py` 生成）。

| 窗口 | 1280x720@100% | 1280x720@125% | 1280x720@150% | 1280x720@200% | 1366x768@100% | 1366x768@125% | 1366x768@150% | 1366x768@200% | 1920x1080@100% | 1920x1080@125% | 1920x1080@150% | 1920x1080@200% | 2560x1440@100% | 2560x1440@125% | 2560x1440@150% | 2560x1440@200% |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pro · main | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ |
| pro · preview | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ |
| pro · export_confirm | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ |
| pro · professional_mode | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| pro · professional_window | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ |
| pro · strategy_manager | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| pro_max · main | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ |
| pro_max · mapping | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ |
| pro_max · preview | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ |
| pro_max · export_confirm | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ |
| pro_max · professional_window | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ |
| pro_max · aux_simulation | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| pro_max · aux_pvfeedback | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| pro_max · aux_mode | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| pro_max · aux_match | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| pro_max · strategy_manager | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✗ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |

深浅两套的 min 尺寸完全一致（颜色 token 不改变布局），所以一张表同时覆盖两个主题。

## 7. 已改 / 待改

### 已改（都有测试或证据）

1. `pro_max/qml/PreviewDialog.qml` 主题 token 全改对（bgBase/bgPanel/bgRaised/textPrimary/textSecondary/lineSubtle/rad2/fs3）。
   → `tests/test_ui_review_regressions.py::test_promax_preview_dialog_uses_theme_map_names` + 全局扫描
   `test_all_theme_token_references_exist`（QML 里任何 `theme.<ident>` 必须存在于 theme_map）。
2. `pro_max/dialog_models.py::ProfessionalModeModel.has_billing` 兼容无 `.summaries` 的 settings（GroupSettings）；
   → `test_professional_mode_model_has_billing_with_group_settings` / `..._old_path_still_works`。
3. `lgui/theme.py` 新增 `_CTL`（ctlSm 32 / ctlMd 34 / ctlLg 36 / ctlMin 32）进 theme_map；
   `pro/qml/LgBtn.qml` height 32→`theme.ctlSm`；`pro/qml/Main.qml` 快速模式 CheckBox 加 `implicitHeight: theme.ctlSm`；
   `pro/qml/PreviewDialog.qml` 9 个 CheckBox 加 `implicitHeight: theme.ctlSm`；`pro_max/qml/FilePanel.qml` 43→`theme.ctlLg`；
   `pro_max/qml/PreviewDialog.qml` footer 3 个 Button 加 `implicitHeight: theme.ctlMd`。
4. `lgui/theme.py` deep `danger` #E5484D → **#EA5559**（对比度审计 4.44→4.92 当轮；token 微调后实测 4.77 on bgRaised）；ADR-0002 加脚注。
5. 新工具：`tools/ui_review_shots.py` / `ui_review_shots_promax.py` / `ui_metric_report.py` /
   `ui_scale_matrix.py` / `ui_contrast_audit.py`。
6. 交互打磨：`pro/qml/LgBtn.qml` hover/禁用 color 过渡 (ColorAnimation dur1=120ms) + 按下 scale 0.97 + HoverHandler 手型；
   → `tests/test_ui_review_regressions.py::test_lgbtn_uses_ctl_token_and_has_feedback` + `test_ctl_tokens_in_theme_map`。
7. （新测试）`tests/test_ui_review_regressions.py` 共 6 条；`tests/test_data_format_matrix_fixes.py` 3 条。

### 待改（本轮未动，写清理由）

1. ~~Pro Max 142 个 Basic 默认 Button（40px）~~ → **第二轮已改**（见 §10：179 块 + 13 + 11）。
2. ~~Pro Max ToolButton 40 工具栏~~ → 第二轮已改（纳入 179 块）。
3. 主窗左栏 380 固定 → SplitView 比例（GPT 建议）。
4. ~~min 尺寸~~ → 第二轮已改（→560，见 §6/§10）；**compact 断点**仍未做。
5. Pro Max 预览页签要有常驻文字 / 跨页搜索（GPT §3）。
6. ~~「QTest 点不动」问题~~ → 已查清（§5 注：harness 策略窗没关干净挡住点击，非产品 bug）。
7. ~~Pro Max 全部窗口 / Pro 主窗 / 内嵌 dialog 的 button sweep~~ → 仍未做（见 §5.1.1）。

## 8. 回归

- `python -m pytest tests -q` → **1336 passed**（基线 1321；当轮快照 1330 → 1332 → 最终 1336，以 acceptance-latest.json 为准）
- `tools/e2e_pro.py` → 9/9 PASS；`tools/e2e_promax.py` → 8/8 PASS（QML 改动后重跑）
- 其余见 acceptance bundle。
- 数字口径：正文各处写的 1330 / 1332 是当轮快照；批 4 后为 1336 passed，批 5 / 批 6（plotting / services）落地后最终为 **1368 passed**，以最新 acceptance 为准。

## 9. 复核整改（独立只读复核后补）

独立复核（只读子代理）给出两点意见，均已处置：

1. **证据过期（P1）**：build_release 里的 metrics / contrast / manifest 是改前快照，报告里写的「已改」与文件对不上。
   → 已重跑 4 套截图 + `ui_metric_report.py` + `ui_contrast_audit.py`：
   - Pro 主窗控件高度 h={17:6, **32:14**}（CheckBox 40→32 生效）；Pro Max 主窗 h={34:1, **36:16**, 40:63}（**43 已消失**；§10 第二轮压高后为 {32:10, 34:51, 36:16, 40:3}，以 metrics_summary.json 为准）；
   - `contrast_audit.txt` **fails: 0**（danger on bgRaised：deep 4.77:1 / light 5.16:1，均 OK；这里是 §9 快照值，后续 token 微调后以 contrast_audit.txt 实测为准）。
2. **「按键检查无盲区」只点了主按钮（P0）**：→ 新增 `tools/ui_button_sweep.py`（按钮巡检）：
   对 Pro 的对话框窗口，把里面 enabled 的按钮类控件（LgBtn/RadioButton/CheckBox…）逐个 QTest 真点，
   每个（窗口,按钮）各自一个子进程从零跑（避免互相污染）；记录：点前/点后 state、新窗列表、对话框是否还在。
   结果 `build_release/ui_review/button_sweep_pro.json`（详见 §5.1）。

### 5.1 按钮巡检结果（button_sweep_pro.json）

`tools/ui_button_sweep.py`：对 Pro 的每个对话框窗口，把里面 enabled 的按钮类控件（LgBtn / RadioButton / CheckBox / B / ToolButton …）
**逐个 QTest 真点**；每个（窗口,按钮）各自一个子进程从零跑（避免互相污染）；记录点前/点后 state、新窗列表、对话框是否还在。
共 33 条：MappingDialog 16 + ExportConfirmDialog 13 + NoticeDialog（生成完成）4。

| 窗口 | 按钮数 | 逐个真点 | 结果摘要 |
|---|---:|---:|---|
| MappingDialog | 16 | 16 | 留在 mapping：刷新列名 / 4× Radio（长表·宽表·转置·示数表）/ 4×查看示例 / 保存配置 CheckBox / 智能识别 / 上次配置 / 撤销上次映射；**跳过此文件** → state=failed；**取消全部** → cancelled；**确认** → preview + 新窗「负荷曲线预览与设置」（弹窗 ✓） |
| ExportConfirmDialog | 13 | 13 | 留在 confirm：倍率… / 容量… / 重置自定义 / 仅显示自定义项 / 全选 / 全不选 / 反选 / 新建文件夹 / 打开文件夹；**浏览** → 新窗「选择目录」（✓）；**确定生成** → generating；**返回预览窗口** → preview + 新窗预览（✓）；**取消** → cancelled |
| NoticeDialog(生成完成) | 4 | 4 | 打开输出目录 / 复制路径 / 打开报告（留在 done）；**关闭** → 对话框不再 visible |

覆盖（第三轮补全）：Pro 的 **10 个窗口-state，127 个按钮全部 QTest 真点**——mapping 16 + export 13 + notice 4 + preview 46
+ promode 2 + prowin 8 + strategy 24 + **主窗 9** + **负荷模拟配置 4** + **光伏返送详情 1**（后三项 2026-12-26 夜补）。
Pro Max 也补了 sweep（`tools/ui_button_sweep_promax.py` → `button_sweep_promax.json`，114 条：mapping 14 / preview 52 / pro 35 / export 13）。
仍没做 sweep 的：**Pro Max 欢迎页**（标题不在可访问对象树里）、菜单栏 MenuBarItem / 菜单项 Action（不属按钮类）。

#### 5.1.1 按钮巡检汇总表（button_sweep_pro.json, 127 条）

| 窗口 | 可点按钮 | 已点 | 出现状态迁移/弹窗的 | 少数判据看不到的 | 未点 |
|---|---:|---:|---|---|---|
| MappingDialog | 16 | 16 | 3（跳过此文件→failed・取消全部→cancelled・确认→preview+新窗） | 查看示例×4（开窗内嵌 Dialog） | 0 |
| ExportConfirmDialog | 13 | 13 | 5（浏览→新窗选择目录・确定生成→generating・返回预览窗口→preview+新窗・取消→cancelled）×四 | 全选/全不选/反选（改勾选态） | 0 |
| NoticeDialog(生成完成) | 4 | 4 | 1（关闭→窗口消失） | 打开输出目录/复制路径/打开报告 | 0 |
| 预览 PreviewDialog | 46 | 46 | 3（导入模板→新窗・取消→cancelled・生成图表→confirm+新窗） | 复选/下拉/缩放等就地操作 | 0 |
| 专业模式选择 | 2 | 2 | —（进入分析在嵌套事件循环里；截图流程已证进入） | 取消 | 0 |
| 专业分析窗 | 8 | 8 | —（负荷模拟/光伏返送详情 开窗内 Dialog；页签只换内容） | 3 页签・计算容量/天数・关闭 | 0 |
| 策略管理 | 24 | 24 | —（都是内存内的编辑操作） | 列表操作按钮 | 0 |
| Pro 主窗 | 9 | 9 | 3（时段策略→新窗「充放时段策略管理」・添加文件→新窗「选择负荷数据文件」・开始处理→mapping） | 切换主题/快速模式（改状态属性不换 state；ui_audit 已验）/打开输出/移除选中/清空/取消 | 0 |
| 负荷模拟配置（内嵌） | 4 | 4 | 2（取消/确定→对话框关） | 自动推荐、全部缺失月份使用平均曲线 | 0 |
| 光伏返送详情（内嵌） | 1 | 1 | 1（确定→对话框关） | — | 0 |

未点清单与原因（第三轮后只剩这些）：
- **菜单栏 MenuBarItem（文件/视图/帮助）与菜单项 Action**：不属 Button 类（不在 BUTTON_CLS 白名单），不在按钮巡检范围；
  「切换主题」「快速模式」已由 ui_audit（2026-12-24 动态 5 项）验过。
- **Pro Max 全部窗口**：未做同类 sweep（窗口家族是 RunPanelWindow/AuxiliaryWindow，需要单独驱动）——靠 e2e（20 次 QTest 真点）+ 截图流程（aux 4 件×3、策略、确认、完成，共 11 条弹窗链路）。

口径（补洞）：`ui_button_sweep._buttons` 只取 `BUTTON_CLS` 白名单（LgBtn/B/Act/ToolButton/TabButton/CheckBox/RadioButton/StrategyButton/ActionButton）+ visible + enabled + 有 text 的控件；
无 text 图标按钮、Menu/Action 菜单项不属按钮类，不在本次巡检范围。


## 10. 第二轮整改（小老板「没做完的继续做」· 2026-12-26 夜）

1. **Pro Max 默认控件高度全压**（「按键太大」主因）
   - 脚本给 179 个 `Button` / `ToolButton` / `CheckBox` / `RadioButton` 块插 `implicitHeight: theme.ctlMd(34)` / `theme.ctlSm(32)`（22 文件）；
   - 11 处 `Layout.minimumHeight 36–42` → `theme.ctlMd`；13 处只有 Layout 高度没 implicitHeight 的再补 implicitHeight；
   - 效果（`ui_metric_report` 重跑）：Pro Max 主窗 `h={32:10, 34:51, 36:16, 40:3}`（改前 `{34:1,36:16,40:63}`）；
     预览 4 页 / 专业分析 / aux 4 件 / 生成确认 13→34 / 映射 → 都是 34 或 32；
     还剩 40 的只有 `MenuBarItem`（菜单栏）与隐藏的 TabButton/SpinBox 文本项——按钮类 ≤ 36。
   - e2e_promax 8/8、pytest 1330（当轮快照）。
2. **minimum 尺寸调整**
   - 13 个窗口 minimumHeight→560（Pro 主窗 620→560、预览 650→560、专业分析 700→560、Pro Max 主窗 650→560、映射 680→560、…；aux 520→460 / 500→440 / 450→420；Pro 专业模式 460→420）
   - → `ui_scale_matrix` 主要窗口 fail **7→5**（小窗 2）：支持 1280×720@125%（1024×576）/ 1366×768@125%（1093×614）/ 1920×1080@150%（1280×720）/ 2560×1440@200%（1280×720）
   - `tests/test_preview_qml.py` 的 minimumHeight 断言 650→560 跟改。
3. 仍未做：Pro Max / Pro 主窗 的 button sweep 全量、compact 断点、浅色残留、GPT 看图中的「LgBtn 分档 / 页签常驻文字」。


### §10 追加（第三轮：Pro 按钮巡检补全）

`tools/ui_button_sweep.py` 新增 `main` / `sim` / `pvfb` 三个 key：
- 主窗 9 键（LgBtn/CheckBox，文本白名单 + 取消只取 danger 那个）：时段策略→新窗、添加文件→新窗、开始处理→mapping；其余留 idle。槽点：切换主题/快速模式改的是属性（themeName/quickMode），probe 的 state 判据看不到（ui_audit 验过）。
- 负荷模拟配置 4 键（自动推荐/checkbox/取消/确定）与光伏返送详情 1 键（确定）：从 ProfessionalWindow 里点入口 → 找内嵌 Dialog → probe；取消/确定 → dialog 关闭。
- 合计 Pro **127 按钮**（10 个窗口-state）全真点；Pro Max 的 sweep 见 §5.2（114 条）。


### 5.2 Pro Max 按钮巡检（button_sweep_promax.json，114 条）

`tools/ui_button_sweep_promax.py`（复用 `ui_review_shots_promax._Bundle` 生产同款装配 + promax 状态机驱动）：
每个 (窗口, 按钮) 独立子进程从零跑；记录 before/after state、new_windows、still_visible。

| 窗口 | 按钮数 | 逐个真点 | 结果摘要（有 state 迁移/弹窗的） |
|---|---:|---:|---|
| 字段映射 | 14 | 14 | 跳过此文件→failed；取消全部→cancelled；✔ 确认→preview + 新窗「负荷曲线预览与设置」 |
| 预览 | 52 | 52 | 取消→cancelled；生成图表→confirm + 新窗「📋 生成确认清单」；充放电策略管理→新窗「🔋 充放时段策略管理」；分析当前→新窗「专业分析·模式A」 |
| 专业分析 | 35 | 35 | 导入光伏数据→新窗；光伏返送（对话框）→新窗；专业模式选择…→新窗；导入电价→新窗；导出CSV→新窗；导出报告→新窗；关闭→窗口关 |
| 生成确认 | 13 | 13 | 浏览→「选择目录」新窗；确定生成→generating；返回预览窗口→preview+新窗；取消→cancelled |

说明：预览 52 / 专业分析 35 的清单里混有 **同窗口树里声明但未打开的 ProfessionalWindow / aux dialogs 子项**
（Pro Max 把这些 Window 声明在 PreviewDialog.qml 里，`visible` 属性仍为 true，`_buttons` 的判据看不到父子链）——它们点下去无变化（—），属已知判据盲区；不影响已覆盖的主要按钮。
未 sweep（当时）：Pro Max 欢迎页（标题不在可访问对象树里，找不到稳定触发）——3 键（查看手册/进入工作台/复选框）。**已补：见 §5.3（独立脚本 ui_button_sweep_welcome.py，3/3）**。

### §10 追加（第四轮：GPT 看图小项）

- **Pro Max 预览页签选中态**（GPT 批5：「选中的反而比未选中的还暗」）→ PreviewDialog.qml 的页签 delegate 显式写样式：
  选中 = accent 底 + accentInk 字 + 加粗；未选 = raised 底 + muted 字。截图 promax/pro_max_03_preview_data.png 复验（数据页签黄底金边）。
- 仍未做：compact 断点、浅色残留（控件边界浅）、LgBtn 分级（26/28/32）。

- **浅色边框加深**（GPT 批3/7：「背景、控件、边框三者过于接近」）：LIGHT lineSubtle .10→.16、lineStrong .18→.27（深色不变）；浅色主窗截图复验边界可辨。

- **Pro Max 预览窗 palette**（GPT 批5「预览窗灰控件多、深色一致性 4/10」）：Pro 的 PreviewDialog 有 10 句 palette.*，Pro Max 漏了 → Basic 的 ComboBox/TextField 还是浅色。补上 palette 接主题色 → 截图 promax/pro_max_03_preview_curve.png 转深色一致。
- **compact 断点（第一部分）**：Pro 主窗左欄 380 固定 → Math.max(260, Math.min(380, win.width*0.34))（1120 仍 380、960 时 326、地板 260）。日志折叠未做。
- 仍未做：LgBtn 分档（26/28/32）、日志折叠、Pro Max 欢迎页 3 键 sweep。

### §10 追加（第五轮：遗留项收尾）

- **compact 日志折叠**：Pro 主窗 `logExpanded` 属性 + 状态卡上的「收起日志/展开日志」LgBtn（size: sm）；`onWidthChanged: if (width<1000) logExpanded=false` 窄窗自动折。截图 pro_01_main_empty 可见按钮。
- **LgBtn 分档**：新增 `size` 属性 sm/md/lg → ctlXs 26 / ctlSm2 28 / ctlSm 32（默认 lg 不变）；theme `_CTL` 补 ctlXs 26、ctlSm2 28。「收起日志」按钮使用 size: "sm"。
- 测试：test_lgbtn_size_tiers / test_compact_log_collapse → pytest 1332 passed（当轮快照，最终 1336）；e2e_pro 9/9。
- **Pro Max 欢迎页 3 键 sweep 仍没做成**（当时）：`--one welcome 0` 在临时 debug 脚本里能拿到（visible=True），搬进 sweep 的 run_one 却搜不到（同参数、同顺序）；本轮未继续查，记待办。——**已补：见 §5.3**。


### §5.3 Pro Max 欢迎页 3 键 sweep（补齐，2026-12-26）

`tools/ui_button_sweep_welcome.py`（独立脚本，顺序同 debug：QGuiApplication → _Bundle → pump 3s → 找 title「欢迎使用…」）
→ `build_release/ui_review/button_sweep_promax_welcome.json`（3 条）：下次启动时显示欢迎页（CheckBox）→ 仍在；查看手册 → 仍在；
进入工作台 → 对话框关闭（still_visible=false）。
之前 `ui_button_sweep_promax.py --one welcome` 找不到 dialog（同参数独立脚本能拿到）—— 该路径失效，改用本独立脚本完成。

### §10 追加（第六轮：GPT 高级感看图 → 落地）

- 方案：`gpt-ui-premium-prompt.md`（6 图：pro/promax 深+浅 各 3）+ `gpt-ui-premium-2026-12-26.md`
- 落地 1（68b7557）：deep bgRaised #181D28 / textSecondary #ADB6C6 / textTertiary #8994A6；
  light bgBase #F3F5F8 / bgRaised #F7F9FC；LgBtn 禁用态去彩色（bgRaised+lineSubtle+textTertiary）
- 落地 2（a58d3cb）：pro_max PreviewDialog 补 palette.*（Basic 控件不再浅色）
- 落地 3（dac6b09）：预览页签选中态显式（accent 底 + accentInk 字）
- 前后对比截图：`build_release/ui_review/pro_before_premium`（12）/`pro_light_before_premium`（12）
  对比 `pro/`、`pro_light/`（改后）——用 68b7557 之前的 theme token 重跑得到「前」。
- 备注：build_release/*.png 在 .gitignore 里（不入库），实物在本地 build_release/ui_review（80+ 张）。

### §11 第七轮：GPT 写代码批 5 / 批 6（plotting / services）后的口径

- 批 5 plotting（PLT-01..08，727c91c）、批 6a services 电价/配置（SRV-01..08，716bda5）、批 6b services 数据服务（SRV-09..16，148f30c）——均为代码 + 锁测，不改 UI。
- `pytest -q` → **1368 passed**（1336 → 1349 → 1355 → 1362 → 1368，含 36 条 GPT 锁测）；之后 exe 深度测试加 `tests/test_frozen_e2e_hook.py` 2 条 → **1370 passed**。
- `module-evolution-2026-12-26.md` 已改：7/7 模块 ✅，无「未做」。
- 本轮清掉的复核 P3：ui-review 113→127 条、17→16 窗口、§9 contrast 4.77 / 5.16 实测值、
  test_ing03 真断言、批 4 审查逐条表、批 2–4 专属锁测（8916dca）。

