# Ultra v3.2.10 · 逐行理解账本

源文件：`apps\负荷曲线批量生成Ultra.py` · 行数 36476

> 格式：`| start-end | symbol | 理解 |`。check_coverage.py 校验区间并集 == 1..N（100%）。

| range | symbol | 理解 |
|---|---|---|
| 1-135 | module-level | imports / 常量 / 注释（待补） |
| 136-146 | def _thread_excepthook | (function) |
| 147-156 | module-level | imports / 常量 / 注释（待补） |
| 157-165 | def _get_pd | 线程安全的 pandas 延迟导入 |
| 166-171 | module-level | imports / 常量 / 注释（待补） |
| 172-200 | def _init_matplotlib | 线程安全的 matplotlib 延迟初始化,兼容旧代码中 plt/mpatches 引用. |
| 201-202 | module-level | imports / 常量 / 注释（待补） |
| 203-206 | def _get_plt | 安全获取 pyplot 模块,自动触发延迟初始化 |
| 207-207 | module-level | imports / 常量 / 注释（待补） |
| 208-211 | def _get_mpl | 安全获取 matplotlib 模块 |
| 212-212 | module-level | imports / 常量 / 注释（待补） |
| 213-216 | def _get_mpatches | 安全获取 matplotlib.patches 模块 |
| 217-275 | module-level | imports / 常量 / 注释（待补） |
| 276-294 | def _find_cjk_font | 查找系统中可用的中文字体 |
| 295-295 | module-level | imports / 常量 / 注释（待补） |
| 296-304 | def _get_cached_font | 线程安全获取缓存字体名 |
| 305-305 | module-level | imports / 常量 / 注释（待补） |
| 306-321 | def _setup_font | 向 matplotlib 注入中文字体。 |
| 322-325 | module-level | imports / 常量 / 注释（待补） |
| 326-352 | def _check_and_install_dependencies | 检查可选依赖，缺失时尝试自动安装 |
| 353-368 | module-level | imports / 常量 / 注释（待补） |
| 369-375 | def _compute_cache_key | 计算负荷数据的轻量哈希键, 用于缓存查询. |
| 376-377 | module-level | imports / 常量 / 注释（待补） |
| 378-388 | def _get_or_compute | 统一调度: 有缓存直接返回, 无缓存计算并存入. |
| 389-390 | module-level | imports / 常量 / 注释（待补） |
| 391-393 | def _invalidate_compute_cache | 清空计算缓存(数据变更时调用). |
| 394-399 | module-level | imports / 常量 / 注释（待补） |
| 400-501 | class FileMemory | 文件指纹→配置快照 记忆库. |
| 502-503 | module-level | imports / 常量 / 注释（待补） |
| 504-520 | def _data_fingerprint | 计算数据指纹: 基于shape+统计量+关键config参数的轻量哈希. |
| 521-522 | module-level | imports / 常量 / 注释（待补） |
| 523-542 | def _run_milp_with_timeout | 带超时的MILP求解: 子线程求解, 主线程等待, 超时返回timeout状态. |
| 543-544 | module-level | imports / 常量 / 注释（待补） |
| 545-558 | def _cached_milp_solve | 带缓存的MILP求解: 相同数据指纹直接返回缓存结果. |
| 559-560 | module-level | imports / 常量 / 注释（待补） |
| 561-582 | def safe_ui_op | 装饰器: UI回调crash边界——异常时弹窗而非静默崩溃. |
| 583-586 | module-level | imports / 常量 / 注释（待补） |
| 587-601 | def _safe_plt_figure | 安全的plt.subplots上下文管理器. |
| 602-636 | module-level | imports / 常量 / 注释（待补） |
| 637-658 | def _check_dependencies | 检查可选依赖.lazy=True 时仅报告已缓存结果(后台线程已检查),否则同步检查. |
| 659-662 | module-level | imports / 常量 / 注释（待补） |
| 663-670 | def _background_dep_check | (function) |
| 671-678 | module-level | imports / 常量 / 注释（待补） |
| 679-680 | def _get_log_dir | (function) |
| 681-681 | module-level | imports / 常量 / 注释（待补） |
| 682-696 | def _set_log_dir | (function) |
| 697-697 | module-level | imports / 常量 / 注释（待补） |
| 698-709 | def _create_file_handler | (function) |
| 710-726 | module-level | imports / 常量 / 注释（待补） |
| 727-750 | def _detect_cjk_font | 检测系统可用的最佳CJK字体,结果缓存. |
| 751-753 | module-level | imports / 常量 / 注释（待补） |
| 754-759 | def _get_embedded_font_family | 获取当前嵌入字体族名(延迟检测+缓存) |
| 760-760 | module-level | imports / 常量 / 注释（待补） |
| 761-772 | def _get_emoji_font_path | v3.0fix: 获取内置emoji字体路径,兼容源码运行和PyInstaller打包. |
| 773-773 | module-level | imports / 常量 / 注释（待补） |
| 774-786 | def _load_emoji_fonts | v3.0fix: 加载内置Noto Color Emoji字体 + 系统emoji回退. |
| 787-789 | module-level | imports / 常量 / 注释（待补） |
| 790-798 | def get_default_font | (function) |
| 799-799 | module-level | imports / 常量 / 注释（待补） |
| 800-812 | def apply_global_font | (function) |
| 813-813 | module-level | imports / 常量 / 注释（待补） |
| 814-819 | def get_font_metrics | (function) |
| 820-820 | module-level | imports / 常量 / 注释（待补） |
| 821-823 | def base_size | (function) |
| 824-824 | module-level | imports / 常量 / 注释（待补） |
| 825-828 | def set_global_theme | (function) |
| 829-829 | module-level | imports / 常量 / 注释（待补） |
| 830-832 | def get_global_theme | (function) |
| 833-841 | module-level | imports / 常量 / 注释（待补） |
| 842-938 | class RippleButton | 手绘按钮:渐变主按钮/普通波纹按钮,带hover光效+点击波纹. |
| 939-940 | module-level | imports / 常量 / 注释（待补） |
| 941-991 | class GlowProgressBar | 手绘进度条:HSL彩虹流光+圆角. |
| 992-995 | module-level | imports / 常量 / 注释（待补） |
| 996-1344 | class DesignTokens | (class) |
| 1345-1349 | module-level | imports / 常量 / 注释（待补） |
| 1350-1399 | class HslAnimator | 全局HSL动画引擎. 50ms一帧, 统一phase, 各组件取色. |
| 1400-1401 | module-level | imports / 常量 / 注释（待补） |
| 1402-1406 | def invalidate_qss_cache | (function) |
| 1407-1407 | module-level | imports / 常量 / 注释（待补） |
| 1408-1410 | def force_light_theme | v2.23: 浅色主题 - QPalette 仅设置不受 QSS 控制的底层颜色,控件样式由 apply_global_stylesheet 驱动 |
| 1411-1411 | module-level | imports / 常量 / 注释（待补） |
| 1412-1414 | def force_dark_theme | v2.23: 深色主题 - QPalette 仅设置不受 QSS 控制的底层颜色,控件样式由 apply_global_stylesheet 驱动 |
| 1415-1415 | module-level | imports / 常量 / 注释（待补） |
| 1416-1438 | def _apply_theme_palette | v2.23: 统一主题QPalette应用 - 消除force_light/dark_theme重复代码. |
| 1439-1558 | module-level | imports / 常量 / 注释（待补） |
| 1559-1594 | def compare_battery_options | v2.26: 电池选型对比--用不同电池参数跑经济模型,输出对比表. |
| 1595-1598 | module-level | imports / 常量 / 注释（待补） |
| 1599-1644 | def batch_process_projects | v2.26: 批量处理多个项目文件夹. |
| 1645-1665 | module-level | imports / 常量 / 注释（待补） |
| 1666-1696 | def estimate_dr_revenue | v2.26: 估算需求响应年收益. |
| 1697-1717 | module-level | imports / 常量 / 注释（待补） |
| 1718-1723 | def _get_operating_days | v2.29: 获取年运行天数,优先从Config读取,否则用默认值. |
| 1724-1738 | module-level | imports / 常量 / 注释（待补） |
| 1739-1746 | def is_warning_muted | v2.17: 检查告警是否已被用户静默 |
| 1747-1747 | module-level | imports / 常量 / 注释（待补） |
| 1748-1756 | def mute_warning | v2.17: 静默指定类型的告警 |
| 1757-1776 | module-level | imports / 常量 / 注释（待补） |
| 1777-1788 | def set_engine_mode | v2.27: 线程安全运行时切换分析引擎模式. |
| 1789-1789 | module-level | imports / 常量 / 注释（待补） |
| 1790-1793 | def get_engine_mode | v2.27: 线程安全返回当前引擎模式 |
| 1794-1796 | module-level | imports / 常量 / 注释（待补） |
| 1797-1801 | class PeriodType | (class) |
| 1802-1807 | module-level | imports / 常量 / 注释（待补） |
| 1808-1821 | def check_tariff_db_freshness | v2.24: 检查电价DB是否过期. |
| 1822-1825 | module-level | imports / 常量 / 注释（待补） |
| 1826-1829 | def _safe_get_tariff_db | 线程安全读取电价数据库的浅拷贝. |
| 1830-1830 | module-level | imports / 常量 / 注释（待补） |
| 1831-1834 | def _safe_update_tariff_db | 线程安全更新电价数据库. |
| 1835-1835 | module-level | imports / 常量 / 注释（待补） |
| 1836-1839 | def _safe_get_tariff_province | 线程安全获取单省电价数据. |
| 1840-2209 | module-level | imports / 常量 / 注释（待补） |
| 2210-2229 | def _validate_tariff_periods | v2.28fix: 校验电价时段格式一致性. |
| 2230-2231 | module-level | imports / 常量 / 注释（待补） |
| 2232-2274 | def _load_external_tariff_db | 尝试从外部文件加载电价策略.成功则更新 PROVINCE_TARIFF_DB 和 TARIFF_DB_LAST_UPDATED. |
| 2275-2277 | module-level | imports / 常量 / 注释（待补） |
| 2278-2284 | def _async_load_external_tariff | (function) |
| 2285-2287 | module-level | imports / 常量 / 注释（待补） |
| 2288-2303 | def import_market_prices | v2.18: 导入市场化电价曲线(CSV/JSON格式). |
| 2304-2304 | module-level | imports / 常量 / 注释（待补） |
| 2305-2382 | def _import_market_prices_inner | CSV格式: province,peak,valley,flat,periods_json,mode,note 或 |
| 2383-2409 | module-level | imports / 常量 / 注释（待补） |
| 2410-2469 | def calc_capacity_revenue | v2.19: 基于114号文计算储能容量电价年收益(含退坡+类型校验). |
| 2470-2593 | module-level | imports / 常量 / 注释（待补） |
| 2594-2601 | class PVAlgorithm | 光伏模拟算法枚举 |
| 2602-2996 | module-level | imports / 常量 / 注释（待补） |
| 2997-3034 | def _haurwitz_clear_sky_ghi | 计算晴空条件下某时刻的地表总辐照(W/m2). |
| 3035-3035 | module-level | imports / 常量 / 注释（待补） |
| 3036-3202 | def calc_pv_hourly_output | v2.19: 统一光伏出力计算 - 支持4种算法. |
| 3203-3237 | module-level | imports / 常量 / 注释（待补） |
| 3238-3298 | def tariff_to_strategy | 将省份电价时段转化为充放电策略时段列表. |
| 3299-3299 | module-level | imports / 常量 / 注释（待补） |
| 3300-3304 | def get_province_presets | 获取所有省份的预设充放电策略. |
| 3305-3305 | module-level | imports / 常量 / 注释（待补） |
| 3306-3310 | class CurveLabel | v2.29: 曲线标签枚举,继承str以保持向后兼容 |
| 3311-3311 | module-level | imports / 常量 / 注释（待补） |
| 3312-3321 | class ColorConst | v2.29: 颜色常量枚举,继承str以保持向后兼容 |
| 3322-3322 | module-level | imports / 常量 / 注释（待补） |
| 3323-3324 | def _default_scan_workers | (function) |
| 3325-3325 | module-level | imports / 常量 / 注释（待补） |
| 3326-3329 | def _default_plot_processes | (function) |
| 3330-3340 | module-level | imports / 常量 / 注释（待补） |
| 3341-3356 | def _init_logging_now | (function) |
| 3357-3400 | module-level | imports / 常量 / 注释（待补） |
| 3401-3426 | def _translate_error | (function) |
| 3427-3430 | module-level | imports / 常量 / 注释（待补） |
| 3431-3489 | class PlotOptions | (class) |
| 3490-3492 | module-level | imports / 常量 / 注释（待补） |
| 3493-3631 | class Anim | GSAP 风格动画工厂 v2.所有方法返回 QAbstractAnimation,可组合到时间线. |
| 3632-3634 | module-level | imports / 常量 / 注释（待补） |
| 3635-3715 | class Particle | (class) |
| 3716-3716 | module-level | imports / 常量 / 注释（待补） |
| 3717-3818 | class ParticleOverlay | (class) |
| 3819-3819 | module-level | imports / 常量 / 注释（待补） |
| 3820-3878 | class WindowAnimator | (class) |
| 3879-3880 | module-level | imports / 常量 / 注释（待补） |
| 3881-3969 | class Toast | 现代 Toast 通知:从顶部滑入,自动消失 |
| 3970-3971 | module-level | imports / 常量 / 注释（待补） |
| 3972-4024 | class ToastManager | 全局 Toast 管理器,确保同一窗口同时最多显示 3 条 |
| 4025-4026 | module-level | imports / 常量 / 注释（待补） |
| 4027-4073 | class AnimatedDialog | 带动画效果的对话框基类.v2.23: 嵌套事件循环加30s超时保护.v2.15: closeEvent清理信号连接 |
| 4074-4076 | module-level | imports / 常量 / 注释（待补） |
| 4077-4114 | class LRUCache | 线程安全 LRU 缓存,含命中率统计 |
| 4115-4115 | module-level | imports / 常量 / 注释（待补） |
| 4116-4198 | class MemoryLimitedCache | 基于内存限制的 LRU 缓存,线程安全,含统计 |
| 4199-4216 | module-level | imports / 常量 / 注释（待补） |
| 4217-4219 | def _is_supported_file | O(1) 文件扩展名检查,使用 frozenset 替代 tuple.endswith |
| 4220-4226 | module-level | imports / 常量 / 注释（待补） |
| 4227-4228 | def _clean_plot | (function) |
| 4229-4229 | module-level | imports / 常量 / 注释（待补） |
| 4230-4237 | def _clean_series | (function) |
| 4238-4238 | module-level | imports / 常量 / 注释（待补） |
| 4239-4250 | def _safe_get_col | 安全获取列.仅做全角字符规范化+精确匹配,不做模糊匹配. |
| 4251-4257 | module-level | imports / 常量 / 注释（待补） |
| 4258-4263 | def _normalize_fullwidth_chars | 全角字符转半角,使用模块级预计算翻译表. |
| 4264-4264 | module-level | imports / 常量 / 注释（待补） |
| 4265-4282 | def _normalize_time_key | 合并全角转换+时间列规范化,一次字符串遍历 (OPT: 1.2 times faster than two-pass) |
| 4283-4286 | module-level | imports / 常量 / 注释（待补） |
| 4287-4290 | def _set_24h_belong | (function) |
| 4291-4291 | module-level | imports / 常量 / 注释（待补） |
| 4292-4295 | def _get_24h_belong | v2.16: 线程安全读取24h归属标志 |
| 4296-4307 | module-level | imports / 常量 / 注释（待补） |
| 4308-4310 | def _is_holiday_available | (function) |
| 4311-4311 | module-level | imports / 常量 / 注释（待补） |
| 4312-4317 | def _set_holiday_available | (function) |
| 4318-4322 | module-level | imports / 常量 / 注释（待补） |
| 4323-4436 | def _parse_min | 解析时间点为分钟数。 |
| 4437-4437 | module-level | imports / 常量 / 注释（待补） |
| 4438-4446 | def _fmt_time | (function) |
| 4447-4447 | module-level | imports / 常量 / 注释（待补） |
| 4448-4460 | def _sanitize_name | (function) |
| 4461-4461 | module-level | imports / 常量 / 注释（待补） |
| 4462-4496 | def _extract_ym | (function) |
| 4497-4497 | module-level | imports / 常量 / 注释（待补） |
| 4498-4509 | def _fmt_date | (function) |
| 4510-4510 | module-level | imports / 常量 / 注释（待补） |
| 4511-4549 | def parse_flexible_time | (function) |
| 4550-4550 | module-level | imports / 常量 / 注释（待补） |
| 4551-4559 | def _fmt_hour | (function) |
| 4560-4561 | module-level | imports / 常量 / 注释（待补） |
| 4562-4604 | def _screen_load_data_quality | v2.9 b: IQR 异常值筛查 - 对 load_array 中超出 Q3+3*IQR 的极端值用中位数替换. |
| 4605-4607 | module-level | imports / 常量 / 注释（待补） |
| 4608-4722 | def _clean_asset_data_mad | 对一个资产号下所有月份的日负荷数据进行整日异常检测和清洗. |
| 4723-4725 | module-level | imports / 常量 / 注释（待补） |
| 4726-4751 | def _assess_data_completeness | 数据完整性评估:检测缺失天数、覆盖率和时间分辨率. |
| 4752-4753 | module-level | imports / 常量 / 注释（待补） |
| 4754-4780 | def _classify_consumer_type | 用电特征自动识别:基于日负荷率和峰谷差率分类. |
| 4781-4782 | module-level | imports / 常量 / 注释（待补） |
| 4783-4799 | def _extreme_day_analysis | 极端日场景:Top-5 高负荷日和低谷日. |
| 4800-4801 | module-level | imports / 常量 / 注释（待补） |
| 4802-4821 | def _analyze_demand_characteristics | 需量特征:年最大需量、削减潜力. |
| 4822-4823 | module-level | imports / 常量 / 注释（待补） |
| 4824-4842 | def _decompose_load_trend | 趋势分析:年增长率. |
| 4843-4845 | module-level | imports / 常量 / 注释（待补） |
| 4846-4869 | def _to_hour | v3.2fix(P-30): 将时段端点统一转为小时数(float)。 |
| 4870-4871 | module-level | imports / 常量 / 注释（待补） |
| 4872-4910 | def _normalize_periods | v3.2fix(P-30/P-32): 时段格式与类型词汇表归一化。 |
| 4911-4912 | module-level | imports / 常量 / 注释（待补） |
| 4913-4928 | def _canon_period_type | v3.2fix(P-32): 把一个时段类型词归一化到 PeriodType 词汇表。 |
| 4929-4930 | module-level | imports / 常量 / 注释（待补） |
| 4931-4941 | def _expand_overnight | (function) |
| 4942-4942 | module-level | imports / 常量 / 注释（待补） |
| 4943-4971 | def _valid_periods | (function) |
| 4972-4972 | module-level | imports / 常量 / 注释（待补） |
| 4973-4974 | def _hour_x | (function) |
| 4975-4975 | module-level | imports / 常量 / 注释（待补） |
| 4976-4982 | def _downsample | 降采样到目标点数,使用整数索引避免浮点开销 |
| 4983-4983 | module-level | imports / 常量 / 注释（待补） |
| 4984-5040 | def _compute_fits | 对负荷矩阵进行多种曲线拟合. |
| 5041-5103 | module-level | imports / 常量 / 注释（待补） |
| 5104-5122 | def _fit_percentile_envelope | 分位数包络法:逐时刻取分位数,构造代表性日曲线. |
| 5123-5124 | module-level | imports / 常量 / 注释（待补） |
| 5125-5182 | def _fit_kmedoids | K-medoids (PAM) 聚类:质心为真实数据点,保留峰谷特征. |
| 5183-5184 | module-level | imports / 常量 / 注释（待补） |
| 5185-5248 | def _fit_gmm | 高斯混合模型 (GMM):EM 算法求解,对角协方差近似. |
| 5249-5250 | module-level | imports / 常量 / 注释（待补） |
| 5251-5287 | def _fit_svd_reconstruct | SVD 分解重构:自动提取数据的主要变异模式. |
| 5288-5289 | module-level | imports / 常量 / 注释（待补） |
| 5290-5304 | def _dtw_distance | 动态时间规整 (DTW) 距离. |
| 5305-5306 | module-level | imports / 常量 / 注释（待补） |
| 5307-5390 | def _fit_ahc_dtw | 凝聚层次聚类 (AHC) + DTW 距离. |
| 5391-5392 | module-level | imports / 常量 / 注释（待补） |
| 5393-5458 | def _fit_dtw_kmedoids | DTW + K-medoids 聚类. |
| 5459-5461 | module-level | imports / 常量 / 注释（待补） |
| 5462-5491 | def _silhouette_score | 轮廓系数:衡量簇内紧密度 vs 簇间分离度.纯 NumPy 实现. |
| 5492-5493 | module-level | imports / 常量 / 注释（待补） |
| 5494-5523 | def _davies_bouldin_index | Davies-Bouldin 指数:衡量簇间相似度.值越小越好.纯 NumPy 实现. |
| 5524-5525 | module-level | imports / 常量 / 注释（待补） |
| 5526-5574 | def _auto_select_k | 自动聚类数选择:扫描 k=2..max_k,根据聚类评价指标选最佳 k. |
| 5575-5576 | module-level | imports / 常量 / 注释（待补） |
| 5577-5718 | def compute_fitted_curves | 统一的拟合曲线计算入口.v2.9 返回 (curves, metadata) 元组. |
| 5719-5720 | module-level | imports / 常量 / 注释（待补） |
| 5721-5731 | def _gmm_component_weights_from_labels | 从 GMM 拟合结果基于最近质心分配计算各分量的权重. |
| 5732-5733 | module-level | imports / 常量 / 注释（待补） |
| 5734-5738 | def parse_title_template | 模板字符串替换,使用一次 str.replace 链式调用 |
| 5739-5739 | module-level | imports / 常量 / 注释（待补） |
| 5740-5750 | def generate_default_title | (function) |
| 5751-5751 | module-level | imports / 常量 / 注释（待补） |
| 5752-5759 | def _clean_fabricated_year | v2.29: 清除pd.to_datetime为无年份日期虚构的0001/1900年份。 |
| 5760-5760 | module-level | imports / 常量 / 注释（待补） |
| 5761-5763 | def generate_filename | (function) |
| 5764-5764 | module-level | imports / 常量 / 注释（待补） |
| 5765-5773 | def _normalize_asset | (function) |
| 5774-5778 | module-level | imports / 常量 / 注释（待补） |
| 5779-5818 | def _parse_date_flexible | (function) |
| 5819-5820 | module-level | imports / 常量 / 注释（待补） |
| 5821-5841 | def _get_day_type | (function) |
| 5842-5842 | module-level | imports / 常量 / 注释（待补） |
| 5843-5844 | def invalidate_day_type_cache | (function) |
| 5845-5845 | module-level | imports / 常量 / 注释（待补） |
| 5846-5874 | def _normalize_time_column_name | v2.23: 增强列名识别------补全X点Y分/HH:MM:SS/T槽位等格式 |
| 5875-5877 | module-level | imports / 常量 / 注释（待补） |
| 5878-5917 | def _detect_accumulated_pattern_core | v2.28fix: 累计示数检测公共核心——两版引擎共享,消除重复代码. |
| 5918-5918 | module-level | imports / 常量 / 注释（待补） |
| 5919-5941 | def _detect_accumulated_pattern | v2.28: 累计示数检测(pro引擎) - 基于单调性+量级+阶梯特征三因子综合判断. |
| 5942-5943 | module-level | imports / 常量 / 注释（待补） |
| 5944-5968 | def _detect_accumulated_pattern_basic | 基础模式累计示数检测 - 保留旧版简洁风格,修复关键词+三因子判断. |
| 5969-5971 | module-level | imports / 常量 / 注释（待补） |
| 5972-6088 | def analyze_load_fingerprint | v2.28: 分析负荷曲线的运行模式指纹. |
| 6089-6091 | module-level | imports / 常量 / 注释（待补） |
| 6092-6215 | def _convert_accumulated_to_power | (function) |
| 6216-6216 | module-level | imports / 常量 / 注释（待补） |
| 6217-6262 | def _parse_long_to_standard | (function) |
| 6263-6263 | module-level | imports / 常量 / 注释（待补） |
| 6264-6288 | def _audit_dropped_rows | 将无效行记录到审计日志文件(默认最多输出前5条). |
| 6289-6297 | module-level | imports / 常量 / 注释（待补） |
| 6298-6320 | def _detect_csv_delimiter | v2.15: 先用检测到的编码打开文件,避免硬编码 utf-8-sig 导致非 UTF-8 文件读乱码. |
| 6321-6324 | module-level | imports / 常量 / 注释（待补） |
| 6325-6382 | def _detect_enc | 检测文件编码,缓存结果(含 mtime 校验) |
| 6383-6383 | module-level | imports / 常量 / 注释（待补） |
| 6384-6392 | def _cache_enc_result | 缓存编码检测结果,FIFO 驱逐最旧条目(容量上限 200).v2.23: 加锁. |
| 6393-6393 | module-level | imports / 常量 / 注释（待补） |
| 6394-6421 | def _get_excel_engine | 返回可用的 Excel 读取引擎。优先 calamine（原生支持 xls/xlsx/xlsb/ods 且最快）。 |
| 6422-6433 | def _safe_read_excel | 安全的Excel读取,自动选择可用引擎 |
| 6434-6434 | module-level | imports / 常量 / 注释（待补） |
| 6435-6446 | def _safe_excel_sheets | 安全的Excel sheet列表获取 |
| 6447-6447 | module-level | imports / 常量 / 注释（待补） |
| 6448-6483 | def get_columns_fast | (function) |
| 6484-6484 | module-level | imports / 常量 / 注释（待补） |
| 6485-6634 | def _read_file_full | (function) |
| 6635-6635 | module-level | imports / 常量 / 注释（待补） |
| 6636-6657 | def _finalize_df_columns | 统一处理 DataFrame 列名去重和字符串清理,消除重复代码. |
| 6658-6658 | module-level | imports / 常量 / 注释（待补） |
| 6659-6672 | def _read_excel_full | 一次性读取 Excel 文件的回退方法 |
| 6673-6673 | module-level | imports / 常量 / 注释（待补） |
| 6674-6727 | def _read_excel_chunked | 使用 openpyxl 只读模式分块读取大型 Excel 文件,避免内存溢出 |
| 6728-6728 | module-level | imports / 常量 / 注释（待补） |
| 6729-6742 | def _get_available_memory | 获取系统可用内存(字节),若失败返回0.带5秒缓存避免频繁系统调用. |
| 6743-6743 | module-level | imports / 常量 / 注释（待补） |
| 6744-6778 | def _to_dt | (function) |
| 6779-6779 | module-level | imports / 常量 / 注释（待补） |
| 6780-6793 | def _valid_time_cols | (function) |
| 6794-6802 | module-level | imports / 常量 / 注释（待补） |
| 6803-6887 | def _detect_wide_matrix | (function) |
| 6888-6888 | module-level | imports / 常量 / 注释（待补） |
| 6889-6924 | def _detect_transposed_wide | (function) |
| 6925-6925 | module-level | imports / 常量 / 注释（待补） |
| 6926-6962 | def _wide_row_accumulated_to_power | (function) |
| 6963-6965 | module-level | imports / 常量 / 注释（待补） |
| 6966-7006 | def _looks_like_date | 判断字符串是否像日期.支持常见日期/日期时间格式. |
| 7007-7009 | module-level | imports / 常量 / 注释（待补） |
| 7010-7046 | def _classify_check_accumulated | 检测宽表数据是否为累计示数.返回 True/False,同时设置 result['format_type']. |
| 7047-7048 | module-level | imports / 常量 / 注释（待补） |
| 7049-7151 | def _smart_classify_columns | v2.16: 智能列分类 - 根据 ANALYSIS_ENGINE_MODE 路由到基础或专业算法. |
| 7152-7152 | module-level | imports / 常量 / 注释（待补） |
| 7153-7179 | def _detect_file_format_type | (function) |
| 7180-7181 | module-level | imports / 常量 / 注释（待补） |
| 7182-7260 | def _smart_classify_columns_basic | 基础模式列分类 - 保留旧版简洁关键词集,修复 accumulated_kw 冲突. |
| 7261-7263 | module-level | imports / 常量 / 注释（待补） |
| 7264-7281 | def _validate_periods_schema | (function) |
| 7282-7282 | module-level | imports / 常量 / 注释（待补） |
| 7283-7304 | def _validate_config_schema | (function) |
| 7305-7305 | module-level | imports / 常量 / 注释（待补） |
| 7306-8115 | class Config | (class) |
| 8116-8118 | module-level | imports / 常量 / 注释（待补） |
| 8119-8130 | def _extract_asset_from_name | (function) |
| 8131-8131 | module-level | imports / 常量 / 注释（待补） |
| 8132-8145 | def _parse_file_meta_worker | (function) |
| 8146-8146 | module-level | imports / 常量 / 注释（待补） |
| 8147-8214 | def _scan_wide_chunk | (function) |
| 8215-8215 | module-level | imports / 常量 / 注释（待补） |
| 8216-8264 | def _scan_long_chunk | (function) |
| 8265-8265 | module-level | imports / 常量 / 注释（待补） |
| 8266-8275 | def _mapping_is_long_shape | 判断 accumulated 映射的实际结构是长表还是宽表。 |
| 8276-8277 | module-level | imports / 常量 / 注释（待补） |
| 8278-8365 | def _scan_file_worker | (function) |
| 8366-8366 | module-level | imports / 常量 / 注释（待补） |
| 8367-8386 | def _normalize_mapping | (function) |
| 8387-8389 | module-level | imports / 常量 / 注释（待补） |
| 8390-8403 | class ProcessingSignals | (class) |
| 8404-8406 | module-level | imports / 常量 / 注释（待补） |
| 8407-8431 | class ColumnRefreshTask | (class) |
| 8432-8433 | module-level | imports / 常量 / 注释（待补） |
| 8434-8464 | class HealthScoreTask | v2.15: 异步计算单个文件的数据健康评分,避免主线程阻塞. |
| 8465-8468 | module-level | imports / 常量 / 注释（待补） |
| 8469-8494 | class GroupSummary | (class) |
| 8495-8495 | module-level | imports / 常量 / 注释（待补） |
| 8496-8813 | class DataProvider | (class) |
| 8814-8816 | module-level | imports / 常量 / 注释（待补） |
| 8817-8819 | def _grade_color | 健康评分等级 -> CSS 颜色 |
| 8820-8821 | module-level | imports / 常量 / 注释（待补） |
| 8822-8887 | class CircularProgressBar | (class) |
| 8888-8888 | module-level | imports / 常量 / 注释（待补） |
| 8889-8919 | class LogHighlighter | (class) |
| 8920-8920 | module-level | imports / 常量 / 注释（待补） |
| 8921-9095 | class FileListWidget | (class) |
| 9096-9096 | module-level | imports / 常量 / 注释（待补） |
| 9097-9148 | class DropOverlay | (class) |
| 9149-9158 | module-level | imports / 常量 / 注释（待补） |
| 9159-9209 | def _calc_sliding_window_demand | 计算滑动窗口需量.在 window_minutes 宽度滑动窗口内取平均功率, |
| 9210-9212 | module-level | imports / 常量 / 注释（待补） |
| 9213-9531 | def _draw_curves_core | (function) |
| 9532-9534 | module-level | imports / 常量 / 注释（待补） |
| 9535-9591 | def _plot_curves | (function) |
| 9592-9594 | module-level | imports / 常量 / 注释（待补） |
| 9595-9616 | def _compute_time_dt | v2.9a: 统一的时间步长计算,供所有空间计算函数共用. |
| 9617-9670 | def _segment_periods | v2.27fix: 将时段列表合并为连续的充/放电段. 从备份恢复. |
| 9671-9676 | module-level | imports / 常量 / 注释（待补） |
| 9677-9687 | def calc_capacity_for_days | 满充满放——挑target_days个最好的天,容量=升序[总数-target_days] |
| 9688-9689 | module-level | imports / 常量 / 注释（待补） |
| 9690-9693 | def calc_days_for_capacity | 计算满足指定容量的天数 |
| 9694-9695 | module-level | imports / 常量 / 注释（待补） |
| 9696-9719 | def segment_weights | 段内各采样点的梯形积分权重（小时）。 |
| 9720-9720 | module-level | imports / 常量 / 注释（待补） |
| 9721-9725 | def segment_indices | 时段在采样点数组中的切片区间 [left, right)。 |
| 9726-9726 | module-level | imports / 常量 / 注释（待补） |
| 9727-9874 | def compute_segmented_spaces | v3.2fix: 分充放时段计算每日能量空间. |
| 9875-9877 | module-level | imports / 常量 / 注释（待补） |
| 9878-9966 | class PeriodEditDialog | (class) |
| 9967-9968 | module-level | imports / 常量 / 注释（待补） |
| 9969-10470 | class GroupPeriodEditDialog | (class) |
| 10471-10472 | module-level | imports / 常量 / 注释（待补） |
| 10473-10610 | class ProvinceStrategyEditDialog | (class) |
| 10611-10612 | module-level | imports / 常量 / 注释（待补） |
| 10613-10898 | class ChargeDischargeManagerDialog | (class) |
| 10899-10906 | module-level | imports / 常量 / 注释（待补） |
| 10907-11073 | class ColumnTypeHeader | 自定义QHeaderView:列头显示类型标签+支持Shift选择宽表范围. |
| 11074-11075 | module-level | imports / 常量 / 注释（待补） |
| 11076-11400 | class DataPreviewDialog | v2.28: 数据预览——支持可视化列选择(长表)和宽表范围划定. |
| 11401-11402 | module-level | imports / 常量 / 注释（待补） |
| 11403-12426 | class MappingDialog | (class) |
| 12427-12435 | module-level | imports / 常量 / 注释（待补） |
| 12436-12663 | class _GroupTreeController | (class) |
| 12664-12666 | module-level | imports / 常量 / 注释（待补） |
| 12667-12755 | class _PerGroupSettings | (class) |
| 12756-12762 | module-level | imports / 常量 / 注释（待补） |
| 12763-12823 | def _bind_performance_cores | 将进程绑定到性能核心(P-cores),排除能效核心(E-cores). |
| 12824-12906 | def _win_boost_process_performance | Windows 强制性能增强: 提升进程优先级 + 禁用功率节流. |
| 12907-12926 | module-level | imports / 常量 / 注释（待补） |
| 12927-13006 | def _detect_discrete_gpu | 检测系统是否拥有独立显卡. |
| 13007-13008 | module-level | imports / 常量 / 注释（待补） |
| 13009-13131 | def _enable_discrete_gpu_rendering | 如果检测到独立显卡,强制程序优先使用独显进行渲染. |
| 13132-13133 | module-level | imports / 常量 / 注释（待补） |
| 13134-13147 | def _init_render_worker | 进程池初始化器:Windows性能增强 + numpy线程控制 + 设置非交互式后端. |
| 13148-13148 | module-level | imports / 常量 / 注释（待补） |
| 13149-13210 | def _process_render_in_subprocess | 子进程渲染函数,含错误恢复和资源复用. v2.28: 直接接受numpy数组(跳过tolist往返). |
| 13211-13211 | module-level | imports / 常量 / 注释（待补） |
| 13212-13630 | class _PreviewRenderScheduler | (class) |
| 13631-13633 | module-level | imports / 常量 / 注释（待补） |
| 13634-13717 | class PVFeedbackDialog | (class) |
| 13718-13720 | module-level | imports / 常量 / 注释（待补） |
| 13721-13823 | class ProfessionalModeDialog | (class) |
| 13824-13826 | module-level | imports / 常量 / 注释（待补） |
| 13827-14031 | class SimulationConfigDialog | (class) |
| 14032-14034 | module-level | imports / 常量 / 注释（待补） |
| 14035-14165 | class PVMonthMatchDialog | 光伏发电量月份匹配——左侧客供负荷月份，右侧光伏数据月份，用户手动匹配或自动匹配. |
| 14166-14168 | module-level | imports / 常量 / 注释（待补） |
| 14169-14179 | def _safe_step_label | v3.2.2fix: 安全的步骤标签更新。 |
| 14180-14181 | module-level | imports / 常量 / 注释（待补） |
| 14182-18850 | class ProfessionalWindow | (class) |
| 18851-18852 | module-level | imports / 常量 / 注释（待补） |
| 18853-18965 | def resample_load_data | 负荷数据精度转换:将任意精度数据转换为目标精度. |
| 18966-18967 | module-level | imports / 常量 / 注释（待补） |
| 18968-18979 | def _date_has_year | v2.29: 检测日期字符串是否含年份信息。 |
| 18980-18980 | module-level | imports / 常量 / 注释（待补） |
| 18981-18985 | def _extract_year | v2.29: 从日期字符串提取4位年份,失败返回0。 |
| 18986-18986 | module-level | imports / 常量 / 注释（待补） |
| 18987-19007 | def _patch_date_year | v2.29: 给无年份的日期标签补年份。 |
| 19008-19008 | module-level | imports / 常量 / 注释（待补） |
| 19009-19019 | def _infer_data_resolution | 推断数据精度(分钟). |
| 19020-19025 | module-level | imports / 常量 / 注释（待补） |
| 19026-19106 | def _load_raw_for_fusion | v2.29: 为曲线融合直接加载源B全量数据,不依赖GroupSummary/month_str匹配。 |
| 19107-19107 | module-level | imports / 常量 / 注释（待补） |
| 19108-19130 | def _slice_to_month | v2.29: 从融合数据中切片出指定月份的行。 |
| 19131-19131 | module-level | imports / 常量 / 注释（待补） |
| 19132-19180 | def fuse_load_curves | 融合两组负荷曲线. |
| 19181-19189 | module-level | imports / 常量 / 注释（待补） |
| 19190-19224 | class _ExportVectorWorker | 后台工作器:矢量图导出,避免阻塞 GUI(使用线程池执行) |
| 19225-19226 | module-level | imports / 常量 / 注释（待补） |
| 19227-22298 | class PreviewDialog | 负荷曲线预览与设置对话框. |
| 22299-22301 | module-level | imports / 常量 / 注释（待补） |
| 22302-22915 | class ExportConfirmDialog | (class) |
| 22916-22918 | module-level | imports / 常量 / 注释（待补） |
| 22919-22922 | class UIState | (class) |
| 22923-23192 | module-level | imports / 常量 / 注释（待补） |
| 23193-23324 | def _generate_load_profile | v3.0: 三层叠加负荷模拟引擎（从备份程序 v2.29+ 回填，修复 v3.2 的特性丢失）。 |
| 23325-23326 | module-level | imports / 常量 / 注释（待补） |
| 23327-23344 | def simulate_to_csv | v3.0: 执行模拟并导出为标准宽表CSV（从备份程序回填）。 |
| 23345-23346 | module-level | imports / 常量 / 注释（待补） |
| 23347-23487 | def generate_load_profile | v2.29: 参数化生成全年15分钟精度人工负荷曲线。 |
| 23488-23489 | module-level | imports / 常量 / 注释（待补） |
| 23490-23510 | def _add_pv_to_load | v2.29: 叠加简化光伏出力到负荷曲线上。 |
| 23511-23512 | module-level | imports / 常量 / 注释（待补） |
| 23513-23550 | def extract_load_features | v2.29: 从已有负荷数据提取特征参数(用于填充模拟配置)。 |
| 23551-23558 | module-level | imports / 常量 / 注释（待补） |
| 23559-24340 | class LoadSimulationDialog | 负荷模拟对话框——输入行业/电量参数,生成模拟负荷曲线. |
| 24341-24344 | module-level | imports / 常量 / 注释（待补） |
| 24345-26996 | class MainWindow | 主窗口:文件管理、批量生成、进度监控. |
| 26997-26999 | module-level | imports / 常量 / 注释（待补） |
| 27000-27562 | class ProcessingThread | 后台处理线程,信号安全地向主线程传递进度 |
| 27563-27568 | module-level | imports / 常量 / 注释（待补） |
| 27569-27585 | class _ManagedProcessPool | 托管进程池上下文管理器,支持取消信号. |
| 27586-27587 | module-level | imports / 常量 / 注释（待补） |
| 27588-27632 | def _plot_single_worker | (function) |
| 27633-27633 | module-level | imports / 常量 / 注释（待补） |
| 27634-27690 | def _execute_plot_tasks | 执行绘图任务.使用 max_tasks_per_child 防止子进程内存泄漏,增加超时和优雅关闭. |
| 27691-27691 | module-level | imports / 常量 / 注释（待补） |
| 27692-27696 | def _process_plot_wrapper | 子进程入口,将参数展开调用 _plot_single_worker |
| 27697-27705 | module-level | imports / 常量 / 注释（待补） |
| 27706-27945 | class MappingProgressTransition | v2.28重设计: 三段式过渡——渐黑→环构建→进度填充→消散. |
| 27946-27947 | module-level | imports / 常量 / 注释（待补） |
| 27948-28114 | class BlueprintTransition | v2.28: build(2.5s)->pause(2.0s)->fade(0.5s). |
| 28115-28116 | module-level | imports / 常量 / 注释（待补） |
| 28117-29002 | class SplashAnimation | v2.28: GPU加速——QOpenGLWidget + paintGL, Direct3D硬件渲染. |
| 29003-29005 | module-level | imports / 常量 / 注释（待补） |
| 29006-29012 | class TourStep | (class) |
| 29013-29013 | module-level | imports / 常量 / 注释（待补） |
| 29014-29300 | class TourOverlay | (class) |
| 29301-29305 | module-level | imports / 常量 / 注释（待补） |
| 29306-29321 | def show_tour_guide | (function) |
| 29322-29322 | module-level | imports / 常量 / 注释（待补） |
| 29323-29326 | def _release_tour_lock | (function) |
| 29327-29329 | module-level | imports / 常量 / 注释（待补） |
| 29330-29331 | def apply_global_stylesheet | (function) |
| 29332-29334 | module-level | imports / 常量 / 注释（待补） |
| 29335-29363 | def _cleanup_orphan_tempfiles | v2.27: 清理上次崩溃残留的 loadcurve_* 临时文件. |
| 29364-29365 | module-level | imports / 常量 / 注释（待补） |
| 29366-29380 | def _setup_windows_environment | v2.28fix: Windows环境初始化(定时器精度+性能增强). |
| 29381-29382 | module-level | imports / 常量 / 注释（待补） |
| 29383-29394 | def _setup_stderr_redirect | v3.2fix: stderr重定向到文件,用于捕获numpy子进程错误. 保存原始句柄以便恢复. |
| 29395-29396 | module-level | imports / 常量 / 注释（待补） |
| 29397-29600 | def main | (function) |
| 29601-29601 | module-level | imports / 常量 / 注释（待补） |
| 29602-29618 | def _show_welcome_if_needed | (function) |
| 29619-29623 | module-level | imports / 常量 / 注释（待补） |
| 29624-29629 | def _add_prophet_model | (function) |
| 29630-29630 | module-level | imports / 常量 / 注释（待补） |
| 29631-29636 | def _add_xgboost_model | (function) |
| 29637-29784 | module-level | imports / 常量 / 注释（待补） |
| 29785-29834 | def save_project | 保存完整项目状态为 .hproj JSON 文件.包含文件列表、映射、倍率、策略、输出设置等. |
| 29835-29836 | module-level | imports / 常量 / 注释（待补） |
| 29837-29902 | def load_project | 从 .hproj JSON 文件恢复完整项目状态. |
| 29903-29904 | module-level | imports / 常量 / 注释（待补） |
| 29905-30199 | def generate_html_report | 生成专业 HTML 方案报告(含封面、负荷分析、储能方案、经济指标、风险分析). |
| 30200-30201 | module-level | imports / 常量 / 注释（待补） |
| 30202-30207 | def _pct | 安全百分比计算 |
| 30208-30209 | module-level | imports / 常量 / 注释（待补） |
| 30210-30227 | def run_sensitivity_analysis | 敏感性分析:扫描关键参数,返回影响矩阵. |
| 30228-30229 | module-level | imports / 常量 / 注释（待补） |
| 30230-30338 | def run_monte_carlo | v2.17: Monte Carlo 风险分析 - 支持取消事件和进度回调. |
| 30339-30340 | module-level | imports / 常量 / 注释（待补） |
| 30341-30414 | def simulate_daily_dispatch | v2.16: 逐日充放电调度仿真 - 含 SOC 上下限保护 + 变压器负载校验. |
| 30415-30420 | module-level | imports / 常量 / 注释（待补） |
| 30421-30506 | def simulate_pv_profile | v2.19: DEPRECATED - 请使用 calc_pv_hourly_output() 替代.保留向后兼容. |
| 30507-30508 | module-level | imports / 常量 / 注释（待补） |
| 30509-30552 | def _simulate_pv_pvgis | v2.17: 通过 PVGIS API 获取真实逐时太阳辐射并计算光伏功率. |
| 30553-30554 | module-level | imports / 常量 / 注释（待补） |
| 30555-30559 | def compute_net_load | v2.17: 计算净负荷 = 原始负荷 - 光伏发电. |
| 30560-30568 | module-level | imports / 常量 / 注释（待补） |
| 30569-30685 | class SchemeComparisonDialog | v2.25: 多方案并排对比--两组储能配置的逐项PK. |
| 30686-30687 | module-level | imports / 常量 / 注释（待补） |
| 30688-30825 | class ScenarioComparisonDialog | 场景对比对话框:并行评估 2~3 组储能配置方案,自动推荐最优. |
| 30826-30827 | module-level | imports / 常量 / 注释（待补） |
| 30828-30918 | class SensitivitySliderPanel | 敏感性分析滑块面板:拖动滑块实时更新 IRR 等经济指标. |
| 30919-30921 | module-level | imports / 常量 / 注释（待补） |
| 30922-31036 | def _compute_data_health_score | 计算单个负荷数据源的健康评分(0~100 -> A~F),含行业基准参照. |
| 31037-31038 | module-level | imports / 常量 / 注释（待补） |
| 31039-31087 | def _recommend_display_params | 根据负荷数据特征推荐最优显示参数. |
| 31088-31135 | module-level | imports / 常量 / 注释（待补） |
| 31136-31551 | class EnergyStorageEngineer | 顶级储能工程师:从负荷数据到储能方案的全自动推理流水线. |
| 31552-31558 | module-level | imports / 常量 / 注释（待补） |
| 31559-31581 | class DataBus | 单一事件总线。任何模块产生/修改数据后发布事件,订阅者自动响应。 |
| 31582-31587 | module-level | imports / 常量 / 注释（待补） |
| 31588-31653 | class FinanceEngine | 统一财务引擎。所有模块通过此类计算NPV/IRR/回收期,确保一致。 |
| 31654-31655 | module-level | imports / 常量 / 注释（待补） |
| 31656-31668 | def calc_npv | 净现值(考虑容量衰减). v2.27fix: NaN/Inf 输入防护. |
| 31669-31670 | module-level | imports / 常量 / 注释（待补） |
| 31671-31732 | def calc_irr | Newton-Raphson 法计算 IRR(%). |
| 31733-31734 | module-level | imports / 常量 / 注释（待补） |
| 31735-31755 | def calc_lcos | 平准化储能成本 LCOS (元/kWh). |
| 31756-31761 | module-level | imports / 常量 / 注释（待补） |
| 31762-31833 | def scan_capacity | 容量扫描:遍历放电时长,评估经济性. |
| 31834-31835 | module-level | imports / 常量 / 注释（待补） |
| 31836-31848 | def scan_capacity_multi_scenario | 多场景容量扫描(保守/中等/先进 x 手动). |
| 31849-31850 | module-level | imports / 常量 / 注释（待补） |
| 31851-31871 | def sensitivity_analysis | 单参数敏感性分析. |
| 31872-31911 | module-level | imports / 常量 / 注释（待补） |
| 31912-31960 | class ReportEngine | 统一报告引擎。输入ctx字典 → 输出格式化的文本/HTML/Markdown报告。 |
| 31961-31967 | module-level | imports / 常量 / 注释（待补） |
| 31968-32179 | class StorageOptimizer | 扫参网格+MILP/贪心调度 → 四目标最优对比。 |
| 32180-32181 | module-level | imports / 常量 / 注释（待补） |
| 32182-32230 | def show_optimize_dialog | v3.2: 四目标优化对比——支持单设备/多设备模式。 |
| 32231-32233 | module-level | imports / 常量 / 注释（待补） |
| 32234-32539 | class LoadSimDialog | v2.32: 负荷模拟——行业模板+滑杆+精确输入+实时预览+指纹匹配。 |
| 32540-32546 | module-level | imports / 常量 / 注释（待补） |
| 32547-32669 | class ParkSimDialog | 园区模拟——多个资产独立配置后加总生成总负荷。 |
| 32670-32671 | module-level | imports / 常量 / 注释（待补） |
| 32672-32699 | class WorkflowOrchestrator | 协调可视化/仿真/决策三引擎。订阅DataBus,自动触发响应动作。 |
| 32700-32713 | module-level | imports / 常量 / 注释（待补） |
| 32714-32761 | def match_fingerprint_to_industry | v2.32: 从指纹标签匹配最可能的行业模板。返回(industry_name, confidence)。 |
| 32762-32768 | module-level | imports / 常量 / 注释（待补） |
| 32769-32775 | class MilpDevice | 储能设备参数. |
| 32776-32778 | module-level | imports / 常量 / 注释（待补） |
| 32779-32800 | class MilpConfig | MILP 规划配置. |
| 32801-32803 | module-level | imports / 常量 / 注释（待补） |
| 32804-32817 | class MilpResult | MILP 求解结果. |
| 32818-32819 | module-level | imports / 常量 / 注释（待补） |
| 32820-32830 | def _no_storage_benefit | 无储能基准收益: 卖电-买电-需量费. |
| 32831-32832 | module-level | imports / 常量 / 注释（待补） |
| 32833-32837 | def _safe_soc_normalize | 安全归一化SOC: capacity>0时除以容量, 否则返回零数组. |
| 32838-32839 | module-level | imports / 常量 / 注释（待补） |
| 32840-33001 | def solve_milp_capacity | MILP 8760h 全局最优容量规划. |
| 33002-33003 | module-level | imports / 常量 / 注释（待补） |
| 33004-33135 | def bridge_ultra_to_milp | 将 Ultra 月度负荷数据桥接为 MILP 要求的 8760h DataFrame. |
| 33136-33140 | module-level | imports / 常量 / 注释（待补） |
| 33141-33171 | def profile_ultra | 性能分析: cProfile全链路 → 输出top30瓶颈到 ultra_profile.txt. |
| 33172-33176 | module-level | imports / 常量 / 注释（待补） |
| 33177-33178 | class _ModuleShim | (class) |
| 33179-33207 | module-level | imports / 常量 / 注释（待补） |
| 33208-33235 | def load_array_to_series | 将 numpy 二维负荷数组转换为 pandas DatetimeIndex Series. |
| 33236-33237 | module-level | imports / 常量 / 注释（待补） |
| 33238-33271 | def load_dict_to_series | 将 monthly_data 字典转换为连续的 pandas Series. |
| 33272-33273 | module-level | imports / 常量 / 注释（待补） |
| 33274-33319 | def periods_to_price_series | 将时段策略转换为价格序列. |
| 33320-33325 | module-level | imports / 常量 / 注释（待补） |
| 33326-33333 | class DemandReport | 需量分析报告(用户工具可消费格式). |
| 33334-33336 | module-level | imports / 常量 / 注释（待补） |
| 33337-33347 | class ScheduleReport | 储能调度报告(用户工具可消费格式). |
| 33348-33350 | module-level | imports / 常量 / 注释（待补） |
| 33351-33358 | class CapacityReport | 容量规划报告(用户工具可消费格式). |
| 33359-33362 | module-level | imports / 常量 / 注释（待补） |
| 33363-33366 | def _parse_time_min | 将时间字符串转为从 00:00 开始的分钟数. |
| 33367-33382 | module-level | imports / 常量 / 注释（待补） |
| 33383-33388 | class DemandConfig | 需量计算配置. |
| 33389-33391 | module-level | imports / 常量 / 注释（待补） |
| 33392-33399 | class DemandResult | 需量计算结果. |
| 33400-33401 | module-level | imports / 常量 / 注释（待补） |
| 33402-33404 | def calc_fixed_window | 固定不重叠窗口平均功率. |
| 33405-33406 | module-level | imports / 常量 / 注释（待补） |
| 33407-33425 | def calc_sliding_window | 滑动窗口平均功率. |
| 33426-33427 | module-level | imports / 常量 / 注释（待补） |
| 33428-33482 | def calc_demand | 计算最大需量. |
| 33483-33484 | module-level | imports / 常量 / 注释（待补） |
| 33485-33496 | def calc_demand_charge | 计算需量电费. |
| 33497-33498 | module-level | imports / 常量 / 注释（待补） |
| 33499-33514 | def compare_windows | 对比固定窗口 vs 滑动窗口的最大需量. |
| 33515-33516 | module-level | imports / 常量 / 注释（待补） |
| 33517-33539 | def analyze_from_series | 一站式需量分析:从功率序列到完整报告. |
| 33540-33563 | module-level | imports / 常量 / 注释（待补） |
| 33564-33572 | class BESSParams | 储能系统参数. |
| 33573-33575 | module-level | imports / 常量 / 注释（待补） |
| 33576-33586 | class DispatchInput | 调度优化输入. |
| 33587-33589 | module-level | imports / 常量 / 注释（待补） |
| 33590-33601 | class DispatchResult | 调度优化输出. |
| 33602-33603 | module-level | imports / 常量 / 注释（待补） |
| 33604-33695 | def solve_user_side_bess | 求解用户侧储能最优调度. |
| 33696-33697 | module-level | imports / 常量 / 注释（待补） |
| 33698-33745 | def solve_bess_arbitrage | 求解单市场储能套利. |
| 33746-33747 | module-level | imports / 常量 / 注释（待补） |
| 33748-33774 | def _validate | 输入校验.v2.15: 增加 NaN/Inf 检查,防止非法值传入 PuLP 求解器. |
| 33775-33802 | module-level | imports / 常量 / 注释（待补） |
| 33803-33807 | class CostScenario | (class) |
| 33808-33810 | module-level | imports / 常量 / 注释（待补） |
| 33811-33848 | class NRELCostData | NREL ATB 2024 储能成本数据(美元,需按汇率换算). |
| 33849-33855 | module-level | imports / 常量 / 注释（待补） |
| 33856-33870 | class ITCConfig | IRA §48E 投资税收抵免配置. |
| 33871-33877 | module-level | imports / 常量 / 注释（待补） |
| 33878-33892 | class CapacityPlan | 容量规划结果. |
| 33893-33895 | module-level | imports / 常量 / 注释（待补） |
| 33896-33911 | class InvestmentParams | 投资参数(双模式). |
| 33912-33920 | module-level | imports / 常量 / 注释（待补） |
| 33921-33930 | def get_nrel_costs | 获取 NREL ATB 2024 成本数据(人民币). |
| 33931-33932 | module-level | imports / 常量 / 注释（待补） |
| 33933-33943 | def resolve_investment_params | 解析投资参数,返回实际使用的 (capex_per_kwh, capex_per_kw, fixed_om, variable_om). |
| 33944-33945 | module-level | imports / 常量 / 注释（待补） |
| 33946-33964 | def get_nrel_cost_summary | 获取 NREL 成本数据摘要(供 UI 展示). |
| 33965-33970 | module-level | imports / 常量 / 注释（待补） |
| 33971-33980 | def calc_investment | 计算总投资(含可选 ITC 抵扣). |
| 33981-33982 | module-level | imports / 常量 / 注释（待补） |
| 33983-33987 | def calc_simple_payback | 简单回收期 (年). |
| 33988-33989 | module-level | imports / 常量 / 注释（待补） |
| 33990-34008 | class DemandCompareResult | 两套需量算法的对比结果. |
| 34009-34010 | module-level | imports / 常量 / 注释（待补） |
| 34011-34099 | def compare_demand | 对比原有算法和 ele-trading 算法的需量计算结果. |
| 34100-34101 | module-level | imports / 常量 / 注释（待补） |
| 34102-34119 | def format_demand_comparison | 格式化需量对比报告. |
| 34120-34126 | module-level | imports / 常量 / 注释（待补） |
| 34127-34134 | class CycleReport | 电池循环报告. |
| 34135-34136 | module-level | imports / 常量 / 注释（待补） |
| 34137-34218 | def analyze_battery_cycles | 分析电池 SOC 曲线的循环特性. |
| 34219-34220 | module-level | imports / 常量 / 注释（待补） |
| 34221-34234 | def format_cycle_report | 格式化循环报告. |
| 34235-34240 | module-level | imports / 常量 / 注释（待补） |
| 34241-34372 | def greedy_dispatch_annual | v2.19 SSS: 纯Python贪心调度引擎 - 逐时遍历,新能源优先. |
| 34373-34375 | module-level | imports / 常量 / 注释（待补） |
| 34376-34560 | def optimal_dispatch_lp | v3.2.10: 全局最优储能调度 (MILP, scipy.optimize.milp / HiGHS). |
| 34561-34566 | module-level | imports / 常量 / 注释（待补） |
| 34567-34579 | def _infer_dt_minutes | 推断时间步长(分钟). |
| 34580-34581 | module-level | imports / 常量 / 注释（待补） |
| 34582-34593 | def _parse_min_stl | Settlement模块内部时间解析 - 仅支持HH:MM格式. |
| 34594-34608 | module-level | imports / 常量 / 注释（待补） |
| 34609-34619 | class SettlementPeriod | 单周期结算结果. |
| 34620-34628 | module-level | imports / 常量 / 注释（待补） |
| 34629-34637 | class ForecastConfig | 预测配置. |
| 34638-34640 | module-level | imports / 常量 / 注释（待补） |
| 34641-34712 | class ForecastResult | 预测结果——完整版. |
| 34713-34714 | module-level | imports / 常量 / 注释（待补） |
| 34715-35070 | class ForecastEngine | 多模型竞赛预测引擎: Holt-Winters / SARIMA / 朴素 / 分解 / 集成. |
| 35071-35078 | module-level | imports / 常量 / 注释（待补） |
| 35079-35093 | class MPCConfig | MPC 控制配置. |
| 35094-35096 | module-level | imports / 常量 / 注释（待补） |
| 35097-35106 | class MPCStep | 单步MPC决策. |
| 35107-35109 | module-level | imports / 常量 / 注释（待补） |
| 35110-35118 | class MPCResult | MPC 优化结果. |
| 35119-35120 | module-level | imports / 常量 / 注释（待补） |
| 35121-35262 | class MPCController | MPC 滚动优化控制器: 预测→贪心优化→执行→反馈. |
| 35263-35264 | module-level | imports / 常量 / 注释（待补） |
| 35265-35273 | class AnnualSettlement | 年度结算汇总. |
| 35274-35275 | module-level | imports / 常量 / 注释（待补） |
| 35276-35279 | def calc_demand_saving | 计算需量电费节省. |
| 35280-35281 | module-level | imports / 常量 / 注释（待补） |
| 35282-35284 | def calc_energy_saving | 计算电度电费节省. |
| 35285-35286 | module-level | imports / 常量 / 注释（待补） |
| 35287-35322 | def calc_monthly_settlement | 计算单月结算.v2.19: 移除硬编码30%,改用参数化+峰谷价差推算. |
| 35323-35324 | module-level | imports / 常量 / 注释（待补） |
| 35325-35349 | def calc_payback_timeline | 计算投资回收时间线. |
| 35350-35382 | module-level | imports / 常量 / 注释（待补） |
| 35383-35384 | def _get_bess_setting | (function) |
| 35385-35386 | module-level | imports / 常量 / 注释（待补） |
| 35387-35388 | def _set_bess_setting | (function) |
| 35389-35390 | module-level | imports / 常量 / 注释（待补） |
| 35391-35417 | def _extract_load_data | 从 MainWindow/ProfessionalWindow 提取负荷数据. |
| 35418-35419 | module-level | imports / 常量 / 注释（待补） |
| 35420-35451 | def _run_demand_analysis | 需量分析:从已加载数据计算最大需量+电费. |
| 35452-35453 | module-level | imports / 常量 / 注释（待补） |
| 35454-35487 | def _run_bess_scheduler | 储能调度:PuLP 线性规划求解最优充放电. |
| 35488-35489 | module-level | imports / 常量 / 注释（待补） |
| 35490-35519 | def _run_capacity_planner | 容量规划:扫描+IRR+LCOS. |
| 35520-35521 | module-level | imports / 常量 / 注释（待补） |
| 35522-35529 | def _show_algorithm_comparison | 展示原有算法 vs ele-trading 需量计算对比. |
| 35530-35530 | module-level | imports / 常量 / 注释（待补） |
| 35531-35552 | def _show_cycle_analysis | 展示电池循环寿命分析. |
| 35553-35556 | module-level | imports / 常量 / 注释（待补） |
| 35557-35591 | def _patched_main_init | (function) |
| 35592-35598 | module-level | imports / 常量 / 注释（待补） |
| 35599-35654 | def _patched_open_settings | (function) |
| 35655-35678 | module-level | imports / 常量 / 注释（待补） |
| 35679-35759 | def _rainflow_cycle_count | Rainflow 循环计数法 (ASTM E1049 四峰谷法简化实现). |
| 35760-35763 | module-level | imports / 常量 / 注释（待补） |
| 35764-35820 | def _peak_predict_sarima | 基于 SARIMA 的每日峰值负荷预测. |
| 35821-35824 | module-level | imports / 常量 / 注释（待补） |
| 35825-36031 | def _joint_optimize_lp | 联合优化 LP (借鉴 DOPER 架构). |
| 36032-36035 | module-level | imports / 常量 / 注释（待补） |
| 36036-36122 | def _estimate_degradation | 电池退化预估模型(日历老化 + 循环老化混合模型). |
| 36123-36126 | module-level | imports / 常量 / 注释（待补） |
| 36127-36194 | def _sequential_plan | 序贯调度规划器 (借鉴 FlexPower 三阶段结构). |
| 36195-36198 | module-level | imports / 常量 / 注释（待补） |
| 36199-36303 | def _ext_html_section | 将扩展结果转换为 HTML 章节. |
| 36304-36307 | module-level | imports / 常量 / 注释（待补） |
| 36308-36393 | def _run_extensions | 运行所有已启用的扩展模块,返回扩展结果字典. |
| 36394-36395 | module-level | imports / 常量 / 注释（待补） |
| 36396-36443 | def _simulate_soc_for_rainflow | 快速生成 SOC 轨迹用于 Rainflow 分析. |
| 36444-36476 | module-level | imports / 常量 / 注释（待补） |
