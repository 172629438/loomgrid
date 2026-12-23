# Fusion v2.3.40 · 逐行理解账本

源文件：`apps\负荷曲线批量生成工具 Pro 融合版 (v2.3).py` · 行数 9533

> 格式：`| start-end | symbol | 理解 |`。check_coverage.py 校验区间并集 == 1..N（100%）。

| range | symbol | 理解 |
|---|---|---|
| 1-66 | module-level | 模块 docstring（Fusion v2.3.40 定位）+ 标准库导入 + `sys.stdin/stdout/stderr is None → devnull` 补丁（冻结环境防 AttributeError）+ `_PKG_ROOT` 定位（__file__ 在 apps/ 时向上找含 core/ 的仓库根并插 sys.path，v2.3.9fix P0） |
| 67-80 | def _app_dir | `_app_dir()`：程序目录（frozen→sys.executable 目录；源码→_PKG_ROOT）。钉死 cwd，管理员启动（cwd=System32）时配置/日志不漂走 |
| 81-90 | module-level | `_APP_DIR = _app_dir()`，随后 os.chdir(_APP_DIR)（OSError 忽略）——之后所有相对路径落在程序目录 |
| 91-108 | def _asset_path | `_asset_path(*parts)`：按 _MEIPASS → _PKG_ROOT → 上一层 找 assets（打包 onedir 资源在 _internal/assets）；找不到返回 None 不报错 |
| 109-110 | module-level | 空行（缩进归属的收尾） |
| 111-117 | def _app_icon | `_app_icon()`：找 assets/app.ico 或 app.png → QIcon（窗口/任务栏图标） |
| 118-216 | module-level | core/models、core.timegrid、core.spaces、core.periods、plotting.*、core.ingest、services.config、services.provider、ui.window_state 的导入（阶段1 抽离层）+ PySide6 QtCore/QtWidgets/QtGui + QtWinExtras 可选 + matplotlib( Agg ) |
| 217-282 | def _check_and_install_dependencies | `_check_and_install_dependencies()`：探测 scipy/chardet/chinese_calendar/psutil；非 tty 只打印；tty 下询问并 pip install（--user 失败再全局） |
| 283-293 | module-level | `FUSION_VERSION="2.3.40"` / `FUSION_APP_NAME` / `SUPPORTED_EXTS` + frozenset 查表（v2.3.4fix J6 起版本号单一来源） |
| 294-297 | def _is_supported_file | `_is_supported_file(path)`：按扩展名判断是否可导入（J6：原 Fusion 不过滤拖入类型） |
| 298-299 | module-level | 空行 |
| 300-321 | def _parse_month_num | `_parse_month_num(month_str)`：'YYYY-MM' → 1..12 或 None；两个消费方统一，不猜月份（兜成 1 月会静默套冬季电价） |
| 322-607 | module-level | 阈值常量：PREVIEW_CACHE_MAXSIZE=100、HUGE_FILE_SIZE=200MB、MEMORY_LOW_THRESHOLD=1GB；BESS_DOD_DEFAULT=.95、BESS_SOC_MIN/MAX=.05/.95、BESS_SYS_EFF_DEFAULT=.93、BESS_CYCLE_LIFE_DEFAULT=6000；**HELP_TEXTS**（17 个参数的无障碍说明，brief/detail） |
| 608-647 | class HelpIcon | `HelpIcon`：15×15 圆问号 QLabel；tooltip=brief，点击 QMessageBox 显示 detail；无 help_key 时隐藏 |
| 648-649 | module-level | 空行 |
| 650-654 | def make_help_icon | `make_help_icon()` 工厂：help_key → HelpIcon |
| 655-775 | module-level | MAX_PRELOAD_THREADS；**日志**：logs/app.log RotatingFileHandler(5MB×5) + captureWarnings + 给 core/plotting 子 logger 挂同一 handler；font_manager 导入；PlotOptions 已迁注释 + 大量留白 |
| 776-787 | class ProcessingSignals | `ProcessingSignals(QObject)`：信号集合 log/progress/progress_max/status/error/finished/generation_finished/mapping_request/preview_request/export_confirm_request/eta —— 处理线程与 UI 的唯一通道 |
| 788-789 | module-level | 空行 |
| 790-860 | def _dialog_handshake | `_dialog_handshake` 装饰器：包装三个 handler（映射/预览/导出确认），记账→异常兜底→用 fallback 回复 → finally 清 _dialog_active 并恢复 UI 状态；根治 dialog_event.wait() 永久阻塞 |
| 861-863 | module-level | 空行 + 分节注释 |
| 864-888 | class ColumnRefreshTask | `ColumnRefreshTask(QObject, QRunnable)`：后台 get_columns_fast → columns_ready / error_occurred 信号（刷新列名不等 UI 线程） |
| 889-889 | module-level | 空行 |
| 890-917 | class ThreadSafeCache | `ThreadSafeCache`：带 Lock 的 dict（get/set/__getitem__/__contains__/items）——扫描阶段的线程共享缓存 |
| 918-941 | module-level | 第一部分结束注释 + 第二部分头注（绘图核心/空间计算/策略编辑 UI/映射对话框，共享命名空间） |
| 942-995 | class PeriodEditDialog | `PeriodEditDialog`：单段时段编辑（起/止时间支持 08:30 / 8.5 / 8 30 / 830；类型 充电/放电）；0–24 校验 |
| 996-997 | module-level | 空行 / 分节注释 |
| 998-1408 | class GroupPeriodEditDialog | `GroupPeriodEditDialog`：策略组编辑器——月份勾选（全选/反选/季度快选）、时段 QTreeWidget（增删改/拖拽/批量改类型/两套模板）、30 步撤销重做（dict 级复制）、_valid_periods 冲突校验、_save 产出 {name,months,periods} |
| 1409-1410 | module-level | 空行 / 分节注释 |
| 1411-1532 | class ProvinceStrategyEditDialog | `ProvinceStrategyEditDialog`：省份策略组列表 + 12 月覆盖图（绿=有/红=无）；增/改/删策略组走 config_manager（月份冲突会警告） |
| 1533-1534 | module-level | 空行 / 分节注释 |
| 1535-1676 | class ChargeDischargeManagerDialog | `ChargeDischargeManagerDialog`：省份树（province→group）管理；新建/重命名/编辑/删除省份；返回选中的省份名 |
| 1677-1679 | module-level | 空行 / 分节注释 |
| 1680-2492 | class MappingDialog | `MappingDialog`（813 行）：读列名 → _init_ui（标题行/编码/分隔符/三格式 radio+示例/列映射 combo·多选 list/保存配置/多表·多文件复用）→ _run_auto_recommendation（智能分类→历史配置）→ 智能识别/上次配置/撤销识别/跳过/取消/确认 → _ok 组装 result（date/time/asset/load_col/format_type/header_row/delimiter/convert_accumulated）并落 last_map / add_map；列名刷新用 ColumnRefreshTask |
| 2493-2498 | module-level | 第三部分头注（预览辅助控制器 + 预览对话框） |
| 2499-2697 | class _GroupTreeController | `_GroupTreeController`：分组树 controller —— load 重建（asset→month 两层）、selected_indices / no_data_indices、set_all_check（2s 快照可撤）、filter_tree、按表号多选、update_status、set_current_index、set_sort_key |
| 2698-2699 | module-level | 空行 / 分节注释 |
| 2700-2790 | class _PerGroupSettings | `_PerGroupSettings`：分组级倍率 / 容量线覆盖（dict 以 idx 为键）+ 全局值；effective_multiplier/billing；set/clear + undo_last_*（带历史） |
| 2791-2792 | module-level | 空行 / 分节注释 |
| 2793-2869 | class PreviewRenderTask | `PreviewRenderTask(QRunnable)`：get_group_data × multiplier → _draw_curves_core → PNG→QPixmap → preview_ready；多处 _cancel_event 检查 |
| 2870-2870 | module-level | 空行 / 分节注释 |
| 2871-3017 | class _PreviewRenderScheduler | `_PreviewRenderScheduler`：渲染调度 —— QThreadPool(2)、参数指纹缓存（LRU max 100）、schedule_render（指纹命中直接 emit）、clear_all_caches / clear_cache_for_index / cancel_all / allow_retry、cacheProgress |
| 3018-3021 | module-level | 空行 / 分节注释 |
| 3022-3070 | def _sanitize_template_settings | `_sanitize_template_settings`：模板字段类型体检（num/bool/text/highlight_mode/legend/颜色）→ 非法即回落默认值 |
| 3071-3072 | module-level | 空行 / 分节注释 |
| 3073-4674 | class PreviewDialog | `PreviewDialog`（1602 行）：左侧树（搜索/排序/多选）+ 参数面板（倍率、容量线、显示/高亮/颜色/线宽/图例/暗色、省份、输出目录、标题/文件名模板、模板导入导出）+ 右侧 QGraphicsView 预览 + 日期状态面板 + 预加载定时器(800ms)；信号接 scheduler；_accept 汇总 25+ 字段 result；Ctrl+1..4 高亮、←/→ 翻组、Ctrl+滚轮缩放；showEvent 可重用 |
| 4675-4678 | module-level | 第四部分头注（专业模式窗口/处理线程/导出确认） |
| 4679-4758 | class PVFeedbackDialog | `PVFeedbackDialog`：光伏返送详情——按月逐日负负荷统计（中点法 dt 求返送电量、最大返送功率） |
| 4759-4760 | module-level | 空行 / 分节注释 |
| 4761-4868 | class ProfessionalModeDialog | `ProfessionalModeDialog`：选 A/B/C 模式；_on_enter 做前置校验（A 需省份策略+容量线，C 需省份策略） |
| 4869-4869 | module-level | 空行 / 分节注释 |
| 4870-5106 | class SimulationConfigDialog | `SimulationConfigDialog`：负荷模拟配置（年份/月份、策略 循环复制\|平均曲线、源月份）；自动推荐用季节映射 + 月份环形距离；恢复原始数据入口 |
| 5107-5107 | module-level | 空行 / 分节注释 |
| 5108-6683 | class ProfessionalWindow | `ProfessionalWindow`（1576 行）：加载各月数据→_unify_time_resolution→_recalc_spaces（compute_segmented_spaces）→ UI（左参数；右 tabs 月汇总/每日详情/空间预览 + 容量规划组）；三模式分支；容量反推（calc_capacity_for_days）、满足天数（est_combo data 判两种策略）、综合系数 DOD×系统效率、_draw_space_preview 与表格同权重、负荷模拟、pw_* 持久化 |
| 6684-6688 | module-level | 空行 + `_ManagedProcessPool` 节注 |
| 6689-6704 | class _ManagedProcessPool | `_ManagedProcessPool`：ProcessPoolExecutor 的 context manager —— cancel_event 已 set 时 shutdown(wait=False, cancel_futures=True) 否则 wait=True |
| 6705-6706 | module-level | 空行 / 分节注释 |
| 6707-6773 | def _execute_plot_tasks | `_execute_plot_tasks`：提交 _plot_single_worker 到进程池 → as_completed 收结果 → 进度队列 / ETA 文本 / 取消 cancel；返回 (all_paths, failed_tasks) |
| 6774-6776 | module-level | 空行 / 分节注释 |
| 6777-7280 | class ExportConfirmDialog | `ExportConfirmDialog`：生成前确认清单（选择/表号/月份/倍率/容量线/文件名预览/高亮/状态 8 列）——可改倍率容量、批量、过滤自定义、改输出目录、全选反选；_on_accept 返回 indices/multipliers/billings/highlight_flags |
| 7281-7283 | module-level | 空行 / 分节注释 |
| 7284-7775 | class ProcessingThread | `ProcessingThread`：4 阶段状态机 —— _parse_and_map（映射请求+60s 超时）→ _scan_and_prepare（ThreadPoolExecutor，GroupSummary.from_dict）→ _preload_data → _preview_interaction → _export_confirm_interaction（return_preview 循环）→ _generate_charts；信号+Event 握手；cancel() 同时 set stop/dialog/mp 事件 |
| 7776-7780 | module-level | 第五部分头注（样式表、拖拽列表、主窗口、主入口） |
| 7781-7795 | def _is_elevated | `_is_elevated()`：win32 + ctypes shell32.IsUserAnAdmin |
| 7796-7797 | module-level | 空行 / 分节注释 |
| 7798-7819 | def _relaunch_as_normal | `_relaunch_as_normal()`：frozen 下用 explorer.exe 以普通权限重启（UIPI 对策，降权） |
| 7820-7821 | module-level | 空行 / 分节注释 |
| 7822-7824 | def _uipi_blocks_drop | `_uipi_blocks_drop()`：win32 且 elevated 即拖放会被 UIPI 拦 |
| 7825-7826 | module-level | 空行 / 分节注释 |
| 7827-7858 | def build_light_palette | `build_light_palette()`：显式浅色 QPalette 全 role（不看系统脸色） |
| 7859-7860 | module-level | 空行 / 分节注释 |
| 7861-7888 | def build_dark_palette | `build_dark_palette()`：显式深色 QPalette（含 disabled 态 / Mid / Dark / Light） |
| 7889-7890 | module-level | 空行 / 分节注释 |
| 7891-7999 | def apply_global_stylesheet | `apply_global_stylesheet()`：全局 QSS（按钮/输入/GroupBox/列表/滚动条/菜单/拖入高亮） |
| 8000-8001 | module-level | 空行 / 分节注释 |
| 8002-8179 | class FileListWidget | `FileListWidget`：拖放文件列表——_has_supported 预探、dropEvent（_walk_dir 限深 6 限 5000 文件）、右键菜单（打开所在/移除/清空确认）、空态 label 鼠标穿透（v2.3.16fix） |
| 8180-8181 | module-level | 空行 / 分节注释 |
| 8182-8216 | class DropOverlay | `DropOverlay`：全窗口拖放高亮浮层——WA_TransparentForMouseEvents，纯视觉不抢事件 |
| 8217-8219 | module-level | 空行 / 分节注释 |
| 8220-9443 | class MainWindow | `MainWindow`（1224 行）：__init__ 状态/主题/任务栏/清理/菜单/工具栏/中央控件/状态栏；_set_ui_state(idle\|processing\|dialog_open)；_start_processing 建 ProcessingThread 并接信号；三个 _handle_* 带 _dialog_handshake；_on_generation_finished→报告；_return_to_preview / _start_chart_generation；配置导入导出（迁移回滚）；about；sys.excepthook；拖放；closeEvent |
| 9444-9446 | module-level | 空行 / 分节注释 |
| 9447-9529 | def main | `main()`：freeze_support → 依赖检查 → 清旧日志 → _setup_font → QApplication( Fusion 风格 ) → 图标 → 全局样式表 → 早期 palette/colorScheme → 欢迎 QMessageBox → 时间戳日志 → MainWindow().show() → app.exec() |
| 9530-9533 | module-level | `if __name__ == '__main__': sys.exit(main())` + 全程序结束注释 |


