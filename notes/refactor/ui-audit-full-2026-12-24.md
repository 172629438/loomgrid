# UI 按键审计 · 全量逐项表（598 handler）

口径：每行一个交互 handler，结论 = 「有代码」表示 handler 体非空且不是只打 console.log。
动态验证另见 ui-audit-2026-12-24.md。

## pro（239）

| # | 文件:行 | 信号 | 控件 | 文案 | handler | 结论 |
|---|---|---|---|---|---|---|
| 1 | pro/qml/ExportConfirmDialog.qml:271 | onActivated | Shortcut |  | dlg.cancelGeneration() | 有代码 |
| 2 | pro/qml/ExportConfirmDialog.qml:696 | onClicked | MouseArea |  | function(mouse) { | 有代码 |
| 3 | pro/qml/ExportConfirmDialog.qml:753 | onToggled | CheckBox |  | { | 有代码 |
| 4 | pro/qml/ExportConfirmDialog.qml:844 | onToggled | CheckBox |  | { | 有代码 |
| 5 | pro/qml/ExportConfirmDialog.qml:1004 | onAccepted |  |  | { | 有代码 |
| 6 | pro/qml/ExportConfirmDialog.qml:1038 | onClicked | LgBtn | 倍率… | dlg.beginBatch("multiplier") | 有代码 |
| 7 | pro/qml/ExportConfirmDialog.qml:1044 | onClicked | LgBtn | 容量… | dlg.beginBatch("billing") | 有代码 |
| 8 | pro/qml/ExportConfirmDialog.qml:1050 | onClicked | LgBtn | 重置自定义 | dlg.askReset() | 有代码 |
| 9 | pro/qml/ExportConfirmDialog.qml:1058 | onClicked | LgBtn | 重置自定义 | { | 有代码 |
| 10 | pro/qml/ExportConfirmDialog.qml:1088 | onClicked | LgBtn | 全选 | { | 有代码 |
| 11 | pro/qml/ExportConfirmDialog.qml:1097 | onClicked | LgBtn | 全不选 | { | 有代码 |
| 12 | pro/qml/ExportConfirmDialog.qml:1106 | onClicked | LgBtn | 反选 | { | 有代码 |
| 13 | pro/qml/ExportConfirmDialog.qml:1184 | onClicked | LgBtn | 浏览 | { | 有代码 |
| 14 | pro/qml/ExportConfirmDialog.qml:1197 | onClicked | LgBtn | 新建文件夹 | { | 有代码 |
| 15 | pro/qml/ExportConfirmDialog.qml:1211 | onClicked | LgBtn | 打开文件夹 | { | 有代码 |
| 16 | pro/qml/ExportConfirmDialog.qml:1239 | onClicked | LgBtn | 确定生成 | dlg.acceptGeneration() | 有代码 |
| 17 | pro/qml/ExportConfirmDialog.qml:1247 | onClicked | LgBtn | 返回预览窗口 | dlg.backToPreview() | 有代码 |
| 18 | pro/qml/ExportConfirmDialog.qml:1253 | onClicked | LgBtn | 取消 | dlg.cancelGeneration() | 有代码 |
| 19 | pro/qml/ExportConfirmDialog.qml:1267 | onAccepted | Native.FolderDialog | 取消 | { | 有代码 |
| 20 | pro/qml/ExportConfirmDialog.qml:1336 | onClicked | LgBtn | 确定 | messageDialog.close() | 有代码 |
| 21 | pro/qml/ExportConfirmDialog.qml:1450 | onClicked | LgBtn | 取消 | multDialog.close() | 有代码 |
| 22 | pro/qml/ExportConfirmDialog.qml:1458 | onClicked | LgBtn | 确定 | { | 有代码 |
| 23 | pro/qml/ExportConfirmDialog.qml:1536 | onAccepted | TextField | 输入容量值（留空表示删除容量）： | billDialog.submit() | 有代码 |
| 24 | pro/qml/ExportConfirmDialog.qml:1549 | onClicked | LgBtn | 取消 | billDialog.close() | 有代码 |
| 25 | pro/qml/ExportConfirmDialog.qml:1557 | onClicked | LgBtn | 确定 | billDialog.submit() | 有代码 |
| 26 | pro/qml/ExportConfirmDialog.qml:1621 | onClicked | LgBtn | 否 | resetDialog.close() | 有代码 |
| 27 | pro/qml/ExportConfirmDialog.qml:1629 | onClicked | LgBtn | 是 | { | 有代码 |
| 28 | pro/qml/ExportConfirmDialog.qml:1699 | onAccepted | TextField | 子目录 | folderNameDialog.submit() | 有代码 |
| 29 | pro/qml/ExportConfirmDialog.qml:1712 | onClicked | LgBtn | 取消 | folderNameDialog.close() | 有代码 |
| 30 | pro/qml/ExportConfirmDialog.qml:1720 | onClicked | LgBtn | 确定 | folderNameDialog.submit() | 有代码 |
| 31 | pro/qml/FileListPanel.qml:204 | onClicked | LgBtn | 添加文件 | root.addRequested() | 有代码 |
| 32 | pro/qml/FileListPanel.qml:214 | onClicked | LgBtn | 移除选中 | root.removeSelection() | 有代码 |
| 33 | pro/qml/FileListPanel.qml:224 | onClicked | LgBtn | 清空 | root.requestClear() | 有代码 |
| 34 | pro/qml/FileListPanel.qml:247 | onClicked | MouseArea | 清空 | function(mouse) { | 有代码 |
| 35 | pro/qml/FileListPanel.qml:421 | onClicked | MouseArea |  | function(mouse) { | 有代码 |
| 36 | pro/qml/FileListPanel.qml:552 | onTriggered | MenuItem | 打开文件所在位置 | root.api.openLocation( | 有代码 |
| 37 | pro/qml/FileListPanel.qml:566 | onTriggered | MenuItem | 打开文件所在位置 | root.removeSelection() | 有代码 |
| 38 | pro/qml/FileListPanel.qml:581 | onTriggered | MenuItem | 清空列表 | root.requestClear() | 有代码 |
| 39 | pro/qml/FileListPanel.qml:643 | onClicked | LgBtn | 取消 | confirmClear.close() | 有代码 |
| 40 | pro/qml/FileListPanel.qml:652 | onClicked | LgBtn | 清空 | { | 有代码 |
| 41 | pro/qml/HelpIcon.qml:79 | onClicked | HoverHandler | ? | { | 有代码 |
| 42 | pro/qml/HelpIcon.qml:187 | onClicked | LgBtn | 知道了 | helpDlg.close() | 有代码 |
| 43 | pro/qml/Main.qml:76 | onAccepted | FileDialog |  | app.addFiles(selectedFiles) | 有代码 |
| 44 | pro/qml/Main.qml:131 | onClicked | LgBtn | 负荷曲线批量生成 · refactor of F | strategyManager.openManager() | 有代码 |
| 45 | pro/qml/Main.qml:237 | onClicked | LgBtn | 开始生成 | app.start() | 有代码 |
| 46 | pro/qml/Main.qml:243 | onClicked | LgBtn | 取消 | app.cancel() | 有代码 |
| 47 | pro/qml/Main.qml:248 | onToggled | CheckBox | 快速模式（跳过预览设置，仍会显示导出确认） | tools.setQuickMode(checked) | 有代码 |
| 48 | pro/qml/MainMenuBar.qml:29 | onTriggered | Action | 添加表格文件... | root.addRequested() | 有代码 |
| 49 | pro/qml/MainMenuBar.qml:36 | onTriggered | Action | 清空文件列表 | root.clearRequested() | 有代码 |
| 50 | pro/qml/MainMenuBar.qml:45 | onTriggered | Action | 开始处理 | root.startRequested() | 有代码 |
| 51 | pro/qml/MainMenuBar.qml:53 | onTriggered | Action | 打开输出文件夹 | root.tools.openOutput() | 有代码 |
| 52 | pro/qml/MainMenuBar.qml:62 | onTriggered | Action | 导入配置... | importDialog.open() | 有代码 |
| 53 | pro/qml/MainMenuBar.qml:68 | onTriggered | Action | 导出配置... | exportDialog.open() | 有代码 |
| 54 | pro/qml/MainMenuBar.qml:77 | onTriggered | Action | 退出 | root.exitRequested() | 有代码 |
| 55 | pro/qml/MainMenuBar.qml:91 | onTriggered | Action | 暗色主题 | root.toggleThemeRequested() | 有代码 |
| 56 | pro/qml/MainMenuBar.qml:101 | onTriggered | Action | 关于 | root.tools.showAbout() | 有代码 |
| 57 | pro/qml/MainMenuBar.qml:111 | onActivated | Shortcut | 关于 | root.startRequested() | 有代码 |
| 58 | pro/qml/MainMenuBar.qml:124 | onAccepted | NativeDialogs.FileDialog | 关于 | { | 有代码 |
| 59 | pro/qml/MainMenuBar.qml:141 | onAccepted | NativeDialogs.FileDialog | 关于 | { | 有代码 |
| 60 | pro/qml/MappingDialog.qml:250 | onActivated | ComboBox | 工作表 | function(index) { | 有代码 |
| 61 | pro/qml/MappingDialog.qml:357 | onActivated | ComboBox | 编码 | function(index) { | 有代码 |
| 62 | pro/qml/MappingDialog.qml:396 | onActivated | ComboBox | 分隔符 | function(index) { | 有代码 |
| 63 | pro/qml/MappingDialog.qml:425 | onClicked | LgBtn | 分隔符 | dlg.api.refresh() | 有代码 |
| 64 | pro/qml/MappingDialog.qml:492 | onClicked | LgBtn | 重试 | dlg.api.refresh() | 有代码 |
| 65 | pro/qml/MappingDialog.qml:499 | onClicked | LgBtn | 跳过此文件 | dlg.skipFile() | 有代码 |
| 66 | pro/qml/MappingDialog.qml:506 | onClicked | LgBtn | 取消全部 | dlg.cancelAll() | 有代码 |
| 67 | pro/qml/MappingDialog.qml:596 | onClicked | RadioButton | 长表（单列负荷） | dlg.api.setField( | 有代码 |
| 68 | pro/qml/MappingDialog.qml:621 | onClicked | LgBtn | 查看示例 | dlg.api.openSample( | 有代码 |
| 69 | pro/qml/MappingDialog.qml:637 | onToggled | CheckBox | 该负荷列是累计示数（自动差分为功率） | dlg.api.setField( | 有代码 |
| 70 | pro/qml/MappingDialog.qml:663 | onClicked | RadioButton | 宽表（多列时间点负荷） | dlg.api.setField( | 有代码 |
| 71 | pro/qml/MappingDialog.qml:688 | onClicked | LgBtn | 查看示例 | dlg.api.openSample( | 有代码 |
| 72 | pro/qml/MappingDialog.qml:701 | onClicked | RadioButton | 转置宽表（日期作为负荷数据列） | dlg.api.setField( | 有代码 |
| 73 | pro/qml/MappingDialog.qml:717 | onClicked | RadioButton | 正向有功示数表 | dlg.api.setField( | 有代码 |
| 74 | pro/qml/MappingDialog.qml:741 | onClicked | LgBtn | 查看示例 | dlg.api.openSample( | 有代码 |
| 75 | pro/qml/MappingDialog.qml:974 | onToggled | ListView |  | { | 有代码 |
| 76 | pro/qml/MappingDialog.qml:1303 | onClicked | LgBtn | 智能识别 | dlg.api.recognize() | 有代码 |
| 77 | pro/qml/MappingDialog.qml:1312 | onClicked | LgBtn | 上次配置 | dlg.api.useLast() | 有代码 |
| 78 | pro/qml/MappingDialog.qml:1322 | onClicked | LgBtn | 撤销识别 | dlg.api.undo() | 有代码 |
| 79 | pro/qml/MappingDialog.qml:1333 | onClicked | LgBtn | 跳过此文件 | dlg.skipFile() | 有代码 |
| 80 | pro/qml/MappingDialog.qml:1340 | onClicked | LgBtn | 取消全部 | dlg.cancelAll() | 有代码 |
| 81 | pro/qml/MappingDialog.qml:1349 | onClicked | LgBtn | 确认 | dlg.finish() | 有代码 |
| 82 | pro/qml/MappingDialog.qml:1360 | onActivated | Shortcut | 确认 | dlg.cancelAll() | 有代码 |
| 83 | pro/qml/MappingDialog.qml:1370 | onActivated | Shortcut | 确认 | dlg.finish() | 有代码 |
| 84 | pro/qml/MappingDialog.qml:1435 | onClicked | LgBtn | 知道了 | noticeDlg.close() | 有代码 |
| 85 | pro/qml/MappingField.qml:44 | onActivated | ComboBox |  | function(index) { | 有代码 |
| 86 | pro/qml/PVFeedbackDialog.qml:55 | onActivated | ComboBox | 选择月份: | { | 有代码 |
| 87 | pro/qml/PVFeedbackDialog.qml:90 | onClicked | LgBtn | 确定 | root.accept() | 有代码 |
| 88 | pro/qml/PreviewDialog.qml:427 | onActivated | Shortcut | ? | root.selectHighlight(0) | 有代码 |
| 89 | pro/qml/PreviewDialog.qml:433 | onActivated | Shortcut | ? | root.selectHighlight(1) | 有代码 |
| 90 | pro/qml/PreviewDialog.qml:439 | onActivated | Shortcut | ? | root.selectHighlight(2) | 有代码 |
| 91 | pro/qml/PreviewDialog.qml:445 | onActivated | Shortcut | ? | root.selectHighlight(3) | 有代码 |
| 92 | pro/qml/PreviewDialog.qml:451 | onActivated | Shortcut |  | root.run("professional") | 有代码 |
| 93 | pro/qml/PreviewDialog.qml:468 | onActivated | Shortcut |  | root.finish(false) | 有代码 |
| 94 | pro/qml/PreviewDialog.qml:474 | onAccepted | Native.ColorDialog |  | { | 有代码 |
| 95 | pro/qml/PreviewDialog.qml:487 | onAccepted | Native.FolderDialog |  | { | 有代码 |
| 96 | pro/qml/PreviewDialog.qml:501 | onAccepted | Native.FileDialog |  | { | 有代码 |
| 97 | pro/qml/PreviewDialog.qml:516 | onAccepted | Native.FileDialog |  | { | 有代码 |
| 98 | pro/qml/PreviewDialog.qml:570 | onAccepted | Dialog |  | root.run(operation, argumentsMap) | 有代码 |
| 99 | pro/qml/PreviewDialog.qml:600 | onAccepted | TextField |  | inputDialog.accept() | 有代码 |
| 100 | pro/qml/PreviewDialog.qml:604 | onAccepted | TextField |  | { | 有代码 |
| 101 | pro/qml/PreviewDialog.qml:648 | onClicked | ListView | 勾选表号: | { | 有代码 |
| 102 | pro/qml/PreviewDialog.qml:660 | onAccepted | ListView | 勾选表号: | { | 有代码 |
| 103 | pro/qml/PreviewDialog.qml:776 | onActivated | ComboBox | 排序: | function(index) { | 有代码 |
| 104 | pro/qml/PreviewDialog.qml:895 | onClicked | ToolButton |  | { | 有代码 |
| 105 | pro/qml/PreviewDialog.qml:918 | onClicked | CheckBox |  | { | 有代码 |
| 106 | pro/qml/PreviewDialog.qml:976 | onClicked | MouseArea |  | function(mouse) { | 有代码 |
| 107 | pro/qml/PreviewDialog.qml:1028 | onClicked | B | 全选 | root.run( | 有代码 |
| 108 | pro/qml/PreviewDialog.qml:1036 | onClicked | B | 全不选 | root.run( | 有代码 |
| 109 | pro/qml/PreviewDialog.qml:1045 | onClicked | B | ↩ 恢复勾选 | root.run("undoCheck") | 有代码 |
| 110 | pro/qml/PreviewDialog.qml:1065 | onClicked | B | 按表号多选... | { | 有代码 |
| 111 | pro/qml/PreviewDialog.qml:1082 | onClicked | B | 扫描摘要 | root.run("summary") | 有代码 |
| 112 | pro/qml/PreviewDialog.qml:1122 | onClicked | B | ◀ | { | 有代码 |
| 113 | pro/qml/PreviewDialog.qml:1140 | onClicked | B | ▶ | { | 有代码 |
| 114 | pro/qml/PreviewDialog.qml:1175 | onClicked | B | 导出中间宽表 (检查数据透视) | root.run("midwide") | 有代码 |
| 115 | pro/qml/PreviewDialog.qml:1195 | onActivated | ComboBox | 参数模板: | function(index) { | 有代码 |
| 116 | pro/qml/PreviewDialog.qml:1212 | onClicked | B | 保存为模板 | { | 有代码 |
| 117 | pro/qml/PreviewDialog.qml:1226 | onClicked | B | 导出模板... | { | 有代码 |
| 118 | pro/qml/PreviewDialog.qml:1249 | onClicked | B | 导入模板... | importDialog.open() | 有代码 |
| 119 | pro/qml/PreviewDialog.qml:1292 | onClicked | HelpButton | 倍率: | root.help("multiplier") | 有代码 |
| 120 | pro/qml/PreviewDialog.qml:1305 | onClicked | B | 应用至当前 | root.scopeApply( | 有代码 |
| 121 | pro/qml/PreviewDialog.qml:1315 | onClicked | B | 应用至勾选 | root.scopeApply( | 有代码 |
| 122 | pro/qml/PreviewDialog.qml:1325 | onClicked | B | 应用至全部 | root.scopeApply( | 有代码 |
| 123 | pro/qml/PreviewDialog.qml:1332 | onClicked | B | 撤销 | root.run("undoMult") | 有代码 |
| 124 | pro/qml/PreviewDialog.qml:1359 | onClicked | CheckBox | 启用容量线（仅控制编辑权限） | { | 有代码 |
| 125 | pro/qml/PreviewDialog.qml:1396 | onClicked | HelpButton | 容量值: | root.help( | 有代码 |
| 126 | pro/qml/PreviewDialog.qml:1411 | onClicked | B | 应用至当前 | root.scopeApply( | 有代码 |
| 127 | pro/qml/PreviewDialog.qml:1421 | onClicked | B | 应用至勾选 | root.scopeApply( | 有代码 |
| 128 | pro/qml/PreviewDialog.qml:1431 | onClicked | B | 应用至全部 | root.scopeApply( | 有代码 |
| 129 | pro/qml/PreviewDialog.qml:1438 | onClicked | B | 撤销 | root.run("undoBill") | 有代码 |
| 130 | pro/qml/PreviewDialog.qml:1450 | onClicked | B | 一键最大需量 | peakMenu.open() | 有代码 |
| 131 | pro/qml/PreviewDialog.qml:1460 | onTriggered | MenuItem | 应用至当前分组 | { | 有代码 |
| 132 | pro/qml/PreviewDialog.qml:1470 | onTriggered | MenuItem | 应用至勾选分组 | { | 有代码 |
| 133 | pro/qml/PreviewDialog.qml:1480 | onTriggered | MenuItem | 应用至全部分组 | { | 有代码 |
| 134 | pro/qml/PreviewDialog.qml:1490 | onClicked | HelpButton | 应用至全部分组 | root.help( | 有代码 |
| 135 | pro/qml/PreviewDialog.qml:1522 | onClicked | CheckBox | 每日曲线 | { | 有代码 |
| 136 | pro/qml/PreviewDialog.qml:1534 | onClicked | CheckBox | 平均曲线 | { | 有代码 |
| 137 | pro/qml/PreviewDialog.qml:1546 | onClicked | CheckBox | 显示最大需量 | { | 有代码 |
| 138 | pro/qml/PreviewDialog.qml:1565 | onClicked | CheckBox | 标记异常值（零/负） | { | 有代码 |
| 139 | pro/qml/PreviewDialog.qml:1610 | onActivated | ComboBox | 日期突出: | function(index) { | 有代码 |
| 140 | pro/qml/PreviewDialog.qml:1625 | onClicked | HelpButton | 日期突出: | root.help( | 有代码 |
| 141 | pro/qml/PreviewDialog.qml:1647 | onClicked | B |  | { | 有代码 |
| 142 | pro/qml/PreviewDialog.qml:1671 | onClicked | ColorChip | 工作日: | root.chooseColor( | 有代码 |
| 143 | pro/qml/PreviewDialog.qml:1690 | onClicked | ColorChip | 周末: | root.chooseColor( | 有代码 |
| 144 | pro/qml/PreviewDialog.qml:1709 | onClicked | ColorChip | 节假日: | root.chooseColor( | 有代码 |
| 145 | pro/qml/PreviewDialog.qml:1779 | onClicked | CheckBox | 周末浅灰背景 | root.setOption( | 有代码 |
| 146 | pro/qml/PreviewDialog.qml:1802 | onActivated | ComboBox | 图例位置: | function(index) { | 有代码 |
| 147 | pro/qml/PreviewDialog.qml:1817 | onClicked | CheckBox | 暗色图表背景 | { | 有代码 |
| 148 | pro/qml/PreviewDialog.qml:1841 | onActivated | ComboBox | 省份: | function(index) { | 有代码 |
| 149 | pro/qml/PreviewDialog.qml:1849 | onClicked | HelpButton | 省份: | root.help("province") | 有代码 |
| 150 | pro/qml/PreviewDialog.qml:1855 | onClicked | B | 管理策略 | root.run("manage") | 有代码 |
| 151 | pro/qml/PreviewDialog.qml:1863 | onClicked | B | 专业模式 | root.run("professional") | 有代码 |
| 152 | pro/qml/PreviewDialog.qml:1895 | onClicked | B | 浏览... | { | 有代码 |
| 153 | pro/qml/PreviewDialog.qml:1910 | onClicked | B | 新建文件夹 | { | 有代码 |
| 154 | pro/qml/PreviewDialog.qml:1924 | onClicked | B | 打开 | root.run("openOutput") | 有代码 |
| 155 | pro/qml/PreviewDialog.qml:1933 | onClicked | CheckBox | 按表号创建子文件夹 | { | 有代码 |
| 156 | pro/qml/PreviewDialog.qml:1973 | onClicked | B | 表号-年月 | root.run("title", { | 有代码 |
| 157 | pro/qml/PreviewDialog.qml:1983 | onClicked | B | 年月 | root.run("title", { | 有代码 |
| 158 | pro/qml/PreviewDialog.qml:2027 | onClicked | B | 表号-年月 | root.run("filename", { | 有代码 |
| 159 | pro/qml/PreviewDialog.qml:2037 | onClicked | B | 年月 | root.run("filename", { | 有代码 |
| 160 | pro/qml/PreviewDialog.qml:2095 | onClicked | B | 适应窗口 | root.fitImage() | 有代码 |
| 161 | pro/qml/PreviewDialog.qml:2100 | onClicked | B | + | root.zoomBy(1.2) | 有代码 |
| 162 | pro/qml/PreviewDialog.qml:2105 | onClicked | B | − | root.zoomBy(0.8) | 有代码 |
| 163 | pro/qml/PreviewDialog.qml:2283 | onClicked | B | 取消 | root.finish(false) | 有代码 |
| 164 | pro/qml/PreviewDialog.qml:2294 | onClicked | B | 确定 | root.finish(true) | 有代码 |
| 165 | pro/qml/PreviewNumber.qml:166 | onClicked | ToolButton | ▴ | control.adjust(1) | 有代码 |
| 166 | pro/qml/PreviewNumber.qml:180 | onClicked | ToolButton | ▾ | control.adjust(-1) | 有代码 |
| 167 | pro/qml/ProfessionalModeDialog.qml:29 | onActivated | Shortcut |  | root.bridge.cancel() | 有代码 |
| 168 | pro/qml/ProfessionalModeDialog.qml:86 | onClicked | RadioButton | 请选择分析场景： | { | 有代码 |
| 169 | pro/qml/ProfessionalModeDialog.qml:177 | onClicked | LgBtn | 取消 | root.bridge.cancel() | 有代码 |
| 170 | pro/qml/ProfessionalModeDialog.qml:182 | onClicked | LgBtn | 进入分析 | root.bridge.enter(root.selected) | 有代码 |
| 171 | pro/qml/ProfessionalWindow.qml:168 | onClicked | CheckBox | 启用需量限制 | { | 有代码 |
| 172 | pro/qml/ProfessionalWindow.qml:183 | onClicked | CheckBox | 忽略负荷负值 | { | 有代码 |
| 173 | pro/qml/ProfessionalWindow.qml:213 | onClicked | LgBtn | 负荷模拟 | { | 有代码 |
| 174 | pro/qml/ProfessionalWindow.qml:223 | onClicked | LgBtn | 光伏返送详情 | { | 有代码 |
| 175 | pro/qml/ProfessionalWindow.qml:292 | onActivated | ComboBox | 选择月份: | { | 有代码 |
| 176 | pro/qml/ProfessionalWindow.qml:329 | onActivated | ComboBox | 月份: | root.redraw() | 有代码 |
| 177 | pro/qml/ProfessionalWindow.qml:348 | onClicked | LgBtn | 重画 | root.redraw() | 有代码 |
| 178 | pro/qml/ProfessionalWindow.qml:467 | onActivated | ComboBox | 规划模式: | function(index) { | 有代码 |
| 179 | pro/qml/ProfessionalWindow.qml:493 | onActivated | ComboBox | 评估策略: | function(index) { | 有代码 |
| 180 | pro/qml/ProfessionalWindow.qml:524 | onActivated | ComboBox | 充电段: | { | 有代码 |
| 181 | pro/qml/ProfessionalWindow.qml:542 | onActivated | ComboBox | 放电段: | { | 有代码 |
| 182 | pro/qml/ProfessionalWindow.qml:589 | onClicked | LgBtn | 计算配置容量 | root.bridge.calculateCapacity() | 有代码 |
| 183 | pro/qml/ProfessionalWindow.qml:674 | onClicked | LgBtn | 计算满足天数 | root.bridge.calculateDays() | 有代码 |
| 184 | pro/qml/ProfessionalWindow.qml:757 | onClicked | LgBtn | 关闭 | root.bridge.requestClose() | 有代码 |
| 185 | pro/qml/SimulationConfigDialog.qml:57 | onActivated | ComboBox | 目标年份: | { | 有代码 |
| 186 | pro/qml/SimulationConfigDialog.qml:66 | onClicked | LgBtn | 自动推荐 | root.bridge.recommendSimulation() | 有代码 |
| 187 | pro/qml/SimulationConfigDialog.qml:74 | onClicked | CheckBox | 全部缺失月份使用平均曲线 | { | 有代码 |
| 188 | pro/qml/SimulationConfigDialog.qml:167 | onActivated | ComboBox | 源月份 | function(index) { | 有代码 |
| 189 | pro/qml/SimulationConfigDialog.qml:185 | onActivated | ComboBox |  | function(index) { | 有代码 |
| 190 | pro/qml/SimulationConfigDialog.qml:223 | onClicked | LgBtn | 恢复原始数据 | restoreConfirm.open() | 有代码 |
| 191 | pro/qml/SimulationConfigDialog.qml:230 | onClicked | LgBtn | 取消 | root.reject() | 有代码 |
| 192 | pro/qml/SimulationConfigDialog.qml:236 | onClicked | LgBtn | 确定 | { | 有代码 |
| 193 | pro/qml/SimulationConfigDialog.qml:280 | onClicked | LgBtn | 取消 | restoreConfirm.close() | 有代码 |
| 194 | pro/qml/SimulationConfigDialog.qml:286 | onClicked | LgBtn | 确定 | { | 有代码 |
| 195 | pro/qml/strategy/StrategyManager.qml:267 | onClicked | ToolButton |  | { | 有代码 |
| 196 | pro/qml/strategy/StrategyManager.qml:290 | onClicked | MouseArea |  | { | 有代码 |
| 197 | pro/qml/strategy/StrategyManager.qml:354 | onClicked | MouseArea |       └   | { | 有代码 |
| 198 | pro/qml/strategy/StrategyManager.qml:385 | onClicked | Act | 新建省份 | mgr.newProvince() | 有代码 |
| 199 | pro/qml/strategy/StrategyManager.qml:390 | onClicked | Act | 重命名 | mgr.renameProvince() | 有代码 |
| 200 | pro/qml/strategy/StrategyManager.qml:395 | onClicked | Act | 编辑省份 | mgr.editProvince() | 有代码 |
| 201 | pro/qml/strategy/StrategyManager.qml:401 | onClicked | Act | 删除省份 | mgr.deleteProvince() | 有代码 |
| 202 | pro/qml/strategy/StrategyManager.qml:415 | onClicked | Act | 确定 | mgr.acceptManager() | 有代码 |
| 203 | pro/qml/strategy/StrategyManager.qml:420 | onClicked | Act | 取消 | mgr.close() | 有代码 |
| 204 | pro/qml/strategy/StrategyManager.qml:632 | onClicked | MouseArea |  | { | 有代码 |
| 205 | pro/qml/strategy/StrategyManager.qml:706 | onClicked | Act | 添加策略组 | provWin.openGroup("") | 有代码 |
| 206 | pro/qml/strategy/StrategyManager.qml:711 | onClicked | Act | 编辑选中组 | provWin.editGroup() | 有代码 |
| 207 | pro/qml/strategy/StrategyManager.qml:717 | onClicked | Act | 删除选中组 | provWin.deleteGroup() | 有代码 |
| 208 | pro/qml/strategy/StrategyManager.qml:731 | onClicked | Act | 关闭 | provWin.close() | 有代码 |
| 209 | pro/qml/strategy/StrategyManager.qml:974 | onActivated | Shortcut |  | grpWin.step("undo", {}, true) | 有代码 |
| 210 | pro/qml/strategy/StrategyManager.qml:982 | onActivated | Shortcut |  | grpWin.step("redo", {}, true) | 有代码 |
| 211 | pro/qml/strategy/StrategyManager.qml:1030 | onClicked | Act | 全选 | grpWin.setMonths(1) | 有代码 |
| 212 | pro/qml/strategy/StrategyManager.qml:1037 | onClicked | Act | 全不选 | grpWin.setMonths(0) | 有代码 |
| 213 | pro/qml/strategy/StrategyManager.qml:1044 | onClicked | Act | 反选 | grpWin.setMonths(-1) | 有代码 |
| 214 | pro/qml/strategy/StrategyManager.qml:1071 | onClicked | Repeater | 只选第  | grpWin.quarter(q) | 有代码 |
| 215 | pro/qml/strategy/StrategyManager.qml:1101 | onToggled | Repeater | 只选第  | { | 有代码 |
| 216 | pro/qml/strategy/StrategyManager.qml:1449 | onTriggered | Timer |  | { | 有代码 |
| 217 | pro/qml/strategy/StrategyManager.qml:1541 | onClicked | Act | 添加 | grpWin.openPeriod(-1) | 有代码 |
| 218 | pro/qml/strategy/StrategyManager.qml:1547 | onClicked | Act | 编辑 | grpWin.editSelected() | 有代码 |
| 219 | pro/qml/strategy/StrategyManager.qml:1553 | onClicked | Act | 删除 | grpWin.deleteSelected() | 有代码 |
| 220 | pro/qml/strategy/StrategyManager.qml:1559 | onClicked | Act | 清空 | grpWin.clearPeriods() | 有代码 |
| 221 | pro/qml/strategy/StrategyManager.qml:1578 | onClicked | Act | 改类型 | grpWin.changeType() | 有代码 |
| 222 | pro/qml/strategy/StrategyManager.qml:1585 | onClicked | Act | 经典模板 | grpWin.step( | 有代码 |
| 223 | pro/qml/strategy/StrategyManager.qml:1594 | onClicked | Act | 夏季模板 | grpWin.step( | 有代码 |
| 224 | pro/qml/strategy/StrategyManager.qml:1614 | onClicked | Act | ↩ 撤销 | grpWin.step( | 有代码 |
| 225 | pro/qml/strategy/StrategyManager.qml:1626 | onClicked | Act | ↪ 重做 | grpWin.step( | 有代码 |
| 226 | pro/qml/strategy/StrategyManager.qml:1647 | onClicked | Act | 保存 | grpWin.saveEditor() | 有代码 |
| 227 | pro/qml/strategy/StrategyManager.qml:1653 | onClicked | Act | 取消 | grpWin.close() | 有代码 |
| 228 | pro/qml/strategy/StrategyManager.qml:1701 | onClicked | Act | 确定 | batchDialog.accept() | 有代码 |
| 229 | pro/qml/strategy/StrategyManager.qml:1706 | onClicked | Act | 取消 | batchDialog.reject() | 有代码 |
| 230 | pro/qml/strategy/StrategyManager.qml:1710 | onAccepted | Act | 取消 | { | 有代码 |
| 231 | pro/qml/strategy/StrategyManager.qml:1814 | onAccepted | TextField | 开始时间 (例: 08:30 / 8.5 / 8 | { | 有代码 |
| 232 | pro/qml/strategy/StrategyManager.qml:1835 | onAccepted | TextField | 结束时间: | timeWin.submit() | 有代码 |
| 233 | pro/qml/strategy/StrategyManager.qml:1873 | onClicked | Act | 确定 | timeWin.submit() | 有代码 |
| 234 | pro/qml/strategy/StrategyManager.qml:1879 | onClicked | Act | 取消 | timeWin.close() | 有代码 |
| 235 | pro/qml/strategy/StrategyWindow.qml:127 | onActivated | Shortcut |  | shell.close() | 有代码 |
| 236 | pro/qml/strategy/StrategyWindow.qml:170 | onAccepted | TextField |  | messageBox.accept() | 有代码 |
| 237 | pro/qml/strategy/StrategyWindow.qml:183 | onClicked | Button |  | messageBox.accept() | 有代码 |
| 238 | pro/qml/strategy/StrategyWindow.qml:189 | onClicked | Button |  | messageBox.reject() | 有代码 |
| 239 | pro/qml/strategy/StrategyWindow.qml:200 | onAccepted | Button |  | { | 有代码 |

## pro_max（359）

| # | 文件:行 | 信号 | 控件 | 文案 | handler | 结论 |
|---|---|---|---|---|---|---|
| 1 | pro_max/qml/ExportConfirmDialog.qml:105 | onClicked | MouseArea |  | function(event) { | 有代码 |
| 2 | pro_max/qml/ExportConfirmDialog.qml:341 | onClicked | CheckBox |  | root.api.setChecked( | 有代码 |
| 3 | pro_max/qml/ExportConfirmDialog.qml:398 | onClicked | CheckBox | 装号高亮 | root.api.setHighlight( | 有代码 |
| 4 | pro_max/qml/ExportConfirmDialog.qml:430 | onClicked | Button | 🔢 倍率… | root.beginBatch("mult") | 有代码 |
| 5 | pro_max/qml/ExportConfirmDialog.qml:435 | onClicked | Button | 📏 容量… | root.beginBatch("bill") | 有代码 |
| 6 | pro_max/qml/ExportConfirmDialog.qml:440 | onClicked | Button | 🔄 重置自定义 | { | 有代码 |
| 7 | pro_max/qml/ExportConfirmDialog.qml:450 | onClicked | Button | 🔍 仅显示自定义项 | root.api.setCustomOnly(checked) | 有代码 |
| 8 | pro_max/qml/ExportConfirmDialog.qml:467 | onClicked | Button | ☑ 全选 | root.api.selectAll() | 有代码 |
| 9 | pro_max/qml/ExportConfirmDialog.qml:472 | onClicked | Button | ☐ 全不选 | root.api.selectNone() | 有代码 |
| 10 | pro_max/qml/ExportConfirmDialog.qml:477 | onClicked | Button | 🔄 反选 | root.api.invert() | 有代码 |
| 11 | pro_max/qml/ExportConfirmDialog.qml:502 | onClicked | Button | 📁 浏览 | { | 有代码 |
| 12 | pro_max/qml/ExportConfirmDialog.qml:510 | onClicked | Button | 新建文件夹 | { | 有代码 |
| 13 | pro_max/qml/ExportConfirmDialog.qml:518 | onClicked | Button | 打开文件夹 | root.api.openFolder() | 有代码 |
| 14 | pro_max/qml/ExportConfirmDialog.qml:531 | onClicked | Button | ✅ 确定生成 | { | 有代码 |
| 15 | pro_max/qml/ExportConfirmDialog.qml:539 | onClicked | Button | 🔙 返回预览窗口 | root.api.returnPreview() | 有代码 |
| 16 | pro_max/qml/ExportConfirmDialog.qml:544 | onClicked | Button | 取消 | root.api.cancel() | 有代码 |
| 17 | pro_max/qml/ExportConfirmDialog.qml:554 | onAccepted | NativeDialogs.FolderDialog | 取消 | { | 有代码 |
| 18 | pro_max/qml/ExportConfirmDialog.qml:603 | onAccepted | TextField |  | batchDialog.submit() | 有代码 |
| 19 | pro_max/qml/ExportConfirmDialog.qml:613 | onClicked | Button | 确定 | batchDialog.submit() | 有代码 |
| 20 | pro_max/qml/ExportConfirmDialog.qml:618 | onClicked | Button | 取消 | batchDialog.close() | 有代码 |
| 21 | pro_max/qml/ExportConfirmDialog.qml:641 | onAccepted | Dialog | 清除选中行的所有自定义倍率和容量？ | root.api.resetCustom() | 有代码 |
| 22 | pro_max/qml/ExportConfirmDialog.qml:676 | onAccepted | TextField | 输入文件夹名称: | folderDialog.submit() | 有代码 |
| 23 | pro_max/qml/ExportConfirmDialog.qml:686 | onClicked | Button | 确定 | folderDialog.submit() | 有代码 |
| 24 | pro_max/qml/ExportConfirmDialog.qml:691 | onClicked | Button | 取消 | folderDialog.close() | 有代码 |
| 25 | pro_max/qml/FilePanel.qml:132 | onClicked | Button | 添加 | root.addRequested() | 有代码 |
| 26 | pro_max/qml/FilePanel.qml:138 | onClicked | Button | 删除 | root.deleteSelection() | 有代码 |
| 27 | pro_max/qml/FilePanel.qml:144 | onClicked | Button | 清空 | app.clearFiles() | 有代码 |
| 28 | pro_max/qml/FilePanel.qml:167 | onClicked | Button | 浏览 | root.browseRequested() | 有代码 |
| 29 | pro_max/qml/FilePanel.qml:175 | onClicked | ToolButton | ▾ | recentMenu.popup() | 有代码 |
| 30 | pro_max/qml/FilePanel.qml:186 | onTriggered | Instantiator | ▾ | app.setOutputDir(modelData) | 有代码 |
| 31 | pro_max/qml/FilePanel.qml:239 | onClicked | Button | 选择文件 | root.addRequested() | 有代码 |
| 32 | pro_max/qml/FilePanel.qml:304 | onClicked | MouseArea |  | function(mouse) { | 有代码 |
| 33 | pro_max/qml/FilePanel.qml:436 | onClicked | Button | ↩ 撤销上一步 | app.undoLastFile() | 有代码 |
| 34 | pro_max/qml/FilePanel.qml:448 | onToggled | CheckBox | 快速模式 | app.setQuickMode(checked) | 有代码 |
| 35 | pro_max/qml/FilePanel.qml:460 | onClicked | Button | 安装依赖 | app.installDependencies() | 有代码 |
| 36 | pro_max/qml/FilePanel.qml:476 | onClicked | Button | ▶ 开始处理  Ctrl+Enter | root.startRequested() | 有代码 |
| 37 | pro_max/qml/FilePanel.qml:513 | onClicked | Button | 取消  Esc | app.cancel() | 有代码 |
| 38 | pro_max/qml/Main.qml:195 | onTriggered | Action | 添加文件 | fileDialog.open() | 有代码 |
| 39 | pro_max/qml/Main.qml:203 | onTriggered | Action | 删除选中 | filePanel.deleteSelection() | 有代码 |
| 40 | pro_max/qml/Main.qml:210 | onTriggered | Action | 清空列表 | app.clearFiles() | 有代码 |
| 41 | pro_max/qml/Main.qml:218 | onTriggered | Action | 保存项目 | win.openDocument("saveProject") | 有代码 |
| 42 | pro_max/qml/Main.qml:225 | onTriggered | Action | 加载项目 | win.openDocument("loadProject") | 有代码 |
| 43 | pro_max/qml/Main.qml:233 | onTriggered | Action | 输出目录 | app.openOutput() | 有代码 |
| 44 | pro_max/qml/Main.qml:243 | onTriggered | Action | 深色界面 | app.toggleTheme() | 有代码 |
| 45 | pro_max/qml/Main.qml:251 | onTriggered | Action | 开始处理 | app.start() | 有代码 |
| 46 | pro_max/qml/Main.qml:259 | onTriggered | Action | 用户手册 | dialogs.openManual() | 有代码 |
| 47 | pro_max/qml/Main.qml:266 | onTriggered | Action | 设置 | dialogs.openSettings() | 有代码 |
| 48 | pro_max/qml/Main.qml:273 | onTriggered | Action | 负荷模拟 | app.invokeTool("simulation", {}) | 有代码 |
| 49 | pro_max/qml/Main.qml:280 | onTriggered | Action | 健康评分 | app.scanHealth() | 有代码 |
| 50 | pro_max/qml/Main.qml:288 | onTriggered | Action | 退出 | win.close() | 有代码 |
| 51 | pro_max/qml/Main.qml:294 | onActivated | Shortcut | 退出 | fileDialog.open() | 有代码 |
| 52 | pro_max/qml/Main.qml:300 | onActivated | Shortcut | 退出 | startAction.trigger() | 有代码 |
| 53 | pro_max/qml/Main.qml:306 | onActivated | Shortcut | 退出 | startAction.trigger() | 有代码 |
| 54 | pro_max/qml/Main.qml:313 | onActivated | Shortcut | 退出 | app.cancel() | 有代码 |
| 55 | pro_max/qml/Main.qml:328 | onAccepted | Native.FileDialog | 退出 | { | 有代码 |
| 56 | pro_max/qml/Main.qml:342 | onAccepted | Native.FileDialog | 退出 | { | 有代码 |
| 57 | pro_max/qml/Main.qml:368 | onAccepted | Native.FolderDialog |  | app.setOutputDir(app.localPath(selectedFolder)) | 有代码 |
| 58 | pro_max/qml/Main.qml:407 | onTriggered | Instantiator | （无最近文件） | app.addFiles([modelData]) | 有代码 |
| 59 | pro_max/qml/Main.qml:428 | onTriggered | MenuItem | 导入配置… | win.openDocument("importConfig") | 有代码 |
| 60 | pro_max/qml/Main.qml:434 | onTriggered | MenuItem | 导出配置… | win.openDocument("exportConfig") | 有代码 |
| 61 | pro_max/qml/Main.qml:450 | onTriggered | MenuItem | 显示处理日志 | monitor.logExpanded = !monitor.logExpanded | 有代码 |
| 62 | pro_max/qml/Main.qml:466 | onTriggered | MenuItem | 批量处理项目… | dialogs.openBatch() | 有代码 |
| 63 | pro_max/qml/Main.qml:474 | onTriggered | MenuItem | 储能诊断… | app.invokeTool("diagnosis", {}) | 有代码 |
| 64 | pro_max/qml/Main.qml:480 | onTriggered | MenuItem | 经济测算… | app.invokeTool("economics", {}) | 有代码 |
| 65 | pro_max/qml/Main.qml:486 | onTriggered | MenuItem | 参数优化… | app.invokeTool("optimization", {}) | 有代码 |
| 66 | pro_max/qml/Main.qml:494 | onTriggered | MenuItem | 检查可选依赖 | app.installDependencies() | 有代码 |
| 67 | pro_max/qml/Main.qml:503 | onTriggered | MenuItem | 快捷键一览 | dialogs.openShortcuts() | 有代码 |
| 68 | pro_max/qml/Main.qml:510 | onTriggered | MenuItem | 重新启动导览 | dialogs.openTour() | 有代码 |
| 69 | pro_max/qml/Main.qml:517 | onTriggered | MenuItem | 查看日志 | app.openLogDirectory() | 有代码 |
| 70 | pro_max/qml/Main.qml:524 | onTriggered | MenuItem | 关于 LoomGrid Pro Max | dialogs.openAbout() | 有代码 |
| 71 | pro_max/qml/Main.qml:593 | onClicked | ToolButton |  | app.toggleTheme() | 有代码 |
| 72 | pro_max/qml/Main.qml:612 | onActivated | ComboBox | 引擎 | function(index) { | 有代码 |
| 73 | pro_max/qml/Main.qml:955 | onTriggered | Timer |  | toastPopup.close() | 有代码 |
| 74 | pro_max/qml/MappingDialog.qml:142 | onActivated | ComboBox |  | function(index) { | 有代码 |
| 75 | pro_max/qml/MappingDialog.qml:238 | onClicked | RadioButton | 长表（单列负荷） | root.api.setFormat("long") | 有代码 |
| 76 | pro_max/qml/MappingDialog.qml:247 | onClicked | RadioButton | 宽表（多列时间点负荷） | { | 有代码 |
| 77 | pro_max/qml/MappingDialog.qml:258 | onClicked | RadioButton | 正向有功示数表（自动差分计算功率） | root.api.setFormat("accumulated") | 有代码 |
| 78 | pro_max/qml/MappingDialog.qml:271 | onClicked | CheckBox | 🔄 转置（日期列为列头、时间列为行头） | root.api.setTranspose(checked) | 有代码 |
| 79 | pro_max/qml/MappingDialog.qml:341 | onActivated | ComboBox | 编码: | function(index) { | 有代码 |
| 80 | pro_max/qml/MappingDialog.qml:364 | onActivated | ComboBox | 分隔符: | function(index) { | 有代码 |
| 81 | pro_max/qml/MappingDialog.qml:373 | onClicked | Button | 🔄 刷新列名 | root.api.refresh() | 有代码 |
| 82 | pro_max/qml/MappingDialog.qml:515 | onClicked | ListView |  | root.api.toggleLoad( | 有代码 |
| 83 | pro_max/qml/MappingDialog.qml:583 | onClicked | CheckBox | 💾 保存此配置以便下次自动推荐 | root.api.setOption("save", checked) | 有代码 |
| 84 | pro_max/qml/MappingDialog.qml:591 | onClicked | CheckBox | 应用到所有工作表 | root.api.setOption("allSheets", checked) | 有代码 |
| 85 | pro_max/qml/MappingDialog.qml:602 | onClicked | CheckBox | 应用于之后所有相同结构的文件，跳过手动确认 | root.api.setOption("allFiles", checked) | 有代码 |
| 86 | pro_max/qml/MappingDialog.qml:616 | onClicked | Button | 🤖 智能识别 | root.api.autoRecognize() | 有代码 |
| 87 | pro_max/qml/MappingDialog.qml:622 | onClicked | Button | 上次配置 | root.api.lastMapping() | 有代码 |
| 88 | pro_max/qml/MappingDialog.qml:628 | onClicked | Button | ↩ 撤销识别 | root.api.undoAuto() | 有代码 |
| 89 | pro_max/qml/MappingDialog.qml:636 | onClicked | Button | ↩ 撤销识别 | root.openSample(true) | 有代码 |
| 90 | pro_max/qml/MappingDialog.qml:642 | onClicked | Button | 数据预览 | root.openSample(false) | 有代码 |
| 91 | pro_max/qml/MappingDialog.qml:649 | onClicked | Button | 跳过此文件 | root.api.skip() | 有代码 |
| 92 | pro_max/qml/MappingDialog.qml:655 | onClicked | Button | 取消全部 | root.api.cancel() | 有代码 |
| 93 | pro_max/qml/MappingDialog.qml:662 | onClicked | Button | ✔ 确认 | root.api.confirm() | 有代码 |
| 94 | pro_max/qml/MappingDialog.qml:705 | onClicked | Button | 重试 | { | 有代码 |
| 95 | pro_max/qml/MappingDialog.qml:714 | onClicked | Button | 跳过此文件 | { | 有代码 |
| 96 | pro_max/qml/MappingDialog.qml:724 | onClicked | Button | 取消全部 | { | 有代码 |
| 97 | pro_max/qml/MappingSampleDialog.qml:161 | onClicked | Button | 日期列 | root.mode = "date" | 有代码 |
| 98 | pro_max/qml/MappingSampleDialog.qml:172 | onClicked | Button | 时间列 | root.mode = "time" | 有代码 |
| 99 | pro_max/qml/MappingSampleDialog.qml:179 | onClicked | Button | 资产列 | root.mode = "asset" | 有代码 |
| 100 | pro_max/qml/MappingSampleDialog.qml:186 | onClicked | Button | 负荷列 | root.mode = "load" | 有代码 |
| 101 | pro_max/qml/MappingSampleDialog.qml:196 | onClicked | Button | 划定负荷范围 | { | 有代码 |
| 102 | pro_max/qml/MappingSampleDialog.qml:206 | onClicked | Button | 清除负荷 | { | 有代码 |
| 103 | pro_max/qml/MappingSampleDialog.qml:232 | onClicked | Button | 清空时间 | root.timeColumn = "" | 有代码 |
| 104 | pro_max/qml/MappingSampleDialog.qml:237 | onClicked | Button | 清空资产 | root.assetColumn = "" | 有代码 |
| 105 | pro_max/qml/MappingSampleDialog.qml:343 | onClicked | MouseArea |  | root.pick(heading.index) | 有代码 |
| 106 | pro_max/qml/MappingSampleDialog.qml:423 | onClicked | Button | 应用选列结果 | root.applyMapping() | 有代码 |
| 107 | pro_max/qml/MappingSampleDialog.qml:428 | onClicked | Button | 应用选列结果 | root.close() | 有代码 |
| 108 | pro_max/qml/MonitorPanel.qml:257 | onClicked | ToolButton |  | root.logExpanded = !root.logExpanded | 有代码 |
| 109 | pro_max/qml/MonitorPanel.qml:279 | onActivated | ComboBox | 处理日志 | { | 有代码 |
| 110 | pro_max/qml/MonitorPanel.qml:291 | onToggled | Button | 处理日志 | app.pauseLogs(checked) | 有代码 |
| 111 | pro_max/qml/MonitorPanel.qml:362 | onClicked | Button | 展开处理日志 | root.logExpanded = true | 有代码 |
| 112 | pro_max/qml/PreviewChart.qml:78 | onClicked | Button | ◀ | root.b.move(-1) | 有代码 |
| 113 | pro_max/qml/PreviewChart.qml:105 | onClicked | Button | ▶ | root.b.move(1) | 有代码 |
| 114 | pro_max/qml/PreviewChart.qml:133 | onClicked | Button | 重配映射 | root.dialogs.confirm( | 有代码 |
| 115 | pro_max/qml/PreviewChart.qml:149 | onClicked | Button | 重配映射 | root.ui.compact = | 有代码 |
| 116 | pro_max/qml/PreviewChart.qml:160 | onClicked | Button | 重配映射 | root.ui.switchGrid( | 有代码 |
| 117 | pro_max/qml/PreviewChart.qml:177 | onClicked | Button | 适应窗口 | root.fit() | 有代码 |
| 118 | pro_max/qml/PreviewChart.qml:186 | onClicked | Button | ＋ | root.zoom(1.2) | 有代码 |
| 119 | pro_max/qml/PreviewChart.qml:195 | onClicked | Button | － | root.zoom(0.8) | 有代码 |
| 120 | pro_max/qml/PreviewChart.qml:226 | onClicked | Button | 分析当前 | root.b.invoke("analyze") | 有代码 |
| 121 | pro_max/qml/PreviewChart.qml:234 | onClicked | Button | 脱敏生成 | root.b.invoke("desensitize") | 有代码 |
| 122 | pro_max/qml/PreviewChart.qml:414 | onClicked | Button | 重新加载 | root.b.retryCurrent() | 有代码 |
| 123 | pro_max/qml/PreviewChart.qml:535 | onClicked | Button | 上一页 | root.b.setGridPage( | 有代码 |
| 124 | pro_max/qml/PreviewChart.qml:552 | onClicked | Button | 下一页 | root.b.setGridPage( | 有代码 |
| 125 | pro_max/qml/PreviewChart.qml:565 | onTriggered | MenuItem | 复制图像 | root.b.copyImage() | 有代码 |
| 126 | pro_max/qml/PreviewChart.qml:571 | onTriggered | MenuItem | 另存为 PNG 图片… | root.dialogs.saveChart("png") | 有代码 |
| 127 | pro_max/qml/PreviewChart.qml:581 | onTriggered | MenuItem | 另存为 SVG… | root.dialogs.saveChart("svg") | 有代码 |
| 128 | pro_max/qml/PreviewChart.qml:589 | onTriggered | MenuItem | 另存为 PDF… | root.dialogs.saveChart("pdf") | 有代码 |
| 129 | pro_max/qml/PreviewChart.qml:597 | onTriggered | MenuItem | 导出数据为 CSV… | root.dialogs.saveChart("csv") | 有代码 |
| 130 | pro_max/qml/PreviewCurvePanel.qml:49 | onToggled | ScrollView |  | { | 有代码 |
| 131 | pro_max/qml/PreviewCurvePanel.qml:146 | onClicked | Button | 应用 | { | 有代码 |
| 132 | pro_max/qml/PreviewCurvePanel.qml:212 | onClicked | Button | 选择文件并融合 | root.b.invoke("fusion") | 有代码 |
| 133 | pro_max/qml/PreviewCurvePanel.qml:303 | onActivated | ComboBox | 启用算法拟合曲线 | { | 有代码 |
| 134 | pro_max/qml/PreviewCurvePanel.qml:435 | onActivated | ComboBox | 启用数据清洗（剔除异常日） | root.b.setField( | 有代码 |
| 135 | pro_max/qml/PreviewCurvePanel.qml:447 | onClicked | Button | 执行清洗 | root.b.executeCleaning() | 有代码 |
| 136 | pro_max/qml/PreviewCurvePanel.qml:547 | onActivated | ComboBox | 需接入原 MAD 清洗算法 | root.ui.setHighlight( | 有代码 |
| 137 | pro_max/qml/PreviewCurvePanel.qml:568 | onClicked | Button | 安装节假日依赖 | root.b.installHoliday() | 有代码 |
| 138 | pro_max/qml/PreviewCurvePanel.qml:621 | onClicked | Button | 安装节假日依赖 | root.dialogs.pickColor( | 有代码 |
| 139 | pro_max/qml/PreviewCurvePanel.qml:696 | onActivated | ComboBox | 图例位置： | root.b.setField( | 有代码 |
| 140 | pro_max/qml/PreviewDataPanel.qml:39 | onActivated | ComboBox |  | root.b.sortTree(currentText) | 有代码 |
| 141 | pro_max/qml/PreviewDataPanel.qml:126 | onClicked | ToolButton |  | root.b.toggleAsset( | 有代码 |
| 142 | pro_max/qml/PreviewDataPanel.qml:148 | onClicked | CheckBox |  | { | 有代码 |
| 143 | pro_max/qml/PreviewDataPanel.qml:244 | onClicked | Button | 全选 | root.b.selectAll(true) | 有代码 |
| 144 | pro_max/qml/PreviewDataPanel.qml:250 | onClicked | Button | 全不选 | root.b.selectAll(false) | 有代码 |
| 145 | pro_max/qml/PreviewDataPanel.qml:256 | onClicked | Button | 恢复勾选 | root.b.undoSelection() | 有代码 |
| 146 | pro_max/qml/PreviewDataPanel.qml:262 | onClicked | Button | 重做 | root.b.redoSelection() | 有代码 |
| 147 | pro_max/qml/PreviewDataPanel.qml:269 | onClicked | Button | 按表号 | root.dialogs.selectAssets() | 有代码 |
| 148 | pro_max/qml/PreviewDataPanel.qml:276 | onClicked | Button | 扫描摘要 | root.b.showScanSummary() | 有代码 |
| 149 | pro_max/qml/PreviewDialog.qml:164 | onActivated | Shortcut |  | root.requestCancel() | 有代码 |
| 150 | pro_max/qml/PreviewDialog.qml:170 | onActivated | Shortcut |  | root.setHighlight(0) | 有代码 |
| 151 | pro_max/qml/PreviewDialog.qml:176 | onActivated | Shortcut |  | root.setHighlight(1) | 有代码 |
| 152 | pro_max/qml/PreviewDialog.qml:182 | onActivated | Shortcut |  | root.setHighlight(2) | 有代码 |
| 153 | pro_max/qml/PreviewDialog.qml:188 | onActivated | Shortcut |  | root.setHighlight(3) | 有代码 |
| 154 | pro_max/qml/PreviewDialog.qml:199 | onActivated | Shortcut |  | root.b.move(-1) | 有代码 |
| 155 | pro_max/qml/PreviewDialog.qml:210 | onActivated | Shortcut |  | root.b.move(1) | 有代码 |
| 156 | pro_max/qml/PreviewDialog.qml:273 | onClicked | Button | 专业分析 | profMenu.open() | 有代码 |
| 157 | pro_max/qml/PreviewDialog.qml:281 | onTriggered | MenuItem | 模式 A · 需量管理 | root.b.openProfessional("A") | 有代码 |
| 158 | pro_max/qml/PreviewDialog.qml:286 | onTriggered | MenuItem | 模式 B · 纯光伏消纳 | root.b.openProfessional("B") | 有代码 |
| 159 | pro_max/qml/PreviewDialog.qml:291 | onTriggered | MenuItem | 模式 C · 光伏 + 峰谷 | root.b.openProfessional("C") | 有代码 |
| 160 | pro_max/qml/PreviewDialog.qml:299 | onClicked | Strategy.StrategyButton | 充放电策略管理 | strategyManager.openManager() | 有代码 |
| 161 | pro_max/qml/PreviewDialog.qml:394 | onClicked | Repeater |  | root.currentTab = index | 有代码 |
| 162 | pro_max/qml/PreviewDialog.qml:485 | onClicked | Button | 恢复默认 | popups.confirm( | 有代码 |
| 163 | pro_max/qml/PreviewDialog.qml:499 | onClicked | Button | 取消 | root.requestCancel() | 有代码 |
| 164 | pro_max/qml/PreviewDialog.qml:511 | onClicked | Button | 生成图表 | root.b.finish() | 有代码 |
| 165 | pro_max/qml/PreviewOutputPanel.qml:58 | onClicked | Button | 表号-年月 | root.b.setField( | 有代码 |
| 166 | pro_max/qml/PreviewOutputPanel.qml:68 | onClicked | Button | 年月 | root.b.setField( | 有代码 |
| 167 | pro_max/qml/PreviewOutputPanel.qml:97 | onActivated | ComboBox | 年月 | { | 有代码 |
| 168 | pro_max/qml/PreviewOutputPanel.qml:113 | onClicked | Button | 保存为模板 | root.dialogs.askText( | 有代码 |
| 169 | pro_max/qml/PreviewOutputPanel.qml:130 | onClicked | Button | 预览模板 | root.b.previewTemplate( | 有代码 |
| 170 | pro_max/qml/PreviewOutputPanel.qml:140 | onClicked | Button | 导入模板… | root.dialogs.importTemplate() | 有代码 |
| 171 | pro_max/qml/PreviewOutputPanel.qml:150 | onClicked | Button | 导出模板… | root.dialogs.saveTemplateFile( | 有代码 |
| 172 | pro_max/qml/PreviewOutputPanel.qml:188 | onClicked | Button | 浏览 | root.dialogs.chooseFolder() | 有代码 |
| 173 | pro_max/qml/PreviewOutputPanel.qml:196 | onClicked | Button | 新建文件夹 | root.dialogs.askText( | 有代码 |
| 174 | pro_max/qml/PreviewOutputPanel.qml:211 | onClicked | Button | 打开 | root.b.openOutputDir() | 有代码 |
| 175 | pro_max/qml/PreviewOutputPanel.qml:229 | onActivated | ComboBox | 打开 | root.b.setOutputDir( | 有代码 |
| 176 | pro_max/qml/PreviewOutputPanel.qml:241 | onToggled | CheckBox | 按表号创建子文件夹 | { | 有代码 |
| 177 | pro_max/qml/PreviewOutputPanel.qml:324 | onClicked | Button | 导出中间宽表（检查数据透视） | root.b.exportMidwide() | 有代码 |
| 178 | pro_max/qml/PreviewOutputPanel.qml:339 | onClicked | Button | PNG 图片 | root.dialogs.saveChart( | 有代码 |
| 179 | pro_max/qml/PreviewOutputPanel.qml:351 | onClicked | Button | CSV 数据 | root.dialogs.saveChart( | 有代码 |
| 180 | pro_max/qml/PreviewOutputPanel.qml:364 | onClicked | Button | SVG 矢量图 | root.dialogs.saveChart( | 有代码 |
| 181 | pro_max/qml/PreviewOutputPanel.qml:377 | onClicked | Button | PDF 矢量图 | root.dialogs.saveChart( | 有代码 |
| 182 | pro_max/qml/PreviewPopups.qml:245 | onAccepted | Dialog |  | { | 有代码 |
| 183 | pro_max/qml/PreviewPopups.qml:285 | onAccepted | TextField |  | { | 有代码 |
| 184 | pro_max/qml/PreviewPopups.qml:292 | onAccepted | TextField |  | { | 有代码 |
| 185 | pro_max/qml/PreviewPopups.qml:353 | onClicked | ListView | 勾选表号，将其追加到当前已勾选分组。 | { | 有代码 |
| 186 | pro_max/qml/PreviewPopups.qml:372 | onAccepted | ListView | 勾选表号，将其追加到当前已勾选分组。 | { | 有代码 |
| 187 | pro_max/qml/PreviewPopups.qml:384 | onAccepted | Native.FileDialog |  | { | 有代码 |
| 188 | pro_max/qml/PreviewPopups.qml:410 | onAccepted | Native.FileDialog |  | { | 有代码 |
| 189 | pro_max/qml/PreviewPopups.qml:436 | onAccepted | Native.FolderDialog |  | { | 有代码 |
| 190 | pro_max/qml/PreviewPopups.qml:450 | onAccepted | Native.ColorDialog |  | { | 有代码 |
| 191 | pro_max/qml/PreviewPopups.qml:498 | onTriggered | Timer |  | toast.close() | 有代码 |
| 192 | pro_max/qml/PreviewStrategyPanel.qml:153 | onClicked | Repeater |  | root.applyValue( | 有代码 |
| 193 | pro_max/qml/PreviewStrategyPanel.qml:171 | onClicked | Button | ↶ 撤销 | root.b.history( | 有代码 |
| 194 | pro_max/qml/PreviewStrategyPanel.qml:187 | onClicked | Button | ↷ 重做 | root.b.history( | 有代码 |
| 195 | pro_max/qml/PreviewStrategyPanel.qml:223 | onActivated | ComboBox | ↷ 重做 | root.b.setProvince(currentText) | 有代码 |
| 196 | pro_max/qml/PreviewStrategyPanel.qml:236 | onClicked | Button | 管理策略 | root.b.invoke("strategy") | 有代码 |
| 197 | pro_max/qml/PreviewStrategyPanel.qml:246 | onClicked | Button | 专业模式 | root.b.invoke("professional") | 有代码 |
| 198 | pro_max/qml/PreviewStrategyPanel.qml:304 | onAccepted | TextField | 全局倍率： | root.applyValue( | 有代码 |
| 199 | pro_max/qml/PreviewStrategyPanel.qml:322 | onClicked | Repeater | 全局倍率： | { | 有代码 |
| 200 | pro_max/qml/PreviewStrategyPanel.qml:368 | onToggled | CheckBox | 启用容量线（仅控制编辑权限） | { | 有代码 |
| 201 | pro_max/qml/PreviewStrategyPanel.qml:423 | onAccepted | TextField | 启用容量线（仅控制编辑权限） | root.applyValue( | 有代码 |
| 202 | pro_max/qml/PreviewStrategyPanel.qml:442 | onClicked | Button | ⚡ 一键最大需量 | demandMenu.popup() | 有代码 |
| 203 | pro_max/qml/PreviewStrategyPanel.qml:452 | onTriggered | MenuItem | 应用至当前分组 | root.b.maxDemand( | 有代码 |
| 204 | pro_max/qml/PreviewStrategyPanel.qml:460 | onTriggered | MenuItem | 应用至勾选分组 | root.b.maxDemand( | 有代码 |
| 205 | pro_max/qml/PreviewStrategyPanel.qml:468 | onTriggered | MenuItem | 应用至全部分组 | root.b.maxDemand( | 有代码 |
| 206 | pro_max/qml/ProfessionalWindow.qml:158 | onTriggered | Timer |  | { | 有代码 |
| 207 | pro_max/qml/ProfessionalWindow.qml:167 | onActivated | Shortcut |  | bridge.recalculate() | 有代码 |
| 208 | pro_max/qml/ProfessionalWindow.qml:173 | onActivated | Shortcut |  | bridge.calculateCapacity() | 有代码 |
| 209 | pro_max/qml/ProfessionalWindow.qml:179 | onActivated | Shortcut |  | bridge.updateEconomics() | 有代码 |
| 210 | pro_max/qml/ProfessionalWindow.qml:185 | onActivated | Shortcut |  | bridge.runFullFlow() | 有代码 |
| 211 | pro_max/qml/ProfessionalWindow.qml:338 | onClicked | Binding |  | { | 有代码 |
| 212 | pro_max/qml/ProfessionalWindow.qml:356 | onClicked |  |  | win.run(actionName) | 有代码 |
| 213 | pro_max/qml/ProfessionalWindow.qml:418 | onActivated | ComboBox | 分析引擎 | { | 有代码 |
| 214 | pro_max/qml/ProfessionalWindow.qml:445 | onActivated | ComboBox | 场景 | bridge.switchScenario(currentText) | 有代码 |
| 215 | pro_max/qml/ProfessionalWindow.qml:455 | onClicked | ActionButton | 恢复原始 | bridge.switchScenario("原始数据") | 有代码 |
| 216 | pro_max/qml/ProfessionalWindow.qml:608 | onClicked | Repeater |  | win.doStep(modelData.key) | 有代码 |
| 217 | pro_max/qml/ProfessionalWindow.qml:623 | onClicked | ActionButton | 一键全流程 | bridge.runFullFlow() | 有代码 |
| 218 | pro_max/qml/ProfessionalWindow.qml:692 | onClicked | CheckBox | 忽略负荷负值 | win.setParam( | 有代码 |
| 219 | pro_max/qml/ProfessionalWindow.qml:704 | onClicked | CheckBox | 需量限制 | win.setParam( | 有代码 |
| 220 | pro_max/qml/ProfessionalWindow.qml:716 | onClicked | CheckBox | 净需量法 | win.setParam( | 有代码 |
| 221 | pro_max/qml/ProfessionalWindow.qml:752 | onClicked | CheckBox | 降需测算 | win.setParam( | 有代码 |
| 222 | pro_max/qml/ProfessionalWindow.qml:845 | onActivated | ComboBox | 城市 | win.setParam( | 有代码 |
| 223 | pro_max/qml/ProfessionalWindow.qml:886 | onActivated | ComboBox | 系统效率 (%) | win.setParam( | 有代码 |
| 224 | pro_max/qml/ProfessionalWindow.qml:913 | onClicked | ActionButton | 应用光伏并重算 | bridge.applyPv() | 有代码 |
| 225 | pro_max/qml/ProfessionalWindow.qml:964 | onClicked | ActionButton | 全选 | bridge.setMonths( | 有代码 |
| 226 | pro_max/qml/ProfessionalWindow.qml:997 | onClicked | Repeater | 全选 | win.toggleMonth( | 有代码 |
| 227 | pro_max/qml/ProfessionalWindow.qml:1069 | onClicked | ActionButton | 方案建议书 | chapterDialog.open() | 有代码 |
| 228 | pro_max/qml/ProfessionalWindow.qml:1193 | onClicked | ActionButton | 导出报告 | win.showExport("report") | 有代码 |
| 229 | pro_max/qml/ProfessionalWindow.qml:1309 | onActivated | ComboBox | 选择月份 | bridge.selectMonth( | 有代码 |
| 230 | pro_max/qml/ProfessionalWindow.qml:1434 | onActivated | ComboBox | 规划模式 | win.setParam( | 有代码 |
| 231 | pro_max/qml/ProfessionalWindow.qml:1467 | onActivated | ComboBox | 评估策略 | win.setParam( | 有代码 |
| 232 | pro_max/qml/ProfessionalWindow.qml:1498 | onActivated | ComboBox | 充电段 | win.setParam( | 有代码 |
| 233 | pro_max/qml/ProfessionalWindow.qml:1522 | onActivated | ComboBox | 放电段 | win.setParam( | 有代码 |
| 234 | pro_max/qml/ProfessionalWindow.qml:1555 | onClicked | ActionButton | 计算配置容量 | bridge.calculateCapacity() | 有代码 |
| 235 | pro_max/qml/ProfessionalWindow.qml:1567 | onClicked | ActionButton | MILP精准 | win.run("milp") | 有代码 |
| 236 | pro_max/qml/ProfessionalWindow.qml:1575 | onClicked | ActionButton | 预测 | win.run("forecast") | 有代码 |
| 237 | pro_max/qml/ProfessionalWindow.qml:1583 | onClicked | ActionButton | MPC | win.run("mpc") | 有代码 |
| 238 | pro_max/qml/ProfessionalWindow.qml:1609 | onClicked | ActionButton | 计算满足天数 | bridge.calculateDays() | 有代码 |
| 239 | pro_max/qml/ProfessionalWindow.qml:1731 | onClicked | ActionButton | 取消计算 | bridge.cancel() | 有代码 |
| 240 | pro_max/qml/ProfessionalWindow.qml:1741 | onClicked | ActionButton | 光伏返送详情 | win.run("pvFeedback") | 有代码 |
| 241 | pro_max/qml/ProfessionalWindow.qml:1751 | onClicked | ActionButton | 导入电价 | priceDialog.open() | 有代码 |
| 242 | pro_max/qml/ProfessionalWindow.qml:1759 | onClicked | ActionButton | 导出CSV | win.showExport("space") | 有代码 |
| 243 | pro_max/qml/ProfessionalWindow.qml:1767 | onClicked | ActionButton | 导出报告 | win.showExport("report") | 有代码 |
| 244 | pro_max/qml/ProfessionalWindow.qml:1773 | onClicked | ActionButton | 关闭 | win.close() | 有代码 |
| 245 | pro_max/qml/ProfessionalWindow.qml:1785 | onAccepted | FileDialog | 关闭 | bridge.exportFile( | 有代码 |
| 246 | pro_max/qml/ProfessionalWindow.qml:1804 | onAccepted | FileDialog | 关闭 | bridge.runAction( | 有代码 |
| 247 | pro_max/qml/ProfessionalWindow.qml:1856 | onAccepted | Repeater |  | { | 有代码 |
| 248 | pro_max/qml/ProfessionalWindow.qml:1941 | onClicked | ActionButton | 复制 | { | 有代码 |
| 249 | pro_max/qml/ProfessionalWindow.qml:1957 | onClicked | ActionButton | 导出HTML | win.showExport("proposal") | 有代码 |
| 250 | pro_max/qml/ProfessionalWindow.qml:1964 | onClicked | ActionButton | 关闭 | resultDialog.close() | 有代码 |
| 251 | pro_max/qml/RunDialogs.qml:315 | onActivated | Shortcut |  | root.cancelCurrent() | 有代码 |
| 252 | pro_max/qml/RunDialogs.qml:363 | onActivated | ComboBox | 工作表 | function(index) { | 有代码 |
| 253 | pro_max/qml/RunDialogs.qml:372 | onClicked | Button | 智能识别 | root.loadSheet(root.sheetIndex, false) | 有代码 |
| 254 | pro_max/qml/RunDialogs.qml:468 | onToggled | ListView | 负荷列 | loads.setProperty( | 有代码 |
| 255 | pro_max/qml/RunDialogs.qml:540 | onClicked | MouseArea | 应用到所有文件 | { | 有代码 |
| 256 | pro_max/qml/RunDialogs.qml:554 | onToggled | CheckBox |  | groups.setProperty( | 有代码 |
| 257 | pro_max/qml/RunDialogs.qml:607 | onAccepted | TextField | 1 | root.refreshPreview() | 有代码 |
| 258 | pro_max/qml/RunDialogs.qml:614 | onClicked | Button | 刷新预览 | root.refreshPreview() | 有代码 |
| 259 | pro_max/qml/RunDialogs.qml:697 | onClicked | Button | 跳过此文件 | root.send({"skip": true}) | 有代码 |
| 260 | pro_max/qml/RunDialogs.qml:704 | onClicked | Button | 全选 | { | 有代码 |
| 261 | pro_max/qml/RunDialogs.qml:714 | onClicked | Button | 取消全选 | { | 有代码 |
| 262 | pro_max/qml/RunDialogs.qml:724 | onClicked | Button | 取消 | root.cancelCurrent() | 有代码 |
| 263 | pro_max/qml/RunDialogs.qml:733 | onClicked | Button | 取消 | root.submit() | 有代码 |
| 264 | pro_max/qml/RunPanelWindow.qml:146 | onAccepted | Dialog |  | root.noticeAcknowledged() | 有代码 |
| 265 | pro_max/qml/WorkbenchDialogs.qml:226 | onClicked | Button | 否 | root.respond(false) | 有代码 |
| 266 | pro_max/qml/WorkbenchDialogs.qml:233 | onClicked | Button | 否 | root.respond(true) | 有代码 |
| 267 | pro_max/qml/WorkbenchDialogs.qml:247 | onAccepted | Modal | 否 | app.saveSettings({ | 有代码 |
| 268 | pro_max/qml/WorkbenchDialogs.qml:347 | onClicked | Button | 浏览 | { | 有代码 |
| 269 | pro_max/qml/WorkbenchDialogs.qml:401 | onClicked | Button | 查看手册 | root.openManual() | 有代码 |
| 270 | pro_max/qml/WorkbenchDialogs.qml:410 | onClicked | Button | 进入工作台 | { | 有代码 |
| 271 | pro_max/qml/WorkbenchDialogs.qml:483 | onClicked | Button | 上一步 | root.tourStep-- | 有代码 |
| 272 | pro_max/qml/WorkbenchDialogs.qml:491 | onClicked | Button | 上一步 | { | 有代码 |
| 273 | pro_max/qml/WorkbenchDialogs.qml:572 | onClicked | Button | 打开文件夹 | app.openOutput() | 有代码 |
| 274 | pro_max/qml/WorkbenchDialogs.qml:577 | onClicked | Button | 复制路径 | app.copyText(root.result.output_dir) | 有代码 |
| 275 | pro_max/qml/WorkbenchDialogs.qml:583 | onClicked | Button | 打开报告 | app.openPath(root.result.report) | 有代码 |
| 276 | pro_max/qml/WorkbenchDialogs.qml:589 | onClicked | Button | Excel 明细 | app.openPath(root.result.excel) | 有代码 |
| 277 | pro_max/qml/WorkbenchDialogs.qml:596 | onClicked | Button | 重试失败项 | { | 有代码 |
| 278 | pro_max/qml/WorkbenchDialogs.qml:610 | onClicked | Button | 返回预览 | { | 有代码 |
| 279 | pro_max/qml/WorkbenchDialogs.qml:626 | onAccepted | Modal | 返回预览 | app.invokeTool("retry", { | 有代码 |
| 280 | pro_max/qml/WorkbenchDialogs.qml:680 | onClicked | Button | 添加项目目录… | { | 有代码 |
| 281 | pro_max/qml/WorkbenchDialogs.qml:712 | onClicked | Button | 移除 | { | 有代码 |
| 282 | pro_max/qml/WorkbenchDialogs.qml:728 | onClicked | Button | 取消 | batchDlg.close() | 有代码 |
| 283 | pro_max/qml/WorkbenchDialogs.qml:736 | onClicked | Button | 开始批量处理 | { | 有代码 |
| 284 | pro_max/qml/WorkbenchDialogs.qml:753 | onAccepted | Native.FolderDialog | 开始批量处理 | { | 有代码 |
| 285 | pro_max/qml/auxiliary/AuxiliaryWindow.qml:76 | onActivated | Shortcut |  | root.cancelDialog() | 有代码 |
| 286 | pro_max/qml/auxiliary/AuxiliaryWindow.qml:169 | onClicked | Button | 取消 | noticePopup.close() | 有代码 |
| 287 | pro_max/qml/auxiliary/AuxiliaryWindow.qml:176 | onClicked | Button | 确定 | { | 有代码 |
| 288 | pro_max/qml/auxiliary/PVFeedbackDialog.qml:63 | onActivated | ComboBox | 选择月份: | { | 有代码 |
| 289 | pro_max/qml/auxiliary/PVFeedbackDialog.qml:274 | onClicked | Button | 确定 | root.api.acceptFeedback() | 有代码 |
| 290 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:216 | onToggled | CheckBox |  | { | 有代码 |
| 291 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:251 | onClicked | MouseArea |  | function(mouse) { | 有代码 |
| 292 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:336 | onClicked | Button | 应用匹配 | { | 有代码 |
| 293 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:378 | onClicked | ListView | 应用匹配 | pvList.currentIndex = index | 有代码 |
| 294 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:397 | onClicked | Button | 🔄 自动匹配 | { | 有代码 |
| 295 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:417 | onClicked | Button | ✔ 确认 | { | 有代码 |
| 296 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:430 | onClicked | Button | ❌ 取消 | root.cancelDialog() | 有代码 |
| 297 | pro_max/qml/auxiliary/ProfessionalModeDialog.qml:273 | onClicked | Button | ❌ 取消 | root.cancelDialog() | 有代码 |
| 298 | pro_max/qml/auxiliary/ProfessionalModeDialog.qml:287 | onClicked | Button | ✅ 进入分析 | { | 有代码 |
| 299 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:83 | onActivated | ComboBox | 目标年份: | { | 有代码 |
| 300 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:266 | onActivated | ComboBox |  | { | 有代码 |
| 301 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:285 | onActivated | ComboBox |  | { | 有代码 |
| 302 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:312 | onClicked | Button | 🤖 自动推荐 | { | 有代码 |
| 303 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:332 | onToggled | CheckBox | 全部缺失月份使用平均曲线 | { | 有代码 |
| 304 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:354 | onClicked | Button | 🔄 恢复原始数据 | { | 有代码 |
| 305 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:383 | onClicked | Button | 取消 | root.cancelDialog() | 有代码 |
| 306 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:397 | onClicked | Button | 确定 | { | 有代码 |
| 307 | pro_max/qml/motion/BlueprintTransition.qml:118 | onTriggered | FrameAnimation |  | { | 有代码 |
| 308 | pro_max/qml/motion/MappingProgressTransition.qml:209 | onTriggered | FrameAnimation |  | root.advance(Math.min(frameTime, 0.1)) | 有代码 |
| 309 | pro_max/qml/motion/ParticleOverlay.qml:220 | onTriggered | FrameAnimation |  | { | 有代码 |
| 310 | pro_max/qml/motion/SplashAnimation.qml:182 | onTriggered | FrameAnimation |  | root.tick(frameTime) | 有代码 |
| 311 | pro_max/qml/motion/Stage.qml:105 | onClicked | MouseArea |  | function(mouse) { | 有代码 |
| 312 | pro_max/qml/motion/Toast.qml:115 | onTriggered | Timer |  | root.dismiss() | 有代码 |
| 313 | pro_max/qml/motion/Toast.qml:251 | onClicked | B.ToolButton | × | root.dismiss() | 有代码 |
| 314 | pro_max/qml/motion/TourOverlay.qml:322 | onTriggered | Timer |  | root.refreshTarget() | 有代码 |
| 315 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:351 | onActivated | Shortcut |  | root.undo() | 有代码 |
| 316 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:363 | onActivated | Shortcut |  | root.redo() | 有代码 |
| 317 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:372 | onTriggered | Timer |  | { | 有代码 |
| 318 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:526 | onClicked | CheckBox | 全选所有月份 | { | 有代码 |
| 319 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:565 | onClicked | Repeater |  | { | 有代码 |
| 320 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:717 | onClicked | MouseArea |  | function(mouse) { | 有代码 |
| 321 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:946 | onClicked | StrategyButton | 添加 | periodEditor.openPeriod(-1) | 有代码 |
| 322 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:956 | onClicked | StrategyButton | 编辑 | root.editSelected() | 有代码 |
| 323 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:967 | onClicked | StrategyButton | 删除 | root.deleteSelected() | 有代码 |
| 324 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:977 | onClicked | StrategyButton | 清空 | root.clearAll() | 有代码 |
| 325 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:987 | onClicked | StrategyButton | 改类型 | root.changeSelectedType() | 有代码 |
| 326 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:995 | onClicked | StrategyButton | 经典模板 | root.perform( | 有代码 |
| 327 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:1007 | onClicked | StrategyButton | 夏季模板 | root.perform( | 有代码 |
| 328 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:1028 | onClicked | StrategyButton | 撤销 Ctrl+Z | root.undo() | 有代码 |
| 329 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:1041 | onClicked | StrategyButton | 重做 Ctrl+Y | root.redo() | 有代码 |
| 330 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:1068 | onClicked | StrategyButton | 取消 | root.close() | 有代码 |
| 331 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:1077 | onClicked | StrategyButton | 保存 | root.saveGroup() | 有代码 |
| 332 | pro_max/qml/strategy/PeriodEditDialog.qml:99 | onAccepted | TextField | ⏱ 开始时间 | { | 有代码 |
| 333 | pro_max/qml/strategy/PeriodEditDialog.qml:122 | onAccepted | TextField | ⏱ 结束时间 | root.submit() | 有代码 |
| 334 | pro_max/qml/strategy/PeriodEditDialog.qml:168 | onClicked | StrategyButton | 取消 | root.close() | 有代码 |
| 335 | pro_max/qml/strategy/PeriodEditDialog.qml:176 | onClicked | StrategyButton | 确定 | root.submit() | 有代码 |
| 336 | pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:402 | onClicked | MouseArea |  | { | 有代码 |
| 337 | pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:531 | onClicked | StrategyButton | 添加策略组 | root.addGroup() | 有代码 |
| 338 | pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:541 | onClicked | StrategyButton | 编辑选中组 | root.editGroup() | 有代码 |
| 339 | pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:552 | onClicked | StrategyButton | 删除选中组 | root.deleteGroup() | 有代码 |
| 340 | pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:564 | onClicked | StrategyButton | 删除选中组 | root.fetchPrice() | 有代码 |
| 341 | pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:592 | onClicked | StrategyButton | 关闭 | root.close() | 有代码 |
| 342 | pro_max/qml/strategy/StrategyManager.qml:355 | onTriggered | Timer |  | root.toastMessage = "" | 有代码 |
| 343 | pro_max/qml/strategy/StrategyManager.qml:385 | onTriggered | MenuItem | 重命名省份 | { | 有代码 |
| 344 | pro_max/qml/strategy/StrategyManager.qml:395 | onTriggered | MenuItem | 编辑时段策略 | { | 有代码 |
| 345 | pro_max/qml/strategy/StrategyManager.qml:407 | onTriggered | MenuItem | 删除省份 | { | 有代码 |
| 346 | pro_max/qml/strategy/StrategyManager.qml:423 | onTriggered | MenuItem | 编辑策略组 | { | 有代码 |
| 347 | pro_max/qml/strategy/StrategyManager.qml:604 | onClicked | MouseArea |  | function(mouse) { | 有代码 |
| 348 | pro_max/qml/strategy/StrategyManager.qml:704 | onClicked | MouseArea |  | { | 有代码 |
| 349 | pro_max/qml/strategy/StrategyManager.qml:767 | onClicked | StrategyButton | 新建省份 | root.newProvince() | 有代码 |
| 350 | pro_max/qml/strategy/StrategyManager.qml:777 | onClicked | StrategyButton | 编辑省份 | root.editProvince( | 有代码 |
| 351 | pro_max/qml/strategy/StrategyManager.qml:790 | onClicked | StrategyButton | 删除省份 | root.deleteProvince( | 有代码 |
| 352 | pro_max/qml/strategy/StrategyManager.qml:806 | onClicked | StrategyButton | 导入内置策略 | root.importBuiltin() | 有代码 |
| 353 | pro_max/qml/strategy/StrategyManager.qml:831 | onClicked | StrategyButton | 导出策略 | root.exportStrategy() | 有代码 |
| 354 | pro_max/qml/strategy/StrategyManager.qml:853 | onClicked | StrategyButton | 取消 | root.close() | 有代码 |
| 355 | pro_max/qml/strategy/StrategyManager.qml:862 | onClicked | StrategyButton | 确定 | root.acceptSelection() | 有代码 |
| 356 | pro_max/qml/strategy/StrategyWindow.qml:288 | onActivated | Shortcut |  | host.close() | 有代码 |
| 357 | pro_max/qml/strategy/StrategyWindow.qml:398 | onAccepted | TextField |  | messageDialog.submit() | 有代码 |
| 358 | pro_max/qml/strategy/StrategyWindow.qml:426 | onClicked | StrategyButton | 取消 | messageDialog.close() | 有代码 |
| 359 | pro_max/qml/strategy/StrategyWindow.qml:440 | onClicked | StrategyButton | 确定 | messageDialog.submit() | 有代码 |

