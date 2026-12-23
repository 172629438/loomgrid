结论：已把 1–7305 行按顺序读完，并识别出 166 个顶层 class/def（1–7305 区间，含 7305 边界；7306 才开始的 Config 不属本段）。ultra-inventory.json 是 63.9KB 单行文件，read 超 50KB 上限，故改用 grep `^(class |def |async def )` 定位顶层节点名称与行号（结果与 read 所见一致）。

顶层节点清单（每行格式：start-end | 类型 名称 | 说明）
136-146 | 函数 _thread_excepthook | 子线程异常钩子：写 stderr + logging.critical，挂到 threading.excepthook
157-165 | 函数 _get_pd | pandas 双检锁延迟导入，缓存全局 _pd
172-200 | 函数 _init_matplotlib | Agg 延迟初始化并按 PID 重建（防子进程继承 rcParams），同时回写废弃全局名
203-206 | 函数 _get_plt | 触发初始化后返回 pyplot
208-211 | 函数 _get_mpl | 返回 matplotlib 模块
213-216 | 函数 _get_mpatches | 返回 matplotlib.patches
276-294 | 函数 _find_cjk_font | 遍历候选表查 fontManager.ttflist，失败回退 DejaVu Sans（会重初始化 fontManager）
296-304 | 函数 _get_cached_font | 加锁缓存字体名到 _FONT_NAME
306-321 | 函数 _setup_font | 向 rcParams 注入中文字体，异常只打印警告不阻塞启动
326-352 | 函数 _check_and_install_dependencies | 检查 scipy/chardet/chinese_calendar/psutil，交互式询问后 pip install
369-375 | 函数 _compute_cache_key | shape + mean/std/min/max（1 位小数）哈希前 12 位，统计量相同即碰撞
378-388 | 函数 _get_or_compute | 统一阶段缓存层，键满 64 个时 FIFO 淘汰
391-393 | 函数 _invalidate_compute_cache | 清空 _compute_cache
400-501 | 类 FileMemory | 单例。按 路径|size|mtime 哈希记忆 mapping/settings，JSON 同目录读写，LRU 200 条，异常静默
504-520 | 函数 _data_fingerprint | df shape/列名/consume、produce 统计 + config 参数 → 16 位指纹
523-542 | 函数 _run_milp_with_timeout | 子线程跑 solve_milp_capacity，join 超时返回 timeout（线程泄漏）
545-558 | 函数 _cached_milp_solve | 指纹查缓存，命中直接改共享对象的 solve_time_s=0；只缓存 optimal/feasible
561-582 | 函数 safe_ui_op | UI 槽异常兜底装饰器：写日志 + QMessageBox，异常时返回 None
587-601 | 函数 _safe_plt_figure | subplots 上下文管理器，finally 关闭 figure 防泄漏
637-658 | 函数 _check_dependencies | lazy 时返回后台结果（未完成返回 []），非 lazy 实检四大可选依赖
663-670 | 函数 _background_dep_check | 后台线程写入 MISSING_DEPENDENCIES 与完成标志
679-680 | 函数 _get_log_dir | 返回 _LOG_DIR
682-696 | 函数 _set_log_dir | 改目录并重建根 logger 的 RotatingFileHandler
698-709 | 函数 _create_file_handler | app.log 5MB×5 handler，失败返回 None
727-750 | 函数 _detect_cjk_font | Qt 字体族链检测（YaHei 优先），无 QApplication 时直接 YaHei
754-759 | 函数 _get_embedded_font_family | 延迟调 _detect_cjk_font 并缓存
761-772 | 函数 _get_emoji_font_path | 找内嵌 NotoColorEmoji.ttf，兼容 PyInstaller _MEIPASS
774-786 | 函数 _load_emoji_fonts | 加载应用 emoji 字体 + 系统 Segoe UI Emoji/Symbol
790-798 | 函数 get_default_font | 按字体链（CJK+emoji+sans）构造 QFont
800-812 | 函数 apply_global_font | 设全局字体 9pt 并 invalidate_qss_cache
814-819 | 函数 get_font_metrics | 返回 app（或默认 QFont）的 QFontMetrics
821-823 | 函数 base_size | max(字高×1.5, 24)
825-828 | 函数 set_global_theme | 加锁写 _current_theme
830-832 | 函数 get_global_theme | 加锁读主题（默认 light）
842-938 | 类 RippleButton | 自绘按钮：渐变主/危险/次要 + hover 光 + 点击波纹，16ms QTimer 驱动
941-991 | 类 GlowProgressBar | 自绘 HSL 彩虹进度条，接 HslAnimator.phase_changed；maximum()<=0 且 value()>0 时 ratio 未定义
996-1344 | 类 DesignTokens | LIGHT/DARK 双色表 + generate_qss（带锁缓存键=主题+app 标识）+ current_tokens
1350-1399 | 类 HslAnimator | QObject 单例，50ms 推进全局 phase 并发信号；hsl_color 静态取色
1402-1406 | 函数 invalidate_qss_cache | 删 QSS 缓存并把 key 置 None
1408-1410 | 函数 force_light_theme | 应用 LIGHT 调色板
1412-1414 | 函数 force_dark_theme | 应用 DARK 调色板
1416-1438 | 函数 _apply_theme_palette | Fusion 风格 + QPalette 底层色；运行期设 QT_QPA_PLATFORMTHEME
1559-1594 | 函数 compare_battery_options | 用 BESS_CATALOG 各型号跑 EnergyStorageEngineer.diagnose，按回收期排序
1599-1644 | 函数 batch_process_projects | 扫项目目录找表/读 project_config 建 Config 记成功失败（并不真处理文件）
1666-1696 | 函数 estimate_dr_revenue | DR 年收益 = 额定功率×时长×单价×有效天数（默认 2 元、120 天）
1718-1723 | 函数 _get_operating_days | 尝试配置天数，失败回退 330；_get_config_operating_days 是后置替换的 lambda
1739-1746 | 函数 is_warning_muted | 查 config.app_set('muted_warnings')
1748-1756 | 函数 mute_warning | 向 muted_warnings 追加并保存
1777-1788 | 函数 set_engine_mode | 校验 basic/professional，加锁切换并记日志
1790-1793 | 函数 get_engine_mode | 锁读 ANALYSIS_ENGINE_MODE
1797-1801 | 类 PeriodType | str 枚举 charge/discharge 及中文标签
1808-1821 | 函数 check_tariff_db_freshness | 按 TARIFF_DB_LAST_UPDATED 判 >90 天软警告 / >180 天硬过期
1826-1829 | 函数 _safe_get_tariff_db | 锁内返回 PROVINCE_TARIFF_DB 浅拷贝
1831-1834 | 函数 _safe_update_tariff_db | 锁内 update
1836-1839 | 函数 _safe_get_tariff_province | 锁内取单省并 copy
2210-2229 | 函数 _validate_tariff_periods | 校验平铺/分层两种时段结构形态
2232-2274 | 函数 _load_external_tariff_db | 三处 price_strategies.json 加载、_metadata.updated 同步、逐省校验后覆盖
2278-2284 | 函数 _async_load_external_tariff | 后台线程调加载并置标志
2288-2303 | 函数 import_market_prices | 深拷贝备份→内层导入→异常时整体清空并回滚 PROVINCE_TARIFF_DB
2305-2382 | 函数 _import_market_prices_inner | 解析 JSON 列表/单省、CSV 省份汇总、96 点曲线写入电价库
2410-2469 | 函数 calc_capacity_revenue | 114 号文容量电价：仅 grid_side 适用，ratio=min(时长/高峰,1)，退坡 2026-2030 100→60%
2594-2601 | 类 PVAlgorithm | 光伏算法枚举 klein/haurwitz/erbs/monthly/custom/pvlib
2997-3034 | 函数 _haurwitz_clear_sky_ghi | Spencer 赤纬 + Kasten-Young 大气质量 + Haurwitz 晴空 GHI，夜间返 0
3036-3202 | 函数 calc_pv_hourly_output | 按算法产 24h 辐照→kW=容量×辐照×PR；pvlib 异常只把 irrad 置零不重算
3238-3298 | 函数 tariff_to_strategy | 电价时段→充放策略：多季节选月、跨零点拆分、两充两放平段上下午分充/放
3300-3304 | 函数 get_province_presets | 全库 tariff_to_strategy 的 dict
3306-3310 | 类 CurveLabel | 曲线标签 str 枚举
3312-3321 | 类 ColorConst | 颜色常量 str 枚举
3323-3324 | 函数 _default_scan_workers | 恒返回 1（单线程扫描避免 pandas 段错误）
3326-3329 | 函数 _default_plot_processes | 按 CPU 数给 4–8 个绘图进程
3341-3356 | 函数 _init_logging_now | 幂等初始化根 logger RotatingFileHandler + captureWarnings
3401-3426 | 函数 _translate_error | 异常类型/文案→中文提示映射（KeyError 提缺失列名）
3430-3489 | 类 PlotOptions | slots dataclass：拟合/高亮/图例等选项，to_dict/from_dict 忽略未知键
3493-3631 | 类 Anim | GSAP 风 Qt 动画工厂：quickTo 缓存 200 带销毁清理、to/from/timeline/stagger 等
3635-3715 | 类 Particle | 粒子物理（重力/摩擦/assembly/disassembly 力场）与拖尾绘制
3717-3818 | 类 ParticleOverlay | 全屏透明浮层，16ms 驱动粒子，动画完回调 on_finish
3820-3878 | 类 WindowAnimator | 单例，对话框显隐粒子动画封装，受 Config._global_enable_particles 开关
3881-3969 | 类 Toast | 顶部滑入式非阻塞通知，4 种配色，定时自动淡出
3972-4024 | 类 ToastManager | 每 parent 最多 3 条，55px 垂直排队与消失后重排
4027-4073 | 类 AnimatedDialog | 带粒子动画的对话框基类；exec 用 QEventLoop + 30s 超时兜底
4077-4114 | 类 LRUCache | 线程安全 LRU（OrderedDict）+ hits/misses/evictions 统计
4116-4198 | 类 MemoryLimitedCache | 按内存占用的 LRU，_sizeof 递归估 ndarray/DataFrame/容器
4217-4219 | 函数 _is_supported_file | 后缀 frozenset O(1) 判断
4227-4228 | 函数 _clean_plot | 清控制字符
4230-4237 | 函数 _clean_series | DataFrame 取首列→astype(str) 去控制字符+strip
4239-4250 | 函数 _safe_get_col | 仅全角规范化+精确匹配列名，不做模糊，缺列抛 KeyError
4258-4263 | 函数 _normalize_fullwidth_chars | 全角→半角翻译表+strip，非 str 原样返回
4265-4282 | 函数 _normalize_time_key | 时间键归一：X时 / X时Y分 / X点Y分 / 冒号后缀
4287-4290 | 函数 _set_24h_belong | 加锁写 24h 归属标志
4292-4295 | 函数 _get_24h_belong | 加锁读
4308-4310 | 函数 _is_holiday_available | 返回 chinese_calendar 可用标志
4312-4318 | 函数 _set_holiday_available | 设标志并清 _get_day_type 缓存
4323-4436 | 函数 _parse_min | 6 路径解析分钟（time 对象/HH:MM/全角/浮点/AMPM/T 槽），24:00=1440，失败=INVALID_MINUTES(9999)，走 TIME_CACHE
4438-4446 | 函数 _fmt_time | 解析后格式化标签，非法抛 ValueError
4448-4460 | 函数 _sanitize_name | 文件名清洗：控制字符、非法符号、..、Windows 保留名、截断
4462-4496 | 函数 _extract_ym | 多格式提取 YYYY-MM（含点/斜线/中文/8 位数字），失败 '未知月份'
4498-4509 | 函数 _fmt_date | 转 YYYY-MM-DD 字符串
4511-4549 | 函数 parse_flexible_time | 宽松解析 HH:MM / '8 30' / 小数 / 4 位数字 → 小时 float
4551-4559 | 函数 _fmt_hour | 小时 float → HH:MM（24.0 特判）
4562-4604 | 函数 _screen_load_data_quality | 逐时刻 IQR(3×) / MAD(10×) / 绝对阈值筛极端值并用中位数替换
4608-4722 | 函数 _clean_asset_data_mad | 全局 P50 中位日→欧氏距离→MAD 阈值识别整日异常，replace/exclude
4726-4751 | 函数 _assess_data_completeness | 总天数/覆盖率/采样分辨率与问题提示
4754-4780 | 函数 _classify_consumer_type | 日负荷率+峰谷差率→连续生产/双班/单班/间歇
4783-4799 | 函数 _extreme_day_analysis | Top5 高负荷日与低谷日
4802-4821 | 函数 _analyze_demand_characteristics | 最大需量/P95/可削减量，可选变压器利用率
4824-4842 | 函数 _decompose_load_trend | 月最大值线性拟合→年化增长率与 R²
4846-4869 | 函数 _to_hour | 端点统一转小时 float：bool→0、HH:MM 字符串、datetime.time
4872-4910 | 函数 _normalize_periods | 三态时段统一为 dict 列表；类型词 valley→charge、peak→discharge；分层季节格式直接 raise ValueError
4913-4928 | 函数 _canon_period_type | 充/放电词表归一，flat 等原样保留
4931-4941 | 函数 _expand_overnight | 跨零点时段拆成 (s,24) 与 (0,e)
4943-4971 | 函数 _valid_periods | 校验越界/零时长/重叠（zip strict=False 需 Py3.10+）
4973-4974 | 函数 _hour_x | 简单返回 h*pp
4976-4982 | 函数 _downsample | np.linspace 整数索引均匀降采样
4984-5040 | 函数 _compute_fits | 日均曲线 poly2/poly3/moving_avg/gaussian/spline 拟合
5104-5122 | 函数 _fit_percentile_envelope | 逐时刻 P50 + 指定分位上包络
5125-5182 | 函数 _fit_kmedoids | PAM 式 K-medoids：随机初始 medoid、欧氏距离矩阵、迭代；簇按大小排序
5185-5248 | 函数 _fit_gmm | 对角协方差 GMM EM（kmeans++ 式初始均值、NaN 行填均值、全零响应行保护）
5251-5287 | 函数 _fit_svd_reconstruct | SVD 的 PC1 与多成分重构，n_components 支持方差比或整数
5290-5304 | 函数 _dtw_distance | 带宽窗口 DTW 动态规划距离
5307-5390 | 函数 _fit_ahc_dtw | DTW 矩阵 + scipy linkage 层次聚类（缺 scipy 回退贪心凝聚），>200 天降采样递归
5393-5458 | 函数 _fit_dtw_kmedoids | DTW 距离矩阵上的 K-medoids，>200 天降采样递归
5462-5491 | 函数 _silhouette_score | 纯 NumPy 轮廓系数
5494-5523 | 函数 _davies_bouldin_index | 纯 NumPy Davies-Bouldin 指数
5526-5574 | 函数 _auto_select_k | k=2..max_k 扫描，按 silhouette 或 DBI 选最优 k
5577-5718 | 函数 compute_fitted_curves | 拟合统一入口：过拟合护栏（最少天数、k 上限、SVD 成分上限）+ 返回 (curves, metadata)
5721-5731 | 函数 _gmm_component_weights_from_labels | 最近质心重新分配标签算各分量权重
5734-5738 | 函数 parse_title_template | 替换 {year_month}/{table_no}/{asset}/{sheet} 并清洗
5740-5750 | 函数 generate_default_title | 表号_资产_年月 拼接，含伪造年份清理
5752-5759 | 函数 _clean_fabricated_year | 0001/1900 年→只保留月份
5761-5763 | 函数 generate_filename | 模板→_sanitize_name+扩展名
5765-5773 | 函数 _normalize_asset | None/NaN/空/nan 等→'未命名'
5779-5818 | 函数 _parse_date_flexible | 多格式→date；8 位纯数字特判；两数字无年份默认今年
5821-5841 | 函数 _get_day_type | 平日/周末/节假日（lru_cache 2048，_cache_year 跨年清缓存）
5843-5844 | 函数 invalidate_day_type_cache | 清 _get_day_type 缓存
5846-5874 | 函数 _normalize_time_column_name | 列名时间归一：X时/X时Y分/X点Y分/HH:MM:SS/T 槽 96 点
5878-5917 | 函数 _detect_accumulated_pattern_core | 示数表核心判据：非负率+跨度比+中位步长≥2 项，含归零重计剔除与光伏锯齿排除
5919-5941 | 函数 _detect_accumulated_pattern | 取 200 行按时间排序求差→核心判定（verbose）
5944-5968 | 函数 _detect_accumulated_pattern_basic | 基础版同样逻辑取 100 行、verbose=False
5972-6088 | 函数 analyze_load_fingerprint | 光伏/连续生产/白班/周末/季节指纹标签+置信度，附峰谷比/负荷率/cv/夜占比 features
6092-6215 | 函数 _convert_accumulated_to_power | 示数差分：diff().shift(-1) 归到起点、__crossday__ 标跨天、除以时间间隔得 kW、负跳变置 NaN；返 (df, failed)
6217-6262 | 函数 _parse_long_to_standard | 长表：拼日期时间→_to_dt→数值×倍率→丢无效行并审计→__ym__/__date__/__asset__
6264-6288 | 函数 _audit_dropped_rows | 丢弃行写 logs/audit/dropped_data.csv，>10MB 截断保留后 5000 行
6298-6320 | 函数 _detect_csv_delimiter | csv.Sniffer 探分隔符，失败比较首行 tab/逗号
6325-6382 | 函数 _detect_enc | BOM→chardet(conf≥0.7)→编码列表顺序试→latin1 留警告；结果按 (fp,mtime) 缓存
6384-6392 | 函数 _cache_enc_result | 写 _detect_enc._cache，FIFO 200，加锁
6394-6421 | 函数 _get_excel_engine | 引擎优先级 calamine > pyxlsb(仅 .xlsb) > xlrd(仅 .xls) > openpyxl
6422-6433 | 函数 _safe_read_excel | 读 Excel，但模块无全局 pd 且传扩展名给 _get_excel_engine，属坏/死代码
6435-6446 | 函数 _safe_excel_sheets | 取 sheet 名，同样用未定义的 pd，无调用
6448-6483 | 函数 get_columns_fast | 只读表头行取列名，Unnamed 改「列N」并去重
6485-6634 | 函数 _read_file_full | CSV 动态分块（按内存估块）、Excel>100MB 走分块、C→Python 引擎与编码回退链；>200MB CSV 返 None
6636-6657 | 函数 _finalize_df_columns | 列名去重 + 对象列清洗
6659-6672 | 函数 _read_excel_full | 一次性 read_excel，openpyxl 读 .xls 失败回退 xlrd
6674-6727 | 函数 _read_excel_chunked | openpyxl read_only 分块读，翻译加密/损坏错误
6729-6742 | 函数 _get_available_memory | psutil 可用内存，5 秒缓存
6744-6778 | 函数 _to_dt | 补无年份为今年、按常见格式顺序快试、24:00 顺延到次日
6780-6793 | 函数 _valid_time_cols | 列名解析为时间并排序，过滤无效列
6803-6887 | 函数 _detect_wide_matrix | 找递增时间列段（含纯数字兜底）+日期列→(date_col, load_candidates)，多段只取最长并告警
6889-6924 | 函数 _detect_transposed_wide | 前 20 列内时间率高+≥2 列能解析日期（跳过数值列）→转置宽表结构
6926-6962 | 函数 _wide_row_accumulated_to_power | 宽表示数横向差分/时间间隔→kW，列名归到区间起点，形状不匹配跳过
6966-7006 | 函数 _looks_like_date | 多格式 strptime 截断匹配 + 正则兜底判日期字符串
7010-7046 | 函数 _classify_check_accumulated | 先判转置宽表→宽表→示数检测，写 result 的列与 format_type
7049-7151 | 函数 _smart_classify_columns | professional 列分类：强/弱关键词、无功电流降级、累计词、转置/示数兜底
7153-7179 | 函数 _detect_file_format_type | 读 200 行样本→转置宽表→宽表→smart→accumulated/long
7182-7260 | 函数 _smart_classify_columns_basic | basic 列分类（简版关键词），含「列名含功率不判示数表」保护
7264-7281 | 函数 _validate_periods_schema | 校验 periods 为 dict 列表且 start/end 0–24、type 为 charge/discharge
7283-7304 | 函数 _validate_config_schema | 校验配置字典 price_strategies/groups/periods 结构与 app_settings 类型