---

## 深度理解摘要（读完全部 9,533 行后的结构化结论）

### 一、骨架（41 个顶层节点 = 24 类 + 17 函数；343 个方法）

```
第一~五部分（顺序即数据流）
  ① 基础/配置/导入（1-941）        _app_dir、_asset_path、HELP_TEXTS、HelpIcon、ProcessingSignals、
                                   _dialog_handshake、ThreadSafeCache、ColumnRefreshTask
  ② 策略编辑 + 映射（942-2492）      PeriodEditDialog、GroupPeriodEditDialog、ProvinceStrategyEditDialog、
                                   ChargeDischargeManagerDialog、MappingDialog（813 行）
  ③ 预览（2493-4674）               _GroupTreeController、_PerGroupSettings、PreviewRenderTask、
                                   _PreviewRenderScheduler、_sanitize_template_settings、PreviewDialog（1602 行）
  ④ 专业分析 + 线程（4675-7775）     PVFeedbackDialog、ProfessionalModeDialog、SimulationConfigDialog、
                                   ProfessionalWindow（1576 行）、_ManagedProcessPool、_execute_plot_tasks、
                                   ExportConfirmDialog、ProcessingThread
  ⑤ 主窗口 + 主入口（7776-9533）     palettes、stylesheet、FileListWidget、DropOverlay、MainWindow（1224 行）、main
```

