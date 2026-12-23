结论：19227–24344 共含 9 个顶层节点（1 个超大类 PreviewDialog 占 5,072 行，1 个 ExportConfirmDialog，1 个 Enum，5 个模拟/生成函数，1 个 LoadSimulationDialog），已逐行读完；其中发现若干可读码确认的缺陷（敏感性分析必崩、`_initial_output_dir`、`self._log` 缺失、`fit_algorithm` 恒为 'none'、共享可变缓存污染）。

一、顶层节点清单（start-end | 类型名 | 理解）
19227-22298 | class PreviewDialog(AnimatedDialog) | 负荷预览主窗：活动栏四面板（数据/曲线/策略/输出）、QGraphicsView 渲染+可选plotly、倍率/容量线/省份策略、MAD清洗与拟合控件、模板与导出；状态集中在 current_index、settings_model、render_scheduler、_fuse_*，_batch_init 期间屏蔽重渲染，150ms 导航防抖，300ms 预加载定时器每步 5 张。
22302-22915 | class ExportConfirmDialog(AnimatedDialog) | 生成前确认清单：7 列可编辑表格（勾选/表号/月份/倍率/容量/文件名预览/高亮），支持批量改倍率容量、重置自定义、仅看自定义、勾选全反选、目录改动 300ms 防抖重算覆盖预警；产出 result{indices,multipliers,billings,output_dir,highlight_flags}，__slots__ 固定字段。
22919-22922 | class UIState(Enum) | 主窗口状态枚举 IDLE/PROCESSING/DIALOG_OPEN，本段只有定义、无使用方逻辑。
23193-23324 | def _generate_load_profile | v3.0 三层叠加模拟引擎：省基线×班制 24h 曲线插值到 n_points、设备 Markov 三态叠加、高斯平滑日噪声，再按周末衰减/季节系数缩放并归一化到 daily_kwh；seed=None 时退回全局 np.random（不可复现），非班时段加 `base_load*0.08*24` 的量纲偏粗。
23327-23344 | def simulate_to_csv | 调 _generate_load_profile 后写 utf-8-sig 标准宽表 CSV（日期+时刻列），返回路径，无异常处理。
23347-23487 | def generate_load_profile | v2.29 参数化全年 15min 曲线：行业模板+高斯早晚峰、午谷、schedule mask 出日典型曲线，乘月系数/周末系数加噪声，可选 pv_kw 相减；月系数按 d.month-1，返回 month_str 恒为 '2025-01'（与全年数据不一致），噪声用未播种 np.random。
23490-23510 | def _add_pv_to_load | 用高斯日光伏曲线(峰 12:30)×月调幅从负荷中减去 pv_kw，先 .copy() 防御性拷贝；结果可能为负（净负荷语义）。
23513-23550 | def extract_load_features | 从负荷矩阵抽 avg_power_kw、daily_load_factor、peak_valley_ratio、weekend_factor、12 个月系数；weekend 用前 7 日均值近似（前 5=工作日、后 2=周末），月系数=该月日峰值均值/总峰值。
23559-24340 | class LoadSimulationDialog(AnimatedDialog) | 负荷模拟对话框：行业/电量/峰值/省份/天数/分辨率+工作制度+设备表→300ms 防抖实时预览与统计条，含预设保存(load_sim_presets)、5 列批量表生成 CSV、敏感性阶梯扫描；但 _do_simulate 只吃 industry/avg_power_kw/n_days/n_points/noise_std，其余控件基本不生效。

补充（非 top_node，但为模块级状态，清单只统计 def/class）：22928-23189 有 INDUSTRY_PARAMS(10 行业)、SHIFT_PROFILES_24H、SEASON_FACTORS、PROVINCE_BASELINES(30 省+_default)、INDUSTRY_TEMPLATES(25 行业)，是上面两个模拟引擎的唯一参数源。