关键不变量 / 陷阱
1. 常量两处重复定义：L221–234 的 BESS_EFF_CHARGE=0.93、BESS_DOD_DEFAULT=0.90、BESS_SOC_* 被 L1502–1513 同名常量覆盖（后定义生效），但旧的 BESS_EFF_CH/BESS_EFF_DIS/BESS_EFF_RT(0.93) 未被覆盖，且 L1504 的 BESS_EFF_ROUNDTRIP=0.865 与 BESS_EFF_RT=0.93 并存——两个“往返效率”口径不同，改值必须两处同步并确认用哪组名字。
2. L150 全局 np.seterr(all='raise')：扫描阶段任何除零/溢出/无效运算会抛 FloatingPointError，不是静默 NaN；`_convert_accumulated_to_power` 里 safe_delta.clip(0.05,3.0) 即为此设的防除零。
3. 时间的“非法值”契约：`_parse_min` 合法返回 0–1440（24:00→1440），失败返回 INVALID_MINUTES=9999；`_fmt_time` 遇到 9999 抛 ValueError；`_valid_time_cols`、宽表/转置宽表检测都以 `!= INVALID_MINUTES` 为门槛，改 INVALID_MINUTES 数值需全链同步。
4. 时段词表与格式：`_normalize_periods` 把电价词 valley/deep_valley→charge、peak→discharge，flat 保留原值由下游跳过；分层季节 period 结构（[((月份,), [...])...]）在 v3.2.10 起直接 raise ValueError（旧版静默 []→算零），任何把省份库原始 periods 传入算法层的路径都会炸，须先按月份展平。
5. `_get_day_type` 是 `@lru_cache(maxsize=2048)`，key 含 (date_str, enable_holiday)；跨年失效靠 `_cache_year` 属性比较（首次调用才设置），且只有 `_set_holiday_available(True)` 会 cache_clear——改了 chinese_calendar 状态不清缓存会读到旧日型。
6. 两套列分类已分叉：`_smart_classify_columns`（professional）与 `_smart_classify_columns_basic` 的末尾判定不同——只有 basic 版有 `_load_named_power` 保护（列名含“功率”或 kw 非 kwh 时不被数值特征改判示数表，v3.2.3fix I8），professional 版没有，同一文件在 two engine 模式下可能得到不同 format_type。
7. `_cached_milp_solve` 缓存命中时把 `cached.solve_time_s = 0.0`（直接改共享对象）；`_milp_cache` 是 FIFO（pop next(iter)）非 LRU，只缓存 optimal/feasible；`_compute_cache_key`/`_data_fingerprint` 只用低精度统计量，存在碰撞可能。
8. 示数差分归属：`raw_diff = loads.diff().shift(-1)` 把示数差挂到区间起点，`__crossday__` 也用 shift(-1) 标跨天回落（v3.2.3fix I7，避免日重置表每天丢一点）；负跳变仅在非跨天时置 NaN。改 shift 方向会造成整体偏移/误标。