依赖只有一条主线：`core.* / services.* / plotting.*` 已经抽出去（从外部 import，见 118-216），
本文件是 Fusion 的 **UI + 编排层**。所以它的复杂度不算法，而在状态机、线程握手与 40 个版本的补丁。

### 二、端到端主链（一次「开始生成图表」）

```
MainWindow._start_processing
  → ProcessingThread.run (四阶段状态机)
      1 _parse_and_map     每个文件：MappingDialog → result → _normalize_mapping；60s 超时→整任务中止
      2 _scan_and_prepare  ThreadPoolExecutor → _scan_file_worker(task) → GroupSummary.from_dict
      3 _preload_data      DataProvider + 共享 ThreadSafeCache（raw df 注入）
      4 _preview_interaction → PreviewDialog（可改参数）→ _export_confirm_interaction
                             （ExportConfirmDialog 可 return_preview 循环）
      → _generate_charts   _execute_plot_tasks → ProcessPoolExecutor → _plot_single_worker
      → signals.generation_finished → MainWindow._on_generation_finished → 生成报告.html
```

**线程 ↔ UI 的握手**：`ProcessingSignals` 发 `*_request` → 主线程 handler 弹框 →
`thread.set_*_result(x)` → `dialog_event.set()` → 处理线程被唤醒。
三个 handler 都用 `_dialog_handshake` 包住：异常时用 fallback 回复，**绝不让线程永久等**。

