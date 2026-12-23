24345–30687 为第 5/6 段，包含 32 个顶层 class/def 节点：从 MainWindow 主窗口开始，经过 ProcessingThread/绘图 worker/启动动画/导览/main 启动链/项目管理/HTML 报告/敏感性-Monte Carlo/调度与光伏模拟，止于 SchemeComparisonDialog。24345–30687 已逐行连续读完；top_nodes 依据 grep 顶层声明定位（notes/refactor/ultra-inventory.json 在 C:\Users\LENOVO\.hanako 下未找到）。

24345-26996 | MainWindow | 主窗口：文件列表、批量编排、映射/预览/导出对话框桥接、日志进度、项目存取、会话恢复；维护 _processing 状态机与两套后台线程
27000-27562 | ProcessingThread | 后台线程 run 四阶段：解析映射→扫描→预加载→预览→导出确认→绘图；靠 dialog_event/dialog_result 握手；mp.Manager 取消事件
27569-27585 | _ManagedProcessPool | 包装 ProcessPoolExecutor：取消时 shutdown(wait=False,cancel_futures=True)，否则 wait=True；本段内未见调用方
27588-27632 | _plot_single_worker | 单图任务：模板化标题/文件名（重名加 _1..999）、load×multiplier、按月份取 price_periods、调 _plot_curves，返回 (ok, path|错误)
27634-27690 | _execute_plot_tasks | ProcessPoolExecutor(initializer=_init_render_worker,max_tasks_per_child=50) 提交 _process_plot_wrapper；fut.result(300s)、as_completed 收进度/ETA；取消时 cancel futures 并 shutdown(wait=False)
27692-27696 | _process_plot_wrapper | 子进程入口：解包 args 前 9 项 + 可选 output_format，转发 _plot_single_worker
27706-27945 | MappingProgressTransition | 映射→预览过渡动画：16ms 定时器驱动 fade_in→build_ring→progress→dissolve；paintEvent 自绘圆环/百分比/粒子/轨道光点；finished 信号
27948-28114 | BlueprintTransition | 蓝图晶体过渡：build 2.5s→pause 2s→fade 0.5s；节点/边按层延迟逐段绘制 + 网格 + “Power Core Booting”；finished 信号
28117-29002 | SplashAnimation | QOpenGLWidget 全屏启动动画：时间线驱动充放电窗口/6 条曲线/需量线/电池 SOC/粒子；任意键或点击跳过；构造即 gc.disable；节日配色
29006-29012 | TourStep | 导览步骤数据类：widget_name/title/description/position/icon
29014-29300 | TourOverlay | 新手导览遮罩：高亮目标 widget（四矩形拼遮罩+脉冲框+气泡）、失焦隐藏/恢复、点击/Esc 跳过；eventFilter 递归守卫；__slots__
29306-29321 | show_tour_guide | 导览入口：4 步（拖放文件/开始处理/系统设置/输出目录），_tour_active 全局锁防叠加，overlay.finished 释放锁
29323-29326 | _release_tour_lock | 加锁把 _tour_active 置 False
29330-29331 | apply_global_stylesheet | app.setStyleSheet(DesignTokens.generate_qss(app)) 一行封装
29335-29363 | _cleanup_orphan_tempfiles | 启动时清理脚本目录与 %TEMP%（含一级子目录）下 loadcurve_* 残留文件，失败静默
29366-29380 | _setup_windows_environment | Windows 初始化：timeBeginPeriod(1)+atexit 恢复，_win_boost_process_performance；子步骤各自 try
29383-29394 | _setup_stderr_redirect | sys.stderr 重定向到 logs/stderr.log（buffering=1），保留 sys._original_stderr，atexit flush+close；失败降级
29397-29600 | main | GUI 入口：版本检查→ANGLE/QSurfaceFormat→QApplication→qt_material→Splash；550ms 后 _deferred_init（钩子/主题/依赖检查/MainWindow/蓝图过渡/欢迎/导览）→app.exec()
29602-29618 | _show_welcome_if_needed | 首次欢迎 QMessageBox（_welcome_shown 只弹一次），关闭后执行 callback
29624-29629 | _add_prophet_model | 尝试 import Prophet 并 engine.register_model('prophet')，缺库返回 False
29631-29636 | _add_xgboost_model | 尝试 import XGBRegressor 并注册 'xgboost'，缺库返回 False
29785-29834 | save_project | 保存项目 JSON：文件路径列表/输出目录/模板/plot_options/mappings/倍率；覆盖前 .bak 备份；version='2.28'
29837-29902 | load_project | 加载项目 JSON：校验非空与 version（只认 2.15/2.25/2.28，其余仅警告），恢复 output_dir/模板/plot_options/文件列表（跳过不存在）
29905-30199 | generate_html_report | 专业 HTML 报告：优先 jinja2（report_template.html），缺则 f-string 回退；先清洗 econ/pv 数值防格式化崩；XSS 转义
30202-30207 | _pct | 安全百分比：total 为 0/假返回 0，否则 int(round(part/total*100))
30210-30227 | run_sensitivity_analysis | 敏感性扫描：每参数 np.linspace(low,high,steps)，调 base_econ_fn(**{param:val}) 收 (value,irr,npv,payback)
30230-30338 | run_monte_carlo | Monte Carlo：normal/triangular/uniform 抽样+clip，循环调 base_econ_fn，出 P10/P50/P90、亏损概率、低于 8% IRR 概率；支持 cancel/进度，每 100 次 processEvents
30341-30414 | simulate_daily_dispatch | 逐日充放电仿真：小时→seg_code 预计算（首段命中），SOC 上下限，充电受变压器×0.9 限流；SOC 跨天不重置；返回轨迹/充放电量/限流次数
30421-30506 | simulate_pv_profile | 已弃用：离线正弦光伏模型（峰值日照×倾角修正×温度衰减→日照窗正弦模板缩放到 kWp）；use_online 时走 PVGIS
30509-30552 | _simulate_pv_pvgis | PVGIS v5.2 seriescalc 取 8760 逐时功率，reshape(n_days,24) 后 np.interp 到 n_points；任何失败回退 simulate_pv_profile 离线
30555-30559 | compute_net_load | 净负荷 = load_array - pv_profile，负值（返送）保留
30569-30685 | SchemeComparisonDialog | 方案 A/B 并排对比：调 EnergyStorageEngineer.diagnose(force_power_kw/force_capacity_kwh)，billing 按容量÷2h 估，填表标“A优/B优”

