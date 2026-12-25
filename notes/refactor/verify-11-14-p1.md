# 11–14 批 28 条 P1 主条 · 逐条读码核实（2026-12-25）

> 方法：4 个只读 explorer 子代理并行，各自按 `p1_main_11_14.md` 的 01–28 条目到仓库源码读上下文判
> 属实 / 部分属实 / 不属实 / 待补证；主代理对关键证据做抽查（grep/read 复核）。
> 与 gpt-selfcheck-03 的关系：GPT 把 36 条全撤回为「待补证」，本表是那 28 条 P1 的补证结果。

## 统计

| verdict | 条数 | 编号 |
|---|---:|---|
| 属实 | 15 | 02 03 06 07 08 10 12 15 16 20 21 24 26 27 28 |
| 部分属实 | 12 | 01 04 05 09 13 14 17 18 19 22 23 25 |
| 不属实 | 1 | 11 |
| 待补证 | 0 | — |

## 逐条

| # | 模块 | verdict | 证据（file:line） | 一句话 |
|---|---|---|---|---|
| 01 | pro_max/preview_model.py | 部分属实 | preview_model.py:615-626, 1353-1393, 831-834, 846-863 | 全局容量不往返属实（result()/persisted 都无 global_billing）；「重初始化全进 custom」只在调用方回灌时成立 |
| 02 | pro_max/ui_logic.py | 属实 | ui_logic.py:40-78, 288-290, 303-335; preview_model.py:1439-1440 | defaults() 无 last_billing_*；validated_settings 白名单丢弃；default_preview_settings 容量恒空 |
| 03 | pro_max/dialog_models.py | 属实 | dialog_models.py:259, 381-383, 307-310, 471-472, 507-508 | 初建 int 年键、change_year 写 str 键，collect_configs 用 int 查 → 切年后返回空 |
| 04 | pro_max/dialog_sessions.py | 部分属实 | dialog_sessions.py:158-161, 264-269, 306-314, 331-339, 364-373 | 三态机制属实，但现网构造 billing_dict 恒空（runner 229-237 的 payload 不带）→ 当前链路不触发 |
| 05 | pro_max/preview_jobs.py | 部分属实 | preview_jobs.py:60, 81, 83-94, 126-128, 27-39 | 共享引用+浅拷贝属实；未找到现有消费者原地改数组 → 结构性风险，当前无可证触发 |
| 06 | pro/bridge/app.py | 属实 | app.py:302-307, 329-335, 516-520; runner.py:44,63-66 | 每次 _start 新建 Runner(parent=self)，旧 Runner 被覆盖仍挂 children，summaries/provider 逐批累积，无 deleteLater |
| 07 | pro/bridge/preview_app.py | 属实 | preview_app.py:18, 25; app.py:101-105,131-135; strategy.py:85-86,110-111; mapping.py:141-144,48-52 | super().__init__(parent) 未注入 cfg → StrategyBridge 写 strategies.json、MappingBridge 写 QSettings，与 preview 读的 services.cfg 两套数据 |
| 08 | pro/bridge/preview_services.py | 属实 | preview_services.py:34, 36-37 | `_loomgrid_preview_legacy_api` 固定模块名缓存、不比对 __file__；但全仓无调用方（运行时走 NativePreviewServices）→ 无实际影响 |
| 09 | pro/bridge/preview_services_native.py | 部分属实 | preview_services_native.py:43-53 | 四个非法样例的解析结果成立；但月串来自 core/ingest._extract_ym（恒 YYYY-MM 或「未知月份」）→ 主链不可达 |
| 10 | pro/bridge/mapping.py | 属实 | mapping.py:352-360, 380-388, 491 | _save_cache 不存 _mode，命中缓存不恢复；recognize() 在 _mode!="initial" 时丢 suggested |
| 11 | pro/bridge/file_input.py | **不属实** | file_input.py:49, 90（全仓 scanningChanged 无 connect）；app.py:254-261 | 先解除 scanning 再合并的顺序属实，但没有任何监听者会在此时启动处理 → 不会丢文件 |
| 12 | pro/bridge/main_window.py | 属实 | main_window.py:336-364; app.py:278-284; preview_app.py:25 | 导入配置后不刷新 _quick_mode、不发 quickModeChanged；_start 每批重读 cfg → 显示与实际相反 |
| 13 | pro/bridge/preview.py | 部分属实 | preview.py:1176（settings_model=s.settings）; 556-561, 1657-1662; model/professional.py:510,528,445 | 传 s.settings 不传 _facade 属实；但专业侧只读不写 settings，预览→专业靠 1.5s 签名轮询 → 无「专业改设置预览不刷」路径 |
| 14 | pro/bridge/professional.py | 部分属实 | professional.py:255-259 vs 147-151, 158-160 | drawPreview 抢先 recalculate 不同步 _signature 属实；但 recalculate 不改 settings，billing_signature 只取 settings → 最多多跑一次幂等重算 |
| 15 | pro/bridge/professional_flow.py | 属实 | professional_flow.py:109, 137-139（_keep 只 append） | 每次 _create 都新建 QQmlComponent 并 append _keep；_live 只在 window.destroyed 里 pop component，组件本身不移除 → 反复开窗累积 |
| 16 | pro/bridge/professional_jobs.py | 属实 | professional_jobs.py:132-139, 152-162, 184-196, 122-123 | _busy=True 在 list(worker_args)/pool.start 之前，无 try 回滚 → 失败后永久 busy；但 ProfessionalPlotJobs 全仓无实例化 → UI 不可达 |
| 17 | pro/bridge/strategy.py | 部分属实 | strategy.py:309-310, 312-316; model/strategy.py:281, 553-581; StrategyManager.qml:942-967 | 保存成功后不清 _editor/_editing_province 属实；但 UI 保存后即 close()→discardGroup()，再次保存只会报误导性错误（add/update 失败） |
| 18 | pro_max/bridge/auxiliary.py | 部分属实 | auxiliary.py:457-460; dialog_models.py:607, 614 | 桥层 int(index) 无 try 属实；负索引/越界被模型层守卫挡掉，重复索引幂等；正常 QML 只给整数 |
| 19 | pro_max/bridge/analysis_bridge.py | 部分属实 | analysis_bridge.py:124-186, 188-194（无 QThread）；全仓无实例化 | _execute 同步调 diagnose/sweep_capacity 属实；但 AnalysisBridge 未接线（未注册 QML）→ GUI 无触发路径 |
| 20 | pro_max/bridge/run_dialogs.py | 属实 | run_dialogs.py:561, 628-637, 658-688, 805-807; dialog_sessions.py:988-1002 | 读取失败/空列分支不清旧 cols/sample；ready 仍看 cols 非空，confirm 仍可通过 → 旧列名+新 header/delimiter 一起提交 |
| 21 | pro/pipeline/generation_report.py | 属实 | generation_report.py:57-62, 139-142; services/export.py:100-104 | 同名只索引首项；默认模板不含 sheet → 同名后缀 _1 的第二组报告显示第一组来源；生产路径 services/export.generate_report:162-172 同类 |
| 22 | pro/pipeline/headless.py | 部分属实 | headless.py:65-67, 85-88 vs runner.py:373 int_key_map | 无整数键归一属实；但 in-repo 无 JSON settings 传入 run_headless 的调用（parity 不传 settings） |
| 23 | pro/pipeline/quick_mode.py | 部分属实 | quick_mode.py:171-257, 12-103; preview_settings.py:17-31; runner.py:365 | 无 fit_types 属实；但 pro 的预览选项/契约没有 fit_types 字段，无「已选拟合类型」可丢；该函数生产无调用者 |
| 24 | pro/pipeline/stages.py | 属实 | stages.py:47（无 sep）vs 72; core/ingest.py:878, 933 | _sample_df 读 CSV 不传 delimiter → cols 与 sample 列名不一致，_smart_classify_columns 直接 sample[cols] 可能 KeyError；触发需 delimiter≠','（GUI 不设 delimiter，只有 headless RunSpec） |
| 25 | pro_max/pipeline/headless.py | 部分属实 | pro_max/pipeline/headless.py:65-67, 85-88; pro_max/pipeline/runner.py:296-298; bridge/app.py:1515-1523 | 同 22：不归一属实，但 GUI 答复已 int(k)、无 in-repo JSON 载入路径 |
| 26 | pro_max/pipeline/stages.py | 属实 | stages.py:32-34（模块顶层 install）; ultra_provider.py:28-29; services/provider.py:30,352 | import stages 即改 services.provider 全局名 → 同进程的 Pro/Fusion 长表解析被改口径（正常入口独立进程不触发） |
| 27 | pro_max/pipeline/ultra_provider.py | 属实 | ultra_provider.py:9-10, 28-29 | 全局 monkey patch 无实例隔离/恢复接口，隔离只靠「单版本一个进程」约定 |
| 28 | pro_max/pipeline/ultra_scan.py | 属实 | ultra_scan.py:66, 86; stages.py:196-200 | 工作表级 dropped 被复制进每个分组摘要 → scan_all 每组重复打印同一数字 N 次（仅日志重复，不影响数据） |

