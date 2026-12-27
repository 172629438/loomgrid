# UI 彻底重构 · 第 7 轮（密度收口 + 接线证据升级，2026-12-27）

第 6 轮留下的三条尾巴里，本轮收前两条：Pro Max 界面密度不持久化、紧凑档只是局部改两个数。

## 一、Pro Max 界面密度持久化

- `pro_max/ui_logic.py`：`defaults()` 新增 `density_mode: -1`（-1 跟随设计系统 / 0 标准 / 1 紧凑）；
  `validated_settings()` 只许 `-1 / 0 / 1`，其余 `ValueError("无效的界面密度模式（只允许 -1 / 0 / 1）")`。
- `pro_max/bridge/app.py`：`densityMode` Property（`notify=settingsChanged`）+ `setDensityMode(int)` Slot
  （写 `self._cfg["density_mode"]` → `_save()` → 重推 theme → `themeChanged` + `settingsChanged`）。
- `pro_max/qml/Main.qml`：`readonly property int densityMode: app.densityMode`（原来是局部 `property int densityMode: -1`，
  注释自述「bridge 没有密度持久化接口」）；三档菜单 `onTriggered: app.setDensityMode(-1/0/1)`，删掉 `win.densityMode = n`。
- `pro_max/app.py`：首屏 `theme_map(themeName, densityMode == 1)`，重启后首屏就是持久化的密度。

## 二、A5.1 两档密度度量对齐

规范 A5.1 表 20 行 → 20 行全部映射到 `theme_map` token（含区间值的「组内间距」：拆成上下限 `groupGapMin` 6/8 与 `groupGapMax` 8/12，复核 P0 后补）。

| 控件 | 紧凑 | 标准 | token |
|---|---:|---:|---|
| 菜单栏高度 | 26 | 30 | menuBarHeight |
| 主工具条高度 | 36 | 44 | toolbarHeight |
| 普通按钮高度 | 28 | 32 | controlHeight |
| 主操作按钮高度 | 32 | 36 | primaryHeight |
| 图标按钮 | 28 | 32 | iconButtonSize（新） |
| 输入框高度 | 28 | 32 | inputHeight（**修正**：紧凑原为 32，与下拉框同列都该 28） |
| 下拉框高度 | 28 | 32 | inputHeight |
| 复选框可见方框 | 16 | 18 | checkBoxSize（新） |
| 复选框交互高度 | 28 | 32 | controlHeight |
| 单选框直径 | 16 | 18 | checkBoxSize |
| 表头高度 | 28 | 32 | headerRowHeight（新） |
| 表格行高 | 26 | 32 | rowHeight |
| 树节点行高 | 26 | 32 | rowHeight |
| 日志行高 | 21 | 24 | logRowHeight（新） |
| 页签高度 | 32 | 38 | tabHeight |
| 底部操作栏 | 48 | 56 | bottomBarHeight（新） |
| 状态栏 | 22 | 26 | statusBarHeight |
| 工作区边距 | 12 | 16 | workspacePadding（新） |
| 组内间距（下限） | 6 | 8 | groupGapMin（新） |
| 组内间距（上限） | 8 | 12 | groupGapMax（新） |
| 滚动条交互宽度 | 12 | 14 | scrollbarWidth（新） |

## 三、桥级 compact 联动（theme.compact 真的变）

第 6 轮核实到 `theme_map()` 一直以 `compact=False` 调用 → `theme.compact` 恒 False，两程序的「紧凑」只改各自局部变量。

- **Pro**：`pro/bridge/app.py` 新增 `self._compact` + `setCompact(bool)` Slot（重推 `theme_map(self._theme_name, self._compact)` + `themeChanged`）；
  `setTheme` 也带 `self._compact`。`pro/qml/Main.qml`：`setCompactMode()` 末尾 `app.setCompact(compact === true)`；
  `resetLayout()` 里 `app.setCompact(false)`；`Component.onCompleted` 里 `app.setCompact(compactMode)`（启动按 workspaceSettings.density 恢复）。
- **Pro Max**：`_density_compact()` / `_theme_tokens()`；`skin`、`attach_engine`、`setTheme`、`setDensityMode` 四处改用 `_theme_tokens()` 或带 `density_compact` 的 `theme_map`。

## 四、QML 真消费点（新增 token 不只是存着）

