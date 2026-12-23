结论：7306–13633 共读到 44 个顶层 class/def 节点（全段无遗漏，读完 13634–13640 作为边界确认）。ultra-inventory.json 是单行 63.9KB，read 触发 50KB 限制、exec 被只读授权拦下，无法解析；节点名与范围改用 grep `^(class |def |@)` 从源文件直接定位，与题述区间一致。

顶层节点（start-end | 类型名 | 中文理解）
7306-8116 | Config | 全局配置中心：JSON 读写、v14→v20 渐进迁移+Schema/备份恢复、列映射指纹 4 层推荐、省份策略组 CRUD、窗口几何；几乎每个 set 都整文件 save()
8119-8130 | _extract_asset_from_name | 从文件名/表名按「表号」正则取资产号，退化到任意 4 位以上数字，否则「未命名」
8132-8145 | _parse_file_meta_worker | CSV 直接返回 ["CSV文件"]；Excel 用 pd.ExcelFile 取 sheet_names，异常回退 ["Sheet1"] 并告警
8147-8214 | _scan_wide_chunk | 宽表/转置宽表扫描：转置先按 time_col 去重 groupby 再 transpose，列匹配改走 index（v3.2.4 J3），accumulated 转功率，按月×资产累计 date_count/极值/time_set
8216-8264 | _scan_long_chunk | 长表扫描：_parse_long_to_standard 规范化后按 (__asset__,__ym__) 分组，去重(日,分)，累计时间点、极值、dropped_ratio、conversion_failed
8266-8275 | _mapping_is_long_shape | 判 accumulated 属长表形（有 time_col 且≠date_col、非 transpose）；误判会把「总电量」表送进宽表分支扫出 0 组
8278-8365 | _scan_file_worker | 扫描 worker 入口：共享缓存命中/读文件、空表跳过、按 format_type+形态分流宽/长、产出分组摘要字典列表；异常统一走 _translate_error
8367-8386 | _normalize_mapping | 把对话框返回值规范成 {sheets,is_single,apply_all}；注释自陈 base.copy() 是浅拷贝，load_col 列表跨 sheet 共享
8390-8403 | ProcessingSignals | Qt 信号集合：log/progress/status/error/finished/mapping_request/preview_request/export_confirm_request/eta/tree_status_update/file_size_warning
8407-8431 | ColumnRefreshTask | QRunnable，后台 get_columns_fast 读列名，emit columns_ready(fp,sheet,cols) 或 error_occurred
8434-8464 | HealthScoreTask | QRunnable，读前 5 万行数值列→_compute_data_health_score，emit score_ready；任何失败降为 F 级
8469-8494 | GroupSummary | __slots__ 值对象(文件/表/资产/月/天数/点数/极值/mapping)，__eq__/__hash__ 只用 (file,sheet,asset,month) 四元组
8496-8813 | DataProvider | 三级缓存(分组 LRU/文件缓存+mtime 失效/raw 文件)+wide·transpose·long 三分支解析出 date_labels/load_array/time_labels；IQR 质检、NaN 率告警、register_simulated 注入虚拟组
8817-8819 | _grade_color | 健康等级 A/B/C/D/F → CSS 颜色映射
8822-8887 | CircularProgressBar | 环形进度条：QPropertyAnimation 300ms + QConicalGradient 弧段，tokens 取色，属性 _value_prop
8889-8919 | LogHighlighter | QSyntaxHighlighter，按 "[info]/[error]/[warning]/[success]/[title]" 标签着色，error 权重 700，tokens 构造时快照
8921-9095 | FileListWidget | 文件拖放列表：拖入文件/递归目录、InternalMove 排序、右键打开/移除/清空、健康评分圆点着色、空态提示标签
9097-9148 | DropOverlay | 置顶透明拖放蒙层(蓝色玻璃框)，drop 时只 os.scandir 一层目录，emit files_dropped
9159-9209 | _calc_sliding_window_demand | 滑动窗口需量：cumsum 预计算+双指针按 dts 加权求窗口平均最大值，返回 (max_demand, daily_max)；时间乱序内部复制排序
9213-9531 | _draw_curves_core | 绘图核心：LineCollection 日曲线(段数上限 5 万)+均值线+需量线+统计/算法拟合曲线+容量线+充放色带+富图例+刻度；维度不一致自动截断，全程查 cancel_event
9535-9590 | _plot_curves | 单图落盘：mkstemp 唯一临时文件→savefig(EXPORT_DPI)→os.replace；各类异常统一转 RuntimeError；finally 关 fig/删 tmp/gc
9595-9616 | _compute_time_dt | 时间步长：边界点用段端点补偿、内部点中点法，末端 clamp≥0
9617-9670 | _segment_periods | 合并连续同向时段为充/放电段（首尾差<0.01 才并），编号「充电N/放电N」，非充非放标「平段」(v3.2fix P-32)
9677-9687 | calc_capacity_for_days | 充/放逐日空间取逐行 min 后升序，取第 len-target 个：等价「挑最好的 target_days 天」
9690-9693 | calc_days_for_capacity | 统计 charge≥cap 且 discharge≥cap 的天数
9696-9719 | segment_weights | 段内梯形权重：首点 (h0+h1)/2 - s_start、末点 s_end-(hn+hn-1)/2、中点前后均值，整段合计恰等于段长
9721-9725 | segment_indices | searchsorted 返回 [left,right) 时间切片
9727-9874 | compute_segmented_spaces | 分时段每日能量空间：A 模式按容量线(充 Σ(cap-load)+ / 放 Σload+，无 cap 强制 0)，B/C 按 rated_power 且充电叠 cap 约束；跨夜拆两段；全 NaN 直接抛错；非法时刻剔除；四返回列表强制同长（非本方向补 0）
9878-9966 | PeriodEditDialog | 单时段编辑：开始/结束输入框+充放下拉，parse_flexible_time 解析并校验 0~24，closeEvent 存几何
9969-10470 | GroupPeriodEditDialog | 策略组编辑器：12 月勾选+时段树+30 步撤销/重做(deepcopy 快照)+经典/夏季模板+批量改类型+月份跨组重叠实时校验；save_callback 事务失败则弹窗不关
10473-10610 | ProvinceStrategyEditDialog | 省份策略组总览：组树+12 月覆盖色块(绿/红)+新增/编辑/删除组+「拉取最新电价」akshare 按钮
10613-10898 | ChargeDischargeManagerDialog | 充放策略管理器：省→组两级树、新建/编辑/删除省份、右键重命名、一键导入 32 省 PROVINCE_TARIFF_DB(不覆盖已有)、_on_save_strategy 导出策略
10907-11073 | ColumnTypeHeader | 自定义 QHeaderView：左键循环列类型(IGNORE→DATE→TIME→DATETIME→LOAD→ASSET)、右键菜单指定、宽表 Shift 框选 set_range_load、paintSection 双行画标签+列名
11076-11400 | DataPreviewDialog | 数据预览/可视化选列：long 模式点列头+C/T/L/A/I 快捷键+折叠忽略列+类型统计条；wide 模式 Shift 划范围；_accept_mapping 输出 date/time/load/asset 及 full_idx 映射
11403-12426 | MappingDialog | 列映射主对话框：格式单选(长/宽/累积)+转置、标题行/编码/分隔符、异步刷新列、智能识别/上次配置/撤销识别、四列样本预览、可视化选列入口；_ok 聚合校验后写 last_map/add_map(文件名数字→*)，转置宽表强制选时间列
12436-12663 | _GroupTreeController | 分组树控制器：资产(父)/月份(子)两级树，selected_indices/no_data_indices 状态，按表号或月份排序，filter_tree 搜索、按表号多选、undo_check_change 快照，增量改状态列
12667-12755 | _PerGroupSettings | 每分组倍率/账单覆盖模型：custom+global 两层+history 供 undo_last_mult/undo_last_bill，变更发 settingsChanged
12763-12823 | _bind_performance_cores | P-core 亲和绑定：解析 SYSTEM_CPU_SET_INFORMATION 取 EfficiencyClass=1 的核位掩码→SetProcessAffinityMask；回退按总逻辑核 60% 估算；返回绑定核数
12824-12906 | _win_boost_process_performance | 仅 win32：HIGH_PRIORITY_CLASS(回退 ABOVE_NORMAL)、SetProcessInformation 禁功率节流、P-core 亲和、SetProcessWorkingSetSize 64–256MB、线程 TIME_CRITICAL；各步独立 try
12927-13006 | _detect_discrete_gpu | WMIC 两次查显卡名→独显/集显关键词判定，结果存模块级 _DISCRETE_GPU_DETECTED/_INFO + Lock 缓存
13009-13131 | _enable_discrete_gpu_rendering | 独显时设 SHIM_MCCOMPAT、__GL_THREADED_OPTIMIZATIONS、QT_ANGLE_PLATFORM=d3d11、QT_D3D_ADAPTER_INDEX，并写注册表 UserGpuPreferences/NVIDIA PowerMizer/AMD DXX（有持久副作用）
13134-13147 | _init_render_worker | 子进程 initializer：性能增强 + OMP/MKL/OPENBLAS/NUMEXPR/VECLIB 线程数置 1 + matplotlib Agg + 中文字体，挂 builtins._plt
13149-13210 | _process_render_in_subprocess | 子进程渲染：复用 builtins._render_fig（ax.clear + rcdefaults），调 _draw_curves_core，subplots_adjust(0.05,0.75)，savefig 到 BytesIO 返回 png bytes；异常返回 (idx,None,msg)
13212-13630 | _PreviewRenderScheduler | 预览渲染调度：线程池取数→进程池出 PNG→QPixmap OrderedDict LRU；并发上限 4+pending deque 排队、参数指纹判复用、cancel_distant 聚焦、池崩溃 3 次重建、set_cleaned_data 先建后拆