覆盖范围
- 读到行：1–7305 全部（read 分 18 段，30KB 截断处用 startLine 续读至 7305）。
- 定位手段：grep `^(class |def |async def )` 得全部顶层定义行号；未列入的缩进定义（如 `FileMappingSchema`、`validate_mapping` 在 if/else 块内，L249–261）不属顶层，按要求不单列。
- 未查：第 7306 行起的 Config 及其后内容；未跑任何代码。

未验与风险
- 没执行任何代码（exec_command 被只读授权拦截），所有结论来自读码；括号内属推断项：`GlowProgressBar.paintEvent` 在 maximum()<=0 而 value()>0 时 `ratio` 未定义（未运行验证）；`_fit_ahc_dtw` 用字符串解析 label 排序（依赖标签格式 "(N天)"，若格式变了会 ValueError）。
- `_safe_read_excel`/`_safe_excel_sheets` 依赖模块顶层未定义的 `pd`（全文件无 `pd =` 赋值），且 `_get_excel_engine('.xlsx')` 在函数内被算成 ext=''（因为 os.path.splitext('.xlsx')→('.xlsx','')）——二者目前无调用点，判定为坏代码/死代码（静态确认）。
- `_valid_periods` 的 `zip(..., strict=False)` 需要 Python 3.10+，运行环境版本未核实。
- ultra-inventory.json（单行 63.9KB）无法被 read 载入（>50KB）；如需与 top_nodes 逐项比对请由主代理核对本清单（166 项）。

待父代理决定
- 无（若需对齐 inventory top_nodes 的原始排序/命名，可另行用脚本解析该 JSON，超出本只读授权范围）。