二、关键不变量 / 陷阱
1. 敏感性分析必崩：`_run_sensitivity` 生成的 results 只有 step/peak/avg/daily_kwh(24182-24185)，随后 `_show_sensitivity_dialog` 读 r[param_key]/r['par']/r['lf']/r['daily_std']/r['daily_mean'](24216-24221)，先 KeyError(param_key)；且 24199 已另弹一个无按钮的 4 列表格框，流程本身就重复。
2. `_reset_defaults`(21373-21374) 使用 `self._initial_output_dir`，全文仅这两处出现、从无赋值，且该行在 try 之外 → 点"恢复默认"必抛 AttributeError。
3. `_on_analyze_current`(22252) 调 `self._log(...)`，但 PreviewDialog 与基类 AnimatedDialog 都没有 `_log`（全文仅 MainWindow 25575 有）→ 专业窗打开后抛 AttributeError；这不是 `_on_analyze_current` 的早退路径。
4. `_accept`(21757) 的 `fit_algorithm = self.fit_algo_combo.currentData() or 'none'`：该 combo 用 addItems(文本) 填充、无 userData，currentData() 恒为 None → 向下游传的拟合算法永远是 'none'，与 enable_fit_overlay 可能自相矛盾。
5. 缓存是共享可变引用：`_apply_precision`(21843) 与 `_display_data`(22149-22175) 直接原地改写 `provider._group_cache` 里的字典/数组（融合结果、源B 都会被写进源 A 的缓存条目），只能靠 `_fuse_original_data` / `_on_clear_fuse` 还原；漏一次清理，后续所有渲染、导出、专业窗都用错数据。
6. `_batch_init` 只在 `_on_first_show` 的 finally(19394) 复位，而该函数在 `not self.all_summaries` 时于 try 之前早退(19379) → 空数据场景下 _batch_init 永远为 True，此后 `_navigate_to`(21267)、`_on_settings_changed`(20768) 全部静默短路（界面不刷新、不渲染）。
7. LoadSimulationDialog 的 UI/引擎脱节：`_do_simulate`(24286-24293) 不含 start/end/lunch/weekend/province/season，而 `_generate`(24307) 却校验"下班晚于上班"；`_add_equipment`(23964) 向 4 列 `eq_table` 写第 5 列（运行概率），该列被丢弃且设备表从未进 config。
8. `_navigate_to` 的 150ms 防抖(21251-21255) 只更新 current_index 与 index_label 就 return，不等渲染 → 快速连点后索引与图面短暂不一致；`_on_desensitize`(22289) 用 `getattr(self,'no_data_indices',set())` 传空集给 `tree_controller.load`，会把 no_data_indices 覆盖为空（12459-12460 会覆盖），且未恢复勾选状态。

三、覆盖范围
- 读取：`apps/负荷曲线批量生成Ultra.py` 19227–24344 全部行（分段 read，30KB 截断后均续读到 24344）。
- 顶层节点来源说明：`notes/refactor/ultra-inventory.json` 是单行 63.9KB，read 报超 50KB、exec_command 被只读授权拦下，故改用 grep `^(class |def |@)` 重建顶层节点表（与清单 top_nodes 同为 AST 顶层口径），再核对区间边界（PreviewDialog 止于 22298，LoadSimulationDialog 止于 24340，24345 起为 MainWindow，不在本段）。
- 交叉核对（区间外）：`_GroupTreeController.load` 12457-12462；`DataProvider.register_simulated` 8786-8813；`AnimatedDialog` 4027-4073；`def _log` 定位 25575。
- 未查：`_PerGroupSettings`(12667+)、`_PreviewRenderScheduler`(13212+) 内部实现、`ProfessionalWindow`、`_ExportVectorWorker`(19190+) 等被引用方细节。

四、未验与风险
- 未运行任何代码；KeyError/AttributeError 结论均为静态读码确认（引用点已逐行核对），非运行验证。
- Python 版本未核实：`_generate`(24325-24326) 用了 `zip(..., strict=True)`，需 3.10+，低版本会 TypeError。
- `self._log` 是否存在动态注入（如 __getattr__ 或 mixin）未验证；PreviewDialog 未定义 __getattr__，AnimatedDialog 也无。
- `fit_algo_combo.currentData()` 返回 None 的判断基于 PySide6 行为推断（addItems 不写 itemData），未实机确认。

五、待父代理决定
- 上述 1-4 与 7 是缺陷候选，是否合并进统一修复清单、以及是否要我补一次对 `_PerGroupSettings`/`_PreviewRenderScheduler` 契约的核对。若无需要，本段交付完毕。