- `pro/qml/FileListPanel.qml:33`：`dataRowHeight: theme.rowHeight`（原 `compactMode ? 28 : theme.rowHeight`）
- `pro/qml/FileListPanel.qml:35`：`headerRowHeight: theme.headerRowHeight`（原 `compactMode ? 28 : 32`）
- `pro/qml/Main.qml:406`：工具条 `implicitHeight: theme.toolbarHeight`（原 `win.compactMode ? 40 : theme.toolbarHeight`，40 与 A5.1 的 36 不符）
- `pro/qml/ExportConfirmDialog.qml:77`：`actionBarHeight: t.bottomBarHeight`（原硬编码 56）
- `pro_max/qml/FilePanel.qml:36,40,42`：`panelInset: theme.workspacePadding`、`effectiveRowHeight: theme.rowHeight`、`headerHeight: theme.headerRowHeight`
- `pro_max/qml/MonitorPanel.qml:154`：`panelInset: width < 320 ? 12 : theme.workspacePadding`

## 五、测试

`tests/test_density_round7.py`（新增 12 条）：

- `test_a51_density_table_matches_theme_tokens`：测试直接从 `notes/refactor/gpt-ui-redesign-2026-12-27.md` 的 A5.1 表读行（不手抄期望值），20 行逐项对照 `theme_map`（含组内间距区间上下限）；`test_a51_spec_table_fully_mapped` 保证 20 行一行不少且都有 token
- `density_mode` 默认值 / validated_settings 三值通过 + 越界抛 ValueError
- **行为级**：`test_bridge_persists_density_mode_across_restart`（真建 AppBridge → setDensityMode(1) → 读 JSON → 新 bridge 读回 1 → 0 → -1 全程）
- **行为级**：`test_bridge_ignores_invalid_density_mode`
- **行为级**：`test_promax_bridge_theme_follows_density`（`_theme_tokens()` 随 density_mode 变 compact / rowHeight / inputHeight）
- **行为级**：`test_promax_follow_system_theme_changes_state`（followSystemTheme() 真改 themeName 并写 dark_theme=False）
- Pro bridge `setCompact` 接线 / Pro Max QML 绑定 / 新增 token 的 6 处 QML 消费点

**踩坑**：测试里建 `QCoreApplication` 会让后面的 QML 测试（`test_preview_qml`，需要 QApplication）整进程 0xC0000409 崩掉；改为不建 app 实例（AppBridge 的 QTimer 不启动无需 app）。

## 六、标准 vs 紧凑截图

`tools/density_compare_shots.py pro|promax` → `build_release/ui_review/density/`：
`pro_standard.png` / `pro_compact.png` / `promax_standard.png` / `promax_compact.png` + `manifest.json`（记录 compactMode / dense / densityOverride / densityMode 实测）。

- 离屏平台要先 `_install_fonts`（否则全豆腐块）；`processEvents` 快循环截到淡入前空白 → 加了 ms 等待。
- 目视：四张布局完整，紧凑档菜单栏/工具条/表头明显变矮。

## 七、验收证据

- `python -m pytest tests -q` → **1397 passed**（1385 + 本轮新 12 条），199 subtests
- `tools/parity_pro.py` / `tools/parity_pro_max.py` → ALL GREEN
- `tools/e2e_pro.py` → 9/9 PASS；`tools/e2e_promax.py` → 8/8 PASS；`tools/user_walkthrough.py` → PASS
- 20:49:51 验收包（commit `0f6bf0f`，即复核 P0 修复后的 HEAD）全 rc=0；记录：`notes/refactor/acceptance-bundle-2026-12-27.md`，机读副本已同步
- 代码提交：`eb9139b`（实现）→ `974fc04`（测试 + 截图工具）→ `27f8e1a`（记录 + 首次 acceptance）→ `0f6bf0f`（复核 P0：groupGap 两 token + A5.1 表解析测试）

## 仍未做

- `Pro / Pro Max` 的 MappingDialog 等仍是两份实现（未合并成共享组件）
- C15「策略来源」字段（bridge tree 无来源数据 → 恒显示「来源未记录」）
- 日志行高 / 滚动条宽度 / 复选框大小 / 图标按钮 四个新 token 目前 0 处 QML 引用（只存未用；本轮真消费的是 headerRowHeight / bottomBarHeight / workspacePadding）
- Pro 的密度菜单只有 标准 / 紧凑 两项（没有「跟随设计系统」项；resetLayout 会回到 -1）
- 紧凑档视觉细节还需一轮细看（这次只改了度量与几处消费点）

---

> 第 8 轮（遗留清零）已逐条闭合本节：已做的见 `ui-redesign-round8-2026-12-27.md`；不合并的（MappingDialog 两份实现）见 `ui-redesign-mappingdialog-merge-ruling-2026-12-27.md` 裁定。