**UI 状态机**：`idle → processing → dialog_open → …`（`_set_ui_state`）三个态控制按钮可用性；
`_processing` 标志防重入。

### 三、几条必须记住的业务口径（本文件的「值」）

- **充放电空间（core.spaces，v2.3.40 几何口径）**：充电 `Σ max(cap−load,0)·dt`；放电 `Σ max(load,0)·dt`（不封顶、不乘 η）。
- **综合系数** `k = DOD × 系统效率`（95%×93%=88.35%）——`_combined_factor()`；容量反推用 `÷k`，满足判定用 `×k`，同参同源。
- **两种评估策略**：`min_feasible` 保守（所有段都够）/ `full_load` 宽松（任一次循环够）；判定靠 `est_combo.currentData()`，**不看显示文本**。
- **规划模式** `two_two` / `one_one`（`mode_combo.currentData()`）；one_one 时取 `charge_option_combo`/`discharge_option_combo` 选段，「合并」是把所有同向段相加（v2.3.25 起不再只合前两段）。
- **占位零**：`compute_segmented_spaces` 的 4 个平行列表里，非本方向一侧是零数组 → 进计算前必须 `_drop_zero_segments` 剔除，否则 `min` 恒 0。
- **无容量线**：Mode A 必须要有 `billing.value`，否则充电空间全 0（`_recalc_spaces` 会 log warning）。
- **容量反推**：`target_days_eff = 365基准天数 × available_days/365`；`calc_capacity_for_days(target, daily_mins)` 取分位；得「可搬能量」→ ÷k 得安装容量。
- **时间分辨率统一**：`_unify_time_resolution` 用 `np.interp` 插到最密的一侧，边界用最近有效值（不用 NaN，否则 nansum 当 0）。
- **负月份/解析失败**：`_parse_month_num` 返回 None → 跳过该月并 log.error，不猜 1 月。

