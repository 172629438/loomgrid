# Ultra v3.2.10 · 逐行理解账本

源文件：`apps\负荷曲线批量生成Ultra.py` · 行数 36476

> 格式：`| start-end | symbol | 理解 |`。check_coverage.py 校验区间并集 == 1..N（100%）。

| range | symbol | 理解 |
|---|---|---|
| 1-135 | module-level | 模块级常量：ULTRA_VERSION、ULTRA_APP_NAME、ULTRA_BUILD_DATE |
| 136-146 | def _thread_excepthook | 子线程异常钩子：写 stderr + logging.critical，挂到 threading.excepthook |
| 147-156 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 157-165 | def _get_pd | pandas 双检锁延迟导入，缓存全局 _pd |
| 166-171 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 172-200 | def _init_matplotlib | Agg 延迟初始化并按 PID 重建（防子进程继承 rcParams），同时回写废弃全局名 |
| 201-202 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 203-206 | def _get_plt | 触发初始化后返回 pyplot |
| 207-207 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 208-211 | def _get_mpl | 返回 matplotlib 模块 |
| 212-212 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 213-216 | def _get_mpatches | 返回 matplotlib.patches |
| 217-275 | module-level | 模块级常量：BESS_EFF_CH、BESS_EFF_DIS、BESS_EFF_RT、BESS_EFF_CHARGE、BESS_EFF_DISCHARGE、CHARGING_EFFICIENCY、DISCHARGING_EFFICIENCY、BESS_DOD_DEFAULT… |
| 276-294 | def _find_cjk_font | 遍历候选表查 fontManager.ttflist，失败回退 DejaVu Sans（会重初始化 fontManager） |
| 295-295 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 296-304 | def _get_cached_font | 加锁缓存字体名到 _FONT_NAME |
| 305-305 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 306-321 | def _setup_font | 向 rcParams 注入中文字体，异常只打印警告不阻塞启动 |
| 322-325 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 326-352 | def _check_and_install_dependencies | 检查 scipy/chardet/chinese_calendar/psutil，交互式询问后 pip install |
| 353-368 | module-level | 模块级常量：MILP_CACHE_MAX、MILP_TIMEOUT_S、COMPUTE_CACHE_MAX |
| 369-375 | def _compute_cache_key | shape + mean/std/min/max（1 位小数）哈希前 12 位，统计量相同即碰撞 |
| 376-377 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 378-388 | def _get_or_compute | 统一阶段缓存层，键满 64 个时 FIFO 淘汰 |
| 389-390 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 391-393 | def _invalidate_compute_cache | 清空 _compute_cache |
| 394-399 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 400-501 | class FileMemory | 单例。按 路径\|size\|mtime 哈希记忆 mapping/settings，JSON 同目录读写，LRU 200 条，异常静默 |
| 502-503 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 504-520 | def _data_fingerprint | df shape/列名/consume、produce 统计 + config 参数 → 16 位指纹 |
| 521-522 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 523-542 | def _run_milp_with_timeout | 子线程跑 solve_milp_capacity，join 超时返回 timeout（线程泄漏） |
| 543-544 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 545-558 | def _cached_milp_solve | 指纹查缓存，命中直接改共享对象的 solve_time_s=0；只缓存 optimal/feasible |
| 559-560 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 561-582 | def safe_ui_op | UI 槽异常兜底装饰器：写日志 + QMessageBox，异常时返回 None |
| 583-586 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 587-601 | def _safe_plt_figure | subplots 上下文管理器，finally 关闭 figure 防泄漏 |
| 602-636 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 637-658 | def _check_dependencies | lazy 时返回后台结果（未完成返回 []），非 lazy 实检四大可选依赖 |
| 659-662 | module-level | 模块级常量：MISSING_DEPENDENCIES |
| 663-670 | def _background_dep_check | 后台线程写入 MISSING_DEPENDENCIES 与完成标志 |
| 671-678 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 679-680 | def _get_log_dir | 返回 _LOG_DIR |
| 681-681 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 682-696 | def _set_log_dir | 改目录并重建根 logger 的 RotatingFileHandler |
| 697-697 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 698-709 | def _create_file_handler | app.log 5MB×5 handler，失败返回 None |
| 710-726 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 727-750 | def _detect_cjk_font | Qt 字体族链检测（YaHei 优先），无 QApplication 时直接 YaHei |
| 751-753 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 754-759 | def _get_embedded_font_family | 延迟调 _detect_cjk_font 并缓存 |
| 760-760 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 761-772 | def _get_emoji_font_path | 找内嵌 NotoColorEmoji.ttf，兼容 PyInstaller _MEIPASS |
| 773-773 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 774-786 | def _load_emoji_fonts | 加载应用 emoji 字体 + 系统 Segoe UI Emoji/Symbol |
| 787-789 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 790-798 | def get_default_font | 按字体链（CJK+emoji+sans）构造 QFont |
| 799-799 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 800-812 | def apply_global_font | 设全局字体 9pt 并 invalidate_qss_cache |
| 813-813 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 814-819 | def get_font_metrics | 返回 app（或默认 QFont）的 QFontMetrics |
| 820-820 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 821-823 | def base_size | max(字高×1.5, 24) |
| 824-824 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 825-828 | def set_global_theme | 加锁写 _current_theme |
| 829-829 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 830-832 | def get_global_theme | 加锁读主题（默认 light） |
| 833-841 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 842-938 | class RippleButton | 自绘按钮：渐变主/危险/次要 + hover 光 + 点击波纹，16ms QTimer 驱动 |
| 939-940 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 941-991 | class GlowProgressBar | 自绘 HSL 彩虹进度条，接 HslAnimator.phase_changed；maximum()<=0 且 value()>0 时 ratio 未定义 |
| 992-995 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 996-1344 | class DesignTokens | LIGHT/DARK 双色表 + generate_qss（带锁缓存键=主题+app 标识）+ current_tokens |
| 1345-1349 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 1350-1399 | class HslAnimator | QObject 单例，50ms 推进全局 phase 并发信号；hsl_color 静态取色 |
| 1400-1401 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 1402-1406 | def invalidate_qss_cache | 删 QSS 缓存并把 key 置 None |
| 1407-1407 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 1408-1410 | def force_light_theme | 应用 LIGHT 调色板 |
| 1411-1411 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 1412-1414 | def force_dark_theme | 应用 DARK 调色板 |
| 1415-1415 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 1416-1438 | def _apply_theme_palette | Fusion 风格 + QPalette 底层色；运行期设 QT_QPA_PLATFORMTHEME |
| 1439-1558 | module-level | 模块级常量：COLORBLIND_SAFE_PALETTE、INVALID_MINUTES、MAX_FILENAME_LEN、DEFAULT_ENCODING_LIST、SUPPORTED_EXTS、SUPPORTED_EXTS_SET、CHUNK_READ_ROWS、MAX_SAMPLE_ROWS… |
| 1559-1594 | def compare_battery_options | 用 BESS_CATALOG 各型号跑 EnergyStorageEngineer.diagnose，按回收期排序 |
| 1595-1598 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 1599-1644 | def batch_process_projects | 扫项目目录找表/读 project_config 建 Config 记成功失败（并不真处理文件） |
| 1645-1665 | module-level | 模块级常量：ECON_SYSTEM_COST_PER_KWH、ECON_DISCOUNT_RATE、ECON_PROJECT_YEARS、ECON_ANNUAL_DEGRADATION、ECON_DEMAND_CHARGE_DEFAULT、ECON_VAT_RATE、DR_SUBSIDY_DB、DR_DEFAULT_PRICE |
| 1666-1696 | def estimate_dr_revenue | DR 年收益 = 额定功率×时长×单价×有效天数（默认 2 元、120 天） |
| 1697-1717 | module-level | 模块级常量：XFMR_POWER_FACTOR、XFMR_HEADROOM_RATIO、CAP_PEAK_VALLEY_RATIO、CAP_MIN_POWER_KW、CAP_MAX_POWER_KW、CAP_TWO_CHARGE_HOURS、CAP_ONE_CHARGE_HOURS_MIN、CHARGE_MODE_TWO_CYCLES… |
| 1718-1723 | def _get_operating_days | 尝试配置天数，失败回退 330；_get_config_operating_days 是后置替换的 lambda |
| 1724-1738 | module-level | 模块级常量：DQ_HEALTH_ABORT_THRESHOLD、ANALYSIS_ENGINE_MODE |
| 1739-1746 | def is_warning_muted | 查 config.app_set('muted_warnings') |
| 1747-1747 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 1748-1756 | def mute_warning | 向 muted_warnings 追加并保存 |
| 1757-1776 | module-level | 模块级常量：ENGINE_MODE_META |
| 1777-1788 | def set_engine_mode | 校验 basic/professional，加锁切换并记日志 |
| 1789-1789 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 1790-1793 | def get_engine_mode | 锁读 ANALYSIS_ENGINE_MODE |
| 1794-1796 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 1797-1801 | class PeriodType | str 枚举 charge/discharge 及中文标签 |
| 1802-1807 | module-level | 模块级常量：TARIFF_DB_LAST_UPDATED、TARIFF_DB_UPDATE_INTERVAL_DAYS、TARIFF_DB_STALE_DAYS |
| 1808-1821 | def check_tariff_db_freshness | 按 TARIFF_DB_LAST_UPDATED 判 >90 天软警告 / >180 天硬过期 |
| 1822-1825 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 1826-1829 | def _safe_get_tariff_db | 锁内返回 PROVINCE_TARIFF_DB 浅拷贝 |
| 1830-1830 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 1831-1834 | def _safe_update_tariff_db | 锁内 update |
| 1835-1835 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 1836-1839 | def _safe_get_tariff_province | 锁内取单省并 copy |
| 1840-2209 | module-level | 模块级常量：PROVINCE_TARIFF_DB |
| 2210-2229 | def _validate_tariff_periods | 校验平铺/分层两种时段结构形态 |
| 2230-2231 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 2232-2274 | def _load_external_tariff_db | 三处 price_strategies.json 加载、_metadata.updated 同步、逐省校验后覆盖 |
| 2275-2277 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 2278-2284 | def _async_load_external_tariff | 后台线程调加载并置标志 |
| 2285-2287 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 2288-2303 | def import_market_prices | 深拷贝备份→内层导入→异常时整体清空并回滚 PROVINCE_TARIFF_DB |
| 2304-2304 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 2305-2382 | def _import_market_prices_inner | 解析 JSON 列表/单省、CSV 省份汇总、96 点曲线写入电价库 |
| 2383-2409 | module-level | 模块级常量：COAL_CAPACITY_PRICE、PEAK_DURATION_DEFAULT |
| 2410-2469 | def calc_capacity_revenue | 114 号文容量电价：仅 grid_side 适用，ratio=min(时长/高峰,1)，退坡 2026-2030 100→60% |
| 2470-2593 | module-level | 模块级常量：CITY_LAT_LON |
| 2594-2601 | class PVAlgorithm | 光伏算法枚举 klein/haurwitz/erbs/monthly/custom/pvlib |
| 2602-2996 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 2997-3034 | def _haurwitz_clear_sky_ghi | Spencer 赤纬 + Kasten-Young 大气质量 + Haurwitz 晴空 GHI，夜间返 0 |
| 3035-3035 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3036-3202 | def calc_pv_hourly_output | 按算法产 24h 辐照→kW=容量×辐照×PR；pvlib 异常只把 irrad 置零不重算 |
| 3203-3237 | module-level | 模块级常量：CITY_SUNSHINE_HOURS、PROVINCE_DEFAULT_CITY |
| 3238-3298 | def tariff_to_strategy | 电价时段→充放策略：多季节选月、跨零点拆分、两充两放平段上下午分充/放 |
| 3299-3299 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3300-3304 | def get_province_presets | 全库 tariff_to_strategy 的 dict |
| 3305-3305 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3306-3310 | class CurveLabel | 曲线标签 str 枚举 |
| 3311-3311 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3312-3321 | class ColorConst | 颜色常量 str 枚举 |
| 3322-3322 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3323-3324 | def _default_scan_workers | 恒返回 1（单线程扫描避免 pandas 段错误） |
| 3325-3325 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3326-3329 | def _default_plot_processes | 按 CPU 数给 4–8 个绘图进程 |
| 3330-3340 | module-level | 模块级常量：MAX_PRELOAD_THREADS |
| 3341-3356 | def _init_logging_now | 幂等初始化根 logger RotatingFileHandler + captureWarnings |
| 3357-3400 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3401-3426 | def _translate_error | 异常类型/文案→中文提示映射（KeyError 提缺失列名） |
| 3427-3430 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3431-3489 | class PlotOptions | slots dataclass：拟合/高亮/图例等选项，to_dict/from_dict 忽略未知键 |
| 3490-3492 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3493-3631 | class Anim | GSAP 风 Qt 动画工厂：quickTo 缓存 200 带销毁清理、to/from/timeline/stagger 等 |
| 3632-3634 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3635-3715 | class Particle | 粒子物理（重力/摩擦/assembly/disassembly 力场）与拖尾绘制 |
| 3716-3716 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3717-3818 | class ParticleOverlay | 全屏透明浮层，16ms 驱动粒子，动画完回调 on_finish |
| 3819-3819 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3820-3878 | class WindowAnimator | 单例，对话框显隐粒子动画封装，受 Config._global_enable_particles 开关 |
| 3879-3880 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3881-3969 | class Toast | 顶部滑入式非阻塞通知，4 种配色，定时自动淡出 |
| 3970-3971 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 3972-4024 | class ToastManager | 每 parent 最多 3 条，55px 垂直排队与消失后重排 |
| 4025-4026 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4027-4073 | class AnimatedDialog | 带粒子动画的对话框基类；exec 用 QEventLoop + 30s 超时兜底 |
| 4074-4076 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4077-4114 | class LRUCache | 线程安全 LRU（OrderedDict）+ hits/misses/evictions 统计 |
| 4115-4115 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4116-4198 | class MemoryLimitedCache | 按内存占用的 LRU，_sizeof 递归估 ndarray/DataFrame/容器 |
| 4199-4216 | module-level | 模块级常量：TIME_CACHE |
| 4217-4219 | def _is_supported_file | 后缀 frozenset O(1) 判断 |
| 4220-4226 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4227-4228 | def _clean_plot | 清控制字符 |
| 4229-4229 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4230-4237 | def _clean_series | DataFrame 取首列→astype(str) 去控制字符+strip |
| 4238-4238 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4239-4250 | def _safe_get_col | 仅全角规范化+精确匹配列名，不做模糊，缺列抛 KeyError |
| 4251-4257 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4258-4263 | def _normalize_fullwidth_chars | 全角→半角翻译表+strip，非 str 原样返回 |
| 4264-4264 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4265-4282 | def _normalize_time_key | 时间键归一：X时 / X时Y分 / X点Y分 / 冒号后缀 |
| 4283-4286 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4287-4290 | def _set_24h_belong | 加锁写 24h 归属标志 |
| 4291-4291 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4292-4295 | def _get_24h_belong | 加锁读 |
| 4296-4307 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4308-4310 | def _is_holiday_available | 返回 chinese_calendar 可用标志 |
| 4311-4311 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4312-4317 | def _set_holiday_available | 设标志并清 _get_day_type 缓存 |
| 4318-4322 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4323-4436 | def _parse_min | 6 路径解析分钟（time 对象/HH:MM/全角/浮点/AMPM/T 槽），24:00=1440，失败=INVALID_MINUTES(9999)，走 TIME_CACHE |
| 4437-4437 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4438-4446 | def _fmt_time | 解析后格式化标签，非法抛 ValueError |
| 4447-4447 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4448-4460 | def _sanitize_name | 文件名清洗：控制字符、非法符号、..、Windows 保留名、截断 |
| 4461-4461 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4462-4496 | def _extract_ym | 多格式提取 YYYY-MM（含点/斜线/中文/8 位数字），失败 '未知月份' |
| 4497-4497 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4498-4509 | def _fmt_date | 转 YYYY-MM-DD 字符串 |
| 4510-4510 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4511-4549 | def parse_flexible_time | 宽松解析 HH:MM / '8 30' / 小数 / 4 位数字 → 小时 float |
| 4550-4550 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4551-4559 | def _fmt_hour | 小时 float → HH:MM（24.0 特判） |
| 4560-4561 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4562-4604 | def _screen_load_data_quality | 逐时刻 IQR(3×) / MAD(10×) / 绝对阈值筛极端值并用中位数替换 |
| 4605-4607 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4608-4722 | def _clean_asset_data_mad | 全局 P50 中位日→欧氏距离→MAD 阈值识别整日异常，replace/exclude |
| 4723-4725 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4726-4751 | def _assess_data_completeness | 总天数/覆盖率/采样分辨率与问题提示 |
| 4752-4753 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4754-4780 | def _classify_consumer_type | 日负荷率+峰谷差率→连续生产/双班/单班/间歇 |
| 4781-4782 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4783-4799 | def _extreme_day_analysis | Top5 高负荷日与低谷日 |
| 4800-4801 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4802-4821 | def _analyze_demand_characteristics | 最大需量/P95/可削减量，可选变压器利用率 |
| 4822-4823 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4824-4842 | def _decompose_load_trend | 月最大值线性拟合→年化增长率与 R² |
| 4843-4845 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4846-4869 | def _to_hour | 端点统一转小时 float：bool→0、HH:MM 字符串、datetime.time |
| 4870-4871 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4872-4910 | def _normalize_periods | 三态时段统一为 dict 列表；类型词 valley→charge、peak→discharge；分层季节格式直接 raise ValueError |
| 4911-4912 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4913-4928 | def _canon_period_type | 充/放电词表归一，flat 等原样保留 |
| 4929-4930 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4931-4941 | def _expand_overnight | 跨零点时段拆成 (s,24) 与 (0,e) |
| 4942-4942 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4943-4971 | def _valid_periods | 校验越界/零时长/重叠（zip strict=False 需 Py3.10+） |
| 4972-4972 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4973-4974 | def _hour_x | 简单返回 h*pp |
| 4975-4975 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4976-4982 | def _downsample | np.linspace 整数索引均匀降采样 |
| 4983-4983 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 4984-5040 | def _compute_fits | 日均曲线 poly2/poly3/moving_avg/gaussian/spline 拟合 |
| 5041-5103 | module-level | 模块级常量：FIT_ALGORITHM_NAMES、FIT_ALGORITHM_GUIDE、FIT_ALGORITHM_COLORS |
| 5104-5122 | def _fit_percentile_envelope | 逐时刻 P50 + 指定分位上包络 |
| 5123-5124 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5125-5182 | def _fit_kmedoids | PAM 式 K-medoids：随机初始 medoid、欧氏距离矩阵、迭代；簇按大小排序 |
| 5183-5184 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5185-5248 | def _fit_gmm | 对角协方差 GMM EM（kmeans++ 式初始均值、NaN 行填均值、全零响应行保护） |
| 5249-5250 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5251-5287 | def _fit_svd_reconstruct | SVD 的 PC1 与多成分重构，n_components 支持方差比或整数 |
| 5288-5289 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5290-5304 | def _dtw_distance | 带宽窗口 DTW 动态规划距离 |
| 5305-5306 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5307-5390 | def _fit_ahc_dtw | DTW 矩阵 + scipy linkage 层次聚类（缺 scipy 回退贪心凝聚），>200 天降采样递归 |
| 5391-5392 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5393-5458 | def _fit_dtw_kmedoids | DTW 距离矩阵上的 K-medoids，>200 天降采样递归 |
| 5459-5461 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5462-5491 | def _silhouette_score | 纯 NumPy 轮廓系数 |
| 5492-5493 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5494-5523 | def _davies_bouldin_index | 纯 NumPy Davies-Bouldin 指数 |
| 5524-5525 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5526-5574 | def _auto_select_k | k=2..max_k 扫描，按 silhouette 或 DBI 选最优 k |
| 5575-5576 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5577-5718 | def compute_fitted_curves | 拟合统一入口：过拟合护栏（最少天数、k 上限、SVD 成分上限）+ 返回 (curves, metadata) |
| 5719-5720 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5721-5731 | def _gmm_component_weights_from_labels | 最近质心重新分配标签算各分量权重 |
| 5732-5733 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5734-5738 | def parse_title_template | 替换 {year_month}/{table_no}/{asset}/{sheet} 并清洗 |
| 5739-5739 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5740-5750 | def generate_default_title | 表号_资产_年月 拼接，含伪造年份清理 |
| 5751-5751 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5752-5759 | def _clean_fabricated_year | 0001/1900 年→只保留月份 |
| 5760-5760 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5761-5763 | def generate_filename | 模板→_sanitize_name+扩展名 |
| 5764-5764 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5765-5773 | def _normalize_asset | None/NaN/空/nan 等→'未命名' |
| 5774-5778 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5779-5818 | def _parse_date_flexible | 多格式→date；8 位纯数字特判；两数字无年份默认今年 |
| 5819-5820 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5821-5841 | def _get_day_type | 平日/周末/节假日（lru_cache 2048，_cache_year 跨年清缓存） |
| 5842-5842 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5843-5844 | def invalidate_day_type_cache | 清 _get_day_type 缓存 |
| 5845-5845 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5846-5874 | def _normalize_time_column_name | 列名时间归一：X时/X时Y分/X点Y分/HH:MM:SS/T 槽 96 点 |
| 5875-5877 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5878-5917 | def _detect_accumulated_pattern_core | 示数表核心判据：非负率+跨度比+中位步长≥2 项，含归零重计剔除与光伏锯齿排除 |
| 5918-5918 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5919-5941 | def _detect_accumulated_pattern | 取 200 行按时间排序求差→核心判定（verbose） |
| 5942-5943 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5944-5968 | def _detect_accumulated_pattern_basic | 基础版同样逻辑取 100 行、verbose=False |
| 5969-5971 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 5972-6088 | def analyze_load_fingerprint | 光伏/连续生产/白班/周末/季节指纹标签+置信度，附峰谷比/负荷率/cv/夜占比 features |
| 6089-6091 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6092-6215 | def _convert_accumulated_to_power | 示数差分：diff().shift(-1) 归到起点、__crossday__ 标跨天、除以时间间隔得 kW、负跳变置 NaN；返 (df, failed) |
| 6216-6216 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6217-6262 | def _parse_long_to_standard | 长表：拼日期时间→_to_dt→数值×倍率→丢无效行并审计→__ym__/__date__/__asset__ |
| 6263-6263 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6264-6288 | def _audit_dropped_rows | 丢弃行写 logs/audit/dropped_data.csv，>10MB 截断保留后 5000 行 |
| 6289-6297 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6298-6320 | def _detect_csv_delimiter | csv.Sniffer 探分隔符，失败比较首行 tab/逗号 |
| 6321-6324 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6325-6382 | def _detect_enc | BOM→chardet(conf≥0.7)→编码列表顺序试→latin1 留警告；结果按 (fp,mtime) 缓存 |
| 6383-6383 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6384-6392 | def _cache_enc_result | 写 _detect_enc._cache，FIFO 200，加锁 |
| 6393-6393 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6394-6421 | def _get_excel_engine | 引擎优先级 calamine > pyxlsb(仅 .xlsb) > xlrd(仅 .xls) > openpyxl |
| 6422-6433 | def _safe_read_excel | 读 Excel，但模块无全局 pd 且传扩展名给 _get_excel_engine，属坏/死代码 |
| 6434-6434 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6435-6446 | def _safe_excel_sheets | 取 sheet 名，同样用未定义的 pd，无调用 |
| 6447-6447 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6448-6483 | def get_columns_fast | 只读表头行取列名，Unnamed 改「列N」并去重 |
| 6484-6484 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6485-6634 | def _read_file_full | CSV 动态分块（按内存估块）、Excel>100MB 走分块、C→Python 引擎与编码回退链；>200MB CSV 返 None |
| 6635-6635 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6636-6657 | def _finalize_df_columns | 列名去重 + 对象列清洗 |
| 6658-6658 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6659-6672 | def _read_excel_full | 一次性 read_excel，openpyxl 读 .xls 失败回退 xlrd |
| 6673-6673 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6674-6727 | def _read_excel_chunked | openpyxl read_only 分块读，翻译加密/损坏错误 |
| 6728-6728 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6729-6742 | def _get_available_memory | psutil 可用内存，5 秒缓存 |
| 6743-6743 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6744-6778 | def _to_dt | 补无年份为今年、按常见格式顺序快试、24:00 顺延到次日 |
| 6779-6779 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6780-6793 | def _valid_time_cols | 列名解析为时间并排序，过滤无效列 |
| 6794-6802 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6803-6887 | def _detect_wide_matrix | 找递增时间列段（含纯数字兜底）+日期列→(date_col, load_candidates)，多段只取最长并告警 |
| 6888-6888 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6889-6924 | def _detect_transposed_wide | 前 20 列内时间率高+≥2 列能解析日期（跳过数值列）→转置宽表结构 |
| 6925-6925 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6926-6962 | def _wide_row_accumulated_to_power | 宽表示数横向差分/时间间隔→kW，列名归到区间起点，形状不匹配跳过 |
| 6963-6965 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 6966-7006 | def _looks_like_date | 多格式 strptime 截断匹配 + 正则兜底判日期字符串 |
| 7007-7009 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 7010-7046 | def _classify_check_accumulated | 先判转置宽表→宽表→示数检测，写 result 的列与 format_type |
| 7047-7048 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 7049-7151 | def _smart_classify_columns | professional 列分类：强/弱关键词、无功电流降级、累计词、转置/示数兜底 |
| 7152-7152 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 7153-7179 | def _detect_file_format_type | 读 200 行样本→转置宽表→宽表→smart→accumulated/long |
| 7180-7181 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 7182-7260 | def _smart_classify_columns_basic | basic 列分类（简版关键词），含「列名含功率不判示数表」保护 |
| 7261-7263 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 7264-7281 | def _validate_periods_schema | 校验 periods 为 dict 列表且 start/end 0–24、type 为 charge/discharge |
| 7282-7282 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 7283-7304 | def _validate_config_schema | 校验配置字典 price_strategies/groups/periods 结构与 app_settings 类型 |
| 7305-7305 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 7306-8115 | class Config | 全局配置中心：JSON 读写、v14→v20 渐进迁移+Schema/备份恢复、列映射指纹 4 层推荐、省份策略组 CRUD、窗口几何；几乎每个 set 都整文件 save() |
| 8116-8118 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8119-8130 | def _extract_asset_from_name | 从文件名/表名按「表号」正则取资产号，退化到任意 4 位以上数字，否则「未命名」 |
| 8131-8131 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8132-8145 | def _parse_file_meta_worker | CSV 直接返回 ["CSV文件"]；Excel 用 pd.ExcelFile 取 sheet_names，异常回退 ["Sheet1"] 并告警 |
| 8146-8146 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8147-8214 | def _scan_wide_chunk | 宽表/转置宽表扫描：转置先按 time_col 去重 groupby 再 transpose，列匹配改走 index（v3.2.4 J3），accumulated 转功率，按月×资产累计 date_count/极值/time_set |
| 8215-8215 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8216-8264 | def _scan_long_chunk | 长表扫描：_parse_long_to_standard 规范化后按 (__asset__,__ym__) 分组，去重(日,分)，累计时间点、极值、dropped_ratio、conversion_failed |
| 8265-8265 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8266-8275 | def _mapping_is_long_shape | 判 accumulated 属长表形（有 time_col 且≠date_col、非 transpose）；误判会把「总电量」表送进宽表分支扫出 0 组 |
| 8276-8277 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8278-8365 | def _scan_file_worker | 扫描 worker 入口：共享缓存命中/读文件、空表跳过、按 format_type+形态分流宽/长、产出分组摘要字典列表；异常统一走 _translate_error |
| 8366-8366 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8367-8386 | def _normalize_mapping | 把对话框返回值规范成 {sheets,is_single,apply_all}；注释自陈 base.copy() 是浅拷贝，load_col 列表跨 sheet 共享 |
| 8387-8389 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8390-8403 | class ProcessingSignals | Qt 信号集合：log/progress/status/error/finished/mapping_request/preview_request/export_confirm_request/eta/tree_status_update/file_size_warning |
| 8404-8406 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8407-8431 | class ColumnRefreshTask | QRunnable，后台 get_columns_fast 读列名，emit columns_ready(fp,sheet,cols) 或 error_occurred |
| 8432-8433 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8434-8464 | class HealthScoreTask | QRunnable，读前 5 万行数值列→_compute_data_health_score，emit score_ready；任何失败降为 F 级 |
| 8465-8468 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8469-8494 | class GroupSummary | __slots__ 值对象(文件/表/资产/月/天数/点数/极值/mapping)，__eq__/__hash__ 只用 (file,sheet,asset,month) 四元组 |
| 8495-8495 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8496-8813 | class DataProvider | 三级缓存(分组 LRU/文件缓存+mtime 失效/raw 文件)+wide·transpose·long 三分支解析出 date_labels/load_array/time_labels；IQR 质检、NaN 率告警、register_simulated 注入虚拟组 |
| 8814-8816 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8817-8819 | def _grade_color | 健康等级 A/B/C/D/F → CSS 颜色映射 |
| 8820-8821 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8822-8887 | class CircularProgressBar | 环形进度条：QPropertyAnimation 300ms + QConicalGradient 弧段，tokens 取色，属性 _value_prop |
| 8888-8888 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8889-8919 | class LogHighlighter | QSyntaxHighlighter，按 "[info]/[error]/[warning]/[success]/[title]" 标签着色，error 权重 700，tokens 构造时快照 |
| 8920-8920 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 8921-9095 | class FileListWidget | 文件拖放列表：拖入文件/递归目录、InternalMove 排序、右键打开/移除/清空、健康评分圆点着色、空态提示标签 |
| 9096-9096 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 9097-9148 | class DropOverlay | 置顶透明拖放蒙层(蓝色玻璃框)，drop 时只 os.scandir 一层目录，emit files_dropped |
| 9149-9158 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 9159-9209 | def _calc_sliding_window_demand | 滑动窗口需量：cumsum 预计算+双指针按 dts 加权求窗口平均最大值，返回 (max_demand, daily_max)；时间乱序内部复制排序 |
| 9210-9212 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 9213-9531 | def _draw_curves_core | 绘图核心：LineCollection 日曲线(段数上限 5 万)+均值线+需量线+统计/算法拟合曲线+容量线+充放色带+富图例+刻度；维度不一致自动截断，全程查 cancel_event |
| 9532-9534 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 9535-9591 | def _plot_curves | 单图落盘：mkstemp 唯一临时文件→savefig(EXPORT_DPI)→os.replace；各类异常统一转 RuntimeError；finally 关 fig/删 tmp/gc |
| 9592-9594 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 9595-9616 | def _compute_time_dt | 时间步长：边界点用段端点补偿、内部点中点法，末端 clamp≥0 |
| 9617-9670 | def _segment_periods | 合并连续同向时段为充/放电段（首尾差<0.01 才并），编号「充电N/放电N」，非充非放标「平段」(v3.2fix P-32) |
| 9671-9676 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 9677-9687 | def calc_capacity_for_days | 充/放逐日空间取逐行 min 后升序，取第 len-target 个：等价「挑最好的 target_days 天」 |
| 9688-9689 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 9690-9693 | def calc_days_for_capacity | 统计 charge≥cap 且 discharge≥cap 的天数 |
| 9694-9695 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 9696-9719 | def segment_weights | 段内梯形权重：首点 (h0+h1)/2 - s_start、末点 s_end-(hn+hn-1)/2、中点前后均值，整段合计恰等于段长 |
| 9720-9720 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 9721-9725 | def segment_indices | searchsorted 返回 [left,right) 时间切片 |
| 9726-9726 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 9727-9874 | def compute_segmented_spaces | 分时段每日能量空间：A 模式按容量线(充 Σ(cap-load)+ / 放 Σload+，无 cap 强制 0)，B/C 按 rated_power 且充电叠 cap 约束；跨夜拆两段；全 NaN 直接抛错；非法时刻剔除；四返回列表强制同长（非本方向补 0） |
| 9875-9877 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 9878-9966 | class PeriodEditDialog | 单时段编辑：开始/结束输入框+充放下拉，parse_flexible_time 解析并校验 0~24，closeEvent 存几何 |
| 9967-9968 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 9969-10470 | class GroupPeriodEditDialog | 策略组编辑器：12 月勾选+时段树+30 步撤销/重做(deepcopy 快照)+经典/夏季模板+批量改类型+月份跨组重叠实时校验；save_callback 事务失败则弹窗不关 |
| 10471-10472 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 10473-10610 | class ProvinceStrategyEditDialog | 省份策略组总览：组树+12 月覆盖色块(绿/红)+新增/编辑/删除组+「拉取最新电价」akshare 按钮 |
| 10611-10612 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 10613-10898 | class ChargeDischargeManagerDialog | 充放策略管理器：省→组两级树、新建/编辑/删除省份、右键重命名、一键导入 32 省 PROVINCE_TARIFF_DB(不覆盖已有)、_on_save_strategy 导出策略 |
| 10899-10906 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 10907-11073 | class ColumnTypeHeader | 自定义 QHeaderView：左键循环列类型(IGNORE→DATE→TIME→DATETIME→LOAD→ASSET)、右键菜单指定、宽表 Shift 框选 set_range_load、paintSection 双行画标签+列名 |
| 11074-11075 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 11076-11400 | class DataPreviewDialog | 数据预览/可视化选列：long 模式点列头+C/T/L/A/I 快捷键+折叠忽略列+类型统计条；wide 模式 Shift 划范围；_accept_mapping 输出 date/time/load/asset 及 full_idx 映射 |
| 11401-11402 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 11403-12426 | class MappingDialog | 列映射主对话框：格式单选(长/宽/累积)+转置、标题行/编码/分隔符、异步刷新列、智能识别/上次配置/撤销识别、四列样本预览、可视化选列入口；_ok 聚合校验后写 last_map/add_map(文件名数字→*)，转置宽表强制选时间列 |
| 12427-12435 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 12436-12663 | class _GroupTreeController | 分组树控制器：资产(父)/月份(子)两级树，selected_indices/no_data_indices 状态，按表号或月份排序，filter_tree 搜索、按表号多选、undo_check_change 快照，增量改状态列 |
| 12664-12666 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 12667-12755 | class _PerGroupSettings | 每分组倍率/账单覆盖模型：custom+global 两层+history 供 undo_last_mult/undo_last_bill，变更发 settingsChanged |
| 12756-12762 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 12763-12823 | def _bind_performance_cores | P-core 亲和绑定：解析 SYSTEM_CPU_SET_INFORMATION 取 EfficiencyClass=1 的核位掩码→SetProcessAffinityMask；回退按总逻辑核 60% 估算；返回绑定核数 |
| 12824-12906 | def _win_boost_process_performance | 仅 win32：HIGH_PRIORITY_CLASS(回退 ABOVE_NORMAL)、SetProcessInformation 禁功率节流、P-core 亲和、SetProcessWorkingSetSize 64–256MB、线程 TIME_CRITICAL；各步独立 try |
| 12907-12926 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 12927-13006 | def _detect_discrete_gpu | WMIC 两次查显卡名→独显/集显关键词判定，结果存模块级 _DISCRETE_GPU_DETECTED/_INFO + Lock 缓存 |
| 13007-13008 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 13009-13131 | def _enable_discrete_gpu_rendering | 独显时设 SHIM_MCCOMPAT、__GL_THREADED_OPTIMIZATIONS、QT_ANGLE_PLATFORM=d3d11、QT_D3D_ADAPTER_INDEX，并写注册表 UserGpuPreferences/NVIDIA PowerMizer/AMD DXX（有持久副作用） |
| 13132-13133 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 13134-13147 | def _init_render_worker | 子进程 initializer：性能增强 + OMP/MKL/OPENBLAS/NUMEXPR/VECLIB 线程数置 1 + matplotlib Agg + 中文字体，挂 builtins._plt |
| 13148-13148 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 13149-13210 | def _process_render_in_subprocess | 子进程渲染：复用 builtins._render_fig（ax.clear + rcdefaults），调 _draw_curves_core，subplots_adjust(0.05,0.75)，savefig 到 BytesIO 返回 png bytes；异常返回 (idx,None,msg) |
| 13211-13211 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 13212-13630 | class _PreviewRenderScheduler | 预览渲染调度：线程池取数→进程池出 PNG→QPixmap OrderedDict LRU；并发上限 4+pending deque 排队、参数指纹判复用、cancel_distant 聚焦、池崩溃 3 次重建、set_cleaned_data 先建后拆 |
| 13631-13633 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 13634-13717 | class PVFeedbackDialog | 光伏返送详情框：选月份→逐日负值返送电量(kWh)与最大返送功率表+汇总；dt 用中点法，load_array 乘 global_multiplier。 |
| 13718-13720 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 13721-13823 | class ProfessionalModeDialog | 选分析场景 A/B/C 并预检：A 须省份策略+容量线，C 须省份策略；不过关写 warning_label；用 summaries 与 settings_model.summaries 对号取 billing。 |
| 13824-13826 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 13827-14031 | class SimulationConfigDialog | 缺月模拟配置：年份（含"补全所有年份"）/每月策略（不模拟/循环复制/平均曲线/最大需量日保留）+源月；按 season_map 自动推荐；_on_accept 生成 result_configs。 |
| 14032-14034 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 14035-14165 | class PVMonthMatchDialog | 光伏-负荷月份匹配：左负荷月（勾选）+右光伏月（下拉）；_auto_match 同名优先否则最近月；_confirm 只回传勾选项并写 self.result。 |
| 14166-14168 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 14169-14179 | def _safe_step_label | 给步骤 QLabel 设文本与样式，吞掉控件已销毁的 Qt RuntimeError。 |
| 14180-14181 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 14182-18850 | class ProfessionalWindow | 专业分析主窗（约250方法）：载数据/统一精度、_recalc_spaces 段空间+SOC跨月续接+DOD、容量规划、光伏模拟、场景模拟、经济 NPV/IRR、导出与诊断；状态极多（月度数据/段字典/标签/容量需求/场景栈/PV profile）。 |
| 18851-18852 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 18853-18965 | def resample_load_data | 精度转换：按中位时间差推当前精度并取整到 5/15/30/60；降采样 mean/max/min/first，升采样 linear/cubic/forward；未知 method 或无法匹配时返回原数组。 |
| 18966-18967 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 18968-18979 | def _date_has_year | 用 20xx/19xx 正则判断日期字符串是否含 4 位年份。 |
| 18980-18980 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 18981-18985 | def _extract_year | 正则取日期字符串首个 20xx 年份，失败返回 0。 |
| 18986-18986 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 18987-19007 | def _patch_date_year | 给无年份日期标签补年份：MM-DD→YYYY-MM-DD、MM/DD、M月D日；识别不了原样返回。 |
| 19008-19008 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 19009-19019 | def _infer_data_resolution | 由 time_labels 中位时间差推标准分辨率（5/15/30/60 分钟），<2 个标签返回 60。 |
| 19020-19025 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 19026-19106 | def _load_raw_for_fusion | 融合用直读 CSV/Excel：解析 mapping 的 load_col（逗号分隔/列索引/回退数值列）；wide→矩阵+合成时间标签；long→按日期 groupby 成矩阵（NaN 填充）。 |
| 19107-19107 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 19108-19130 | def _slice_to_month | 按 month_str 过滤 date_labels：is_raw_b 比 d[:2]==MM，否则 startswith(YYYY-MM)；无匹配返回原始全量数据而非空。 |
| 19131-19131 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 19132-19180 | def fuse_load_curves | 融合两组曲线：精度不一致先重采样到更细精度；截到公共 n_days×n_pts；模式 add/subtract/weighted；返回 (result, labels, meta)。 |
| 19181-19189 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 19190-19224 | class _ExportVectorWorker | QObject 后台 worker：run() 初始化 matplotlib→可选深色→预算 day_type→_draw_curves_core→savefig；完成/异常均发 finished(bool,str)。 |
| 19225-19226 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 19227-22298 | class PreviewDialog | 负荷预览主窗：活动栏四面板（数据/曲线/策略/输出）、QGraphicsView 渲染+可选plotly、倍率/容量线/省份策略、MAD清洗与拟合控件、模板与导出；状态集中在 current_index、settings_model、render_scheduler、_fuse_*，_batch_init 期间屏蔽重渲染，150ms 导航防抖，300ms 预加载定时器每步 5 张。 |
| 22299-22301 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 22302-22915 | class ExportConfirmDialog | 生成前确认清单：7 列可编辑表格（勾选/表号/月份/倍率/容量/文件名预览/高亮），支持批量改倍率容量、重置自定义、仅看自定义、勾选全反选、目录改动 300ms 防抖重算覆盖预警；产出 result{indices,multipliers,billings,output_dir,highlight_flags}，__slots__ 固定字段。 |
| 22916-22918 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 22919-22922 | class UIState | 主窗口状态枚举 IDLE/PROCESSING/DIALOG_OPEN，本段只有定义、无使用方逻辑。 |
| 22923-23192 | module-level | 模块级常量：INDUSTRY_PARAMS、SHIFT_PROFILES_24H、SEASON_FACTORS、PROVINCE_BASELINES、INDUSTRY_TEMPLATES |
| 23193-23324 | def _generate_load_profile | v3.0 三层叠加模拟引擎：省基线×班制 24h 曲线插值到 n_points、设备 Markov 三态叠加、高斯平滑日噪声，再按周末衰减/季节系数缩放并归一化到 daily_kwh；seed=None 时退回全局 np.random（不可复现），非班时段加 `base_load*0.08*24` 的量纲偏粗。 |
| 23325-23326 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 23327-23344 | def simulate_to_csv | 调 _generate_load_profile 后写 utf-8-sig 标准宽表 CSV（日期+时刻列），返回路径，无异常处理。 |
| 23345-23346 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 23347-23487 | def generate_load_profile | v2.29 参数化全年 15min 曲线：行业模板+高斯早晚峰、午谷、schedule mask 出日典型曲线，乘月系数/周末系数加噪声，可选 pv_kw 相减；月系数按 d.month-1，返回 month_str 恒为 '2025-01'（与全年数据不一致），噪声用未播种 np.random。 |
| 23488-23489 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 23490-23510 | def _add_pv_to_load | 用高斯日光伏曲线(峰 12:30)×月调幅从负荷中减去 pv_kw，先 .copy() 防御性拷贝；结果可能为负（净负荷语义）。 |
| 23511-23512 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 23513-23550 | def extract_load_features | 从负荷矩阵抽 avg_power_kw、daily_load_factor、peak_valley_ratio、weekend_factor、12 个月系数；weekend 用前 7 日均值近似（前 5=工作日、后 2=周末），月系数=该月日峰值均值/总峰值。 |
| 23551-23558 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 23559-24340 | class LoadSimulationDialog | 负荷模拟对话框：行业/电量/峰值/省份/天数/分辨率+工作制度+设备表→300ms 防抖实时预览与统计条，含预设保存(load_sim_presets)、5 列批量表生成 CSV、敏感性阶梯扫描；但 _do_simulate 只吃 industry/avg_power_kw/n_days/n_points/noise_std，其余控件基本不生效。 |
| 24341-24344 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 24345-26996 | class MainWindow | 主窗口：文件列表、批量编排、映射/预览/导出对话框桥接、日志进度、项目存取、会话恢复；维护 _processing 状态机与两套后台线程 |
| 26997-26999 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 27000-27562 | class ProcessingThread | 后台线程 run 四阶段：解析映射→扫描→预加载→预览→导出确认→绘图；靠 dialog_event/dialog_result 握手；mp.Manager 取消事件 |
| 27563-27568 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 27569-27585 | class _ManagedProcessPool | 包装 ProcessPoolExecutor：取消时 shutdown(wait=False,cancel_futures=True)，否则 wait=True；本段内未见调用方 |
| 27586-27587 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 27588-27632 | def _plot_single_worker | 单图任务：模板化标题/文件名（重名加 _1..999）、load×multiplier、按月份取 price_periods、调 _plot_curves，返回 (ok, path\|错误) |
| 27633-27633 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 27634-27690 | def _execute_plot_tasks | ProcessPoolExecutor(initializer=_init_render_worker,max_tasks_per_child=50) 提交 _process_plot_wrapper；fut.result(300s)、as_completed 收进度/ETA；取消时 cancel futures 并 shutdown(wait=False) |
| 27691-27691 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 27692-27696 | def _process_plot_wrapper | 子进程入口：解包 args 前 9 项 + 可选 output_format，转发 _plot_single_worker |
| 27697-27705 | module-level | 模块级常量：ANIM_TOTAL_TIME |
| 27706-27945 | class MappingProgressTransition | 映射→预览过渡动画：16ms 定时器驱动 fade_in→build_ring→progress→dissolve；paintEvent 自绘圆环/百分比/粒子/轨道光点；finished 信号 |
| 27946-27947 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 27948-28114 | class BlueprintTransition | 蓝图晶体过渡：build 2.5s→pause 2s→fade 0.5s；节点/边按层延迟逐段绘制 + 网格 + “Power Core Booting”；finished 信号 |
| 28115-28116 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 28117-29002 | class SplashAnimation | QOpenGLWidget 全屏启动动画：时间线驱动充放电窗口/6 条曲线/需量线/电池 SOC/粒子；任意键或点击跳过；构造即 gc.disable；节日配色 |
| 29003-29005 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29006-29012 | class TourStep | 导览步骤数据类：widget_name/title/description/position/icon |
| 29013-29013 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29014-29300 | class TourOverlay | 新手导览遮罩：高亮目标 widget（四矩形拼遮罩+脉冲框+气泡）、失焦隐藏/恢复、点击/Esc 跳过；eventFilter 递归守卫；__slots__ |
| 29301-29305 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29306-29321 | def show_tour_guide | 导览入口：4 步（拖放文件/开始处理/系统设置/输出目录），_tour_active 全局锁防叠加，overlay.finished 释放锁 |
| 29322-29322 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29323-29326 | def _release_tour_lock | 加锁把 _tour_active 置 False |
| 29327-29329 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29330-29331 | def apply_global_stylesheet | app.setStyleSheet(DesignTokens.generate_qss(app)) 一行封装 |
| 29332-29334 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29335-29363 | def _cleanup_orphan_tempfiles | 启动时清理脚本目录与 %TEMP%（含一级子目录）下 loadcurve_* 残留文件，失败静默 |
| 29364-29365 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29366-29380 | def _setup_windows_environment | Windows 初始化：timeBeginPeriod(1)+atexit 恢复，_win_boost_process_performance；子步骤各自 try |
| 29381-29382 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29383-29394 | def _setup_stderr_redirect | sys.stderr 重定向到 logs/stderr.log（buffering=1），保留 sys._original_stderr，atexit flush+close；失败降级 |
| 29395-29396 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29397-29600 | def main | GUI 入口：版本检查→ANGLE/QSurfaceFormat→QApplication→qt_material→Splash；550ms 后 _deferred_init（钩子/主题/依赖检查/MainWindow/蓝图过渡/欢迎/导览）→app.exec() |
| 29601-29601 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29602-29618 | def _show_welcome_if_needed | 首次欢迎 QMessageBox（_welcome_shown 只弹一次），关闭后执行 callback |
| 29619-29623 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29624-29629 | def _add_prophet_model | 尝试 import Prophet 并 engine.register_model('prophet')，缺库返回 False |
| 29630-29630 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29631-29636 | def _add_xgboost_model | 尝试 import XGBRegressor 并注册 'xgboost'，缺库返回 False |
| 29637-29784 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29785-29834 | def save_project | 保存项目 JSON：文件路径列表/输出目录/模板/plot_options/mappings/倍率；覆盖前 .bak 备份；version='2.28' |
| 29835-29836 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29837-29902 | def load_project | 加载项目 JSON：校验非空与 version（只认 2.15/2.25/2.28，其余仅警告），恢复 output_dir/模板/plot_options/文件列表（跳过不存在） |
| 29903-29904 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 29905-30199 | def generate_html_report | 专业 HTML 报告：优先 jinja2（report_template.html），缺则 f-string 回退；先清洗 econ/pv 数值防格式化崩；XSS 转义 |
| 30200-30201 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 30202-30207 | def _pct | 安全百分比：total 为 0/假返回 0，否则 int(round(part/total*100)) |
| 30208-30209 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 30210-30227 | def run_sensitivity_analysis | 敏感性扫描：每参数 np.linspace(low,high,steps)，调 base_econ_fn(**{param:val}) 收 (value,irr,npv,payback) |
| 30228-30229 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 30230-30338 | def run_monte_carlo | Monte Carlo：normal/triangular/uniform 抽样+clip，循环调 base_econ_fn，出 P10/P50/P90、亏损概率、低于 8% IRR 概率；支持 cancel/进度，每 100 次 processEvents |
| 30339-30340 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 30341-30414 | def simulate_daily_dispatch | 逐日充放电仿真：小时→seg_code 预计算（首段命中），SOC 上下限，充电受变压器×0.9 限流；SOC 跨天不重置；返回轨迹/充放电量/限流次数 |
| 30415-30420 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 30421-30506 | def simulate_pv_profile | 已弃用：离线正弦光伏模型（峰值日照×倾角修正×温度衰减→日照窗正弦模板缩放到 kWp）；use_online 时走 PVGIS |
| 30507-30508 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 30509-30552 | def _simulate_pv_pvgis | PVGIS v5.2 seriescalc 取 8760 逐时功率，reshape(n_days,24) 后 np.interp 到 n_points；任何失败回退 simulate_pv_profile 离线 |
| 30553-30554 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 30555-30559 | def compute_net_load | 净负荷 = load_array - pv_profile，负值（返送）保留 |
| 30560-30568 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 30569-30685 | class SchemeComparisonDialog | 方案 A/B 并排对比：调 EnergyStorageEngineer.diagnose(force_power_kw/force_capacity_kwh)，billing 按容量÷2h 估，填表标“A优/B优” |
| 30686-30687 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 30688-30825 | class ScenarioComparisonDialog | 2~3 组储能配置并行调用 econ_calc_fn，按 IRR 高亮最优；全局单价/需量/年限共享；未勾选场景结果为 None |
| 30826-30827 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 30828-30918 | class SensitivitySliderPanel | 5 个滑块（峰谷价/单价/效率/衰减）值=slider×step，150ms QTimer 防抖后 emit；效率/衰减额外除 100 归一化 |
| 30919-30921 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 30922-31036 | def _compute_data_health_score | 完整度40+分辨率20+异常率25(IQR三倍)+稳定性15 打 0~100 分对 A~F；用 行数/天数 推 points_per_day_est 避免列数越界 |
| 31037-31038 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 31039-31087 | def _recommend_display_params | p95×1.1 取整得 y_max；≥7天建议周末高亮；日均 cv>0.3 推 kmedoids、>0.15 推分位包络 |
| 31088-31135 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 31136-31551 | class EnergyStorageEngineer | 13 步 diagnose：健康分门禁→画像/需量/极端日/趋势/电价/空间/推荐(变压器+时长)/经济/风险/DR/摘要/扩展；sweep_capacity 枚举48组 |
| 31552-31558 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 31559-31581 | class DataBus | QObject 单例事件总线，__new__ 缓存 _instance 并补调 QObject.__init__；publish→data_changed(str,payload)，subscribe 连接 |
| 31582-31587 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 31588-31653 | class FinanceEngine | 统一 NPV/IRR/payback/折现回收期静态方法；NPV 含残值，IRR 牛顿200次并 clamp ±0.99，参数用 (investment, cashflow) |
| 31654-31655 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 31656-31668 | def calc_npv | 逐年 (1-deg)^(y-1) 折现求和；NaN/Inf 返 -inf；注意参数序是 (annual_cashflow, investment)，与 FinanceEngine 相反 |
| 31669-31670 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 31671-31732 | def calc_irr | 牛顿200次→不收敛再 [-0.99,10] 二分兜底；无解/NaN/负现金流返回 None，不返回 nan |
| 31733-31734 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 31735-31755 | def calc_lcos | (投资+O&M向量NPV)/吞吐量NPV；非法 investment/throughput 返 inf；OM=固定比例+可变单价×吞吐 |
| 31756-31761 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 31762-31833 | def scan_capacity | 遍历 0.5~6h 时长，功率=峰负荷×power_factor，生成 CapacityPlan 按 IRR 降序；末尾过滤 savings<=0 或 IRR 非有限的方案 |
| 31834-31835 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 31836-31848 | def scan_capacity_multi_scenario | 三档 NREL 成本场景各跑 scan_capacity，返回 {场景名: [CapacityPlan...]} |
| 31849-31850 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 31851-31871 | def sensitivity_analysis | 仅 capex/savings 两种缩放参数均值处理，其它 param_name 直接 continue；逐点返 irr/payback/npv |
| 31872-31911 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 31912-31960 | class ReportEngine | ctx→text/html/markdown 三格式；_html 直接把 _text 换行换 <br>；类上那个 @dataclass 是 31909 错位来的 |
| 31961-31967 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 31968-32179 | class StorageOptimizer | 扫参网格+四目标(NPV/回收期/利润/光伏利用)最优；_dispatch 先 MILP(月代表日 SCIP)再贪心；cost_scenarios 循环内 best 被重置 |
| 32180-32181 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 32182-32230 | def show_optimize_dialog | 两种结果形态：多设备(每键含 best_npv)或四目标 dict，分别填 QTableWidget；字段全部 .get 容错 |
| 32231-32233 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 32234-32539 | class LoadSimDialog | 行业模板+滑块/spin 双向绑定产 cfg；预览走 Agg 出典型日图；_on_bess_calc 简化测算；防抖每次新建 QTimer 不回收 |
| 32540-32546 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 32547-32669 | class ParkSimDialog | 多资产(名/行业/功率)列表，逐个 generate_load_profile 后按列对齐累加，可叠光伏；结果含 asset_count/total_power |
| 32670-32671 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 32672-32699 | class WorkflowOrchestrator | QObject 单例；__new__ 里 DataBus.subscribe；_on_data_event 仅存最近 payload；request_analysis 发信号+publish |
| 32700-32713 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 32714-32761 | def match_fingerprint_to_industry | 有 features 时按 0.35/0.25/0.20/0.20 权重比 INDUSTRY_PARAMS 距离；否则 tag→key 查表；兜底 电子制造/50 |
| 32762-32768 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 32769-32775 | class MilpDevice | 储能设备 dataclass：capacity、max_c_rate=0.5、price、eta_ch/eta_dis=0.95 |
| 32776-32778 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 32779-32800 | class MilpConfig | MILP 配置 dataclass；devices/demands_price 默认 None，__post_init__ 兜底空容器，否则 solve_milp_capacity 必崩 |
| 32801-32803 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 32804-32817 | class MilpResult | 求解结果 dataclass：objective/capacity/power/device_count/demands + 逐时 buy/export/charge/discharge/soc + status |
| 32818-32819 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 32820-32830 | def _no_storage_benefit | 无储能基准：正差×FiT − 负差×price − 按月最大差值×需量价，用 pandas query/groupby |
| 32831-32832 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 32833-32837 | def _safe_soc_normalize | capacity>1e-8 才除以容量，否则返回全零数组防除零 |
| 32838-32839 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 32840-33001 | def solve_milp_capacity | ortools SCIP 全年 MILP：选型 Z/B_Z、需量 D、SOC 递推(放电≤SOC·ηd)、更换年计提、X_IN≤cons 堵套利；NPV/净利润双模式 |
| 33002-33003 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33004-33135 | def bridge_ultra_to_milp | monthly_data→datetime/consume/produce/FiT/price/month/hour 表；负负荷归光伏；支持 dict/tuple 时段与跨午夜；缺时段用 9-15/17-22 |
| 33136-33140 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33141-33171 | def profile_ultra | cProfile 包住 MainWindow 启动全链路，退出后把 top30 cumtime 写 ultra_profile.txt；无 test_data.xlsx 则仅启动 |
| 33172-33176 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33177-33178 | class _ModuleShim | `_ModuleShim`：向 sys.modules 注入 powercurve_ext(.adapter/.demand/...) 虚拟包，让内联的 powercurve_ext 子模块 import 可用（随后 del） |
| 33179-33207 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33208-33235 | def load_array_to_series | (n_days,n_pts)+date/time 标签→DatetimeIndex Series；按 timestamp 排序；power_unit=MW 时 ×1000 |
| 33236-33237 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33238-33271 | def load_dict_to_series | 多月字典各自转 Series 后 concat，按索引去重排序；1D 数组先校验标签长度再 reshape |
| 33272-33273 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33274-33319 | def periods_to_price_series | 时段 dict→(buy_price, price_type)；向量化分钟掩码，后写区间覆盖先写，含跨午夜处理 |
| 33320-33325 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33326-33333 | class DemandReport | 需量报告 dataclass：max_demand_kw、peak_timestamp、monthly_max、daily_max、window_series、demand_charge_monthly |
| 33334-33336 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33337-33347 | class ScheduleReport | 调度报告 dataclass：充放功率、soc、grid_import、max_grid_import、三类费用、constraint_violations |
| 33348-33350 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33351-33358 | class CapacityReport | 容量方案报告 dataclass：power/capacity/irr/payback/annual_savings/total_investment |
| 33359-33362 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33363-33366 | def _parse_time_min | 简单把 "HH:MM" 拆成分钟数，无容错（紧接 t.strip().split(':') 越界会抛） |
| 33367-33382 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33383-33388 | class DemandConfig | 需量配置 dataclass：window_minutes=15、window_type=sliding、demand_price、power_unit |
| 33389-33391 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33392-33399 | class DemandResult | 需量结果 dataclass：max_demand、peak_timestamp、monthly_max/daily_max Series、window_series、config |
| 33400-33401 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33402-33404 | def calc_fixed_window | power.resample(f"{w}min").mean().dropna()，前提 DatetimeIndex |
| 33405-33406 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33407-33425 | def calc_sliding_window | 由 index 前两点差推 dt→window_steps，rolling(min_periods=1).mean()；非 DatetimeIndex 抛 TypeError，<2 点返回原值 |
| 33426-33427 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33428-33482 | def calc_demand | 单位换算→窗口序列→idxmax 取全局最大并按月(to_period)/日分组；空或全 NaN 返零结果 |
| 33483-33484 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33485-33496 | def calc_demand_charge | max_demand × demand_price（可覆盖 config），缺省回落到 result.config.demand_price |
| 33497-33498 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33499-33514 | def compare_windows | 固定 vs 滑动窗口各算一次，返回差值/百分比；fixed 为 0 时 delta_pct 记 0 |
| 33515-33516 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33517-33539 | def analyze_from_series | calc_demand + charge + compare_windows 一站式，并拼中文 summary 文本 |
| 33540-33563 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33564-33572 | class BESSParams | 储能参数 dataclass：capacity、soc_min/max(kWh)、p_ch_max/p_dis_max、eta_ch/dis=0.95 |
| 33573-33575 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33576-33586 | class DispatchInput | 调度输入 dataclass：timestamps、load_forecast、buy_price、bess、initial_soc、demand_charge_rate、step_hours、terminal_soc_target、cycle_cost_rate |
| 33587-33589 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33590-33601 | class DispatchResult | 调度输出 dataclass：充放功率、净功率、soc、grid_import、max_grid_import、energy/demand/total_cost、violations |
| 33602-33603 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33604-33695 | def solve_user_side_bess | PuLP MILP：二进制互斥、SOC 递推、max_grid 需量项、循环成本；LpStatus!=Optimal 抛 RuntimeError；成本用 value() 重算 |
| 33696-33697 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33698-33745 | def solve_bess_arbitrage | 单市场套利 PuLP 最大化 Σprice·(dis−ch)·dt，soc_min=10%容量；非 Optimal 抛 RuntimeError |
| 33746-33747 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33748-33774 | def _validate | DispatchInput 校验：长度一致、step>0、NaN/Inf、负负荷/负电价、容量>0、SOC 越界、功率非负 |
| 33775-33802 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33803-33807 | class CostScenario | 成本场景 Enum：conservative/moderate/advanced/manual |
| 33808-33810 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33811-33848 | class NRELCostData | NREL ATB 2024 美元数据：pack/BOS 三档、fixed/variable O&M、寿命15、退化2%、RTE、usd_to_cny=7.2 |
| 33849-33855 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33856-33870 | class ITCConfig | IRA §48E ITC：base 30% +本土/能源社区各 +10%，total_rate 属性封顶 50% |
| 33871-33877 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33878-33892 | class CapacityPlan | 方案 dataclass：power/capacity/duration/irr/npv/payback/savings/revenue/investment/lcos 及实际 capex |
| 33893-33895 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33896-33911 | class InvestmentParams | 投资参数 dataclass：cost_scenario 默认 MODERATE（非 MANUAL 时走 NREL），discount 7%、life 15、degradation、exchange_rate、itc |
| 33912-33920 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33921-33930 | def get_nrel_costs | 按场景取 pack/BOS 美元价×exchange_rate，返回 (元/kWh, 元/kW) |
| 33931-33932 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33933-33943 | def resolve_investment_params | MANUAL 用用户 capex；否则取 NREL 值并强制用 _NREL_DATA 的 fixed/variable O&M（忽略 params 里的 O&M） |
| 33944-33945 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33946-33964 | def get_nrel_cost_summary | 拼三档成本的中文文本摘要供 UI 使用 |
| 33965-33970 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33971-33980 | def calc_investment | capacity×capex_kwh + power×capex_kw，有 itc 时乘 (1-total_rate) |
| 33981-33982 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33983-33987 | def calc_simple_payback | annual_savings<=0 返 inf，否则 investment/annual_savings |
| 33988-33989 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 33990-34008 | class DemandCompareResult | 类注解齐全却缺 @dataclass（那个装饰器错位跑到 31909），compare_demand 关键字构造会 TypeError |
| 34009-34010 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 34011-34099 | def compare_demand | numpy 手算滑动窗均值取 max 对比 pandas calc_demand，算差值/一致度；结束时关键字构造 DemandCompareResult → 当前会抛错 |
| 34100-34101 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 34102-34119 | def format_demand_comparison | 拼需量对比文本，含前 6 个月度最大需量 |
| 34120-34126 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 34127-34134 | class CycleReport | 循环报告 dataclass：等效全循环、cycle_depths/counts、年化、预估寿命、depth_distribution |
| 34135-34136 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 34137-34218 | def analyze_battery_cycles | rainflow.extract_cycles 提循环，按 range/capacity 算 DoD，Wöhler k=1.1 累计损伤；无库或无循环返回空报告 |
| 34219-34220 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 34221-34234 | def format_cycle_report | 输出循环分析文本，缺 rainflow 库时提示安装 |
| 34235-34240 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 34241-34372 | def greedy_dispatch_annual | 纯 Python 逐时贪心：可再生直供→余电充电→缺电放电→购电；v3.2.10 把弃电记账移出 SOC 满分支保证守恒；dt<=0 抛错 |
| 34373-34375 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 34376-34560 | def optimal_dispatch_lp | scipy.optimize.milp(HiGHS)：4T+n 变量、二值互斥 y、SOC 递推+终值闭环、按月 peak、可选变压器约束；time_limit 120 |
| 34561-34566 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 34567-34579 | def _infer_dt_minutes | 用前两个时间标签推分钟步长，0/不足2点/异常统统一 15 分钟 |
| 34580-34581 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 34582-34593 | def _parse_min_stl | settlement 内部专用 HH:MM→分钟，失败记日志返回 INVALID_MINUTES |
| 34594-34608 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 34609-34619 | class SettlementPeriod | 单期结算 dataclass：前后电度/需量、需量节省、电度节省、总节省、bess_cycles |
| 34620-34628 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 34629-34637 | class ForecastConfig | 预测配置 dataclass：horizon 168h、history 60天、置信水平、auto_model、freq、分解/建议开关 |
| 34638-34640 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 34641-34712 | class ForecastResult | 预测结果 dataclass：point/上下界/history/mape/rmse/decomposition/recommendations/scenarios；to_csv 导宽表、render_chart 返 QPixmap |
| 34713-34714 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 34715-35070 | class ForecastEngine | 多模型竞赛(naive/HW/SARIMA/STL/SES/XGB/Prophet)+误差倒数集成、节假日系数、行业模板冷启动、残差截面；异常一律吞成 1e9 |
| 35071-35078 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35079-35093 | class MPCConfig | MPC 配置 dataclass：horizon/控制间隔/容量/功率/SOC 界/效率/峰谷平电价/需量价/容量线 |
| 35094-35096 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35097-35106 | class MPCStep | 单步决策 dataclass：action、power_kw、energy_kwh、soc 前后、cost_saving、predicted_load、actual_load |
| 35107-35109 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35110-35118 | class MPCResult | MPC 结果 dataclass：steps、总节省、总充/放量、削峰量、soc_trajectory、recommendations |
| 35119-35120 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35121-35262 | class MPCController | 预测→MILP(SCIP,≤96步)→贪心两阶段；净负荷=负荷−光伏；MPCStep.cost_saving 写入的是累计 total_saving；_history 从不 append |
| 35263-35264 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35265-35273 | class AnnualSettlement | 只有类注解、没有 @dataclass 也没有 __init__，实际不可实例化 |
| 35274-35275 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35276-35279 | def calc_demand_saving | (demand_before − demand_after) × demand_price |
| 35280-35281 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35282-35284 | def calc_energy_saving | energy_cost_before − energy_cost_after |
| 35285-35286 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35287-35322 | def calc_monthly_settlement | 由日均电价分峰/谷得价差，节省=吞吐×价差×参与比例(默认1.0)；v3.2fix 修了量纲，返回 SettlementPeriod |
| 35323-35324 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35325-35349 | def calc_payback_timeline | 累计节省扫一遍，首次 ≥投资 记 payback_month；返回 cumulative_savings/remaining_investment |
| 35350-35382 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35383-35384 | def _get_bess_setting | config_manager.app_set(key, _BESS_DEFAULTS.get(key,0)) |
| 35385-35386 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35387-35388 | def _set_bess_setting | config_manager.set_app(key, value) |
| 35389-35390 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35391-35417 | def _extract_load_data | 依次取 monthly_data / _get_work_data / _last_data_provider+summaries 转 load_dict_to_series；失败返 (None,False,0) |
| 35418-35419 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35420-35451 | def _run_demand_analysis | 调 analyze_from_series 弹需量/电费/滑动固定对比消息框，异常吞并弹 warning |
| 35452-35453 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35454-35487 | def _run_bess_scheduler | 取前 96 点(隐含 15min 步长)、按省时段造价，组 DispatchInput 跑 PuLP，结果弹窗 |
| 35488-35489 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35490-35519 | def _run_capacity_planner | InvestmentParams 只填 capex_per_kwh 且 cost_scenario 默认 MODERATE→resolve 走 NREL，UI 手动 capex/cost_mode 实质被忽略 |
| 35520-35521 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35522-35529 | def _show_algorithm_comparison | 只读 parent._demand_summary['comparison_text'] 弹窗；并未调用 compare_demand |
| 35530-35530 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35531-35552 | def _show_cycle_analysis | 均值日×30 跑 greedy(无 PV→不充放电)→rainflow；该路径通常必报「无有效循环」 |
| 35553-35556 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35557-35591 | def _patched_main_init | 包装 MainWindow.__init__：加「储能分析」菜单并在工具栏按按钮文本找位插入「储能」按钮 |
| 35592-35598 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35599-35654 | def _patched_open_settings | 往设置对话框插 BESS 参数组；fields 末项是 4 元组会解包 ValueError；bess_cost_mode 被造成 spin 却在保存时调 currentIndex() |
| 35655-35678 | module-level | 模块级常量：EXT_CONFIG |
| 35679-35759 | def _rainflow_cycle_count | 自实现四峰谷法从 SOC 提半循环，DoD 分 5 桶，等效全循环=ΣDoD/2，吞吐=ΣDoD×容量；half_cycles 返计数不是列表 |
| 35760-35763 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35764-35820 | def _peak_predict_sarima | statsmodels SARIMAX(1,0,1)x(1,0,1,≤7) 拟合日峰值，预测 forecast_days 天+80%CI+Top3 天；异常置 status=error |
| 35821-35824 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 35825-36031 | def _joint_optimize_lp | scipy linprog(HiGHS) 3n+1 变量：SOC 递推、需量 max_grid 线性化、日终 SOC±20% 容忍、ch+dis≤P 弱互斥；事后校验 SOC 递推误差 |
| 36032-36035 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 36036-36122 | def _estimate_degradation | Arrhenius 温度加速的日历+循环混合衰减(LFP/NMC)，逐 SOH 列表，SOH<0.70 记更换年；入参逐项钳位 |
| 36123-36126 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 36127-36194 | def _sequential_plan | FlexPower 三阶段：按时段排充放窗口 → 每个放电窗内找需量峰并全局索引 → 输出日充放余量 0.8×容量 |
| 36195-36198 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 36199-36303 | def _ext_html_section | 把 rainflow/peak_predict/joint_optimize/degradation/sequential_plan 结果拼成 HTML 表格，全用 .get 容错；一无所得时返空串 |
| 36304-36307 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 36308-36393 | def _run_extensions | periods 归一→模拟 SOC→rainflow→SARIMA(需≥90天)→联合 LP(需 periods)→退化(按观测天数折算年循环)→序贯；读全局 EXT_CONFIG |
| 36394-36395 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |
| 36396-36443 | def _simulate_soc_for_rainflow | 逐点按时段类型充放并夹到 [soc_min,soc_max]，只跑前 min(n_days,30) 天，返回 SOC 比例序列 |
| 36444-36476 | module-level | 空行 / 注释 / 模块级辅助（见上下文） |


