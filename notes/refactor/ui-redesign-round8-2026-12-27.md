# UI 彻底重构 · 第 8 轮（遗留清零：三档密度 / token 消费 / C15 来源 / 共享化裁定，2026-12-27）

第 5–7 轮「仍未做」清单逐条处理：能做的做完，不该做的出裁定。

## 一、Pro 密度菜单补「跟随设计系统」（三档对齐 Pro Max）

- `pro/qml/MainMenuBar.qml`：新增 `required property int densityOverride` 与 `signal densityFollowRequested()`；「界面密度」菜单第一项「跟随设计系统」（`checked: root.densityOverride < 0`，`onTriggered: root.densityFollowRequested()`），标准 `checked: root.densityOverride === 0`，紧凑 `checked: root.compactMode`。
- `pro/qml/Main.qml`：新增 `function setDensityFollow()`（densityOverride=-1 + workspaceSettings.density=-1 + app.setCompact(false)）；
  `resetLayout()` 改调 `setDensityFollow()`（去掉重复三行）；`onDensityFollowRequested: win.setDensityFollow()`；菜单传 `densityOverride: win.densityOverride`。

## 二、4 个「只存未用」的 token 接进 QML

| token | Pro 消费点 | Pro Max 消费点 |
|---|---|---|
| logRowHeight | Main.qml 日志 delegate `height: Math.max(theme.logRowHeight, implicitHeight)` | MonitorPanel.qml 日志行 `height: Math.max(theme.logRowHeight, …)` |
| scrollbarWidth | Main.qml 日志 `ScrollBar { width: theme.scrollbarWidth }` | MonitorPanel.qml 日志滚动条 `width: theme.scrollbarWidth` |
| checkBoxSize | Main.qml 快速模式 `indicator.width/height: theme.checkBoxSize` | Main.qml 快速模式 `indicator.width/height: theme.checkBoxSize` |
| iconButtonSize | — | MonitorPanel.qml 日志「…」按钮 `implicitWidth/Height: theme.iconButtonSize`（原 30×controlHeight） |

## 三、紧凑档对话框/预览窗截图

- `tools/ui_review_shots.py` 新增 `--compact` 开关（Pro：`bridge.setCompact(True)`；Pro Max：`b.setDensityMode(1)`），输出加 `_compact` 后缀目录。
- 实跑：`python tools/ui_review_shots.py pro --compact` → `build_release/ui_review/pro_compact/` 12 张（ok=12 err=0）；
  `... promax --compact` → `build_release/ui_review/promax_compact/` 15 张（ok=15 err=0）。
- 目视抽查 pro_02_mapping / pro_03_preview / promax_compact 主窗：与标准版一致，未见紧凑档专属回归；
  映射窗底部「处理日志 / 取消处理」文字被截一半的现象在标准版同位置也有（既有现象，不是本轮引入）。

## 四、C15「策略来源」字段（补上真实数据）

- `pro_max/model/strategy.py`：`StrategyService._province_source(name)` 按真实配置判标签——`get_province_data(name)` 返回的 dict 里 `imported` → 「已导入」、`builtin` → 「内置」、其余 → 「自定义」、取不到 → 「来源未记录」；`tree()` 每个省份行新增 `source`；`import_builtin()` 导入的省份写 `imported = True`（随 add_group 的 save 落盘）。
- `pro_max/qml/strategy/StrategyManager.qml`：`sourceText(row)` 读 `row.source`（原来恒「来源未记录」）；tree 省份行带 `source`；
  两处调用点改为 `root.sourceText(treeRow.modelData)` / `root.sourceText(currentRow)`。

## 五、MappingDialog 等两份实现：裁定不合并

见 `notes/refactor/ui-redesign-mappingdialog-merge-ruling-2026-12-27.md`（实测行数与 MD5 全部分叉、数据契约不同、无等价性回归网、成本≫收益；
逻辑层 `core.ingest` 已共享；将来若要合，先满足三条判据）。

## 六、测试小瑕

- `tests/test_density_round7.py`：`_numbers` 对比时，单 token 行要求两个数相等（28×28 两维都验：`len(set(cn)) == 1`）；
  `_a51_rows()` 改为从标题行逐行读、遇到表格结束即停（去掉 `text[start:start+4000]` 滑窗）。