## 结论与归类

- **真 bug（行为成立 + 有可达触发）**：02、03、06、07、10、12、15、20、21、24（+ 26/27 同源 monkey patch，28 仅日志重复）。
- **成立但当前无调用方 / 无触发（先记不改）**：08（无调用方）、16（无实例化）、19（未接线）、22/25（无 JSON 输入）、23（函数无调用者、无 fit_types 字段）、09（主链不可达）、13/14（无写入路径）、17/18（正常 UI 路径被守卫挡住）、04（现网 billing_dict 空）。
- **结构性问题、当前无消费者受害**：05（共享数组引用，无原地修改）；01（全局容量不往返，但重灌路径只在 API 层）。
- **不属实**：11（scanningChanged 无 connect）。
- 判定「属实」里最值得先修的：**03（切年丢配置）、20（刷新失败仍可确认旧列名）、24（CSV 分隔符不一致）、12（导入配置后快速模式显示相反）**，次之 06（Runner 生命周期累积）、10（_mode 串表）、21（同名索引）。

## 与 8 个原 P0 的关系

原 P0 8 条已在 `verify-11-14-p0-review.md` 收尾（4 修 / 2 待口径 / 2 待补证 → 2026-12-25 又补了 4 条「待补证」的读码结论）。

## 2026-12-26 · 「部分属实」8 条再核（B 项收尾）