---

## 深度理解摘要（36,476 行 · 6 段精读汇总）

### 一、骨架（96 class / 271 function / 880 method；6 个分段）

| 段 | 行区间 | 内容 |
|---|---|---|
| 1 | 1–7305 | 基础层：延迟导入、字体、DesignTokens/动画组件（RippleButton、GlowProgressBar、ParticleOverlay、Toast）、缓存、时间/时段解析、数据质量、PV 模型、电价库、行业指纹、文件格式识别 |
| 2 | 7306–13633 | Config（v20 迁移/备份/指纹推荐）、扫描/摄入（_scan_*、DataProvider）、绘图核心（_draw_curves_core、_plot_curves）、渲染调度 _PreviewRenderScheduler |
| 3 | 13634–19226 | ProfessionalWindow（约 250 方法 · 专业分析主窗）、PVFeedbackDialog、SimulationConfigDialog、PVMonthMatchDialog、_ExportVectorWorker |
| 4 | 19227–24344 | PreviewDialog（3,072 行：19227–22298）、ExportConfirmDialog、负荷生成（_generate_load_profile、generate_load_profile）、LoadSimulationDialog |
| 5 | 24345–30687 | MainWindow、ProcessingThread、_plot_single_worker、_execute_plot_tasks、SplashAnimation/BlueprintTransition/MappingProgressTransition、TourOverlay、main、项目存取、HTML 报告、Monte Carlo、simulate_daily_dispatch/PV、SchemeComparisonDialog |
| 6 | 30688–36476 | 分析层：EnergyStorageEngineer(13 步)、FinanceEngine、scan/sensitivity、MILP（solve_milp_capacity、bridge_ultra_to_milp）、Dispatch（greedy/optimal_dispatch_lp）、需量、ForecastEngine、MPCController、结算、_run_extensions |