- 新增 `tests/test_round8_leftovers.py` 5 条：Pro 三档菜单接线、4 token 消费、C15 来源标签（自定义/已导入/内置）、来源不靠名字猜、QML 读 source。

## 六·补、顺手修的既有缺陷：Pro Max 窗口几何从未落盘

- 现象：`ui_review_shots --compact` 跑 promax 时打出 `AttributeError: 'Config' object has no attribute 'set_window_geometry'`。
- 根因：`pro_max/bridge/strategy_bridge.py` 与 `run_dialogs.py` 调 `self._cfg.get_window_geometry(...)` / `.set_window_geometry(...)`，
  但 `services.config.Config` 早已没有这两个方法（窗口几何拆到 `ui/window_state.py` 的模块函数）。两端都在 try/except 里 → 只记日志，几何永远读不到也写不进。
- 修复：两处改调 `ui.window_state.get_window_geometry(cfg, key)` / `set_window_geometry(cfg, key, QByteArray)`；
  `tests/test_promax_ui5.py` 的 FakeConfig 补 `.cfg` / `_lock` / `save()`（与真 Config 同接口）——原有 roundtrip 测试走新路径通过。
- 提交 `aee6004`。

## 七、验收证据

- `python -m pytest tests -q` → **1403 passed**（1397 + 本轮新 6 条），199 subtests
- `tools/parity_pro.py` / `tools/parity_pro_max.py` → ALL GREEN
- `tools/e2e_pro.py` → 9/9 PASS；`tools/e2e_promax.py` → 8/8 PASS；`tools/user_walkthrough.py` → PASS
- 验收包在修复后的代码提交 `aee6004` 上重跑全 rc=0（时间为准见 `notes/refactor/acceptance-latest-2026-12-27.json` 的 generated_at）；记录：`notes/refactor/acceptance-bundle-2026-12-27.md`，机读副本已同步
- e2e_pro 报告有 18 条 warnings，全是 `QML Settings: Failed to initialize QSettings`（离屏临时环境无 organization 所致，既有）；e2e_promax 0 条
- 代码提交：`a488ae1`（实现）→ `9278c13`（测试 + 工具 + 裁定文档）→ `65a044c`（复核跟进：C15 测试补强 + 裁定书行数改正）→ `aee6004`（Pro Max 窗口几何存取改走 ui.window_state）

## 仍未做

- 紧凑档视觉只抽看了 pro_02_mapping / pro_03_preview / promax 主窗；其余 24 张未逐张目视
- 映射窗底部「处理日志 / 取消处理」文字被截一半在标准版同样存在（既有现象，未修）
- MappingDialog 等两份实现不合并（已裁定，见裁定文档；将来要合先满足三条判据）
- **新发现（未修）**：`Pro Max` 的 `run_dialogs` 这条路径的 `_cfg` 在现网运行时恒为 `None`（`pro_max/pipeline/runner.py` 的 mapping/export payload 没带 `cfg`/`config_manager`，`bridge/app.py:1365/1386` 原样透传拿到 None）→ `MappingBridge`/`ExportBridge` 的几何存取在 `if not self._cfg: return` 处提前返回，仍是空操作。修复需给 pipeline payload 补 cfg 键（会改到任务负载结构），本轮未动，记待办。
- **新发现（未修）**：`pro_max/analysis/tariff_data.PROVINCE_TARIFF_DB` 的键是短名（浙江/江苏…），`services/tou.PROVINCE_TOU` 的键带后缀（浙江省/江苏省…）；
  `Config.provinces()` 是两者并集，所以 `import_builtin()` 的 `existing = set(provinces())` 不会跳过「浙江」→ 可能出现「浙江（已导入）+ 浙江省（内置）」双行。
  设计规范明写「禁止在 UI 重构时直接合并 上海 / 上海市」，所以本轮不自动改名，只记录待业务侧裁定。


---

> 第 9 轮（ui-redesign-round9-2026-12-27.md）已把上面的「仍未做」逐条清掉：紧凑 27 张过目无异常、映射窗截字结论为弹层遮挡非缺陷、run_dialogs 面板几何落盘、import_builtin 归一化判重、e2e_pro warnings 归零、C15 save 断言补上。
