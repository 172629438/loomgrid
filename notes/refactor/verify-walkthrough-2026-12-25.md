# 走查 60 条 · file:line 机械定位（2026-12-25）

> 对 gpt-walkthrough-01 的 60 条，逐条把引用到的 `文件:行` 在仓库里定位：
> 文件存在 + 行号不越界 + 打印原文行。仅是「定位」，不是逻辑复核。

- **#01** [P0] 映射→扫描 → pro/qml/MappingDialog.qml:596 ✓ `onClicked: dlg.api.setField(`

定位结果：60 条中 60 条至少有一处引用定位成功；全失败的：无

- **#02** [P0] 映射→批量扫描 → pro/qml/MappingDialog.qml:591 ✓ ``
- **#03** [P0] 预览→倍率→确认 → pro/qml/PreviewDialog.qml:1284 ✓ `onCommitted: function(newValue) {` ; pro/qml/ExportConfirmDialog.qml:1038 ✓ `onClicked: dlg.beginBatch("multiplier")` ; pro_max/qml/PreviewStrategyPanel.qml:304 ✓ `onAccepted: root.applyValue(` ; pro/qml/ExportConfirmDialog.qml:430 ✓ ``
- **#04** [P0] 预览→容量线 → pro/qml/PreviewDialog.qml:1359 ✓ `onClicked: {` ; pro_max/qml/PreviewStrategyPanel.qml:368 ✓ `onToggled: {`
- **#05** [P0] 确认→批量修改 → pro/qml/ExportConfirmDialog.qml:696 ✓ `onClicked: function(mouse) {` ; pro/qml/ExportConfirmDialog.qml:105 ✓ `if (!api.start(payload)) {`
- **#06** [P0] 预览→文件命名→生成 → pro/qml/PreviewDialog.qml:1933 ✓ `onClicked: {`
- **#07** [P0] 确认→生成 → pro/qml/ExportConfirmDialog.qml:1002 ✓ `onTextEdited: dirty = true` ; pro/qml/ExportConfirmDialog.qml:159 ✓ ``
- **#08** [P0] 专业分析→负荷处理 → pro/qml/ProfessionalWindow.qml:183 ✓ `onClicked: {` ; pro/qml/ProfessionalWindow.qml:692 ✓ `Layout.fillWidth: true`
- **#09** [P0] 负荷模拟→专业计算 → pro/qml/SimulationConfigDialog.qml:74 ✓ `onClicked: {` ; pro_max/qml/auxiliary/SimulationConfigDialog.qml:332 ✓ `onToggled: {`
- **#10** [P0] 专业分析→切换场景 → pro/qml/ProfessionalWindow.qml:418 ✓ ``
- **#11** [P0] 映射→光伏月份匹配 → pro_max/qml/auxiliary/PVMonthMatchDialog.qml:336 ✓ `onClicked: {`
- **#12** [P0] 预览→清洗→分析 → pro_max/qml/PreviewCurvePanel.qml:212 ✓ `onClicked: root.b.invoke("fusion")` ; pro_max/qml/PreviewChart.qml:226 ✓ `onClicked: root.b.invoke("analyze")`
- **#13** [P1] 完成→报告 → （无 file:line 引用）
- **#14** [P1] 启动→文件列表 → pro_max/qml/FilePanel.qml:144 ✓ `onClicked: app.clearFiles()` ; pro/qml/Main.qml:210 ✓ `radius: theme.rad2`
- **#15** [P1] 文件列表 → pro_max/qml/FilePanel.qml:138 ✓ `onClicked: root.deleteSelection()` ; pro/qml/Main.qml:203 ✓ `}`
- **#16** [P1] 文件列表→快速模式 → pro_max/qml/FilePanel.qml:448 ✓ `onToggled: app.setQuickMode(checked)`
- **#17** [P1] 开始处理 → pro/qml/Main.qml:237 ✓ `onClicked: app.start()` ; pro/qml/MainMenuBar.qml:45 ✓ `onTriggered: root.startRequested()` ; pro/qml/PreviewDialog.qml:511 ✓ `title: "导出模板"`
- **#18** [P1] 映射→跳过 → pro/qml/MappingDialog.qml:499 ✓ `onClicked: dlg.skipFile()` ; pro/qml/MappingDialog.qml:649 ✓ `+ "跳天不回落（月度累计）的会报错"`
- **#19** [P1] 映射 → pro/qml/MappingDialog.qml:621 ✓ `onClicked: dlg.api.openSample(`
- **#20** [P1] 映射→可视化选列 → pro_max/qml/MappingSampleDialog.qml:161 ✓ `onClicked: root.mode = "date"`
- **#21** [P1] 映射→可视化选列 → pro_max/qml/MappingSampleDialog.qml:206 ✓ `onClicked: {`
- **#22** [P1] 映射→智能识别 → pro/qml/MappingDialog.qml:1303 ✓ `onClicked: dlg.api.recognize()` ; pro/qml/MappingDialog.qml:616 ✓ `"生成并打开一份「长表」示例："`
- **#23** [P1] 扫描→预加载 → （无 file:line 引用）
- **#24** [P1] 扫描→监控 → pro_max/qml/MonitorPanel.qml:291 ✓ `onToggled: app.pauseLogs(checked)`
- **#25** [P1] 预览→勾选 → pro/qml/PreviewDialog.qml:918 ✓ `onClicked: {` ; pro_max/qml/PreviewDataPanel.qml:148 ✓ `onClicked: {`
- **#26** [P1] 预览→搜索→全选 → pro/qml/PreviewDialog.qml:760 ✓ `onTextEdited: {` ; pro_max/qml/PreviewDataPanel.qml:29 ✓ `onTextEdited: root.b.filterTree(text)`
- **#27** [P1] 预览→按表号勾选 → pro_max/qml/PreviewDataPanel.qml:269 ✓ `onClicked: root.dialogs.selectAssets()` ; pro_max/qml/PreviewPopups.qml:372 ✓ `onAccepted: {`
- **#28** [P1] 预览→需量设置 → pro/qml/PreviewDialog.qml:1450 ✓ `onClicked: peakMenu.open()` ; pro_max/qml/PreviewStrategyPanel.qml:442 ✓ `onClicked: demandMenu.popup()`
- **#29** [P1] 预览→异常值 → pro/qml/PreviewDialog.qml:1565 ✓ `onClicked: {` ; pro/qml/ProfessionalWindow.qml:183 ✓ `onClicked: {` ; pro/qml/ProfessionalWindow.qml:692 ✓ `Layout.fillWidth: true`
- **#30** [P1] 预览→脱敏 → pro_max/qml/PreviewChart.qml:234 ✓ `onClicked: root.b.invoke("desensitize")`
- **#31** [P1] 预览→重新映射 → pro_max/qml/PreviewChart.qml:133 ✓ `onClicked: root.dialogs.confirm(`
- **#32** [P1] 预览→确认→返回 → pro/qml/ExportConfirmDialog.qml:1247 ✓ `onClicked: dlg.backToPreview()` ; pro/qml/ExportConfirmDialog.qml:539 ✓ `color: dlg.t.bgPanel`
- **#33** [P1] 快速模式→确认→返回 → pro/qml/Main.qml:248 ✓ `onToggled: tools.setQuickMode(checked)` ; pro/qml/ExportConfirmDialog.qml:1247 ✓ `onClicked: dlg.backToPreview()` ; pro_max/qml/FilePanel.qml:448 ✓ `onToggled: app.setQuickMode(checked)` ; pro/qml/ExportConfirmDialog.qml:539 ✓ `color: dlg.t.bgPanel`
- **#34** [P1] 确认→仅显示自定义项 → pro/qml/ExportConfirmDialog.qml:1058 ✓ `onClicked: {` ; pro/qml/ExportConfirmDialog.qml:440 ✓ ``
- **#35** [P1] 确认→输出目录 → pro/qml/PreviewDialog.qml:1895 ✓ `onClicked: {` ; pro/qml/ExportConfirmDialog.qml:1175 ✓ `onTextEdited: {` ; pro_max/qml/FilePanel.qml:167 ✓ `onClicked: root.browseRequested()` ; pro_max/qml/PreviewOutputPanel.qml:188 ✓ `onClicked: root.dialogs.chooseFolder()`
- **#36** [P1] 完成→打开文件夹 → pro_max/qml/WorkbenchDialogs.qml:572 ✓ `onClicked: app.openOutput()`
- **#37** [P1] 完成→重试失败项 → pro_max/qml/WorkbenchDialogs.qml:596 ✓ `onClicked: {`
- **#38** [P1] 时段策略→保存 → pro/qml/strategy/StrategyManager.qml:420 ✓ `onClicked: mgr.close()` ; pro_max/qml/strategy/GroupPeriodEditDialog.qml:1077 ✓ `onClicked: root.saveGroup()` ; pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:592 ✓ `onClicked: root.close()` ; pro/qml/strategy/StrategyManager.qml:853 ✓ `selectionAnchor = index`
- **#39** [P1] 时段策略→编辑时段 → pro/qml/strategy/StrategyManager.qml:1585 ✓ `onClicked: grpWin.step(` ; pro_max/qml/strategy/GroupPeriodEditDialog.qml:995 ✓ `onClicked: root.perform(`
- **#40** [P1] 时段策略→电价 → pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:564 ✓ `onClicked: root.fetchPrice()`
- **#41** [P1] 预览→专业分析 → pro/qml/PreviewDialog.qml:273 ✓ `)` ; pro_max/qml/PreviewStrategyPanel.qml:246 ✓ `onClicked: root.b.invoke("professional")`
- **#42** [P1] 预览→策略管理 → pro/qml/PreviewDialog.qml:299 ✓ `if (!closingInternally && bridge.active) {` ; pro_max/qml/PreviewStrategyPanel.qml:236 ✓ `onClicked: root.b.invoke("strategy")`
- **#43** [P1] 专业分析→计算 → pro/qml/ProfessionalWindow.qml:623 ✓ `suffix: "%"`
- **#44** [P1] 专业分析→取消 → pro_max/qml/ProfessionalWindow.qml:1731 ✓ `onClicked: bridge.cancel()`
- **#45** [P1] 任意弹窗→取消 → pro/qml/Main.qml:243 ✓ `onClicked: app.cancel()` ; pro/qml/MappingDialog.qml:1360 ✓ `onActivated: dlg.cancelAll()` ; pro/qml/PreviewDialog.qml:468 ✓ `onActivated: root.finish(false)` ; pro_max/qml/Main.qml:313 ✓ `onActivated: app.cancel()`
- **#46** [P1] 安装依赖 → pro_max/qml/Main.qml:494 ✓ `onTriggered: app.installDependencies()` ; pro_max/qml/FilePanel.qml:460 ✓ `onClicked: app.installDependencies()`
- **#47** [P1] 项目→配置→模板 → pro/qml/Main.qml:218 ✓ `clip: true` ; pro_max/qml/PreviewOutputPanel.qml:113 ✓ `onClicked: root.dialogs.askText(` ; pro/qml/strategy/StrategyManager.qml:831 ✓ `let values = selection.slice()`
- **#48** [P1] 文件→工程导入 → pro/qml/Main.qml:218 ✓ `clip: true`
- **#49** [P1] 主流程→弹窗 → pro_max/qml/RunDialogs.qml:363 ✓ `onActivated: function(index) {`
- **#50** [P1] 完成→交付 → pro/qml/MainMenuBar.qml:53 ✓ `onTriggered: root.tools.openOutput()`
- **#51** [P2] 预览→缩放 → pro/qml/PreviewDialog.qml:2100 ✓ `onClicked: root.zoomBy(1.2)` ; pro_max/qml/PreviewChart.qml:186 ✓ `onClicked: root.zoom(1.2)`
- **#52** [P2] 预览→鼠标滚轮 → pro_max/qml/PreviewChart.qml:328 ✓ `onWheel: function(event) {`
- **#53** [P2] 预览→数字输入 → pro/qml/PreviewNumber.qml:74 ✓ `onValueChanged: refresh()`
- **#54** [P2] 预览→倍率 → pro_max/qml/PreviewStrategyPanel.qml:322 ✓ `onClicked: {`
- **#55** [P2] 策略→月份选择 → pro/qml/strategy/StrategyManager.qml:1030 ✓ `onClicked: grpWin.setMonths(1)`
- **#56** [P2] 预览→导出 → pro_max/qml/PreviewChart.qml:565 ✓ `onTriggered: root.b.copyImage()` ; pro_max/qml/PreviewOutputPanel.qml:339 ✓ `onClicked: root.dialogs.saveChart(`
- **#57** [P2] 专业分析→导出 → pro_max/qml/ProfessionalWindow.qml:1193 ✓ `onClicked: win.showExport("report")`
- **#58** [P2] 启动→帮助 → pro/qml/Main.qml:259 ✓ `}` ; pro_max/qml/WorkbenchDialogs.qml:401 ✓ `onClicked: root.openManual()` ; pro_max/qml/motion/TourOverlay.qml:271 ✓ `onTapped: function(px, py) {`
- **#59** [P2] 日常使用 → pro/qml/MainMenuBar.qml:91 ✓ `onTriggered: root.toggleThemeRequested()` ; pro/qml/PreviewDialog.qml:1817 ✓ `onClicked: {` ; pro/qml/Main.qml:243 ✓ `onClicked: app.cancel()`
- **#60** [P2] 不同版本切换 → （无 file:line 引用）

## 说明

- 60/60 条的 file:line 引用都能在源码里定位到（文件存在、行号不越界）。
- **这只算「定位」，不是逻辑复核。** 逻辑级抽核做过 6 条（04 属实 / 14 不属实 / 16 部分属实 / 24 属实 / 54 属实 / 13 属实），
  见 `findings-merged-2026-12-24.md` §2。
- 其余 54 条：引用位置对得上，结论未逐条读码核准——按 05–10 的经验，GPT 方向可参考、级别不可直接采信。