### 二、端到端主链（与 Fusion 同构，但更多）

```
MainWindow → ProcessingThread.run（四阶段）
   _parse_and_map → MappingDialog → _normalize_mapping
   _scan_and_prepare → _scan_file_worker → GroupSummary
   _preload_data → DataProvider
   _preview_interaction → PreviewDialog（点「专业模式」→ ProfessionalWindow(A/B/C)）
   _export_confirm_interaction → ExportConfirmDialog
   _generate_charts → _execute_plot_tasks → _process_plot_wrapper → _plot_single_worker → _plot_curves
```

**ProfessionalWindow**：`_load_all_data` → `_unify_time_resolution` → `_recalc_spaces`（compute_segmented_spaces + SOC 跨月续接）→ 容量规划 → 经济 / 诊断 / 报告；`EnergyStorageEngineer.diagnose` 13 步贯穿。
**握手协议**：与 Fusion 相同（ProcessingSignals + dialog_event）。

### 三、必须记住的口径（与 v3.2.10 同步后的现状）

- `compute_segmented_spaces`：v3.2.10 起与 `algorithms`/`core` 同源几何口径（充 Σmax(cap−load,0)·dt；放 Σmax(load,0)·dt；不乘 η、不放封顶）；四个返回列表强制等长（非本方向补零占位，下游必须同索引成对取）。
- 容量：`calc_capacity_for_days(target, charge, discharge)` 取 `min(充,放)` 的升序第 len−target 位（分位数）；`calc_days_for_capacity` 统计 `charge≥cap 且 discharge≥cap`。
- 时间：`_parse_min` 合法 0–1440，失败 `INVALID_MINUTES=9999`；`_infer_dt_minutes` 用前两个时间标签推分钟步长，异常回退 15。
- 时段：`_normalize_periods` 把 valley/peak → charge/discharge，flat 保留；分层季节 period 直接 `ValueError`（v3.2.10 起）。
- 全局 `np.seterr(all='raise')`（L150）：浮点异常会抛，不是静默 NaN。

