# 键盘与无障碍（QML 层）— 盘点与约定

> 盘点工具：`python tools/qml_a11y_scan.py`（`--json` 出机器可读）。当前：**交互控件 470 个 · Accessible.name 80 处 · focusPolicy 23 处 · Keys 处理 27 处 · Shortcut 38 条**。

## 1. 约定（改动 qml_kit / 对话框时照着做）

- **可读名称**：自定义可交互控件用 `Accessible.name` 报出语义名；`qml_kit` 的 LgButton / LgTextField / LgCheck / LgRadio / LgCombo / LgSlider / LgSpin / LgMenuItem 已内置默认值（按钮/菜单名去 `&` 助记符）。
- **勾选态**：LgCheck / LgRadio 同步 `Accessible.checkable` / `Accessible.checked`。
- **忙碌态**：LgButton `busy` 时 `Accessible.description` 报「处理中」，`Accessible.onPressAction` 等同点击（禁用在 busy 时不触发）。
- **焦点**：可交互控件 `focusPolicy: Qt.StrongFocus`（qml_kit 内置），焦点环用 `visualFocus` 绘制（键盘可见、鼠标点击不亮）。
- **Esc 优先关弹层**：Popup 默认 `closePolicy` 含 CloseOnEscape；窗口级 Esc Shortcut 用 `enabled` 排除 `popup.opened` 的情况（见 SolutionWizard）。
- **快捷键不写死**：用 `Action { shortcut: ... }` 或 `Shortcut { sequence: ... }`；同一窗口内不要重名。

## 2. 快捷键清单（tools/qml_a11y_scan.py 提取）

| 序列 | 位置 |
|---|---|
| Ctrl+V | pro_max/qml/Main.qml:788 |
| Ctrl+Return | pro_max/qml/Main.qml:795 |
| Ctrl+R | pro_max/qml/Main.qml:802 |
| Escape | pro_max/qml/Main.qml:809 |
| Ctrl+S | qml_kit/StrategyStudio.qml:684 |
| Escape | pro/qml/ExportConfirmDialog.qml:614 |
| Escape | pro_max/qml/RunDialogs.qml:374 |
| Escape | pro/qml/MappingDialog.qml:2715 |
| Ctrl+Return | pro/qml/MappingDialog.qml:2723 |
| Ctrl+F | pro/qml/MappingDialog.qml:2733 |
| Esc | pro/qml/Main.qml:414 |
| Ctrl+1 / Ctrl+2 / Ctrl+3 / Ctrl+4 | pro/qml/PreviewDialog.qml:748/758/768/780 |
| Ctrl+P | pro/qml/PreviewDialog.qml:792 |
| Escape | pro/qml/PreviewDialog.qml:806 |
| Ctrl+T / Ctrl+Q | pro/qml/MainMenuBar.qml:406/414 |
| Escape | pro_max/qml/PreviewDialog.qml:780 |
| Ctrl+1 … Ctrl+4 | pro_max/qml/PreviewDialog.qml:800/806/812/818 |
| Left / Right | pro_max/qml/PreviewDialog.qml:824/835 |
| Ctrl+Z / Ctrl+Y | pro/qml/strategy/StrategyManager.qml:1744/1753 |
| Escape | pro_max/qml/strategy/StrategyWindow.qml:554 |
| Escape | pro/qml/ProfessionalModeDialog.qml:76 |
| Ctrl+2 / Ctrl+3 / Ctrl+4 / Ctrl+Return | pro_max/qml/ProfessionalWindow.qml:489/495/501/507 |
| Ctrl+Z / Ctrl+Y | pro_max/qml/strategy/GroupPeriodEditDialog.qml:399/411 |
| Escape | pro/qml/strategy/StrategyWindow.qml:443 |
| Escape | pro_max/qml/auxiliary/AuxiliaryWindow.qml:338 |
| Escape | pro_max/qml/solution/SolutionWizard.qml（本轮新增；弹层打开时先关弹层） |

## 3. Tab 顺序

- Qt Quick 默认按声明顺序在可聚焦控件间 Tab；弹层（Popup / Dialog）打开时键盘焦点被弹层接管。
- qml_kit 的可聚焦控件（LgButton / LgTextField / LgCheck / LgRadio / LgCombo / LgSlider / LgSpin）已显式 `focusPolicy: Qt.StrongFocus`，Tab 可达。
- 本轮未逐窗口手排 `KeyNavigation.tab`；若某个弹窗 Tab 跳序，优先在 QML 里给相邻控件加 `KeyNavigation.tab: nextControlId`，不要改动 qml_kit。

## 4. i18n 与无障碍的关系

- 读屏名称优先来自 `Accessible.name`（默认取控件 text / placeholderText / displayText），qsTr 化后这些字符串随语言切换。
- 文案改动后跑 `python tools/i18n_build.py` 重新生成 `.ts/.qm`。