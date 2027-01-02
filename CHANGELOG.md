# Changelog

本文件记录现役版本的变更。历史快照（v1.1 ~ v2.3.0、v2.29）见 [Releases](https://github.com/172629438/loomgrid/releases)。

> **编号约定（2026-12-23 起，见下）**：`site v3.2.x` = 站点 / README 迭代版本（v3.2.15 起；v3.2.11–14 为算法层版本）。`Ultra v3.2.10` / `Fusion v2.3.40` = 桌面程序版本——Ultra 的 3.2.x（v3.2.0–v3.2.10）与 site 的 3.2.x 是两套独立编号。`loomgrid-algos 3.2.5` = 算法包版本（pyproject）。

> 当前现役版本：**pro v1.0 Beta / pro max v1.0 Beta**；下方「未发布（工作树）」为在研改动。

---

## pro v1.0 Beta / pro max v1.0 Beta — 效率口径共存 + 全面深度测试 + 1.0 打包 — 2027-01-02

> 在 v0.9 Beta 之上：`pro/pro_max __version__ = 1.0.0-beta`，窗口版本 `1.0 Beta`。本版新增效率口径共存（系统效率 = RTE 默认，同时与「单次因子」旧口径共存）、高级模式 39 项参数、收尾清单 10 项口径修正、dispatch 性能优化（3.6–3.8×），并通过全量门禁与 EXE 冒烟。

### 效率口径共存（系统效率 = RTE）
- `app_settings.eff_convention` = `rte`（默认，单边 = √系统效率）/ `oneway`（旧「单次因子」，单边 = 系统效率）；`core/advanced_params.py` 新增 `EFF_CONVENTIONS` / `get_eff_convention()` / `set_eff_convention()` / `one_way_from_system()`。
- Pro `combined_factor` 与 Pro Max `services.charge_efficiency` / `discharge_efficiency`、`economics` fallback 按口径换算；Pro Max 高级模式对话框新增「系统效率口径」下拉（`effConvention` / `setEffConvention`）。

### 收尾清单（goal-00099449）
- 方案 TOU 按省（F-LOAD-01）；方案财务同口径（F-SOL-01/F-DOC-01：「{N}年收益」按 years 动态）；雨流年循环 EFC（F-ECON-05）；StorageOptimizer 四指标同一现金流（F-OPT-03）；雨流 SOC 模拟 η（F-SOCSIM-01）；系统效率统一往返（F-EFF-01）；loadsim 默认均值校准（F-LOADSIM-01）。
- 高级模式 39 项（新增 FORECAST_HORIZON_HOURS / HISTORY_DAYS / FREQ_MINUTES、DEMAND_WINDOW_MINUTES、PRO_DOD_PCT / PRO_SYS_EFF_PCT），ForecastConfig / DemandConfig / Pro defaults 接 `get_param`。
- 性能：`simulate_daily_dispatch` 39.46→10.36 ms（≈3.8×）、`greedy_dispatch_annual` 66.39→18.57 ms（≈3.6×）。

### 1.0 Beta 收尾（自驱收尾 goal）
- **verify 全集**：`python tools/baseline_scenarios.py` 重新生成 18 场景 / 19 个样例输入（xlsx 已 gitignore）后，`run_all_tests.py --core` → **PASS 106 / FAIL 0 / ENV 0 / SKIP 0**；`verify_export_preview.py` 的超长截断断言改按实现契约（单字符省略号 `…`，主体 ≤50）。
- **tools/ ruff 清理**：`ruff check tools` 51 → **0**（26 条 `--fix` + 24 条手工：lambda→def、`l`→`ln`、未用变量/导入）。
- **母版入 Git LFS**：`pro_max/solution/proposal/assets/1211_master.pptx`（136.1 MB，超 GitHub 100 MB 单文件上限）走 Git LFS（`.gitattributes`）；`.gitignore` 规则移除；`assets/README.md` 说明改为 `git lfs pull` 获取；CI pytest job checkout 加 `lfs: true`。
- **verify_sys_eff_dod.py 补第 ⑦ 段**：现行 pro / pro_max 默认 `rte`（`combined_factor(95,93)=0.95×√0.93≈0.9161`、`services.charge_efficiency=√0.93`），切 `oneway` 回旧口径 0.8835；①–⑥ 仍校验旧单文件融合版（保留）。PASS 32 / FAIL 0。

### 打包（1.0 Beta EXE）
- `tools/pack_ui_exe.py`：Pro → `LoomGrid-Pro-v1.0-beta-win64.zip`（258 MB，SHA-256 `4CEA4A0E…D1945F7`）；Pro Max → `LoomGrid-ProMax-v1.0-beta-win64.zip`（418 MB，含一键方案 1211 母版 136 MB 与 pymupdf；SHA-256 `B03067DA…57AC06D`）。
- 冻结包 `exe_deep_test.py all --with-e2e`：pro 9/9、pro_max 8/8 场景通过，出窗 / 存活 10s / WM_CLOSE / 退出码 0 全过；正式发行包 `verify_packaged_exe.py all` 通过（不含 e2e 脚本）。
- README / docs 包体：Pro 258 MB、Pro Max 418 MB（原 262 MB，因一键方案母版 pptx 136 MB + pymupdf 36 MB 进包）。

### 测试与门禁
- pytest 1814 passed / 57 subtests；mypy 238 files 0 err；ruff 全过；doc_numbers 一致；e2e_pro 9/9、e2e_promax 8/8；`run_all_tests.py --core` PASS 97 / FAIL 0。

---

## 未发布（工作树）— 收尾清单（goal-00099449 round 1–9）— 2026-12-31

- **方案 TOU 按省（F-LOAD-01）**：`solution/load_profile.build_profile(..., province=)` 按 `services.tou` 本省 TOU 分桶算 `tou_kwh`（福建保留原全年尖峰口径）；`pipeline.analyze_inputs` 透传 province；`_texts` 谷/峰段均值改按省 TOU。
- **方案财务同口径（F-SOL-01 / F-DOC-01）**：`revenue.calc_candidate` 改与 `financial_summary` 同一现金流（含 O&M、残值、同 years），params 经 enumerate/pick/sensitivity 透传；docs/export_xlsx/versions 的「10 年收益」按 years 动态（`{N}年收益`、`total10y/years`）；福建锚点 total10y 3181075.34→3088420.35、624516.71→587454.72。
- **雨流年循环（F-ECON-05）**：`_rainflow_annual_cycles` 改 EFC 正解（日 EFC = min(充,放)/(cap·dod)，年 = Σ×365/天数）；`StorageOptimizer._evaluate` 四指标统一到同一 10 年现金流（真 IRR、静态回收期、总利润；新增 simple_roi）。
- **SOC 模拟（F-SOCSIM-01）**：`extensions._simulate_soc_for_rainflow` 充放上限补 η（与 dispatch 一致）。
- **系统效率统一（F-EFF-01 决策）**：系统效率 = 往返 → 单边 sqrt；Pro `combined_factor` 用 sqrt(eff)，ProMax services charge/discharge_efficiency 默认 = sqrt(0.93)。
- **loadsim 均值校准（F-LOADSIM-01 决策）**：`generate_load_profile` 默认 `calibrate_mean=True` 使年均 = avg_power_kw；`verify_loadsim_equiv` 比对用 `calibrate_mean=False` + 新增校准段。
- **高级模式 39 项**：新增 FORECAST_HORIZON_HOURS/HISTORY_DAYS/FREQ_MINUTES、DEMAND_WINDOW_MINUTES、PRO_DOD_PCT/PRO_SYS_EFF_PCT；ForecastConfig/DemandConfig/Pro defaults 接 get_param。
- **性能**：dispatch `simulate_daily_dispatch` 39.46→10.36 ms、`greedy_dispatch_annual` 66.39→18.57 ms（≈3.6–3.8×）。
- **门禁**：pytest 1813 passed / 57 subtests；mypy 238 files 0；ruff 全过；doc_numbers 一致；e2e_pro 9/9、e2e_promax 8/8。

## 未发布（工作树）— 自驱审查修复 round 1–14 + 高级模式可自定义参数 — 2026-12-31

- **审查修复（round 1–14）**：P0 全部落地（diagnose periods 透传、联合 LP 三处、optimizer 需量/12、净需量法、rainflow 统一、runner 导出容量等）；P1 绝大多数修复：ingest 序列号日期、economics 需量电价/IRR 夹断标注/衰减几何化（只折减套利）、capacity scan_capacity 扣 O&M + degradation、sweep_capacity 铭牌容量、compare_schemes billing/平局「持平」、forecast 节假日起始日 + holidays + xgboost 递归特征、ultra_plot SVD/GMM/AHC/DTW 四处、PV MONTHLY_AVG 归一（1.266→1）、curve_fusion 整数分钟标签、curve_fit GMM NaN、ultra_ingest 斜杠日期 24:00、prev_day 跨月 24:00 归位（provider/core/ultra_scan）、tou effective_entry/ledger as_of、dispatch demand_rate 建 peak + greedy NaN、_common 时间解析 800/零点、FinanceEngine.irr 不截顶（99%→真实）、中文时段前缀（下午8:00→1200）、pareto 台数 ceil、StrategyStore 校验/重名/price_type + import_builtin 回滚、simulation_apply 跨年/不原地改/invalidate、demand._parse_time_min 范围校验、solution 文案年限/回款取财务口径、单柜容量动态化。
- **高级模式（可自定义参数）**：新增 `core/advanced_params.py`（33 项注册表：容量与推荐 / 效率 / 经济参数 / 性能与缓存 / 数据与告警 / 统计拟合 / 方案对比），`UltraAPI.get` 覆盖层 + economics/legacy/capacity_revenue/compute_cache/tariff/curve_fit/pareto 接线；Pro Max 设置「高级模式参数…」入口 + `advancedDlg`；bridge API `advancedMode/advancedParams/setAdvancedParam/resetAdvancedParam/...`；存储 `app_settings.advanced_mode/advanced_params`，关闭高级模式回落默认值。README 新增「高级模式」章节（33 项参数表）。
- **测试/门禁**：`test_deep_review_regressions.py` 14 → 47 条；pytest **1805 passed / 57 subtests**；mypy **238 files 0**；ruff 全过；doc_numbers 一致；e2e_pro 9/9、e2e_promax 8/8；qmllint StrategyStudio 403→400 警告。

## 未发布（工作树）— 全仓深度打磨 · 第七轮：无障碍余量补齐 / 长函数再拆 / performance 补测 — 2026-12-31

- **无障碍余量**：`StrategyWindow` / `WorkbenchDialogs` / `GroupPeriodEditDialog` 剩余 4 个 TextArea、3 个 LgCombo、4 个 LgTextField（含 13 个 `LgTextField` 改写后的新站点）补 `Accessible.name`；原生 `Button/CheckBox/ToolButton/TabButton` 26 处包装控件补 `Accessible.name: String(text || "").replace(/&/g, "")`。`tools/qml_a11y_scan.py`：**220 处 / 490 控件**（第一轮 179/486 → 194/490 → 220/490）；剩余 270 处（LgButton 140、LgMenuItem 127、LgCheck 34、LgRadio 5、LgSpin 1）全部已在 `qml_kit` 基件里带 `Accessible.name`。新增 6 条文案补英文（en 2659 条 0 unfinished）。
- **长函数再拆**：`algorithms/trace.py::dispatch_breakdown` 182 → 146 行，需量费块抽为 `_demand_breakdown`（43 行，返回 `(enabled, demand_cost, baseline_demand_cost, error)`，month_index 长度校验报错口径不变）；`pro_max/analysis/html_report.py::_fallback_html` 159 → 125 行，抽出 `_fallback_overview`（24 行）与 `_fallback_disclaimer`（20 行），HTML 输出原样；生产包 ≥150 行函数 30 → 28。
- **补测**：新增 `tests/test_promax_performance.py`（6 条）覆盖 `pro_max/imaging/performance.py` 的 `_performance_mask`、`_estimated_core_mask`、`_classify_gpu_names`、`_parse_wmic_names`、`limit_math_threads`、`configure_startup_performance`（覆盖率 31→34%，其余为 Windows 注册表/WMIC 实机调用）。pytest **1752 → 1758 passed**。
- **README 数字**：`algorithms/` 行数因 trace 拆分 +9 → 4,038 → **4,047**（12 模块合计 3,456 → 3,465）；`doc_numbers.py --check` 恢复「全部一致」。

---

## 未发布（工作树）— 全仓深度打磨 · 第六轮：审查后修复（mypy 扩包 / 低覆盖补测 / 无障碍 / 商务参数 / 英文审校）— 2026-12-31

- **模板占位符提示修正**：`pro/qml/preview_parts/TemplateEditor.qml` 的变量提示 `{表号} {年月} {资产} {工作表}` 改为 `plotting/naming.py` 真正替换的 `{table_no} {year_month} {asset} {sheet}`；zh/en 译文同步。
- **删除死代码** `pro_max/bridge/analysis_bridge.py`（129 语句，从未接线、仅测试引用）：删对应 5 个测试块、清 9 个 AST 节点；`pro_max/README.md`（bridge 10→9 个 .py）与 `docs/adr/0003-pro-max-architecture.md` 同步注明。
- **mypy 扩包**：`[tool.mypy] files` 新增 `lgui`、`plotting`、`pro_max/model`、`pro_max/solution` → **57 → 106 文件 0 错误**。同日再把整个 `pro` + `pro_max` 也纳入 mypy → **237 文件 0 错误**（全量预跑 146 条：49 处 `@Property`/`@Signal` 的 str 参数补 `# type: ignore[arg-type]`；其余 97 条逐文件修——`pro/model/strategy.py` 的 `Period.price_type: NotRequired[str]`、`engineer.py` 的 `report: dict[str, Any]`、`forecast.py`/`mpc.py` 的 None 收窄与回调、`professional/model.py` 的 `services.require(...)` 调用、`pro_max/analysis/*` 与三个 bridge 的变量注解、`ultra_plot.py` 的 logger/缓存类属性注解等）；修掉 43 条报错（`lgui/theme.py` `PALETTE_STYLES: dict[str, dict[str, Any]]`、`lgui/strategy_studio_bridge.py` `@Property` 的 `type: ignore`、`lgui/strategy_studio_export.py` `QImage.save(str)` + `type: ignore`（运行期传 bytes 会抛错）、`pro_max/solution/revenue.py` None 守卫、`onboarding.py`、`proposal/extra_slides.py`、`bill_pdf.py`、`province/generic.py`、`reconcile.py`、`pro_max/model/{dialog_sessions,dialog_models,strategy,ui_logic}.py`）。
- **低覆盖补测（+20 条）**：`tests/test_algo_casefile_diag_loadgen.py`（casefile 0→95%、diagnostics 8→58%、loadgen 11→61%）、`tests/test_professional_plot_preview.py`（professional_plot 8.8→97%）、`tests/test_promax_preview_queue.py`（preview_queue 30.4→92%）、`tests/test_lgui_e2e_hook.py`（e2e_hook 24.6→86%）、`tests/test_ultra_plot_tokens.py`（DesignTokens QSS）；另 `tests/test_solution_v2.py` 增商务参数用例。
- **无障碍**：40+ 个 QML 文件给 99 处输入/下拉/滑块/只读文本控件补语义化 `Accessible.name`（`tools/qml_a11y_scan.py`：80 → 179 处 / 486 控件）；`SolutionWizard` 的 13 个单行 `LgTextField` 改多行以容纳新属性；新增文案 zh/en 译文同步（en 2650 条 0 unfinished）。
- **solution 商务参数可调**：`finance_model.DEFAULT_PARAMS` 增 `emc_share_owner`(0.15) / `lease_down_rate`(0.15) / `lease_rate`(0.09) / `lease_years`(8) 并纳入 `normalize_params` 收敛（0..0.9 / 0..0.9 / 0..0.5 / 1..15 年）；`business.build_business` 未显式传 `biz` 时读 `params`（显式 `biz` 仍优先）；`SolutionWizard`「假设与接入条件」新增 4 个字段（EMC 业主分成 %、租赁首付 %EPC、租赁年租金 %EPC/年、租赁租期 (年)），`paramsObject/fillParams/resetParams` 全链路打通；弹层高度 580→650。
- **英文审校**：修 4 条真实空格缺陷（`成功 `→`Succeeded: `、`警告 `→`Warnings: `、`失败 `→`Failed: `、` 季度：`→`: `）；删 en_US.ts 遗留的 293 条 vanished 旧消息（含旧占位符提示一条）；其余 70 条首尾空格差经分类全部为英文语法所需（54 条冒号后补空格、4 条括号前空格、12 条 ` · ` 分隔符宽度），非缺陷；剩 2 条含中文为路径/文件名（`LoomGrid方案`、`.测算参数.json`），1 条换行为竖排「匹配」英文逐字换行。
- **长函数拆样 + 真 bug**：`pro_max/plot/ultra_plot.py::DesignTokens.generate_qss`（253 行）拆为 `generate_qss`(15) + `_qss_base`(97) + `_qss_widgets`(81) + `_qss_components`(73)，输出 QSS 与拆分前逐字节一致（dark 9308B / light 9322B，sha256 相同）；拆分中发现 `current_tokens/generate_qss` 依赖的 `_theme_lock`、`_current_theme`、`set_global_theme`、`get_font_metrics` 在抽取时被漏掉（一调用即 NameError），已按原 Ultra 程序补回并加测试。≥150 行生产函数 31 → 30。
- **门禁**：pytest **1752 passed**（+20）、mypy 106 files 0、ruff 全过、doc_numbers 一致、e2e_pro 9/9、e2e_promax 8/8。

---

## 未发布（工作树）— 全仓深度打磨 · 第五轮：剩余 7 个巨型 QML 全部拆分 — 2026-12-31

- **pro/qml/PreviewDialog.qml**（4309 → 1054 行）：抽出 `preview_parts/KeySurface.qml`（3184 行）与 `AssetDialog.qml`。KeySurface 内的 17 个 id 被主文件函数引用（chart / inspectionTabs / imageFlick / treeList / leftPane / selectionMenu / chartMenu / templatePopup / provinceCombo …），在 KeySurface 根上以 `property alias <name>Ref: <name>` 暴露，主文件改走 `keySurface.<name>Ref`；`importDialog` 用 `property var` 注入。
- **pro/qml/MappingDialog.qml**（3268 → 2766）：`mapping_parts/RawDialog.qml`、`NoticeDialog.qml`。
- **pro/qml/ExportConfirmDialog.qml**（3638 → 2974）：`export_parts/{MessageDialog,IssueDialog,MultDialog,BillDialog,ResetDialog,FolderNameDialog}.qml`（`table/editor/dirEdit/messageDialog` 经 property 注入）。
- **pro/qml/strategy/StrategyManager.qml**（2896 → 479）：`manager_parts/{GroupWindow,ProvWindow,TimeWindow,ManagerHome}.qml`；窗口互引用走 `ref_<id>` 属性（避免 `host: host` 式自引用），ManagerHome 内部 id（moreMenu/provinceSearch/generatorPanel）以 `property alias …Ref` 暴露并加 `id: managerHome`。
- **pro_max/qml/MappingDialog.qml**（3120 → 2488）：13 个 inline component → `mapping_dialog_parts/`（`host: root`；RoleCell 的 `fieldsTable` 经 property 传入、MatrixLine 转发）。
- **pro_max/qml/ExportConfirmDialog.qml**（1929 → 449）：5 个 → `export_confirm_parts/`（ExportConfirmPage 1318 行 + ActionButton/HeaderCell/GridCheckBox/GridCell）。
- **pro_max/qml/strategy/GroupPeriodEditDialog.qml**（1904 → 1729）：4 个 → `group_period_parts/`。
- 合计约 **9125 行** 从 7 个主文件移入各自 parts 目录；拆分后重建 i18n：zh_CN 2903 条消息 / 86 文件、en_US 2611 条译文，unfinished 均为 0。
- 测试同步：`test_ui_control_polish` 的 radius 断言与 `test_ui_polish_v06` 的 page/tab 断言改读 `_surface`（含 parts）；`test_ui_control_polish` allowlist 加 `strategy/group_period_parts/MonthCheck.qml`（CheckBox）；`test_strategy_studio_ui` 的管理器断言读主文件 + manager_parts。

---

## 未发布（工作树）— 全仓深度打磨 · 第四轮：英文译文 / 更多巨型 QML 拆分 — 2026-12-31

- **英文译文**：`translations/loomgrid_en_US.ts` 全部填上英文（2104 条去重源串，按 UI 上下文译；含换行/占位空格的片段照原样保留；XML 实体 `&amp;` 等在匹配时还原），`lrelease` 出 `loomgrid_en_US.qm`；zh/en 两边 `unfinished` 均为 0。`tools/i18n_build.py` 增 EN_TS/EN_QM 的 lrelease 与 `--check`。
- **巨型 QML 拆分（第二批，25 个 inline component）**：
  - `qml_kit/StrategyStudio.qml` → `qml_kit/studio_parts/`（SButton / Card / FieldLabel）2918 → 2871 行；
  - `pro/qml/ProfessionalWindow.qml` → `pro/qml/professional_parts/`（9 个：Caption/SmallText/Heading/SectionRule/FieldLabel/UnitText/Readout/ResultMetric/AnalysisTab）2302 → 2123；
  - `pro_max/qml/strategy/StrategyManager.qml` → `strategy/manager_parts/`（Chevron/CommandButton/GroupCells）2849 → 2595；
  - `pro_max/qml/Main.qml` → `main_parts/`（WorkButton/CommandDivider/HorizontalRule）2140 → 1974；
  - `pro_max/qml/PreviewDialog.qml` → `preview_parts/`（WorkButton/SeparatorLine/PanelTab）2360 → 2200；
  - `pro_max/qml/PreviewChart.qml` → `preview_chart_parts/`（ChartButton/ChartDivider/DetailTab）1910 → 1771；
  - `pro/qml/FileListPanel.qml` → `filelist_parts/`（FileGlyph/TableCell/ColumnGrip）1693 → 1543。
  合计移出约 **1095 行**；新 parts 文件里的相对目录 import 自动改了一层（`motion` / `strategy`）。
- **拆分后 i18n 重建**：`i18n_build.py` → zh_CN 2542 条消息 / 67 文件、en_US 2533 条译文；两 .qm 重生成，unfinished 0。
- 测试更新：`test_ui_polish_v06` 的 WorkButton 断言改指 `main_parts/WorkButton.qml`；`test_promax_ui7` 的 pressShift 文件列表同改。

---

## 未发布（工作树）— 全仓深度打磨 · 第三轮：i18n 全量 / ProfessionalWindow 拆分 / 离屏崩溃根治 — 2026-12-31

- **i18n 全量**：剩余 2960 + 61 + 2 条 QML 中文字面量全部包成 `qsTr(...)`（只跳过 `pro_max/qml/FilePanel.qml` 的 1 条对象键 `"字节": 1`）——`tools/i18n_scan.py`：3152 条 → 已包 **3151（100.0%）**。`tools/i18n_build.py` 重建 `translations/loomgrid_zh_CN.ts`（**2532 条消息 / 66 文件**）与 `loomgrid_zh_CN.qm`；新增 `translations/loomgrid_en_US.ts` 英文骨架（2531 条 unfinished，待译）。
- **巨型 QML 拆分**：`pro_max/qml/ProfessionalWindow.qml` 的 5 个 inline component 抽成 `professional_parts/{ToolAction,NumericField,ParameterGroup,StrategyNotice,MethodPanel}.qml`，统一 `property var host` 承接原 `win.` 引用，70 个调用点补 `host: win`；ProfessionalWindow **5602 → 5277 行（−325）**，离屏加载 `isError False / created True`（950×560）。
- **离屏 Qt access violation 根治**：定位为 Python 循环 GC 在 Qt 的 C++ 调用栈（`processEvents`）里回收 PySide 包装对象 → 完整套件偶发 0xC0000005。`tests/conftest.py`：会话期 `gc.disable()` + autouse fixture 在每条测试边界 `gc.collect(0)`、每 100 条一次 full `gc.collect()`；并补 `QT_QUICK_CONTROLS_STYLE=Basic`（与 app.py 一致——preview 测试改子进程隔离后主进程没人设它）。实测 **1732 passed / 95.4s**（与之前 95s 持平）。
- 测试修正：`test_round8_leftovers` 的 `text: "跟随设计系统"` 断言改为 `qsTr("跟随设计系统")`（全量 qsTr 化后文案在 qsTr 里）。

---

## 未发布（工作树）— 全仓深度打磨 · 第二轮：边界清理 — 2026-12-31

- **覆盖补测**（并入 `tests/test_app_services.py` 的 bundle，子进程执行）：`pro/bridge/preview_services.py` 0% → 88%、`pro_max/imaging/render_worker.py` 0% → 96%、`services/pipeline/headless.py` 10.3% → 97%。11 个补测：`from_environment` / `LOOMGRID_CONFIG_FACTORY` / 假 QDialog 走 `manage_strategies`·`choose_professional`·`professional_window`；`render_worker_count` / `RenderWorkerSpec` / `_init_render_worker` / `_acquire_figure` 复用 / `_process_render_in_subprocess` 成功（PNG 魔数）与 OOM·ValueError·未初始化·形状异常；headless 全流程 / 失败进 failed / highlight_flags / 给定 mappings 与 settings / 报告生成失败 / make_report=False。
- **i18n 产物**：新增 `tools/i18n_build.py`（pyside6-lupdate → 填 zh_CN identity → pyside6-lrelease）生成 `translations/loomgrid_zh_CN.ts`（116 条消息）与 `loomgrid_zh_CN.qm`（10,386 B）；`lgui/i18n.py::install_translator` 接入 `pro/app.py` 与 `pro_max/app.py`（没有 .qm 自动退回 qsTr 源文）；qml_kit 的 3 条无障碍文案（处理中/滑块/数值）也 qsTr 化。
- **无障碍 / 键盘**：新增 `tools/qml_a11y_scan.py`（盘点：470 交互控件 / 80 Accessible.name / 23 focusPolicy / 27 Keys / 38 Shortcut）与 `docs/KEYBOARD-A11Y.md`（约定 + 快捷键清单 + Tab 顺序说明）；`SolutionWizard.qml` 加 Escape Shortcut（弹层打开时交给 Popup 自己关，busy 不打断）。
- **离屏 Qt 稳定性**：`tests/test_professional_qml.py` 也改子进程隔离（原参数化 2 例合为 1 个子进程用例）；第二轮 11 条补测并入 `test_app_services.py`（子进程调用）、不新增测试项；全量测试项 1733 → 1732。**未根治**：完整套件里 `window.deleteLater(); app.processEvents()`（如 `test_promax_ui5.py:1326`）仍偶发 0xC0000005，属 conftest 已记录的既有问题（本轮同一状态放过 1732 passed 两次、也崩过）。

---

## 未发布（工作树）— 全仓深度打磨（懒加载 / 静默异常 / 覆盖 / 无障碍 / i18n / tests lint）— 2026-12-31

- **QML 懒加载**：`pro_max/qml/Main.qml` 不再启动即实例化 `SolutionWizard`（`visible:false` 的 ApplicationWindow）；改 `Loader` + `openSolutionWizard()`，首次点「储能分析 → 一键方案…」才设 source + active（QUrl('') 是 JS 真值，用 `source.toString() === ""` 判空）。删掉 `import "solution"`。perf 3 次中位：2.246→2.241s（噪声内持平）、RSS 273.7→269.9 MB（−3.8MB）；离屏探针证实启动时 active=False/item=None，点击后 item 正常、visible=True。
- **性能基线**：`tools/perf_pro_max.py` 子进程补 `solution` 上下文（之前缺它，Main.qml 加载期刷 `ReferenceError: solution is not defined` 污染测量）。3 次中位：ultra 0.891s/150.2MB、promax 2.241s/269.9MB；JSON 存 `loomgrid-audit/perf_*.json`。
- **静默异常审计**：新增 `tools/audit_silent_except.py`（AST 找 pass-only except；`--check N` 超限退出 1）。修 21 处关键路径为日志：专业桥 open / apply_pv_match / 仿真配置、主桥工具回落动作 / 关闭预览、`app_services` 诊断缓存失效、solution 管线 docx / html / 版本 / 台账、pro runner 映射超时 / 资源计划 / 快速模式偏好、两个 app.py 的启动项、主题 setter、`mute_warning` 写配置。总数 134 → 113（余下为解析回退 / 清理 best-effort）；回归测试锁 113 上限。
- **覆盖盲区补测**：并入 `tests/test_app_services.py::test_bridge_coverage_bundle`（7 个补测）—— `pro_max/bridge/analysis_bridge.py` 0% → 95%、`professional_link.py` 32.6% → 46%（`_variant` 各类型 / diagnose / sweepCapacity / generateReport / 失败与 busy / `_plot_options_dict` / `_indices`）。全量覆盖率快照见 `loomgrid-audit/cov.json`（208 文件、带 --cov 148.8s）。
- **无障碍**：qml_kit 8 个组件加 `Accessible.name`（LgButton / LgTextField / LgCheck / LgRadio / LgCombo / LgSlider / LgSpin / LgMenuItem）；LgButton 名称去 `&` 助记符 + busy 描述 + `Accessible.onPressAction`；LgCheck / LgRadio 同步 checkable / checked；离屏探针读到 8 个组件名称与勾选态。
- **i18n 基础**：新增 `tools/i18n_scan.py` 盘点 QML 中文硬编码（3152 条 / 143 文件，已包 qsTr 0 条）；`SolutionWizard.qml` 125 条全部 `qsTr(...)` 化（覆盖 4.0%），加载 / 测试仍过；其余未翻译。
- **tests lint**：`ruff check tests --fix` 修 68 条（F401/F541/E401）；剩 144 条（E402×106、E741×27、E731×8、F841×2、F401×1）；E402/E741/E731 属测试写法加 `[tool.ruff.lint.per-file-ignores] "tests/*"`，另手工修 3 条（`test_promax_ui6` noqa、`test_v041_fixes` 未用 n_days、`verify_e2e` 未用 want）；`.github/workflows/ci.yml` ruff 行加 `tests`。全量 `ruff check … tests` 通过。
- **文档**：`pro_max/README.md` 的 bridge 清单改回 10 个 `.py`（补 solution_bridge）并写全 2.0 槽位 / 属性、测试数 13+13；`doc_numbers --check` 一致。
- 回归：并入 `tests/test_architecture_contracts.py::test_repo_polish_regressions`（7 条断言：静默异常上限 113、关键路径日志 token、Main.qml 懒加载 token、qml_kit Accessible、i18n 扫描、tests ruff、perf 上下文）。
- **离屏 Qt 稳定性**：`tests/test_preview_qml.py` 的 QML 加载改独立子进程（与 `test_main_window_qml.py` 同法）；实测在完整套件里 `deleteLater()+processEvents()` 偶发 access violation（0xC0000005），同类在 `test_professional_qml.py:208` 复现，与本轮 Accessible 改动无关（撤回后仍崩），向已有文件加 1 条空测试不崩、新增测试项后易触发 → 新断言全部折成 2 条 bundle，测试项 1731 → 1733（第二轮结构调整为 1732）。
---

## 未发布（工作树）— 全仓小修 · 日期解析告警 — 2026-12-31

- `core/ingest.py`（`_parse_dates` 兜底）与 `pro_max/plot/ultra_ingest.py::_to_dt` 在未指定格式时 `pd.to_datetime(series)` 会退回逐元素 dateutil 并刷 `UserWarning: Could not infer format`；改为 `format="mixed"`（pandas 3.0 原生支持）——告警消失，解析结果一致（test_conventions / core_ingest / ultra_legacy / data_format_matrix 57 passed）。

---

---

## 未发布（工作树）— 一键方案 2.0 · 14 项功能补全 — 2026-12-31

> Pro Max「一键方案」业务线（`pro_max/solution/` + `solution_bridge.py` + `SolutionWizard.qml`），Pro 不含。

**P0 可信**
- `finance_model.py`：现金流/NPV/IRR/静态与动态回收期/LCOS/ROI（年限 5–20，默认 10 与省模型一致；10 年后保持率按第 10 年持平）；`normalize_params/apply_model_overrides` 可改折现率/运维费率/年限/残值率/EPC 单价/DOD/效率/运行天数/需量电价/电价系数；xlsx 加「现金流」sheet、PPT 加「2.7 财务指标与现金流」与现金流图。
- `reconcile.py`：电费单 vs 负荷 对账（年电量、最大需量、分时占比）+ 负荷质量（缺点/负功率点/反送）；PPT「1.11 数据校核」+ xlsx「数据校核」。
- `sensitivity.py`：4 因素单因素（电价±20%、EPC±15%、天数±10%、需量±20%）+ 三情景（保守/基准/乐观）+ Tornado 图；PPT「2.8」+ xlsx「敏感性」。
- `province/generic.py`：无省 xlsx 模板时按 `services.tou` 33 省分时政策推导通用模型（分钟加权充/放价、等效循环封顶 2.0/日、运行 300 天）；福建模板优先。
**P1 商务与工程**
- `business.py`：业主自投 / EMC 分享 / 融资租赁 三模式（业主与投资方各自的投入、首年、回本、IRR、NPV）；xlsx「商务模式」+ PPT「2.9」。
- `boq.py`：按 EPC 拆分的 8 项工程量清单（概算）+ `{项目}_工程量清单.xlsx`。
- `checklist.py`：变压器容量/场地面积/防火间距/反送/开关余量/接地电阻 6 项自动校核 + 4 项人工确认；PPT「2.10」+ xlsx「接入校核」。
- `versions.py`：每次生成自动存版本快照（`版本/时间_项目.json`），桥可列版本并对最近两版做差异表（QML「版本对比…」）。
- `demand_sim.py`：用真实 15 分钟负荷做规则化需量控制仿真（谷段充、超线放），验证「每月削 X kW」可达性（样例 5 台：11 月达 300、2 月 256 → 未完全达标）；xlsx「需量仿真」+ PPT「2.10」。
**P2 运营与引导**
- `tracking.py`：投后跟踪（基线 bill vs 实际 bill vs 预测，逐月偏差/达成率）；桥 `trackActual` + QML「投后跟踪…」。
- `portfolio.py`：项目台账（生成时自动追加/按项目更新）+ 组合汇总；桥 `portfolio` + 向导底部台账摘要。
- `docs.py`：Word《技术协议（模板）》+ 独立 HTML 方案报告（内嵌样式/图表）；+ `onboarding.py`：术语表 14 条、上手 5 步、收资清单模板 xlsx、示例数据（联星夹具）；桥 + QML「帮助 / 术语 / 收资模板…」。
- 桥：`analyzeFull(bill, load, province, outDir, shaveKw, params, site)`、`params/site` 属性、`glossary/tips/sampleFiles/writeCollectTemplate/versionList/diffVersions/compareLatestVersions/trackActual/portfolio`；QML：假设与接入条件弹层、帮助弹层、版本对比弹层、投后跟弹层、结果栏「打开清单/协议/报告」。
- 测试：新增 `tests/test_solution_v2.py`（13 条）+ 旧 solution 页数改 35；全量 **1731 passed / 57 subtests**；mypy / ruff / doc_numbers / e2e_promax 全过。

---

---

## 未发布（工作树）— 充放策略生成器 · 深度打磨 — 2026-12-31

> Pro / Pro Max 共用同一份 `services/strategy_studio` + `lgui/strategy_studio_bridge.py` + `qml_kit/StrategyStudio*.qml`。

- **重叠判定改扫描线**：`periods.detect_overlap/validate_periods` 原来只比较排序后的相邻两段，嵌套/多重叠会漏标第三行；现在按「当前最远右端点」扫，全部标出并逐对给出重叠信息。
- **MILP 最优解量化对齐逐分钟电价**：`optimize_schedule` 槽内部分功率改为挑「充电最便宜 / 放电最贵」的分钟（同价取靠前）；合并时段时「状态或电价类型变化」即拆段——结果 `price_type` 覆盖回分钟级后与求解时的电价版图完全一致。多省探针里 `profit − lpRevenue` 偏差从最多 ±3 元/日 收到 ≤0.15 元/日。
- **不等充放功率不再失真**：`optimal_dispatch_lp` 新增可选 `pmax_charge` / `pmax_discharge`（默认仍为同一 `Pmax`，旧调用不变）；策略生成器传入真实充电/放电上限后，充 5kW/放 10kW 的电池不再出现「终点 SOC 50%→19%」的假闭环（现 50.02%，收益与 LP 差 0.01 元）。
- **多日仿真截断告警**：`simulate` 原来只在第 0 天记 SOC 截断告警，后几天才截断时 `warnings` 为空（界面显示「SOC 截断 0 段」但截断电量>0）；现在任意一天都记，按分钟去重合并。
- **桥：撤销/重做恢复 dirty 标志**（撤销回已保存状态不再显示「已修改」）；**addPeriod** 先找 60 分钟空档、没有回落到 30 分钟空档、全天排满明确报错（不再默默叠在 0 点）；**compareProvince** 按当前仿真天数计算（与弹层文案「按当前仿真天数」一致）。
- **绘制画布 StrategyStudioChart.qml**：跨夜时段拖拽预览按 [start,1440]+[0,end] 两段画（此前画成 2px 宽）；跨夜块两端也可显示缩放光标（与 beginPress 的判定一致）；无时段时画布中央显示空态提示；`themeSig` 补齐全部用到的主题 token 便于换肤重绘；高亮/预览共用 `segmentsOf()`。
- 第二轮补充：**边界样式数值归一**（`copy_boundary_style`：非数字/NaN 回落默认，线宽 0.5–12、透明度 0–1、填充宽度 1–200；show_fill 接受 "true" 字符串；空颜色回落默认），避免界面空串把 NaN 带进 QPainter；**桌面导出消毒后重名加 `(2)` 序号**（「A/B」与「A:B」不再互相覆盖）；**无 ratios 的省份**（西藏：有 5–10 月时段但无浮比）`estimate_year.hasPolicy=False`，缺月 `price_map_from_tou` 回落默认五段电价（与界面「按默认五段电价估算」文案一致）；**拖拽预览重叠高亮**（`dragOverlap()` → 预览变 danger 色并在标签加「· 重叠」）；修正边界样式弹层的说明文案。
- 第三轮补充（审查）：**新建策略前未保存拦截**（`openNewPopup` 在 `st.dirty` 时提示「请先保存后再新建策略」，此前直接丢弃草稿）；**批量菜单文案随选择变化**（有勾选时「选中改为 X」，否则「全部改为 X」）；**上移/下移后清空勾选**（行下标已变）；**对比弹层给无效策略标「（无效）」红字**；**电池区补「重置」按钮**（接上原先未接线的 `resetBattery` 槽）；桥的名称类参数 None 安全（`_name_text()`：`saveBatteryPreset(None)` 不再存成名字 `None`，`createProvince/newStrategy/renameStrategy/copyStrategyTo` 同理）。
- 测试 +11：嵌套重叠、非对齐价类边界的优化量化、不等充放功率、addPeriod 空档回落/排满报错、undo dirty、compare 天数、多日 warnings、边界样式归一、桌面导出重名、部分政策 hasPolicy、名称 None 安全；`test_strategy_studio.py` 42 条、四文件合计 56 条。全量 **1718 passed / 57 subtests**；mypy / ruff / doc_numbers / e2e_promax 全过。README 的 algorithms 行数同步（dispatch 750 / periods 227 / 合计 3,456 + 4,038）。

---

## 未发布（工作树）— Pro Max「一键方案」业务线 — 2026-12-31

> Pro Max 独占，Pro 不含。

- 新增 `pro_max/solution/`：电费单 PDF（书签=账单，35 张→12 月，主表号）/ 电费汇总 xlsx 回落；负荷 xlsx 识别（明细 / 通用长表 / 宽表）；省收益模型按标签解析（`templates/储能收益测算-福建.xlsx`）；候选枚举 + 推荐（需量削减目标可调）；月度/双月/24h 曲线；1211 母版 PPTX 填充（表号、运行策略随模型）；收益测算 xlsx；项目数据 JSON。
- 新增 `pro_max/bridge/solution_bridge.py` 与 `pro_max/qml/solution/SolutionWizard.qml`；主窗「储能分析(&A) → 一键方案…」入口。
- 测试 `tests/test_solution.py`（13 条）+ 夹具 `tests/fixtures/solution/{bill.pdf,load.xlsx,bill_summary.xlsx}`；`.gitignore` 放行省模型模板与夹具。
- 动态页联动：p5 价差收益、p18 运行策略、p7–p12 表号随输入/模型变化；`项目数据.json` 记 `project_name` 与 `chosen`。
- 全量回归：1707 passed / 57 subtests；mypy / ruff / doc_numbers / e2e_promax 全过。

---

## pro v0.9 Beta / pro max v0.9 Beta — 架构收敛 + 充放策略生成器融合 + 深度测试 — 2026-12-30

> 在 v0.8 Beta 之上：`pro/pro_max __version__ = 0.9.0-beta`，窗口版本 `0.9 Beta`。本版没有新增算法口径，主要是结构重构、功能融合（充放策略生成器）与回归契约。

### 结构重构（P1–P6 路线图）
- **共享管线 `services/pipeline/`**：`stages.py` / `workers.py` / `headless.py` / `cache.py` 单一实现；`pro/pipeline/*`、`pro_max/pipeline/*` 只剩薄适配（注入各自的扫描 worker / 绘图 submit / long_parser）。Pro Max 顺带拿到扫描取消传播（`_scan_completed`）。
- **渲染单一来源（Pro Max）**：预览缩略图 `imaging/render.py` 改走 `ultra_plot._draw_curves_core` —— 预览、完整预览（render_worker）、导出、矢量导出全部走同一 Ultra 渲染栈。
- **`pro_max/model/` 归层**：`preview_model` `dialog_models` `dialog_sessions` `ui_logic` `preview_jobs` `preview_services` 六个顶层模块迁入 `pro_max/model/`。
- **`professional/actions_extended.py`**：原 `extra_actions.py` / `2` / `3` / `4` 合并为一份（按领域分节）；`analysis/ultra_legacy.py`→`legacy_symbols.py`、`analysis/ultra_ingest_extra.py`→`ingest_helpers.py`。
- **Pro Max ProfessionalWindow 拆分**：22 个自包含内联组件（Caption/ActionButton/WorkspaceTab/Metric/…）拆到 `pro_max/qml/professional_parts/`；主文件 6,160 → 5,602 行。
- **QML 单体拆分（Pro）**：`PreviewDialog.qml`（15 个内联组件 → `preview_parts/`，4,754→4,308 行）、`MappingDialog.qml`（9 → `mapping_parts/`，3,876→3,267 行）、`ExportConfirmDialog.qml`（8 → `export_parts/`，3,792→3,637 行）、`strategy/StrategyManager.qml`（17 → `strategy/manager_parts/`，3,667→2,895 行）；拆出的组件以 `property var host` 承接原 `root.`/`dlg.`/`mgr.` 引用。
- **统一按钮**：`pro/qml/LgBtn.qml` 与 `pro_max/qml/LgButton.qml` 合并为 `qml_kit/LgButton.qml`（Pro 的 variant/size/busy/hoverActive + Pro Max 的 destructive + Button.highlighted/flat 都兼容）。
- **`qml_kit/` 共享 QML 套件**：Lg* 控件 11 件 + LgButton + StrategyStudio/StrategyStudioChart 单一真源（40 个引用文件带相对 import；`pack_ui_exe` data 表带 `qml_kit`）。
- **`services/batch_policy.py`**：并行度策略（可用内存 / 超大文件 / Windows 提交内存余量）迁出 `pro`，两端 Runner 共用；two-line 之间不再互相 import。
- **预览缓存上限同源**：`PreviewImageProvider.CAPACITY = 64`；`PreviewScheduler(max_cache=None → provider.CAPACITY)`，修掉 Pro Max 的 `max_cache=100`（缓存已淘汰 URL → 空白图）。
- **架构契约测试**：`tests/test_architecture_contracts.py`（7 条）—— 两端互不 import、batch_policy 归位、qml_kit 单一真源、打包随附、缓存容量同源、共享管线、Pro Max 单一渲染源。

### 功能：充放策略生成器融合（Pro / Pro Max）
- 生成器不再独立窗口：成为策略管理器第二模式（`generatorMode` / `openGenerator` / `leaveGenerator`），Pro 挂 `app.strategy.studio`、Pro Max 挂 `strategyApi.studio`。
- 能力：拖拽改时段（30 分钟吸附/跨夜/越中线）、MILP 最优求解 `optimizeDraft`、年度收益预测 `forecastYear`（平段电价可调 + 政策月份标记）、多月仿真、策略预设/对比/跨省复制/撤销重做、导出 PNG/JPEG/SVG/PDF（背景/DPI 可调）。
- 桥与业务口径：`services/strategy_studio/`（纯逻辑）+ `lgui/strategy_studio_bridge.py`（QObject 桥）+ `lgui/strategy_studio_export.py`。

### 修复与补齐（旧版 Pro 融合版 v1.1–v2.3 特性保持）
- 回填旧版 v2.3 的「内存自适应并行度」：`windows_commit_free_gb` / `suggest_plot_workers`、`resolve_worker_plan(commit_free_gb=…)`；Pro Max Runner 接回 psutil 可用内存 + 超大文件降并行度；Pro Runner 读回 `Config.get_scan_workers/get_plot_processes`；`_translate_error` 补 BrokenProcessPool / terminated abruptly / 页面文件太小 三条译文。
- 新增 `tests/test_legacy_fusion_parity.py`（10 条）：旧版 8 个「Pro 融合版」的 4 格式摄取、映射、预览、导出确认、专业分析、策略架构、主窗、共享缓存与提交内存钳制的回归契约。
- 测试基建：`tests/conftest.py` 会话级 QApplication —— 修 PySide6 6.11 offscreen 下 QML 组件测试的偶发 0xC0000005。

### 验收（2026-12-30）
- pytest **1694 passed / 57 subtests**；mypy 52 文件 0 错；ruff 全过；`doc_numbers --check` 一致；源码 e2e Pro 9/9、Pro Max 8/8；`parity_pro` / `parity_pro_max` ALL GREEN。

---

## 架构收敛：共享 QML 套件 + 并行度策略归位 + 预览缓存上限同源 — 2026-12-30

### 结构重构（非补丁）
- **`qml_kit/` 共享 QML 组件单一真源**：两端逐字相同的 13 个 QML 文件（LgCheck / LgRadio / LgCombo / LgSpin / LgSlider / LgTextField / LgMenu / LgMenuItem / LgPopupIn / LgPopupOut / LgWindowFade + StrategyStudio + StrategyStudioChart）从 `pro/qml`、`pro_max/qml` 迁出，两边不再留副本；40 个引用文件加相对目录 import（`../../qml_kit` / `../../../qml_kit`）；`tools/pack_ui_exe.py` 的 data 表加 `('qml_kit','qml_kit')`（冻结包落 `_internal/qml_kit`）。
- **`services/batch_policy.py`**：`pro/pipeline/batch_policy.py` 迁到共享层（可用内存 / 超大文件 / Windows 提交内存并行度规划 + 映射超时 / 跳过消息），两端 Runner 共用；Pro Max 不再 import `pro`，两条产品线的唯一跨应用 import 清零。
- **预览缓存上限单一来源**：`PreviewImageProvider.CAPACITY = 64`，两端 `PreviewScheduler` 的 `max_cache` 默认改为 `None`（取 `provider.CAPACITY`）。顺带修掉 Pro Max 的硬编码 `max_cache=100`：它缓存已被 provider 淘汰的 URL → 空白图（Pro 早前已修为 64，Pro Max 漏改）。
- **新增 `tests/test_architecture_contracts.py`（5 条）**：两端互不 import；`batch_policy` 位于 services；qml_kit 单一真源 + 每个引用文件 import 路径可解析回 qml_kit；打包随附 qml_kit；预览缓存上限同源。

### 验收
- pytest **1692 passed / 57 subtests**；mypy 52 文件 0 错；ruff 全过；`doc_numbers --check` 一致；源码 e2e Pro 9/9、Pro Max 8/8。

---

## pro v0.8 Beta / pro max v0.8 Beta — 界面重做 + 四套配色 + 算法优化 — 2026-12-30

> 在 v0.7 Beta（审计修复季）之上的 UI/算法/CLI 版本：pro/pro_max `0.8.0-beta`、窗口版本 `0.8 Beta`；算法包 `loomgrid-algos 3.2.5` 未变。

### 这版改了什么
- **界面与主题**：Obsidian & Brass 深/浅双主题升级为四套完整配色（曜石黄铜 / 墨玉青 / 赤铜岩 / 冷钢蓝），每套有独立设计语言（材质渐变、圆角 4–14、过渡节奏 75–260ms、选中轨 2/3px、指示条 2/3px、主窗环境光）；所有按钮/页签/进度/Toast/面板/文件选中行接入配色化材质；Pro Max 设置顶部提供「界面配色」选择（气质标签 + 色样）；四套 × 深浅对比度全部 ≥ 4.5。
- **交互与动效（Motion 2.0）**：删除 Pro Max 旧 11 个粒子/波纹/Canvas 转场文件；窗口淡入 + 微缩放 + 单次光缝；弹层 0.985；按钮不再整颗缩放，改表面明度 + 1px 下沉 + 外扩 4px 焦点环；Toast 悬停暂停/去重/最多 3 条；设置页签单一滑动指示条 + ←/→/Home/End；页面/标签切换 140ms 淡入；进度条渐变；减弱动态全链路归零。
- **算法**：`optimal_dispatch_lp` LP 松弛优先精确加速（8760 点月度需量+变压器 2.2s / optimal=True；96 点 19.7→4.7ms）；`periods_to_price_series` 时间索引向量化（43→2.7ms）；Pro Max 需求模块去重/向量化并修复跨月基本电费漏算（各月最大需量之和）；详见下节。
- **CLI**：`tools/loomgrid_cli.py` 新增 `sweep / sensitivity / trace / npv / batch`（演示 case、容量 Pareto、tornado+Monte Carlo、账单对账、NPV 拆解、无头批量出图 + HTML 报告）。
- **文档/门禁**：README/ROADMAP/METHODOLOGY/站点首页同步 0.8；`doc_numbers --check`、mypy 43 文件、ruff 8 包保持全绿；新增 `tests/test_deep_optimization_20261230.py`（10 条）。

### 验收（2026-12-30）
- pytest **1625 passed / 57 subtests**；mypy 43 文件 0 错；ruff 全过；`doc_numbers --check` 一致；源码 e2e Pro 9/9、Pro Max 8/8；四套配色深浅实拍全无错；本机生产包启动 Pro 2.28s / Pro Max 2.53s，WM_CLOSE 退出 0。

---

## 0.8 Beta 明细 — 算法层深度优化 + CLI 扩展（2026-12-30）

### 优化
- **`optimal_dispatch_lp` LP 松弛优先精确加速**：先解 LP 松弛（MILP 最优值上界），若同一时段无同时充放/同时购售（互补条件），松弛解本身即 MILP 可行解、上界达到即最优，直接采用；有冲突才回退完整 MILP。8760 点月度需量+变压器案例 **2.2s / optimal=True**（旧全 MILP 120s 时限仍只有可行解）；96 点典型日约 **19.7ms → 4.7ms**。新增模块级 `_FORCE_MILP` 仅供测试对拍切换完整 MILP。
- **`periods_to_price_series` 时间索引向量化**：整列 `pd.to_timedelta` 替代逐标签 `pd.Timedelta`（8 成耗时）；8760 标签基准 **43ms → 2.7ms**（`tools/bench_algorithms.py`）。
- **Pro Max 需求模块去重与向量化**：`pro_max.analysis.demand.periods_to_price_series` 委托 `algorithms.periods` 单一实现（同时修 24:00 标签 `DateParseError`）；`load_array_to_series` 整块构造 DatetimeIndex（365×96 约 2.4ms）；`compare_demand` 滑窗均值由 Python 双循环改累积和向量化。

### 修正
- **跨月基本电费漏算**：`pro_max.analysis.demand.calc_demand_charge` 旧实现用全局最大需量×单价，跨月数据只算峰值最高月；改为各月最大需量之和×单价（单月数据结果不变）；`extra_actions2` 降需分析文案同步为「基本电费（各月最大需量合计）」。

### 功能扩展（`tools/loomgrid_cli.py`）
- 新增 `sweep <case>`（容量扫描 + Pareto 前沿）、`sensitivity <case>`（tornado + Monte Carlo）、`trace <case>`（调度账单逐项对账）、`npv`（NPV 逐年拆解）、`batch pro|pro_max <files...> --out DIR`（无头批量出图 + HTML 报告，实测两端各 1 张图）。

### 验收
- 新增 `tests/test_deep_optimization_20261230.py`（10 条回归）；`pytest` 与静态门禁结果见本轮报告。

---

## pro v0.7 Beta / pro max v0.7 Beta — 审计修复季：23 批修复 + 门禁扩面 — 2026-12-28

> v0.6 Beta 之后全模块深度审查（68 条：P0 2 / P1 10 / P2 56 + 约 25 条优化项）的修复版；pro/pro_max 0.7.0-beta、窗口版本 0.7 Beta；算法包 `loomgrid-algos` 3.2.5。

### 这版改了什么
- **算错数**：MILP 允许选 0 台、购电充电上界、`allow_export=False` 弃电变量、ingest/时间解析 A-04~A-06、`target_days` 口径、A-07/A-08 dispatcher 三引擎默认值对齐 `DispatchParams` 并拒绝越界初始 SOC、A-13 时间归一化、A-15 `calc_npv`/`calc_irr` keyword-only、PM-06 forecast holiday 索引、MPC 削峰、PVLIB 量纲、economics/capacity 天数口径。
- **API 边界与安全**：CORS 默认去 `null`、session TTL/上限、上传 uuid 文件名、`/simulate/apply` 数组上限、报告/CSV 原子占位、provider 锁、`/ws/progress` 进 pytest。
- **Pro / Pro Max 资源**：`batch_policy` 接线、预览预热补满 2 槽、`group_render` 去全局 `_DRAW_LOCK`、`professional.drawPreview` 后台线程渲染、`preview_scheduler` 死代码删除、`inspect` 缓存、`provider` 单飞、`compute_cache` 命中返回拷贝、wiring 诊断输入缓存。
- **电价数据**：陕西 2027 新政登记（2027-01-01 系统运行费纳入浮动）、四川 2026-11-25 征求意见稿登记（upcoming）、贵州按黔发改价格〔2023〕481 号补全 12 个月时段表、`effective_from` 按 `as_of` 选版本（报告带「电价数据截至」）、`tools/tariff_audit.py`。
- **门禁 / 工具链**：mypy 扩到 `algorithms/core/services/api`（43 文件 0 错误）、CI 依赖收敛到 `requirements-ci.txt`、`coverage_audit.py` 换 coverage.py、`verify_performance_baseline.py` 相对基线、`check_layering.py` 进 lint、新增多组回归测试（pytest **1454 passed**）。
- **算法包 3.2.5**：`calc_npv`/`calc_irr` keyword-only（调用方全部迁移）、LP 约束 COO/CSR 向量化、`pv_data` 月份精确匹配、删死代码。

### 验收（2026-12-28）
- pytest **1454 passed**（199 subtests）；`mypy` 43 文件 0 错误；`tools/doc_numbers.py --check` 全一致；GitHub CI verify success。

---

## pro v0.6 Beta / pro max v0.6 Beta — 界面打磨季：动效与交互全面升级 — 2026-12-28

> v0.5 Beta 之后的 UI 打磨版本：两线共用一套动效/交互 token；按钮六态、弹层过渡、窗口进出场、列表/标签/进度微过渡补齐；接入系统「减少动态效果」。

### 这版改了什么

**设计 token（lgui/theme.py）**
- 新增 `motionOn`（Windows `SPI_GETCLIENTAREAANIMATION`，环境变量 `LGM_MOTION=0|1` 可覆盖）、`pressShift`=1、`focusRingWidth`=2、`stagger1`=24、`stagger2`=60。
- 动画时长一律 `theme.motionOn ? … : 0`（关动画，不关反馈）。

**Pro**
- `LgBtn` 六态升级：按下 0.985 缩放 + 文字下沉 1px 回弹、hover 描边 `borderStrong`、focus 环 2px 淡入、新增 `busy` 态（居中旋转圆弧 + 文字让位）、颜色过渡跟随 `motionOn`。
- 新增 `LgPopupIn` / `LgPopupOut` 过渡组件（0.965→1 + 淡入 200ms / 淡出 120ms）。
- 13 个 Dialog 接入 enter/exit（MappingDialog 根 + rawDlg + noticeDlg、PVFeedbackDialog、SimulationConfigDialog、Main.noticeDialog、HelpIcon、FileListPanel ×2、ExportConfirmDialog.ConfirmPopup、PreviewDialog ×5）。
- 新增 `LgWindowFade`（contentItem opacity + 0.985→1 淡入 / 150ms 淡出）；主窗、PreviewDialog、ExportConfirmDialog、ProfessionalWindow、ProfessionalModeDialog 接入进场，前三者带退场后关闭。
- 主窗 `onClosing` 区分用户关窗与 Quit 广播：`AppBridge` 安装 `QEvent::Quit` 事件过滤器并暴露 `quitRequested`，Quit 广播直接放行（保住 tests/test_quit_not_vetoed.py）。
- 预览窗 `B` 按钮组加按压缩放/文字下沉/颜色过渡；检查标签下划线从中间展开（dur2）；FileListPanel 行 hover/选中底色渐变；进度条宽度平滑跟随、不确定进度遵循 reduced-motion。

**Pro Max**
- `Fx.Motion.reduceMotion` 绑定 `!theme.motionOn`。
- 新增 `LgButton`（对话框动作按钮统一组件）替换 WorkbenchDialogs（15）、RunDialogs（7）、MappingSampleDialog（6 非 checkable）里的原生 `Button`；`WorkButton`、`AuxiliaryWindow.ActionButton` 加按压缩放/文字下沉/颜色过渡。
- Dialog enter/exit：WorkbenchDialogs.Modal、MappingSampleDialog、RunDialogs、RunPanelWindow.messageBox、ExportConfirmDialog ×3、MappingDialog、ProfessionalWindow ×4、PreviewPopups.FluentDialog、StrategyWindow.messageDialog。
- 窗口动画：RunPanelWindow（present/dismiss）、AuxiliaryWindow、PreviewDialog（showPreview / closeFromBridge）、ProfessionalWindow 进场；PreviewDialog 退场后 hide 并清理会话。
- PreviewDialog PanelTab 下划线展开 + 文字颜色过渡；FilePanel 行 hover/选中底色渐变。

### 验收（2026-12-28）
- pytest **1475 passed**（含新增 tests/test_ui_polish_v06.py 8 条）；e2e_pro 9/9、e2e_promax 8/8；ui_review_shots 两线无错；ci_local 11/11。
- 版本号 0.6.0-beta / 窗口 0.6 Beta；release_hints PROD=pro-v0.6-beta、PREV=pro-v0.5-beta。

---

## pro v0.5 Beta / pro max v0.5 Beta — 维护季：数值修复 + 单源配置 + 门禁收口 — 2026-12-28

> v0.4 Beta 之后的维护版本：收编 2026-12-27 工作树的 62 文件修复，并追加 v0.5 增补修复（见下）。
> 验收：pytest **1467 passed**（199 subtests）；`tools/ci_local.py` **11/11**；`tools/run_all_tests.py --core` **PASS 99 / FAIL 0 / ENV 7**；`tools/parity_pro.py` 与 `tools/parity_pro_max.py` 均 **48/48**；`tests/verify_accuracy.py` 18/18；`e2e_pro.py` 9/9、`e2e_promax.py` 8/8。
>
> 冻结包（`python tools/exe_deep_test.py all --with-e2e`）：Pro 启动 2.69s / 250.3 MB / WM_CLOSE exit 0 / 包内 e2e **9/9**（40.0s）；Pro Max 启动 2.92s / 301.0 MB / exit 0 / 包内 e2e **8/8**（42.1s）。
> zip：Pro `LoomGrid-Pro-v0.5-beta-win64.zip` 263,277,446 B（251.1 MB，4019 文件，SHA-256 `00825c016c68d05c172b51c79b1e0ce8a818feff92530f321eccd660ba9e975e`）；Pro Max `LoomGrid-ProMax-v0.5-beta-win64.zip` 267,907,420 B（255.5 MB，4054 文件，SHA-256 `20050ca8e346f65d708914ae0753cf4602d69df727ad934e908eacf46e7024cb`）。

### v0.5 增补修复（2026-12-28）

- **forecast**：`_naive` 误差改为真实的滞后差分（旧实现拿模板和自身比较恒 0，权重 1/0.001=1000 压过集成）；`fit_predict` 加样本外留出回测，MAPE/RMSE/resid_std 与集成权重都来自留出段（旧代码拿未来预测对训练集尾）。
- **mpc**：`feedback()` 默认 `step_idx=-1` 现在正确指向最近一步；`MPCStep.cost_saving` 改为单步值（旧为累计值）；`MPCConfig.tariff_periods` 支持用户时段（未覆盖时刻为平段，不再回落到旧硬编码窗口）；adapter 用系统总功率（units×unit_power）而非单柜功率，并传日期/时间。
- **optimizer**：折现回收期标准累计折现插值（修 `discount**year` 笔误）；贪心分支返回真实 `pv` 充电量（旧恒 0.0）。
- **Monte Carlo**：图表取 `samples['irr'] / samples['payback']`（旧取不存在的 `irr_samples`）；**compute_cache**：键改为 shape + 全数组字节哈希（旧用一位小数统计量，形状相同/统计相近即碰撞），数据覆盖时 `_invalidate_compute_cache()`；**extensions**：diagnose 生产装配（wiring / adapters）默认传 `DEFAULT_EXT_CONFIG`；**PVLIB** 失败回退 KLEIN 辐照（旧回退全零）并补齐模块 `log`。
- **Pro**：映射对话框的 `encoding` 经 `mapping.encoding` 进入 `_scan_file_worker` 与 `DataProvider`；`PreviewSession.result()` 带 `highlight_flags`、`resumeFor` 回填，返回预览不再重置高亮；`date_col == load_col` 校验；内置省份首次写入自动 `materialize_province`（不再必失败/误报月份重叠）；`startupNotices()` 接回启动；重试失败项保留已有成功产物与报告条目；run-dialog 映射答复回写 `_mappings`。
- **core / services / api**：`satisfied-days` 缺侧不再补 `inf`（按序号配对，缺侧即不满足）；`/api/calc/spaces` 返回的段 `type` 取自请求而非 `sum(charge)!=0`；`summarize_daily_demand` 透传 `drop_zero_placeholders` 并修 `target_days` 超限（旧返回全期最大值 → 0）；`export_midwide` 走 `_reserve_output_path` 防覆盖，`plot_group` 失败清理 0 字节 PNG；`algorithms/_common._parse_min(23.999)` → `24:00`（旧标签 `23:60`）；`Config._migrate` 不再把 >14 的版本压回 14；`core.spaces`/`algorithms.spaces` 全时刻非法改抛 `ValueError`；`DataProvider._cache_key` 加入 encoding 并把 mtime 放回末位（旧 `fkey[-1]` 是 transpose，mtime 失效检查形同虚设）。
- **门禁 / 工具链**：`tests/verify_algorithms_math.py` 失败时 `sys.exit(1)`（旧失败也退 0）；`tools/run_all_tests.py` 把 TIMEOUT 计为失败；`.github/workflows/ci.yml` 新增 windows offscreen pytest job；`tools/release_hints.py` 现行 tag → v0.5、上一版 → v0.4；README/站点/模块 README 版本与数字同步。
- **新增测试**：`tests/test_v041_fixes.py`（20 条，覆盖以上修复）。

### 2026-12-27 收编修复（原工作树，62 文件）

- **Pro Max 单源配置**：`pro_max/app.py` 只建一个 `services.config.Config`，同时给 `build_app_services` 与 `install_strategy_bridge`；`app_services` 的省份列表 / 分月时段优先走 Config；`bridge/preview.py` 真正绑定 `StrategyBinding` 的 `strategySaved` / `strategySelected` / `configurationChanged` / `provinceRenamed` / `provinceDeleted` 信号；专业分析的 `pw_*` 参数现在写入共享 Config，重启读回。
- **Pro Max 能力位 / 设置**：`health` 能力接入（`_scan_health` 自动映射 → 扫描 → DataProvider → 健康评分，多分组取最低分）；`batch` 不再假开专业窗，无活动预览时 `invokeTool` 提示先开始处理，主窗批量入口按能力位禁用 / 隐藏；文件选择器与 `SUPPORTED_SUFFIXES` 支持 `.xlsm` / `.xlsb`；`Runner` 的扫描线程 / 绘图进程数读取工作台设置并钳制（scan 1..32，plot 1..8）。
- **Pro Max 长表解析隔离**：`pro_max/pipeline/ultra_provider.py` 不再 monkeypatch `services.provider._parse_long_to_standard`；改为 `get_parser()` + `DataProvider(long_parser=...)` 按实例注入（`runner.py` / `headless.py` / `_scan_health` / `tools/parity_pro_max.py`），`install()` 保留为空操作；同进程 Pro/Fusion 与 Pro Max 的解析口径不再互相污染。`services/provider.py` 新增 `long_parser` 参数，默认仍是 core 口径。
- **Pro 主题持久化**：`services/config.py` 的 `app_settings` 新增 `ui_theme: 'system'`；Pro 启动按持久化值恢复系统 / 浅色 / 深色，`setTheme` 落盘，`followSystemTheme` 写回 `system`。
- **Pro Max 财务 / 优化口径**：`analysis/finance.py` 旧 `payback` 插值修正（150 / 100 / 0.2 → 1.6）；`analysis/optimizer.py` 自定义折现回收期改为标准累计折现现金流线性插值。
- **算法层**：`optimal_dispatch_lp` 增加原始账单字段（`baseline_cost` / `operating_cost` / `energy_cost` / `demand_cost` / `buy_cost` / `sell_revenue` 等），`revenue` 口径不变；`trace.dispatch_breakdown` 按负荷与充放电独立复算净购售电，支持 `net` / `incremental`、月度需量、变压器约束，异常输入返 `match=False`；MILP 多期更换成本按 1-based 项目年精确计提（25 年 96 月电芯第 8/16/24 年、25 年 300 月 Pack 不换）；`algorithms/periods._segment_periods` 走 `_normalize_periods`，同向重叠合并、异向重叠报 `ValueError`、补跨午夜同类型合并；`core/periods.py` 增加电价别名（valley / peak / 中文等）归一和「平段」标签；`core/ingest._convert_accumulated_to_power` 对无法转数值的带单位示数写 `accumulated_error` 由上层抛 `ValueError`，不再静默空表。
- **本地 API**：`routes_export._execute` 统一走 `api.session_data.load_group`（真实 / 模拟 session 同一条导出链路）；上传改为分块流式写入，`LGM_MAX_UPLOAD_MB`（默认 100 MB）超限返回 `INGEST_TOO_LARGE` + 临时文件原子替换；POSIX 系统目录补入禁止路径；CORS 白名单可被 `LGM_ALLOWED_ORIGINS` 覆盖；新增可选 `LGM_API_TOKEN`（设置后除 `/api/health` 与 OPTIONS 外 `/api/*` 须带 `X-API-Token`，未设置保持旧行为）；`/api/calc/spaces` 文档文本与现口径对齐。
- **打包**：`tools/pack_ui_exe.py` 的 Pro / Pro Max 目标 data 增加 `LICENSE`；`collect_packages` 只收共享层 + 本目标包，不再互带另一条线；构建成功后生成 `<NAME>-<version>-win64.zip`（顶层产品目录名，排除 `column_mapping_config.json`、`config_backups`、`e2e_*_report.json`、`*.log`，流式 SHA-256）。本次未实际跑 PyInstaller 构建，只加单测。
- **工具与测试契约**：`tools/ci_local.py` 强制子进程 UTF-8、加 420s 超时，并把 offscreen pytest 加入本地门禁（11 步）；`tools/doc_numbers.py` 子进程强制 UTF-8、记录 `ci_failed`、CI 脚本失败时直接报错；`tools/parity_pro_max.py` 的 Pro Max provider 注入 Ultra 解析器；`tools/run_all_tests.py` 收紧 ENV 匹配（不再把任意 `FileNotFoundError` 与泛词 `uvicorn|fastapi|websockets` 当环境失败）。
- **测试**：新增 `tests/test_algorithm_fixes.py`（11）、`tests/test_api_fixes.py`（12）、`tests/test_maintenance_promax.py`（11）、`tests/test_packaging_maintenance.py`（3）。修正历史验证脚本与过时断言（payback 1.6、batch 无专业 action、timeline 浮点容差、末尾 8:00 边界仍有效、load_col 顺序参与缓存键、4 元组缓存键、min(len) 配对、纯数字字符串可差分且带单位必须报错、18:00 整段缺失复现 NaN 0）；`verify_alg_parity.py` 重构为「Ultra 冻结骨架一致性 + 显式 EVOLVED allowlist（6 项，逐项数值验证）+ 未知差异仍 FAIL」；`verify_algos_package.py` 的 MILP 空 devices 改为断言明确 `ValueError`，rainflow 判据对齐文档；`verify_accuracy.py` 18/18；`verify_sam_crosscheck.py` 文案同步 3.50 pp。
- **文档**：README / `docs/index.html` 数字同步（算法 3,782 行、CI 61 项断言、pytest 1447 passed）；Pro / Pro Max README、ADR-0001/0003、METHODOLOGY、ACCURACY、AGENTS 顶部现状横幅更新（Pro Max 实际 43 个 analysis 模块、Pro 专业分析已建、LP 变压器约束已支持、8760 实测、source-available、SAM 3.50 pp 等；ADR 历史设计不删，只标现状）；`SECURITY.md` 补 `LGM_API_TOKEN` / `LGM_ALLOWED_ORIGINS` / `LGM_MAX_UPLOAD_MB`。

---

## pro v0.4 Beta / pro max v0.4 Beta — UI 彻底重构（Fluent Workspace）+ 密度 / 主题 / 来源小尾巴清零 — 2026-12-27

> 第 1–9 轮 UI 重构：Fluent Workspace 设计系统（浅色基准、双主题）、Pro 主窗、两程序全部对话框与辅助窗、界面密度两档、主题跟随系统、C15 策略来源。
> 记录：`notes/refactor/gpt-ui-redesign-2026-12-27.md`、`ui-redesign-round1..9-2026-12-27.md`；验收：pytest **1410 passed**，e2e_pro 9/9、e2e_promax 8/8（warnings 0），walkthrough PASS，exe 冻结包 9/9 & 8/8。

- **设计系统**：`lgui/theme.py` 重写为 Fluent 中性灰 + 系统蓝、浅色为基准的双主题 token（类型/间距/圆角/动效/字号），公共控件 `LgBtn` 分档 26/28/32，`DesignGallery.qml` 展示页。
- **窗口**：Pro 主窗（去品牌横幅、恢复纵向作业结构）；Pro / Pro Max 的 MappingDialog、ExportConfirmDialog、PreviewDialog（含 Pro Max 预览家族 6 件）、ProfessionalWindow 及辅助窗、策略管理（C7 / C15）、Pro Max 欢迎层——全量换新并过截图验收。
- **界面密度两档**：「视图 → 界面密度」两程序三档（跟随设计系统 / 标准 / 紧凑）；Pro Max 密度持久化（`density_mode` 配置键）；A5.1 度量全表 20 行落进 `theme_map(compact=)`；紧凑档与标准档各 27 张截图过目。
- **跟随系统主题**：`lgui.theme.system_theme()` 读 Windows `AppsUseLightTheme`（1 浅 / 0 深），读不到回退浅色；Pro 启动即跟随，两程序菜单都有「跟随系统」。
- **C15 策略来源**：`StrategyService.tree()` 按真实配置输出 内置 / 已导入 / 自定义 / 来源未记录；`import_builtin()` 归一化名判重（短名/后缀名不再双行，真实并集 skip 29 / import 3）。
- **修**：Pro Max 策略窗/运行对话框的窗口几何从未落盘（`_cfg` 恒 None → 改走 `ui.window_state` + `_geom_cfg` 注入）；e2e_pro 18 条 QSettings warnings（`--one` 子进程设 organizationName）。
- 行为级测试：密度持久化重启读回、主题切换 slot、几何往返、import_builtin 真实并集。

---

## 未发布 · exe 深度测试（Pro / Pro Max 冻结包）+ 三个产物侧修复 — 2026-12-26

> 重新打包最新代码（PyInstaller onedir）→ 真启动 + 冻结包真 e2e：`python tools/exe_deep_test.py --with-e2e`；报告 `notes/refactor/exe-deep-test-2026-12-26.md`。
> 结果：**Pro 9/9、Pro Max 8/8**（冻结包里的真 exe 跑完整状态机，含 QTest 真鼠标点）；启动 1.5–1.8s；WM_CLOSE 退出码 0。

- **修**：`pro/app.py` 没调 `multiprocessing.freeze_support()` → 冻结包生成阶段的 `ProcessPoolExecutor`（spawn）worker 重跑入口 → 挂住（实测 4 进程卡死）；两个 `app.main` 都提到最前（pro_max 原来在 e2e 分派之后）。
- **修**：windowed exe 的 `sys.stdout` 是 gbk 编码 → e2e `print('▶ …')` 抛 UnicodeEncodeError → `lgui/e2e_hook.py` 的 `_ensure_streams` 把 stdout/stderr reconfigure 成 utf-8。
- **修**：`PySide6.QtTest` 没打进包 → 冻结包 e2e 的 QTest 真点击 `ModuleNotFoundError`（首轮 9 场景只过 2 个）→ `pack_ui_exe.py` HIDDEN 补上。
- **新增**：`lgui/e2e_hook.py`（exe 带 `--e2e-pro` / `--e2e-promax` → 在冻结环境跑 `tools/e2e_*.py`）；`pack_ui_exe.py` 加 E2E_DATA（e2e 脚本 + 夹具）；`tools/exe_deep_test.py`；`tests/test_frozen_e2e_hook.py` 2 条。
- pytest 1370 passed（1368 + 2）。

---

## 未发布 · GPT 写代码批 5–6（plotting / services 深度进化）+ 复核 P3 收尾 — 2026-12-26

> 批 1–4（core ingest / algorithms / pro 管道 / pro_max 对话框）之后的第二批：把剩下两个模块（plotting、services）同样走完 GPT-6.3 Astra 写代码 + 逐条审查 + 落地 + 锁测。
> 记录：`notes/refactor/gpt-code-05-plotting*.md`、`gpt-code-06a-services-tariff*.md`、`gpt-code-06b-services-data*.md`；模块表 `notes/refactor/module-evolution-2026-12-26.md`（7/7 ✅）。
> 验收：pytest **1368 passed**（1336 → 1368，+32 条锁）；parity 双 ALL GREEN；e2e_pro 9/9；e2e_promax 8/8；walkthrough PASS。

- **批 5 · plotting**（PLT-01..08）：偶数窗口移动平均长度错（`n+2·⌊w/2⌋−w+1` → 输出长度对不上 x，直接 ValueError）、`n=5..7` 时 `w=1` 静默不出移动平均、Windows 保留名清洗（CONIN$/尾点/多扩展名/截断后再判）、全 NaN 告警与 Inf 污染（`_finite_column_mean`）、`fonts.__all__` 嵌套元组、不再每次重建 fontManager、日曲线共享降采样索引。
- **批 6a · services 电价/配置**（SRV-01..08）：备份恢复加 Schema 校验（坏备份不再挡住旧的好备份）、无版本号的历史配置走迁移链（不再被提前标成 v14 跳过迁移）、`save()` 前做 Schema 校验 + `allow_nan=False`、timeline `timestamp_position='end'` 改局部副本（校验通过才提交）、并发数脏值归一 1..8、跨午夜区间端点校验、`stale()` 接受 datetime。
- **批 6b · services 数据服务**（SRV-09..16）：缓存键保留 `load_col` 顺序、`midnight_24_belongs_to` 进分组键、宽表筛选改 `np.flatnonzero` 位置索引、TaskStore 终态与结束事件同锁 + `events_since` 切片、full_load 缺一侧不当有效配对、pv_feedback 形状校验提前、MemoryLimitedCache 计费记账（不重复计费、超大不缓存）、`export_csv` 表头并集 `dict.fromkeys`、loadsim 按月复用光伏向量。
- **⚠️ 行为收紧（两条）**：SRV-02 —— **无版本号的老配置会走一次迁移并写盘**（以前会被标 v14 直接跳过，旧月份策略读不出来）；SRV-03 —— **`save()` 前 Schema 校验不通过直接返回 False 不落盘**（以前能写出下次启动读不回来的配置）。
- **复核 P3 收尾**：ui-review 数字对齐（127 条 / 16 窗口 / 1368 口径；§6 放不下表与 §3.1 min 列换 `scale_matrix.json` 实测）；`test_ing03` 真断言；批 4 审查补 8 行逐条表；批 2–4 专属锁测（5+4+4 条）；acceptance 机读副本 `notes/refactor/acceptance-latest-2026-12-26.json` 入库（`build_release/` 被 gitignore）。

---

## 未发布 · README 项目主页 v0.3 Beta 换代（GPT-6.3 Astra 内容审查） — 2026-12-26

> 按 GPT-6.3 Astra 对 README 的全面深度内容审查改（回执：`notes/refactor/readme-review-gpt-2026-12-26.md`）。
> 目标：GitHub 主页与落地页讲同一件事——v0.3 Beta 主推。

- **Hero**：加「Pro / Pro Max · v0.3 Beta · 2026-12-26」版本行 + 两个下载 + 看工作台 / 版本怎么选 / 旧版下载锚点；动态 release 徽章 → 两个静态版本徽章。
- **该用哪个版本**：重写为 Pro / Pro Max v0.3 Beta 双列表（前身 / 源码 / 下载 / 258 MB），首次用→Pro、Beta 迁移提醒；Fusion/Ultra 对比表与版本号史收进 `<details>`。
- **快速开始**：① 下载桌面版 → Pro / Pro Max v0.3 Beta；② 源码 → `python -m pro` / `python -m pro_max`；旧版 5 个下载与旧入口进 `<details>`。
- **界面实拍**：主体换 v0.3 Beta 真窗口截图（pro-main / pro-mapping / pro-preview / promax-professional / pro-done，拷到 `assets/screenshots/`）；旧版 12 张 Fusion/Ultra 截图进 `<details>`。
- **可信度/数字**：已知边界「没有单元测试框架」→ pytest 1330 passed + 121 个 verify 脚本 + CI 53 项；算法行数表按实际更新（spaces 334 / dispatch 660 / milp 431 / finance 226 / battery 156）并补「12 模块 2,966 + _common 502 + __init__ 66 = 3,534」；120 → 121 脚本；「现役代码」→「四份主程序」。
- **措辞**：offline 承诺改「核心测算完全离线」；杀软 FAQ 改「核实来源→报 Issue」；许可表述改「源码公开、免费使用：基于 MIT 修改的许可证，含特定主体排除条款」；「唯一能直接发现」→「最直观的核验手段之一」；「45 天不是年度」→「连续 45 天的模拟数据」。
- **版本说明 / 架构**：开头注明现行版本 v0.3 Beta；`### 现役版本` → `### 前代版本（Fusion / Ultra）`；架构章加一段 v0.3 Beta 新工作台（QML + Qt Quick）并指向 docs/adr。
- **复审 P1 落地**：三引擎口径（少放 39.6% / 套利 −27.9% + 口径声明）；「细节」6 处措辞（latin1 兜底 / .xlsb / MAD=0 跳过 / 原子替换限定 / 依赖降级小标题 / 格式兼容小标题）；竞品 SAM 措辞；FAQ 增 6 条（v0.3 Beta 能否用于正式项目 / 两线一致性 / 迁移 / 并存 / 258MB / 差异提交）；English summary 折叠；动效长文迁 `docs/旧版界面与动效设计.md`。

---

## 未发布 · 站点 — 落地页 v0.3 Beta 换代 + GPT-6.3 Astra 评审修 — 2026-12-26

> 按 GPT-6.3 Astra 的落地页深度评审改 `docs/index.html`：内容换代、信息减法、交互精修。
> 1440 宽整页 8008 → 7039 px；doc_numbers --check 全绿；qa_collision / qa_contrast（含 390 移动）PASS。

- **图标**：README 顶部图示 + docs favicon / apple-touch-icon → 「能量织境」（`assets/loomgrid-icon-256.png`、`docs/assets/loomgrid-icon-{256,180,48,32,16}.png`）；`render_docs_assets.py` 同步改成重渲各尺寸。
- **第五章换代**：「选择适合你的 LoomGrid。」→ Pro / Pro Max v0.3 Beta 双卡（前身 Fusion/Ultra · 258 MB · 引擎），旧版移到「生产环境优先用稳定版」一行；目录第五条、Hero 刊头（DESKTOP · v0.3 BETA）、卷号 VOL. 02、footer 版本统一。
- **第二章**：五幅图版换 v0.3 Beta 截图（主工作台 / 配置字段映射 / 负荷曲线预览 / 专业分析 Pro Max / 生成完成）+ 朱点旁注坐标重写。
- **第三章**：标题 →「同一天，三种调度。」；静态结果表收进 `<details>`；贪心 1% → <1%（`docs_engines.html` 改 + engines.webp 重渲）；年化改写「按相同工况重复 365 天，理论折算约 ¥607,105（LP，按未取整日节省折算）」+「不作为投资收益预测」；补「百分比以本组 LP 日节省为 100%」。
- **第四章**：去 110k 格（121 / 53 / 18 三栏）；CI 断言 54→53、算法 3,290→3,534 行（README 同步）；新增计算链路一行；四层架构图收进 `<details>`。
- **Hero / 版式**：CTA → 下载 Windows 版 / 看工作台 / 看它怎么算三路锚点；hero-meta 三组；.sec 留白 96/64；TOC 行 8px；tabular-nums。
- **交互**：删掉首次访问的「放首歌吗？」自动邀请（tryAuto / armAsk），音乐按钮保留。
- **补图（真窗口）**：`pro-main.png` / `pro-done.png`（1960×1330）、`pro-mapping.png`（1960×1330）、`pro-preview.png`（2100×1400）四张换 `windows` QPA 真窗口重拍：主窗是已载入 wide_96.xlsx 的完成态（不再空态），输出路径改 `D:\DSwork\负荷数据样例\_landing_shots\输出`（不再 Temp 随机串）；图注同步。只剩 `promax-professional.png` 是离屏（Pro Max 窗口）。
- **复检二**：`engTable` 去 `data-rev`（details 展开时不再等 8s 兜底才显形）；`#tuneAsk` 补 `aria-hidden="true"`。
- **数据资产**：`docs/assets/pro-main.png`、`pro-mapping.png`、`pro-preview.png`、`promax-professional.png`、`pro-done.png` + 5 张 thumb webp。
- **复审 P1 落地**：Hero 副标题改写（「每一步都能复核」）、线性规划句迁第三章；图版 01 默认探针（负荷峰值 17:30）；配置区「较默认配置 ±¥」；字号下限（fs-1 11 / fs-2 13 / fs-3 15 / lead 15.5–18）；prefers-reduced-motion 补 `.entered` 选择器（动效 0）；320 宽去 `.gh` 溢出；promax-professional 换真窗口图（2205×1488）。

---

## 未发布 · UI 深度审查 + 多格式数据矩阵 — 2026-12-26

> v0.3 Beta 之后的 UI 深查（深/浅双主题 × 分辨率×缩放 + 前身对照 + GPT-6.3 Astra 看图评审）+ 多格式负荷数据矩阵。
> 报告：`notes/refactor/ui-review-v0.3-2026-12-26.md`、`notes/refactor/data-format-matrix-2026-12-26.md`。
> 验收：pytest 1330 passed；e2e_pro 9/9；e2e_promax 8/8；user_walkthrough PASS。

- **修（Pro Max）**：`PreviewDialog.qml` 用的 theme.bg / bgCard / bgSoft / text / line / radM / fsBody 都不在 `lgui.theme.theme_map` → 全走 palette 兜底 → 深色主题下预览窗口白底黑字。改为真 token（bgBase / bgPanel / bgRaised / textPrimary / textSecondary / lineSubtle / rad2 / fs3）。
- **修（Pro Max）**：`ProfessionalModeModel.has_billing` 枚举 settings_model.summaries，预览侧 GroupSettings 没这个属性 → openMode() 抛 AttributeError → auxiliary 专业模式选择对话框打不开。兼容无 summaries 的 settings（按索引 effective_billing）。
- **控件尺度 token**：`lgui.theme._CTL` → ctlSm 32 / ctlMd 34 / ctlLg 36 / ctlMin 32（进 theme_map）；LgBtn 32→theme.ctlSm + hover/按下过渡（ColorAnimation dur1）+ HoverHandler 手型；Pro CheckBox 40→32（10 处）；Pro Max 「开始处理/取消」43→theme.ctlLg 36；Pro Max 预览 footer 3 键 40→theme.ctlMd 34。
- **对比度**：deep `danger` #E5484D → #EA5559（bgRaised 4.44→4.92:1，AA）；新增 `tools/ui_contrast_audit.py`。
- **数据识别**：`_smart_classify_columns` date_kw 补 `采集时间/采集日期/记录时间/数据时间` → 长表首列「采集时间」自动映射不再失手（xlsx/csv/多资产）。
- **新工具**：`ui_review_shots.py` / `ui_review_shots_promax.py`（离屏 QML 全窗口截屏 + 控件几何）/ `ui_metric_report.py` / `ui_scale_matrix.py` / `ui_contrast_audit.py` / `data_format_matrix.py`。
- **未改/待改**：主窗左栏 380 固定、compact 断点（见报告 §6-§7）。
- **第二轮（「没做完的继续做」）**：Pro Max 179 个 Button/ToolButton/CheckBox/RadioButton 块补 implicitHeight（ctlMd 34 / ctlSm 32）+ 11 处 Layout 高度换 token（40px 默认控件基本清掉）；13 个窗口 minimumHeight→560（缩放矩阵每窗 fail 7→5，过 1280×720@125%）；test_preview_qml minimumHeight 断言 650→560。

---

## pro v0.3 Beta / pro max v0.3 Beta — 2026-12-26（应用图标 · 第二轮深对比 · auxiliary 全通）

> v0.2 Beta 之后的迭代：G-12 / G-13 全链接通 + 深对比第二轮审查 + 应用图标（`assets/loomgrid-icon.svg`）。
> 发行包：`LoomGrid-Pro-v0.3-beta-win64.zip` / `LoomGrid-ProMax-v0.3-beta-win64.zip`（PyInstaller onedir，`tools/pack_ui_exe.py`）。
> 验收：pytest 1321 passed；e2e_pro 9/9、e2e_promax 8/8；user_walkthrough PASS。

- **G-12**：主窗工具菜单 5 项（simulation / diagnosis / economics / optimization / batch）→ `_tool_fallback_route` 打开专业分析窗口并跑对应 action（diagnose / settlement / optimization / simulation）
- **G-13**：auxiliary 4 个对话框全部有入口 + 有监听 —— 「负荷模拟配置…」→ `openSimulation` → `simulationAccepted` → `apply_simulation_configs`；「光伏返送（对话框）」→ `openFeedback`；「专业模式选择…」→ `openMode` → `modeAccepted` → `open(mode)`；pvDialog → `importPvMatch` → PVMonthMatchDialog → `matchAccepted` → `apply_pv_match`
- **应用图标**：`assets/loomgrid-icon.svg`（深蓝网格 + 青→金负荷曲线）→ 多尺寸 PNG + `icon.ico` → PyInstaller `--icon` + `setWindowIcon`
- **深对比第二轮**：`notes/refactor/parity-deep-audit-round2-2026-12-26.md`（类方法层 / 对话框入口层 / 菜单层 + 深化项结论）
- **修**：`simulation_apply`「最大需量日保留」改用每日滑窗需量（`demand.calc_sliding_window`）

---

## pro v0.2 Beta / pro max v0.2 Beta — 2026-12-26（深对比审计收尾 · QML 25 个 action 全可用 · 主窗动效接线）

> v0.1 Beta 之后的第一个迭代：对等审计的遗留项全部清账（`notes/refactor/parity-deep-audit-2026-12-26.md` §6 无悬空）。
> 发行包：`LoomGrid-Pro-v0.2-beta-win64.zip` / `LoomGrid-ProMax-v0.2-beta-win64.zip`（PyInstaller onedir，`tools/pack_ui_exe.py`）。
> 验收：pytest 1313 passed；e2e_pro 9/9、e2e_promax 8/8；user_walkthrough PASS。

- **Pro Max**：QML 的 24 个 actionName + importPrice 全部可用（25/25）。G-01 ProfessionalServices 生产装配；G-02 economic_summary（114 号文容量电价 + rainflow 循环修正）；G-03 PV 算法体系（`pv_algorithm.py`）；G-05 十二个 action adapter（demandReduction / algorithmCompare / scenarioCompare / htmlReport / optimization / milp / simulation / pareto / battery / deviceCompare / pvFeedback / importPv + importPrice）；G-07 forecast 冷启动绑定 INDUSTRY_TEMPLATES + chinese_calendar 跨年兜底；G-08 rainflow；G-09 batch_process_projects / mute_warning；G-10 6 个性能 helper（compute_cache）。
- **Pro Max 动效（B8-08）**：Main.qml 接 `Motion` + `Effects` —— WindowAnimator 进退场、Toast 换 ToastManager（删旧 toastPopup）。
- **Pro**：主窗 `tools` 绑定自引用修复（菜单 / 通知队列复话）；importPv 接 FileDialog 入口。
- **修掉的真 bug**：`tools: tools` 绑定自引用（子组件同名属性 → undefined）；完成弹窗恢复后 `ui_dialog_audit` 被模态窗挡住；forecast 冷启动缺 `INDUSTRY_TEMPLATES`；chinese_calendar 只到 2026（168h 预测到 2027 抛 NotImplementedError）；importPrice 按钮一直 disabled（无 adapter）；`wiring.tariff_prices` 读的不是 importPrice 写入的那个电价库。

---

## pro v0.1 Beta / pro max v0.1 Beta — 2026-12-26（Pro / Pro Max 重构版首发 · QML 重写）

> 两个新名字的第一个 Release。`Fusion v2.3.40 → Pro`、`Ultra v3.2.10 → Pro Max`（2026-12-24 改名）；
> 重构体入口 `python -m pro` / `python -m pro_max`（QML + Qt Quick）。
> 发行包：`LoomGrid-Pro-v0.1-beta-win64.zip` / `LoomGrid-ProMax-v0.1-beta-win64.zip`（PyInstaller onedir，`tools/pack_ui_exe.py`）。
> 验收：pytest 1276 passed；e2e_pro 9/9、e2e_promax 8/8；user_walkthrough PASS（`notes/refactor/acceptance-bundle-2026-12-26.md`）。

- **Pro**：功能对等账本 A 段 33/33 全绿（`notes/refactor/feature-parity-ledger.md`）；对拍 48/48（`tools/parity_pro.py`）；启动 0.18s / 66 MB（Fusion 0.80s / 120 MB）。
- **Pro Max**：对拍 48/48（`tools/parity_pro_max.py`）；启动 0.18s / 66 MB（Ultra 1.03s / 148 MB）。
- **12-25/12-26 收尾**（GPT-6.3 Astra 逐条裁定）：K1–K10 口径接线（K4/K5/K8 真实入口）、capabilities 6 位（fullRender / vector / professional / strategy_manager 接上；fusion / desensitize 维持 False）、K8 undo/redo 原子恢复 basis/kVA/PF、同名报告「组→实际落盘路径」权威映射（C2-5）、走查 60 条 UX 文案统一、快速模式隐藏「返回预览窗口」、e2e_pro 新增 `retryfail`（注入失败 → 重试失败项）、旧任务回调隔离单测。
- **修掉的真 bug**：`AppBridge.retryFailed` 的 `self._output_dir` 未赋值（AttributeError）；`professional_jobs` 的 `_busy` 不回滚；`StrategyBridge.saveGroup` 后不清 editor。

---

## 未发版 · 2026-12-24 · 许可证改为 MIT + Anthropic 排除条款

- `LICENSE`：MIT 原文不变，追加 Anthropic 排除条款——Anthropic PBC 及其母公司、子公司、关联公司、高管、董事、员工、承包商、代理，及代表其行事的主体，不得使用、复制、修改、分发、再许可或销售本软件及衍生作品；其余所有个人与团体开发者照旧享有 MIT 权利。
- README / PYPI-README 徽章与「许可」段、`pyproject.toml` `license` 字段（`LicenseRef-MIT-with-Anthropic-Exclusion`）、`docs/index.html`、`docs/METHODOLOGY*.md` 同步改口径。

---

## 未发版 · 2026-12-24 凌晨 · Pro / Pro Max 重构第一阶段（ADR + 骨架 + 对拍 + 性能）

- **ADR 定稿**: `docs/adr/0001-pro-architecture.md`（QML + 内核零改动 + 请求令牌握手 + 12 锚点对拍）·
  `0002-design-system.md`（deep/light 双主题 token，实测对比度）·
  `0003-pro-max-architecture.md`（共用 lgui + `pro_max/analysis/**` 16 模块映射 + 缺陷处理原则）·
  `0004-motion-interaction.md`（动效与交互）
- **Pro（`pro/`）**：v0.1 骨架（QML 主窗 + AppBridge + Runner(QThread) + stages/workers/headless）
  → v0.2 预览对话框（含预览图，`pro/imaging` + QQuickImageProvider）+ 导出确认清单
  → v0.3 映射对话框（格式/列/多选/智能识别）+ `Runner._ask_mappings` 映射问答路径
  · 入口 `python -m pro` · `lgui/` 共用 kit（theme token + ReplyChannel）
- **Pro 对拍** `tools/parity_pro.py`：4 场景（W1/L1/T1/A1）× 12 锚点 = **48/48 全绿**
  （Fusion 侧真跑它的 `ProcessingThread`）→ `baseline/parity-pro-2026-12-24.json`
- **Pro 性能** `tools/perf_pro.py`：**0.182s / 65.3MB** vs Fusion **0.801s / 120.1MB**（3 次中位）
- **Pro Max（`pro_max/`）**：v0.1 骨架（与 Pro 同骨架的独立包，不 import pro）· 入口 `python -m pro_max`
- **Pro Max 对拍** `tools/parity_pro_max.py`：12 锚点 × 4 场景 = 38/48 → 44/48 → **48/48 全绿**
  （搬 Ultra 绘图栈 `pro_max/plot/ultra_plot.py` 后 A08/A10 过；再搬 `ultra_ingest.py`（_scan_long_chunk +
  _convert_accumulated_to_power）并在 `ultra_provider.py` 把 `services.provider._parse_long_to_standard`
  换成 Ultra 版 → A01/A02 过；`_eq` 支持 NaN==NaN）→ `baseline/parity-pro-max-2026-12-24.json`
- **Pro Max 性能** `tools/perf_pro_max.py`：**0.180s / 66.0MB** vs Ultra **1.032s / 148.4MB**（3 次中位）
  → `baseline/perf-pro-max-2026-12-24.json`
- **GPT-6.3 Astra 第一轮会诊**：
  - 00:37 首次派出 → 网络断连失败（api.openai.com 全 SSL EOF）；
  - 01:25 重派走了 deepseek-flash（子会话 model 字段可证）→ 631 行 `notes/refactor/gpt-session-01.md` 已更正为「代笔稿」；
  - **01:44–02:37 真实调用**：直连 `POST /v1/responses`（model `gpt-6.3-astra` · reasoning.effort=max · 流式）
    → 60,864 字审查报告 `notes/refactor/gpt-session-02.md`
    （resp id `resp_06483d40ffbe2c4d016b2c1022fcf087d0abb2b54870d833ca` · status completed ·
    usage in 62,459 / out 54,875（reasoning 22,462）· 耗时 1192s）
  - 为何直连：Hana 的 openai-responses 适配器带了 `locale` 参数 → OpenAI 400 `Unknown parameter: 'locale'`
- 说明：Pro Max 的 `analysis/`（13 步诊断/MILP/Forecast/MPC/…）尚未动工；Pro 的 ProfessionalWindow、策略编辑器未迁

---

## 未发版 · 2026-12-23 夜（授权后补做）

- **外部对拍第一轮**: `tests/verify_sam_crosscheck.py`（NREL PySAM 8.0.0 Battwatts）
  同 case 同 dispatch → 首日指令一致 · 年放电量 0.0000%；充电量 −4.77% / 净购 −0.83% / SOC 3.50pp 来自 SAM 简化化学模型
  · `docs/ACCURACY.md` 加「外部对拍 · 第一轮」· ROADMAP P1 改 🚧
- **CI unit job**: ubuntu + PySide6 + `QT_QPA_PLATFORM=offscreen` → `run_all_tests --core`
  （PASS 89 / FAIL 0 / ENV 17 / 106）；修跨平台：routes_export 的 `_FORBIDDEN_DIRS` 在 POSIX 补 /etc 等、
  verify_config_migrate 只读断言按平台分支、verify_security 系统路径按平台取；chinese_calendar 锁 1.11.0
- **PyPI 上架**：`loomgrid-algos` 3.2.4 已发布（2026-12-24，Trusted Publishing → https://pypi.org/project/loomgrid-algos/）
  · `.github/workflows/publish.yml`；账号 172629438（2FA TOTP）；pending publisher: loomgrid-algos ← 172629438/loomgrid · publish.yml · pypi
- 验证脚本 120 → 121

---

## ultra v3.2.10 — 2026-12-23（解冻：同步几何口径 + 12-15 审查修复落 Release）

> Ultra 线解冻版。v3.2.9（11-03）之后源码里已有一批 12-15 审查修复（约 500 行），
> 加上 11-10 Fusion v2.3.40 定下的几何口径，在这一版统一落到 Release。

### 一、充放电空间同步几何口径（与 core v2.3.40 / algorithms 一致）

- `compute_segmented_spaces` 换成 algorithms 同源实现（同时引入 `segment_weights` / `segment_indices`）：
  - 充电空间（Mode A）= `Σ max(cap − load, 0) × dt`
  - 放电空间（Mode A）= `Σ max(load, 0) × dt` —— 不再封顶 `min(负荷, cap)`、不乘 η
  - Mode B/C：充电不再 ×η；放电不再受容量线约束（`min(额定, 负荷)` 的物理功率上限保留）
  - 空间 = 纯物理量；效率在容量层（DOD）引入
- 经济块同步：`grid_charge_kwh` 不再对 Mode B/C ÷η（空间已不含 η）；`grid_discharge_kwh` 直接取值。
- 数值影响：空间整体上浮 1/0.93 ≈ **+7.53%**，容量反推同比例上浮（与 Fusion v2.3.16 的变更同向）。
- 已知漂移清零：`tests/verify_alg_parity.py` 的 KNOWN_DRIFT 条目删除，C2 断言由「结构一致」改为「结构+能量一致」。

### 二、12-15 审查修复首次进入 Release

- 含 12-15 五笔修复：LP 互斥闭合、greedy 弃电入账、指纹特征打分、`_normalize_periods` 分层格式显式报错、`optimal` 标志等。
- `ULTRA_VERSION` 3.2.9 → 3.2.10；`ULTRA_BUILD_DATE` → 2026-12-23。

### 验证

- `verify_alg_parity` PASS 15 / FAIL 0 / WARN 0 · `verify_invariants` 27 · `verify_algorithms_math` 12 · `verify_accuracy` 18 全 PASS
- 与本轮相关的 15 个脚本（space_no_eff / discharge_caliber / e2e_capacity …）全 rc=0

### 同轮治理

- 站点版本号前缀 `site v3.2.x` + 页脚 `site v3.2.36`（与 Ultra 的 3.2.x 分号段）
- WinUI 退役遗留 `winui/`、`python-core/` 删除
- `docs/深度理解报告.md` 加历史标注；README 文档表同步
- CI 增 ruff / mypy job


---

## site v3.2.36 — 2026-12-16（页脚加版本号：一眼辨清线上拿到的哪一版）

- 页脚 `.rt`：`LOOMGRID · MIT · MMXXVI` → `LOOMGRID · v3.2.36 · MIT · MMXXVI`。
- 缘由：GitHub Pages 的 HTML 带 `Cache-Control: max-age=600`（另加部署延迟约 1 分钟）——刚推完很容易看到旧版；
  页脚版本号可当场确认。实测线上（推 v3.2.35 后）：`…/loomgrid/` 返回 139094 字符、含 `scale(1.03)`、无 `translateY(-102%)`（即已是 v3.2.35）。

---

## site v3.2.35 — 2026-12-16（退场改「淡开」：幕不再上卷；书眉线提前到 .5s）

- 幕的退场从 `translateY(-102%)`（1s 上卷）改为 opacity 1→0 + scale 1→1.03（`--t-3` .6s，`--ease`）：全程无竖向位移。
  （上卷时线随幕/相对屏都在动，看上去仍像「坠」；淡开就是单纯化进纸里）
- 书眉线抽线起点 .62s → .5s（幕淡完那一刻正好接上；0.6s 画完）。
- 实测（1440，自 entered 起）：75ms veil opacity .969 / scale 1.0009；500ms opacity .001 / 1.030；703ms rule scaleX .853；
  911ms .992；1109ms 1，veil transform none。
- 回归：validate / 撞车 / 对比度 / doc_numbers / overflow。

---

## site v3.2.34 — 2026-12-16（交接再改：线不搬家——幕带走线，书眉线抽出来）

- 前两版（① FLIP 到图版 01 曲线、② 上提压平到天头线）都是「一根金线在屏幕上位移」——看起来都像坠/拽。撤了。
- 现在：
  - 删 `handoff()`、`.handoff`、`.pre.out .pl-curve{opacity:0}`——曲线随 `.pre-veil` 上卷一起走（它本来就在那层里），不再被单独拽走。
  - 页面接线的动作改为「抽线」：`.hero .runhead` 的 border-top 换成 `::before` 线（1px），`html.js.entered` 后延迟 .62s
    （幕已揭到天头）从左往右 `scaleX 0→1` 画出来（`--t-3` .6s，`--ease`），颜色 `#C9A227 → #16140F`。
  - reduced-motion：伪元素直接 `scaleX(1)`、无动画。
  - 实测（1440，自 entered 起计）：0ms scaleX 0 `#C9A227`；358ms 仍 0（veil −117px）；712ms scaleX .506、色 rgb(110,90,27)、veil −840px；
    986ms scaleX .98、pre 已 none；1256ms scaleX 1 `#16140F`。
- 回归：validate 18 refs / 68 ids；撞车 / 对比度 / doc_numbers / overflow 全 PASS。

---

## site v3.2.33 — 2026-12-16（回炉：首屏交接改「收直·上提·落成书眉线」；thread 脉冲与线头重合）

- **上一版交接的问题**：把整根曲线按 bbox 拉到图版 01 的负荷曲线（scaleY 2.6、落点 874 已在屏底）——读起来是「线掉下去了」。
- **改**：
  - 目标换成 `.hero .runhead` 的上框线（书眉线，y≈147）：曲线收起、拉直、**上提**，`scaleY 110→1`、`scaleX 1.045`、`translate(-24.2,-37.5)`；
    stroke `#C9A227→#16140F` + 线宽 2→1。
  - 时序：`pre:exit` 后先等 420ms（幕揭、页已出），再 780ms `cubic-bezier(.22,1,.36,1)` 落位；落定 260ms 淡出，融进那根 1px 的墨线。
  - 实测（1440）：1200–1500 手在原点（transform none，h 468）；1600 matrix sy .295；1700 .120；1800 .0098；2000 opacity .07 → 移除。
- **thread 脉冲**：
  - 新增平滑追赶 k（每帧 `k += (t−k)×0.34`，差值 <.003 吸附）：t 跳变时线补画完、抵达线头那一帧再响脉冲。
  - 实测（`scroll-behavior:auto` 一步跳到 3000）：30ms dash .81/.81/.56 → 60ms .99 → 90ms `1 1` + ring（cx=193 = 线头处）→ 落 .13 线迹。
  - 旧测试没模拟到跳变，是因为被 `html{scroll-behavior:smooth}` 把 scrollTo 拆成了一段动画（脚本已改 instant）。
- 回归：validate / 撞车 / 对比度 / doc_numbers / overflow；`docs/DESIGN-SYSTEM.md` §8 同步。

---

## site v3.2.32 — 2026-12-16（一根线：序→首屏交接 + 存在感随切换走）

- **序 → 首屏 交接**：`pre()` 退场前先量 `#preLoom .pl-curve` 与 `#loomData .loom-load` 的 bbox，把前者复制到固定层 `.handoff`
  （z-index 210，viewBox 1200×520，1:1 坐回 pre svg 框），WAAPI FLIP 到图版 01 负荷曲线的 bbox；
  同步把 stroke 由暗底金 `#C9A227` 过渡到纸面墨 `#16140F`；落定 260ms 淡出后移除，织面 weave 接棒。
  - 新增 `.loom-load` class；`.pre.out .pl-curve{opacity:0}` 避免原线与交接层重影。
  - 实测：handoff 出现→ transform matrix 由 1,1 → 1.0449,2.6046 → opacity 0.41（1900ms）→ 2000ms 已移除；无 pageerror。
- **存在感随切换走**：
  - thread：t≥1 不再 opacity 0 —— 留 `.13` 线迹；停手 700ms 后压到 ≤`.16`；再滚恢复。
  - ribbon：滚出首屏后常驻 `.22`（不再 1.4s 后整条消失）；滚动时 `.lit`=1；停 1.4s 回 `.22`；`inR` 改 `st > start`（页底也弱显）。
    （原拟用 `.hot`，实测撞了页内热点朱点的 `.hot` 类 → ribbon 变 19×19 小点；改名 `.lit` 后 rect 回 [0,59,1440,32]）
  - 实测：scroll 2000 → ribbon `on lit` 1 → 1.8s 后 `on` 0.22；thread 组 0.13 / 1 / 0.16 随滚动切换。
- 回归：validate 18 refs / 68 ids；撞车 / 对比度 / doc_numbers 全 PASS；`docs/DESIGN-SYSTEM.md` 补第 8 节「一根线」。

---

## site v3.2.31 — 2026-12-16（织面跟随带金线跟 token：JS 里硬写的 #8C6A20 → #85631C）

- `#ribbonSvg` 第二条金线（缩微负荷曲线已走段）在 site.js 里硬写 `#8C6A20`（旧金）→ `#85631C`，与 `--gold` 统一。
- 实测：滚到 2500 后 `#ribbon` 有 `on`，`#ribbonSvg path` stroke = rgba(22,20,15,.30) / `#85631C`，`#ribbonLbl` = 24%。
- 回归：validate 18 refs / 68 ids。

---

## site v3.2.30 — 2026-12-16（首屏入场收成一条时间线 + 图版签名统一）

- **首屏入场**：7 条各写各的 animation（.8/.9/.95/1s，延迟 0/.06/.3/.4/.45/.52/.62）→ 一条时间线：
  `--at` 站点 × `--tl-step` 70ms（runhead 0 · kicker 1 · seal 4 · lead 5 · vside 6 · cta 7 · meta 8）；时长统一 `--t-4`；
  h1 逐字：`--tl-start` 60ms + 每字 65ms，时长同 `--t-4`。
  实测 1440：computed delay = 0 / .07 / .28 / .35 / .42 / .49 / .56 s，h1 .06 s；animationName 逐项对；无 pageerror。
- **图版签名**：01–08 统一「图版 NN — 题名」；01 / 07 / 08 的编号改金 mono（新 `.pn` 规则），02–06 编号后补「—」。
  实测 8 个 `.pn` 色值均为 rgb(133,99,28) = `#85631C`，字族 JetBrains Mono。
- `docs/DESIGN-SYSTEM.md` 补两行：时间线参数 + 图版签名规矩。
- 回归：validate / doc_numbers / 撞车 / 对比度 / 溢出三档全 PASS；截图重拍无 console error。

---

## site v3.2.29 — 2026-12-16（刻度收编：字阶 17 支 + 节拍四档；两态补齐；对比度扫描）

- **字阶进 token**（`:root` 新增 17 个 `--fs-*`）：文本主尺 6 级 `--fs-1..6` = 10.5 / 12.5 / 14.5 / 16 / 18 / 22px；
  展示阶 lead / h3 / h3-xl / h2 / h1 / h1-sm / cover / num / giant / seal(40) / card(32)。
  原 35 种散写 font-size 全部归并（9–11→10.5，11.5–13→12.5，13.5–15→14.5，15.5–17→16，19→18，20→22）；
  两处 `font:` 简写里的 9.5px / 11.5px 也捞进来了；例外：SVG 内 26px、3.3em 首字、.92em code。
  回归时抓到一处换行：`.seal small` 9→10.5 后「Looms grid」折成两行 → 补 `white-space:nowrap` + letter-spacing .22→.12em。
- **节拍进 token**：`--t-1` .18 / `--t-2` .3 / `--t-3` .6 / `--t-4` 1s；全页 transition 的 17 种散时长（.1–1.1s）归四档；入场与循环动画未动。
- **两态补齐**：8 处 hover 变色/变边但基规则无 transition → 补上（nav a、.gh、.cmp-in button、.toc-row .tt、.ver .dl、
  .cmd-bar button、.tune-head button、.tune-ctl .pp）；`:active` 统一「纸被按下去 1px」（.btn / .chip / 播放键 / 询问卡按钮 /
  .lb-x / .lb-nav / 文本按钮等 11 类）。
- **新增 `tools/qa_contrast_scan.py`**：WCAG 相对亮度，逐个文本元素算（rgba 合成 + 背景向上合成）；
  1440 与 390 各 350 个文本元素 → 0 不达标；负测试：把 ink-3 调回 .20 能报 31 条。
- **新增 `docs/DESIGN-SYSTEM.md`**：色/字/时/态/闸门的判案依据（含对比度与归并表）。
- 回归：validate 18 refs / 68 ids 无缺；溢出 1440 / 980 / 390 均无横溢；qa_site 无 console error；撞车扫描 PASS。

---

## site v3.2.28 — 2026-12-16（对比度实测校正：墨三阶 + 文字金；撞车扫描入 tools）

- 对比度按 WCAG 相对亮度实测（纸底 #F3EFE2）：
  - `--ink-3` .42 → **2.67:1**（不过 AA 4.5）→ .60 = **4.58:1**；`--ink-2` .68 → .74 = **6.88:1**。
  - `--gold` #8C6A20 = **4.35:1**（11px 品牌标 / 10px 图版编号 / 11px 版本 tag 用它当字）→ 改 #85631C = **4.81:1**；404.html 同值同改。
  - 记录：朱 #A63427 = 5.81:1、靛 #2C5F6B = 6.18:1，可当字。
- 新增 `tools/qa_collision_scan.py`：两层判据——① 隐形拦截器（absolute/fixed、opacity<.05、pointer-events 不是 none 且 ≥20×20）
  ② 视口内按钮/链接中心被别的元素盖住。Playwright 实跑 docs/index.html：隐形拦截器 0、被盖 0 → PASS。
- `.zoom` 隐藏态补 `pointer-events:none`（悬停 / 聚焦才 auto）——上轮全页扫描的唯一残留。
- 回归：build + validate（18 refs / 68 ids 无缺）+ `doc_numbers --check` 一致。

---

## site v3.2.27 — 2026-12-16（修「暂停键点不动」：隐形询问卡挡在播放器上 + 两处可关）

- 根因：`.tune-ask` 只靠 `opacity:0` 隐藏，没写 `pointer-events:none`——那张看不见的询问卡（z-index 72）
  仍盖在播放器面板（71）下半区，点暂停键实际落在 `tuneAsk` 上。
  修：`.tune-ask` 基础态 `pointer-events:none`，`.tune-ask.on` 才 `auto`。
- 实测：`#tunePP` 中心 / 四角（34×34 内）均命中 `tunePP`；中心点击 paused False→True，角落点击 True→False。
- 顺带：询问卡 Esc 可关；点卡外空白也可关（不记「不用」）。
- 巡检：全页扫 absolute/fixed 隐形但可点的元素 → 只剩 `.zoom`（hover 才显形，点击动作与点图一致）。

---

## site v3.2.26 — 2026-12-16（细节收尾：404 页纸本化 + 悬停三态补齐）

- docs/404.html 重做为纸本「织样册」风：透印 404 水印 + 朱印「织」+ 断线图饰 + 回卷首按钮；
  自包含无外部依赖（GitHub Pages 任意深路径都能用），移动端隐去副标与印章
- 悬停补齐：图版缩略图 hover 浮起 2px + 图 1.04 缩放 + 投影；热点朱点 hover 放大 1.14；
  外链 / 页脚下划线加过渡
- 回归：构建 + validate 18 refs + node --check + doc_numbers 一致；404 桌面/手机截图实拍

---

## site v3.2.25 — 2026-12-16（播放态细节：唱片转起来 + 均衡器 + Esc 收面板 + 悬停小动）

- 播放中：右下角音乐 FAB 的音符随播放旋转（3.2s/圈），暂停即停；`aria-label` 变「小曲播放中…」
- 小曲面板标题旁加三根金色均衡器条（播放中起伏，暂停静止）；Esc 关闭面板并把焦点交回 FAB
- 悬停细节：目次序号右滑 2px；版本卡「推荐」朱印悬停轻转 + 放大
- `prefers-reduced-motion`：旋转与均衡器动画关掉
- 回归：validate 18 refs、node --check、doc_numbers 一致；Playwright 实测 `tuneSpin` / `eqBar` 生效、Esc 关面板

---

## site v3.2.24 — 2026-12-16（落地页精细化打磨：移动端图面可读性、小曲不抢开场、a11y 细节）

- 移动端首屏织图：轴标字号 11→26（SVG 单位，屏上 ~8px）且隐藏顶部两条细小统计文字（改由 hero-meta 承担）；
  `h1` 最窄屏下限 30→26px；目次标题移动端 15.5px（不拆字、不折行）。
- 「那首小曲」不再开场即弹：自动播放被浏览器拒后，等用户第一次滚动 / 点按 / 按键（或 9 秒无操作）再问；
  点「不用」同步 `want=false`。
- a11y：导航当前项加 `aria-current="location"`；复制命令加 `aria-live` 播报（「命令已复制到剪贴板」）。
- 回归：validate / node --check / doc_numbers 一致；Playwright 390px：无互动不弹问、首次滚动后弹问、轴标可读。

---

## site v3.2.23 — 2026-12-16（二轮审查整改：五模块文档补齐、PYPI 示例签名、demo 扩到 12 模块）

- 二轮审查发现：v3.2.12 新增的 5 个模块（battery / sensitivity / trace / pareto / casefile）在
  `algorithms/README.md`、`algorithms/__init__.py`、`PYPI-README.md` 里仍写「七个模块」且无说明。
  - 三处文案改为「十二个模块」；`algorithms/README.md` 新增「v3.2.12 新增五个模块」一节。
  - `examples/algorithms_demo.py` 新增 5 个 demo（battery/sensitivity/trace/pareto/casefile），
    从 7 模块扩到 12 模块，实跑通过。
  - `PYPI-README.md` 的示例代码 `periods=…/prices=…/capacity_kwh=…/power_kw=…` 是旧签名，照拄即
    TypeError → 改为 `buy_price/sell_price/batt_kwh/Pmax` 并实测可行（收益 183.00 元）。
  - `docs/assets/architecture.svg` 旧数（36,245 行 / 7 个模块 / Fusion v2.3.8）→ 36,423 / 12 / v2.3.40。
- 报告：`%HANAKO%\reports\LoomGrid-二轮深度审查-20261216.md`（含上轮 19 项复核 + 五模块逐块审查
  + 仓库多维度复核）。

---

## site v3.2.22 — 2026-12-16（数据口径刷新：公开图版与现行最优调度对齐——¥1,663 / 充 3,032）

- 发现：落地页与 README 上标注「optimal_dispatch_lp 真解」的 1,676 / 2,989 是**期末 SOC 闭环约束生效前**
  的旧缓存；现行 `optimal_dispatch_lp`（要求 `soc[T-1] == soc_init*E`）对同一工况给出 1,663.33，
  充 3,032 / 放 2,736 kWh。
- 重跑四个数据脚本：`hero_data.py`（3032 / 2736 / ¥1663）、`engines_data.py`（LP 3,032 / ¥1,663；
  逐日仿真 2,189 / 1,653 / ¥1,199；贪心 0 / 38 / ¥11）、`compare_data.py`（默认工况 LP 1663.3 / 仿真
  1198.8 / 贪心 11.4）。`docs/assets/hero_data.js`、`docs/assets/compare_data.js`、
  `tools/demo_anim/*.js`、`tools/readme_paper/*.js` 同步。
- 数字更新：落地页 hero 统计条 / 引擎表 / 配置器默认值；README 图版 01 注释与三引擎表；PYPI-README；
  重渲染 `assets/readme/plate-01-day.png`、`plate-02-engines.png`、`docs/assets/engines.webp`。
- 注释同步：`engine_common.py` 的「¥1676 对得上」→ ¥1663；`engines_data.py` 标注旧值作废。

---

## site v3.2.21 — 2026-12-16（落地页 + README 打磨第二波：分享卡 / 朱印图标 / 纸本三引擎图 / 标点不掉行）

- 落地页 `docs/index.html`：
  - `og:image` 换新 1200×630 纸本卷首卡（`docs/assets/og.png`，源 `tools/readme_paper/og_card.html`）；
    补 `twitter:title/description/image` 与 `og:image:alt`
  - 站点图标换朱印「织」（`docs/assets/seal.png`），favicon / apple-touch-icon 同步
  - 三引擎图版换为纸本版（`docs/assets/engines.webp`，2000×640，源 `docs_engines.html`）
  - h2 拆词：标点贴在前一个字组上，`text-wrap:balance` 不再出现行首逗号
  - 图版编号统一「图版 01」
- README：界面实拍四组加编号（图版 07–10）；文档表加入 `tools/readme_paper/`；卷末加「回到卷首 ↑」
- `tools/readme_paper/` 新增 `og_card.html` / `docs_engines.html` / `render_docs_assets.py`（落地页三件套生成脚本）

---

## site v3.2.20 — 2026-12-16（README 纸本画册版：版面重排 + 七张新图版 + 充放动画重绘）

- README 版面重排：朱印「织」+ 题头 → 深墨卷首 banner（可点进在线版）→ 四行速览 → 图版 01 一日 →
  图版 01·织入（新纸本动画）→ 目录 → 正文。
- 新增纸本画册图版（由 `tools/readme_paper/` 的 HTML → Playwright 2× 光栅化 → `assets/readme/`）：
  `banner.png` / `seal.png` / `plate-01-day.png` / `plate-02-engines.png` / `plate-03-architecture.png` /
  `plate-04-trust.png` / `plate-05-flow.png` / `plate-06-versions.png`；与落地页同一套纸本视觉语言。
- `assets/demo.webp` 重绘为纸本版（仍然复用 `optimal_dispatch_lp` 真解；旧深色 dashboard 版不再引用）。
- 界面实拍改为两栏图版表：数据接入 / 负荷构造 / 分析与出图 / Fusion 四组。
- 正文补入图版：新增「从电表到方案」一节（图版 05）、三引擎（02）、四层架构（03）、四道闸门（04）、
  两条路线（06）；架构图数字取实算（36,423 行 · 99 个类 · 12 个算法模块）。
- 清掉陈数：核心算法「八个文件」→「十二个模块」；架构「7 个模块」→ 12；English summary `seven` → `twelve`。
- 新增 `tools/readme_paper/`（HTML 模板 + `render_readme.py` + `render_demo.py` + README）；
  `.gitignore` 放行 `assets/readme/*.png` 与 `tools/readme_paper/*.html`，忽略字体/帧缓存。

---

## site v3.2.19 — 2026-12-16（落地页第五版：深度打磨——入场编排 / 可跳过加载序 / 移动端重排）

- **首屏入场编排**：runhead / kicker / 朱印 / 竖排边注 / 副标 / CTA / hero-meta 在 `entered` 后按
  0.06s→0.62s 依次落位（translateY 14px + fade；朱印从 .82 缩放入位），加载序遮罩上卷时一并向上下落；
  reduced-motion 全部直出。
- **加载序可跳过**：任意点按 / 按键立即跳过，底部脉冲提示「点按任意处 · 跳过」；跳过同走 veil 上卷 +
  字标 FLIP；新增 NotoSerifSC-600 预加载，减少字标闪换。
- **移动端重排**（390px 实测）：h1 字号 clamp(30px,8.2vw,44px) 消除句号孤行；CTA 竖排撑满；runhead
  右英文隐藏；引擎表 `.en` 隐藏；配置器 `.crow` 改「名 / 数字 / 百分比一行 + 条下一行」；价差行标签独占
  一行后滑块与数值同行；TOC 头允许换行。
- **配置器复位**：新增「复位」按钮（回 2000 kWh / 400 kW / 0.90 元，同步 chips 的 aria-checked 与
  tabindex）。
- **排版与性能**：h2 `text-wrap:balance`、lead `text-wrap:pretty`；图版与 engines 图补 width/height +
  decoding=async（防 CLS）；页脚加「回到顶部」。
- 回归：validate / node --check / doc_numbers --check 全绿；桌面 + 390px iframe 实测。

---

## site v3.2.18 — 2026-12-15（落地页「纸本 · 织样册」第四版：加载序「穿经」+ 一线牵 + 章号大水印）

- **加载序「序 · 穿经」**：深墨底 + 96 根金经线（亮度随电价）+ 负荷曲线用金线描出（pathLength 归一化）
  + 朱砂梭子沿曲线行进 + 百分比计数 + LOOMGRID 字标随梭子显影；结束时遮罩整幅上卷，字标 FLIP
  飞入页眉品牌位并淡出，h1 逐词升起、首屏织面同时开织。一会话只出现一次（sessionStorage），
  二次载入直入页面；`?pre=1` 可强制重看，reduced-motion 跳过；7s / 9s 双重兜底。
- **一线牵（跨章串联）**：固定层 SVG 在每两章之间画一根朱线——从上一章收尾元素左下角起线，
  沿左侧装订线下行，收进下一章标题左上角；滚动进度驱动（pathLength + getPointAtLength），
  线头一粒红点，抵达时在目标处扩散一圈。五段：hero 页脚数字→第一章 / 步骤表→第二章 /
  图版墙→三引擎图版 / 配置器→验证数字 / 命令块→下载卡。窄屏与 reduced-motion 不画。
- **章号大水印**：每章一枚 1px 描边的巨型汉字章号（一~五）压在右上，支持 scroll-driven 时随滚动
  漂移（16%→-12%），小屏隐藏。
- **细节**：配置器金额数字换档 240ms 缓动（rAF，取消前一次）；灯箱左右划动换图 + 换图微 fade +
  图片禁拖拽；h1 金色字悬停划下划线；顶栏滚动后加投影；首屏探针加朱红追踪环。
- 回归：构建后 JS 语法检查、id 检查、标签平衡、doc_numbers --check 全绿；浏览器实测加载序、
  跳过逻辑、五段线程路径、bignum。

---

## site v3.2.17 — 2026-12-15（落地页「纸本 · 织样册」第三版：上一版的细节全接回来，再往上做）

- docs/index.html（约 40 KB → 110 KB，仍单文件）在 v3.2.16 纸本美术上恢复并重做上一版丢掉的全部交互细节：
  - **首屏织面**：24 根经线逐根亮起 → 电价带淡入 → clip 织入 + 朱砂梭子沿曲线前行 → 轴标淡入；
    悬停探针读时刻数据；**A/B 双针**：点两处落针（键盘 ← → / Enter / Esc），图下展开对比台账
    （负荷 / 电价 / SOC 的差值与方向），第三针清空重来；aria-live 播报。
  - **织面跟随带**：滚出首屏后顶部垂下缩微织面（电价经线 + 负荷线 + 已读段金线），朱砂梭子与
    百分比随阅读进度行进，停滚 1.4 s 淡出；左侧显示当前章节。
  - **图版墙**：主图 + 5 枚缩略 tablist（←→ / Home / End、逐张落位入场）；轻 3D tilt；**朱点旁注**
    （5 幅 19 个标注点，悬停 / 聚焦出注）；**灯箱**：FLIP 放大与收回、←→ 切换、Esc / 遮罩关闭、
    Tab 焦点循环、计数与图注，放大的图版里旁注仍在。
  - **三引擎**：恢复 engines 图版；表内「相对 LP」加长度条入场展开；配置器升级为 6×4 分档按钮
    （role=radiogroup + 方向键）+ 价差滑杆（0.40 / 0.60 / 0.80 / 0.90 / 1.10 刻度，网格间线性插值并在
    年化行标注）+ 三条对比条 + 年化（×365）行。
  - **验证章**：数字进入视口滚数；恢复被 v16 删掉的**四层架构**（纸本内联重绘，数字取 doc_numbers 实算：
    12 个算法模块 / 3,290 行）；新增一条命令块（`python tools/run_all_tests.py --core`）与一键复制。
  - **下载卡**：恢复规格行（代码 / 包体 / 引擎：Fusion 9,533 行 · 143 MB；Ultra 36,423 行 · 273 MB）。
  - **那首小曲**：We Never（Remix）— Hi Noise 以纸本圆形 FAB 回归：96 点波形（已唱段描金）、进度环、
    进度条 / 音量可拖、浏览器拒自动播放时弹「放一首吗」（记住「不用」）、localStorage 记音量。
  - **全页动效 / 质感**：h1 两字一组逐词上升；h2 拆词逐字浮现；章节标题线扫入；hero 柔光随指针；
    纸絮浮尘（canvas 30 粒，隐藏页暂停）；`@media print`；`noscript` 静态回退；修正导航 `.on` 无样式。
  - 文案口径：第一章首段「8,760 行」改为与 15 分钟粒度一致的「35,040 行」，并加旁注。

---

## site v3.2.16 — 2026-12-15（落地页「纸本 · 织样册」第二版：更高级）

- docs/index.html 再次重设计：**纸本 edition**（象牙纸 #F3EFE2 · 墨 #16140F · 金 #8C6A20 · 朱 #A63427 · 靛 #2C5F6B）
  —— 宋体大标题（嵌 Noto Serif SC 子集 woff2，400/600/700，约 144KB×3，OFL）；
  朱砂「织」印、竖排边注、运行页眉/页脚、目次（CONTENTS）带点线引导、首字下沉、图版编号、
  双线/单线印刷规则、章节「第 N 章 · 英文小标」、纸纹噪点（去 mix-blend 保截图性能）、
  plate 式图版框与 captions、表格改 ledger 风、下载卡「推荐」朱印。
- 交互/动画：标题逐行 mask 上升（h1 .ln span rise 1.1s）、滚动 reveal、阅读进度红线（朱）、
  导航下划线滑入、图版 hover 金边浮起、步序 hover 缩进、hero SVG 织图（探针 + clip 织入）、
  配置器、reduced-motion 降级、skip-link、focus-visible。
- 标题字号调 clamp(36px,6.6vw,96px) + nowrap 修掉「方案。」折行。
- docs/assets/fonts/：NotoSerifSC-{400,600,700}.woff2 + fonts.css；LICENSE-OFL 随行。

---

## site v3.2.15 — 2026-12-15（落地页「织机 Loom」重设计 + README 导读重排）

- **docs/index.html 全面重写**（138.9 KB → 约 40 KB，单文件）：「织机」方向——黑底 + 宋体 editorial
  标题 + 金线/冰蓝双色；hero 是一幅 SVG 交互织图（96 点负荷 / 电价带 / SOC，指针探针读出时刻数据，
  载入时 clip 织入动画）；三引擎表 + 「自己调一套配置」配置器（COMPARE_DATA 6×4×5 网格）；
  五张界面实拍 gallery；四个验证数字；Fusion v2.3.40 / Ultra v3.2.9 下载卡；滚动 reveal +
  阅读进度线 + 导航高亮；prefers-reduced-motion 降级；键盘 focus-visible / skip link。
- **README**：badge algorithms 8→12 modules + accuracy-18_anchors；hero 下加「一眼看懂」四行表
  （它做什么 / 凭什么信 / 怎么用 / 不许诺）；目录加 METHODOLOGY · ACCURACY · ROADMAP；doc 表修正 12 模块。
- doc_numbers 的两个 index 声明句（个验证脚本 / 项 CI 断言）保留在新页面 .nums 块（正则兼容）。

---

## v3.2.14 — 2026-12-15（optimal 标志 + 8760 复测最优 + ci_local 门禁）

- `optimal_dispatch_lp` 返回新增 `optimal: bool`（True=求解器最优；False=time_limit 下的可行解）；
  message 也区分「MILP最优解」/「MILP可行解·时限」。verify_invariants 增 1 项（27 PASS）。
- 8760 月度需量复测：**82.2 s，optimal=True**（上次 82.7 s 也求解到最优）。
- `tools/ci_local.py`：本地一键门禁（7 套 verify + doc_numbers --check + ruff + mypy）。
- 数字对账：Ultra 36,423 / 3,290 行 / 109,964 / 54 断言。

---

## v3.2.13 — 2026-12-15（ROADMAP 续推：rainflow 4 点法 / LP 变压器约束 / 8760 耗时实测 / 英文方法论）

- **battery.rainflow_count_4point**（ASTM E1049-85 4 点法）：与 3 点法 `rainflow_count` 并存；
  30 组随机序列两法 EFC 一致（verify_algos_package ⑱ 3 项 PASS）。
- **optimal_dispatch_lp(transformer_capacity=…)**：净购电 `load + ch − dis ≤ cap` 约束（可选，默认 None 旧行为）。
  verify_invariants §9 3 项（600 时净购 ≤600；不传可 >600；负荷 900>600 不可行如实报）。
- **8760 月度需量 MILP 耗时实测**：744 点 1.0 s / 2160 点 2.9 s / **8760 点 82.7 s（可行，未超 120 s 时限）**。
- **docs/METHODOLOGY_EN.md**：英文摘要版方法论（核心公式+边界）；README 文档表加入口。
- ROADMAP 状态更新；doc_numbers（Ultra 36,420 / 3,288 行 / 109,961 / 53 断言）一致。

---

## v3.2.12 — 2026-12-15（可信层 + 模型深度 + 交付层）

面向「行业顶尖」的一轮：把「算得对」做成可证明、可复算、可溯源的东西；补模型深度与交付件。
algorithms 包 3.2.4（12 个模块：原 7 + battery/sensitivity/trace/pareto/casefile）。

### 一、可信层

- **docs/METHODOLOGY.md** —— 口径说明书：空间（几何定义/三模式/权重）、容量反推、
  三引擎+月度需量、MILP 容量规划、衰减、财务、loadgen、电价台账、**已知边界 7 条**。
- **docs/ACCURACY.md + tests/verify_accuracy.py** —— 18 个手算锚点（误差表、可复算）：
  A 空间 5 / B 价格 2 / C 财务 4 / D 调度 2 / E 月度需量 2 / F 衰减 2 / G loadgen 1。
- **algorithms/sensitivity.py** —— `tornado`（单因子敏感，按 span 降序）+ `monte_carlo`
  （uniform/normal 抽样 → mean/std/P10/P50/P90）。
- **algorithms/trace.py** —— `npv_breakdown`（逐年现金流/折现因子/PV，同参同值 == calc_npv）、
  `dispatch_breakdown`（ch/dis kWh、购电成本、放电收益、需量成本，合计 == revenue）。

### 二、数据护城河（电价）

- **services/tariff_ledger.py** —— 33 省电价政策台账：`ledger / ledger_rows / lookup(省,年,月) /
  stale`（source/checked/note/usable；`stale` 判 checked 超期）。tests/verify_tariff_ledger.py 12 项。
- **市场化电价**：`buy_price/sell_price` 任意序列即现货场景；METHODOLOGY §7.4（1656 号文）；
  examples/spot_price_demo.py。

### 三、模型深度

- **algorithms/battery.py** —— `rainflow_count`（turning-point 3 点法 ASTM E1049-85 简化）、
  `soh_curve_from_cycles`（EFC × DoD^0.8 × Arrhenius）；`multi_year_dispatch(soh_curve=...)` 接入。
- **algorithms/pareto.py** —— `efficiency_curve`（负载率→效率经验曲线）、`capacity_sweep`
  （候选容量逐个数 NPV/回收期）、`pareto_front`（非支配集）。

### 四、交付层

- **algorithms/casefile.py** —— case JSON（validate / save / load / run_case / make_demo_case）。
- **tools/loomgrid_cli.py** —— `demo` / `run` 子命令（存→读→算一条命令）。
- PyPI-ready：wheel 3.2.4 构建通过、15 文件（check_wheel 口径）——`check_wheel.py` 的 EXPECTED
  需同步到 15 文件（改 `.github/workflows/*` 需 workflow scope，此条待补）。

### 五、工程 / 社区

- **ROADMAP.md**（P1 外部对拍 → P2 政策历史台账 → P3 模型 → P4 交付 → P5 工程）；
  新增 `.github/ISSUE_TEMPLATE/case_submission.yml`（对拍 case 提交模板）。
- **pyproject**：`[tool.ruff]`（select E,F；ignore E701/E702/E501；per-file F811）、
  `[tool.mypy]`（5 个新模块，follow_imports=skip）—— ruff 全清、mypy Success。
- README 文档表增 METHODOLOGY / ACCURACY / ROADMAP 入口；数字重算（3,229 / 120 脚本 /
  Ultra 36,408 / 109,949 / algo_modules 12）。

### 验证

verify_invariants 23 / math 12 / parity 15 / algos_package 95 / properties 15 / accuracy 18 /
tariff_ledger 12 全 PASS；doc_numbers --check 一致；ruff clean；mypy clean。

---

## v3.2.11 — 2026-12-15（算法层优化：向量化 / 去重 / 月度需量 / 衰减进调度 / 特征打分 / 行业目录）

algorithms 包的一轮工程 + 建模优化。默认行为不变（旧测试全绿）；Ultra 同源函数同步改。

### 一、工程级

- **periods_to_price_series 向量化**：O(点数×时段数) Python 双层循环 → 一次分钟数 + 布尔掩码。
  8760 标签：132.7 ms → 17.4 ms（7.6×，旧/新结果 `Series.equals=True`）。Ultra 同步。
- **simulate_daily_dispatch 去内层搜索**：预计算每时刻时段类型（原来「天×点×段」≈21 万次判断）。
  365×96：62.5 → 48.2 ms；30 组随机输入 old/new 最大差 0.0。Ultra 同步。
  （复核：compute_segmented_spaces 本来就已经按天向量化，0.7 ms/365×96 —— 原计划里的
  「spaces 向量化」说法撤回。）
- **抽 algorithms/_common.py**（414 行）：PeriodType / LRUCache / _parse_min / _to_hour（扩展版）/
  _canon_period_type / _normalize_periods / _expand_overnight / _normalize_time_column_name
  在 spaces / dispatch / diagnostics 各抄了 3 份 → 合并成 1 份（try 相对 import，失败回退绝对）。
  各模块 58 条 import 的未用前导（40+ 条从未用）→ AST 清理。7 模块 3292 → 2824 行（含 _common）。
- **type hints**：公共 API（spaces / dispatch / loadgen / diagnostics）补注解；Ultra 同步。
- **tests/verify_properties.py**（新增）：固定种子的随机属性测试（15 项）——periods 幂等/暴力一致、
  spaces 非负/daily==分段/容量线单调、LP 界/互斥/守恒/闭合/收益非负、NPV@IRR≈0、primary_key。
- **tools/bench_algorithms.py**（新增）：8 项基准（8760 价序列 / 365×96 空间与仿真 / 9604 LP / …）。

### 二、建模级

- **optimal_dispatch_lp 月度需量**：新增 `month_index` 参数。给定时按月各一个 peak 变量
  （需量电费 = demand_rate×Σpeaks；demand_limit 逐月）；返回新增 `peak_demands` dict。
  None → 与旧行为逐值一致。verify_invariants §8 4 项回归。
- **衰减接进调度**：新增 `dispatch.multi_year_dispatch(...)` —— 用 diagnostics._estimate_degradation
  的 SOH 曲线，逐年以「容量×SOH」重跑 optimal_dispatch_lp → 逐年收益 + total + npv。
- **DispatchParams**（dataclass）：三引擎共用一份默认（eta_c/eta_d/soc_min/soc_max/soc_init/
  dt_hours；eta_roundtrip 派生；lp_kwargs / greedy_kwargs / simulate_kwargs）。
- **行业匹配真打分**：analyze_load_fingerprint 增 `features`{peak_valley_ratio, load_factor,
  cv, night_share}；match_fingerprint_to_industry 有 features 时按加权特征距离打分
  （0.35/0.25/0.20/0.20，score=100/(1+d)）；无 features 回退旧标签映射。
- **统一行业目录**：loadgen 增 `INDUSTRY_DIRECTORY`（25 条，来自 services/loadsim 模板 +
  loadgen 的 10 个 par/lf/cv/base_load）、`INDUSTRY_ALIASES`（7 个别名）、`list_industries()`。
- **分层时段展开**：`periods.expand_month_periods(seasonal, month)` —— 季节分层时段 → 当月平铺。

### 验证

verify_invariants 23 / verify_algorithms_math 12 / verify_alg_parity 15 (WARN 1) /
verify_algos_package 76 / verify_properties 15 全 PASS；doc_numbers --check 一致。

---

## 未发版 · 2026-12-15（Ultra 源码 + algorithms 3.2.3：开源审查修复）

对 2026-12-15 开源仓库审查出的缺陷做的一轮修复。改了 `algorithms/`（loomgrid-algos 3.2.3）与 Ultra 的同源函数
（保持 verify_alg_parity 一致）；Fusion 未动。

### 一、algorithms/milp.py：三个数据类丢 @dataclass（P0）

`MilpDevice / MilpConfig / MilpResult` 在 AST 剥离时丢了装饰器 → `MilpDevice(capacity=…)` 直接
`TypeError: takes no arguments`，整个 milp 模块对外不可用；`__post_init__` 也永不执行。
主程序 Ultra 里的同名类有 `@dataclass`，可证原意。补回三个装饰器；`verify_algos_package`
新增 ⑦ 节：MilpDevice 构造 / MilpConfig 默认容器 / 24 点小算例 solve_milp_capacity → optimal。

### 二、optimal_dispatch_lp：互斥、期末闭合、稀疏（P1）

旧版 `linprog` 有三处建模缺口：
- 无充放互斥 → `sell_price > buy_price` 时 96/96 时段同时满功率充放套利（实测 rev 3154.5）
- 无终值约束 → soc_init=0.5 把期初 450 kWh 库存白卖到 soc_min（1123 vs 981 元/日，一天虚增 142 元）
- dense A_ub → T=8760 约 7.4 GB 内存（会 OOM）

改用 `scipy.optimize.milp`（HiGHS）+ scipy.sparse：y[t] 二值互斥、`soc[T-1] == soc_init*E` 日循环闭合、
需量约束保留。Ultra 同源函数同改。verify_invariants 第 6 节 4 项回归。

### 三、greedy_dispatch_annual：满 SOC 时弃电不记账（P1）

`curtail` 记账原先包在 `soc < soc_max` 里；soc 满时整块跳过 → surplus 丢 2400 kWh 不记弃电
（total_gen 14400 / direct 12000 / curtail 0，不守恒）。移出条件；第 7 节回归：残差 0。

### 四、match_fingerprint_to_industry 永假（P1）

映射表 key 是英文 id（'continuous_process'…），primary_tag 是中文 emoji 串 → `==` 恒假
→ 永远返回 ('电子制造', 50)。为 analyze_load_fingerprint 增加 `primary_key` 字段，
match 用 primary_key（并兼容只有 primary_tag 的旧结果）。两份代码同改。

### 五、algorithms/spaces.py 同步 core v2.3.40 几何口径（P1）

algorithms（=Ultra 3.2.9 口径）仍是旧式：放电 `min(负荷, 容量线)` 封顶、四个分支乘 0.93。
按用户 2026-11-10 的几何定义（放电 = 负荷与 X 轴围成的面积，不封顶；空间是纯物理量不乘 η）
同步到 core v2.3.40：`compute_segmented_spaces` 换成 core 版实现（含 C1 invalid_mask）；
`compute_daily_spaces` 改为复用 segmented 求和（消除 1.3% 双实现差）。
verify_algos_package ② 改为「逐值相等」、③ 放电 186→200；verify_algorithms_math 2325→2500；
verify_alg_parity 的 KNOWN_DRIFT 改写（algorithms 新口径 vs Ultra 旧口径，有意未同步）。

### 六、finance：calc_irr 二分兜底 / calc_lcoe / FinanceEngine deprecated

- README 曾承诺 brentq 兜底，实际全仓库没有 → 加手写二分（[-0.99, 10]，不引入 scipy）
- README 列 LCOE 但无实现 → 补 `calc_lcoe(total_cost, total_energy_kwh)`
- FinanceEngine docstring 注明：与 calc_* 是两套，默认值与参数顺序都不同（新代码用 calc_*）

### 七、periods：分层（季节）时段格式不再静默 []

`_normalize_periods([((1,2,3), [(0,8,'valley')])])` 原会静默 return [] → 显式 ValueError。
（该格式是 PROVINCE_TARIFF_DB 的数据结构；使用前需按月份选一套。）

### 八、bridge_ultra_to_milp / docstring

`_price_of_type` 补「峰」中文词（原只认 尖/peak）；`_get_price` 支持 'HH:MM' 端点；
dispatch 两处 docstring 改对（DOD 默认 5~95%、dt_hours<=0 抛 ValueError）。

### 九、文档数字

README 行数表（periods 295 / spaces 704 / dispatch 765 / milp 429 / finance 259 / diagnostics 578
/ 合计 3,292）、Ultra 36,327 行 / 合计 109,868、tests/README（117 脚本 / 40 断言 / 15 parity）、
README 重复句与示例签名、algorithms/README 的 demo.py 路径与 brentq/LCOE 表述。
版本号：loomgrid-algos 3.2.2 → 3.2.3（__init__ + pyproject）；Ultra 只改源码、未打包发 Release，ULTRA_VERSION 仍 3.2.9。

### 验证

verify_invariants 19 / verify_algorithms_math 12 / verify_alg_parity 15（2 条 WARN 已改登记）/
verify_algos_package 56 全 PASS。

---

## v2.3.40 — 放电空间口径：从「封顶在容量线」改为「负荷与 X 轴围成的面积」

这一版只改一条公式，但它是业务链最上游的一个数：
**放电空间从今往后不再被容量线封顶。**

### 一、用户给的定义

> 在负荷曲线已经绘制出来的时候，人工计算充电空间就是算在充电时段中，
> 容量线和负荷曲线围成的面积；放电空间就是计算在放电时段中，
> 负荷曲线和 X 轴围成的面积。
>
> 如果像光伏返送的时候，负荷曲线就会处于 X 轴以下，那么这个时候光伏返送
> 的电量计算方式就是所有处于 X 轴以下的负荷曲线和 X 轴围绕成的面积，
> 所以光伏返送的电就算是另一种充电空间。

两句合起来是三个几何量：

```
充电空间 = Σ max(容量线 − 负荷, 0) × dt     充电受「上限」约束（容量线）
放电空间 = Σ max(负荷, 0)        × dt     放电受「下限」约束（X 轴）
光伏返送 = Σ max(−负荷, 0)       × dt     它是充电的一种来源
```

**两侧不对称是设计如此**：充电不能超过申报需量，放电放到零为止。

**返送不需要单独加进充电空间**——负荷为负时，
`max(容量线 − 负荷, 0)` 自动等于「X 轴上方余量 + X 轴下方返送」：

```
容量线 300、负荷 −200 → 300−(−200) = 500
                     = 300（容量线到 0）+ 200（0 到 −200）
```

实测四个负负荷档位，充电空间的拆解与手算全部吻合（含端点权重 1/8）：

```
负荷    -50  充电 2768.8 = 上方余量 2375.0 + 返送  393.8
负荷   -100  充电 3162.5 = 上方余量 2375.0 + 返送  787.5
负荷   -200  充电 3950.0 = 上方余量 2375.0 + 返送 1575.0
负荷   -400  充电 5525.0 = 上方余量 2375.0 + 返送 3150.0
```

### 二、旧实现错在哪

`core/spaces.py` 的 Mode A 放电分支写的是：

```python
space += np.sum(np.minimum(pos_sub_load, cap) * seg_dt, axis=1)
```

多封了一层 `min(…, cap)`，等于把「向下到 X 轴」改成了「向下到容量线」。

实测（峰段 18-22，容量线 300，其余时段 200，充电段 0-8 负荷 100）：

```
峰段负荷    手算(与X轴)   新实现    旧实现
   100        412.5      412.5     412.5
   200        800.0      800.0     800.0
   300       1187.5     1187.5    1187.5    ← 恰好等于容量线，看不出差别
   350       1381.2     1381.2    1187.5
   500       1962.5     1962.5    1187.5    ← 旧实现恒定
   800       3125.0     3125.0    1187.5    ← 旧实现恒定
```

`min(load, cap)` 在 `load > cap` 时恒等于 `cap`，
再乘 3.875h 得 1162.5 + 端点 25 = **1187.5，与峰段负荷完全无关**。

**一个与输入无关的输出不可能是正确算法**——这条在 v2.3.32 就查清了，
当时记为「等用户拍板」，因为改它会让已有项目的容量建议变化。
现在用户给出了几何定义，口径确立。

### 三、改动清单

| 位置 | 旧 | 新 |
|---|---|---|
| `core/spaces.py` `compute_segmented_spaces` Mode A 放电 | `min(负荷, 容量线)` | `max(负荷, 0)`，不封顶 |
| `core/spaces.py` `space_curves_for_day` Mode A 放电 | `min(pos, cap)` | `pos`，不封顶 |
| `core/spaces.py` Mode B/C 放电的容量线约束 | `min(放电, Σmin(负荷,容量线))` | 去掉——容量线不限制放电 |

**Mode B/C 的 `min(额定功率, 负荷)` 保留**：额定功率是物理功率上限，
不是口径问题。

### 四、对既有结果的影响

容量反推取 `min(充电, 放电)` 的逐日序列，所以：

```
峰段 ≤ 容量线    放电空间不变，容量建议不变
峰段 > 容量线    放电空间变大，但取 min 后由充电侧决定
                  → 容量建议可能变大，最多到「充电空间」这个天花板
```

实测同一组数据（充电恒为 1587.5）：

```
峰段 300 → 放电 1187.5 → 日最小 1187.5（由放电决定）
峰段 500 → 放电 1962.5 → 日最小 1587.5（由充电决定）
峰段 800 → 放电 3125.0 → 日最小 1587.5（由充电决定）
```

**方向：峰段负荷显著高于容量线的项目，容量建议会变大。**
这是从「算错」到「算对」，不是规则改了。

### 五、验证

```
tests/verify_v2340_caliber.py   PASS 14 / FAIL 0
① 充电空间手算对照（200×7.875 + 100×0.125 = 1587.5）
② 六个峰段负荷逐项对账（412.5 / 800 / 1187.5 / 1381.2 / 1962.5 / 3125.0）
③ 输出随负荷单调递增（旧实现是常数）
④ 预览图回积 = 表格数字（峰段 300/500/800 三组）
⑤ 容量反推方向正确
```

**预览图与表格用同一个分支改的**，`space_curves_for_day` 的回积值
与 `compute_segmented_spaces` 的段积分逐项相等——这是预览图存在的全部意义。

### 六、为什么之前四个候选都对不上

v2.3.31 ~ v2.3.33 期间我曾列出四个候选公式（`min(负荷,容量线)` /
`max(负荷−容量线,0)` / `max(负荷,0)` / `min(负荷,额定功率)`），
因为从代码形态和旧注释里推不出唯一答案。

**根因是我一直在猜口径，而不是问。** 用户一句话（几何面积）
就消掉了全部歧义——这也是本项目的教训：**业务口径必须由用户拍板，
技术实现才归我。**

### 七、同时纠正我自己的两处误判

**误判一**：我在 v2.3.32 写过「负荷没超容量线时仍报出放电空间，应该是 0」。

错在拿「削峰量」的思路去审视。按几何定义，峰段负荷 100、容量线 300 时，
负荷与 X 轴围成的面积就是 `100 × 3.875h + 端点 25 = 412.5`——**对**。

**误判二**：我把 `min(负荷, 容量线)` 的封顶当成「可能需要保留的设计」。

实测峰段负荷从 350 涨到 800，旧实现恒为 1187.5。
**一个与输入无关的输出不可能是正确算法**——这一点当时判断对了，但不该停在那里等拍板。

### 八、一个值得记的观察

这个 bug 长期没被发现，是因为**峰段负荷恰好等于容量线时，新旧结果完全一样**
（都是 1187.5）。只有当峰段负荷明显高于容量线时才分叉。

而真实工商业项目里，峰段负荷高于申报需量是常态——
**也就是说旧实现在大多数真实场景下都是错的，只是错得很稳定（恒为 cap×时长），
看起来像个合理的数。**

---

## v2.3.39 — 静态检查：死变量与误判

用 ruff 扫 core / services / plotting / api（F401 未用导入、F811 重复导入、
F841 赋值未用），清掉 8 处。

### 一、最有价值的那个：死变量 + 误导性注释

`services/loadsim.py`：

```python
base_power = valley_power  # 基荷=谷值
```

赋值后从不使用。但这条注释会让人以为「基荷 = 谷值」参与了计算——
实际基荷是后面归一化 profile 经
`valley_power + (peak_power - valley_power) * day_profile` 重新映射回来的。

**死变量加上误导性注释，比单纯死代码更糟。**

### 二、清掉的其余 7 处

```
core/ingest.py        lru_cache 未用
plotting/curves.py    re、pandas 未用
plotting/fonts.py     re 未用
plotting/naming.py    pandas 未用
api/routes_ingest.py  get_columns_fast 未用
services/config.py    SequenceMatcher 模块级 + 两处函数内各导一次
services/export.py    asset / month 赋值后未用
```

### 三、一条我误判的，也记下来

扫描报 `services/config.py:488` 用了 `str(c)` 而函数签名是 `(self, tar, cand)`，
我以为是 NameError 级 bug，写了探针去证。

**查调用方才发现：`_bsim(tar, cand)` 的 `cand` 在 `recommend()` 里传的是
「列名列表」，`for c in cand` 遍历的是列名，不是字符串的字符。**
这个函数算的是「整份映射与这组列的总体契合度」，用途是判断历史映射
是否适用于新文件——逻辑是对的。

是我在探针里传了字符串，才把它变成逐字符比较。

**又一次「从代码形态推断语义，没先看调用方」。**

### 四、没动的 4 类

```
B904  except 里 raise 没 from   改它会动 traceback 显示
B905  zip 没 strict             Python 3.10+ 才有，向下不兼容
B007  循环变量未用               只是可读性
B008  File(...) 在默认参数      FastAPI 标准写法，误报
```

收益小、风险不对等，跳过。

---

## 验证

```
源码测试   PASS 116 / FAIL 0 / ENV 0
ruff        F401/F811/F841 全清（All checks passed!）
```

改完全部 10 个模块逐个 import 验证；`Config._bsim` 与 `_sim` 行为与改前一致。

---

## v2.3.38 — api 层补启动入口

### 一、2609 行代码没有入口

`api/` 11 个文件、28 个路由、依赖（fastapi 0.136.1 / uvicorn 0.46.0 /
pydantic 2.13.3 / websockets 16.0）全都装好了，但：

```
桌面版 import api    → 零处
启动脚本            → 没有
Dockerfile          → 没有
api/app.py __main__ → 没有
```

想跑起来只能自己记得 `python -m uvicorn api.app:app --port 8000`。
**代码是完整的，只差一个开关。**

新增 `tools/serve_api.py`：

```
python tools/serve_api.py                    # 127.0.0.1:8000
python tools/serve_api.py --port 8080
python tools/serve_api.py --dev              # 注册 /api/export/adopt
python tools/serve_api.py --host 0.0.0.0     # 局域网（有提示）
```

它做的事：设 `LGM_ALLOW_ROOTS`、切到仓库根、主检查（导入失败早报错）、
打印路由数与文档地址、绑非本机时提示「`/api/ingest/upload` 能读写本机文件」。

### 二、顺带确认 api 层自身没问题

18 个业务端点 + 3 个基础端点全部注册；空请求返回 422/4xx 而不是 500。

`/api/export/adopt` 返回 404 是**有意的** —— 它被 `LGM_DEV_TOOLS=1` 门控，
没设时路由根本不存在（不是返回 403）。注释里写得很清楚：

> 这样生产包被试探时是 404，而不是一个能扫描磁盘的隐藏端点。

实测：`/docs` 200、`/api/health` 200、`/api/simulate/templates` 200
且返回 **25 个行业模板**。

---

## 验证

```
源码测试   PASS 116 / FAIL 0 / ENV 0
```

新增专项：

```
tests/verify_api_endpoints.py   端点注册与空请求扫描
tests/verify_api_server.py      真起服务 + 打端点 + 确认能终止
```

后者不是只看进程活着——真发 HTTP 到 `/api/health`、`/docs`、
`/api/simulate/templates`，并核对模板数。

---

## v2.3.37 — 节假日超出年份范围时静默降级

### 一、2027 年起，节假日判定静默失效

`chinese_calendar` 1.11.0 **只覆盖 2004–2026**，越界抛 `NotImplementedError`：

```
NotImplementedError: no available data for year 2027,
only year between [2004, 2026] supported
```

而 `_get_day_type` 用一个 `except Exception` 把它吞成 `log.debug`，
然后落到 `dt.weekday() >= 5`：

```
2027-10-01（国庆，周五）→ weekday    应该是 holiday
2028-10-01（国庆，周日）→ weekend    应该是 holiday
```

**后果**：2027 年之后的数据，图上节假日底色画错、图例统计也错，
而且完全没有提示——用户会以为那天真的不是假日。

### 二、为什么不能靠升级库解决

2027 年的节假日安排**国务院还没发布**（通常前一年 11 月公布）。
不是库的问题，是数据客观上还不存在。

所以只能「降级 + 明确告知」：

- 探测一次库的实际覆盖范围（`_ensure_holiday_year_range`，全范围试一遍）
- 越界时 `log.warning`，写明：哪一年、覆盖到哪年、后果是什么、
  什么时候能解决（国务院公布后升级库）
- **同一年只警告一次**，不刷屏

### 三、顺手修掉的一个归纳错误

原来 `except Exception` 把 `NotImplementedError` 和其他异常混在一起。
现在单独捕获 `NotImplementedError` —— 它不是「判断出错」，
是「这一年没有数据」，语义完全不同，处理方式也该不同。

---

## 验证

```
源码测试   PASS 114 / FAIL 0 / ENV 0
```

新增专项：

```
tests/verify_holiday_range.py   17 项
```

含反向证明：断言旧路径确实抛 `NotImplementedError` 且信息含范围；
断言同一年只警告一次；断言不启用节假日时不告警。

---

## v2.3.36 — 扫描层 dates 两条路径不对称

### 一、`_scan_wide_chunk` 填 dates，`_scan_long_chunk` 不填

```python
# _scan_wide_chunk 里有：
monthly_stats[key]['dates'].add(_ds)

# _scan_long_chunk 里没有 —— 只累加了 date_count
```

后果：长表数据的 `dates` 恒为空集。

`api/routes_ingest._build_days(month_str, dates)` 正是用这个字段判断
「哪天有数据」，**Web 版整月都会显示成无数据**。

实测（修复前）：单文件 5 天 × 96 点 → `date_count=5` 但 `len(dates)=0`。

修完：`date_count=5`、`len(dates)=5`，多资产、同一天重复三种场景都一致；
`_build_days` 认出 5 天有数据。

### 二、为什么桌面版没暴露

桌面版不消费 `dates` —— 只用 `date_count` 显示「实际数据天数」。
所以这个 bug 只在 Web 版显现，桌面版用户完全看不到。

**「两条路径一个填一个不填」这类不对称，只有把两边对照才能发现。**

---

## 验证

```
源码测试   PASS 113 / FAIL 0 / ENV 0
```

新增专项：

```
tests/verify_scan_dates.py   10 项
```

含 `_build_days` 端到端：传入扫描结果，认出 5 天有数据。

---

## v2.3.35 — services 两处分叉与乱序

### 一、timeline：两份实现分叉

`services/timeline.py` 的 docstring 写着「搬自主程序，**逻辑一字不改**」。

但 v2.3.23 主程序侧改过一次：插值区间外从 `left/right=nan` 改成
「最近有效值填充」。理由写得很清楚：

> 那些 NaN 是「插值区间外」造成的**假缺失**，不是真数据缺失；
> 而 `compute_segmented_spaces` 用 `np.nansum`，NaN 被当 0——
> 落在那个区间的充放时段空间会算成 0，容量建议跟着偏小。

**services 版当时没同步**，还停在旧写法，docstring 也还写着
「⚠️ NaN 语义（搬的时候特意保留）」——那份说明现在是过时的。

实测（48 点 → 96 点，源值恒 200）：

```
旧写法   每天最后一格 23:45 是 NaN
新写法   全部 200，无 NaN
```

### 二、pvfeedback：时刻乱序时返送量静默少算

`_dt_weights` 末尾有 `np.maximum(dt, 0.0)`——时刻乱序时差分是负的，
被抹成 0，那部分时长就丢了。

实测（96 点全程倒送 100 kW）：

```
正常顺序   2400.0 kWh
乱序       2325.0 kWh     少 3.12%
```

修法：`pv_feedback` 入口检测时刻是否递增，不是就先排序
（`load_array` 列同步排），并打 warning。

### 三、记录一个没改的设计权衡

`right=valid[-1]` 在「行末尾有真缺失」时会把那段填成最后一个有效值，
与「整行全 NaN 保留 NaN」不完全一致。主程序同款代码、属既有设计，
**没改**，测试里记录了这个行为。

---

## 验证

```
源码测试   PASS 112 / FAIL 0 / ENV 0
```

新增专项：

```
tests/verify_timeline_sync.py      13 项
tests/verify_pv_feedback_order.py  15 项
```

两组都带反向证明：断言旧 timeline 写法确实产生 NaN、
断言乱序时 Σ dt 确实小于 24。

---

## v2.3.34 — timeline 两份实现分叉

`services/timeline.py` 的 docstring 写着「搬自主程序，**逻辑一字不改**」。

但 v2.3.23 主程序侧改过一次：插值区间外从 `left/right=nan` 改成
「最近有效值填充」。理由写得很清楚：

> 那些 NaN 是「插值区间外」造成的**假缺失**，不是真数据缺失；
> 而 `compute_segmented_spaces` 用 `np.nansum`，NaN 被当 0——
> 落在那个区间的充放时段空间会算成 0，容量建议跟着偏小。

**services 版当时没同步**，还停在旧写法，docstring 也还写着
「⚠️ NaN 语义（搬的时候特意保留）」——那份说明现在是过时的。

实测（48 点 → 96 点，源值恒 200）：

```
旧写法（left/right=nan）  每天最后一格 23:45 是 NaN
新写法                    全部 200，无 NaN
```

改成与主程序一致的写法，docstring 换成「两份实现必须同步」的提醒。

### 一个保留的设计权衡

`right=valid[-1]` 在「行末尾有真缺失」时会把那段填成最后一个有效值。
与「整行全 NaN 保留 NaN」不完全一致，但主程序同款代码、属既有设计，
**没改**，测试里记录了这个行为。

---

## 验证

```
源码测试   PASS 111 / FAIL 0 / ENV 0
```

新增专项：

```
tests/verify_timeline_sync.py   13 项
```

含反向证明：断言旧写法确实产生 NaN。

---

## v2.3.33 — 转置宽表检测两处

### 一、日期列判定只用前 5 个样本

```python
top_vals = sample[c].dropna().head(5)
if _ym_valid_ratio(top_vals) >= 0.6:   # 5 个里 3 个就算日期列
```

而 `_ym_valid_ratio` 自身默认抽 20 个。两边样本量不一致。

实测一列「备注」，前 5 行为 `['1月','2月','3月','备注','备注']`：

```
前 5 行 ratio  = 0.60   → 过门槛，被判成日期列
前 20 行 ratio = 0.15   → 不会误判
```

样本改成 20，与 `_ym_valid_ratio` 的默认对齐。

### 二、时刻列只在第 1~3 列里找

```python
for time_idx in range(min(3, len(cols))):
```

实测「序号 / 区域 / 备注 / 时刻 / …日期列」这种排布，时刻在第 4 位，
**整表检测直接返回 None**，用户看到的是「读不出来」。

候选范围放宽到前 6 列。下面的判据本身很严（唯一率 ≥ 0.8、
跨度 12~24 小时、至少 2 个值），放宽范围不会把数值列误当成时刻列——
反向验过「表号 / 户号 + 日期列」的排布仍然不误判。

---

## 验证

```
源码测试   PASS 110 / FAIL 0 / ENV 0
```

新增专项：

```
tests/verify_transposed_wide.py   8 项
```

含反向：长表不被误判成转置宽表、数值列不被当时刻列。

---

## v2.3.32 — 放电空间口径：从「偏好」确认为「逻辑问题」

这一版不改代码，把上一版提出的口径疑问查清楚了。

### 历史追溯

```
Fusion v2.1   L6145  min(sub_load, cap)
Fusion v2.2   L2870  min(pos_sub_load, cap)
Fusion v2.3   L3073  min(pos_sub_load, cap) × 效率
Ultra v3.2.0~v3.2.8  全部 min(pos_sub_load, cap)
参考程序      同
```

**八个版本写法一致，不是某次改动引入的。**

v2.1 的原注释：

```
# 充电空间：低谷时段可充入电量 = max(0, cap - load) 积分
# 放电空间：高峰时段可放出电量 = min(load, cap) 积分
#   （受储能容量限制，此处仅计算空间，不考虑储能容量）
```

想限制的是**储能容量（kWh）**，实际用的是**容量线（kW）**。

### 但实测表明这不只是命名问题

容量线固定 300 kW，只改峰段负荷：

```
峰段负荷   min口径(现状)   max口径(削峰量)
  100        412.5            0.0        ← 负荷只有容量线 1/3，却报 412.5
  200        800.0            0.0
  300       1187.5            0.0        ← 恰好等于容量线，仍报 1187.5
  350       1187.5          193.8        ← 超过容量线后，现状恒为 1187.5
  400       1187.5          387.5
  500       1187.5          775.0
  800       1187.5         1937.5        ← 削峰需求涨 10 倍，现状不变
```

两个问题：

**① 负荷没超容量线时，仍报出放电空间**（应该是 0）
**② 负荷远超容量线时，放电空间封顶在 cap，不随负荷增长**

成因：`min(load, cap)` 在 `load > cap` 时恒等于 `cap`，
再乘 3.875h 得 1162.5 + 端点 25 = 1187.5，与负荷完全无关。

### 没有改

这是业务口径，按规矩不自己动。新增 `tests/verify_discharge_caliber.py`
记录现状（6 项断言），并写清「若决定改成削峰量口径，这组期望值要同步更新」——
红了就是提醒该改那里。

---

## 验证

```
源码测试   PASS 109 / FAIL 0 / ENV 0
```

---

## v2.3.31 — 全链路手算对照（两个口径摆到明面）

这一版**没有改代码**，只加了一份测试：造答案已知的负荷数据，
把 `core` 层四个业务函数逐个核数字。

### 核出来的两件事

**① 段是「含左含右」的，端点那个点归属下一段。**

0-8 谷段取 33 个点，**8:00 那一点属于平段**（负荷 200 而非 100），
权重 0.125：

```
充电 = (300−100)×7.875 + (300−200)×0.125 = 1587.5   ✓ 与代码一致
粗算（整段恒负荷）      (300−100)×8 = 1600.0         差 12.5
```

`verify_v4_handcalc.py` 的 docstring 里早写着「恒负荷测试无法区分端点
约定，必须用变负荷」——这次数据在端点处变值，正好测出来了。

**② 放电空间用 `min(负荷, cap)`，不是 `max(负荷 − cap, 0)`。**

```
峰段负荷 500 kW，容量线 300 kW

代码口径  min(500, 300) = 300      → 放电空间 1187.5 kWh
另一种    max(500−300, 0) = 200    → 放电空间  775.0 kWh
                                     差 412 kWh（53%）
```

两种口径的含义完全不同：

- `min(负荷, cap)`：电池最多顶到容量线，报 300
- `max(负荷 − cap, 0)`：超过容量线的部分由电池削掉，报 200

**差 53% 会直接传导到容量建议**：充电 1587.5 与放电 1187.5 取小得 1187.5；
换成另一种口径取小得 775 —— 建议容量差一半。

**这一条是业务口径，没有改。** 摆出来等确认。

---

## 验证

```
源码测试   PASS 108 / FAIL 0 / ENV 0
```

新增专项：

```
tests/verify_business_handcalc_full.py   27 项
```

覆盖：
- `_segment_periods` 切段（段数、方向、边界）
- `compute_segmented_spaces` Mode A（含端点权重的手算对照）
- `calc_capacity_for_days` / `calc_days_for_capacity`（互逆验证 5 组）
- 边界（全 NaN 报错、无容量线为 0、容量线高于负荷）

---

## v2.3.30 — 省份选择不再靠文案判断

这轮不打补丁，改成把已发现的几类问题在全库扫一遍。

### 扫描结果

```
① currentText() 参与逻辑判断        6 处 → 2 处真问题（已修）
② startswith 前缀匹配              20+ 处 → 逐个看，都有边界保护
③ PeriodType 漏到界面              1 处 → 条件表达式，安全
④ clip(upper=...)                  0 处 → 上一版已清零
⑤ 浅拷贝                          14 处 → 全是 int/str 列表或不可变引用
```

### 修的那两处

`province_combo.currentText() != "无"` —— **用显示文案做逻辑判断**。
那两个字一旦改成「不选」「（无）」之类的写法，判断静默失效：

```
新写法（按索引）→ None          ✓
旧写法（比对「无」）→ '不选'    ← 把「不选」当成了省份名
```

改成 `_combo_province()`：按 `currentIndex() == 0` 判断，
与「无」这个文案完全解耦。

**顺带躲开一个坑**：第一次把方法命名成 `_selected_province`，
编译能过但会静默覆盖已有的同名实例属性（L3085 初始化、5 处赋值）。
改名 `_combo_province`，并在 docstring 里写清两者区别：
属性存「上一次用户确认的选择」，方法读「当前下拉框状态」。

### 保留的 5 处

```
L4801  current_province          ← 构造参数，旧配置可能存字符串「无」
L4853  self.current_province     ← 同上
L5299  self.province_name        ← 同上
L6525  self.province_name        ← 同上
L8840  prov                      ← settings.get('province_name')，旧配置
```

这些是「变量值可能是字符串」的旧数据兼容，不是靠 UI 文案做判断。
测试里单独列出来并计数——以后再新增会红。

---

## 验证

```
源码测试   PASS 107 / FAIL 0 / ENV 0
产物测试   PASS 39 / FAIL 0
```

新增专项：

```
tests/verify_province_selection.py   11 项
```

检测走 AST，只看真实代码节点，不看注释与 docstring——
第一版用正则把说明文字也算进去了，误报 2 条。

---

## v2.3.29 — 24:00 在斜杠日期下丢点

### 一、`2026/1/1 24:00` 解析成 NaT

`_to_dt` 处理 24:00 时用 `r'(\d{4}-\d{1,2}-\d{1,2})'` 提取日期部分，
**只认连字符分隔**。

实测：

```
2026-01-01 24:00     → 2026-01-02 00:00:00   ✓
2026/1/1 24:00       → NaT                   ✗
2026/01/01 24:00     → NaT                   ✗
2026.1.1 24:00       → NaT                   ✗
```

**这不是理论问题**：Excel 导出的 CSV，日期列常是 `2026/1/1`；
而「每天最后一点是 24:00」是采集系统的常见写法。两者一组合，
每一天的最后一个采样点静默消失。

批量实测（一天 96 点 + 末点 24:00）：

```
连字符   97/97
斜杠     96/97   ← 每天少 1 点
点分     96/97   ← 每天少 1 点
中文     97/97
```

96 点变 95 点之后，容量测算少算最后一刻钟，图上曲线缺一格。

修法：提取前把 `/` 与 `.` 统一成 `-`。

### 二、v2.3.8 修过一次同一处，只修了「无年份」那一半

当时的修复说明写着「补年份时把分隔符统一成 `-`，否则混合分隔符匹配不上」——
**只处理了 `needs_year` 匹配到的行（1/1 这种无年份写法）**，
有年份但用斜杠的从来没进过那条路径。

这是「修了报出来的那个分支，没查另一个分支」的又一次。

---

## 验证

```
源码测试   PASS 106 / FAIL 0 / ENV 0
产物测试   PASS 39 / FAIL 0
```

新增专项：

```
tests/verify_to_dt_formats.py   31 项
```

含反向证明：断言旧正则在斜杠/点分写法下确实 extract 失败，
断言四种日期写法 + 24:00 的组合必须 97/97。

---

## v2.3.28 — 示数表两个边界

这轮扫数据入口 `core/ingest.py`，两处都在"示数表"这条链上。

### 一、时间间隔超过 3 小时，功率被系统性高估

```python
safe_delta = delta_hours_shifted.clip(lower=0.05, upper=3.0)
power = raw_diff / safe_delta
```

`upper=3.0` 把 4 小时的间隔当 3 小时算。实测（真实功率恒为 100 kW）：

```
间隔 4h → safe_delta 被截到 3.0 → 功率 141.67（+42%）
```

而"负跳变"判据拦不住——141.67 是正的。

**间隔过大本身是"数据有缺口"的信号，该判不可信而不是搿一个好看的数字。**
改成 `delta > 3h` 的点置 NaN + warning（warning 里写明是几小时）。
负跳变判据、跨天置空都保留。

### 二、小量程的累计示数表检测不出来

原判据：

```python
non_neg_ratio >= 0.85 and (span_ratio > 20 or np.max(vals) > 1000)
```

实测漏判：

```
100 → 500（每步 4.2）   span=5.0   max=499   → 漏判
50  → 950（每步 9.4）   span=18.9  max=943   → 漏判
```

**漏判的后果不是"提示一下"**：`format_type` 落到 `'long'`，
原始示数被当功率画——用户看到一条一路上涨的线，没有任何提示。

补一条本质特征：**累计示数的单步增量相对整个值域极小**
（96 点表每步占总增量 1/95 ≈ 1%），而功率曲线的相邻差值
可以是值域的一大截。

```
step_ratio = median(正向增量) / (max - min)
判据: span > 20 or max > 1000 or step_ratio < 0.05
```

同时加两条保护：
- `rng < 1e-9`（完全平直）直接返回 False——差分没意义
- 反向验过 8 种真实功率形态（恒值、双峰、随机、正弦、小量程波动、
  阶跃、缓慢下降、低负荷尖峰）**全部不误判**

误判比漏判更糟：真实负荷被差分一次，曲线直接变成噪声。

---

## 验证

```
源码测试   PASS 105 / FAIL 0 / ENV 0
产物测试   PASS 39 / FAIL 0
```

新增专项：

```
tests/verify_accumulated_detect.py   19 项（7 种示数 + 8 种功率 + 4 个边界）
tests/verify_accum_gap.py            12 项（间隔 0.25~8h + warning 文案）
```

两组都带反向证明：断言旧写法在该点确实给出 141.67（不是 100），
断言旧判据确实漏判那两种小量程表。

---

## v2.3.27 — 缓存键漏了三个字段

v2.3.8 修过同一个 bug 的两个字段（`header_row` 写错键名、`delimiter` 未进键），
这轮把剩下的补完。

### 一、`_load_group_data` 读 9 个 mapping 字段，缓存键只盖了 6 个

漏的是：

```
asset_col              资产列
convert_accumulated    累计示数自动差分  ← 最严重
transpose              宽表转置
```

实测（同一 DataProvider，先不差分取一次、再勾差分取一次）：

```
不差分: type=dict
勾差分: type=dict
两次结果完全相同: True          ← 拿到的是旧缓存
清缓存后重取: 与第一次不同      ← 证明之前确实命中了旧缓存
```

**用户勾了「累计示数自动差分」，图上还是那条一路上涨的线。**
而这条线在图上「看着像负荷一直在涨」，正是这个开关本来要解决的问题。

修完实测：

```
两次结果完全相同: False
差分后最大值: 16.0（原累计示数最大 1380）
```

### 二、为什么这次是「补完」而不是「发现新 bug」

`_cache_key` 的 docstring 里写着 v2.3.8 的修复说明，但只提了
`hrow` 键名与 `delimiter`。当时的修法是「把报出来的那两个补上」，
没有回头核对「`_load_group_data` 一共读几个字段」。

**这类「补一个漏一个」只有拿清单对才能防住**——测试里加了一条：

```python
loaded = _load_group_data 里读到的全部 mapping 字段
cached = _cache_key 里包含的全部 mapping 字段
assert loaded - cached == 空集
```

以后再加字段，这条会红。

---

## 验证

```
源码测试   PASS 103 / FAIL 0 / ENV 0
产物测试   PASS 39 / FAIL 0
```

新增专项：

```
tests/verify_cache_key_complete.py   13 项
```

含反向证明：断言「不差分」与「勾差分」两次取数的结果**确实相同**
（证明 bug 存在过），以及差分后量级从 1380 掉到 16。

---

## v2.3.26 — 出图层三处

这轮扫 `plotting/`，三处都在 `curves.py`。

### 一、移动平均两端凭空变低

```python
np.convolve(avg, np.ones(w)/w, mode='same')
```

numpy 的 `same` 模式在边界外**补零**。实测（真实负荷恒为 500，w=5）：

```
首=300.00  中=500.00  尾=300.00     首偏差 −200（−40%）
```

用户看到的是「凌晨第一点突然很低、末点也很低」——**那是假谷**，
而图里同时还有「充放时段背景」，很容易被读成「谷段负荷确实很低」。

还有一条：`avg` 里只要有 1 个 NaN，`convolve` 会把它扩散成 w 个
（实测 1 个变成 5 个）。

新增 `_smooth_edge_safe()`：边界按最近值延展、NaN 不参与平均，
用权重归一化（`num/den`）而不是直接卷积。高斯平滑也先补 NaN 再平滑。

### 二、图例里写着 `PeriodType.CHARGE_LABEL`

`PeriodType` 是 `str` 子类枚举。Qt 控件拿底层 str 值没问题
（实测 `QComboBox` 显示「充电(低谷)」），但 **matplotlib 的 `label=` 走
`__str__`**，而 `str(PeriodType.CHARGE_LABEL)` 返回 `'PeriodType.CHARGE_LABEL'`。

于是图例上是：

```
PeriodType.CHARGE_LABEL    PeriodType.DISCHARGE_LABEL
```

**Ultra 版早在 L9444 就用了 `.value`，Fusion 这边一直漏着。**
这是两个版本分叉后一边修了另一边没修的典型。

同一处还修了另一件事：原来**无条件**列「充电」「放电」两个色块，
而西藏丰水期那段政策原文写明「无高峰时段」——只有充电没有放电，
图例里却两个都在，看图的人会去图里找不存在的放电段。
改成只列实际存在的方向。

### 三、标签数与点数不一致时崩

```python
ax.set_xticks(range(n_times))
ax.set_xticklabels([_clean_plot(lb) for lb in time_labels])
```

`time_labels` 长度与 `n_times` 不等时抛：

```
ValueError: The number of FixedLocator locations (2) ...
does not match the number of labels (96).
```

实测「2 点数据 + 96 个标签」直接崩。正常路径不会出现（调用方传的标签
与数据同源），但数据被截断而标签没截就会。改成按可用长度对齐，
完全对不上时退回按索引生成。

---

## 验证

```
源码测试   PASS 102 / FAIL 0 / ENV 0
产物测试   PASS 39 / FAIL 0
```

新增专项：

```
tests/verify_smoothing_edges.py   17 项  移动平均边界与 NaN
tests/verify_curves_edges.py      16 项  图例文案、单侧时段、标签长度
```

两组都带反向证明：断言旧写法确实让平直曲线首点变成 300、
断言旧写法确实在标签数不匹配时抛 ValueError——
只测「现在对了」证明不了这些 bug 存在过。

---

## v2.3.25 — 配对数处复发、配置校验、模板生效

这轮扫的是「容量反推的配对」「配置与模板的类型边界」。

### 一、`max(len(...))` 配对在主程序里重复了三处

上一版只修了 `_fill_daily_table` 一处，剩下三处同毛病：

```
_check_day_satisfied          满足天数判定
_get_all_filtered_daily_mins  容量反推的核心
services/capacity.py          第四次
```

`max(len(c), len(d))` 循环、单侧缺失补 `inf`，于是：

```python
cv >= usable_cap and dv >= usable_cap   # dv=inf 时恒真
```

**只凭充电侧够不够就判满足**。方向是满足天数偏多 → 容量建议偏小；
在 `_get_all_filtered_daily_mins` 里方向反过来（日需求偏大 → 容量偏大）。

四处统一成 `min(len(c), len(d))`：只有真配对上的循环才算一次循环。

### 二、配置校验只查字段在不在，不查类型

`_validate_config_schema` 放过了五种畸形配置，实测链条：

```
start = "8"     → 校验放过 → 打开策略编辑窗口 → 0 <= "8" → TypeError
start = None    → 同上
periods = "abc" → 同上（逐字符索引）
months = "6"    → 同上
name = None     → 同上
```

这条链的入口是「导入配置」，终点是「点开策略就崩」。

- `_validate_config_schema` 补全类型与范围：months 是 1–12 的整数列表、
  periods 每项含 type/start/end、时刻是 0–24 的数值、name 非空串。
  排除 `bool`（Python 里 `True == 1`，会静默变成 1 点）。
- `_valid_periods` 先做类型体检再比较，不再抛异常——五个调用点都没有 try。
- `_import_config` 改成「在副本上迁移，成功才换」。原来先 `cfg = new_cfg`
  再 `_migrate()`，中途抛异常时内存已是半成品配置、磁盘还是旧的。

### 三、模板存了但没生效

`_save_as_template` 存 18 个字段，`_load_template` 全读回来了——这一层对称。
但 **`capacity_spin` 只是输入控件**，容量值必须经「应用到当前/选中/全部」
三个按钮才进 `settings_model`。模板加载时只回填输入框，实际出图不画容量线。

一并处理反向：模板存的是「无容量线」时，得把上一套的容量线清掉。

### 四、导入模板只验一个字段

`_import_template` 只检查 `'show_daily' in settings`。实测：

```
multiplier = "abc" → 导入通过 → 加载时 setValue("abc")
                   → PySide6 TypeError → _load_template 没有 try → 崩
```

新增 `_sanitize_template_settings()`，加载与导入两处都过一遍：
类型不对回落默认，颜色不是 `#` 开头回落默认，枚举值不在白名单回落默认。
合法值零改动（已断言）。

### 五、系统柜数在容量为 0 时显示 1 台

`max(1, ceil(cap / unit_cap))` —— cap=0 时算出 1 台，用户填 0 却看到
「单柜数量: 1 台，系统总容量: 261 kWh」。点「计算配置容量」得到 0
（target_days<1）时直接触发。改成 cap≤0 单独提示。

### 六、段下拉框只列前两个

`_update_mode_options` 硬编码 `labels[0]` 与 `labels[1]`，「合并」也只合前两个。
策略有 3 个以上同向段（谷段两段 + 深谷）时，第三个既选不到、也合不进——
容量反推静默漏掉那个段。改成按实际段数填充、合并遍历全部。

### 七、清掉孤立的帮助键

`long_accumulated` 的文案定义还在，但界面上的问号已按需求删除。
18 个键 / 21 处调用 / 零孤立 / 零未定义。

### 八、撤销栈被浅拷贝污染

`_push_history()` 用 `self.current_periods[:]`——列表是新的，里层的 dict
还是同一批对象。而「修改类型」那一步是原地改：

```python
self._push_history()
self.current_periods[idx]['type'] = new_type   # 历史里那份跟着变
```

后果：改类型后按撤销，类型改不回去。

`_push_history` / `_undo` / `_redo` 三处改成 dict 级复制。
period 只有 start/end/type 三个标量字段，一层就够。

---

## 验证

```
源码测试   PASS 100 / FAIL 0 / ENV 0
产物测试   PASS 39 / FAIL 0
```

新增专项：

```
tests/verify_seg_merge_pairing.py      18 项  段合并与配对
tests/verify_config_schema_types.py    22 项  配置类型校验（含 33 省兼容）
tests/verify_template_symmetry.py       6 项  模板保存/加载对称
tests/verify_template_sanitize.py      22 项  畸形模板规范化
tests/verify_undo_isolation.py         11 项  撤销栈独立性
```

配对那一组是**反向证明**：断言旧实现在「充电 [100]、放电 [300,280]」
下确实算出 280 而不是 100，否则只测「现在对了」证明不了 bug 存在过。

---

## v2.3.24 — 2026-11-04（Fusion，CSV 字段并集与配对修正）

继续扫没审过的区域，又挖出两个。

### 一、CSV 导出：字段不一致就崩

`export_csv` 的 `fieldnames` 只取 `rows[0].keys()`。

`csv.DictWriter` 遇到 `fieldnames` 里没有的键会抛：

```
ValueError: dict contains fields not in fieldnames
```

实测：

```
第一行 {月份, 充电空间}
第二行多一个 {容量建议}          ← 整次导出崩
```

修法：`fieldnames` 取**所有行**的键并集（按首次出现保序），
并用 `restval=""` 补空——缺字段的行留空，而不是让整次导出失败。

### 二、满载模式：段数不配对时把单侧值当真

`_fill_daily_table` 的 `full_load` 分支用 `max(len(c), len(d))` 循环，
单侧缺失的数补 `inf`：

```python
_pm = min(cv, dv)      # min(有限值, inf) = 有限值
if _pm != float('inf'):
    daily_need = max(daily_need, _pm)   # ← 把这个单侧值当候选
```

「满载利用率」的语义是「**存在某次循环**充放都够」，只有一个方向时那不是一个循环。

实测（充电 [100]、放电 [300, 280]）：

```
旧实现：i=0 → min(100,300)=100；i=1 → min(inf,280)=280
        max = 280             ← 把不存在的循环当真
正确  ：唯一能配对的 (c1,d1) 只有 100
```

方向是**日需求偏大 → 容量建议偏大**。

`services/capacity.py` 的 `daily_demand_series` 里是同一毛病
（`n_pairs = max(len(...))`），两处一起改成 `min`。

### 三、本轮审过但没问题的

- **`_recalc_spaces` 的多资产 billing**：先用全局扫描取一个默认值，
  但逐月循环里会用 `effective_billing(idx)` 覆盖 `month_billing`，
  传给 `compute_segmented_spaces` 的是覆盖后的值 → 计算正确
- **`summaries[0].asset_value`**：专业窗口的 summaries 在
  `_open_professional_mode` 里已按 `current_asset` 过滤（L4406），安全
- **`_load_all_data` 按 month_str 做 key**：扫描层按 `(ym, asset)` 分组，
  同资产同月只会有一个 summary，不会覆盖
- **`_populate_space_table` 的「月最小段总和」**：`_keep_segs` 已剔除全零段，
  语义正确（列名易误读，但算法对）

### 新增测试

`tests/verify_csv_fields_pair.py`（14 项）：
· CSV 三行不同字段能写出、表头是并集、缺字段补空
· **旧实现确实抛 ValueError**（反向证明 bug 真实存在）
· `full_load` 四种段数组合逐个对拍
· 旧实现确实算出 280（反向证明）
· 主程序与 services 都用 `min(len)`（两边一致）

---

## v2.3.23 — 2026-11-04（Fusion，月份距离与归一化 NaN）

这一轮把之前没系统审过的区域扫了一遍，挖出两个真 bug。

### 一、补月份数据时选错了源（跨年边界）

`SimulationConfigDialog._find_best_source` 用 `abs(x - target_month)`
算月份距离——**月份是环形的**：12 月与 1 月相邻（隔 1 个月），
线性差却是 11。

后果链：

```
缺 1 月数据、已有 [11, 12, 3]
  线性差 → 选 3 月（|3-1|=2）      3 月是春天
  环形距 → 选 12 月（dist=1）      12 月才是深冬，负荷特征更接近
```

而且「用 12 月补 1 月」与「用 3 月补 1 月」算出来的曲线、容量都不同。

已修：抽出 `_month_distance()` 用 `min(|a-b|, 12-|a-b|)`。

### 二、时间分辨率归一化造出的 NaN 被当成 0

`_unify_time_resolution` 用 `np.interp(..., left=np.nan, right=np.nan)`：
归一化时把不同分辨率（96 / 288 / 24 点）的月份插值到点数最多的那个，
**插值区间外的点全变 NaN**。

而 `compute_segmented_spaces` 用 `np.nansum`——**NaN 被当 0**。

完整因果链：

```
多个月份分辨率不同（96 / 288）
  → 归一化插值产生边缘 NaN（实测 6~8 个点）
  → 落在 NaN 区间的充放时段，空间算成 0
  → 容量反推该月日需求偏小 → 建议容量偏小
```

实测证据（18:45 后全 NaN，放电段 18-21）：

```
修复前：充电 0.0   放电 0.0    ← 应为 1200
修复后：充电 0.0   放电 1200.0
```

**关键：这些 NaN 是「插值区间外」造成的假缺失，不是真实数据缺失。**
拿切边伪造一个「数据缺失」信号，下游分不清真假。

修法：区间外用「最近的有效值」填充（不是外推、不是猜），
并在日志里记清补了几个点。
**整行都是 NaN 的（源数据真缺失）仍保留 NaN**，不伪造。

### 三、本轮审过但没问题的

- **`services/` 下五个模块只被 api/ 用**：`loadsim`（379 行、25 个行业模板）、
  `pvfeedback`、`timeline`、`tasks`、`capacity`。桌面版有自己的实现，
  这是结构债不是 bug（已在 P2-13 立项范围）。
- **报告两份实现行为一致**：主程序 `_generate_report` 与
  `services/export.py`，6 处 HTML 转义、文件名全等匹配、失败列表都在。
- **`PVFeedbackDialog` 的 `dates[d]` 索引**：查过 `_load_group_data`
  的所有成功返回都带 `date_labels`，IndexError 风险不成立。
- **`simulated_monthly_data` 是浅拷贝**（共享 dict 对象）——隐患不是当前 bug，
  因为模拟时只新建 dict、不修改已有月份的字段。

### 新增测试

`tests/verify_month_ring_unify_nan.py`（15 项）：
· 环形距离逐个对拍（1↔12=1、2↔12=2、1↔11=2…）
· 源码契约：不再用裸 `abs`、不再用 `left=np.nan`
· 96/288/24 混合归一后零 NaN，常数负荷保持常数
· 整行真缺失仍保留全 NaN
· **修复前确实为 0、修复后恢复正常**（证明 bug 真实存在）

---

## v2.3.22 — 2026-11-04（Fusion，内置开源字体）

上一版把「要不要带开源字体进包」留给你定。这版直接做了——
因为它是「发给客户开箱即用」与「靠提示引导」的差别，成本只有 7 MB。

### 一、引入 Noto Sans SC（OFL 1.1）

```
assets/fonts/NotoSansSC-Regular.otf   7.95 MB
assets/fonts/LICENSE-OFL.txt          4301 B  ← 分发合规必须带
```

选它的理由：OFL 1.1 允许随程序分发；Subset 版 7.95 MB，比完整 OTF 的
15.7 MB 省一半；覆盖 GB2312 与常用汉字。

### 二、三个真问题被挖出来

**① 自带字体永远没机会被选中。**

原来的顺序是「先查系统，找不到才注册本地」——系统里有 SimHei 就直接返回了，
自带的 Noto Sans SC 白装了。改成**先注册自带再挑**。

这不是小细节：各机器系统字体不同，同一份数据在不同人电脑上图里的字宽不一样，
对照截图时会让人怀疑数据变了。自带字体保证跨机器一致。

**② `fontManager.__init__()` 会把 `addfont` 的结果清掉。**

实测：

```
初始           ttflist 380，有 Noto Sans SC: False
addfont 后     ttflist 381，有 Noto Sans SC: True
再跑 __init__  ttflist 386，有 Noto Sans SC: False   ← 没了
```

`__init__()` 是整表重建（扫缓存 + 系统目录），会把 `addfont` 加的丢掉。
原来 `_register_local_fonts()` 里为了「刷新索引」调了它，等于刚注册完就清除。
现在删掉那句，改用 `addfont` 本身。

**③ 字体必须放在产物根，不能放 `_internal`。**

`_font_dirs()` 找的是「程序根 / 程序根/fonts / 程序根/assets/fonts」。
若用 PyInstaller 的 `--add-data` 塞进 `_internal`，反而找不到。
所以 `pack_release.py` 里是用 `shutil.copyfile` 直接拷到 `out_dir/fonts/`。

### 三、验证

**字形覆盖**（不靠「图看着像不像」，用 fontTools 查 cmap）：

```
95 个业务用字（负荷曲线充电空间放电需求功率峰谷时刻资产月度
容量满足天数保守宽松示数正向有功电度尖峰深谷平段额定效率配置
预览导出扫描映射列名表头行倍率容量线异常值标注图例标题文件名
省份策略组全选不选反选季度）→ 缺 0 个
数字与符号（0123456789.-%()（）：kWkWh）→ 全有
```

**模拟「系统一个中文字体都没有」**（清空 `fontManager.ttflist`）：
`_find_cjk_font()` 仍返回 `Noto Sans SC`。

**产物验证**：

```
fonts/ 在产物根（不在 _internal）
  LICENSE-OFL.txt
  NotoSansSC-Regular.otf  7.95 MB
zip 内 142.5 MB（上版 135.6，差 6.9 MB = 字体压缩后体积）
窗口：欢迎 — LoomGrid Fusion v2.3.22
```

### 新增测试

`tests/verify_builtin_font.py`（14 项）——字形覆盖、优先级、
模拟无系统字体、真画中文图、打包流程带字体。

`tests/verify_packaged_exe.py` 增加第⑦节（5 项）——产物的 `fonts/`
位置、体积、OFL 许可证、不在 `_internal` 下。

---

## v2.3.21 — 2026-11-04（Fusion，字体回退链 + 依赖核验）

你问「确保打包了所有所需依赖」，我拿这个问题把产物拆开逐层验了一遍。

### 一、依赖核验：Fusion 8 个三方依赖全部命中

**方法**：从产物 exe 里抽出 `PYZ.pyz`，与源码 AST 扫出的 import 取差集。

```
Fusion 执行路径（实测 23 个文件）：
  apps/负荷曲线批量生成工具 Pro 融合版 (v2.3).py
  core/ (5)  services/ (7)  plotting/ (3)  ui/ (1)

三方依赖 8 个，PYZ 未命中 0 个：
  PySide6            matplotlib         numpy
  pandas             scipy              chardet
  chinese_calendar   psutil
```

**间接依赖也齐**（AST 扫不到但跑起来必须要）：

```
openpyxl  176 子模块    读 xlsx 必需
xlrd       10 子模块    读 xls 必需
xlsxwriter 42 子模块    写 xlsx 可选
lxml       24 子模块    openpyxl 依赖
et_xmlfile  3 子模块    openpyxl 依赖
```

**C 扩展全在**：numpy 13 个 .pyd、pandas 45、scipy 85、matplotlib 7。

**一个必须说清的细节**：全面扫的时候有 16 个依赖「不在 PYZ 里」——
`PyQt5` / `akshare` / `prophet` / `xgboost` / `ortools` / `pulp` / `pvlib` /
`rainflow` / `statsmodels` / `seaborn` / `plotly` / `loguru` / `darkdetect` /
`qt_material` / `fastapi` / `powercurve_ext`。

**但它们全部来自 `apps/负荷曲线批量生成Ultra.py` 与 `api/`**——
Ultra 是另一条产品线，api 是 Web 后端，都不在 Fusion 的执行路径上。
差点把它们当成真缺口报上去，看文件归属才分清。

### 二、挖出一个真缺口：中文字体没打包

`plotting/fonts.py` 的 `_find_cjk_font()` **只查系统已安装字体**，
产物里一个 CJK 字体都没有（38 个 ttf 全是 matplotlib 自带的西文）。

后果：换台没装中文字体的机器（英文版 / 精简版 Windows / 服务器版），
**图里中文全是方块**，而用户只看到方块，不知道原因也不知道怎么修。

而且原来的降级只是 `log.warning` 一行——**用户看不到日志**。

**修法三层：**

**① 程序目录也能放字体。** 新增 `_font_dirs()` / `_register_local_fonts()`：
先查系统，没有就扫程序目录与 `程序目录/fonts/`，找到就 `addfont` 注册后重查。
这对没管理员权限、不想污染系统字体的场景很实用。

**② 缺字体从静默变显式。** `CJK_FONT_MISSING` 标记 + 主窗口启动后弹一次提示，
告诉用户「装任意中文字体」或「把字体文件拷到程序目录」。

**③ 提示里说的话真能生效。** 原来就算写了「拷到程序目录」也没用——
查找只扫系统字体。现在两处路径对应上了。

**为什么没直接打包一个 CJK 字体**：本机 19 个中文字体全是商业字体
（雅黑/宋体/苹方等），不能随程序分发。合法的做法是用 OFL 协议的开源字体
（Noto Sans SC / 思源黑体，约 10-20 MB），但那需要额外下载并入包。
本次先做零成本的那半（回退链 + 提示），**要不要带开源字体你来定**——
带了包会大 10-20 MB，但换任何机器都开箱即用。

### 新增测试

`tests/verify_deps_and_fonts.py`（34 项）：
· 字体回退链：程序目录字体能被注册、降级时置标记、主程序侧提示代码在
· 依赖清单与预期一致（多一个或少一个都会红）
· 8 个三方依赖本机实测可 import
· 产物 PYZ 里 openpyxl/xlrd/xlsxwriter/lxml 都在

---

两项，都是上一版遗留的两个尾巴。

## v2.3.20 — 2026-11-04（Fusion，管理员拖放降权 + 代码签名）

### 一、管理员权限下的拖放：从「只提示」到「真给路」

上一版对 UIPI 只加了一句日志提示——你反馈说照样不能拖，那确实等于没修。

**查清技术边界后确认：没有「放行消息」这种解法。**

```
Qt 的 QDropEvent 走 OLE Drag and Drop（IDropTarget），不是 WM_DROPFILES
ChangeWindowMessageFilterEx 只对窗口消息有效，对 OLE DnD 无效（MSDN 明确）
```

唯一可靠的办法是**别用管理员跑**。所以改成：

- 启动时检测到管理员 → 弹窗说明原因，直接问「是否现在以普通权限重启」
- 选是 → `explorer.exe <exe>` 转发启动（explorer 以用户权限跑，
  它启动的子进程继承用户权限），本进程退出
- 源码运行时无法自动重启（explorer 不能带参数），提示用普通 cmd

**为什么现在可以放心用普通权限**：上一版已把配置 / 备份 / 日志全部改成
基于程序位置的绝对路径，不再依赖管理员权限才能写入。

### 二、代码签名：消除「无法验证发布者」

新增 `tools/sign_fusion.ps1`：

```
① 生成自签名代码签名证书（CurrentUser\My，默认 5 年）
② 用 SHA256 + 时间戳签名 exe
③ 导出并装入 CurrentUser\Root（受信任根）
```

已接入 `pack_release.py`：**签名放在压缩之前**（否则 zip 里装的是
未签名的 exe）。没证书时自动跳过，不影响打包。

实测结果：

```
Status : Valid
Signer : CN=LoomGrid Fusion, O=LoomGrid, C=CN
有效期 : 2026-11-10 ~ 2031-11-10
```

**三条边界必须说清，不要抱错期望：**

1. **自签名只在本机有效。** 别人下载你签过的 exe 仍然会看到警告——
   他们机器上没有你的证书。
2. **不解决 SmartScreen 的「Windows 已保护你的电脑」。** 那看的是
   证书类型与下载声誉：OV 证书要攒声誉，EV 证书才立即通过。
3. **彻底解决需要买证书**：OV 约 1000-2000 元/年，EV 约 3000-5000 元/年。

对你自己用：跑一次脚本，以后本机不再弹「无法验证发布者」。
给客户发：让对方点「更多信息 → 仍要运行」，或在采购环节上证书。

卸载：`powershell -ExecutionPolicy Bypass -File tools\sign_fusion.ps1 -Uninstall`

### 新增测试

`tests/verify_uipi_and_signing.py`（16 项）：
· 降权重启函数存在、用 explorer 转发、非管理员时不误触发
· 签名脚本带 UTF-8 BOM（PowerShell 5.1 必需，无 BOM 中文注释会变乱码
  连带花括号解析错）、PowerShell 语法可解析
· 打包脚本里签名步骤在压缩之前
· 真查已签 exe 的 Authenticode 状态为 Valid

---

三项需求，第一项挖出的是一个藏得很深的老毛病。

## v2.3.19 — 2026-11-04（Fusion，管理员路径 + 格式示例文件）

### 一、以管理员身份运行时的「处处受限」

**根因不是权限不够，是路径飘了。**

程序里三个关键路径都是相对的：

```python
Config.FILE       = "column_mapping_config.json"
Config.BACKUP_DIR = "config_backups"
log_dir           = "logs"
```

它们全靠 `os.getcwd()`。而从资源管理器右键「以管理员身份运行」时，
Windows 会把 cwd 设成 `C:\Windows\System32`——于是：

```
配置、备份、日志  →  全被写进 System32
管理员能写进去，但下次普通权限启动读不到（System32 要提权才能写）
用户看到的现象：配置全丢、映射全没了、日志找不到
```

修法两层，互相兵底：

1. **模块级钉死 cwd**：新增 `_app_dir()`（打包后取 exe 目录，源码取仓库根），
   导入主程序时先 `os.chdir` 过去。比逐个改相对路径可靠——未来新增的
   相对路径也自动跟着正。
2. **Config 路径改绝对**：`_config_home()` 按 `services/config.py` 的位置
   向上两层算，即使 chdir 失败也能落在正确地方。

实测（真把 cwd 切到 System32 再跑）：

```
Config.FILE        = <仓库根>\column_mapping_config.json   ✓ 绝对路径
Config.BACKUP_DIR  = <仓库根>\config_backups               ✓ 不在 System32
构造 Config 后 System32 里新增项：无                          ✓
导入主程序后 cwd 被修正回程序目录                             ✓
```

**注**：UIPI 阻止拖放那条仍然存在（那是 Windows 的进程完整性隔离，
程序改不了），启动日志里会提示。但「配置全丢」这类问题现在不会了。

### 二、映射窗口：三个格式各带「查看示例」

删掉了长表示数勾选旁那个问号，改成更直接的做法——
在**长表 / 宽表 / 正向有功示数表**三个选项右侧各放一个「查看示例」按钮，
点击生成并打开对应的示例 Excel。

示例不是常数堆，是真实形状的数据：

```
长表          192 行 × 2 列（2 天 × 96 点，日期时间合并在一列）
宽表          2 行 × 97 列（一行一天，列名 00:00…23:45）
正向有功示数表  192 行 × 3 列（日期/时间分两列，累计电度，日重置）
```

负荷曲线用双峰形状（凌晨低谷 120、上下午双峰 540），这样差分、
峰谷高亮、异常值标记都能看出效果——常数看不出任何东西。

**关键验证：示例文件自己必须能过程序的解析器。** 三种格式喂给
`_scan_file_worker` 后读出的值域完全一致：

```
long         (120.09, 541.24)   2 天 × 96 点
wide         (120.09, 541.24)   2 天 × 96 点
accumulated  (120.09, 541.24)   2 天 × 95 点（差分后少一点，正确）
```

### 三、格式顺序

原顺序是 长表 → 示数表 → 宽表（宽表和示数表反了）。
按用户要求改成 **长表 → 宽表 → 正向有功示数表**。

### 新增测试

`tests/verify_admin_paths_samples.py`（27 项）：
· 真切 cwd 到 System32，验证配置不落在系统目录
· 真造三种示例文件并喂给扫描器，验值域一致
· 源码顺序断言（布局在 `__init__` 里，无显示环境无法截图）

**一条测试基础设施的坑**：`verify_config_robustness.py` 原来用
`os.chdir(tmp)` 隔离配置环境，依赖的正是「FILE 是相对路径」。
改成绝对路径后 chdir 不管用了，测试红了一条——
**这是预期的行为变化，改测试而不是改代码**。现在改成 monkeypatch
`Config.FILE` / `Config.BACKUP_DIR` 到临时目录。

`verify_packaged_exe.py` 增加产物版本滞后时的明确提示：
不是回归，是还没重打包，`[SKIP]` 退 0 并告诉你该跑哪条命令。

---

四项需求，其中两项挖出了旧缺陷。

## v2.3.18 — 2026-11-04（Fusion，无障碍与主题修复）

### 一、月份快选：全选 / 全不选 / 反选 / 季度

充放时段策略里新建策略组时，十二个月份格子上面加了一行快选按钮：

```
全选   全不选   反选   |   Q1  Q2  Q3  Q4
```

季度按钮是「**只选该季度**」而不是叠加——电价策略常按季配（夏 6-8、冬 12-2），
叠加语义会让月份越点越多。

同类批量操作核查了全程序：分组列表和导出对话框已有全选/全不选，
只缺这一处。

### 二、全局图标：窗口左上角与任务栏

**根因：打包脚本只给 exe 加了 `--icon`，代码里一次都没调过 `setWindowIcon()`。**

exe 文件图标是对的，但窗口标题栏和任务栏取的是运行时设定的图标，
所以一直显示 Qt 默认图标。

修法三处：
- `_asset_path()` / `_app_icon()`：源码树（`assets/`）与打包产物
  （`_internal/assets/`）两种布局都能找到图标；找不到返回空图标，不阻止启动
- `app.setWindowIcon()`（应用级）+ `MainWindow` / `ProfessionalWindow`（窗口级）
- 打包脚本加 `--add-data`，把图标文件本身也打进产物

### 三、主题：默认浅色、不跟系统、深色可读

这一项挖出了三个真缺陷。

**① 「图表暗色背景」与「程序 UI 主题」共用一个状态和配置键。**

```python
# 修复前
self.dark_theme_cb.stateChanged → _apply_global_display_options()
    dark_theme = self.dark_theme_cb.isChecked()   # 图表背景
    self._dark_theme = dark_theme                 # 覆盖了 UI 主题
    set_app('dark_theme', dark_theme)             # 存进配置的也是图表背景

# 主窗口启动
self._ui_dark = app_set('dark_theme', False)      # 读到的其实是图表背景
if self._ui_dark: _apply_dark_theme()             # → 整个界面变深色
```

勾一次「暗色图表背景」，重启后整个界面变深色，与用户意图相反。
现在拆成两个键：`dark_theme`（图表背景，不变）与 `ui_dark_theme`（UI 主题，新增）。

**② 浅色用的是 `standardPalette()`，那是跟随系统的。**

系统开深色时程序也跟着暗。现在 `build_light_palette()` 把每个 role 写死，
不看系统脸色；并且 `main()` 里在创建**任何窗口之前**就应用，
启动提示框、文件对话框不会再闪一个暗框。

另外显式钉死 `styleHints().setColorScheme()`——Qt 6.5+ 的 system color scheme
优先级在 `setPalette` 之上，只设调色板压不住。

**③ 深色主题下几处看不清。**

- 深色调色板**没设 Disabled 组**：Fusion 自己推导出来的禁用色在深灰底上几乎
  看不见（“取消”按钮、空闲期的“开始处理”都是这个状态）。补了 WindowText /
  Text / ButtonText / Base / Button 五个 role
- 深色调色板**没设 Mid/Midlight/Dark/Light**：GroupBox 边框、列表虚线边框
  用 `palette(mid)`，深色下和背景撞色，框线消失。现在显式给了一套蓝灰阶
- **浅色背景配白字**：月份覆盖标签（`#90EE90` / `#FFB6C1` / `lightgray`）、
  自动匹配高亮（`#FFF9C4`）、只读容量框（`#f0f0f0`）都只设了背景没设前景，
  深色主题下白字压在浅底上，直接看不见。全部补了深色前景
- 次要文字从 `gray` 换成 `#9a9a9a`：浅色底上仍可读，深色底上对比度
  从 4.0:1 提到 5.4:1
- **切主题后样式表不刷新**：样式表里的 `palette(xxx)` 只在解析时取值，
  只换 `QPalette` 不 repolish，已设过样式表的控件会停在旧颜色上。
  新增 `_repolish_all()`，遍历所有控件 `unpolish → polish → update`

### 四、拖拽：又三层原因

上一版修了 `_empty_label` 吞事件，仍能复现。这版挖出三层：

**① `MainWindow` 从来没调 `setAcceptDrops(True)`。**

`QMainWindow` 默认 `acceptDrops=False`。写在它上面的 `dragEnterEvent` /
`dropEvent` 从来没被调用过——**拖到文件列表以外的任何位置（菜单栏下、
右侧空白、状态栏）全都没反应**。列表内能拖、列表外不能，用户感受就是
“有时能拖有时不能”。

**② `DropOverlay` 用 `WindowStaysOnTopHint` 把自己做成了独立顶层窗口。**

拖拽途中 `setVisible(True)` 弹出一个新顶层窗，Windows 的拖放会话会被打断；
即使没打断，它也 `setAcceptDrops(True)` 抢走了本该给主窗口的 drop 事件。

现在改成纯子控件 + `WA_TransparentForMouseEvents`，只负责画“释放以添加文件”
那句话，不参与事件链。

**③ 子控件截胡。**

Qt 的拖放事件只发给鼠标下方的那个控件。它 `acceptDrops=True` 就自己处理，
**不会冒泡给父控件**。而 `QLineEdit` / `QPlainTextEdit` / `QTextEdit` /
可编辑 `QComboBox` / `QSpinBox` 内部的 lineEdit **默认就是 True**：

```
拖到输入框上       → 插入文件路径文本，不添加文件
拖到日志区上       → 日志区占主窗口下半部分一大块，什么都没发生
```

现在新增 `_disable_child_drops()`，在 UI 构建完成后遍历所有子控件
`setAcceptDrops(False)`，只放过 `FileListWidget`（它有自己的 dropEvent
和视觉反馈）。实测：39 个子控件里 0 个再截获拖放。

**顺带统一了目录递归**：`MainWindow.dropEvent` 和 `_on_files_dropped` 里
还在用无限递归的 `os.walk`，拖个盘符根会在 UI 线程里走几十万个文件。
两处都改成 `FileListWidget._walk_dir`（限深 6 层、限 5000 个文件）。

**④ 系统级限制：管理员权限下拖不进来。**

Windows 的 UIPI 会阻止从普通权限的资源管理器往高完整性级别进程拖文件。
这是操作系统行为，程序改不了——但用户看到的现象就是“拖不进去”，
换哪个文件都一样，很容易以为是程序坏了。

新增 `_is_elevated()` 检测，启动日志里会提示一句：

> 注意：当前以管理员权限运行。Windows 会阻止从普通权限的资源管理器
> 拖文件进来（UIPI 限制，非程序问题）。如需拖拽，请用普通权限启动；
> 或用「添加文件」按钮。

### 五、无障碍：键盘能做完事

原有快捷键只有 `Ctrl+O` / `Ctrl+Q` / `Ctrl+Z` / `Ctrl+Y`。补了：

```
F5       开始处理（ApplicationShortcut，任意焦点下都生效）
Ctrl+P   专业模式（挂预览窗口的按钮上，tooltip 里写明）
Ctrl+T   切换深/浅主题
```

另外「全选/全不选/反选」类操作核查了全程序：分组列表、导出对话框都已有，
只缺月份选择。

### 新增测试

### 六、内置省份：19 → 33

补录 14 个省份的目录分时电价与充放电策略：**山西、陕西、甘肃、青海、宁夏、
新疆、内蒙古（蒙西）、内蒙古（蒙东）、辽宁、吉林、黑龙江、云南、贵州、西藏**。
每条都带 `source`（政策文号+发文单位+执行日期）与 `checked`（核验日期）。

**四省存在明确缺口，已如实标注而未推测填充：**

| 省份 | 情况 |
|---|---|
| 贵州 | 只查到浮动比例（峰+60%/谷−60%），**峰平谷具体钟点未查到** → months 留空，`periods_for()` 返回 `[]`，该省暂不可用 |
| 西藏 | 枯水期只查到平段，**缺高峰/低谷钟点与浮动比例** → 只录丰水期 5-10 月，其余 6 个月返回 `[]` |
| 甘肃 | 时段完整，但比例是 2024 口径（文件写明 2025 年及以后另行明确） |
| 宁夏 | 时段完整，**浮动比例原文未查到** → ratios 留空，谷充峰放仍可用，但「无谷段时看峰平价差」那条逻辑对本省不生效 |

**一条录入纪律值得记下**：第一版校验报 12 组「重叠」，查下来是**校验器错了**——
政策里尖峰是从峰段里抠出来的（山西夏季 `peak=[(6,8),(18,24)]` + `sharp=[(18,21)]`
意思是「18-21 是尖峰，21-24 是普通峰」），`derive_periods` 内部本来就做了
`_merge_intervals(peak + sharp)`。校验必须先合再判，否则会把正确数据报成重叠。

另一个坑：跨午夜区间合并后 `[22,5]` 会排在 `[11.5,12.5]` 前面，按 start
排序校验就会报缺口。校验前必须把跨午夜段拆回两段再排。

**新增测试** `tests/verify_all_provinces.py`（9 项）：逐省逐月校 24h 覆盖、
推出时段有意义、跨午夜保留或拆分、充放不重叠、缺月份返回空不报错。
结果：33 省中 **31 个全年 12 个月都有可用策略**（贵州、西藏除外）。

### 新增测试

`tests/verify_ux_a11y_theme.py`（67 项）——月份快选、图标资源路径、
主题分离与可读性、拖拽四层原因、快捷键覆盖。
`tests/verify_drop_e2e.py`（12 项）——真投 QDropEvent 验文件是否真进列表。
`tests/verify_all_provinces.py`（9 项）——33 省电价时段与策略推导。

其中两组是**真跑而非源码切片**：

- **调色板实测**：真实构造两套 QPalette，算 WCAG 对比度——浅色底亮度
  必须 >0.7、深色主要文字 ≥7:1、禁用文字 ≥3:1、边框 ≥1.5:1
- **控件实测**：offscreen 起一个真 `MainWindow`，遍历 39 个子控件逐个
  问 `acceptDrops()`——保证没有控件能截胡

其余源码切片类断言在注释里逐条注明：能防倒退，但证明不了
“点下去真有反应”。那层仍需人眼过。

---

## v2.3.17 — 2026-11-04（Fusion，空间预览 + RTE）

这一版全部是「让人看懂程序在算什么」的东西。

### 一、RTE 只读标签：三个参数并排

专业模式里 DOD 与系统效率后面加了 RTE：

```
DOD 95% × 系统效率 93% = RTE 88.35%
```

**RTE 是派生量，做成只读 QLabel 而不是输入框。** 三个数如果都能改，
必然出现「95% × 93% 却显示 85%」这种自相矛盾的组合，反而不知道哪个可信。

它直接取 `_combined_factor()` 的返回值，与容量换算用同一个系数，
不另算一套。

**口径差异写进 tooltip**：这里显示的 RTE 含 DOD，是「实际可搬 / 铭牌」的
比值；有些技术协议里的 RTE 只指电芯往返效率（不含 DOD）。报价时注意分清。

### 二、空间预览：用眼睛验算一遍

专业模式新增第三个页签「空间预览」。选定月份某一天的负荷曲线 + 三个空间上色：

```
绿（向上填充）  充电空间 —— 从负荷曲线向上，Mode A 时上边界正好是容量线
红（向下填充）  放电空间 —— 从负荷曲线向下到 0 轴
金（负负荷区）  光伏返送 —— 负荷为负的那一块
```

图上方一行校验结果，把图上面积与表格数字逐项比对：

```
2026-07 第 15 天　充电空间：✓ 图示 4631.2 / 表格 4631.2 kWh ｜
                放电空间：✓ 图示 1853.8 / 表格 1853.8 kWh ｜
                光伏返送（全天）：320.0 kWh
```

**为什么可信**：预览与测算用同一套 `segment_weights` 梯形权重。
为此把权重从 `compute_segmented_spaces` 里抽成公共函数，并把逐点空间
计算下沉到 `core/spaces.py`（`space_curves_for_day` / `integrate_by_segments`）——
GUI 只负责画，算术在库里，能测。

`_recalc_spaces` 额外记下每月实际用的 `segments` 与容量线
（`_month_segments` / `_month_cap`），预览直接用，不自己再推导一遍。

**绘制规则（这一块改了十一轮才定下来）**：

| 情形 | 画法 |
|---|---|
| 段后面无段 | 补真边界点，右边界垂直收口 |
| 段后面紧接另一段 | 交界那一格两段都不画，中间留一格空白 |
| 下/上边界 | 跟着负荷曲线走，不保持前一个采样点的高度 |
| 空间为 0 的点 | 收口到 0（不用 NaN，NaN 会丢掉过渡格） |
| 光伏返送 | 硬切在负荷为负的边界，两端垂直 |

踩过两个坑：一是 `step='post'` 让填充块与负荷折线错位；二是段末点
归零会把最后 15 分钟的空间整块砍掉。两条都记进了注释。

### 三、帮助系统扩到 19 个参数

v2.3.16 首发了 17 个，这一版补上 `rte`（RTE 口径）和 `space_preview`
（空间预览怎么用），共 19 个。

### 四、测试

`verify_space_preview.py` 35 项：权重正确性、Mode A/B 逐点积分与汇总值
精确相等、四段边界坐标、交界格规则、源码契约（预览不另写一套算法）。

全套 **PASS 84 / FAIL 0 / ENV 0**。

---

## v2.3.16 — 2026-11-04（Fusion，空间口径修正 + 拖拽修复 + GUI 扫描）

这一轮的核心是把一条业务口径拉直：**充放电空间不含效率**。

### 四、无障碍说明系统 + 评估策略改名

用户不是开发者。一个叫「评估策略」的下拉框里写着「保守 · 每段都要够」，
他不知道这意味着「一天里所有充放时段都得装得下」，也不知道换一个会怎样。
所以每个非自明参数旁边都挂一个问号：**悬停出简述，点击出完整弹窗**。

**新建的组件：**

- `HELP_TEXTS` —— 所有说明文案集中一处，不在各处散写。
  每个 key 分 `title` / `brief`（悬停，≤60 字）/ `detail`（弹窗，讲清「是什么 / 怎么算 / 选错会怎样」）
- `HelpIcon(QLabel)` —— 15px 圆形问号，`WhatsThisCursor`，点击弹 `QMessageBox`
- `make_help_icon(key)` —— 一行代码插入

**首批覆盖 8 个参数：**规划模式、评估策略、目标天数、配置容量、DOD、
系统效率、单柜功率、单柜容量。

**第二批扩到 17 个（覆盖主窗口与映射对话框）：**

| 参数 | 为什么需要解释 |
|---|---|
| 倍率 | 采集器存的是 CT/PT 二次侧值，忘了乘会让结果小两个数量级 |
| 计费容量线 | 既是参考线，又是 Mode A 充电空间的天花板 |
| 忽略负值 | 直接决定光伏返送算不算充电——勾错可能让充电空间归 0 |
| 额定功率 | Mode B/C 的功率天花板，填小了算出的空间全偏小 |
| 省份 | 分时电价时段不同，充放空间完全不同 |
| 表头所在行 | 填错会报「未找到所需列」，但真实原因是标题行被当成了列名 |
| 累计示数 | 不勾也出图，但画出来的是单调上升的累计读数 |
| 峰谷高亮 | 纯视觉选项，不影响测算 |
| 最大需量线 | 与计费容量线区分：一个是实际峰值，一个是目标值 |

`make_help_icon` 共 20 处调用（ignore_negative 在 Mode A/B/C 三个分支各一份），
17 个 key 无一孤儿，所有 brief ≤ 34 字。

**评估策略改名：**

| 原名 | 新名 | 改名理由 |
|---|---|---|
| 最小可行容量 | **保守 · 每段都要够** | 原名听起来像容量反推的**结果**，实际是**判据**，「每段都要够」才是业务定义 |
| 满载利用率 | **宽松 · 任一次够即可** | 「利用率」跟满足判定无关，容易让人以为是在算利用率 |

旧名保留在 tooltip 与详释里作溯源（「原『最小可行容量』」）。

**附带修了一个隐藏炸弹：** 三处逻辑判断靠显示文本：

```python
use_min = (self.est_combo.currentText() != "满载利用率")   ← 改名即静默改行为
```

改个显示名，这句永远匹配不上，于是永远走保守分支。
现在全部改成 `currentData()`，并用 `addItem(text, userData)` 存逻辑值
（`min_feasible` / `full_load` / `two_two` / `one_one`）——显示文本与逻辑彻底解耦。

**顺手修第二个同类缺陷：** `_on_capacity_mode_changed(0)` 写死 index，
于是 `closeEvent` 存的 `pw_capacity_mode` 从来没生效——每次打开都回到
「两充两放」。现在按 `capacity_mode` 恢复下拉位置。

### 一、空间不再乘充放电效率（业务口径变更，影响所有测算数字）

原实现里 `compute_segmented_spaces` 的四个分支都在乘 0.93（充放各一档），
只有 Mode A 充电因为历史原因没乘。结果是：**用户看到的既不是纯空间，
也不是纯容量，而是两者的混合**。

口径明确为：

- **空间 = 纯物理量**：负荷曲线在充/放时段里还剩多少能量可搬。
  充电空间就是「还能往上装多少」，放电空间就是「还能往下卸多少」。
- **效率 = 另一层的事**：在专业模式窗口以 DOD（50%~100% 可自定义）引入，
  作用于容量：可用容量 = 安装容量 × DOD，安装容量 = 可用容量 ÷ DOD。

四个分支改动：

| 分支 | 旧 | 新 |
|---|---|---|
| Mode A 充电 | `Σ max(cap−load,0)×dt` | 不变（原本就没乘） |
| Mode A 放电 | `Σ min(load,cap)×dt × 0.93` | `Σ min(load,cap)×dt` |
| Mode B/C 充电 | `Σ min(rated,−load)×dt × 0.93` | `Σ min(rated,−load)×dt` |
| Mode B/C 放电 | `Σ min(rated,load)×dt × 0.93` | `Σ min(rated,load)×dt` |

**数值影响**：空间整体上浮 1/0.93 = **+7.53%**。容量反推随之等比例上浮。

**口径分叉**：`algorithms/`（PyPI 包）仍乘 0.93，未同步。桌面版走 `core/`，
不受影响。`tests/verify_algos_package.py` 已把差异改成「core = alg ÷ 0.93」
的显式断言，谁再改一边就会红。

`CHARGING_EFFICIENCY` / `DISCHARGING_EFFICIENCY` 常量保留（api/ 等仍可能引用），
但函数体内已不再使用，`verify_space_no_eff.py` 用源码切片断言锁住这一点。

### 一之二、补上系统效率：综合系数 = DOD × 系统效率

上一小节把效率从空间里拿出来之后，容量层只剩 DOD。但 **DOD 不是效率**——
它是 SOC 窗口深度。真正的整柜整体效率是两个因子的乘积：

```
综合可用系数 k = DOD × 系统往返效率
261 柜：95% × 93% = 88.35%      ← 行业口径的「整柜整体效率 88%」
```

**93% 是「充 + 放一整轮」的往返效率（AC-AC RTE），不是单程**。所以 k 就是
DOD × 0.93，不能再乘一次 0.93。若误当单程（0.95 × 0.93² = 0.8217），综合系数
会低 7.00%——这个反例已写进 `verify_sys_eff_dod.py`，当成负向断言锁住。

专业模式窗口新增「系统效率」输入框（80%~100%，默认 93%），与 DOD 并列。
**默认 DOD 同时从 90% 改为 95%**，对齐 261 柜实参。

**再加一个只读的 RTE 标签**，三个数并排显示：

```
DOD: 95%   系统效率: 93%   RTE: 88.35%
```

RTE 是派生量（DOD × 系统效率），**不可编辑**——三个数如果都能改，
必然出现互相矛盾的组合，反而不知道哪个可信。它直接取 `_combined_factor()`
的返回值，与容量换算用同一个 k，不会另算一套。

售前工程师对外沟通、技术协议里写的都是 RTE，所以它值得占一个位置；
但 tooltip 里写明了「这里显示的 RTE 含 DOD，有些技术协议里的 RTE
只指电芯往返效率（不含 DOD），报价时注意分清口径」。

布局也跟着调了：原 `row2` 已经装了 5 个控件，再加 RTE 会拍到
每个控件只剩几十像素。「计算满足天数」按钮与「满足天数」结果拆到
独立一行（`row2b`），四个参数占一行、结果占一行。
两条链路改用它，方向相反但用同一个 k，保证闭环：

| 场景 | 公式 |
|---|---|
| 满足判定 | 可用容量 = 安装容量 × k |
| 容量反推 | 安装容量 = 可搬能量 ÷ k |
| 系统配置显示 | `DOD=95% × 效率=93% = 综合88.35%（可搬 xxx kWh）` |

数值差异（可搬 800 kWh）：旧口径只除 DOD → 842.11 kWh；新口径除 0.8835
→ **905.49 kWh**。差 63.38 kWh，比值正好是 1/0.93。

顺手修了一个存在已久的缺陷：`pw_dod` 只在 `closeEvent` 保存，从来没在
`__init__` 里读回——用户改完 DOD 关窗口，下次打开会静默滚回默认值。
现在 DOD 与系统效率都双向保存恢复。

**DOD 与 SOC 常量已分开：** `BESS_DOD_DEFAULT = 0.95`（厂商标称），
`BESS_SOC_MIN/MAX = 0.05/0.95`（dispatch 递推用，窗口 90%）。两者不是同一
口径，不要用后者推导前者。桌面版的 DOD 只进容量换算，不参与 SOC 递推。
Ultra 的 DOD 默认仍为 0.90，未同步（`verify_fixes_batch2` 测的是 Ultra，
它那句断言保持 0.90 不动）。

`verify_sys_eff_dod.py`（20 项）：261 实例系数、DOD≠效率的反例、
反推↔判定闭环、满足天数闭环、源码契约（无残留「只乘/除 DOD」）。

### 二、拖拽：列表为空时必然拖不进去

`_empty_label` 铺满整个文件列表，而 QLabel 默认不接收拖放，它把拖拽事件
吞掉不转发给 `QListWidget`。于是**空列表拖不进去，有文件时 label 隐藏反而正常**
——而空列表恰恰是最需要拖拽的时候。给 label 设 `WA_TransparentForMouseEvents`。

`DropOverlay`（拖到主窗口任意位置走的那条）漏了同款防护，一并补上：
不支持的格式在 dragEnter 阶段就 refuse，目录递归限深 6 层 / 限 5000 个文件。

### 三、GUI 扫描工具（`tools/scan_gui_intercept.py`）

七类检查：装饰层吞事件、禁用后未恢复、信号重复连接、焦点链、右键菜单、
模态嵌套、条件分支遗漏。扫出的真实问题：

- `dark_theme_cb.stateChanged` 连了两次（`_apply_global_display_options`
  会清全部渲染缓存 + 遍历所有分组 + 重启预加载定时器，连两次做两遍）
- 右键「清空列表」直接清空，没有主窗口那层确认

**工具只报告不修改**：`ignore_neg_cb` / `rated_power_spin` 的 connect×2 位在
Mode A/B/C 互斥分支里，运行时只走一个；`setEnabled(False)` 多出的 4 处是
构造期一次性禁用。照单全改会删掉 Mode B/C 的参数变更触发。

### 测试

新增 `verify_space_no_eff.py`（14 项），锁住四件事：四个分支都是纯几何值、
与旧口径恰好差 0.93 倍、函数体内不再出现效率常量、DOD 双向换算闭环。

同步修正 5 个既有脚本里含 0.93 的期望值。全套 **PASS 80 / FAIL 0 / ENV 0**。

---

## v2.3.15 — 2026-11-04（Fusion，测试套件补强 + 十五项缺陷修复）

这一轮不加功能。全部工作分两类：**补测试**（76 → 79 个脚本，约 1180 条断言）
与**它顺手抓出的缺陷**（15 条）。

修复的共同点：全部属于「不报错、不崩溃、结果错」或「报错指向错的地方」。
正常跑一遍看不出来——只有反例压才露头。

### 修复清单

| # | 位置 | 问题 |
|---|---|---|
| 1 | `core/ingest.py` | 中文日期 `2026年7月1日` 完全不认，整批行被静默丢弃 |
| 2 | `core/ingest.py` | `260701` 被解成 2001-07-26（认错而非不认，错 25 年） |
| 3 | `core/ingest.py` | 千分位 `"1,234.5"` 被 `to_numeric` 变 NaN，整行丢掉 |
| 4 | `core/ingest.py` | 资产列词表缺「回路/支路/线路/出线/设备名称」，多回路数据混成一张图 |
| 5 | `core/ingest.py` | 列名带空格或全角括号 → 整表被判「找不到列」（四处精确匹配） |
| 6 | `core/ingest.py` | 缺负荷列时报「日期无法识别」（错误归因） |
| 7 | `core/timegrid.py` | `8点30分` / `零点` / `800` 等写法无法识别 |
| 8 | `core/periods.py` | 时段重叠被算两遍（充电空间 800 → 1400） |
| 9 | `core/spaces.py` | 全 NaN 负荷静默返回全 0 |
| 10 | `services/config.py` | 每次启动都写盘，把历史备份挤掉（10 次启动吃光 3 个） |
| 11 | `services/config.py` | 旧策略带 `type` 键时被当新格式，取时段静默返回 0 条 |
| 12 | `services/config.py` | 映射相似度兜底不校验列存在性，A 线映射套给 B 线文件 |
| 13 | `services/export.py` | `plot_group` 同名文件静默覆盖（同资产同月不同 sheet） |
| 14 | `ui/window_state.py` | 每次关对话框都写盘 + `dialog_id` 与 splitter key 互相覆盖 |
| 15 | `api/` | 参数校验失败返回 422 裸结构，不是统一 Envelope |

### 测试套件（79 脚本 / ~1180 断言）

新增的八个脚本，每个对应一个此前零覆盖的区域：

| 脚本 | 项数 | 覆盖 |
|---|---|---|
| `verify_colparse_clean.py` | 79 | 29 种时间写法 + 24 种日期写法 + 资产列 7 正 6 负 |
| `verify_colname_tolerance.py` | 16 | 空格/全角括号/全角冒号容错 |
| `verify_periods_overlap.py` | 22 | 时段重叠/相邻/间隙/跨午夜/越界 |
| `verify_config_persistence.py` | 17 | 保存/损坏恢复/备份轮转/三级匹配 |
| `verify_config_migrate.py` | 15 | 旧格式迁移/启动不写盘/历史备份存活 |
| `verify_e2e_batch.py` | 13 | 7 个月批量 + 映射自动套用 |
| `verify_combo_scale.py` | 9 | 7 文件 × 5 资产 × 7 月 = 35 组 |
| `verify_export_layer.py` | 24 | 文件名消毒/同名不覆盖/报告转义/CSV |
| `verify_export_concurrency.py` | 9 | 8 进程 × 5 轮 = 40 次出图 |
| `verify_plot_content.py` | 26 | 轴范围/峰谷配色/需量线/容量线/图例 |
| `verify_algos_package.py` | 44 | PyPI 包：`_to_hour` / 空间测算 / finance / dispatch |
| `verify_numeric_precision.py` | 17 | 全 NaN / 极值 / 浮点累加 / 效率链 |
| `verify_api_envelope.py` | 39 | 422 包络 / 业务错误码 / health |
| `verify_window_state.py` | 16 | 几何往返 / 同值不写盘 / 键命名空间 |
| `verify_performance_baseline.py` | 10 | 10 万行 / 365 天 / 出图耗时 |
| `verify_biz_consistency.py` | 15 | 容量反推 ↔ 满足天数闭环 |

### 性能基线（首次建立）

| 场景 | 实测 |
|---|---|
| 长表解析 10 万行 | 0.62s（163 k 行/秒） |
| 365 × 96 空间测算 | 1 ms |
| 容量反推（365 天） | < 1 ms |
| 365 天 × 96 点绘图 | 0.85s |
| 10 万行长表 xlsx 扫描 | 1.0s（35 组） |

### 已知未修 / 测不了

- **GUI 真实点击**：175% 缩放下程序化鼠标五次全落空（`AGENTS.md` 有记录）。
  界面改动只能验源码契约，肉眼确认得靠人。
- **视觉审美**：图好不好看，机器判不了。
- **`algorithms/` 与 Ultra 的分叉**：`_to_hour` 只给 algorithms 补了中文支持，
  Ultra 那条线已冻结。已在 `verify_alg_parity.py` 的 `KNOWN_DRIFT` 登记原因。
- **部分 NaN 被当 0**：`nansum` 固有语义。会让当天空间偏小、容量建议偏小。
  改它会动业务口径，**等你定**。

### 验证

```
79 个测试脚本 · PASS 79 / FAIL 0 / ENV·TIMEOUT 0
```

---

### 三块空白补齐

用户问「是否全部搞完」，我盘点出三块真空白，用户说「全部都要」。

### 一、绘图内容（此前只验「文件生成且非空」）

做法：不调 `_plot_curves`（它会 close fig），直接调 `_draw_curves_core(ax, ...)`，
检查 matplotlib 的 artist（lines / patches / legend）。纯数据断言，不需人眼看图。

覆盖：x 轴语义（天内 0..95，多天叠加）/ 峰谷配色 2 段位置与颜色 / 需量线 /
容量线 / 周末底色 / 图例内容 / 深色主题 / 1 点边界。

顺手修：`bill` 传了 `value` 但漏传 `type` 时容量线静默不画，现在记 warning。

### 二、algorithms/ 独立包（此前零系统测）

它是发布到 PyPI 的 `loomgrid_algos`，不参与桌面版执行，失败不会被桌面版测试发现。

修：`_to_hour` 把 **7 种写法吞成 0.0**（0.0 恰好是合法午夜）：
`8时` / `8点` / `8点30分` / `8点半` / `8：00` / `上午8:00` / 空串。
补了中文时段、全角冒号与数字、上午/下午前缀，解析失败仍返回 0.0（兼容）。

同步登记到 `verify_alg_parity.py` 的 KNOWN_DRIFT——只改 algorithms 不改 Ultra（那条线冻结）。

### 三、性能基线（此前完全没数）

实测（本机）：

| 场景 | 耗时 |
|---|---|
| 长表解析 10 万行 | 0.62s（163 k 行/秒）|
| 365×96 空间测算 | 1 ms |
| 容量反推（365 天）| < 1 ms |
| 365 天×96 点绘图 | 0.85s |
| 10 万行长表 xlsx 扫描 | 1.0s（35 组）|

写成带阀值的基线测试（实测值 3~5 倍），目的不是「跑得快」而是「别退回秒级」。

### 验证

```
tests/verify_plot_content.py          26 项 PASS
tests/verify_algos_package.py         44 项 PASS
tests/verify_performance_baseline.py  10 项 PASS
全套：PASS 79 / FAIL 0 / ENV·TIMEOUT 0
```

---

### 窗口状态

版本号不变。`ui/window_state.py` 四个函数此前**零测试**，
而它们的失败方式是「常用操作积累出来的慢性问题」。

### 修一：每次关对话框都写盘，把历史备份挤掉

`set_window_geometry` / `set_splitter_state` 无条件 `cfg.save()`，
而 `save()` 里存在旧文件就 copy 一份备份：

```
6 次窗口操作 → 备份 0 → 5
10 次窗口操作 → 3 个「改配置前的历史备份」全被挤掉
```

比启动写盘更严重——窗口操作更频繁（关闭对话框、拖分割条都触发）。
修法：值没变就不写。

### 修二：dialog_id 与 splitter key 同 key 互相覆盖

两者原来共用 `window_geometry` 一个扁平 dict：

```
写几何("main") → 写分栏("main") → 读几何拿到的是分栏数据
```

修法：splitter 走 `splitter:` 前缀，读取时优先新键、回落旧键（老配置不丢）。
**旧键不删**——它可能就是同名 dialog 的几何，删了会丢数据（我第一版就是
写了删除逻辑，测试立刻抓到：`读几何 → None`）。

### 验证

```
tests/verify_window_state.py  16 项 PASS
全套：PASS 76 / FAIL 0 / ENV·TIMEOUT 0
```

---

### API 层错误包络

版本号不变。API 成功返回 `{ok, data, error}`，业务错误也走同一结构，
但 FastAPI 的参数校验失败（422）默认吐成 `{"detail": [...]}`——结构完全不同。

### 修：422 也包成 Envelope

```
修前: POST /api/calc/spaces 空 body
  HTTP 422  {"detail": [{"type": "missing", "loc": ["body", "session_id"], ...}]}

修后: HTTP 422
  {"ok": false, "data": null,
   "error": {"code": "VALIDATION_ERROR",
              "message": "session_id：Field required",
              "detail": {"fields": [...], "path": "/api/calc/spaces"}}}
```

前端若统一按 `body.ok` 判断，原结构下拿到的是 undefined——要么当成功处理
（拿到空数据），要么报一个没说清哪个字段错了的错。
HTTP 状态码仍保持 422，前端既能只看 ok，也能靠状态码分支。

### 顺带把两条错误文案说清楚

- 未传 segments/periods 时，消息从「没有有效时段」改为「未传 segments 或 periods：
  请在请求体里给出充放电时段」（错误码不变，前端不受影响）
- 负荷数据本身无效（全 NaN）导致的 ValueError，消息里明说「不是时段问题」
  并给 `hint: 检查列映射是否选错`

### 探过没问题的

| 项 | 结果 |
|---|---|
| session 管理 | `_SESSION_LOCK` 包裹读写，`drop_sessions_where` 先清后建 |
| 业务错误 | 不存在的 session → 200 + `PREVIEW_GROUP_NOT_FOUND`，preview 与 calc 同一码 |
| 404 / 405 | 默认结构（不属业务错误，不需要 Envelope）|
| health | 能验证四个核心模块可导入（分层破了会红）|

### 验证

```
tests/verify_api_envelope.py  39 项 PASS
全套：PASS 75 / FAIL 0 / ENV·TIMEOUT 0
```

---

### 数值精度与 NaN 语义

版本号不变。查浮点累加、极值、全 NaN 输入、效率乘数。

### 修：全 NaN 输入静默返回全 0

`compute_segmented_spaces` 大量用 `np.nansum`。全 NaN 输入时：

```
2 天 96 点全 NaN → 充电段 [[0,0],[0,0]]，放电段同样
没有任何提示、没有报错
```

用户看到的是「这个月没有充放空间」，而不是「数据有问题」。整列选错、
差分后全无效都会落到这个分支。改为入口抛 ValueError。

### 记录在案的语义（不是 bug，但要知道）

**部分 NaN 会被当作 0 处理**（`nansum` 固有语义）：

```
前 8h 全 NaN（正好是充电段）→ 充电空间 0.0
同期全为 100               → 充电空间 800.0
```

这会让当天的空间偏小，在容量反推里该天排到最小、被优先「满足」→
容量建议偏小（高估收益）。**本次不改数值逻辑**（改它会变动业务口径），
只记录在测试里，后续若用户确认「数据缺失那天不该算满足」再动。

### 探过没问题的

| 项 | 结果 |
|---|---|
| 极大值 | 负荷 1e9 / 额定 1e8 → 1.860000e+08（期望 1.86e8）|
| 极小值 | 负荷 1e-9 → 1.860000e-09（期望 1.86e-9）|
| 浮点累加 | 96×365 个 0.1 / 1⁄3 / 0.001，相对误差 ≤ 1.4e-12 |
| 效率常量 | 充 0.93 × 放 0.93 = 往返 0.8649 |
| 容量反推边界 | 全相同值时任意目标天数均得同一容量 |

### 验证

```
tests/verify_numeric_precision.py  17 项 PASS
全套：PASS 74 / FAIL 0 / ENV·TIMEOUT 0
```

---

### 配置迁移链

版本号不变。配置迁移不是每次启动都会走（只从旧版升上来那一次），所以平时测不出来，
但错了的表现是「升级后配置全丢」或「策略看着在、实际没用」。

### 修一：每次启动都写盘，把历史备份挤掉

`_migrate()` 末尾无条件 `self.save()`。而 `save()` 里只要旧文件存在就 copy 一份备份。
备份上限 5 个，于是：

```
启动前备份: 4 个（含 3 个用户改配置前的历史备份）
启动 10 次后: 5 个
历史备份存活: 0 / 3    ← 全被启动噪音挤掉
```

那些备份正是「配置坏了要回滚」唯一的依靠。
修法：只在真的改变了配置时才 save（记 need_save 标志）。

修后：启动 5 次 → 备份 0 → 0，主文件 mtime 不变，3 个历史备份全部存活。

### 修二：旧策略带 type 键 → 被当成新格式 → 静默失效

判「旧格式」原来是 `'type' not in strat_data`，而新格式的定义特征其实是 `groups`。
若旧策略里恰好带一个 `type` 键（手改过 / 某历史版本写入的）：

```
输入: {"type": "something", "7": [periods]}
迁移后: 原样保留
取 7 月时段: 0 条   ← 静默返回空
```

策略「看着在、实际没用」。修法：改判 `'groups' not in`；没有月份键时保留原数据不丢。

### 新增测试

`tests/verify_config_migrate.py`（15 项）：
旧格式迁移（策略名/type/groups 数/版本号/active_province/取时段）/ 启动不写盘 /
历史备份存活 / 带 type 键能迁移 / 新格式不重复迁移 / 只读配置不崩

### 验证

```
全套：PASS 73 / FAIL 0 / ENV·TIMEOUT 0
```

---

### 组合规模压测

版本号不变。这一轮**没有发现缺陷**，只新增了一条压力测试。

### 新增 `tests/verify_combo_scale.py`（9 项）

之前的测试都是单维度：`verify_e2e_batch` 是 7 文件单资产，`verify_e2e_forms` 是单文件多资产。
真实场景是两者相乘：一次拖入 7 个月的文件，每个文件里 5 个回路。

关键判据是「分组总数 = 文件数 × 回路数」：少一个说明丢组（静默），多一个说明串组（重复算）。
两种都不会报错。

实测结果：

```
7 文件 × 5 资产 × 7 月 = 35 组
每月恰好 5 组，每资产恰好 7 组
35 组 min/max 全部落在各自资产值域（不串组）
35 组天数全部正确（31/31/30/31/30/31/31）
单文件损坏 → 6 正常 + 1 报错，不崩
```

### 验证

```
全套：PASS 72 / FAIL 0 / ENV·TIMEOUT 0
```

---

### 导出层

版本号不变。导出层是用户唯一能拿走的产物，前面全算对、导出错了等于白干。

### 修：plot_group 同名文件静默覆盖

```
同资产同月、不同 sheet：
  sheet1 → A线_2026-07_负荷曲线.png
  sheet2 → A线_2026-07_负荷曲线.png
  目录实际文件: ['A线_2026-07_负荷曲线.png']   ← 只剩 1 个
```

桌面版出图路径（`_plot_single_worker`）有 `_reserve_output_path` 原子占位，
会自动顺延到 `_1`；但 `services.export.plot_group` 直接调 `_plot_curves`，
没走那道——而它是 API 用的那条。两条路径行为不一致，且这里是会覆盖的那条。
修法：`plot_group` 也过 `_reserve_output_path`，失败时 raise OSError。

修后：两个 sheet → `...png` + `..._1.png`，两个都非空。

### 本论探过但没问题的

| 区域 | 结果 |
|---|---|
| 文件名消毒 | 斜杠 / 反斜杠 / Windows 保留名 CON / 300 字超长 → 均无非法字符 |
| 未知占位符 | 原样保留，不 KeyError |
| 文件名路径一致性 | services 与桌面版算法逐字相同 |
| 报告 HTML 转义 | `<script>` → `&lt;script&gt;` |
| 报告计数 | 成功/失败分开统计正确 |
| 报告反查 | 资产 `1` 不会匹配到 `10` 的文件名（全等比较） |
| CSV 编码 | UTF-8 BOM，Excel 双击不乱码；列序与 dict 一致 |
| 空列表导出 | 生成 0 字节文件，不崩 |
| 中间宽表 | 资产名 `A/B栋` 被消毒，文件不钻进子目录 |

### 验证

```
tests/verify_export_layer.py  24 项 PASS
全套：PASS 71 / FAIL 0 / ENV·TIMEOUT 0
```

---

### 列名容错与错误归因

版本号不变。这轮探宽表、编码、表头行、列名容错，宽表全部正常，但列名容错拓出两条。

### 修一：列名带空格/全角括号 → 整表被判「找不到列」

```
实际列名:   " 采集时间 "、"负荷（kW）"
           （Excel 里手打/复制粘贴/中文输入法很常见）
mapping:    "采集时间"、"负荷(kW)"
修前结果:   未找到所需列，请检查列名是否有多余空格或全角符号
```

`_safe_get_col` 本来就有归一化能力，但**前置检查用的是精确匹配** `c not in df.columns`，
在它之前就 return 了——容错能力永远跑不到。而且不是一处，是**四处**：
`_parse_long_to_standard` 列选择、`_scan_long_chunk` 的 load_col 检查与选列、
`_scan_file_worker` 的 date_col 检查。

修法：新增 `_resolve_col()`，只做「完全等价」归一化（strip + 全角转半角 + 括号折叠），
**不做模糊匹配**（模糊留给 `_safe_get_col`，前置检查不能因为相似就放行）。四处全换。

### 修二：缺负荷列时报「日期无法识别」（错误归因）

`_scan_long_chunk` 里 `if load_col not in df.columns: return` —— 静默返回，
monthly_stats 为空 → 上层报 `skipped: no_valid_rows` → 界面文案是
「所有行的日期都无法识别」。而真正的问题是负荷列不存在。用户会去查日期格式。
修法：改为 `raise KeyError(f"负荷列不存在: {load_col}，可用列: {...}")`。

### 本论探过但没问题的

| 区域 | 结果 |
|---|---|
| 宽表标准形态 | 2 天 × 96 点，min/max 正确 |
| 转置宽表（C9 场景） | min=100 max=295 正确，无转置误判 |
| 宽表示数表 | 95 点，功率恒 16.0（4kWh/0.25h） |
| 宽表边界 | 单行 / 两列 / 全同值均正常 |
| CSV 编码 | UTF-8 / BOM / GBK / GB18030 全通 |
| 分隔符 | 逗号 / 分号 / Tab 均正常 |
| 多 sheet | 空 sheet → `skipped: empty_sheet`，有数据的正常 |
| 表头行 | 只有正确位置能解析（其余报错，符合预期） |

### 验证

```
tests/verify_colname_tolerance.py  16 项 PASS
全套：PASS 70 / FAIL 0 / ENV·TIMEOUT 0
```

---

### 时段重叠与测算模式

版本号不变。这轮挖出两条，一条是重复计算，一条是我自己一开始误判。

### 修：时段重叠导致空间重复计算

`compute_segmented_spaces` 是「逐段积分再相加」。而 `_segment_periods` 原来只合并
**相邻**段（`abs(start-end) < 0.01`），重叠段各算各的。实测：

```
Mode A，容量线 200，负荷恒 100
  0-8 充            → 充电空间  800
  0-8 充 + 6-12 充  → 充电空间 1400   ← 6-8 这两小时算了两遍
```

界面保存时 `_valid_periods` 会拦，但 `api/routes_calc` 与程序内构造的时段不走那条路。

修法分两种情况：
- **同方向重叠 → 合并**（语义上就是「这些时间都算充电」），end 取较大值
- **不同方向重叠 → 抛 ValueError**（同一时刻既充又放是矛盾配置，不能静默合并）

### 澄清：Mode B 的充电空间来自「倒送」，不是「额定减负荷」

我一开始用正负荷测 Mode B，看到充电空间恒为 0，怀疑是 bug。查公式后确认这是设计：

```python
neg_load = np.maximum(-sub_load, 0)          # 只取负负荷
charge_space = sum(minimum(rated_power, neg_load) * dt) * 效率
```

全正负荷 → 充电空间 0（本来就没倒送）；全负负荷 → 放电空间 0。这是对的。
**但这也解释了“没乘倍率”那批数据为何算不出容量**：负荷全正 + Mode B = 充电空间为零。

### 新增测试

`tests/verify_periods_overlap.py`（22 项）：相邻合并 / 有间隙不合并 / 跨午夜 /
同方向重叠合并 / 全包含 / 重叠延伸 / 不同方向报错 / 数值验证 800→1200 而非 1400 /
Mode B 语义确认 / `_valid_periods` 仍独立工作

### 验证

```
全套：PASS 69 / FAIL 0 / ENV·TIMEOUT 0
```

---

### 列名识别与数据清洗

版本号不变。用户指出重点不在倍率（程序里可调），而在「数据清洗和列名识别」。
逐项探测后发现七条真实缺陷，全部属于「不说一句话就把行丢了 / 解错但不算错」那类。

### 时间列名（4 条）

| 写法 | 修前 | 修后 |
|---|---|---|
| `8点30分` | 无法识别 | 510 分 |
| `8点30` | 无法识别 | 510 分 |
| `零点` | 无法识别 | 0 分 |
| `800` / `0800` / `2400` | 无法识别 | 480 / 480 / 1440 分 |

原因：中文时长正则只写了「时」，漏了「点」；四位纯数字 HHMM 没处理。

### 日期（3 条）

| 写法 | 修前 | 修后 |
|---|---|---|
| `2026年7月1日` | NaT（整批行被丢） | 2026-07-01 |
| `2026年7月` | NaT | 2026-07-01 |
| `7月1日` | NaT | 补今年 → 7-01 |
| `260701` | **2001-07-26**（错 25 年，不报错） | 2026-07-01 |

最后一条最险：它不是不认，是认错。

### 数据清洗（2 条）

**千分位 `"1,234.5"` 被当成 NaN 丢掉** —— Excel 文本格式单元格与 CSV 带引号数字都常见。
修法：`to_numeric` 前只剥离「逗号后正好三位数字」的情况，不动欧洲小数逗号。

**资产列词表缺「回路/支路/线路/出线/设备名称」** —— 工商业项目里资产列常叫这些，
识别不出意味着多个回路的数据会混成一张图、合在一起算。同时加约束：
命中负荷强词时不算资产列（否则 `2#进线有功功率` 会被误判）。

### 新增测试

`tests/verify_colparse_clean.py`（79 项）：29 种时间写法 ✓ 24 种日期写法 ✓
资产列 7 正 6 负 ✓ 千分位/文本非数值/负数/空值/分列/中文日期全链路 ✓

### 验证

```
全套：PASS 68 / FAIL 0 / ENV·TIMEOUT 0
```

---

### 测试套件补强

版本号不变。这一轮不加功能，只补三条此前完全没被测过的链路，补的过程里抓到并修掉一个会静默套错映射的缺陷。

### 修复：映射相似度兜底会套用不存在的列

`Config.recommend` 有三级匹配：文件名模式 → 列指纹 → 相似度兜底。
**第三级只算 `_sim`，没校验 `_valid_map`。** 于是：

```
记忆: A线文件 → load_col='A线总有功'
新文件列: ['采集时间', 'B线总有功', '电流A相']
结果: 返回 load_col='A线总有功'（这列不存在）
相似度 0.950（date/time 精确匹配，asset_col 为 None 给满分）
```

后果：用户看到「映射自动套上了」，实际取数会报缺列或取错列。同一个采集系统的不同产线最容易撞上。
修法：第三级也加 `_valid_map` 前置判断。宁可让用户重选，也不拿不存在的列继续算。

### 新增三套端到端测试（+43 断言，全套 64 → 67 脚本 / 799 → 842 断言）

**`tests/verify_e2e_batch.py`（13 项）—— 多文件批量**

此前所有端到端都是单文件。真实用法是「一次拖入 7 个月，映射一次其余自动套用」。覆盖：
- 7 个月顺序批量，每月的月份/天数/96 点/min/max 逐个核对
- 跨年边界（2026-12 → 2027-01）不混组
- 映射自动套用（3/3 命中同一套）
- 串位防护（A 线映射不套给 B 线文件）
- 单文件失败不影响其余

**`tests/verify_config_persistence.py`（17 项）—— 配置持久化**

`Config` 44 个方法此前只有 3 个被测试碰过。覆盖：
- 保存 → 重新加载 → 数据一致
- 损坏 JSON → 从备份恢复（不崩溃，`restored_from_backup` 标记为真）
- 备份轮转不超上限
- 映射记忆三级匹配各自验证
- 串位防护
- 嵌套 dict 不在实例间共享（P2-9）

**`tests/verify_export_concurrency.py`（9 项）—— 8 进程出图压测**

此前只压过 2 进程 × 5 轮，而用户机器 8 核实际跑 8 进程。覆盖：
- 8 进程同轮并发：8/8 成功，产出 8 个文件，**内容互不相同**（证明原子占位生效）
- 重复 5 轮 × 8 进程 = 40 次出图，全部成功
- 取消后无 0 字节半成品、无 .tmp 残留

### 验证

```
全套：PASS 67 / FAIL 0 / ENV·TIMEOUT 0
```

### 已知未做

- GUI 真实交互（点击/勾选/翻页）仍未自动化。175% 缩放下程序化鼠标五次全落空，`PrintWindow` 仅在窗口位于 (0,0) 时坐标与屏幕一致——成本远超收益，维持「源码契约断言 + 人眼点一遍」。
- 性能基线（10 万行文件、365 天 × 96 列的耗时）没有测试。当前无性能投诉，暂不建。

---

## 对外口径修正 — 2026-11-10（文档，不改功能）

### 电价规模：32 → 33 个价区

数据从 2026-06 版起就是 **33 条**（河北拆冀北/河北南网、内蒙古拆蒙东/蒙西；覆盖 31 个省级行政区），CHANGELOG 里 `province 32 → 33` 也早在 rev21 记过，但 README、英文摘要、对比表、PYPI 说明与站点首页一直写着 32。本轮 11 处全部对齐：

| 位置 | 原 | 现 |
|---|---|---|
| README 英文摘要（2 处） | 32 provincial tariff tables | 33 grid pricing zones |
| README 对比表 / 正文（4 处） | 32 省、32 个省级行政区 | 33 个价区、33 个电网价区 |
| README 仓库清单 / 贡献指引（3 处） | 32 个省级行政区 | 33 个电网价区 |
| PYPI-README | 32 个省级行政区 | 33 个电网价区 |
| 站点首页 + 结构化数据（2 处） | 32 个省级行政区 | 33 个电网价区（覆盖 31 个省级行政区） |

配套仓库 [loomgrid-tariffs](https://github.com/172629438/loomgrid-tariffs) 同步修正，其 README 原先标题写 32、正文写「全库 33 行」，自相矛盾。

### 发布面

`docs/` 是 Pages 发布根（`branch=main, path=/docs`），目录内所有文件对外可读。本轮清理：

- `SESSION-NOTES.md` 与 `迭代总结-v2.3.24-2.3.39.md` 移入 `notes/`——它们零引用且属内部资料，之前放在 `docs/` 等于公开挂出
- 删 `docs/22a5e1905df042cdbabc91e3f6a2ef32.txt`（32 字节，内容就是那串哈希本身）
- 站点首屏音频 `we-never.m4a`（1.19 MB）`preload="auto"` → `"none"`：原来打开页面就预下整首，改后点播放才下，行为不变
- `sitemap.xml` 的 `lastmod` 从 2026-11-02 跟到 2026-11-10

---

## 仓库整理 — 2026-11-04（文档与结构，不改功能）

版本号不变。这一轮只动“别人看到的东西”：主页口径、目录形状、Release 说明。

### README 口径对齐实测

| 项 | 原写 | 实测 |
|---|---|---|
| 现役 Fusion | v2.3.7 | **v2.3.8** |
| 现役 Ultra | v3.2.2 | **v3.2.9** |
| Fusion 行数 | 10,584 / 10,400（两处不一致） | **7,995** |
| Ultra 行数 | 36,175 | **36,245** |
| 类数 | 96 | **99** |
| 包体 | 114 MB（解压 286 MB） | **135 MB**（zip 实测 141,902,176 字节） |

原因：版本号写的是上一个版本，行数是 v2.3.4 时代的数——Fusion 在 2026-11-03 那轮重写后从 10,584 行降到 7,995 行，README 没跟上。解压体积无实测依据，改为只报 zip 包体。

### Release 正文

18 条全部有下载指引与版本指引。原先 3 条缺下载指引（含现役 Ultra v3.2.9）、12 条旧版把“现役”指向 v2.3.1 / v3.2.2。

### 仓库根目录收纳

根目录从 16 个被跟踪文件降到 10 个：

| 原位置 | 新位置 |
|---|---|
| `负荷曲线批量生成Ultra.py` | `apps/` |
| `负荷曲线批量生成工具 Pro 融合版 (v2.3).py` | `apps/` |
| `备份程序.py` / `参考程序.py` | `legacy/` |
| `LoomGrid.sln` | `winui/`（内部 3 处 `..\src\` / `..\python-core\` 同步修正） |
| `SESSION-NOTES.md` | `docs/` |

连带同步了 tests/ 与 tools/ 下 31 处路径常量、`tools/build_fusion_only.py`、`pack_release.py`、`source_gate.py`、`build_all_exe.py`、`build_exe_cx.py` 的源文件映射。`AGENTS.md` 留在根：它是 agent 工具链的自动发现锚点，移走后协作约定读不到。

验证：`tests/verify_invariants.py` 13 项、`verify_algorithms_math.py` 12 项、`verify_alg_parity.py` 各 exit=0；可执行路径残留 0 处；sln 三个工程路径均指向真实文件。

---

> ## 版本重新编号说明（2026-10-28）
>
> v3.2.2 ~ v3.2.7 与 v2.3.1 ~ v2.3.3 这些中间版本有两个共同问题：
> **源码从未提交进仓库**（改完直接打包，下一版覆盖本地文件），
> **Release 上的包又打不开**（cx_Freeze 排除 `unittest` 导致，见下）。
> 两者叠加的结果是这些版本号既无源码可追溯、又无可用安装包可验证。
>
> 按「每一个发布版本都必须有源码、都必须有能打开的 exe」这条标准，这些版本号被撤销并重新使用：
>
> | 原版本 | 新版本 | 依据 |
> |---|---|---|
> | Ultra v3.2.8（最终代码） | **v3.2.2** | v3.2.8 是 v3.2.7 的超集，v3.2.7 又是 v3.2.2 起全部修复的累积 |
> | Fusion v2.3.4（最终代码） | **v2.3.1** | v2.3.4 是 v2.3.1 起全部修复的累积 |
>
> 原各版本的更新说明**全部合并进新版本条目，一条未删**。版本号变了，工作记录没有丢。

---

## v3.2.9 — 2026-11-02（Ultra）

> 与 Fusion v2.3.6 的 C1/C2/C4/C5/C6 对齐。
> v3.2.3~v3.2.8 是历史编号（修复已并入 v3.2.2），故跳到 v3.2.9。

### C1 无法识别的时间点不再被静默丢弃

与 Fusion 同源：`_parse_min` 失败返回 `9999`，`/60 = 166.65` → `argsort` 排到末尾
→ 所有时段都在 0~24 内，`searchsorted` 找不到 → 该点连同负荷数据静默消失。

Ultra 版在入口多了形状检查，其余结构一致。同样改为入口显式检出 `> 24.0`、
计数、`log.warning`、从 `hours` 与 `load_array` 同步剔除；全无效时记 error 并
返回 `[], [], [], []`（保持 Ultra 自己的返回风格，与 Fusion 的 `[empty], [empty], [], []` 不同）。

### C2 删除 compute_daily_spaces（79 行死代码）

零调用。删前全库确认只在定义行出现一次。三处引用一并处理：
① 函数本体删除；② 原文备份 `_tmp/ultra_compute_daily_spaces.removed.txt`；
③ L17542 的口径注释原本写着「见 compute_segmented_spaces / compute_daily_spaces」，
已改为只指向现役实现，并注明另一函数已删——否则后来的人会去找一个不存在的函数。

### C4 全零段列不再占位（顺带消除重复列）

**先发现的问题比 C4 本身更严重**：`compute_segmented_spaces` 的三个分支
（充电段 9754/9759、放电段 9777/9780、平段 9786/9787）都向 `charge_labels` 与
`discharge_labels` 同步 append，两个列表因此**内容完全相同**；
而表头是 `['月份'] + charge_labels + discharge_labels`——**每个段出现两次**。

按 C4 的判据（所有月份该段之和为 0 则隐藏）扫描后：

- 充电段 → 充电列有值保留，放电列全零隐藏
- 放电段 → 放电列有值保留，充电列全零隐藏
- 平段 → 两边全零，两列都隐藏

**净效果：每个段只出现一次，平段消失。**

判据提成 `_visible_seg_indices()`，表格、Excel 导出、CSV 导出三处共用一个实现——
否则界面上看不到的列，导出文件里还在。

**连带效果**：「月最小值」原本取 `min(seg_values)`，而 `seg_values` 含大量占位零列，
所以恒等于 0；跳过全零列后它才等于真实的最小段值。

### C5 编码探测的 chardet 从未真正运行

**这是 Ultra 独有的严重缺陷**：`_detect_enc` 把 chardet 检测整段写在
`except (OSError, IOError)` 里，而**打开成功的文件根本不会进入那个分支**。

```
try:
    with open(fp,'rb') as f:
        if f.read(3) == BOM: return 'utf-8-sig'
except (OSError, IOError):        # ← 只有打不开才进来
    ...
    chardet.detect(raw)           # ← 而这里再次 open 同样会失败
```

正常路径：读 3 字节 → 非 BOM → try 块正常结束、不抛异常 → **except 不执行**
→ chardet 从不参与 → 直接落到 fallback 顺序尝试。

UTF-8 / GBK 靠 fallback 循环能兜住，掩盖了问题；**Big5、Shift-JIS 这类
既非 UTF-8 也非 GBK 的编码只可能靠 chardet 识别**，对它们彻底失明，
最后落到 latin1，整表乱码且无声。

修法：chardet 移到正常路径（BOM 检查之后），保留原有的 mtime 缓存机制，
识别出的 GB 系统一升 `gb18030`，落到 `latin1` 时 `log.warning`。

**另修两处**：
① 整块路径的编码回退链顺序是 `['utf-8-sig','gbk','gb18030','gb2312','latin1']`——
`gbk` 排在 `gb18030` 前面（超集应优先），且缺 `utf-8`。已改为
`['utf-8-sig','utf-8','gb18030','gbk','gb2312','latin1']`，与 Fusion 对齐。
② 回退链落到 `latin1` 时同样加 `log.warning`。

### C6 CSV 坏行不再拖垮整表

主路径 `on_bad_lines='skip'`。同 Fusion 踩过的坑：callable 只有 python/pyarrow
引擎支持，C 引擎会抛 `ValueError`，故主路径用字符串，回退分支才挂 callable。

**另修一处**：`fsize` 取大小失败时原设 `0`（当成小文件整块读入），
一个 2GB 网络盘文件可能直接 OOM。改为 `-1` 并让分块判断包含 `fsize < 0`——
与 Fusion 侧早先的修法对齐。

---

## v3.2.9 补丁 — 2026-11-03（Ultra）

### 日明细表同样是旧的重复列口径

Fusion 在 v2.3.7 修了 `_fill_daily_table`，Ultra 侧没跟上——**又是双实现的老问题**。

Ultra 的日表：

```python
col_labels = ['日期'] + self.charge_labels + self.discharge_labels + ['日最小值(kWh)']
```

两个标签列表内容完全相同，每个段名印两遍；`vals` 里混入充电段的放电值（恒为 0），
`min(vals)` **永远是 0**。

**Ultra 比 Fusion 多一层分叉**：`daily_need` 有两条路径——

- 「满载」路径用 `min(c_segs[i][d], d_segs[i][d])` 再取 max，平段两边都是 0，
  `max` 不受影响，**这条本来是对的，没动**；
- 「最小可行容量」路径直接用 `min_val` —— **恒为 0**，是真正出问题的那条。

修法：用已有的 `_visible_seg_indices()` 筛列、同索引充+放相加（互斥，只有一个非零）、
同名段加序号。CSV 导出的日表头同步改。

### 文档修正

- `AGENTS.md`：删掉与新版判据矛盾的旧段「打包后必须验证」（旧的按窗口数、新的按标题，
  两段并存会让人以为要数窗口）；`pack_release.py` 示例版本号 2.3.6 → 2.3.7；
  第六节补上 C4 在日表的漏改。
- `CHANGELOG.md` v2.3.6 条目里「Ultra 侧未同步，需人工对齐」已过时——Ultra v3.2.9
  早同步了 C1，标注更新。

### tools/build_fusion_only.py

`ROOT` 原写死 `C:\Users\Administrator\.hanako\repos\172629438__loomgrid`，
换一台机器直接跑不了。改为 `os.path.dirname(os.path.dirname(os.path.abspath(__file__)))`。

顺带在 `EXCLUDES` 的 `unittest` 上加了注释：PyInstaller 路径下排掉它会崩
（matplotlib → pyparsing → pyparsing.testing 在模块级 import unittest），
cx_Freeze 实测可用，所以保持现状不改，但换打包器时先验这一项。

---

## v2.3.14 — 2026-11-04（Fusion，撤回 v2.3.13 的错误修改）

> v2.3.13 我判定「容量反推方向反了」，**那个判断本身是错的**。这版改回。

### 业务语义（这一节比代码重要）

```
容量 c 满足某天  ⟺  c ≤ 当天的最小容量（四个空间里最小的那个）
```

因为电池装得比当天的充放空间大，就会**充不满、放不完**——那天不算满足。
**容量越小越容易满足。**

所以「满足 N 天」要取第 `len-N+1` 小，即 `sorted[len-N]`。原实现正是这个。

算例（365 天，要满足 330 天）：

| | 取值 | 实际满足天数 |
|---|---|---|
| 原实现 `sorted[365-330]` | 第 36 小 | **330 天** ✓ |
| v2.3.13 改后 `sorted[329]` | 第 330 小 | 36 天 ✗ |

### 为什么没被拦住

我用自己编的语义写了测试：

- `verify_e2e_capacity` 里断言「满足 10 天 → 容量 = 最大值」，按错误语义推的
- `verify_pipeline` 的 G3 原本写着「全取 → 最小值 100」（正确的），我把它改成了「→ 最大值 470」

**两条测试都被改成了错误的期望值**，于是没拦住，反而给错误背书。

### 处理

- `core/spaces.py`：恢复 `idx = len - target_days`，docstring 写清业务语义
  （容量越小越容易满足 / 满足 N 天取第 len-N+1 小 / 附 365→330 算例），
  防止下次再按「覆盖率」直觉改反
- `verify_pipeline.py`：G3 改回「全取 → 最小值 100」
- `verify_e2e_capacity.py`：按正确语义重写第五组，新增三条
  （满足 5 天 → 第 6 小 = 600；目标天数越大容量越小；两方向自洽）

### v2.3.13 里保留的部分（与容量反推无关，仍然有效）

- 端到端测试套件三层（138 项）
- 示数表跨天伪差值修复（−1520 kW 尖刺）
- 长表示数表 UI 入口

全套：**PASS 63 / FAIL 0 / ENV 0**。

---

## v2.3.13 — 2026-11-04（Fusion，端到端测试套件 + 两个修复）

> 这一版的主线是「把测试从点状变成端到端」，顺带被测试抓出两个真 bug。

### 端到端测试套件（三层，138 项断言）

| 层 | 脚本 | 验什么 | 项数 |
|---|---|---|---|
| 形态 | `verify_e2e_forms` | 8 种数据形态走「读→扫描→取数→算空间→出图」 | 105 |
| 一致性 | `verify_e2e_consistency` | 同一份真值用长表/宽表/点序号表达，**取出的数据逐元素相等** | 18 |
| 口径 | `verify_e2e_capacity` | mode A/B/C 两套充电算法、ignore_negative、容量-天数互算、跨午夜 | 15 |

样本真值库在 `tests/_e2e_fixtures.py`：先造一份真值，再派生成 14 个文件形态。

### 修复一：容量反推方向反了（从旧版就存在）

```python
idx = max(0, len(sorted_mins) - target_days)   # 旧
idx = min(len-1, max(0, target_days - 1))      # 新
```

日需求 `[100..1000]` 十日：

| 目标 | 旧返回 | 应返回 |
|---|---|---|
| 满足 10 天 | 100 | **1000** |
| 满足 1 天 | 1000 | **100** |

两者只在 `target_days = (len+1)/2` 时碰巧相等，所以长期没被发现。
`verify_pipeline.py` 的 G3 断言当时写的正是旧行为（「全取 → 最小值」），已修正。

**影响**：用户填「希望一年满足 300 天」，拿到的是严重偏小的容量。

### 修复二：示数表跨天伪差值

日重置表在跨天边界算出 `次日首点 100 − 当日本末 480 = −380`，
除 0.25h = **−1520 kW**。原实现只把它从「换表报警」名单里摘出来，值本身还留着，
于是曲线上一个巨大负尖刺，均值从 16 被拉到 7.96。现在置 NaN。

### 修复三：长表形态的示数表补上 UI 入口

原来「示数表」只是宽表模式下的选项。长表形态（采集日期 + 采集时间 + 累计电度）
选长表后 `convert_accumulated` 恒为 False，累计读数被当成功率直接画。
后端一直支持，只是 UI 没入口。现在 MappingDialog 里多了个只在长表模式显示的勾选框。

### 测试过程中澄清的三个认知

1. **分组维度是「资产 × 月份」**，不是「资产 × 日期」——三天同月是一组
2. **宽表示数差分是横向的**，跨天回绕在行与行之间，不影响行内差分，
   所以宽表不需要「月累计检测」（长表才需要）
3. **长表示数表若日期时间合并成一列**，`_convert_accumulated_to_power` 无法拆分，
   整表丢弃（`dropped_ratio=1.0`）；必须用分开的日期/时间两列

### 已知未修

- 宽表示数转换 `_wide_row_accumulated_to_power` 没有月累计检测（但按④第 2 条，影响很小）
- 出图竞态只压了 2 进程 × 5 轮，4/8 进程未测
- 界面改动是源码切片断言，未在真实窗口逐一点过

全套：**PASS 63 / FAIL 0 / ENV 0**。

---

## v2.3.11 — 2026-11-04（Fusion，补上两种评估策略本该有的区分）

> 旧版写了一个 `if use_min_all` 分支，但它一段也不影响结果。这版把它接上。

### 旧版的原意（tooltip 原话）

```
最小可行容量: min(所有充放段)  → 全天候可行, 最保守
满载利用率:   max(min(c₁,d₁), min(c₂,d₂)) → 最苛刻循环跑满
```

三处代码的实际状态：

| 位置 | 是否区分 |
|---|---|
| `_get_all_filtered_daily_mins`（容量反推） | ✅ 区分 |
| `_check_day_satisfied`（满足天数判据） | ❌ 恒用「某次循环够」 |
| `_calc_days_from_capacity` | 有个 `if use_min_all`，但取到的列表只用来算 `n_days` |

即：**想区分，但没接上**。

### 本版补齐

`_check_day_satisfied` 按 `est_combo` 分支：

- 最小可行 → **所有充放段的空间都 ≥ 可用容量**（全天候可行）
- 满载 → **存在某一次循环，充放都 ≥ 可用容量**

判据与容量反推侧统一：「只有满载利用率算满载」，其余（含默认）算最小可行。
删除 `_calc_days_from_capacity` 里失效的 `use_min_all` 分支。

### 行为影响

**最小可行容量模式下「满足天数」会比原来少**（判据变严），满载利用率模式与之前一致。

示例：两次循环 300/280 与 120/110、容量 200

| 策略 | 结果 |
|---|---|
| 满载利用率 | 满足（第一次循环够） |
| 最小可行容量 | 不满足（第二次 120/110 不够） |

一充一放时两种判据等价（列表只有 1 项）。

### 测试

`tests/verify_est_strategy.py`（15 项）：两种判据的分歧点、
「最小可行从不宽于满载」（5 组场景）、一充一放时两者等价，
以及三处 AST 契约（含失效分支已删）。

全套：**PASS 59 / FAIL 0 / ENV 0**。

---

## v2.3.10 — 2026-11-04（Fusion，回滚错误的吞吐量口径）

> v2.3.9 里有一处把算法改错了，这版回滚。

### 改错了什么

v2.3.8 把主程序三处「逐段配对 min」改成「当日总充与总放取瓶颈」，
理由是「剔除占位零后 `c_arrs[i]` 与 `d_arrs[i]` 不再是同一循环」。

**这个理由是错的。** `_drop_zero_segments` 保留原顺序：

```
c_segs = [300,   0, 250,   0]      四段：充电1 / 放电1 / 充电2 / 放电2
d_segs = [  0, 280,   0, 240]
剔除全零后   c_arrs = [300, 250]，d_arrs = [280, 240]
```

索引 `i` 就是第 `i` 次循环。逐段配对算的正是「第 `i` 次能搬多少」。

### 后果（只在两充两放下发生）

两次循环各 120/120、容量 200：

| 口径 | 结果 |
|---|---|
| 逐段配对（正确） | 不满足（单次 120 < 200） |
| 总量口径（v2.3.9） | 满足（`min(240,240)=240 >= 200`） |

总量口径把两次循环合并成一次，掩盖「单次不够」的事实，
导致**「满足天数」偏高、容量反推偏小**。一充一放不受影响（列表只有 1 项）。

### 回滚三处

- `_check_day_satisfied`：恢复「存在某次循环，充放都 ≥ 可用容量」
- `_get_all_filtered_daily_mins` 满载分支：恢复 `max(pair_min)`
- `_fill_daily_table` 满载列：恢复逐段配对，但**改用剔除占位零后的列表**

最后一处要单独说：它原来直接用含占位零的 `c_segs`/`d_segs`，配对 min 恒为 0，
整列永远 0.000——**那才是真 bug**。正确的修法是「先过滤再配对」，
不是「换口径」。v2.3.8 当时把两个问题混在一起了。

主程序不再 import `daily_throughput_series`；该函数仍在 `services/capacity.py`
（`daily_throughput_kwh_per_day` 等在用）。

### 测试

`tests/verify_daily_throughput.py` 重写：从「断言三处用总量口径」
改为「断言三处用逐段配对 + 两种口径的分歧点对照」，18 项。

全套：**PASS 58 / FAIL 0 / ENV 0**。

---

## v2.3.9 — 2026-11-04（Fusion，全面审查集中修复）

> 独立审查线产出 21 条缺陷，逐条复核后分两批修完：v2.3.8 修了 8 条，本版修剩下 12 条
> （2 条 P1 + 16 条 P2 中除去已修与判定不改的部分），并回补一个搬目录引入的 P0 回归。

### P0（本版新发现）

**主程序搬进 `apps/` 后加载不到 `core`。** `e02bb0a` 把两个主程序从仓库根搬到 `apps/`，
同步了 `tools/` 与 `tests/` 的路径常量，但漏了主程序自己的模块根探测：

```python
_PKG_ROOT = os.path.dirname(os.path.abspath(__file__))
```

搬到 `apps/` 后这个值是 `apps/`，而 `core/` `services/` `plotting/` 仍在仓库根。
**双击直接跑不起来**（`ModuleNotFoundError: No module named 'core'`）。
`e02bb0a` 当时的验证只跑了 invariants / algorithms_math / alg_parity 三个脚本，
它们都不加载主程序，所以没照出来。

修法：探测时若当前目录没有 `core/`，向上找一层含 `core/` 的目录。
打包产物不受影响（PyInstaller 已把模块打进去）。

### P1 两条

**出图文件名竞态（多进程互相覆盖）。** 原实现先 `os.path.exists` 判断再直接写，
两个绘图进程会同时认为同名文件不存在，后写者覆盖先写者；两者还共用同一个
`outpath.tmp`，一个进程的清理会把另一个的临时文件删掉。

实测：5 轮并发提交两个同名任务，修前 5/5 轮只有 1 张 png（3 轮还多一个失败），
修后 5/5 轮 2 张（`…png` + `…_1.png`）。

修法：`O_CREAT|O_EXCL` 原子占位（`_reserve_output_path`）、临时文件名带 pid 与
线程标识、`finally` 里用 `_written` 标志区分成功与失败，取消时不删已生成的图。

**示数表差分失败静默回退原始示数。** 两个失败分支只打日志就 `return df`，
把**原始示数**交回下游当功率画。

实测：字符串示数画出来是 100/101/102，月度累计是 1000/1001/1002——
都是一条单调上升的曲线，用户看不出量纲错了。

修法：失败分支在 `df.attrs` 写 `accumulated_error`，`_parse_long_to_standard`
检测到后抛 `ValueError`，`_translate_error` 原样透出原因。
**正常日重置示数表行为不变**（首点 4.0 kW、95 行）。

### P2 十六条

| 编号 | 内容 |
|---|---|
| P2-1 | 文件表型检测失败从「预置长表」改为返回 `None` + 红字提示（`long` 会把宽表读错） |
| P2-2 | `_valid_map` 硬取 `m['format_type']`，旧配置缺键即 KeyError → 改 `.get` |
| P2-3 | 配置损坏且无 `config_backups/` 目录时启动抛 `FileNotFoundError` → 先建目录 |
| P2-4 | `23.999` 被解析成 `24:00`（「23:60」）；`_fmt_time('8时')` 原样返回 → 规范化 |
| P2-5 | 转置宽表的无年份日期样本永不采集（索引错位） |
| P2-6 | 8 位纯数字日期被当成表号 |
| P2-7 | 容量线填 0 被当作「没有容量线」→ 改为显示「未设置」 |
| P2-8 | 长表同一分钟多条记录只留第一条 → 按均值聚合（与加载阶段同口径） |
| P2-9 | `DEFAULT_CONFIG` 浅拷贝，嵌套 dict 被所有实例共享 → 锁内深拷贝 |
| P2-12 | `_update_cap_label` 自动勾选「需量限制」，改变用户参数 → 去掉 |
| P2-14 | `_safe_get_col` 相似度 0.6 就自动换列 → 提到 0.85（宁可报缺少列也不猜错列） |
| P2-15 | 列名 `1..96` 的宽表只画前 24 列 → **识别为采样点序号**，标签按 `24h/点数` 生成 |
| P2-16 | 日表「日最小值」对「缺失」和「真 0」不作区分 → 全零显示「—」 |
| P2-17 | 导出确认表提示「⚠ 将覆盖」，实际会改名加后缀 → 改文案 |
| P2-18 | 导入配置绕过 `Config` 的锁且不刷新界面 → 持锁 + 刷新 |

### P2-15 的返工记录

第一版修法是「整组纯数字且 max>24 就全剔除」，复核时实测：

```
_valid_time_cols(['1'...'96'])  →  0 列
扫描结果                        →  {'skipped': 'no_valid_rows', 'dropped': 3}
```

两个问题：一是 `1..96` 是采集系统导出的常见表头，**从能出图变成完全不能用**；
二是 `no_valid_rows` 的文案是「所有行的日期都无法识别」，而这类表的日期完全正常——
用户会去查日期格式，查不到原因。

返工后：整组纯数字且 max>24 时按**数值排序**返回列名（不再剔除），
标签按 `24h / 点数` 推算粒度（96 点 → 15 分钟 → `00:00…23:45`）；
点数除不尽 24 小时的（如 100 点）才报错，文案写明「100 点无法均分 24 小时」。
累加示数宽表同理，按差分**前**的列数算标签再截取，避免 96 点差分成 95 列后被判成除不尽。

### 判定不改（有意保留）

- **P2-11**（全局容量线跨资产兜底）：复核后确认计算路径不受影响——
  `_recalc_spaces` 每月会先取 `effective_billing(idx)` 覆盖，
  `compute_segmented_spaces` 用的是 `month_billing`。全局值只影响界面标签与
  mode A 的判空警告，改它等于为不存在的计算问题改显示逻辑。
- **P2-13**（时间归一与报告生成各两份实现）：属结构性重构，单独立项。

### 测试

新增 8 个：`verify_export_race` / `verify_accumulated_fallback` / `verify_column_detect` /
`verify_config_robustness` / `verify_time_edges` / `verify_date_asset_edges` /
`verify_ui_labels` / `verify_point_sequence`。

全套：**PASS 58 / FAIL 0 / ENV 0**。

### 未做的验证

- P1-6 只压了 2 进程 × 5 轮，4/8 进程未测
- P2-7/12/16/17/18 是源码切片断言，未在真实窗口点过

---

## v2.3.8 — 2026-11-04（Fusion，合并原 v2.3.8 ~ v2.3.11）

> **版本号说明（2026-11-04）**
>
> 上一个实际发布到 Release 的版本是 **v2.3.7**。之后代码里继续用过
> v2.3.8 / v2.3.9 / v2.3.10 / v2.3.11 四个号，但都**没有发布过 Release**——
> 它们只存在于注释与 CHANGELOG 里。为让版本序列与 Release 连续，
> 这四个号统一并入 **v2.3.8**，内容一条不删。
>
> 下文第一部分是本轮（2026-11-04）的修复；第二部分起是原 v2.3.9 / v2.3.8 的原文，
> 仅移动位置，未改一字。

---


> 数据接入层的静默失败清理。本版包含此前已入代码但未发版、未入 CHANGELOG 的
> `v2.3.11fix` 系列（Excel 序列号与 4 位数字判定、日期列抽样验证），以及本轮三项修复。

### 一、`2026年7月份` 整表被静默丢弃（P0，端到端实测）

`_extract_ym` 的中文日期正则只认「月」不认「月份」。「份」是中文里最常见的
月份写法，于是 `2026年7月份` 落进兜底返回 `未知月份`；而扫描层
`_scan_wide_chunk` / `_scan_long_chunk` 对 `未知月份` 的行是 `continue`——
整月数据直接消失，不报错、界面无提示。

**实测**（直调 `_scan_file_worker`，96 点宽表，同一组负荷值只换日期写法）：

| 日期写法 | 结果 |
|---|---|
| `2026-07-01` | month=2026-07 dates=3 tp=96 |
| `2026/7/1` | 同上 |
| `2026年7月1日` | 同上 |
| `2026年7月` | 同上 |
| **`2026年7月份`** | **[] 空分组，无错误** |
| `7月1日` / `7-1` | 同上（按今年） |
| `45000`（Excel 序列号） | 2023-03 |

修法：两条中文日期正则加 `\s*(?:份)?`。用非捕获组，不影响 `group(1)/group(2)`。

### 二、只有表头时，真实列名被伪造成「列1..列10」

`get_columns_fast` 原判据是 `if df is None or df.empty`。
「只有表头、没有数据行」的表 `df.empty` 为 True 但列名完全有效——旧代码丢掉
真实列名、返回 10 个占位列名。映射界面会显示 10 个不存在的列，用户手选后必然对不上。

实测：3 列且只有表头的 CSV，旧行为 `['列1'...'列10']`；新行为 `['日期','时间','有功功率(kW)']`。

### 三、空 CSV 的列名读取会抛未捕获异常

`get_columns_fast` 的 CSV 分支：第一段 `try` 失败后回退到 `sep=None`，
而**回退分支本身没有 try**。空文件在 `sep=None` 时抛
`_csv.Error: Could not determine delimiter`，直接逃到 UI 层弹「无法读取列名」。

现在回退分支也包 try，失败记 `log.error` 并返回 `[]`——调用方见到空列表会走
「未能识别任何列名」的明确分支，而不是一个含义不明的异常。

### 四、月份解析统一入口（防御性加固，附口径更正）

新增 `_parse_month_num(month_str)`，返回 `1..12` 或 `None`。
`PreviewDialog._periods_for_idx` 与 `ProfessionalWindow._recalc_spaces` 统一走它。

**口径更正**：本轮同时验证了一个反向事实——扫描层已把 `未知月份` 的行 `continue` 掉了，
所以 `month_str` 在正常数据流里恒为 `YYYY-MM`。这条修复针对的是「将来改扫描层时可能泄漏」
的防御场景，**不是已发生的线上缺陷**。最初把它当成本版最重要的修复是判断过量，此处更正。

### 五、整表被丢弃时不再静默

两处返回空列表的情况现在都能说明原因：

| 情况 | 以前 | 现在 |
|---|---|---|
| 日期列完全无法解析 | `[]`，与「空表」无法区分 | `{'skipped': 'no_valid_rows', 'dropped': N}` |
| 空工作表（只有表头） | `[]` | `{'skipped': 'empty_sheet'}` |
| 部分行日期无效 | 静默少几个月 | 正常返回，每个分组带 `dropped_rows` |

`_scan_and_prepare` 会把这些转成界面可见日志，例如
「跳过 某某.xlsx / Sheet1：所有行的日期都无法识别，共 3 行」。

同时修正一处契约不一致：主程序原来用 `GroupSummary(**item)`，而 `core.models`
的注释写明「统一从 `from_dict` 构造，而不是各处写 `**d`」。扫描层一旦在 dict 里多带
一个字段就会 `TypeError`、整批分组丢失——现已改为 `GroupSummary.from_dict(item)`。

### 六、专业分析窗口因 `PlotOptions.from_dict` 不存在而必然打不开（P0）

阶段 1 把 `PlotOptions` 搬进 `core/models.py` 时只搬了 `to_dict`，`from_dict` 丢了。
而它是既有契约，两个消费点都在用：

```
主程序 L3789   ProfessionalWindow(plot_options=...to_dict())   传的是 dict
主程序 L4416   self.plot_options = PlotOptions.from_dict(...)  ← AttributeError
主程序 L5411   update_asset_summaries 里同样
plotting/curves.py  dict 分支也调它
```

后果：点「专业分析」后窗口不出现。两个入口（首开 / 切表号）都命中，整条功能不可用。

实测：`python -c "from core.models import PlotOptions; PlotOptions.from_dict({})"`
→ `AttributeError: type object 'PlotOptions' has no attribute 'from_dict'`。

修法：给 `PlotOptions` 补 `from_dict`，用 `dataclasses.fields()` 取白名单——
以后给数据类加字段时只要 `to_dict` 同步，这里自动跟上。

### 七、映射超时后的「确定」会串到下一个文件上（P0）

`_parse_and_map` 超时后是 `break` + `continue`，跳过该文件进入下一个。
但 UI 线程还阻塞在第一个 `dlg.exec()` 里；用户随后的「确定」会唤醒**下一个文件**的等待，
因为 `set_mapping_result` 只设 `dialog_result` + `dialog_event.set()`，没有任何代次校验。

结果：a 文件的列映射被套到 b 文件上——列名对得上就用错列算错数据，对不上就报「缺少列」。
两种都不报真因。

修法：超时改为中止整个任务并提示，不再「跳过继续」。
宁可让用户重来，也不能拿错映射继续算。

### 八、逐日吞吐量三处各自实现，两处被占位零压成 0（P0/P1）

`compute_segmented_spaces` 返回的四个平行列表里，每个段在非本方向那一侧是**占位零**。
主程序三处各自写「逐段配对 min」：

| 位置 | 旧后果 |
|---|---|
| `_check_day_satisfied` | 容量 > 0 时「满足天数」恒为 0；容量 = 0 时又全真（`0 >= 0`） |
| `_fill_daily_table` 满载列 | 「日最小值」恒为 0.000 |
| `_get_all_filtered_daily_mins` 满载分支 | 同上（剔除占位零后错位，仍错） |

第一个最危险：用户看到「一天都满足不了」会把容量往大调，**方向是反的**。

而正确口径在 `services/capacity.daily_throughput_series` 里已经写死并有注释：
**当日总充与当日总放取瓶颈侧**，不是「段配段」。

修法：主程序 import 该函数，三处全改用它。新增 `tests/verify_daily_throughput.py`
同时断言纯函数行为和三处消费点的 AST 契约。

### 九、改列映射后仍返回旧数据（P1）

`DataProvider.get_group_data` / `get_load_error` 的缓存键是
`(file_path, sheet_name, month_str, asset_value)`——**不含 mapping**。
用户改过列映射后再取同一分组，直接命中旧缓存：列换了、图不变、测算不变，无一提示。

而 `_cache_key` 本来就含 format_type / date_col / load_col / time_col / mtime /
header_row / delimiter，直接用即可。新增 `_group_key(summary)` 统一入口，两处都改用它。

**顺带挖出键名不一致**：`_cache_key` 取 `mapping['hrow']`，而实际读文件取
`mapping['header_row']`（provider.py L178 / L223）。于是「改表头行」永远不影响缓存键。
这条是写测试时（“不同 header_row 应产生不同键”）现场抓到的，不修测试。

### 十、无年份日期 + `24:00` 导致每天最后一点被丢（P1）

`_to_dt` 补年份时拼的是 `f"{year}/" + '01-01 24:00'` = `2026/01-01 24:00`（混合分隔符）；
而 `24:00` 分支用 `(\d{4}-\d{2}-\d{2})` 提日期——匹配不上 → `NaT` →
该行被 `dropna(subset=['__dt__'])` 丢掉。

后果：96 点变 95 点，日均值与时段边界都偏一格。而且只在「有 24:00 且日期无年份」
这一种组合下发生，同一批文件有的正常有的丢点，很难发现。

修法：补年份时把 `/` `.` 统一成 `-`，并把日期提取正则改为 `\d{4}-\d{1,2}-\d{1,2}`
（兼容月份/日不补零）。实测五种写法（`01-01` / `1/1` / `01.01` / 有年份 / 无年份）
全部归到次日，NaT = 0；真非法值仍为 NaT，没把错误藏起来。

### 十一、中间宽表文件名未消毒（P1）

`services/export.py` 的 `export_midwide` 直接用 `summary.asset_value` 拼文件名：

```python
asset = summary.asset_value or "未命名"
filepath = os.path.join(output_dir, f"中间宽表_{asset}_{mstr}.xlsx")
```

而资产列的值只经 `_normalize_asset`（strip + 空值替换），不做字符过滤。
用户表里写 `A/B栋` → 路径插斜杠 → `OSError` 或文件落到意外子目录；
含 `:` `*` `?` 直接写不进去。

同一个文件里的 `plot_group` 走了 `_sanitize_name`，**只有这条漏了**——两处不一致。
修法：`asset = _sanitize_name(summary.asset_value or "未命名")`，一行。

### 十二、报告用资产名前缀反查，资产 `1` 吃掉 `10`（P1）

主程序 `_generate_report` 与 `services/export.generate_report` 两份实现都用：

```python
if base.startswith(_sanitize_name(s.asset_value)):
```

资产 `1` 与 `10` 同时存在时，`"10_202602_负荷曲线.png".startswith("1")` 为真，
那一行的**表号 / 月份 / 源文件三列全取错**（文件名列是对的）。
用户核对时只会觉得「这张图月份不对」，很难定位是报告错而不是数据错。

修法：两份实现都改成「用同一套模板算出期望文件名再全等比较」。
`services/export.generate_report` 新增 `filename_template` 可选参数（默认 `DEFAULT_FILENAME_TEMPLATE`），
主程序取 `self._thread.filename_template`。


---

> 以下为原 **v2.3.9** 与 **v2.3.8** 的条目原文（未发版，并入本版）。

---


> 两处修复。第一条是阶段 0 采基线时暴露的静默错误，第二条是 v2.3.7 我自己引入的回归。

### C9 宽表行累计被误判为转置宽表（静默错误）

`_detect_transposed_wide` 原判据只看「前 3 列的值能否解析成时间」。
而宽表行累计格式的表，`00:00` 列因每天重置全是 `0`，`_parse_min("0")` 是**成功**的
——于是整表被判成转置形态，输出 `[95, 1]` 的垃圾数据，月份还变成当前月，
**全程不报错**。正确形态本该是 `[3, 96]`。

J1 那次「转置优先于宽表」的优先级修复把它压掉了：判据放宽之后，
任何前几列全是数字的表都可能被误认。

**新判据**：转置表的时刻列有三个硬特征——数量足够、互不重复、覆盖一天。

```python
valid = time_vals[time_vals != INVALID_MINUTES]
if len(valid) < 8:                                    # 数量足够
    continue
_uniq_ratio = valid.nunique() / float(len(valid))
_span = float(valid.max() - valid.min())
if _uniq_ratio < 0.8 or _span < 720:                  # 互不重复 + 覆盖一天
    log.debug(f"转置判定跳过列 {time_col}: 唯一率={_uniq_ratio:.2f} 跨度={_span:.0f}分钟")
    continue
```

**为什么这条比报错更麻烦**：它不报错。用户拿到的是「能打开、有数据、但内容全错」的表，
不会怀疑工具，只会怀疑自己的数据。

### 报告生成 100% 失败（v2.3.7 引入的回归）

v2.3.7 给报告 HTML 加转义时写了 `import html` 和 `html.escape(...)`。
但 `_generate_report` 里本来就有一个局部变量叫 `html`（存 HTML 文本）：

```python
html = f'''<!DOCTYPE html>
...
<p>输出目录: {html.escape(str(self.output_dir))}</p>
```

**Python 的作用域规则**：函数内只要某处出现 `html = ...` 赋值，`html` 在整个函数内
就是局部变量。f-string 里调用 `html.escape` 时它还未赋值 → `UnboundLocalError`。

**后果**：报告生成 18 个场景 18 次失败。而界面提示是「报告生成失败，图表不受影响」
——图表确实正常，所以这个 bug 在 v2.3.7、v2.3.8 两个版本里一直没被发现，
直到阶段 0 采集行为基线时才暴露。

**修法**：模块导入改名 `html_mod`，6 处调用同步改；局部变量保持原名不动。

**验证**（13 项）：坏写法确实抛 `UnboundLocalError` · 好写法不抛 ·
`C:\A&B\报表` → `C:\A&amp;B\报表` · `1号楼<改造>` → `1号楼&lt;改造&gt;` ·
`"引号"` → `&quot;引号&quot;`。

### 一处判据的自我修正

第一次验证转义时用 `"&" in out.replace("&amp;", "")` 判断「还有没有裸 &」，
结果 `&lt;` 和 `&gt;` 里的 `&` 被误判成问题。正确判据是正则找「后面不跟已知实体」的 `&`：

```python
re.compile(r"&(?!(?:amp|lt|gt|quot|#x27|#\d+|\w+);)")
```

**用删字符串的办法判断转义是不对的**——转义后的文本里本来就含。

---


---

> 以下为原 **v2.3.8** 的条目原文。

---


> v2.3.7 之后的一轮全面深度审查（静态扫描 + 算法边界动态验证），三处修复。

### 报告 HTML 未转义

`_generate_report` 把输出目录、文件名、资产号、失败信息四处直接拼进 HTML：

```python
html += f"<p>输出目录: {self.output_dir}</p>"
html += f"<tr>...<td>{os.path.basename(p)}</td>..."
html += f"<li class='failure'>{f}</li>"
```

「A&B楼负荷.xlsx」这类命名在工商业项目里很常见——`&` 被当实体起始符、`<` 被当标签，
报告页面结构错乱甚至整块不显示，看起来像「程序抽风」。

修法：`import html`，四处逐项 `html.escape()`。
验证：含 `&`、含 `<>`、含引号、路径含 `&` 四种破坏性输入全部消解。

### 报告生成失败却返回路径

```python
except Exception as e:
    self._log(f"生成报告失败: {e}")
    return report_path          # 文件根本没写成
```

调用方拿它显示「报告: <路径>」并挂「打开报告」按钮——点开是一个不存在的文件。
改为返回 `None`，调用方据此改文案（「报告生成失败，图表不受影响」）且不挂那个按钮。
**图表本身是好的，不该让人以为整个任务失败。**

### 分块路径的列清洗失败无日志

整块路径一直有 `log.debug(f"列清洗失败 [{c}]: {_cle}")`，分块路径写的是裸 `pass`。
同一个动作两处实现，只给一处加日志。补齐。

### 审查方法与结论

```
静态扫描（AST 遍历 10,750 行）
  裸 except        0 处      ← 这项做得好
  硬编码路径        0 处
  可变默认参数      0 处
  except Exception: pass   45 处 → 按所在函数归类，数据层 18 处逐个判，均合理
```

**算法边界 12 项全过**（AST 抽 `compute_segmented_spaces` 独立跑）：

```
充电 (500-300)×8 = 1600          ✓
放电 min(300,500)×4×0.93 = 1116  ✓
全负值充电 (500-(-200))×8 = 5600  ✓
全 NaN / 单点 / 零天             均不崩 ✓
无效时刻 → warning，全无效 → error ✓
```

**一个有价值的副产品结论**：丢中间时间点**不影响该段总时长**——`seg_dt` 是梯形权重，
少一个点会重新分配，总时长仍 8 小时 → 段能量不变。**只有丢在段边界上才会缩短时长。**
这意味着 C1 那个「丢点有 warning」的设计，影响面比最初估计的窄。

### 新增两处业务口径待确认（未擅自改）

| 编号 | 现状 |
|---|---|
| C7 | `24h_belongs_current_month` —— 配了个不生效的开关：有默认值、有 setter、变量零读取、UI 无控件 |
| C8 | `_parse_date_flexible` 日期无年份时默认今年 —— 明确决策，但跨年数据会串 |

---


### 验证

- 新增 `tests/verify_month_parse.py`（22 项，含两处消费点的 AST 契约断言）
- 新增 `tests/verify_scan_drop.py`（12 项：正常 / 「月份」写法 / 全乱码 / 空表 / 部分丢弃）
- 新增 `tests/verify_daily_throughput.py`（18 项：占位零对拍 + 三处消费点 AST 契约）
- 新增 `tests/verify_to_dt_24h.py`（9 项：24:00 与无年份日期组合）
- 新增 `tests/verify_cache_key_mapping.py`（9 项：缓存键必须含映射，含 header_row 键名）
- 新增 `tests/verify_export_naming.py`（11 项：资产名消毒 + 资产 1 不吃 10）
- `python tools/run_all_tests.py --core` → 全绿
- 端到端数据流探针：11 组日期写法逐一核对分组结果

### 下一批（已定位，未动）

- `_detect_file_format_type` 检测失败默认返回 `'long'`，宽表会被当长表读取
- `_detect_transposed_wide` 内部有两处静默 `pass`，可能让转置判定漏报

---

## v2.3.7 — 2026-11-03（Fusion）

### 修复：日明细表漏改，段名列重复且「日最小值」恒为 0

C4 只改了月汇总表 `_populate_space_table`，日明细表 `_fill_daily_table` 仍是旧口径：

```python
col_labels = ['日期'] + self.charge_labels + self.discharge_labels + ['日最小值(kWh)']
```

`charge_labels` 与 `discharge_labels` 内容完全相同（都装着全部段名），相加就是每个段名印两遍。

更隐蔽的后果在 `min_val`：旧代码把两轮循环的值都塞进 `vals`，其中包含**充电段的放电值**——
那个位置恒为 0。所以 `min(vals)` **永远是 0**，不是「各段可用空间的最小值」。

修法：与月表口径对齐——只取一份标签、同名段加序号、全零段列不显示、
同索引的充电值与放电值相加（两者互斥，只有一个非零）。

**验证**（浙江夏季六段、两天数据）：

```
新表头(5 列): 日期 | 充电1 | 充电2 | 放电1 | 日最小值(kWh)
重复项: 0
被过滤: 平段1 / 平段2 / 平段3
充电1 3599.565   充电2 250.123   放电1 2966.851
```

日最小值不再是 0。但「取本周所有段的最小值」这个算法本身仍未动（见 AGENTS.md 第六节第 1 条）。

---

## v2.3.6 — 2026-11-02（Fusion）

> 用户确认后的口径落地。五项都是「代码现在这么做、也可以那么做」的地方，
> C3（月最小段总和取整行最小值）经确认保持不动。

### C1 无法识别的时间点不再被静默丢弃

**原行为**：`_parse_min` 解析失败返回 `INVALID_MINUTES(9999)`，`/60 = 166.65`。
`compute_segmented_spaces` 里 `np.diff` 非单调触发 `argsort`，把它排到末尾；
所有时段都在 0~24 之间，`searchsorted` 永远找不到它 → **该点连同负荷数据一起静默消失**。

96 点里丢 1 点，曲线看不出缺口，但日均值已经偏了。用户不会怀疑数据，只会怀疑工具。

**现行为**：入口显式检出 `> 24.0` 的值，计数后 `log.warning`，从 `hours` 与
`load_array` 同步剔除。若全部时刻都无效，记 error 并返回空结果。

⚠️ **双实现提醒**：该函数注释写明「Pro(95行) 与 Ultra(200行) 独立实现，
修改任一侧需同步更新」。

> 2026-11-03 更新：**已在 Ultra v3.2.9 同步**（修改 `compute_segmented_spaces` 同名位置，
> 入口同样检出 `> 24.0`、计数、`log.warning`、同步剔除）。
> 两侧返回风格各自保留：Fusion 全无效时返回 `[empty], [empty], [], []`，
> Ultra 返回 `[], [], [], []`。

### C2 删除 compute_daily_spaces（85 行死代码）

零调用，且口径与现役 `compute_segmented_spaces` 差 7.53%（函数内自述）。
原文备份在 `_tmp/compute_daily_spaces.removed.txt`。

删除前全库确认：`compute_daily_spaces` 只在定义行出现一次，无任何调用点。

函数内三条历史修复注释已迁出留档：

- `v2.3.1fix`: 原为 else，把平段（flat）也置成放电段，导致放电空间虚高。
- `v2.3.1fix(N3)`: 充电空间是「电网侧还能灌进去多少」，不再乘充电效率。
- `v3.0fix`: 先设负负荷掩码(2D), 再叠加时段约束

### C4 全零段列不再占位

平段在时段表里恒为 0，却占一列。现改为：先扫全部月份，**只有所有月份的所有段实例
都为 0 的段才隐藏**；任一月出现非零值就照常显示，避免藏掉真实数据。

计算层（`c_segs`/`d_segs`）完全不动，只是不显示。

**连带效果**：「月最小段总和」原本取 `min(seg_values)`，而 `seg_values` 包含平段的 0，
所以有时段含平段时该值**恒等于 0**。跳过全零列后它才等于真实的段最小值。
这不是本次引入的问题，是原本就有的表现被顺带修正。（C3 那条「应取各段 min 之和」
的口径本身仍未动。）

### C5 编码兜底不再静默

**原行为**：`DEFAULT_ENCODING_LIST` 末位是 `latin1`，它对任何字节都能解码、永不抛异常。
落到它意味着「前面全部识别失败」，但读出来只是满表错字——**看起来完全正常**。

**现行为**：① 落到 `latin1` 时 `log.warning` 明确记录；
② `_read_file_full` 用 `latin1` 读取时显式 `encoding_errors='replace'`，
让坏字节变成替换符而非抛异常中断。

### C6 CSV 坏行不再拖垮整表

**原行为**：`pd.read_csv` 未设 `on_bad_lines`，pandas 1.3+ 默认 `'error'`——
一行列数不匹配，整张表读不出来。

**现行为**：主路径设 `on_bad_lines='skip'`。

**实现上踩了一个坑**：第一版写成 callable 记行号，实测在 C 引擎上直接
`ValueError: on_bad_line can only be a callable function if engine='python' or 'pyarrow'`
——callable 只有 Python/pyarrow 引擎支持。而 C 引擎比 Python 引擎快数倍，
为记行号降级整条链路（尤其分块路径处理大文件）代价不成比例。

**最终**：主路径（C 引擎）`'skip'`，日志报「存在坏行已跳过」；
回退分支（本就是 Python 引擎）挂 callable，能记下具体行内容。
真正需要排查的情形恰好在回退时，那时能拿到行号。

### K5 版本号三处硬编码，其中一处串到了 Ultra 的号段

**为什么现在才发现**：以前所有打包验证都是「进程存活 + 读日志」，这两项都不在判据里。
按 `AGENTS.md` 的「读窗口标题」一验，第一个窗口就是欢迎弹窗，标题和正文全露出来了。

```
主窗口标题    "负荷曲线批量生成工具 Pro 融合版 v2.3.1"   ← 当前 v2.3.6，差五个版本
欢迎弹窗     "负荷曲线批量生成工具 Pro v3.2"            ← v3.2 是 Ultra 的号段
关于对话框    "负荷曲线批量生成工具 Pro 融合版 v2.3.1 (全面优化修复版)"
```

**修法**：定义 `FUSION_VERSION` / `FUSION_APP_NAME` 两个常量，三处都引用它。
以后发版只改一处。

**打包验证**（这是 `pack_release.py` 打出来的真实产物）：

```
产物    1368 文件 / 308.0 MB   压缩后 135.3 MB
冒烟    启动 20s 存活 ✓
窗口    '欢迎 — LoomGrid Fusion v2.3.6'   最终窗口数 1   ✓
```

同时新增 `tools/verify_exe_window.py`——按窗口标题判定，不用进程存活。

---

### K5（Ultra）窗口标题与欢迎弹窗没有版本号

与 Fusion 同源：主窗口写的是「🏭 负荷曲线批量生成工具 Ultra」，欢迎弹窗写「终极完美版」，
两处都没有版本号——**从窗口上无从判断跑的是哪个版本**。

修法同 Fusion：定义 `ULTRA_APP_NAME`，与已有的 `ULTRA_VERSION` 一起引用。
`ULTRA_VERSION` 本来就在（发版时会改），所以这次只是把标题接上去。

**打包验证**：

```
产物    1577 文件 / 674.2 MB   压缩后 272.8 MB
冒烟    启动 20s 存活 ✓
窗口    'LoomGrid-Ultra-v3'                              （全屏启动动画）
        '🏭 LoomGrid Ultra v3.2.9'                        （主窗口）
        '👋 欢迎使用 — LoomGrid Ultra v3.2.9'              （模态欢迎框）
✓ 通过（窗口数 3 是启动动画 + 主窗 + 模态框的正常序列）
```

**同时修正 `verify_exe_window.py` 的判据**：原先把「窗口数 > 1」当失败，
对带启动动画的 Ultra 是误判。改为**只看标题**——无窗口、标题不含关键词、
或出现 Fatal error / Python error 这类对话框才算失败。窗口数降为提示信息。

---

---

## v2.3.5 — 2026-11-02（Fusion）

> 上一个可用版本号是 v2.3.5：v2.3.3 / v2.3.4 是历史版本，其修复已并入 v2.3.1，
> 代码里留下的 `v2.3.3fix` / `v2.3.4fix` 注释属于历史标记。

### 修复：三个对话框处理器缺异常保护，异常时线程永久卡死

**这是本轮最严重的一处**——它不是算错数，是**整个程序失去响应**。

**三个 handler 的共同模式**：`_handle_mapping_request` / `_handle_preview_request` /
`_handle_export_confirm_request` 都是

```python
dlg = XDialog(...)                    # ← 可能抛
if dlg.exec() == QDialog.Accepted:
    self._thread.set_X_result(...)
else:
    self._thread.set_X_result(None)
self._dialog_active = False
self._set_ui_state('processing')
```

**线程侧**是无超时等待：

```python
self.signals.X_request.emit(...)
self.dialog_event.clear()
self.dialog_event.wait()              # 没有 timeout
```

**三者原本都没有 try/except。** 只要中间任何一步抛出——对话框构造失败、
`_detect_file_format_type` 读文件出错、`_handle_export_confirm_request` 里
`data['filename_tpl']` 这类十余个直接取键缺一个（KeyError）——`set_X_result`
**永远不会被调用**，`dialog_event` **永远不会被 set**，线程**永久阻塞**，
UI 停在 `dialog_open`，用户只能强杀进程。

**修法**：新增 `_dialog_handshake` 装饰器，挂在三个 handler 上。

它不改 handler 的 body，只在外面套一层：

1. 临时把 `self._thread.set_X_result` 换成记账包装，记录"已回复"
2. 异常时记日志 + 弹一次提示（提示本身失败也不影响后续）
3. `finally` 里若仍未回复则补 fallback；并把原本也会被跳过的
   `_dialog_active = False` / `_set_ui_state('processing')` 收进 finally

**为什么用装饰器**：改 body 要整段缩进重排 + 替换所有 `set_*` 调用点，
diff 大且容易改错缩进；装饰器只新增一个函数加三行 `@`，body 一个字符不动。

**验证**（四个路径，用 AST 摘出装饰器独立跑）：

```
A 正常回复        → 回复 [{'mapped': True}]，UI 恢复 processing   ✓
B 抛 KeyError     → 兜底回复 ['cancel']，UI 恢复 processing       ✓
C 什么也没回      → 兜底回复 ['cancel']，UI 恢复 processing       ✓
D _thread 方法缺失 → 不崩，UI 恢复 processing                     ✓
```

---

### 修复：进程管理器不可用时，取消按钮静默失效

**机理**：`ProcessingThread.run` 里 `mp.Manager()` 可能创建失败（内存紧张或权限受限），
此时 `_mp_cancel_event = None`；`_execute_plot_tasks` 的取消检查写成

```python
_ce = cancel_event if cancel_event is not None else threading.Event()
if _ce.is_set(): ...
```

**这个 `threading.Event()` 是在循环内每轮新建的**，新建的永远 unset，
`is_set()` 恒为 False。注释写着「进程管理器创建失败时仍可取消」，实际是死代码。

**后果**：管理器不可用时，用户点取消，正在跑的绘图任务不会提前退出，
只能等全部完成——观感是「取消没反应」。

**修法**：`_generate_charts` 里用 `self.stop_event` 兜底（`cancel()` 会同时 set 它），
`_execute_plot_tasks` 的回退 Event 提到循环外。

---

### 修复：时间列被「测点编号」「节点」抢占

**现象**：列名为 `测点编号` / `节点` 的表格，整表时刻解析失败。

**根因**：`_smart_classify_columns` 的 `time_kw` 里有单字 `'点'`，
而 `time_col` 用 `setdefault`——第一个命中的列留下。
`测点编号` 同时命中 `asset_kw`（编号）和 `time_kw`（点），
若排在真正的 `时间` 列之前就把它抢走了。
（v2.3.2fix(N9) 已把 `'点'`/`'时'` 从累计词表摘掉，时间词表里还留着，这是同一根因的另一半。）

**修法**：从 `time_kw` 删掉 `'点'`。它原本想匹配的「时间点」已被 `'时间'` 覆盖，
真正会命中的只有「测点」「节点」「采样点」——全是非时间列。

**验证**：6 组列名组合，`time_col` 全部落在 `时间`/`时刻` 上，`测点编号` / `节点` / `采样点` 不再抢占。

### 修复：长表分支的资产兜底与扫描阶段不同源

**现象**：文件名带表号（如 `表号123.xlsx`）、数据里没有资产列的表格，
报「资产号 '123' 在月份 'xxx' 无数据」，整表空。

**根因**：这是 v2.3.2 那个事故在**长表分支的遗漏**。

```
扫描阶段 _scan_long_chunk      → _extract_asset_from_name(fp, sheet) → '123'
加载阶段 _parse_long_to_standard → 写死 df_clean['__asset__'] = '未命名'
筛选                          → '未命名' == '123' 恒 False → 空
```

**修法**：给 `_parse_long_to_standard` 加可选参数 `fallback_asset`（默认 `'未命名'`，
保持原有行为），两个调用方传入与扫描阶段同一个函数的结果。

**验证**：五个场景全部通过——
无资产列 + fallback='123' → `'123'`；fallback='未命名' → `'未命名'`；
有资产列 → 用列值；不传参 → `'未命名'`；fallback 传空串 → 回落 `'未命名'`。

---

## v2.3.2 — 2026-11-02（Fusion）

### 修复：文件名带年份时整表无法加载

**现象**：导入 `2026年1月.xlsx` 这类文件，报「无法加载数据：未找到月份 '2026-01' 且资产 '2026' 的数据」。文件本身完全正常——31 行 × 97 列的宽表，首列 `数据日期`，后接 96 个 15 分钟时刻列。

**根因**：两处兜底逻辑不一致。

1. `_extract_asset_from_name()` 的最后一条规则是 `re.search(r'(\d{4,})', basename)`。对 `2026年1月` 这种文件名，它匹配到了**年份 2026**，于是把年份当成了表号。
2. 扫描阶段（`_scan_wide_chunk`）在没有表号列时用它作品牌名，记下 `资产='2026'`；
   加载阶段（`_load_group_data`）却写死 `pd.Series('未命名')`。

两边一比对：`'未命名' == '2026'` 恒为 False，mask 全空，整表报未找到。

**修法**：

- 年份排除：4 位纯数字且落在 1900–2100 区间时，不再当作表号。`2026年1月` → `未命名`，`表号12345_…` → `12345`，`资产20250099` → `20250099` 均正确。
- 兜底同源：加载阶段改用与扫描阶段同一个函数，不再写死常量。

**验证**：以用户提供的 `2026年1月.xlsx` 实测，扫描得 `asset='未命名' month='2026-01' days=31`，加载返回 `load_array shape=(31,96)`，日期 2026-01-01 至 01-31，96 个时刻，数值范围 [0.0, 993.9]。

### 修复：冻结环境下启动即弹错误框

打包后的 exe 启动就报 `AttributeError: 'NoneType' object has no attribute 'isatty'`，位置 `_check_and_install_dependencies`。

冻结环境（cx_Freeze / PyInstaller 的 GUI 模式）下 `sys.stdin` 为 `None`，而代码直接调 `.isatty()`。同类风险还包括 `sys.stdout` / `sys.stderr` 为 `None` 时任何 `print` 都会抛异常。

修法：import 之后立刻把三个标准流补到 `os.devnull`，`isatty()` 探测外再包一层 `try`。

### 修复：充放电空间表标签重复

表里出现两个「充电1」两个「放电1」。`compute_segmented_spaces` 为了让四个列表等长，
把每个段的标签同时追加到充电标签和放电标签，两个列表内容完全相同；表头又
拼成 `['月份'] + charge_labels + discharge_labels`，于是每个段名出现两遍。

正确结构是**一个段一列**：充电1 是第一段充电窗口、放电1 是第一段放电窗口、
充电2 是第二段充电窗口。充电段显示可充量，放电段显示可放量，由段自己的类型决定，
与列在左半边还是右半边无关。

修法：只取一份标签（两个列表内容相同），同名段（典型一天有三个「平段」）加序号。
列数从 14 降到 8。

每列取值 = `c_segs[i] + d_segs[i]`——同一索引下两者只有一个是非零（充段在
`charge_segments` 有值、`discharge_segments` 为零数组，放段反之），相加不会重复计入。

**实测**（浙江夏季六段）：充电1 3599.57 / 充电2 250.12 / 放电1 2966.85，平段均为 0。

### 发现但未改的两处（属于设计口径）

1. 平段占三列，但平段按定义不参与充放，值恒为 0。
2. 最后一列「月最小段总和」用的是 `min(本行全部值)`，而非「各段 min(充,放) 之和」。
   两者差很多：后者才是「这个月实际能循环多少度电」。待确认。

---

## v2.3.2 构建环境说明

本版用 **Python 3.12.13** 打包。本机默认的 3.14.5 打出的 exe 启动即 `0xC0000005` ACCESS_VIOLATION（依赖文件不缺，是 PySide6 6.11.1 在 3.14 冻结环境下的兼容问题）。换 3.12 后正常，体积也小一半（286 MB vs 649 MB）。

---

## v3.2.2 — 2026-10-28（Ultra，合并原 v3.2.2 ~ v3.2.8）

**本版是 Ultra 的累积版。** 原 v3.2.2 到 v3.2.8 七个版本的全部修复都在里面，下面按主题归类。

### 〇、专业分析窗口打开即崩（2026-10-29 追加）

这是补 README 截图时意外挖出来的：想给「专业分析」界面拍一张图，窗口一构造就抛异常。
顺着查下去，发现是 v3.2fix 重构留下的残留，**任何用户点「专业分析」都会崩**。

五处硬伤：

| 位置 | 症状 |
|---|---|
| `_init_ui` | `tokens['BG_CARD']` —— 这个键在 LIGHT/DARK 里从不存在，直接下标就崩 |
| `_init_ui` | `right_layout = right_widget = None` 之后再没创建过，却用了两次 |
| `_init_ui` | `_month_checks` 只在回调里初始化，启动阶段就有人读它 |
| `_build_left_panel` / `_init_ui` | `_step_labels` 被定义两次（dict 和 list 互相覆盖） |
| `_recalc_spaces` | 对已销毁的 QLabel 调 setText，抛 libshiboken 异常 |

后两条是同一类问题：重构时属性被覆盖、控件被重建，读的一方拿到的还是旧对象。
修法是统一键名、把 list 那套改名 `_step_bar_items`、并加 `_safe_step_label()` 包一层。

修完后用注入数据构造窗口，能显示完整界面并跑出真实计算：
`[自动需量] 1604.7kW, ¥64,188`。

**仍未修**：窗口关闭时 `closeEvent` 读已销毁的 `pv_algo_combo` / `rated_power_spin`，
会抛 RuntimeError（被 Qt 吞掉，不崩程序）。同一批重构残留的清理顺序问题。

### 一、打包与启动（原 v3.2.8）

**Release 上的 exe 从 v3.2.0 起就打不开。这版把它修好了。**

双击即退，退出码 `0xC0000005`，无窗口、无日志、无任何输出。两层根因：

**第一层：cx_Freeze 把 ImportError 吞成访问冲突**

```
_setup_font()  →  import matplotlib.pyplot
               →  rcsetup → _fontconfig_pattern
               →  pyparsing → pyparsing/testing.py
               →  import unittest
               →  ModuleNotFoundError
```

打包脚本的 `EXCLUDES` 从 v3.2.x 起就排了 `unittest`（当「测试用的」省体积），而 cx_Freeze 的 `base="gui"` 把这个 ImportError 吞成了 `0xC0000005` —— **错误信息从未输出过**。这是为什么前十个排查方向（zip 损坏、DLL 缺失、OpenGL 设置、RecursionError…）全都摸不到边。定位方式是换 PyInstaller 打 console 版，traceback 直接打出来。

**第二层：windowed 下 `sys.stderr` 是 `None`**

模块级那行 `log.add(sys.stderr, ...)` 在无控制台打包后 `sys.stderr` 为 `None`，loguru 抛 `TypeError: Cannot log to objects of type 'NoneType'`。这也是 console 版能跑、`--windowed` 版不能的原因。

| 位置 | 修法 |
|---|---|
| `_setup_font()` | 包 `try/except`：一个可选的字体注入不该能让整个程序起不来 |
| loguru 挂 sink | `if sys.stderr is not None:` 再挂；标准 logging 分支同样判空 |

**打包链整体换 PyInstaller**，打包脚本收进仓库（`tools/pack_release.py`），末尾有硬性启动检查——包起不来直接判打包失败，不再交出「测试全绿但双击没反应」的包。

### 二、主题与界面（原 v3.2.7）

两个静默错配，都属于「界面看着不对，但没有任何报错」。

**M1 · 缺依赖时主题静默降级**：`main()` 里 `try: from qt_material import ...` / `except Exception: pass`，缺依赖时 ImportError 被吃掉，表现出来只是「界面看着怪」。改为分开捕 `ImportError` 与一般异常，各写一行 warn 并说明会退回内置主题。

**M2 · 主题状态与 QSS 脱节**：`_toggle_theme` 调 `set_global_theme()` 会让 `DesignTokens` 立即返回另一套 tokens，而已生成的 QSS 还是旧主题 —— 典型症状是切到深色后大标题变成白底浅灰字。改为：`_toggle_theme` 只存偏好、不改全局主题（它本来就写着「重启后生效」）；`Config.__init__` 里主题真的变了才 `invalidate_qss_cache()` + `apply_global_stylesheet()`。

**M3 · 主题提示措辞**：补一句「当前界面不会立刻变化」。

**界面实拍**：README 新增 5 张真跑出来的图（Ultra 空态 / 导入后 / 负荷曲线深色 / 浅色 / Fusion 导入后），由脚本造数据注入后抓控件，不 P 图不摆拍。

### 三、报告导出（原 v3.2.6）

| 编号 | 问题 | 修法 |
|---|---|---|
| **L1** | **任一经济指标缺失，整份 HTML 报告生成不出来**。`daily_cycles` 两个键都没有时塞进字符串 `'-'`，`'{:.1f}'.format('-')` 立刻抛 `ValueError`。而「某个指标没算出来」恰恰是最常见的情况 | 函数开头统一预清洗：7 个数值字段缺失或非数值一律置 0，`daily_cycles` 由 `annual_cycles/365` 折算再兜底 |

新增 `tests/verify_report.py` 五组 28 项：HTML 结构、数据注入、XSS 转义与缺失容错、Excel 契约、文件清单报告。XSS 已验证生效（公司名 `<script>alert(1)</script>` → `&lt;script&gt;`）。

两条记录下来的边界：`report_template.html` 从未进过仓库（`.gitignore` 排掉了 `*.html`），jinja2 分支永不生效；`_export_report_xlsx` 依赖主题字典，脱 GUI 难以构造，测试降级为契约级。

### 四、测算链路（原 v3.2.5）

| 编号 | 问题 | 修法 |
|---|---|---|
| **K1** | **零/负负荷也产出 `-inf%` 方案**。`scan_capacity` 不过滤无收益方案，全零负荷时 IRR 退化为 `-inf` 照样入列 | 过滤年省 ≤ 0 或 IRR 非有限的方案；全被滤掉时返回空列表 |

新增 `tests/verify_pipeline.py` 八组 43 项：数学不变量、物理边界、单调性。

证实了一个设计事实：`power_factor` 默认 0.30，储能功率恒为峰值 30%，不随负荷形状优化 —— 所以「容量测算」实际是「按峰值比例套公式」。单点负荷 `[500]` 和 `[1e9]×96` 算出的 IRR 完全相同，系统是线性的。

### 五、端到端与数据接入（原 v3.2.2 ~ v3.2.4）

**端到端测试（原 v3.2.4）** 新增 `tests/verify_e2e.py` 九组 61 项，覆盖六种负荷形态 × 多种表格式，关键是**逐点比对**（宽表里每个数必须等于源文件里那个数，误差 ≤1e-9）。

| 编号 | 问题 |
|---|---|
| **J1** | 转置宽表被误判成宽表（「数值缓慢递增的列当时刻列」的兜底把日期列当时刻列了） |
| **J2** | 「总电量」列拿不到 `load_col`（累计词表缺这个词） |
| **J3** | 转置后日期列变成 index，`existing` 恒为空，整表被跳过 |
| **J4** | `accumulated` 长表形被送进宽表分支，扫出 0 个分组 |
| **J5** | **Excel 引擎选择的三重错**：`'python-calamine'.split('-')[0]` 得到 `'python'` 永远 import 失败（calamine 装了也白装）；`.xlsb` 被归到 openpyxl 分支；包里既无 calamine 也无 pyxlsb |
| **J6** | Fusion 拖入任意文件都被接受（不检查扩展名） |

**数据接入层（原 v3.2.3）** 新增 `tests/verify_ingest.py` 九组 97 项：

| 编号 | 问题 |
|---|---|
| **I1** | 无功/电流列抢占负荷列（含「功率」字就命中强匹配词，先到先得） |
| **I2** | 8 位数字日期（`20261001`）解析为 None |
| **I3** | Fusion 示数转换无日重置/月累计判别 |
| **I4** | Fusion 示数差没做 `shift(-1)`，整条曲线右偏一个采样步长 |
| **I5** | 日重置判据只认「日初读数接近 0」，基准非 0 的日累计表被误判 |
| **I6** | `time_kw` 里的 `点`/`时` 误吃「测点1」这类列 |
| **I7** | 跨天回落被当成换表/清零，每天丢一个点 |
| **I8** | 列名明确是「功率」的表被数值判据改判成示数表 |
| **I9** | 单日示数表被拒绝转换（只导一天是最常见用法） |

**数据接入层修复（原 v3.2.2）**：

| 编号 | 问题 |
|---|---|
| **N6** | 多值列长表被整表误判成转置宽表（「正向有功功率」被累计词踢出负荷列，随后数值列被当日期列） |
| **N9** | Fusion 列分类词表是旧版（无功/电流/电压与有功并列，累计词里混进时间词） |

同时新增 `tests/verify_alg_parity.py`（19 项，算法层与主程序 26 个同名函数逐字比对）与 `tests/verify_invariants.py`（13 项数值不变量）。

### 累积修复清单

| 编号 | 影响 | 一句话 |
|---|---|---|
| N1 | Ultra | 「结算明细」按钮自加入起 100% 失败（参数个数错 + 返回值类型错） |
| N2 | Ultra | LP 放电收益只按卖电价计价，纯自用场景完全不碰电池 |
| N3 | 双端 | 快算充电空间多乘了 η，与精算口径分叉 |
| N4 | 双端 | `segmented_spaces` 单侧追加段，segs 与 labels 不等长 |
| N5 | Fusion | 平段被当放电段统计，放电空间虚高 |
| N6 | 双端 | 多值列长表被误判成转置宽表 |
| N9 | Fusion | 列分类词表旧版 |
| I1~I9 | 双端 | 接入层九条（见上） |
| J1~J6 | 双端 | 端到端六条（见上） |
| K1 | Ultra | 零/负负荷产出 -inf% 方案 |
| L1 | Ultra | 报告导出格式炸弹 |
| M1~M3 | Ultra | 主题静默降级、状态脱节、措辞 |
| — | Ultra | exe 从 v3.2.0 起打不开（cx_Freeze + sys.stderr 双层根因） |

### 验证

16 套脚本 **433 项断言全绿**：`verify_ingest` 97、`verify_e2e` 61、`verify_pipeline` 43、`sweep_algorithms3` 30、`verify_report` 28、`verify_gui_signal` 26、`verify_algorithms_deep` 25、`verify_gui_flow` 24、`verify_alg_parity` 19、`verify_feature_restore` 15、`verify_invariants` 13、`verify_fixes_batch2` 13、`verify_algorithms_math` 12、`verify_fixes_batch1` 12、`verify_gui_smoke2` 10、`verify_feature_sync` 5。

打包产物另有启动闸门：真启动 + 检查进程存活 + 读日志确认无依赖缺失。

### 已知未修

| 编号 | 现象 | 为什么不修 |
|---|---|---|
| N7 | 精算充电空间比快算低约 1.59% | 方向保守，改它会翻全部历史结果。已写成断言，偏差超 3% 报警 |
| N8 | `FinanceEngine.irr` 异常返回 `0.0`，`calc_irr` 返回 `None` | 触发极罕见，改动需连带梳理全部调用方 |
| — | `enforce_terminal_soc` 默认 False | 真实调度里库存有价值，但评估项目收益时等同于「变卖库存」。已写进测试注释，默认值留给使用者决定 |
| — | `report_template.html` 不在仓库 | jinja2 分支永不生效，实际走 f-string 回退。输出正确，但「模板可定制」是空的 |

---

## v2.3.1 — 2026-10-28（Fusion，合并原 v2.3.1 ~ v2.3.4）

**本版是 Fusion 的累积版。** 原 v2.3.1 到 v2.3.4 的全部修复都在里面。

Fusion 与 Ultra 共享大部分接入层代码，所以 v3.2.2 条目里的 I1、I3、I4、I5、I7、I9、J1~J6、N3、N4、N6、N9 同样适用于本版。以下是 Fusion 独有的部分：

| 编号 | 问题 | 修法 |
|---|---|---|
| **I3** | 示数转换是旧版：无日重置/月累计判别，月度累计表被直接差分，跨天跳变污染整条曲线 | 移植 Ultra v2.9c 判别链 |
| **I4** | 示数差没做 `shift(-1)`：差值记在后一个时间点，整条曲线右偏一个采样步长 | 移植 Ultra v2.28 的 diff 前移 + 换表负跳变标记 |
| **J6** | 拖入任意文件都被接受（模块里甚至没有 `_is_supported_file`），.txt / .zip / .exe 也进列表 | 补 `_is_supported_file` + 文件夹递归 + 扩展名过滤（仅 csv/xlsx/xls/xlsm/xlsb） |
| **N5** | 时段分类用 `else` 兜底，把平段（flat）也当放电段统计 | 改为 `elif DISCHARGE`，平段两侧都计零 |
| **N9** | 列分类词表旧版：`load_kw` 把无功/电流/电压与有功并列，`accumulated_kw` 里混进 `点`/`时` | 强/弱分层：有功类强匹配，无功/电流/电压仅作候补；剔除时间词 |

### 验证

与 Ultra 共用 `verify_ingest.py`（97 项，每项双端各断言一次）与 `verify_e2e.py`（61 项，含双端一致组）。

### 版本标识

本版窗口标题与关于对话框统一为 `v2.3.1`。此前 Fusion 内部一直是「Pro 融合版 v3.2」，与 Release tag（v2.3.x）长期错位；重新编号时一并修正。

---

## v3.2.1 — 2026-10-27

两个现役版本同一批修复。这条版本号只修缺陷，不加功能。

### 修复

| 编号 | 影响版本 | 问题 | 修法 |
|---|---|---|---|
| **N1** | Ultra | 「结算明细」按钮**自加入起 100% 失败**：调用 `calc_monthly_settlement` 时只传 1 个位置参数（需 8 个）且传了两个不存在的关键字；返回值是 `SettlementPeriod` 数据类却按 dict 调 `.get()`。被 `try/except` 吞成「结算失败」弹窗，从未出过一次结果 | 重写为复用 `calc_economic_summary` 的统一经济口径，不再维护第四套结算实现 |
| **N2** | Ultra | LP 调度的放电收益只按卖电价计价（`-sell_price[t] * dt`），但放电实质是替代购电、省的是**买电价**。纯自用场景下 LP 完全不碰电池，或把初值 SOC 白送掉 | 改为 `max(买价, 卖价)` |
| **N3** | Ultra + Fusion | 快算 `compute_daily_spaces` 的 Mode A 充电乘了 `CHARGING_EFFICIENCY`，而精算 `compute_segmented_spaces` 与经济模型的注释口径都定义为「电网侧吸收量、不乘 η」 | 快算去掉 `× η`，与精算对齐 |
| **N4** | Ultra + Fusion | `compute_segmented_spaces` 只在单侧追加段数组，充电段时放电列表不长、反之亦然，导致 segs 与 labels 不等长，下游按索引取值错位 | 四个列表（充/放电 × 值/标签）同步补零占位 |
| **N5** | Fusion | 时段分类用 `else` 兜底，把平段（flat）也当放电段统计，放电空间虚高 | 改为 `elif DISCHARGE`，平段两侧都计零 |
| **示例** | 仓库 | `examples/quickstart.py` 三处：① `calc_npv` 参数顺序传反，NPV 显示 +640 万、真值 −5.4 万；② LP 返回的 ch/dis 是功率数组，打印时未乘 dt，报出「放电 > 充电」的反物理数字；③ 用 `greedy_dispatch_annual` 演示峰谷套利，而该函数文档写死「仅适配新能源消纳优先场景」 | 三处全修，README 示例表按实跑结果重算 |

### 数值影响（新旧基准对照）

固定场景：平坦 500 kW、变压器 800 kVA、谷段 11 h、96 点。

| 项 | v3.2.0 | v3.2.1 | 变化 |
|---|---:|---:|---|
| 快算 Mode A 充电空间 | 3,069.00 kWh/日 | 3,300.00 kWh/日 | **+7.53%** |
| 快算 Mode A 放电空间 | 3,255.00 kWh/日 | 3,255.00 kWh/日 | 不变 |
| segmented 充电段 / 放电段 | 5 / 4 | 6 / 6 | 结构对齐 |
| LP 收益（sell=0，纯自用） | −0.00 元/日 | 1,069.93 元/日 | 从失效到正确 |
| LP 收益（sell=0.35×买价） | 187.07 元/日 | 1,069.93 元/日 | **+472%** |
| quickstart 示例 NPV | +6,405,314 元 | −53,795 元 | 符号纠正 |

**对既有方案的影响**：充电空间 +7.53% 会让依赖快算的容量建议偏大一点；LP 侧收益上调意味着此前用 LP 做的容量基准偏保守。已经交付的方案不必回溯，但新方案请用 v3.2.1 及之后版本重跑。

### 兼容性

配置格式（`CONFIG_VERSION=20`）未变，无破坏性变更。旧项目文件可直接打开。

### 验证

- 7 套脚本共 **97 项断言全绿**（12 手算对拍 + 30 项广度巡查 + 55 项靶向回归）
- 两个主程序 `py_compile` 通过

---

## v3.2.0 — 2026-10（上一轮）

缺陷修复 31 条 + 特性回填，详见 [`docs/缺陷修复报告.md`](docs/缺陷修复报告.md)。

## v2.3.0 / v3.2.0 之前

见 [`docs/版本演进.md`](docs/版本演进.md)。