### 四、精读中发现的缺陷候选（**静态读码推断，未运行**；待修复清单）

1. `PreviewDialog._run_sensitivity` 结果只有 step/peak/avg/daily_kwh，`_show_sensitivity_dialog` 读 `r[param_key]/r['par']…` → 必 KeyError（24182…24221）。
2. `PreviewDialog._reset_defaults` 用 `self._initial_output_dir`（全文无赋值）→ AttributeError；且该行在 try 外。
3. `PreviewDialog._on_analyze_current` 调 `self._log(...)`（PreviewDialog/AnimatedDialog 均无 `_log`）→ AttributeError。
4. `fit_algo_combo.currentData()`（addItems 填文本、无 userData）恒 None → `fit_algorithm` 永远 'none'。
5. `_batch_init` 仅在 `_on_first_show` 的 finally 复位；`not self.all_summaries` 时在 try 前早退 → 之后 `_navigate_to` / `_on_settings_changed` 静默短路。
6. `@dataclass` 错位：31909 的孤立 `@dataclass` 套到 `ReportEngine` 上 → `DemandCompareResult`(33990)、`AnnualSettlement`(35265) 没被 dataclass；`compare_demand` 关键字构造 → TypeError。34622 还有同类孤立 `@dataclass` 套到 `ForecastConfig`。
7. `_patched_open_settings`：fields 末项 4 元组，`for` 按 5 元解包 → ValueError；`bess_cost_mode` 是 QDoubleSpinBox 却调 `currentIndex()` → AttributeError。
8. `StorageOptimizer.optimize`：cost_scenarios 循环每次把 best 清零 → 只用最后一档；`all_results` 从未写入。
9. `_dispatch_greedy` return 第三项写死 0.0 → 光伏充电量恒 0。
10. `_run_extensions`：`float(s)`/`float(e)` 遇 'HH:MM' 抛 ValueError 被外层吞（extensions 静默消失）；`str(t) in ('charge',…)` 对 PeriodType(str,Enum) 在 3.11+ 会判为 DISCHARGE。
11. `_on_pv_algo_changed` 引用 `self.left_layout/left_widget/splitter`（全文无赋值）→ 切算法 AttributeError；`_build_left_panel` 的 left_widget 从未 addWidget 进 splitter。
12. DOD 三次口径打架：`_recalc_spaces` 存 daily_need/DOD、`_calc_capacity_from_days` 再除一次、`_check_day_satisfied` 又 `cap*dod/100`。
13. `_generate_charts` 在 manager is None 的回退分支把 `cancel_ev` 落进 `output_format` 位置参数并与关键字重复 → TypeError（仅 mp.Manager 创建失败时）。
14. `SplashAnimation.closeEvent` 不恢复 `gc.enable()`（构造时 gc.disable()）→ 永久关闭 GC。
15. `Config.recommend` 第 3 层「模糊指纹匹配」上界 0.55 < 0.75 → 死代码；真正兜底在第 4 层（阈值 0.7，对空字段给满分，口径相反）。
16. `MappingDialog._apply_visual_mapping` 先点选、后 `_initial_mapping` 又整体覆盖 → 用户点选可能被冲掉。
17. `_PreviewRenderScheduler.set_cleaned_data` 按 `month_str` 索引（无 asset）→ 同月多资产会被套同一份清洗数据；fingerprint 不含 load_array/date_labels。
18. `_recalc_spaces` 复合键 `asset|month` 与 `_extract_years` 的 `^(\d{4})-\d{2}$` 永不相交 → available_years 恒回退当年；多处月份比较同样对不上。
19. `_on_accept`「补全所有年份」只遍历 `_grid_widgets`（只有看过的年份有）→ 未查看年份无配置。
20. `_load_all_data` 合并失败仍 `available_days += shape[0]` → 天数虚高。

### 五、重构时的注意

- 优先把「同名不同义 / 多套 DOD 口径 / 多份重复常量」收成单一来源（见 1-2 段精读里的常量重复、DOD 三套）。
- 这 36k 单文件里的 v3.2.x 补丁注释是血泪史：每一条都是 regression 种子（重构时转成测试，不转成注释）。
- 线程/对话框握手、渲染调度、数据指纹缓存这三块的接口契约（Fusion 同款）必须原样保留语义。
