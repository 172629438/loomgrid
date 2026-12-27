# UI 彻底重构 · 第 9 轮（清最后 5 条，2026-12-27）

第 8 轮「仍未做」里还剩的最后几条，本轮逐条清掉（或给出可复现的结论）。

## 一、紧凑档 27 张截图逐张过目

- 共 27 张（`pro_compact` 12 + `promax_compact` 15）。用 `skills/vision-assist/vision.py` 逐张跑了一遍
  （问：文字截断/重叠/溢出边框？布局异常？），结果存在 `build_release/ui_review/compact_vision_review.txt`。
- 结果：**20 张回「无异常」**；3 张报问题，逐张与同窗口的标准版对比后均为**非本轮问题**：
  - `pro_compact/pro_03_preview.png`「数据摘要区底部文字只露顶部」→ 面板内容滚动区裁切，标准版同位置一样（且内容可滚）；
  - `promax_compact/pro_max_03_preview_curve.png`「纵轴标签负荷/电量重叠」→ 纵轴本就是一个竖排的「负荷值」，标准版一致（视觉模型误读）；
  - `promax_compact/pro_max_03_preview_strategy.png`「计费容量线复选框被截」→ 右侧设置面板滚动区边界，标准版同位置也只露出标题（可滚）。
  剩下 4 条（02_mapping / 06_notice_done / 05e_strategy_manager / 07_result_done）模型把思考过程也输出了、没给单行结论；这 4 张人工逐张看过，无问题。
- 另一张 `pro_compact/pro_02_mapping.png` 左下角「处理日志」半截是**弹层盖住主窗背景**（见第二节）。

## 二、映射窗底部「处理日志 / 取消处理」被截：不是缺陷

- 取证：写了探针脚本找独立映射窗口 → `toplevels` 里根本没有「配置字段映射」这个顶层窗口
  （只有主窗 `LoomGrid Pro — 负荷曲线批量生成` 与 4 个策略窗），`state=mapping` 时映射对话框是**主窗内的内嵌弹层**（`_find_child_visible(root, 'MappingDialog')`）。
- 于是 `pro_02_mapping.png` 抓的是 root（主窗）：弹层铺在主窗上，底下主窗的「处理日志」折叠栏只露出半截 → 正常遮挡，不是文字被截的 UI 缺陷。
- 对话框自身的内容（标题、列映射表、底部按钮「跳过此文件/取消全部/确认」）都是完整的。
- 代码上的旁证进测试：`test_mapping_dialog_is_embedded_modal_not_a_toplevel_window`（MappingDialog.qml 根是 `Dialog`、Main.qml 里有 `MappingDialog {` 顺嵌实例、ui_review_shots 抓的是 root）。
- 结论：**不是缺陷，不改**（第 8 轮误记为「既有现象」）。

## 三、Pro Max 映射/导出面板几何落盘（run_dialogs _cfg 恒 None）

- 第 8 轮把 `run_dialogs` / `strategy_bridge` 的几何存取改为 `ui.window_state.get/set_window_geometry`；
  但 `PanelBridge._cfg` 取的是 `MappingSession.cfg`（映射历史对象，现网恒 None）→ 几何存取仍提前 return。
- 本轮：`PanelBridge` 新增 `_geom_cfg`（与 `_cfg` 分开）+ `set_geometry_store()`；`RunDialogRouter.set_geometry_store()` 把它注入 mapping/export 两面板；
  `AppBridge.__init__` 构造路由器后用 `_BridgeGeometryStore(self)`（把 AppBridge 的 `_cfg` 字典 + `_save()` 包成 ui.window_state 认可的 cfg）注入。
- 测试 `tests/test_round9_leftovers.py`：无 store → `{}`；有 store → `saveGeometry` 写进字典并调 save、`geometry()` 读回；AppBridge 注入后重启读回同一几何。

## 四、import_builtin 短名/后缀名判重（不再双行）

- 根因：`PROVINCE_TARIFF_DB` 用短名（浙江），`services/tou.PROVINCE_TOU` 用带后缀名（浙江省），`Config.provinces()` 是并集 → 直接比字符串时「浙江」不会被跳过 → 导入后同省两行。
- 修法：`pro_max/model/strategy.py` 新增 `_province_name_key()`（去空白 + 去行政后缀，只用于判重不改显示名）；
  `import_builtin()` 用归一化集合判重，并在导入成功后把该归一化键加进集合（同一批导入里两个近名也只进一个）。
- 测试 `test_import_builtin_skips_suffix_equivalent_province`：已有「浙江省」时导入「浙江」→ skipped=1、imported=0、配置里不出现「浙江」。
- **真实数据形态实测**（复核提醒）：`Config.provinces()` = `PROVINCE_TOU`（33 个带后缀名）+ 自定义 的并集，tariff_db 是 32 个短名 → 归一化后 **skip 29 / import 3（河北、蒙东、蒙西）**。
  即「导入内置策略」在完整内置库下从「再加 32 个重复行」变成「只补 3 个缺的」；提示文案也改成「已有同名省份（内置/自定义，未覆盖）」。测试 `test_import_builtin_with_real_union_skips_suffixed_duplicates` 钉住该行为。

## 五、e2e_pro 18 条 QSettings warnings

- 原因：e2e_pro 的 `--one` 子进程没设 `organizationName`，QML `Settings`（pro/qml/Main.qml:136）初始化失败报两条（×9 场景）。
- 修法：`tools/e2e_pro.py` 的 `--one` 分支建完 QGuiApplication 后补 `setOrganizationName('LoomGrid')` + `setApplicationName('LoomGrid Pro')`（与 production pro/app.py:55-56 一致）。
- 结果：重跑 e2e_pro 9/9 PASS，warnings **0**。

## 六、C15 import_builtin 落盘断言

- `tests/test_round8_leftovers.py` 的 `_ImportCfg` 补 `save()`（计数）并在 `add_group` 里调用，断言 `save_calls >= 1`。

## 七、验收证据

- 新增测试：`tests/test_round9_leftovers.py` 5 条（归一化名、真实并集判重、PanelBridge 几何往返、AppBridge 注入重启读回、MappingDialog 内嵌弹层链与抓图方式）

- `python -m pytest tests -q` → **1409 passed**（1403 + 本轮新 6 条），199 subtests
- `tools/parity_pro.py` / `tools/parity_pro_max.py` → ALL GREEN
- `tools/e2e_pro.py` → 9/9 PASS（warnings **0**）；`tools/e2e_promax.py` → 8/8 PASS（warnings 0）；`tools/user_walkthrough.py` → PASS
- 21:49:06 验收包（commit `b9e7823`，复核跟进后）全 rc=0；记录：`notes/refactor/acceptance-bundle-2026-12-27.md`，机读副本已同步
- 代码提交：`beb7ab0`（实现）→ `602ac82`（测试 + 记录）→ 复核跟进（策略导入提示文案/真实并集测试/内嵌弹层测试）→ docs

## 仍未做

- 本轮无新增未做项。