关键不变量 / 陷阱
1. Config 的每个 setter 都调 save()：整文件 json.dump+fsync+备份+写审计日志（7602-7629）。循环里连续 add_group/set_app/add_recent_output_dir 会产生 N 次全量写盘；失败只记 Config._last_save_error，绝大多数调用方不检查返回值。
2. Config.recommend 的第 3 层「模糊指纹匹配」实际是死代码：target_fp 由 {'date_col':cols[0], 其余空, format_type:'long'} 合成，5 段中 3 段空对非空记 0.0，上界 (1.0+1.0)/5=0.4 再加 usage_bonus 上限 0.15 = 0.55，永远低于 min_sim=0.75（7692-7725, 7748-7756）。真正兜底的是第 4 层 _sim(阈值 0.7)，而那层对空字段给 1.0 满分，与第 3 层的口径相反。
3. accumulated 的宽/长分支必须两处一致：_scan_file_worker:8319 与 _load_group_data:8646 都用 `format_type in (...accumulated) and not _mapping_is_long_shape(...)` 判定。任一处口径漂移，扫描能出分组但加载时全返 None + 错误串。
4. LineCollection 段数上限 50000 一旦触发就 break（9323-9325），后续把所有图例替换成「每日曲线(N条)」（9463）；同时 v2.22 的形状守卫在 len(seg_counts)!=len(all_colors) 时会截断并在 stderr 打 [FATAL]，说明拟合替换后日期数变化仍可能踩到该路径。
5. compute_segmented_spaces 的三模式口径：A 充电要 cap、放电无 cap 时强制 0；B/C 用 rated_power 上限且充电额外叠 cap 约束、放电不受 cap 限制。返回的四个列表（charge_segments/discharge_segments/charge_labels/discharge_labels）强制等长并互相补 np.zeros(n_days) 占位，下游必须同索引成对取值，不能只读一侧。
6. MappingDialog._apply_visual_mapping 的优先级是反的：先 _apply_smart_rec(可视化结果)，随后若有 self._initial_mapping 又整体 _apply_smart_rec 覆盖一次（12092-12094），用户的点选结果可能被文件记忆的初始映射冲掉。
7. GroupPeriodEditDialog 的 _push_history 用 deepcopy，但 _redo 往 undo 栈压的是 self.current_periods[:]（浅拷贝，dict 元素共享，10182），而 _batch_change_type 又原地改 dict（10333）——一次 redo 后 undo 栈可能被原地修改污染。
8. _PreviewRenderScheduler.set_cleaned_data 按 month_str 索引替换 load_array（13416-13421），键不含 asset_value；同月多资产时会把同一份清洗数据套到该月所有资产上（读码推断，未见调用方保证唯一性）。另外 _compute_fingerprint(13586-13619) 不含 load_array 与 date_labels，只有倍率/billing.value/PlotOptions/时段内容，能否刷新完全取决于是否走了 set_cleaned_data 清缓存。

覆盖范围
- 全段 7306–13633 逐行读完（分段 read，每次到 13640 为止作边界确认）；区间内 44 个顶层节点全部覆盖，另确认 12912-12925 是模块级常量赋值（_DISCRETE_GPU_DETECTED/_INFO/_LOCK/关键词表），不是 class/def。
- 未查：ultra-inventory.json 的 top_nodes 原文（单行 63.9KB，read 报 50KB 超限，exec 被只读授权拦下，无法用 sed/python 解析）；因此清单以源码 grep 为准，若 inventory 与本清单行号有出入，请以 inventory 为准并回告。

未验与风险
- 所有结论均为静态读码，未运行任何命令（exec_command 被只读授权拒绝，属授权缺口：需要运行 python/sed 才能解析单行 JSON 与做行数/语法核对）。
- 上述第 2、7、8 条属读码推断（死代码、浅拷贝污染、清洗数据键粒度），未做运行时验证。
- 代码使用 zip(..., strict=False)（如 7707），要求 Python ≥3.10。

待父代理决定
- 是否需要我（或另一个有 exec 权限的执行者）拆解 ultra-inventory.json 复核这 44 个节点的范围；以及第 2/7/8 条是否要单独立项给修复方。