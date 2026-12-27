# UI 彻底重构 · 第 6 轮（小尾巴：界面密度核实 + 跟随系统主题，2026-12-27）

## 一、界面密度：两程序都已接线（核实结论）

设计规范 A5.1「两档密度：默认标准，视图 → 界面密度 可切紧凑」。

- **Pro**：`pro/qml/Main.qml` 有 `densityOverride`（-1 跟随主题 / 0 标准 / 1 紧凑）→ `compactMode`；
  `MainMenuBar.qml` 视图 → 界面密度（标准 / 紧凑）→ `densityRequested(bool)` → `win.setCompactMode(compact)`；
  `compactMode` 被主窗 / 菜单 / 文件队列（`FileListPanel.qml:34,37,559` 的行高与 `Main.qml:402` 工具条高度）消费；偏好写入 `workspaceSettings.density`。
- **Pro Max**：`pro_max/qml/Main.qml` 有 `densityMode` → `dense` → `FilePanel.dense`（7 处）/ `MonitorPanel.dense`（6 处）；
  菜单 视图 → 界面密度（跟随设计系统 / 标准 / 紧凑）三档。
- 结论：**之前几轮报告里写的「密度未接线」是错的**——第 1 轮（批 8/9）GPT 代码里已接。本轮已实测确认（代码消费点 + 菜单）。

## 二、跟随系统主题（本轮补上的最后一块）

- `lgui/theme.py` 新增 `system_theme(default='light')`：
  读 `HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize\AppsUseLightTheme`
  （1 = 浅色 / 0 = 深色）；读不到（非 Windows / 注册表异常）回退 `default`。
  本机实测：`AppsUseLightTheme = 0` → `system_theme() == 'deep'`。
- **Pro**：`PreviewAppBridge.followSystemTheme()` slot（`system_theme('light')` → `setTheme`）；
  菜单 `视图 → 主题 → 跟随系统` 由原来的禁用「（暂不可用）」改成可点，经 `followSystemThemeRequested` 信号接到 `app.followSystemTheme()`。
- **Pro Max**：`AppBridge.followSystemTheme()` slot；`Main.qml` 主题子菜单新增「跟随系统」项。
- **Pro 启动即跟随系统**：`pro/app.py` 用 `theme_map(system_theme())`，`PreviewAppBridge._theme_name` 也用 `system_theme('light')` → 开机就是系统深浅（本机 deep）；`theme_map()` 函数自身的默认仍是 `'light'`（第 1 轮验收口径）。
- **Pro Max**：默认主题仍来自配置 `dark_theme`（旧有偏好），主题菜单里可点「跟随系统」立即切换并写回配置。
- 新测试 `tests/test_theme_system.py`（6 条）：注册表 1/0 映射、异常回退、Pro/Pro Max 菜单接线、密度菜单存在。

## 三、验收证据

- `python -m pytest tests -q` → **1385 passed**（原 1379 + 新测试 6 条）
- `e2e_pro` → 9/9；`e2e_promax` → 8/8
- commit `53c9a33`（接线）→ `1cf8af3`（Pro 启动主题跟随系统）→ `021c556`（验收包刷新，纯文档）
- 20:06:54 验收包在 `1cf8af3` 上重跑：pytest 1385 passed rc=0、parity_pro / parity_pro_max ALL GREEN、e2e_pro 9/9、e2e_promax 8/8、user_walkthrough PASS（`notes/refactor/acceptance-bundle-2026-12-27.md`，机读副本已同步）
- HEAD == origin/main（本轮末笔文档提交后 push，以 `git log -1` 为准）

## 仍未做

- Pro / Pro Max 的 MappingDialog 等仍是两份实现（未合并成共享组件）
- C15「策略来源」字段（bridge tree 无来源数据 → 恒显示「来源未记录」）
- Pro Max 的界面密度不持久化（bridge 无密度持久化接口，重启回默认；Pro 已写 workspaceSettings.density）
- 「界面密度」的紧凑档视觉还有细节未打磨（目前改的是行高/工具条高度等指标，基于 theme compact 值）

---

> 第 8 轮（遗留清零）已逐条闭合本节：已做的见 `ui-redesign-round8-2026-12-27.md`；不合并的（MappingDialog 两份实现）见 `ui-redesign-mappingdialog-merge-ruling-2026-12-27.md` 裁定。