关键不变量 / 陷阱
1. 对话框握手协议：ProcessingThread 侧必须 dialog_event.clear() 在 emit 之前，主线程写 dialog_result（dialog_result_lock 保护）再 dialog_event.set()；映射等待用 config.get_mapping_timeout()，预览/导出确认固定 300s，超时即 stop_event.set()。
2. 真实参数错位 bug：ProcessingThread._generate_charts 的 manager 为 None 回退分支（27514）`_plot_single_worker(*args[:9], None, cancel_ev, output_format=...)` —— cancel_ev 落进 output_format 位置参数又与关键字重复，必抛 TypeError；仅 mp.Manager 创建失败时才暴露。
3. `_processing` 单例状态机由 _start_processing 与 _start_chart_generation 共享；_reset_processing_state 先判 `if not _processing: return`（幂等），mp.Manager().shutdown() 包在 daemon 线程里等 5s，防僵死。
4. SplashAnimation 构造时 gc.disable()，只有 _finish() 和 _do_close() 会 QTimer.singleShot(500, gc.enable) 恢复；closeEvent 路径（Alt+F4）只 emit finished、不恢复 —— GC 将永久关闭。
5. simulate_daily_dispatch 的 soc 在日循环外只初始化一次 → SOC 跨天连续不重置（非每日 reset）；seg_code 预计算保持“第一个命中段生效”；dt=24/n_points 假定等距采样。
6. generate_html_report 两条成功路径返回值不一致：jinja2 路径返回 (True, 'ok')，f-string 路径返回 (True, output_path)。
7. 绘图执行：_execute_plot_tasks 取消后 shutdown(wait=not cancelled, cancel_futures=True)，每个 future fut.result(timeout=300)；_ManagedProcessPool(27569) 已定义但本段内无调用方（疑为残留/备用）。
8. 预览“返回预览”走递归重入：_preview_interaction 有递归深度上限 10（超限 stop_event.set()），导出确认里 return_preview 会调 _preview_interaction 并以 while 循环回到确认；_toggle_theme 只写 dark_theme 配置、重启后 main() 读 column_mapping_config.json 才生效。

覆盖范围
- 连续 read 24345–30687 全部行（含 30515–30687 段尾），无跳读；顶层节点用 grep `^(class |def |async def )` 全文件定位，区间内无 async def。
- 未查：段外调用方（谁调用 _ManagedProcessPool、SchemeComparisonDialog 的构造点）、未运行代码、未查 notes/refactor/ultra-inventory.json（glob C:\Users\LENOVO\.hanako 全盘无命中，可能不在该路径或该目录不可见）。

未验与风险
- 节点 end 行由“下一顶层声明行-1”推得（含尾部空行/注释差异，可能与 inventory 的 end 差 1–2 行）。
- 上述第 2 条（_plot_single_worker 参数错位）与第 4 条（gc 不恢复）为读码推断，未实跑确认。
- _simulate_pv_pvgis 回退调用 simulate_pv_profile 未传 city → 使用默认 '杭州'，若非该城市则回退数据失真（未验是否有意）。
- simulate_daily_dispatch 跨天 SOC 是否为本意（而非每日 reset）无法从代码注释确认。

待父代理决定
- 是否把 27514 的 TypeError 参数错位与 SplashAnimation.closeEvent 的 gc 不恢复作为缺陷上报（超出本只读段调查的范围内不做改动）。