### 四、结构性的「不变式」/ 陷阱（改代码前先对一遍）

1. `charge_segments_dict / discharge_segments_dict / charge_labels / discharge_labels` 四个列表必须**等长**（按段一一对应）。
2. 所有「按显示文本分支」的代码已被 v2.3.16 换成 `currentData()` / `currentIndex()`；新增逻辑别再用 currentText 判断。
3. `PreviewDialog` 的 `_sanitize_template_settings` 必须在加载模板前跑；模板里的容量线要同时写进 `settings_model`（否则「存模板→改容量→载模板」不生效）。
4. `_PreviewRenderScheduler` 的指纹包含：倍率、容量线、显示选项、颜色、线宽、图例、暗色、periods tuple —— 改任何影响出图的参数都要把该字段加进 `_compute_fingerprint`。
5. 预览与导出用**同一套** `_draw_curves_core` + `segment_weights`（图上面积 = 表里的数）。
6. 任何弹窗都走 `_dialog_handshake`，失败要用 fallback 回复。
7. 窗口 geometry / splitter state 都经 `ui.window_state`（config_manager 为钥匙），关闭时写回。
8. 主题：`ui_dark_theme`（界面）与 `dark_theme`（图表背景）**是两个键**，不能混。
9. 拖放：MainWindow `setAcceptDrops(True)` + `_disable_child_drops()`（子控件不接拖放）；`DropOverlay` 鼠标穿透。
10. 管理员权限（UIPI）会拦拖放：`_is_elevated` / `_relaunch_as_normal` 提示降权重启。

### 五、值得在 Pro 重构时保留的东西

- `_dialog_handshake` 这种「兜底回复」的手艺（可改写成 context manager）。
- `_PerGroupSettings` / `_GroupTreeController` / `_PreviewRenderScheduler` 三个 controller 的拆分（模型-控制器已分）。
- `_PreviewRenderScheduler` 的指纹缓存（LRU/参数指纹）——性能关键。
- `_combined_factor` 的单源口径；`est_combo/mode_combo` 的 data 值。
- 大量 v2.3.x 的修复注释 → 建议在 Pro 里转成「回归测试」而不是注释。