逐条重读源码再核；能修的修，不修的写明「维持结论不改 + 原因」。

| # | 再核结论 | 处置 |
|---|---|---|
| 08 | `_loomgrid_preview_legacy_api` 是固定模块名缓存，不比对 `__file__` —— 存在；全仓 grep 只有 `pro/bridge/preview_services.py:34` 一处定义/使用，运行时走 `NativePreviewServices`，无调用方。 | **维持结论不改**：无调用方，无实际影响；动它只会增加变更面。 |
| 09 | `preview_services_native.py` 四个非法样例解析成立；但月串来自 `core/ingest._extract_ym`（恒 `YYYY-MM` 或「未知月份」）→ 主链不可达。 | **维持结论不改**：主链不可达。 |
| 13 | `preview.py:1176` 传 `s.settings` 不传 `_facade` 属实；但专业侧只读 settings、预览→专业靠 1.5s 签名轮询，不存在「专业改设置预览不刷」路径。 | **维持结论不改**：无写入路径（已再核）。 |
| 14 | `professional.py` drawPreview 抢先 recalculate 不同步 `_signature` 属实；但 recalculate 不改 settings、`billing_signature` 只取 settings → 最多多跑一次幂等重算。 | **维持结论不改**：只多跑一次幂等重算，不改正确性。 |
| 16 | `_busy=True` 在 `list(worker_args)` / `pool.start` 之前，无 try 回滚 → 抛错后永久 busy。 | **已修**：`pro/bridge/professional_jobs.py::start` 把 `PlotRunnable(...)`+`pool.start` 包 try/except，异常时回滚 `_busy/_job/_cancel_event`、清信号并 `busyChanged.emit()`，随后 re-raise。（`ProfessionalPlotJobs` 仍无实例化 → UI 不可达，属提前修正确性） |
| 17 | `saveGroup` 成功后不清 `_editor` / `_editing_province` 属实（同一 editor 再 save 会走 update_group(original_name) → 「更新失败/月份重叠」）。 | **已修**：`pro/bridge/strategy.py::saveGroup` 成功后调用 `self.discardGroup()`（清 `_editor` / `_editing_province` 并 emit `draftChanged`）。 |
| 22 | `pro/pipeline/headless.py` 无整数键归一；但 in-repo 无 JSON settings 传入 `run_headless` 的调用（parity 不传 settings）。 | **维持结论不改**：无 in-repo JSON settings 调用。 |
| 23 | `quick_mode.build_quick_settings` 无 fit_types 属实；但 pro 预览选项/契约没有 fit_types 字段（无「已选拟合类型」可丢）。注：该函数现被 `pro/pipeline/runner.py:313` 快速模式分支调用（与前一次「生产无调用者」的记录不同，已更正）。 | **维持结论不改**：无 fit_types 字段可丢。 |

验证：`python -m pytest tests -q` → 1269 passed（改动 #16/#17 后复跑）。
