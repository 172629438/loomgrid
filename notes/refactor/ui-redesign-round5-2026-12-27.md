# UI 彻底重构 · 第 5 轮（收口轮，2026-12-27）

最后一轮：策略管理（Pro + Pro Max）、Pro Max 辅助窗、缺字形清零。

| 批 | 内容 | commit |
|---|---|---|
| 批 17 | **Pro 充放时段策略管理** `pro/qml/strategy/StrategyManager.qml` 1893→3579 行 + `StrategyWindow.qml`：左 省份树（搜索）+ 右 策略详情；顶部 新建省份/重命名/编辑省份/更多；底部 删除省份/取消/确定。外带缺字形：PreviewNumber ▴▾→＋－、TourOverlay ▶→→ | `65c65b6` |
| 批 18a | **Pro Max 充放时段策略管理** `StrategyManager.qml` 766→2748 行 + `StrategyWindow.qml`：顶部工具栏（新建省份/编辑省份/更多/导入/导出策略）+ 说明条 + 左 省份/策略组树 + 右 详情 | `829683f` |
| 批 18b | Pro Max 策略二级窗：`StrategyButton` / `ProvinceStrategyEditDialog` / `GroupPeriodEditDialog` / `PeriodEditDialog` | `e18c490` |
| 批 19 | **Pro Max 辅助窗** `auxiliary/*`：AuxiliaryWindow（191→451 行）/ AuxiliaryHost / ProfessionalModeDialog / PVFeedbackDialog / PVMonthMatchDialog / SimulationConfigDialog | `7d644df` |

## 本轮修掉的

- `test_promax_ui5` 的最小尺寸锚：550×420 → 800×540（C15 两栏布局）。
- shot 脚本：策略管理截图找不到窗口 → 先找 `StrategyManager` 对象，窗口没出现就 `QMetaObject.invokeMethod(openManager)` 兜底（模拟点击在页签内没生效）。
- 缺字形全库清零（全 QML 扫 `▾ ◂ ▸ ◀ ▶ ▴` 零命中）。
- **复核捉到的 P0（3ca3a27）**：`StrategyButton` 裸读 `skin.radiusCtl / fControl / controlHeight / onAccent …`，而 `pro_max/bridge/app.py` 的 `skin` 只导出旧别名 → e2e_promax 每个场景 5 条 `Unable to assign [undefined]`，截图里「取消」是黑块。修法：`skin` 先 `dict(theme_map)` 再叠旧别名（+ fsLg/radSm）。修后 **e2e_promax warnings 0**、promax 策略管理截图正常。

## 验收证据

- `pytest tests -q` → **1379 passed**（`build_release/pytest-redesign-round5.txt`）
- `e2e_pro` → 9/9；`e2e_promax` → **8/8 PASS**
- 截图：pro/pro_light 各 12 张、promax/promax_light 各 15 张（深/浅重拍）
- `acceptance_bundle --with-walkthrough` → 刷新 `build_release/acceptance-latest.json`
- `HEAD == origin/main`（见 push 后）

## 收口状态：五个轮次的 UI 重构完成

设计系统（theme + LgBtn + DesignGallery）→ 两个主窗 → 映射/确认 → 专业分析 → 预览 → 策略管理 → 辅助窗。
全量：pytest 1379、e2e 9/9+8/8、user_walkthrough PASS、acceptance 全 rc=0、四个 ui_review 目录深浅各一套。

## 仍未做（小尾巴）

- 界面密度（标准/紧凑）切换未接线（theme_map 的 compact 参数已在，UI 未接）
- 「主题跟随系统」未做（现默认浅色、手动切换）
- 小部分旧文件名/重复实现仍在（Pro 与 Pro Max 各一套 MappingDialog 等，未合并为共享组件）

---

> 第 8 轮（遗留清零）已逐条闭合本节：已做的见 `ui-redesign-round8-2026-12-27.md`；不合并的（MappingDialog 两份实现）见 `ui-redesign-mappingdialog-merge-ruling-2026-12-27.md` 裁定。
