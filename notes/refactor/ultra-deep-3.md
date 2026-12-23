以下为本次精读结果（13634–19226 行）。top_nodes 定位：notes/refactor/ultra-inventory.json 是单行 63.9KB，read 超 50KB 上限、exec 被只读授权拦下而无法解析；改用 grep `^(class |def |async def )` 逐条核对顶层节点（与读码边界一致）。

13634-13717 | PVFeedbackDialog | 光伏返送详情框：选月份→逐日负值返送电量(kWh)与最大返送功率表+汇总；dt 用中点法，load_array 乘 global_multiplier。
13721-13823 | ProfessionalModeDialog | 选分析场景 A/B/C 并预检：A 须省份策略+容量线，C 须省份策略；不过关写 warning_label；用 summaries 与 settings_model.summaries 对号取 billing。
13827-14031 | SimulationConfigDialog | 缺月模拟配置：年份（含"补全所有年份"）/每月策略（不模拟/循环复制/平均曲线/最大需量日保留）+源月；按 season_map 自动推荐；_on_accept 生成 result_configs。
14035-14165 | PVMonthMatchDialog | 光伏-负荷月份匹配：左负荷月（勾选）+右光伏月（下拉）；_auto_match 同名优先否则最近月；_confirm 只回传勾选项并写 self.result。
14169-14179 | _safe_step_label | 给步骤 QLabel 设文本与样式，吞掉控件已销毁的 Qt RuntimeError。
14182-18850 | ProfessionalWindow | 专业分析主窗（约250方法）：载数据/统一精度、_recalc_spaces 段空间+SOC跨月续接+DOD、容量规划、光伏模拟、场景模拟、经济 NPV/IRR、导出与诊断；状态极多（月度数据/段字典/标签/容量需求/场景栈/PV profile）。
18853-18965 | resample_load_data | 精度转换：按中位时间差推当前精度并取整到 5/15/30/60；降采样 mean/max/min/first，升采样 linear/cubic/forward；未知 method 或无法匹配时返回原数组。
18968-18979 | _date_has_year | 用 20xx/19xx 正则判断日期字符串是否含 4 位年份。
18981-18985 | _extract_year | 正则取日期字符串首个 20xx 年份，失败返回 0。
18987-19007 | _patch_date_year | 给无年份日期标签补年份：MM-DD→YYYY-MM-DD、MM/DD、M月D日；识别不了原样返回。
19009-19019 | _infer_data_resolution | 由 time_labels 中位时间差推标准分辨率（5/15/30/60 分钟），<2 个标签返回 60。
19026-19106 | _load_raw_for_fusion | 融合用直读 CSV/Excel：解析 mapping 的 load_col（逗号分隔/列索引/回退数值列）；wide→矩阵+合成时间标签；long→按日期 groupby 成矩阵（NaN 填充）。
19108-19130 | _slice_to_month | 按 month_str 过滤 date_labels：is_raw_b 比 d[:2]==MM，否则 startswith(YYYY-MM)；无匹配返回原始全量数据而非空。
19132-19180 | fuse_load_curves | 融合两组曲线：精度不一致先重采样到更细精度；截到公共 n_days×n_pts；模式 add/subtract/weighted；返回 (result, labels, meta)。
19190-19224 | _ExportVectorWorker | QObject 后台 worker：run() 初始化 matplotlib→可选深色→预算 day_type→_draw_curves_core→savefig；完成/异常均发 finished(bool,str)。

关键不变量 / 陷阱
1. 复合键与年份正则矛盾：_load_all_data 写入键 `f"{s.asset_value}|{s.month_str}"`（14360），而 _extract_years 用 `^(\d{4})-\d{2}$` 全串匹配（14396）永不命中→available_years 总回退 [datetime.now().year]；同时 _fill_daily_table/_update_cap_label/_populate_space_table 拿复合键与 s.month_str 比较（16486/16522/16558）也匹配不到，仅靠 summaries[0] 兜底。
2. 设置恢复早于 UI 创建：__init__ 先 _restore_saved_settings()（14211）后 _init_ui()（14245），而恢复逻辑全部靠 hasattr(self,'rated_power_spin') 等判断（18196-18224）→ 控件尚未创建，几乎全被跳过；capacity_mode 赋值后又被 _init_ui 末尾 _on_capacity_mode_changed(0) 重置（16139）。
3. _on_pv_algo_changed 越界装配：15235-15430 这个"算法切换"回调塞了月复选框/4个 QGroupBox/快捷键等整段 UI 构建，并引用 self.left_layout/self.left_widget/self.splitter（15257/15429/15430）——三个属性在 ProfessionalWindow 全文无赋值点（grep 确认）→ 一切换光伏算法就 AttributeError；_build_left_panel（15015-15233）创建的局部 left_widget 也从未 addWidget 到 splitter，_init_ui 的 self._left_panel=splitter.widget(0)（15981）实际拿到的是右面板。
4. DOD 三次口径打架：_recalc_spaces 存 daily_need/DOD（14636-14638），_calc_capacity_from_days 又 cap/(dod_val/100) 再除一次（16669），而 _check_day_satisfied（16327）与 _update_system_scale（17244）用 cap*dod/100 折回可用容量——容量计算链路存在重复折算。
5. 净负荷/光伏兜底：_get_work_data 找不到 _pv_profile[key] 时取 available[0] 任意月 PV（14327-14329）；天数不足 np.tile(pv_interp[-1:],(n_days,1)) 复制末日（14349）；分辨率不同 np.interp(left=0,right=0)（14345）；_apply_pv_simulation 为避免二次减扣读 data.get('_original_load', arr)（15621）。
6. 全零段隐藏判据未处处同步：_visible_seg_indices（16410）被月表(16448)/_export_space_csv(17900)/_export_report_xlsx(17940)/日表(16579)采用，但 _export_report 月度段仍用 range(len(self.charge_labels))（18003）→ 同窗导出列漂移；charge_labels 与 discharge_labels 由三分支同步 append 内容相同（14571-14576），日表同索引 c+d 相加才是该段空间（16609）。
7. 载入口径差：_load_all_data 仅 time_labels 一致且列数相同才 vstack 合并（14367-14385），否则跳过合并但仍 available_days += load_arr.shape[0]（14387-14389）→ 天数虚高；_recalc_spaces 某月 ValueError 时把 prev_soc_end 重置为 _initial_soc_kwh（14566），且每月正式模拟前 7 天 warm-up 覆写 prev_soc_end（14594-14607）——跨月 SOC 续接实际被 warmup 结果接管。
8. 静默回退/残缺状态：_on_accept 在"补全所有年份"时遍历 available_years 取 _grid_widgets.get(year)（14002-14021），但 _grid_widgets 只在具体年份 _refresh_grid 时写入→只有查看过的年份有配置；_slice_to_month 无匹配 return data 原样（19125-19126）；resample_load_data 未知 method 落到末行 return arr,time_labels（18965）；_calc_net_demand_saving 把 d_idx 同时当"段索引/天索引"且用 n_points 比长度（17489-17496，段数组长度是 n_days）→ 几乎永不生效。

未验：ultra-inventory.json 原始 top_nodes 未解析（见开头）；end 行按下一个顶层节点前一行推断；_on_pv_algo_changed 的 AttributeError 为读码推断，未运行验证。未改任何文件、未运行修改类命令。