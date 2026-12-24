# UI 按键审计 · 全量逐项表（697 条交互 handler）

口径：每行一个交互 handler（onClicked / onPressed / onToggled / onTriggered / onTextEdited / onDropped ...）。
结论 = 静态判定：调用 <目标>（最多 3 个，→ 连接）；表达式（无函数调用）；空handler；仅console.log。
文案 = 本控件块（花括号深度栈）内的 text:；跨行三元支持；ToolTip.text 不算；没有 text 的控件留空（不向上层借）。
动态点击结果见 ui-audit-2026-12-24.md。

## pro（290 个交互 handler）

| # | 文件:行 | 信号 | 控件 | 文案 | handler | 结论 |
|---|---|---|---|---|---|---|
| 1 | pro/qml/DropOverlay.qml:26 | onEntered | DropArea |  | function(drag) { | 调用 root.api.canDrop → drag.acceptProposedAction |
| 2 | pro/qml/DropOverlay.qml:40 | onDropped | DropArea |  | function(drop) { | 调用 urls.push → drop.acceptProposedAction → root.api.dropFiles |
| 3 | pro/qml/ExportConfirmDialog.qml:271 | onActivated | Shortcut |  | dlg.cancelGeneration() | 调用 dlg.cancelGeneration |
| 4 | pro/qml/ExportConfirmDialog.qml:624 | onMovementStarted | ListView |  | dlg.flushEditor() | 调用 dlg.flushEditor |
| 5 | pro/qml/ExportConfirmDialog.qml:696 | onClicked | MouseArea |  | function(mouse) { | 调用 dlg.flushEditor → dlg.api.pick → Boolean |
| 6 | pro/qml/ExportConfirmDialog.qml:706 | onDoubleClicked | MouseArea |  | function(mouse) { | 调用 editor.begin |
| 7 | pro/qml/ExportConfirmDialog.qml:753 | onToggled | CheckBox |  | { | 调用 dlg.flushEditor → dlg.api.setChecked |
| 8 | pro/qml/ExportConfirmDialog.qml:844 | onToggled | CheckBox |  | { | 调用 dlg.flushEditor → dlg.api.setHighlight |
| 9 | pro/qml/ExportConfirmDialog.qml:1002 | onTextEdited | TextField |  | dirty = true | 表达式（无函数调用） |
| 10 | pro/qml/ExportConfirmDialog.qml:1004 | onAccepted | TextField |  | { | 调用 commit → table.forceActiveFocus |
| 11 | pro/qml/ExportConfirmDialog.qml:1038 | onClicked | LgBtn | 倍率… | dlg.beginBatch("multiplier") | 调用 dlg.beginBatch |
| 12 | pro/qml/ExportConfirmDialog.qml:1044 | onClicked | LgBtn | 容量… | dlg.beginBatch("billing") | 调用 dlg.beginBatch |
| 13 | pro/qml/ExportConfirmDialog.qml:1050 | onClicked | LgBtn | 重置自定义 | dlg.askReset() | 调用 dlg.askReset |
| 14 | pro/qml/ExportConfirmDialog.qml:1058 | onClicked | LgBtn | 显示全部 / 仅显示自定义项 | { | 调用 dlg.flushEditor → dlg.api.setOnlyCustom |
| 15 | pro/qml/ExportConfirmDialog.qml:1088 | onClicked | LgBtn | 全选 | { | 调用 dlg.flushEditor → dlg.api.selectAll |
| 16 | pro/qml/ExportConfirmDialog.qml:1097 | onClicked | LgBtn | 全不选 | { | 调用 dlg.flushEditor → dlg.api.deselectAll |
| 17 | pro/qml/ExportConfirmDialog.qml:1106 | onClicked | LgBtn | 反选 | { | 调用 dlg.flushEditor → dlg.api.invert |
| 18 | pro/qml/ExportConfirmDialog.qml:1175 | onTextEdited | TextField |  | { | 调用 dlg.api.setOutputDir |
| 19 | pro/qml/ExportConfirmDialog.qml:1184 | onClicked | LgBtn | 浏览 | { | 调用 dlg.flushEditor → dlg.api.folderUrl → folderPicker.open |
| 20 | pro/qml/ExportConfirmDialog.qml:1197 | onClicked | LgBtn | 新建文件夹 | { | 调用 dlg.flushEditor → dlg.api.setOutputDir → folderNameDialog.open |
| 21 | pro/qml/ExportConfirmDialog.qml:1211 | onClicked | LgBtn | 打开文件夹 | { | 调用 dlg.flushEditor → dlg.api.setOutputDir → dlg.api.openCurrentDir |
| 22 | pro/qml/ExportConfirmDialog.qml:1239 | onClicked | LgBtn | 确定生成 | dlg.acceptGeneration() | 调用 dlg.acceptGeneration |
| 23 | pro/qml/ExportConfirmDialog.qml:1247 | onClicked | LgBtn | 返回预览窗口 | dlg.backToPreview() | 调用 dlg.backToPreview |
| 24 | pro/qml/ExportConfirmDialog.qml:1253 | onClicked | LgBtn | 取消 | dlg.cancelGeneration() | 调用 dlg.cancelGeneration |
| 25 | pro/qml/ExportConfirmDialog.qml:1267 | onAccepted | Native.FolderDialog |  | { | 调用 dlg.api.localPath → dlg.api.setOutputDir → dlg.api.refreshPaths |
| 26 | pro/qml/ExportConfirmDialog.qml:1336 | onClicked | LgBtn | 确定 | messageDialog.close() | 调用 messageDialog.close |
| 27 | pro/qml/ExportConfirmDialog.qml:1341 | onClosed | Dialog | 确定 | { | 调用 start → dlg.hide |
| 28 | pro/qml/ExportConfirmDialog.qml:1450 | onClicked | LgBtn | 取消 | multDialog.close() | 调用 multDialog.close |
| 29 | pro/qml/ExportConfirmDialog.qml:1458 | onClicked | LgBtn | 确定 | { | 调用 dlg.api.batch → value.toFixed → multDialog.close |
| 30 | pro/qml/ExportConfirmDialog.qml:1474 | onOpened | Dialog | 输入新的倍率值： | multSpin.forceActiveFocus() | 调用 multSpin.forceActiveFocus |
| 31 | pro/qml/ExportConfirmDialog.qml:1536 | onAccepted | TextField |  | billDialog.submit() | 调用 billDialog.submit |
| 32 | pro/qml/ExportConfirmDialog.qml:1549 | onClicked | LgBtn | 取消 | billDialog.close() | 调用 billDialog.close |
| 33 | pro/qml/ExportConfirmDialog.qml:1557 | onClicked | LgBtn | 确定 | billDialog.submit() | 调用 billDialog.submit |
| 34 | pro/qml/ExportConfirmDialog.qml:1562 | onOpened | Dialog | 输入容量值（留空表示删除容量）： | { | 调用 batchBillEdit.forceActiveFocus → batchBillEdit.selectAll |
| 35 | pro/qml/ExportConfirmDialog.qml:1621 | onClicked | LgBtn | 否 | resetDialog.close() | 调用 resetDialog.close |
| 36 | pro/qml/ExportConfirmDialog.qml:1629 | onClicked | LgBtn | 是 | { | 调用 resetDialog.close → dlg.api.resetCustom |
| 37 | pro/qml/ExportConfirmDialog.qml:1699 | onAccepted | TextField | 子目录 | folderNameDialog.submit() | 调用 folderNameDialog.submit |
| 38 | pro/qml/ExportConfirmDialog.qml:1712 | onClicked | LgBtn | 取消 | folderNameDialog.close() | 调用 folderNameDialog.close |
| 39 | pro/qml/ExportConfirmDialog.qml:1720 | onClicked | LgBtn | 确定 | folderNameDialog.submit() | 调用 folderNameDialog.submit |
| 40 | pro/qml/ExportConfirmDialog.qml:1725 | onOpened | Dialog | 输入文件夹名称： | { | 调用 folderNameEdit.forceActiveFocus → folderNameEdit.selectAll |
| 41 | pro/qml/FileListPanel.qml:204 | onClicked | LgBtn | 添加文件 | root.addRequested() | 调用 root.addRequested |
| 42 | pro/qml/FileListPanel.qml:214 | onClicked | LgBtn | 移除选中 | root.removeSelection() | 调用 root.removeSelection |
| 43 | pro/qml/FileListPanel.qml:224 | onClicked | LgBtn | 清空 | root.requestClear() | 调用 root.requestClear |
| 44 | pro/qml/FileListPanel.qml:247 | onClicked | MouseArea |  | function(mouse) { | 调用 root.clearSelection → mapToItem → emptyMenu.popup |
| 45 | pro/qml/FileListPanel.qml:421 | onClicked | MouseArea |  | function(mouse) { | 调用 root.openItemMenu → root.selectIndex |
| 46 | pro/qml/FileListPanel.qml:436 | onDoubleClicked | MouseArea |  | function(mouse) { | 调用 root.api.openLocation |
| 47 | pro/qml/FileListPanel.qml:552 | onTriggered | MenuItem | 打开文件所在位置 | root.api.openLocation( | 调用 root.api.openLocation |
| 48 | pro/qml/FileListPanel.qml:566 | onTriggered | MenuItem | 移除选中的  | root.removeSelection() | 调用 root.removeSelection |
| 49 | pro/qml/FileListPanel.qml:581 | onTriggered | MenuItem | 清空列表 | root.requestClear() | 调用 root.requestClear |
| 50 | pro/qml/FileListPanel.qml:643 | onClicked | LgBtn | 取消 | confirmClear.close() | 调用 confirmClear.close |
| 51 | pro/qml/FileListPanel.qml:652 | onClicked | LgBtn | 清空 | { | 调用 root.clearSelection → root.api.clearFiles → confirmClear.close |
| 52 | pro/qml/HelpIcon.qml:79 | onClicked | AbstractButton | ? | { | 调用 helpDlg.open |
| 53 | pro/qml/HelpIcon.qml:187 | onClicked | LgBtn | 知道了 | helpDlg.close() | 调用 helpDlg.close |
| 54 | pro/qml/Main.qml:76 | onAccepted | FileDialog |  | app.addFiles(selectedFiles) | 调用 app.addFiles |
| 55 | pro/qml/Main.qml:131 | onClicked | LgBtn | 时段策略 ·  / 时段策略 | strategyManager.openManager() | 调用 strategyManager.openManager |
| 56 | pro/qml/Main.qml:237 | onClicked | LgBtn | 开始生成 | app.start() | 调用 app.start |
| 57 | pro/qml/Main.qml:243 | onClicked | LgBtn | 取消 | app.cancel() | 调用 app.cancel |
| 58 | pro/qml/Main.qml:248 | onToggled | CheckBox | 快速模式（跳过预览设置，仍会显示导出确认） | tools.setQuickMode(checked) | 调用 tools.setQuickMode |
| 59 | pro/qml/MainMenuBar.qml:29 | onTriggered | Action | 添加表格文件... | root.addRequested() | 调用 root.addRequested |
| 60 | pro/qml/MainMenuBar.qml:36 | onTriggered | Action | 清空文件列表 | root.clearRequested() | 调用 root.clearRequested |
| 61 | pro/qml/MainMenuBar.qml:45 | onTriggered | Action | 开始处理 | root.startRequested() | 调用 root.startRequested |
| 62 | pro/qml/MainMenuBar.qml:53 | onTriggered | Action | 打开输出文件夹 | root.tools.openOutput() | 调用 root.tools.openOutput |
| 63 | pro/qml/MainMenuBar.qml:62 | onTriggered | Action | 导入配置... | importDialog.open() | 调用 importDialog.open |
| 64 | pro/qml/MainMenuBar.qml:68 | onTriggered | Action | 导出配置... | exportDialog.open() | 调用 exportDialog.open |
| 65 | pro/qml/MainMenuBar.qml:77 | onTriggered | Action | 退出 | root.exitRequested() | 调用 root.exitRequested |
| 66 | pro/qml/MainMenuBar.qml:91 | onTriggered | Action | 暗色主题 | root.toggleThemeRequested() | 调用 root.toggleThemeRequested |
| 67 | pro/qml/MainMenuBar.qml:101 | onTriggered | Action | 关于 | root.tools.showAbout() | 调用 root.tools.showAbout |
| 68 | pro/qml/MainMenuBar.qml:111 | onActivated | Shortcut |  | root.startRequested() | 调用 root.startRequested |
| 69 | pro/qml/MainMenuBar.qml:124 | onAccepted | NativeDialogs.FileDialog |  | { | 调用 root.tools.requestImportConfig |
| 70 | pro/qml/MainMenuBar.qml:141 | onAccepted | NativeDialogs.FileDialog |  | { | 调用 root.tools.exportConfig |
| 71 | pro/qml/MappingDialog.qml:126 | onClosed | Dialog |  | { | 调用 api.saveSize → Math.round |
| 72 | pro/qml/MappingDialog.qml:250 | onActivated | ComboBox |  | function(index) { | 调用 dlg.api.selectSheet |
| 73 | pro/qml/MappingDialog.qml:322 | onValueModified | SpinBox |  | { | 调用 dlg.api.setOption |
| 74 | pro/qml/MappingDialog.qml:357 | onActivated | ComboBox |  | function(index) { | 调用 dlg.api.setOption |
| 75 | pro/qml/MappingDialog.qml:396 | onActivated | ComboBox |  | function(index) { | 调用 dlg.api.setOption |
| 76 | pro/qml/MappingDialog.qml:425 | onClicked | LgBtn | 重试 / 刷新列名 | dlg.api.refresh() | 调用 dlg.api.refresh |
| 77 | pro/qml/MappingDialog.qml:492 | onClicked | LgBtn | 重试 | dlg.api.refresh() | 调用 dlg.api.refresh |
| 78 | pro/qml/MappingDialog.qml:499 | onClicked | LgBtn | 跳过此文件 | dlg.skipFile() | 调用 dlg.skipFile |
| 79 | pro/qml/MappingDialog.qml:506 | onClicked | LgBtn | 取消全部 | dlg.cancelAll() | 调用 dlg.cancelAll |
| 80 | pro/qml/MappingDialog.qml:596 | onClicked | RadioButton | 长表（单列负荷） | dlg.api.setField( | 调用 dlg.api.setField |
| 81 | pro/qml/MappingDialog.qml:621 | onClicked | LgBtn | 查看示例 | dlg.api.openSample( | 调用 dlg.api.openSample |
| 82 | pro/qml/MappingDialog.qml:637 | onToggled | CheckBox | 该负荷列是累计示数（自动差分为功率） | dlg.api.setField( | 调用 dlg.api.setField |
| 83 | pro/qml/MappingDialog.qml:663 | onClicked | RadioButton | 宽表（多列时间点负荷） | dlg.api.setField( | 调用 dlg.api.setField |
| 84 | pro/qml/MappingDialog.qml:688 | onClicked | LgBtn | 查看示例 | dlg.api.openSample( | 调用 dlg.api.openSample |
| 85 | pro/qml/MappingDialog.qml:701 | onClicked | RadioButton | 转置宽表（日期作为负荷数据列） | dlg.api.setField( | 调用 dlg.api.setField |
| 86 | pro/qml/MappingDialog.qml:717 | onClicked | RadioButton | 正向有功示数表 | dlg.api.setField( | 调用 dlg.api.setField |
| 87 | pro/qml/MappingDialog.qml:741 | onClicked | LgBtn | 查看示例 | dlg.api.openSample( | 调用 dlg.api.openSample |
| 88 | pro/qml/MappingDialog.qml:818 | onChosen | MappingField |  | function(value) { | 调用 dlg.api.setField |
| 89 | pro/qml/MappingDialog.qml:845 | onChosen | MappingField |  | function(value) { | 调用 dlg.api.setField |
| 90 | pro/qml/MappingDialog.qml:867 | onChosen | MappingField |  | function(value) { | 调用 dlg.api.setField |
| 91 | pro/qml/MappingDialog.qml:891 | onChosen | MappingField |  | function(value) { | 调用 dlg.api.setField |
| 92 | pro/qml/MappingDialog.qml:974 | onToggled | CheckBox |  | { | 调用 dlg.api.toggleLoad |
| 93 | pro/qml/MappingDialog.qml:1303 | onClicked | LgBtn | 智能识别 | dlg.api.recognize() | 调用 dlg.api.recognize |
| 94 | pro/qml/MappingDialog.qml:1312 | onClicked | LgBtn | 上次配置 | dlg.api.useLast() | 调用 dlg.api.useLast |
| 95 | pro/qml/MappingDialog.qml:1322 | onClicked | LgBtn | 撤销识别 | dlg.api.undo() | 调用 dlg.api.undo |
| 96 | pro/qml/MappingDialog.qml:1333 | onClicked | LgBtn | 跳过此文件 | dlg.skipFile() | 调用 dlg.skipFile |
| 97 | pro/qml/MappingDialog.qml:1340 | onClicked | LgBtn | 取消全部 | dlg.cancelAll() | 调用 dlg.cancelAll |
| 98 | pro/qml/MappingDialog.qml:1349 | onClicked | LgBtn | 确认 | dlg.finish() | 调用 dlg.finish |
| 99 | pro/qml/MappingDialog.qml:1360 | onActivated | Shortcut |  | dlg.cancelAll() | 调用 dlg.cancelAll |
| 100 | pro/qml/MappingDialog.qml:1370 | onActivated | Shortcut |  | dlg.finish() | 调用 dlg.finish |
| 101 | pro/qml/MappingDialog.qml:1435 | onClicked | LgBtn | 知道了 | noticeDlg.close() | 调用 noticeDlg.close |
| 102 | pro/qml/MappingField.qml:44 | onActivated | ComboBox |  | function(index) { | 调用 root.chosen → textAt |
| 103 | pro/qml/PVFeedbackDialog.qml:55 | onActivated | ComboBox |  | { | 调用 root.bridge.selectPVMonth |
| 104 | pro/qml/PVFeedbackDialog.qml:90 | onClicked | LgBtn | 确定 | root.accept() | 调用 root.accept |
| 105 | pro/qml/PreviewDialog.qml:427 | onActivated | Shortcut |  | root.selectHighlight(0) | 调用 root.selectHighlight |
| 106 | pro/qml/PreviewDialog.qml:433 | onActivated | Shortcut |  | root.selectHighlight(1) | 调用 root.selectHighlight |
| 107 | pro/qml/PreviewDialog.qml:439 | onActivated | Shortcut |  | root.selectHighlight(2) | 调用 root.selectHighlight |
| 108 | pro/qml/PreviewDialog.qml:445 | onActivated | Shortcut |  | root.selectHighlight(3) | 调用 root.selectHighlight |
| 109 | pro/qml/PreviewDialog.qml:451 | onActivated | Shortcut |  | root.run("professional") | 调用 root.run |
| 110 | pro/qml/PreviewDialog.qml:468 | onActivated | Shortcut |  | root.finish(false) | 调用 root.finish |
| 111 | pro/qml/PreviewDialog.qml:474 | onAccepted | Native.ColorDialog |  | { | 调用 root.setOption → selectedColor.toString |
| 112 | pro/qml/PreviewDialog.qml:487 | onAccepted | Native.FolderDialog |  | { | 调用 root.run → selectedFolder.toString |
| 113 | pro/qml/PreviewDialog.qml:501 | onAccepted | Native.FileDialog |  | { | 调用 root.run → selectedFile.toString |
| 114 | pro/qml/PreviewDialog.qml:516 | onAccepted | Native.FileDialog |  | { | 调用 root.run → selectedFile.toString |
| 115 | pro/qml/PreviewDialog.qml:570 | onAccepted | Dialog |  | root.run(operation, argumentsMap) | 调用 root.run |
| 116 | pro/qml/PreviewDialog.qml:600 | onAccepted | TextField |  | inputDialog.accept() | 调用 inputDialog.accept |
| 117 | pro/qml/PreviewDialog.qml:604 | onAccepted | Dialog | newFolder / 输入文件夹名称: / 输 | { | 调用 root.run |
| 118 | pro/qml/PreviewDialog.qml:648 | onClicked | CheckBox |  | { | 调用 Object.assign |
| 119 | pro/qml/PreviewDialog.qml:660 | onAccepted | Dialog | 勾选表号: | { | 调用 selected.push → root.run |
| 120 | pro/qml/PreviewDialog.qml:700 | onWheel | WheelHandler |  | function(event) { | 调用 root.zoomBy |
| 121 | pro/qml/PreviewDialog.qml:760 | onTextEdited | TextField |  | { | 调用 root.run |
| 122 | pro/qml/PreviewDialog.qml:776 | onActivated | ComboBox |  | function(index) { | 调用 root.run → Qt.callLater |
| 123 | pro/qml/PreviewDialog.qml:895 | onClicked | ToolButton | ▾ / ▸ | { | 调用 root.run |
| 124 | pro/qml/PreviewDialog.qml:918 | onClicked | CheckBox |  | { | 调用 root.run → root.navigate |
| 125 | pro/qml/PreviewDialog.qml:976 | onClicked | MouseArea |  | function(mouse) { | 调用 root.run → root.navigate → keySurface.forceActiveFocus |
| 126 | pro/qml/PreviewDialog.qml:998 | onDoubleClicked | MouseArea |  | { | 调用 root.run |
| 127 | pro/qml/PreviewDialog.qml:1028 | onClicked | B | 全选 | root.run( | 调用 root.run |
| 128 | pro/qml/PreviewDialog.qml:1036 | onClicked | B | 全不选 | root.run( | 调用 root.run |
| 129 | pro/qml/PreviewDialog.qml:1045 | onClicked | B | ↩ 恢复勾选 | root.run("undoCheck") | 调用 root.run |
| 130 | pro/qml/PreviewDialog.qml:1065 | onClicked | B | 按表号多选... | { | 调用 root.info → assetDialog.open |
| 131 | pro/qml/PreviewDialog.qml:1082 | onClicked | B | 扫描摘要 | root.run("summary") | 调用 root.run |
| 132 | pro/qml/PreviewDialog.qml:1122 | onClicked | B | ◀ | { | 调用 root.navigate |
| 133 | pro/qml/PreviewDialog.qml:1140 | onClicked | B | ▶ | { | 调用 root.navigate |
| 134 | pro/qml/PreviewDialog.qml:1175 | onClicked | B | 导出中间宽表 (检查数据透视) | root.run("midwide") | 调用 root.run |
| 135 | pro/qml/PreviewDialog.qml:1195 | onActivated | ComboBox |  | function(index) { | 调用 root.run → textAt |
| 136 | pro/qml/PreviewDialog.qml:1212 | onClicked | B | 保存为模板 | { | 调用 root.input |
| 137 | pro/qml/PreviewDialog.qml:1226 | onClicked | B | 导出模板... | { | 调用 root.info → exportDialog.open |
| 138 | pro/qml/PreviewDialog.qml:1249 | onClicked | B | 导入模板... | importDialog.open() | 调用 importDialog.open |
| 139 | pro/qml/PreviewDialog.qml:1284 | onCommitted | PreviewNumber |  | function(newValue) { | 调用 root.run |
| 140 | pro/qml/PreviewDialog.qml:1292 | onClicked | HelpButton |  | root.help("multiplier") | 调用 root.help |
| 141 | pro/qml/PreviewDialog.qml:1305 | onClicked | B | 应用至当前 | root.scopeApply( | 调用 root.scopeApply |
| 142 | pro/qml/PreviewDialog.qml:1315 | onClicked | B | 应用至勾选 | root.scopeApply( | 调用 root.scopeApply |
| 143 | pro/qml/PreviewDialog.qml:1325 | onClicked | B | 应用至全部 | root.scopeApply( | 调用 root.scopeApply |
| 144 | pro/qml/PreviewDialog.qml:1332 | onClicked | B | 撤销 | root.run("undoMult") | 调用 root.run |
| 145 | pro/qml/PreviewDialog.qml:1359 | onClicked | CheckBox | 启用容量线（仅控制编辑权限） | { | 调用 root.run |
| 146 | pro/qml/PreviewDialog.qml:1388 | onCommitted | PreviewNumber |  | function(newValue) { | 调用 root.run |
| 147 | pro/qml/PreviewDialog.qml:1396 | onClicked | HelpButton |  | root.help( | 调用 root.help |
| 148 | pro/qml/PreviewDialog.qml:1411 | onClicked | B | 应用至当前 | root.scopeApply( | 调用 root.scopeApply |
| 149 | pro/qml/PreviewDialog.qml:1421 | onClicked | B | 应用至勾选 | root.scopeApply( | 调用 root.scopeApply |
| 150 | pro/qml/PreviewDialog.qml:1431 | onClicked | B | 应用至全部 | root.scopeApply( | 调用 root.scopeApply |
| 151 | pro/qml/PreviewDialog.qml:1438 | onClicked | B | 撤销 | root.run("undoBill") | 调用 root.run |
| 152 | pro/qml/PreviewDialog.qml:1450 | onClicked | B | 一键最大需量 | peakMenu.open() | 调用 peakMenu.open |
| 153 | pro/qml/PreviewDialog.qml:1460 | onTriggered | MenuItem | 应用至当前分组 | { | 调用 root.run |
| 154 | pro/qml/PreviewDialog.qml:1470 | onTriggered | MenuItem | 应用至勾选分组 | { | 调用 root.run |
| 155 | pro/qml/PreviewDialog.qml:1480 | onTriggered | MenuItem | 应用至全部分组 | { | 调用 root.run |
| 156 | pro/qml/PreviewDialog.qml:1490 | onClicked | HelpButton |  | root.help( | 调用 root.help |
| 157 | pro/qml/PreviewDialog.qml:1522 | onClicked | CheckBox | 每日曲线 | { | 调用 root.setOption |
| 158 | pro/qml/PreviewDialog.qml:1534 | onClicked | CheckBox | 平均曲线 | { | 调用 root.setOption |
| 159 | pro/qml/PreviewDialog.qml:1546 | onClicked | CheckBox | 显示最大需量 | { | 调用 root.setOption |
| 160 | pro/qml/PreviewDialog.qml:1565 | onClicked | CheckBox | 标记异常值（零/负） | { | 调用 root.setOption |
| 161 | pro/qml/PreviewDialog.qml:1610 | onActivated | ComboBox |  | function(index) { | 调用 root.selectHighlight → Qt.binding |
| 162 | pro/qml/PreviewDialog.qml:1625 | onClicked | HelpButton |  | root.help( | 调用 root.help |
| 163 | pro/qml/PreviewDialog.qml:1647 | onClicked | B | 安装中… / 点击安装 | { | 调用 root.ask |
| 164 | pro/qml/PreviewDialog.qml:1671 | onClicked | ColorChip |  | root.chooseColor( | 调用 root.chooseColor |
| 165 | pro/qml/PreviewDialog.qml:1690 | onClicked | ColorChip |  | root.chooseColor( | 调用 root.chooseColor |
| 166 | pro/qml/PreviewDialog.qml:1709 | onClicked | ColorChip |  | root.chooseColor( | 调用 root.chooseColor |
| 167 | pro/qml/PreviewDialog.qml:1736 | onCommitted | PreviewNumber |  | function(newValue) { | 调用 root.setOption |
| 168 | pro/qml/PreviewDialog.qml:1761 | onCommitted | PreviewNumber |  | function(newValue) { | 调用 root.setOption |
| 169 | pro/qml/PreviewDialog.qml:1779 | onClicked | CheckBox | 周末浅灰背景 | root.setOption( | 调用 root.setOption |
| 170 | pro/qml/PreviewDialog.qml:1802 | onActivated | ComboBox |  | function(index) { | 调用 root.setOption |
| 171 | pro/qml/PreviewDialog.qml:1817 | onClicked | CheckBox | 暗色图表背景 | { | 调用 root.setOption |
| 172 | pro/qml/PreviewDialog.qml:1841 | onActivated | ComboBox |  | function(index) { | 调用 root.run |
| 173 | pro/qml/PreviewDialog.qml:1849 | onClicked | HelpButton |  | root.help("province") | 调用 root.help |
| 174 | pro/qml/PreviewDialog.qml:1855 | onClicked | B | 管理策略 | root.run("manage") | 调用 root.run |
| 175 | pro/qml/PreviewDialog.qml:1863 | onClicked | B | 专业模式 | root.run("professional") | 调用 root.run |
| 176 | pro/qml/PreviewDialog.qml:1895 | onClicked | B | 浏览... | { | 调用 folderDialog.open |
| 177 | pro/qml/PreviewDialog.qml:1910 | onClicked | B | 新建文件夹 | { | 调用 root.input |
| 178 | pro/qml/PreviewDialog.qml:1924 | onClicked | B | 打开 | root.run("openOutput") | 调用 root.run |
| 179 | pro/qml/PreviewDialog.qml:1933 | onClicked | CheckBox | 按表号创建子文件夹 | { | 调用 root.run |
| 180 | pro/qml/PreviewDialog.qml:1960 | onTextEdited | TextField |  | { | 调用 root.run |
| 181 | pro/qml/PreviewDialog.qml:1973 | onClicked | B | 表号-年月 | root.run("title", { | 调用 root.run |
| 182 | pro/qml/PreviewDialog.qml:1983 | onClicked | B | 年月 | root.run("title", { | 调用 root.run |
| 183 | pro/qml/PreviewDialog.qml:2014 | onTextEdited | TextField |  | { | 调用 root.run |
| 184 | pro/qml/PreviewDialog.qml:2027 | onClicked | B | 表号-年月 | root.run("filename", { | 调用 root.run |
| 185 | pro/qml/PreviewDialog.qml:2037 | onClicked | B | 年月 | root.run("filename", { | 调用 root.run |
| 186 | pro/qml/PreviewDialog.qml:2095 | onClicked | B | 适应窗口 | root.fitImage() | 调用 root.fitImage |
| 187 | pro/qml/PreviewDialog.qml:2100 | onClicked | B | + | root.zoomBy(1.2) | 调用 root.zoomBy |
| 188 | pro/qml/PreviewDialog.qml:2105 | onClicked | B | − | root.zoomBy(0.8) | 调用 root.zoomBy |
| 189 | pro/qml/PreviewDialog.qml:2283 | onClicked | B | 取消 | root.finish(false) | 调用 root.finish |
| 190 | pro/qml/PreviewDialog.qml:2294 | onClicked | B | 确定 | root.finish(true) | 调用 root.finish |
| 191 | pro/qml/PreviewNumber.qml:74 | onValueChanged | Control |  | refresh() | 调用 refresh |
| 192 | pro/qml/PreviewNumber.qml:128 | onEditingFinished | TextField |  | control.commit() | 调用 control.commit |
| 193 | pro/qml/PreviewNumber.qml:166 | onClicked | ToolButton | ▴ | control.adjust(1) | 调用 control.adjust |
| 194 | pro/qml/PreviewNumber.qml:180 | onClicked | ToolButton | ▾ | control.adjust(-1) | 调用 control.adjust |
| 195 | pro/qml/ProfessionalModeDialog.qml:29 | onActivated | Shortcut |  | root.bridge.cancel() | 调用 root.bridge.cancel |
| 196 | pro/qml/ProfessionalModeDialog.qml:86 | onClicked | RadioButton |  | { | 表达式（无函数调用） |
| 197 | pro/qml/ProfessionalModeDialog.qml:114 | onTapped | TapHandler |  | root.selected = option.modelData.code | 表达式（无函数调用） |
| 198 | pro/qml/ProfessionalModeDialog.qml:177 | onClicked | LgBtn | 取消 | root.bridge.cancel() | 调用 root.bridge.cancel |
| 199 | pro/qml/ProfessionalModeDialog.qml:182 | onClicked | LgBtn | 进入分析 | root.bridge.enter(root.selected) | 调用 root.bridge.enter |
| 200 | pro/qml/ProfessionalNumber.qml:60 | onValueChanged | TextField |  | refresh() | 调用 refresh |
| 201 | pro/qml/ProfessionalNumber.qml:63 | onEditingFinished | TextField |  | { | 调用 Number → text.trim → isFinite |
| 202 | pro/qml/ProfessionalWindow.qml:151 | onCommitted | ProfessionalNumber |  | function(v) { | 调用 root.bridge.setParam |
| 203 | pro/qml/ProfessionalWindow.qml:168 | onClicked | CheckBox | 启用需量限制 | { | 调用 root.bridge.setParam |
| 204 | pro/qml/ProfessionalWindow.qml:183 | onClicked | CheckBox | 忽略负荷负值 | { | 调用 root.bridge.setParam |
| 205 | pro/qml/ProfessionalWindow.qml:213 | onClicked | LgBtn | 负荷模拟 | { | 调用 root.bridge.openSimulation → simulationDialog.open |
| 206 | pro/qml/ProfessionalWindow.qml:223 | onClicked | LgBtn | 光伏返送详情 | { | 调用 root.bridge.openPV → pvDialog.open |
| 207 | pro/qml/ProfessionalWindow.qml:292 | onActivated | ComboBox |  | { | 调用 root.bridge.selectMonth |
| 208 | pro/qml/ProfessionalWindow.qml:329 | onActivated | ComboBox |  | root.redraw() | 调用 root.redraw |
| 209 | pro/qml/ProfessionalWindow.qml:343 | onValueModified | SpinBox |  | root.redraw() | 调用 root.redraw |
| 210 | pro/qml/ProfessionalWindow.qml:348 | onClicked | LgBtn | 重画 | root.redraw() | 调用 root.redraw |
| 211 | pro/qml/ProfessionalWindow.qml:467 | onActivated | ComboBox |  | function(index) { | 调用 root.bridge.setParam |
| 212 | pro/qml/ProfessionalWindow.qml:493 | onActivated | ComboBox |  | function(index) { | 调用 root.bridge.setParam |
| 213 | pro/qml/ProfessionalWindow.qml:524 | onActivated | ComboBox |  | { | 调用 root.bridge.setParam |
| 214 | pro/qml/ProfessionalWindow.qml:542 | onActivated | ComboBox |  | { | 调用 root.bridge.setParam |
| 215 | pro/qml/ProfessionalWindow.qml:564 | onValueModified | SpinBox |  | { | 调用 root.bridge.setParam |
| 216 | pro/qml/ProfessionalWindow.qml:589 | onClicked | LgBtn | 计算配置容量 | root.bridge.calculateCapacity() | 调用 root.bridge.calculateCapacity |
| 217 | pro/qml/ProfessionalWindow.qml:605 | onCommitted | ProfessionalNumber |  | function(v) { | 调用 root.bridge.setParam |
| 218 | pro/qml/ProfessionalWindow.qml:625 | onCommitted | ProfessionalNumber |  | function(v) { | 调用 root.bridge.setParam |
| 219 | pro/qml/ProfessionalWindow.qml:644 | onCommitted | ProfessionalNumber |  | function(v) { | 调用 root.bridge.setParam |
| 220 | pro/qml/ProfessionalWindow.qml:674 | onClicked | LgBtn | 计算满足天数 | root.bridge.calculateDays() | 调用 root.bridge.calculateDays |
| 221 | pro/qml/ProfessionalWindow.qml:703 | onCommitted | ProfessionalNumber |  | function(v) { | 调用 root.bridge.setParam |
| 222 | pro/qml/ProfessionalWindow.qml:720 | onCommitted | ProfessionalNumber |  | function(v) { | 调用 root.bridge.setParam |
| 223 | pro/qml/ProfessionalWindow.qml:757 | onClicked | LgBtn | 关闭 | root.bridge.requestClose() | 调用 root.bridge.requestClose |
| 224 | pro/qml/SimulationConfigDialog.qml:57 | onActivated | ComboBox |  | { | 调用 root.bridge.simulationYear |
| 225 | pro/qml/SimulationConfigDialog.qml:66 | onClicked | LgBtn | 自动推荐 | root.bridge.recommendSimulation() | 调用 root.bridge.recommendSimulation |
| 226 | pro/qml/SimulationConfigDialog.qml:74 | onClicked | CheckBox | 全部缺失月份使用平均曲线 | { | 调用 root.bridge.simulationAverage |
| 227 | pro/qml/SimulationConfigDialog.qml:167 | onActivated | ComboBox |  | function(index) { | 调用 root.bridge.simulationEdit |
| 228 | pro/qml/SimulationConfigDialog.qml:185 | onActivated | ComboBox |  | function(index) { | 调用 root.bridge.simulationEdit |
| 229 | pro/qml/SimulationConfigDialog.qml:223 | onClicked | LgBtn | 恢复原始数据 | restoreConfirm.open() | 调用 restoreConfirm.open |
| 230 | pro/qml/SimulationConfigDialog.qml:230 | onClicked | LgBtn | 取消 | root.reject() | 调用 root.reject |
| 231 | pro/qml/SimulationConfigDialog.qml:236 | onClicked | LgBtn | 确定 | { | 调用 root.bridge.applySimulation → root.accept |
| 232 | pro/qml/SimulationConfigDialog.qml:280 | onClicked | LgBtn | 取消 | restoreConfirm.close() | 调用 restoreConfirm.close |
| 233 | pro/qml/SimulationConfigDialog.qml:286 | onClicked | LgBtn | 确定 | { | 调用 root.bridge.restoreOriginal → restoreConfirm.close |
| 234 | pro/qml/strategy/StrategyManager.qml:267 | onClicked | ToolButton | ▾ / ▸ | { | 表达式（无函数调用） |
| 235 | pro/qml/strategy/StrategyManager.qml:290 | onClicked | MouseArea |  | { | 调用 mgr.selectNode |
| 236 | pro/qml/strategy/StrategyManager.qml:296 | onDoubleClicked | MouseArea |  | { | 调用 mgr.selectNode → mgr.editProvince |
| 237 | pro/qml/strategy/StrategyManager.qml:354 | onClicked | MouseArea |  | { | 调用 mgr.selectNode |
| 238 | pro/qml/strategy/StrategyManager.qml:361 | onDoubleClicked | MouseArea |  | { | 调用 mgr.selectNode → mgr.editProvince |
| 239 | pro/qml/strategy/StrategyManager.qml:385 | onClicked | Act | 新建省份 | mgr.newProvince() | 调用 mgr.newProvince |
| 240 | pro/qml/strategy/StrategyManager.qml:390 | onClicked | Act | 重命名 | mgr.renameProvince() | 调用 mgr.renameProvince |
| 241 | pro/qml/strategy/StrategyManager.qml:395 | onClicked | Act | 编辑省份 | mgr.editProvince() | 调用 mgr.editProvince |
| 242 | pro/qml/strategy/StrategyManager.qml:401 | onClicked | Act | 删除省份 | mgr.deleteProvince() | 调用 mgr.deleteProvince |
| 243 | pro/qml/strategy/StrategyManager.qml:415 | onClicked | Act | 确定 | mgr.acceptManager() | 调用 mgr.acceptManager |
| 244 | pro/qml/strategy/StrategyManager.qml:420 | onClicked | Act | 取消 | mgr.close() | 调用 mgr.close |
| 245 | pro/qml/strategy/StrategyManager.qml:632 | onClicked | MouseArea |  | { | 表达式（无函数调用） |
| 246 | pro/qml/strategy/StrategyManager.qml:636 | onDoubleClicked | MouseArea |  | { | 调用 provWin.editGroup |
| 247 | pro/qml/strategy/StrategyManager.qml:706 | onClicked | Act | 添加策略组 | provWin.openGroup("") | 调用 provWin.openGroup |
| 248 | pro/qml/strategy/StrategyManager.qml:711 | onClicked | Act | 编辑选中组 | provWin.editGroup() | 调用 provWin.editGroup |
| 249 | pro/qml/strategy/StrategyManager.qml:717 | onClicked | Act | 删除选中组 | provWin.deleteGroup() | 调用 provWin.deleteGroup |
| 250 | pro/qml/strategy/StrategyManager.qml:731 | onClicked | Act | 关闭 | provWin.close() | 调用 provWin.close |
| 251 | pro/qml/strategy/StrategyManager.qml:974 | onActivated | Shortcut |  | grpWin.step("undo", {}, true) | 调用 grpWin.step |
| 252 | pro/qml/strategy/StrategyManager.qml:982 | onActivated | Shortcut |  | grpWin.step("redo", {}, true) | 调用 grpWin.step |
| 253 | pro/qml/strategy/StrategyManager.qml:1030 | onClicked | Act | 全选 | grpWin.setMonths(1) | 调用 grpWin.setMonths |
| 254 | pro/qml/strategy/StrategyManager.qml:1037 | onClicked | Act | 全不选 | grpWin.setMonths(0) | 调用 grpWin.setMonths |
| 255 | pro/qml/strategy/StrategyManager.qml:1044 | onClicked | Act | 反选 | grpWin.setMonths(-1) | 调用 grpWin.setMonths |
| 256 | pro/qml/strategy/StrategyManager.qml:1071 | onClicked | Act | Q | grpWin.quarter(q) | 调用 grpWin.quarter |
| 257 | pro/qml/strategy/StrategyManager.qml:1101 | onToggled | CheckBox | 月 | { | 调用 grpWin.setMonth |
| 258 | pro/qml/strategy/StrategyManager.qml:1329 | onPressed | MouseArea |  | function(mouse) { | 调用 periodTable.forceActiveFocus → periodTable.rowAt → grpWin.clearSelection |
| 259 | pro/qml/strategy/StrategyManager.qml:1365 | onPositionChanged | MouseArea |  | function(mouse) { | 调用 Math.abs → grpWin.selection.indexOf → periodTable.gapAt |
| 260 | pro/qml/strategy/StrategyManager.qml:1384 | onReleased | MouseArea |  | function(mouse) { | 调用 grpWin.step → grpWin.selection.slice → grpWin.selectRow |
| 261 | pro/qml/strategy/StrategyManager.qml:1402 | onCanceled | MouseArea |  | { | 表达式（无函数调用） |
| 262 | pro/qml/strategy/StrategyManager.qml:1409 | onDoubleClicked | MouseArea |  | function(mouse) { | 调用 periodTable.rowAt → grpWin.selectRow → grpWin.editSelected |
| 263 | pro/qml/strategy/StrategyManager.qml:1418 | onWheel | MouseArea |  | function(wheel) { | 调用 Math.max → Math.min |
| 264 | pro/qml/strategy/StrategyManager.qml:1449 | onTriggered | Timer |  | { | 调用 Math.max → Math.min → periodTable.gapAt |
| 265 | pro/qml/strategy/StrategyManager.qml:1541 | onClicked | Act | 添加 | grpWin.openPeriod(-1) | 调用 grpWin.openPeriod |
| 266 | pro/qml/strategy/StrategyManager.qml:1547 | onClicked | Act | 编辑 | grpWin.editSelected() | 调用 grpWin.editSelected |
| 267 | pro/qml/strategy/StrategyManager.qml:1553 | onClicked | Act | 删除 | grpWin.deleteSelected() | 调用 grpWin.deleteSelected |
| 268 | pro/qml/strategy/StrategyManager.qml:1559 | onClicked | Act | 清空 | grpWin.clearPeriods() | 调用 grpWin.clearPeriods |
| 269 | pro/qml/strategy/StrategyManager.qml:1578 | onClicked | Act | 改类型 | grpWin.changeType() | 调用 grpWin.changeType |
| 270 | pro/qml/strategy/StrategyManager.qml:1585 | onClicked | Act | 经典模板 | grpWin.step( | 调用 grpWin.step |
| 271 | pro/qml/strategy/StrategyManager.qml:1594 | onClicked | Act | 夏季模板 | grpWin.step( | 调用 grpWin.step |
| 272 | pro/qml/strategy/StrategyManager.qml:1614 | onClicked | Act | ↩ 撤销 | grpWin.step( | 调用 grpWin.step |
| 273 | pro/qml/strategy/StrategyManager.qml:1626 | onClicked | Act | ↪ 重做 | grpWin.step( | 调用 grpWin.step |
| 274 | pro/qml/strategy/StrategyManager.qml:1647 | onClicked | Act | 保存 | grpWin.saveEditor() | 调用 grpWin.saveEditor |
| 275 | pro/qml/strategy/StrategyManager.qml:1653 | onClicked | Act | 取消 | grpWin.close() | 调用 grpWin.close |
| 276 | pro/qml/strategy/StrategyManager.qml:1701 | onClicked | Act | 确定 | batchDialog.accept() | 调用 batchDialog.accept |
| 277 | pro/qml/strategy/StrategyManager.qml:1706 | onClicked | Act | 取消 | batchDialog.reject() | 调用 batchDialog.reject |
| 278 | pro/qml/strategy/StrategyManager.qml:1710 | onAccepted | Dialog | 将选中的时段改为: | { | 调用 grpWin.step |
| 279 | pro/qml/strategy/StrategyManager.qml:1717 | onRejected | Dialog | 将选中的时段改为: | grpWin.cancelStep() | 调用 grpWin.cancelStep |
| 280 | pro/qml/strategy/StrategyManager.qml:1814 | onAccepted | TextField |  | { | 调用 endInput.forceActiveFocus → endInput.selectAll |
| 281 | pro/qml/strategy/StrategyManager.qml:1835 | onAccepted | TextField |  | timeWin.submit() | 调用 timeWin.submit |
| 282 | pro/qml/strategy/StrategyManager.qml:1873 | onClicked | Act | 确定 | timeWin.submit() | 调用 timeWin.submit |
| 283 | pro/qml/strategy/StrategyManager.qml:1879 | onClicked | Act | 取消 | timeWin.close() | 调用 timeWin.close |
| 284 | pro/qml/strategy/StrategyWindow.qml:127 | onActivated | Shortcut |  | shell.close() | 调用 shell.close |
| 285 | pro/qml/strategy/StrategyWindow.qml:170 | onAccepted | TextField |  | messageBox.accept() | 调用 messageBox.accept |
| 286 | pro/qml/strategy/StrategyWindow.qml:183 | onClicked | Button | confirm / 是 / 确定 | messageBox.accept() | 调用 messageBox.accept |
| 287 | pro/qml/strategy/StrategyWindow.qml:189 | onClicked | Button | confirm / 否 / 取消 | messageBox.reject() | 调用 messageBox.reject |
| 288 | pro/qml/strategy/StrategyWindow.qml:193 | onOpened | Dialog | confirm / 是 / 确定 | { | 调用 promptInput.forceActiveFocus → promptInput.selectAll |
| 289 | pro/qml/strategy/StrategyWindow.qml:200 | onAccepted | Dialog | confirm / 是 / 确定 | { | 调用 Qt.callLater → fn |
| 290 | pro/qml/strategy/StrategyWindow.qml:218 | onRejected | Dialog | confirm / 是 / 确定 | { | 调用 Qt.callLater |

## pro_max（407 个交互 handler）

| # | 文件:行 | 信号 | 控件 | 文案 | handler | 结论 |
|---|---|---|---|---|---|---|
| 1 | pro_max/qml/ExportConfirmDialog.qml:105 | onClicked | MouseArea |  | function(event) { | 调用 root.api.mark |
| 2 | pro_max/qml/ExportConfirmDialog.qml:159 | onTextEdited |  |  | { | 表达式（无函数调用） |
| 3 | pro_max/qml/ExportConfirmDialog.qml:173 | onEditingFinished |  |  | commit() | 调用 commit |
| 4 | pro_max/qml/ExportConfirmDialog.qml:295 | onMovementStarted | ListView |  | forceActiveFocus() | 调用 forceActiveFocus |
| 5 | pro_max/qml/ExportConfirmDialog.qml:341 | onClicked | CheckBox |  | root.api.setChecked( | 调用 root.api.setChecked |
| 6 | pro_max/qml/ExportConfirmDialog.qml:398 | onClicked | CheckBox |  | root.api.setHighlight( | 调用 root.api.setHighlight |
| 7 | pro_max/qml/ExportConfirmDialog.qml:430 | onClicked | Button | 🔢 倍率… | root.beginBatch("mult") | 调用 root.beginBatch |
| 8 | pro_max/qml/ExportConfirmDialog.qml:435 | onClicked | Button | 📏 容量… | root.beginBatch("bill") | 调用 root.beginBatch |
| 9 | pro_max/qml/ExportConfirmDialog.qml:440 | onClicked | Button | 🔄 重置自定义 | { | 调用 root.requireMarked → resetDialog.open |
| 10 | pro_max/qml/ExportConfirmDialog.qml:450 | onClicked | Button | 🔍 仅显示自定义项 | root.api.setCustomOnly(checked) | 调用 root.api.setCustomOnly |
| 11 | pro_max/qml/ExportConfirmDialog.qml:467 | onClicked | Button | ☑ 全选 | root.api.selectAll() | 调用 root.api.selectAll |
| 12 | pro_max/qml/ExportConfirmDialog.qml:472 | onClicked | Button | ☐ 全不选 | root.api.selectNone() | 调用 root.api.selectNone |
| 13 | pro_max/qml/ExportConfirmDialog.qml:477 | onClicked | Button | 🔄 反选 | root.api.invert() | 调用 root.api.invert |
| 14 | pro_max/qml/ExportConfirmDialog.qml:497 | onTextEdited | TextField |  | root.api.setOutputDir(text) | 调用 root.api.setOutputDir |
| 15 | pro_max/qml/ExportConfirmDialog.qml:502 | onClicked | Button | 📁 浏览 | { | 调用 root.api.folderUrl → folderPicker.open |
| 16 | pro_max/qml/ExportConfirmDialog.qml:510 | onClicked | Button | 新建文件夹 | { | 调用 folderDialog.open |
| 17 | pro_max/qml/ExportConfirmDialog.qml:518 | onClicked | Button | 打开文件夹 | root.api.openFolder() | 调用 root.api.openFolder |
| 18 | pro_max/qml/ExportConfirmDialog.qml:531 | onClicked | Button | ✅ 确定生成 | { | 调用 forceActiveFocus → root.api.confirm |
| 19 | pro_max/qml/ExportConfirmDialog.qml:539 | onClicked | Button | 🔙 返回预览窗口 | root.api.returnPreview() | 调用 root.api.returnPreview |
| 20 | pro_max/qml/ExportConfirmDialog.qml:544 | onClicked | Button | 取消 | root.api.cancel() | 调用 root.api.cancel |
| 21 | pro_max/qml/ExportConfirmDialog.qml:554 | onAccepted | NativeDialogs.FolderDialog |  | { | 调用 root.api.chooseFolder |
| 22 | pro_max/qml/ExportConfirmDialog.qml:572 | onOpened | Dialog |  | { | 调用 batchInput.forceActiveFocus → batchInput.selectAll |
| 23 | pro_max/qml/ExportConfirmDialog.qml:603 | onAccepted | TextField |  | batchDialog.submit() | 调用 batchDialog.submit |
| 24 | pro_max/qml/ExportConfirmDialog.qml:613 | onClicked | Button | 确定 | batchDialog.submit() | 调用 batchDialog.submit |
| 25 | pro_max/qml/ExportConfirmDialog.qml:618 | onClicked | Button | 取消 | batchDialog.close() | 调用 batchDialog.close |
| 26 | pro_max/qml/ExportConfirmDialog.qml:641 | onAccepted | Dialog | 清除选中行的所有自定义倍率和容量？ | root.api.resetCustom() | 调用 root.api.resetCustom |
| 27 | pro_max/qml/ExportConfirmDialog.qml:661 | onOpened | Dialog |  | { | 调用 folderName.forceActiveFocus → folderName.selectAll |
| 28 | pro_max/qml/ExportConfirmDialog.qml:676 | onAccepted | TextField |  | folderDialog.submit() | 调用 folderDialog.submit |
| 29 | pro_max/qml/ExportConfirmDialog.qml:686 | onClicked | Button | 确定 | folderDialog.submit() | 调用 folderDialog.submit |
| 30 | pro_max/qml/ExportConfirmDialog.qml:691 | onClicked | Button | 取消 | folderDialog.close() | 调用 folderDialog.close |
| 31 | pro_max/qml/FilePanel.qml:132 | onClicked | Button | 添加 | root.addRequested() | 调用 root.addRequested |
| 32 | pro_max/qml/FilePanel.qml:138 | onClicked | Button | 删除 | root.deleteSelection() | 调用 root.deleteSelection |
| 33 | pro_max/qml/FilePanel.qml:144 | onClicked | Button | 清空 | app.clearFiles() | 调用 app.clearFiles |
| 34 | pro_max/qml/FilePanel.qml:167 | onClicked | Button | 浏览 | root.browseRequested() | 调用 root.browseRequested |
| 35 | pro_max/qml/FilePanel.qml:175 | onClicked | ToolButton | ▾ | recentMenu.popup() | 调用 recentMenu.popup |
| 36 | pro_max/qml/FilePanel.qml:186 | onTriggered | MenuItem |  | app.setOutputDir(modelData) | 调用 app.setOutputDir |
| 37 | pro_max/qml/FilePanel.qml:239 | onClicked | Button | 选择文件 | root.addRequested() | 调用 root.addRequested |
| 38 | pro_max/qml/FilePanel.qml:304 | onClicked | MouseArea |  | function(mouse) { | 调用 root.selectRow |
| 39 | pro_max/qml/FilePanel.qml:369 | onPressed | MouseArea |  | { | 表达式（无函数调用） |
| 40 | pro_max/qml/FilePanel.qml:374 | onPositionChanged | MouseArea |  | function(mouse) { | 调用 mapToItem → filesView.indexAt → Math.max |
| 41 | pro_max/qml/FilePanel.qml:390 | onReleased | MouseArea |  | { | 调用 app.moveFile |
| 42 | pro_max/qml/FilePanel.qml:401 | onCanceled | MouseArea |  | { | 表达式（无函数调用） |
| 43 | pro_max/qml/FilePanel.qml:436 | onClicked | Button | ↩ 撤销上一步 | app.undoLastFile() | 调用 app.undoLastFile |
| 44 | pro_max/qml/FilePanel.qml:448 | onToggled | CheckBox | 快速模式 | app.setQuickMode(checked) | 调用 app.setQuickMode |
| 45 | pro_max/qml/FilePanel.qml:460 | onClicked | Button | 安装依赖 | app.installDependencies() | 调用 app.installDependencies |
| 46 | pro_max/qml/FilePanel.qml:476 | onClicked | Button | ▶ 开始处理  Ctrl+Enter | root.startRequested() | 调用 root.startRequested |
| 47 | pro_max/qml/FilePanel.qml:513 | onClicked | Button | 取消  Esc | app.cancel() | 调用 app.cancel |
| 48 | pro_max/qml/Main.qml:195 | onTriggered | Action | 添加文件 | fileDialog.open() | 调用 fileDialog.open |
| 49 | pro_max/qml/Main.qml:203 | onTriggered | Action | 删除选中 | filePanel.deleteSelection() | 调用 filePanel.deleteSelection |
| 50 | pro_max/qml/Main.qml:210 | onTriggered | Action | 清空列表 | app.clearFiles() | 调用 app.clearFiles |
| 51 | pro_max/qml/Main.qml:218 | onTriggered | Action | 保存项目 | win.openDocument("saveProject") | 调用 win.openDocument |
| 52 | pro_max/qml/Main.qml:225 | onTriggered | Action | 加载项目 | win.openDocument("loadProject") | 调用 win.openDocument |
| 53 | pro_max/qml/Main.qml:233 | onTriggered | Action | 输出目录 | app.openOutput() | 调用 app.openOutput |
| 54 | pro_max/qml/Main.qml:243 | onTriggered | Action | 深色界面 | app.toggleTheme() | 调用 app.toggleTheme |
| 55 | pro_max/qml/Main.qml:251 | onTriggered | Action | 开始处理 | app.start() | 调用 app.start |
| 56 | pro_max/qml/Main.qml:259 | onTriggered | Action | 用户手册 | dialogs.openManual() | 调用 dialogs.openManual |
| 57 | pro_max/qml/Main.qml:266 | onTriggered | Action | 设置 | dialogs.openSettings() | 调用 dialogs.openSettings |
| 58 | pro_max/qml/Main.qml:273 | onTriggered | Action | 负荷模拟 | app.invokeTool("simulation", {}) | 调用 app.invokeTool |
| 59 | pro_max/qml/Main.qml:280 | onTriggered | Action | 健康评分 | app.scanHealth() | 调用 app.scanHealth |
| 60 | pro_max/qml/Main.qml:288 | onTriggered | Action | 退出 | win.close() | 调用 win.close |
| 61 | pro_max/qml/Main.qml:294 | onActivated | Shortcut |  | fileDialog.open() | 调用 fileDialog.open |
| 62 | pro_max/qml/Main.qml:300 | onActivated | Shortcut |  | startAction.trigger() | 调用 startAction.trigger |
| 63 | pro_max/qml/Main.qml:306 | onActivated | Shortcut |  | startAction.trigger() | 调用 startAction.trigger |
| 64 | pro_max/qml/Main.qml:313 | onActivated | Shortcut |  | app.cancel() | 调用 app.cancel |
| 65 | pro_max/qml/Main.qml:328 | onAccepted | Native.FileDialog |  | { | 调用 files.push → toString → app.addFiles |
| 66 | pro_max/qml/Main.qml:342 | onAccepted | Native.FileDialog |  | { | 调用 app.localPath → app.saveProject → app.loadProject |
| 67 | pro_max/qml/Main.qml:368 | onAccepted | Native.FolderDialog |  | app.setOutputDir(app.localPath(selectedFolder)) | 调用 app.setOutputDir → app.localPath |
| 68 | pro_max/qml/Main.qml:407 | onTriggered | MenuItem |  | app.addFiles([modelData]) | 调用 app.addFiles |
| 69 | pro_max/qml/Main.qml:428 | onTriggered | MenuItem | 导入配置… | win.openDocument("importConfig") | 调用 win.openDocument |
| 70 | pro_max/qml/Main.qml:434 | onTriggered | MenuItem | 导出配置… | win.openDocument("exportConfig") | 调用 win.openDocument |
| 71 | pro_max/qml/Main.qml:450 | onTriggered | MenuItem | 显示处理日志 | monitor.logExpanded = !monitor.logExpanded | 表达式（无函数调用） |
| 72 | pro_max/qml/Main.qml:466 | onTriggered | MenuItem | 批量处理项目… | dialogs.openBatch() | 调用 dialogs.openBatch |
| 73 | pro_max/qml/Main.qml:474 | onTriggered | MenuItem | 储能诊断… | app.invokeTool("diagnosis", {}) | 调用 app.invokeTool |
| 74 | pro_max/qml/Main.qml:480 | onTriggered | MenuItem | 经济测算… | app.invokeTool("economics", {}) | 调用 app.invokeTool |
| 75 | pro_max/qml/Main.qml:486 | onTriggered | MenuItem | 参数优化… | app.invokeTool("optimization", {}) | 调用 app.invokeTool |
| 76 | pro_max/qml/Main.qml:494 | onTriggered | MenuItem | 检查可选依赖 | app.installDependencies() | 调用 app.installDependencies |
| 77 | pro_max/qml/Main.qml:503 | onTriggered | MenuItem | 快捷键一览 | dialogs.openShortcuts() | 调用 dialogs.openShortcuts |
| 78 | pro_max/qml/Main.qml:510 | onTriggered | MenuItem | 重新启动导览 | dialogs.openTour() | 调用 dialogs.openTour |
| 79 | pro_max/qml/Main.qml:517 | onTriggered | MenuItem | 查看日志 | app.openLogDirectory() | 调用 app.openLogDirectory |
| 80 | pro_max/qml/Main.qml:524 | onTriggered | MenuItem | 关于 LoomGrid Pro Max | dialogs.openAbout() | 调用 dialogs.openAbout |
| 81 | pro_max/qml/Main.qml:593 | onClicked | ToolButton | deep / 浅色 / 深色 | app.toggleTheme() | 调用 app.toggleTheme |
| 82 | pro_max/qml/Main.qml:612 | onActivated | ComboBox |  | function(index) { | 调用 app.setEngineMode |
| 83 | pro_max/qml/Main.qml:816 | onEntered | DropArea |  | function(drag) { | 表达式（无函数调用） |
| 84 | pro_max/qml/Main.qml:820 | onDropped | DropArea |  | function(drop) { | 调用 paths.push → toString → app.addFiles |
| 85 | pro_max/qml/Main.qml:949 | onClosed | Popup |  | Qt.callLater(win.showNextToast) | 调用 Qt.callLater |
| 86 | pro_max/qml/Main.qml:955 | onTriggered | Timer |  | toastPopup.close() | 调用 toastPopup.close |
| 87 | pro_max/qml/MappingDialog.qml:142 | onActivated | ComboBox |  | function(index) { | 调用 root.api.setField |
| 88 | pro_max/qml/MappingDialog.qml:238 | onClicked | RadioButton | 长表（单列负荷） | root.api.setFormat("long") | 调用 root.api.setFormat |
| 89 | pro_max/qml/MappingDialog.qml:247 | onClicked | RadioButton | 宽表（多列时间点负荷） | { | 调用 root.api.setFormat |
| 90 | pro_max/qml/MappingDialog.qml:258 | onClicked | RadioButton | 正向有功示数表（自动差分计算功率） | root.api.setFormat("accumulated") | 调用 root.api.setFormat |
| 91 | pro_max/qml/MappingDialog.qml:271 | onClicked | CheckBox | 🔄 转置（日期列为列头、时间列为行头） | root.api.setTranspose(checked) | 调用 root.api.setTranspose |
| 92 | pro_max/qml/MappingDialog.qml:320 | onValueModified | SpinBox |  | { | 调用 root.api.setOption |
| 93 | pro_max/qml/MappingDialog.qml:341 | onActivated | ComboBox |  | function(index) { | 调用 root.api.setOption |
| 94 | pro_max/qml/MappingDialog.qml:364 | onActivated | ComboBox |  | function(index) { | 调用 root.api.setOption |
| 95 | pro_max/qml/MappingDialog.qml:373 | onClicked | Button | 🔄 刷新列名 | root.api.refresh() | 调用 root.api.refresh |
| 96 | pro_max/qml/MappingDialog.qml:515 | onClicked | CheckDelegate |  | root.api.toggleLoad( | 调用 root.api.toggleLoad |
| 97 | pro_max/qml/MappingDialog.qml:583 | onClicked | CheckBox | 💾 保存此配置以便下次自动推荐 | root.api.setOption("save", checked) | 调用 root.api.setOption |
| 98 | pro_max/qml/MappingDialog.qml:591 | onClicked | CheckBox | 应用到所有工作表 | root.api.setOption("allSheets", checked) | 调用 root.api.setOption |
| 99 | pro_max/qml/MappingDialog.qml:602 | onClicked | CheckBox | 应用到本次所有文件 | root.api.setOption("allFiles", checked) | 调用 root.api.setOption |
| 100 | pro_max/qml/MappingDialog.qml:616 | onClicked | Button | 🤖 智能识别 | root.api.autoRecognize() | 调用 root.api.autoRecognize |
| 101 | pro_max/qml/MappingDialog.qml:622 | onClicked | Button | 上次配置 | root.api.lastMapping() | 调用 root.api.lastMapping |
| 102 | pro_max/qml/MappingDialog.qml:628 | onClicked | Button | ↩ 撤销识别 | root.api.undoAuto() | 调用 root.api.undoAuto |
| 103 | pro_max/qml/MappingDialog.qml:636 | onClicked | Button | 划定负荷范围 / 可视化选列 | root.openSample(true) | 调用 root.openSample |
| 104 | pro_max/qml/MappingDialog.qml:642 | onClicked | Button | 数据预览 | root.openSample(false) | 调用 root.openSample |
| 105 | pro_max/qml/MappingDialog.qml:649 | onClicked | Button | 跳过此文件 | root.api.skip() | 调用 root.api.skip |
| 106 | pro_max/qml/MappingDialog.qml:655 | onClicked | Button | 取消全部 | root.api.cancel() | 调用 root.api.cancel |
| 107 | pro_max/qml/MappingDialog.qml:662 | onClicked | Button | ✔ 确认 | root.api.confirm() | 调用 root.api.confirm |
| 108 | pro_max/qml/MappingDialog.qml:705 | onClicked | Button | 重试 | { | 调用 readError.close → root.api.retry |
| 109 | pro_max/qml/MappingDialog.qml:714 | onClicked | Button | 跳过此文件 | { | 调用 readError.close → root.api.skip |
| 110 | pro_max/qml/MappingDialog.qml:724 | onClicked | Button | 取消全部 | { | 调用 readError.close → root.api.cancel |
| 111 | pro_max/qml/MappingSampleDialog.qml:161 | onClicked | Button | 日期列 | root.mode = "date" | 表达式（无函数调用） |
| 112 | pro_max/qml/MappingSampleDialog.qml:172 | onClicked | Button | 时间列 | root.mode = "time" | 表达式（无函数调用） |
| 113 | pro_max/qml/MappingSampleDialog.qml:179 | onClicked | Button | 资产列 | root.mode = "asset" | 表达式（无函数调用） |
| 114 | pro_max/qml/MappingSampleDialog.qml:186 | onClicked | Button | 负荷列 | root.mode = "load" | 表达式（无函数调用） |
| 115 | pro_max/qml/MappingSampleDialog.qml:196 | onClicked | Button | 划定负荷范围 | { | 表达式（无函数调用） |
| 116 | pro_max/qml/MappingSampleDialog.qml:206 | onClicked | Button | 清除负荷 | { | 表达式（无函数调用） |
| 117 | pro_max/qml/MappingSampleDialog.qml:232 | onClicked | Button | 清空时间 | root.timeColumn = "" | 表达式（无函数调用） |
| 118 | pro_max/qml/MappingSampleDialog.qml:237 | onClicked | Button | 清空资产 | root.assetColumn = "" | 表达式（无函数调用） |
| 119 | pro_max/qml/MappingSampleDialog.qml:343 | onClicked | MouseArea |  | root.pick(heading.index) | 调用 root.pick |
| 120 | pro_max/qml/MappingSampleDialog.qml:423 | onClicked | Button | 应用选列结果 | root.applyMapping() | 调用 root.applyMapping |
| 121 | pro_max/qml/MappingSampleDialog.qml:428 | onClicked | Button | 取消 / 关闭 | root.close() | 调用 root.close |
| 122 | pro_max/qml/MonitorPanel.qml:257 | onClicked | ToolButton | ▾ / ▸ | root.logExpanded = !root.logExpanded | 表达式（无函数调用） |
| 123 | pro_max/qml/MonitorPanel.qml:279 | onActivated | ComboBox |  | { | 调用 root.rebuildLogs |
| 124 | pro_max/qml/MonitorPanel.qml:291 | onToggled | Button | 继续 / 暂停 | app.pauseLogs(checked) | 调用 app.pauseLogs |
| 125 | pro_max/qml/MonitorPanel.qml:362 | onClicked | Button | 展开处理日志 | root.logExpanded = true | 表达式（无函数调用） |
| 126 | pro_max/qml/PreviewChart.qml:78 | onClicked | Button | ◀ | root.b.move(-1) | 调用 root.b.move |
| 127 | pro_max/qml/PreviewChart.qml:105 | onClicked | Button | ▶ | root.b.move(1) | 调用 root.b.move |
| 128 | pro_max/qml/PreviewChart.qml:125 | onValueModified | SpinBox |  | root.b.navigate(value - 1) | 调用 root.b.navigate |
| 129 | pro_max/qml/PreviewChart.qml:133 | onClicked | Button | 重配映射 | root.dialogs.confirm( | 调用 root.dialogs.confirm |
| 130 | pro_max/qml/PreviewChart.qml:149 | onClicked | Button | 展开面板 / 专注模式 | root.ui.compact = | 表达式（无函数调用） |
| 131 | pro_max/qml/PreviewChart.qml:160 | onClicked | Button | 单张视图 / 网格视图 | root.ui.switchGrid( | 调用 root.ui.switchGrid |
| 132 | pro_max/qml/PreviewChart.qml:177 | onClicked | Button | 适应窗口 | root.fit() | 调用 root.fit |
| 133 | pro_max/qml/PreviewChart.qml:186 | onClicked | Button | ＋ | root.zoom(1.2) | 调用 root.zoom |
| 134 | pro_max/qml/PreviewChart.qml:195 | onClicked | Button | － | root.zoom(0.8) | 调用 root.zoom |
| 135 | pro_max/qml/PreviewChart.qml:226 | onClicked | Button | 分析当前 | root.b.invoke("analyze") | 调用 root.b.invoke |
| 136 | pro_max/qml/PreviewChart.qml:234 | onClicked | Button | 脱敏生成 | root.b.invoke("desensitize") | 调用 root.b.invoke |
| 137 | pro_max/qml/PreviewChart.qml:328 | onWheel | WheelHandler |  | function(event) { | 调用 root.b.move |
| 138 | pro_max/qml/PreviewChart.qml:343 | onWheel | WheelHandler |  | function(event) { | 调用 root.zoom |
| 139 | pro_max/qml/PreviewChart.qml:358 | onTapped | TapHandler |  | function(point, button) { | 调用 chartMenu.popup |
| 140 | pro_max/qml/PreviewChart.qml:414 | onClicked | Button | 重新加载 | root.b.retryCurrent() | 调用 root.b.retryCurrent |
| 141 | pro_max/qml/PreviewChart.qml:515 | onTapped | TapHandler |  | { | 调用 root.ui.switchGrid → root.b.navigate |
| 142 | pro_max/qml/PreviewChart.qml:535 | onClicked | Button | 上一页 | root.b.setGridPage( | 调用 root.b.setGridPage |
| 143 | pro_max/qml/PreviewChart.qml:552 | onClicked | Button | 下一页 | root.b.setGridPage( | 调用 root.b.setGridPage |
| 144 | pro_max/qml/PreviewChart.qml:565 | onTriggered | MenuItem | 复制图像 | root.b.copyImage() | 调用 root.b.copyImage |
| 145 | pro_max/qml/PreviewChart.qml:571 | onTriggered | MenuItem | 另存为 PNG 图片… | root.dialogs.saveChart("png") | 调用 root.dialogs.saveChart |
| 146 | pro_max/qml/PreviewChart.qml:581 | onTriggered | MenuItem | 另存为 SVG… | root.dialogs.saveChart("svg") | 调用 root.dialogs.saveChart |
| 147 | pro_max/qml/PreviewChart.qml:589 | onTriggered | MenuItem | 另存为 PDF… | root.dialogs.saveChart("pdf") | 调用 root.dialogs.saveChart |
| 148 | pro_max/qml/PreviewChart.qml:597 | onTriggered | MenuItem | 导出数据为 CSV… | root.dialogs.saveChart("csv") | 调用 root.dialogs.saveChart |
| 149 | pro_max/qml/PreviewCurvePanel.qml:49 | onToggled |  |  | { | 调用 Boolean → root.b.setField |
| 150 | pro_max/qml/PreviewCurvePanel.qml:100 | onValueModified |  |  | edited(value / factor) | 调用 edited |
| 151 | pro_max/qml/PreviewCurvePanel.qml:146 | onClicked | Button | 应用 | { | 调用 root.b.applyPrecision |
| 152 | pro_max/qml/PreviewCurvePanel.qml:212 | onClicked | Button | 选择文件并融合 | root.b.invoke("fusion") | 调用 root.b.invoke |
| 153 | pro_max/qml/PreviewCurvePanel.qml:303 | onActivated | ComboBox |  | { | 调用 root.b.setField |
| 154 | pro_max/qml/PreviewCurvePanel.qml:435 | onActivated | ComboBox |  | root.b.setField( | 调用 root.b.setField |
| 155 | pro_max/qml/PreviewCurvePanel.qml:447 | onClicked | Button | 执行清洗 | root.b.executeCleaning() | 调用 root.b.executeCleaning |
| 156 | pro_max/qml/PreviewCurvePanel.qml:547 | onActivated | ComboBox |  | root.ui.setHighlight( | 调用 root.ui.setHighlight |
| 157 | pro_max/qml/PreviewCurvePanel.qml:568 | onClicked | Button | 安装节假日依赖 | root.b.installHoliday() | 调用 root.b.installHoliday |
| 158 | pro_max/qml/PreviewCurvePanel.qml:621 | onClicked | Button |  | root.dialogs.pickColor( | 调用 root.dialogs.pickColor |
| 159 | pro_max/qml/PreviewCurvePanel.qml:696 | onActivated | ComboBox |  | root.b.setField( | 调用 root.b.setField |
| 160 | pro_max/qml/PreviewDataPanel.qml:29 | onTextEdited | TextField |  | root.b.filterTree(text) | 调用 root.b.filterTree |
| 161 | pro_max/qml/PreviewDataPanel.qml:39 | onActivated | ComboBox |  | root.b.sortTree(currentText) | 调用 root.b.sortTree |
| 162 | pro_max/qml/PreviewDataPanel.qml:126 | onClicked | ToolButton | ▾ / ▸ /  | root.b.toggleAsset( | 调用 root.b.toggleAsset |
| 163 | pro_max/qml/PreviewDataPanel.qml:148 | onClicked | CheckBox |  | { | 调用 root.b.checkAsset → root.b.checkGroup → root.b.navigate |
| 164 | pro_max/qml/PreviewDataPanel.qml:182 | onTapped | TapHandler |  | { | 调用 root.b.toggleAsset → root.b.navigate |
| 165 | pro_max/qml/PreviewDataPanel.qml:221 | onTapped | TapHandler |  | { | 调用 root.b.navigate |
| 166 | pro_max/qml/PreviewDataPanel.qml:244 | onClicked | Button | 全选 | root.b.selectAll(true) | 调用 root.b.selectAll |
| 167 | pro_max/qml/PreviewDataPanel.qml:250 | onClicked | Button | 全不选 | root.b.selectAll(false) | 调用 root.b.selectAll |
| 168 | pro_max/qml/PreviewDataPanel.qml:256 | onClicked | Button | 恢复勾选 | root.b.undoSelection() | 调用 root.b.undoSelection |
| 169 | pro_max/qml/PreviewDataPanel.qml:262 | onClicked | Button | 重做 | root.b.redoSelection() | 调用 root.b.redoSelection |
| 170 | pro_max/qml/PreviewDataPanel.qml:269 | onClicked | Button | 按表号 | root.dialogs.selectAssets() | 调用 root.dialogs.selectAssets |
| 171 | pro_max/qml/PreviewDataPanel.qml:276 | onClicked | Button | 扫描摘要 | root.b.showScanSummary() | 调用 root.b.showScanSummary |
| 172 | pro_max/qml/PreviewDialog.qml:164 | onActivated | Shortcut |  | root.requestCancel() | 调用 root.requestCancel |
| 173 | pro_max/qml/PreviewDialog.qml:170 | onActivated | Shortcut |  | root.setHighlight(0) | 调用 root.setHighlight |
| 174 | pro_max/qml/PreviewDialog.qml:176 | onActivated | Shortcut |  | root.setHighlight(1) | 调用 root.setHighlight |
| 175 | pro_max/qml/PreviewDialog.qml:182 | onActivated | Shortcut |  | root.setHighlight(2) | 调用 root.setHighlight |
| 176 | pro_max/qml/PreviewDialog.qml:188 | onActivated | Shortcut |  | root.setHighlight(3) | 调用 root.setHighlight |
| 177 | pro_max/qml/PreviewDialog.qml:199 | onActivated | Shortcut |  | root.b.move(-1) | 调用 root.b.move |
| 178 | pro_max/qml/PreviewDialog.qml:210 | onActivated | Shortcut |  | root.b.move(1) | 调用 root.b.move |
| 179 | pro_max/qml/PreviewDialog.qml:273 | onClicked | Button | 专业分析 | profMenu.open() | 调用 profMenu.open |
| 180 | pro_max/qml/PreviewDialog.qml:281 | onTriggered | MenuItem | 模式 A · 需量管理 | root.b.openProfessional("A") | 调用 root.b.openProfessional |
| 181 | pro_max/qml/PreviewDialog.qml:286 | onTriggered | MenuItem | 模式 B · 纯光伏消纳 | root.b.openProfessional("B") | 调用 root.b.openProfessional |
| 182 | pro_max/qml/PreviewDialog.qml:291 | onTriggered | MenuItem | 模式 C · 光伏 + 峰谷 | root.b.openProfessional("C") | 调用 root.b.openProfessional |
| 183 | pro_max/qml/PreviewDialog.qml:299 | onClicked | Strategy.StrategyButton | 充放电策略管理 | strategyManager.openManager() | 调用 strategyManager.openManager |
| 184 | pro_max/qml/PreviewDialog.qml:394 | onClicked | Button | \n | root.currentTab = index | 表达式（无函数调用） |
| 185 | pro_max/qml/PreviewDialog.qml:485 | onClicked | Button | 恢复默认 | popups.confirm( | 调用 popups.confirm |
| 186 | pro_max/qml/PreviewDialog.qml:499 | onClicked | Button | 取消 | root.requestCancel() | 调用 root.requestCancel |
| 187 | pro_max/qml/PreviewDialog.qml:511 | onClicked | Button | 生成图表 | root.b.finish() | 调用 root.b.finish |
| 188 | pro_max/qml/PreviewOutputPanel.qml:45 | onTextEdited | TextField |  | root.b.setField( | 调用 root.b.setField |
| 189 | pro_max/qml/PreviewOutputPanel.qml:58 | onClicked | Button | 表号-年月 | root.b.setField( | 调用 root.b.setField |
| 190 | pro_max/qml/PreviewOutputPanel.qml:68 | onClicked | Button | 年月 | root.b.setField( | 调用 root.b.setField |
| 191 | pro_max/qml/PreviewOutputPanel.qml:97 | onActivated | ComboBox |  | { | 调用 root.b.loadTemplate |
| 192 | pro_max/qml/PreviewOutputPanel.qml:113 | onClicked | Button | 保存为模板 | root.dialogs.askText( | 调用 root.dialogs.askText |
| 193 | pro_max/qml/PreviewOutputPanel.qml:130 | onClicked | Button | 预览模板 | root.b.previewTemplate( | 调用 root.b.previewTemplate |
| 194 | pro_max/qml/PreviewOutputPanel.qml:140 | onClicked | Button | 导入模板… | root.dialogs.importTemplate() | 调用 root.dialogs.importTemplate |
| 195 | pro_max/qml/PreviewOutputPanel.qml:150 | onClicked | Button | 导出模板… | root.dialogs.saveTemplateFile( | 调用 root.dialogs.saveTemplateFile |
| 196 | pro_max/qml/PreviewOutputPanel.qml:188 | onClicked | Button | 浏览 | root.dialogs.chooseFolder() | 调用 root.dialogs.chooseFolder |
| 197 | pro_max/qml/PreviewOutputPanel.qml:196 | onClicked | Button | 新建文件夹 | root.dialogs.askText( | 调用 root.dialogs.askText |
| 198 | pro_max/qml/PreviewOutputPanel.qml:211 | onClicked | Button | 打开 | root.b.openOutputDir() | 调用 root.b.openOutputDir |
| 199 | pro_max/qml/PreviewOutputPanel.qml:229 | onActivated | ComboBox |  | root.b.setOutputDir( | 调用 root.b.setOutputDir |
| 200 | pro_max/qml/PreviewOutputPanel.qml:241 | onToggled | CheckBox | 按表号创建子文件夹 | { | 调用 Boolean → root.b.setField |
| 201 | pro_max/qml/PreviewOutputPanel.qml:324 | onClicked | Button | 导出中间宽表（检查数据透视） | root.b.exportMidwide() | 调用 root.b.exportMidwide |
| 202 | pro_max/qml/PreviewOutputPanel.qml:339 | onClicked | Button | PNG 图片 | root.dialogs.saveChart( | 调用 root.dialogs.saveChart |
| 203 | pro_max/qml/PreviewOutputPanel.qml:351 | onClicked | Button | CSV 数据 | root.dialogs.saveChart( | 调用 root.dialogs.saveChart |
| 204 | pro_max/qml/PreviewOutputPanel.qml:364 | onClicked | Button | SVG 矢量图 | root.dialogs.saveChart( | 调用 root.dialogs.saveChart |
| 205 | pro_max/qml/PreviewOutputPanel.qml:377 | onClicked | Button | PDF 矢量图 | root.dialogs.saveChart( | 调用 root.dialogs.saveChart |
| 206 | pro_max/qml/PreviewPopups.qml:245 | onAccepted | Dialog |  | { | 调用 callback |
| 207 | pro_max/qml/PreviewPopups.qml:253 | onRejected | Dialog |  | root.questionCallback = null | 表达式（无函数调用） |
| 208 | pro_max/qml/PreviewPopups.qml:285 | onAccepted | TextField |  | { | 调用 text.trim → textInput.accept |
| 209 | pro_max/qml/PreviewPopups.qml:292 | onAccepted | Dialog |  | { | 调用 editor.text.trim → callback |
| 210 | pro_max/qml/PreviewPopups.qml:302 | onRejected | Dialog |  | root.inputCallback = null | 表达式（无函数调用） |
| 211 | pro_max/qml/PreviewPopups.qml:353 | onClicked | CheckBox |  | { | 调用 Object.assign |
| 212 | pro_max/qml/PreviewPopups.qml:372 | onAccepted | Dialog | 勾选表号，将其追加到当前已勾选分组。 | { | 调用 root.b.addAssets → Object.values |
| 213 | pro_max/qml/PreviewPopups.qml:384 | onAccepted | Native.FileDialog |  | { | 调用 root.ui.host.localPath → root.b.exportTemplate → root.b.exportFile |
| 214 | pro_max/qml/PreviewPopups.qml:410 | onAccepted | Native.FileDialog |  | { | 调用 root.ui.host.localPath → path.replace → replace |
| 215 | pro_max/qml/PreviewPopups.qml:436 | onAccepted | Native.FolderDialog |  | { | 调用 root.b.setOutputDir → root.ui.host.localPath |
| 216 | pro_max/qml/PreviewPopups.qml:450 | onAccepted | Native.ColorDialog |  | { | 调用 root.b.setField → selectedColor.toString |
| 217 | pro_max/qml/PreviewPopups.qml:498 | onTriggered | Timer |  | toast.close() | 调用 toast.close |
| 218 | pro_max/qml/PreviewStrategyPanel.qml:153 | onClicked | Button |  | root.applyValue( | 调用 root.applyValue |
| 219 | pro_max/qml/PreviewStrategyPanel.qml:171 | onClicked | Button | ↶ 撤销 | root.b.history( | 调用 root.b.history |
| 220 | pro_max/qml/PreviewStrategyPanel.qml:187 | onClicked | Button | ↷ 重做 | root.b.history( | 调用 root.b.history |
| 221 | pro_max/qml/PreviewStrategyPanel.qml:223 | onActivated | ComboBox |  | root.b.setProvince(currentText) | 调用 root.b.setProvince |
| 222 | pro_max/qml/PreviewStrategyPanel.qml:236 | onClicked | Button | 管理策略 | root.b.invoke("strategy") | 调用 root.b.invoke |
| 223 | pro_max/qml/PreviewStrategyPanel.qml:246 | onClicked | Button | 专业模式 | root.b.invoke("professional") | 调用 root.b.invoke |
| 224 | pro_max/qml/PreviewStrategyPanel.qml:304 | onAccepted | TextField |  | root.applyValue( | 调用 root.applyValue |
| 225 | pro_max/qml/PreviewStrategyPanel.qml:322 | onClicked | Button | × | { | 调用 Number → toLocaleString |
| 226 | pro_max/qml/PreviewStrategyPanel.qml:368 | onToggled | CheckBox | 启用容量线（仅控制编辑权限） | { | 调用 Boolean → root.b.setField |
| 227 | pro_max/qml/PreviewStrategyPanel.qml:411 | onEditingFinished | TextField |  | { | 调用 root.b.setField → Number.fromLocaleString |
| 228 | pro_max/qml/PreviewStrategyPanel.qml:423 | onAccepted | TextField |  | root.applyValue( | 调用 root.applyValue |
| 229 | pro_max/qml/PreviewStrategyPanel.qml:442 | onClicked | Button | ⚡ 一键最大需量 | demandMenu.popup() | 调用 demandMenu.popup |
| 230 | pro_max/qml/PreviewStrategyPanel.qml:452 | onTriggered | MenuItem | 应用至当前分组 | root.b.maxDemand( | 调用 root.b.maxDemand |
| 231 | pro_max/qml/PreviewStrategyPanel.qml:460 | onTriggered | MenuItem | 应用至勾选分组 | root.b.maxDemand( | 调用 root.b.maxDemand |
| 232 | pro_max/qml/PreviewStrategyPanel.qml:468 | onTriggered | MenuItem | 应用至全部分组 | root.b.maxDemand( | 调用 root.b.maxDemand |
| 233 | pro_max/qml/ProfessionalTable.qml:248 | onPositionChanged | ScrollBar |  | { | 表达式（无函数调用） |
| 234 | pro_max/qml/ProfessionalWindow.qml:158 | onTriggered | Timer |  | { | 表达式（无函数调用） |
| 235 | pro_max/qml/ProfessionalWindow.qml:167 | onActivated | Shortcut |  | bridge.recalculate() | 调用 bridge.recalculate |
| 236 | pro_max/qml/ProfessionalWindow.qml:173 | onActivated | Shortcut |  | bridge.calculateCapacity() | 调用 bridge.calculateCapacity |
| 237 | pro_max/qml/ProfessionalWindow.qml:179 | onActivated | Shortcut |  | bridge.updateEconomics() | 调用 bridge.updateEconomics |
| 238 | pro_max/qml/ProfessionalWindow.qml:185 | onActivated | Shortcut |  | bridge.runFullFlow() | 调用 bridge.runFullFlow |
| 239 | pro_max/qml/ProfessionalWindow.qml:295 | onEditingFinished |  |  | { | 调用 text.trim → currentValue.toFixed → Number |
| 240 | pro_max/qml/ProfessionalWindow.qml:338 | onClicked |  | ▾   / ▸   | { | 调用 win.bridge.savePanel |
| 241 | pro_max/qml/ProfessionalWindow.qml:356 | onClicked |  |  | win.run(actionName) | 调用 win.run |
| 242 | pro_max/qml/ProfessionalWindow.qml:418 | onActivated | ComboBox |  | { | 调用 bridge.switchEngine |
| 243 | pro_max/qml/ProfessionalWindow.qml:445 | onActivated | ComboBox |  | bridge.switchScenario(currentText) | 调用 bridge.switchScenario |
| 244 | pro_max/qml/ProfessionalWindow.qml:455 | onClicked | ActionButton | 恢复原始 | bridge.switchScenario("原始数据") | 调用 bridge.switchScenario |
| 245 | pro_max/qml/ProfessionalWindow.qml:608 | onClicked | Button |  | win.doStep(modelData.key) | 调用 win.doStep |
| 246 | pro_max/qml/ProfessionalWindow.qml:623 | onClicked | ActionButton | 一键全流程 | bridge.runFullFlow() | 调用 bridge.runFullFlow |
| 247 | pro_max/qml/ProfessionalWindow.qml:692 | onClicked | CheckBox | 忽略负荷负值 | win.setParam( | 调用 win.setParam |
| 248 | pro_max/qml/ProfessionalWindow.qml:704 | onClicked | CheckBox | 需量限制 | win.setParam( | 调用 win.setParam |
| 249 | pro_max/qml/ProfessionalWindow.qml:716 | onClicked | CheckBox | 净需量法 | win.setParam( | 调用 win.setParam |
| 250 | pro_max/qml/ProfessionalWindow.qml:739 | onValueModified | SpinBox |  | win.setParam( | 调用 win.setParam |
| 251 | pro_max/qml/ProfessionalWindow.qml:752 | onClicked | CheckBox | 降需测算 | win.setParam( | 调用 win.setParam |
| 252 | pro_max/qml/ProfessionalWindow.qml:845 | onActivated | ComboBox |  | win.setParam( | 调用 win.setParam |
| 253 | pro_max/qml/ProfessionalWindow.qml:886 | onActivated | ComboBox |  | win.setParam( | 调用 win.setParam |
| 254 | pro_max/qml/ProfessionalWindow.qml:913 | onClicked | ActionButton | 应用光伏并重算 | bridge.applyPv() | 调用 bridge.applyPv |
| 255 | pro_max/qml/ProfessionalWindow.qml:964 | onClicked | ActionButton | 全选 | bridge.setMonths( | 调用 bridge.setMonths |
| 256 | pro_max/qml/ProfessionalWindow.qml:997 | onClicked | CheckBox | 月 | win.toggleMonth( | 调用 win.toggleMonth |
| 257 | pro_max/qml/ProfessionalWindow.qml:1069 | onClicked | ActionButton | 方案建议书 | chapterDialog.open() | 调用 chapterDialog.open |
| 258 | pro_max/qml/ProfessionalWindow.qml:1193 | onClicked | ActionButton | 导出报告 | win.showExport("report") | 调用 win.showExport |
| 259 | pro_max/qml/ProfessionalWindow.qml:1309 | onActivated | ComboBox |  | bridge.selectMonth( | 调用 bridge.selectMonth |
| 260 | pro_max/qml/ProfessionalWindow.qml:1434 | onActivated | ComboBox |  | win.setParam( | 调用 win.setParam |
| 261 | pro_max/qml/ProfessionalWindow.qml:1467 | onActivated | ComboBox |  | win.setParam( | 调用 win.setParam |
| 262 | pro_max/qml/ProfessionalWindow.qml:1498 | onActivated | ComboBox |  | win.setParam( | 调用 win.setParam |
| 263 | pro_max/qml/ProfessionalWindow.qml:1522 | onActivated | ComboBox |  | win.setParam( | 调用 win.setParam |
| 264 | pro_max/qml/ProfessionalWindow.qml:1544 | onValueModified | SpinBox |  | win.setParam( | 调用 win.setParam |
| 265 | pro_max/qml/ProfessionalWindow.qml:1555 | onClicked | ActionButton | 计算配置容量 | bridge.calculateCapacity() | 调用 bridge.calculateCapacity |
| 266 | pro_max/qml/ProfessionalWindow.qml:1567 | onClicked | ActionButton | MILP精准 | win.run("milp") | 调用 win.run |
| 267 | pro_max/qml/ProfessionalWindow.qml:1575 | onClicked | ActionButton | 预测 | win.run("forecast") | 调用 win.run |
| 268 | pro_max/qml/ProfessionalWindow.qml:1583 | onClicked | ActionButton | MPC | win.run("mpc") | 调用 win.run |
| 269 | pro_max/qml/ProfessionalWindow.qml:1609 | onClicked | ActionButton | 计算满足天数 | bridge.calculateDays() | 调用 bridge.calculateDays |
| 270 | pro_max/qml/ProfessionalWindow.qml:1731 | onClicked | ActionButton | 取消计算 | bridge.cancel() | 调用 bridge.cancel |
| 271 | pro_max/qml/ProfessionalWindow.qml:1741 | onClicked | ActionButton | 光伏返送详情 | win.run("pvFeedback") | 调用 win.run |
| 272 | pro_max/qml/ProfessionalWindow.qml:1751 | onClicked | ActionButton | 导入电价 | priceDialog.open() | 调用 priceDialog.open |
| 273 | pro_max/qml/ProfessionalWindow.qml:1759 | onClicked | ActionButton | 导出CSV | win.showExport("space") | 调用 win.showExport |
| 274 | pro_max/qml/ProfessionalWindow.qml:1767 | onClicked | ActionButton | 导出报告 | win.showExport("report") | 调用 win.showExport |
| 275 | pro_max/qml/ProfessionalWindow.qml:1773 | onClicked | ActionButton | 关闭 | win.close() | 调用 win.close |
| 276 | pro_max/qml/ProfessionalWindow.qml:1785 | onAccepted | FileDialog |  | bridge.exportFile( | 调用 bridge.exportFile |
| 277 | pro_max/qml/ProfessionalWindow.qml:1804 | onAccepted | FileDialog |  | bridge.runAction( | 调用 bridge.runAction |
| 278 | pro_max/qml/ProfessionalWindow.qml:1856 | onAccepted | Dialog |  | { | 调用 chapters.itemAt → selected.push → bridge.generateProposal |
| 279 | pro_max/qml/ProfessionalWindow.qml:1941 | onClicked | ActionButton | 复制 | { | 调用 resultText.selectAll → resultText.copy → resultText.deselect |
| 280 | pro_max/qml/ProfessionalWindow.qml:1957 | onClicked | ActionButton | 导出HTML | win.showExport("proposal") | 调用 win.showExport |
| 281 | pro_max/qml/ProfessionalWindow.qml:1964 | onClicked | ActionButton | 关闭 | resultDialog.close() | 调用 resultDialog.close |
| 282 | pro_max/qml/RunDialogs.qml:315 | onActivated | Shortcut |  | root.cancelCurrent() | 调用 root.cancelCurrent |
| 283 | pro_max/qml/RunDialogs.qml:363 | onActivated | ComboBox |  | function(index) { | 调用 root.loadSheet |
| 284 | pro_max/qml/RunDialogs.qml:372 | onClicked | Button | 智能识别 | root.loadSheet(root.sheetIndex, false) | 调用 root.loadSheet |
| 285 | pro_max/qml/RunDialogs.qml:468 | onToggled | CheckBox |  | loads.setProperty( | 调用 loads.setProperty |
| 286 | pro_max/qml/RunDialogs.qml:540 | onClicked | MouseArea |  | { | 调用 root.refreshPreview |
| 287 | pro_max/qml/RunDialogs.qml:554 | onToggled | CheckBox |  | groups.setProperty( | 调用 groups.setProperty |
| 288 | pro_max/qml/RunDialogs.qml:607 | onAccepted | TextField | 1 | root.refreshPreview() | 调用 root.refreshPreview |
| 289 | pro_max/qml/RunDialogs.qml:614 | onClicked | Button | 刷新预览 | root.refreshPreview() | 调用 root.refreshPreview |
| 290 | pro_max/qml/RunDialogs.qml:697 | onClicked | Button | 跳过此文件 | root.send({"skip": true}) | 调用 root.send |
| 291 | pro_max/qml/RunDialogs.qml:704 | onClicked | Button | 全选 | { | 调用 groups.setProperty |
| 292 | pro_max/qml/RunDialogs.qml:714 | onClicked | Button | 取消全选 | { | 调用 groups.setProperty |
| 293 | pro_max/qml/RunDialogs.qml:724 | onClicked | Button | 取消 | root.cancelCurrent() | 调用 root.cancelCurrent |
| 294 | pro_max/qml/RunDialogs.qml:733 | onClicked | Button | mapping / 确定 / preview / | root.submit() | 调用 root.submit |
| 295 | pro_max/qml/RunPanelWindow.qml:146 | onAccepted | Dialog |  | root.noticeAcknowledged() | 调用 root.noticeAcknowledged |
| 296 | pro_max/qml/WorkbenchDialogs.qml:192 | onClosed | Modal |  | Qt.callLater(root.pump) | 调用 Qt.callLater |
| 297 | pro_max/qml/WorkbenchDialogs.qml:226 | onClicked | Button | 否 | root.respond(false) | 调用 root.respond |
| 298 | pro_max/qml/WorkbenchDialogs.qml:233 | onClicked | Button | 是 / 确定 | root.respond(true) | 调用 root.respond |
| 299 | pro_max/qml/WorkbenchDialogs.qml:247 | onAccepted | Modal |  | app.saveSettings({ | 调用 app.saveSettings → logPath.text.trim |
| 300 | pro_max/qml/WorkbenchDialogs.qml:347 | onClicked | Button | 浏览 | { | 调用 app.fileUrl → folderPicker.open |
| 301 | pro_max/qml/WorkbenchDialogs.qml:401 | onClicked | Button | 查看手册 | root.openManual() | 调用 root.openManual |
| 302 | pro_max/qml/WorkbenchDialogs.qml:410 | onClicked | Button | 进入工作台 | { | 调用 app.setWelcomeVisible → welcomeDlg.close → Qt.callLater |
| 303 | pro_max/qml/WorkbenchDialogs.qml:483 | onClicked | Button | 上一步 | root.tourStep-- | 表达式（无函数调用） |
| 304 | pro_max/qml/WorkbenchDialogs.qml:491 | onClicked | Button | 完成 / 下一步 | { | 调用 tourDlg.close |
| 305 | pro_max/qml/WorkbenchDialogs.qml:572 | onClicked | Button | 打开文件夹 | app.openOutput() | 调用 app.openOutput |
| 306 | pro_max/qml/WorkbenchDialogs.qml:577 | onClicked | Button | 复制路径 | app.copyText(root.result.output_dir) | 调用 app.copyText |
| 307 | pro_max/qml/WorkbenchDialogs.qml:583 | onClicked | Button | 打开报告 | app.openPath(root.result.report) | 调用 app.openPath |
| 308 | pro_max/qml/WorkbenchDialogs.qml:589 | onClicked | Button | Excel 明细 | app.openPath(root.result.excel) | 调用 app.openPath |
| 309 | pro_max/qml/WorkbenchDialogs.qml:596 | onClicked | Button | 重试失败项 | { | 调用 resultDlg.close → Math.max → retryEncoding.find |
| 310 | pro_max/qml/WorkbenchDialogs.qml:610 | onClicked | Button | 返回预览 | { | 调用 resultDlg.close → app.invokeTool |
| 311 | pro_max/qml/WorkbenchDialogs.qml:626 | onAccepted | Modal |  | app.invokeTool("retry", { | 调用 app.invokeTool |
| 312 | pro_max/qml/WorkbenchDialogs.qml:680 | onClicked | Button | 添加项目目录… | { | 调用 folderPicker.open |
| 313 | pro_max/qml/WorkbenchDialogs.qml:712 | onClicked | Button | 移除 | { | 调用 root.batchDirs.slice → rows.splice |
| 314 | pro_max/qml/WorkbenchDialogs.qml:728 | onClicked | Button | 取消 | batchDlg.close() | 调用 batchDlg.close |
| 315 | pro_max/qml/WorkbenchDialogs.qml:736 | onClicked | Button | 开始批量处理 | { | 调用 root.batchDirs.slice → batchDlg.close → app.invokeTool |
| 316 | pro_max/qml/WorkbenchDialogs.qml:753 | onAccepted | Native.FolderDialog |  | { | 调用 app.localPath → root.batchDirs.indexOf → root.batchDirs.concat |
| 317 | pro_max/qml/auxiliary/AuxiliaryWindow.qml:76 | onActivated | Shortcut |  | root.cancelDialog() | 调用 root.cancelDialog |
| 318 | pro_max/qml/auxiliary/AuxiliaryWindow.qml:169 | onClicked | Button | 取消 | noticePopup.close() | 调用 noticePopup.close |
| 319 | pro_max/qml/auxiliary/AuxiliaryWindow.qml:176 | onClicked | Button | 确定 | { | 调用 noticePopup.close → action |
| 320 | pro_max/qml/auxiliary/PVFeedbackDialog.qml:63 | onActivated | ComboBox |  | { | 调用 root.api.feedbackSheet → table.positionViewAtBeginning |
| 321 | pro_max/qml/auxiliary/PVFeedbackDialog.qml:274 | onClicked | Button | 确定 | root.api.acceptFeedback() | 调用 root.api.acceptFeedback |
| 322 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:216 | onToggled | CheckBox |  | { | 调用 root.setChecked |
| 323 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:251 | onClicked | MouseArea |  | function(mouse) { | 调用 root.selectRow |
| 324 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:336 | onClicked | Button | 应用匹配 | { | 调用 root.api.applyMatch |
| 325 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:378 | onClicked | ItemDelegate |  | pvList.currentIndex = index | 表达式（无函数调用） |
| 326 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:397 | onClicked | Button | 🔄 自动匹配 | { | 调用 root.api.autoMatch |
| 327 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:417 | onClicked | Button | ✔ 确认 | { | 调用 root.api.acceptMatch |
| 328 | pro_max/qml/auxiliary/PVMonthMatchDialog.qml:430 | onClicked | Button | ❌ 取消 | root.cancelDialog() | 调用 root.cancelDialog |
| 329 | pro_max/qml/auxiliary/ProfessionalModeDialog.qml:273 | onClicked | Button | ❌ 取消 | root.cancelDialog() | 调用 root.cancelDialog |
| 330 | pro_max/qml/auxiliary/ProfessionalModeDialog.qml:287 | onClicked | Button | ✅ 进入分析 | { | 调用 root.api.enterMode → root.selectedMode |
| 331 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:83 | onActivated | ComboBox |  | { | 调用 root.api.simulationYear → root.updateGrid |
| 332 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:266 | onActivated | ComboBox |  | { | 调用 root.api.simulationStrategy |
| 333 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:285 | onActivated | ComboBox |  | { | 调用 root.api.simulationSource |
| 334 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:312 | onClicked | Button | 🤖 自动推荐 | { | 调用 root.api.simulationRecommend → root.updateGrid → root.notify |
| 335 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:332 | onToggled | CheckBox | 全部缺失月份使用平均曲线 | { | 调用 root.api.simulationAverageAll → root.updateGrid |
| 336 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:354 | onClicked | Button | 🔄 恢复原始数据 | { | 调用 root.ask → root.api.restoreSimulation |
| 337 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:383 | onClicked | Button | 取消 | root.cancelDialog() | 调用 root.cancelDialog |
| 338 | pro_max/qml/auxiliary/SimulationConfigDialog.qml:397 | onClicked | Button | 确定 | { | 调用 root.api.acceptSimulation → root.notify |
| 339 | pro_max/qml/motion/AnimatedDialog.qml:77 | onOpened | B.Dialog |  | { | 调用 animator.appear |
| 340 | pro_max/qml/motion/BlueprintTransition.qml:118 | onTriggered | FrameAnimation |  | { | 调用 Math.min → root.settle → diagram.requestPaint |
| 341 | pro_max/qml/motion/MappingProgressTransition.qml:209 | onTriggered | FrameAnimation |  | root.advance(Math.min(frameTime, 0.1)) | 调用 root.advance → Math.min |
| 342 | pro_max/qml/motion/MappingProgressTransition.qml:238 | onClosed | Stage |  | { | 表达式（无函数调用） |
| 343 | pro_max/qml/motion/ParticleOverlay.qml:220 | onTriggered | FrameAnimation |  | { | 调用 Math.min → root.advance |
| 344 | pro_max/qml/motion/RippleButton.qml:56 | onPressed | B.Button |  | playRipple(pressX, pressY) | 调用 playRipple |
| 345 | pro_max/qml/motion/SplashAnimation.qml:182 | onTriggered | FrameAnimation |  | root.tick(frameTime) | 调用 root.tick |
| 346 | pro_max/qml/motion/SplashAnimation.qml:534 | onPressed | MouseArea |  | root.finishEarly() | 调用 root.finishEarly |
| 347 | pro_max/qml/motion/Stage.qml:70 | onOpened | B.Popup |  | contentItem.forceActiveFocus() | 调用 contentItem.forceActiveFocus |
| 348 | pro_max/qml/motion/Stage.qml:72 | onClosed | B.Popup |  | { | 调用 finished → aborted |
| 349 | pro_max/qml/motion/Stage.qml:105 | onClicked | MouseArea |  | function(mouse) { | 调用 root.tapped |
| 350 | pro_max/qml/motion/Toast.qml:115 | onTriggered | Timer |  | root.dismiss() | 调用 root.dismiss |
| 351 | pro_max/qml/motion/Toast.qml:251 | onClicked | B.ToolButton | × | root.dismiss() | 调用 root.dismiss |
| 352 | pro_max/qml/motion/ToastManager.qml:115 | onClosed | Toast |  | root.removeById(toastId) | 调用 root.removeById |
| 353 | pro_max/qml/motion/TourOverlay.qml:271 | onTapped | Stage |  | function(px, py) { | 调用 skip → nextStep |
| 354 | pro_max/qml/motion/TourOverlay.qml:299 | onClosed | Stage |  | { | 调用 travelAnim.stop |
| 355 | pro_max/qml/motion/TourOverlay.qml:322 | onTriggered | Timer |  | root.refreshTarget() | 调用 root.refreshTarget |
| 356 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:351 | onActivated | Shortcut |  | root.undo() | 调用 root.undo |
| 357 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:363 | onActivated | Shortcut |  | root.redo() | 调用 root.redo |
| 358 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:372 | onTriggered | Timer |  | { | 调用 Math.max → Math.min → root.updateDropSlot |
| 359 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:526 | onClicked | CheckBox | 全选所有月份 | { | 调用 root.perform |
| 360 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:565 | onClicked | CheckBox | 月 | { | 调用 root.setMonth |
| 361 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:717 | onClicked | MouseArea |  | function(mouse) { | 调用 root.selectRow |
| 362 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:724 | onDoubleClicked | MouseArea |  | function(mouse) { | 调用 root.editSelected |
| 363 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:771 | onPressed | MouseArea |  | function(mouse) { | 调用 mapToItem → root.startDrag |
| 364 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:784 | onPositionChanged | MouseArea |  | function(mouse) { if (!pressed) { return }  let point = mapT | 调用 mapToItem → root.updateDropSlot |
| 365 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:801 | onReleased | MouseArea |  | root.finishDrag() | 调用 root.finishDrag |
| 366 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:803 | onCanceled | MouseArea |  | root.cancelDrag() | 调用 root.cancelDrag |
| 367 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:946 | onClicked | StrategyButton | 添加 | periodEditor.openPeriod(-1) | 调用 periodEditor.openPeriod |
| 368 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:956 | onClicked | StrategyButton | 编辑 | root.editSelected() | 调用 root.editSelected |
| 369 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:967 | onClicked | StrategyButton | 删除 | root.deleteSelected() | 调用 root.deleteSelected |
| 370 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:977 | onClicked | StrategyButton | 清空 | root.clearAll() | 调用 root.clearAll |
| 371 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:987 | onClicked | StrategyButton | 改类型 | root.changeSelectedType() | 调用 root.changeSelectedType |
| 372 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:995 | onClicked | StrategyButton | 经典模板 | root.perform( | 调用 root.perform |
| 373 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:1007 | onClicked | StrategyButton | 夏季模板 | root.perform( | 调用 root.perform |
| 374 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:1028 | onClicked | StrategyButton | 撤销 | root.undo() | 调用 root.undo |
| 375 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:1041 | onClicked | StrategyButton | 重做 | root.redo() | 调用 root.redo |
| 376 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:1068 | onClicked | StrategyButton | 取消 | root.close() | 调用 root.close |
| 377 | pro_max/qml/strategy/GroupPeriodEditDialog.qml:1077 | onClicked | StrategyButton | 保存 | root.saveGroup() | 调用 root.saveGroup |
| 378 | pro_max/qml/strategy/PeriodEditDialog.qml:99 | onAccepted | TextField |  | { | 调用 endField.forceActiveFocus → endField.selectAll |
| 379 | pro_max/qml/strategy/PeriodEditDialog.qml:122 | onAccepted | TextField |  | root.submit() | 调用 root.submit |
| 380 | pro_max/qml/strategy/PeriodEditDialog.qml:168 | onClicked | StrategyButton | 取消 | root.close() | 调用 root.close |
| 381 | pro_max/qml/strategy/PeriodEditDialog.qml:176 | onClicked | StrategyButton | 确定 | root.submit() | 调用 root.submit |
| 382 | pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:402 | onClicked | MouseArea |  | { | 表达式（无函数调用） |
| 383 | pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:407 | onDoubleClicked | MouseArea |  | { | 调用 root.editGroup |
| 384 | pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:531 | onClicked | StrategyButton | 添加策略组 | root.addGroup() | 调用 root.addGroup |
| 385 | pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:541 | onClicked | StrategyButton | 编辑选中组 | root.editGroup() | 调用 root.editGroup |
| 386 | pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:552 | onClicked | StrategyButton | 删除选中组 | root.deleteGroup() | 调用 root.deleteGroup |
| 387 | pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:564 | onClicked | StrategyButton | 正在拉取… / 拉取最新电价 | root.fetchPrice() | 调用 root.fetchPrice |
| 388 | pro_max/qml/strategy/ProvinceStrategyEditDialog.qml:592 | onClicked | StrategyButton | 关闭 | root.close() | 调用 root.close |
| 389 | pro_max/qml/strategy/StrategyManager.qml:355 | onTriggered | Timer |  | root.toastMessage = "" | 表达式（无函数调用） |
| 390 | pro_max/qml/strategy/StrategyManager.qml:385 | onTriggered | MenuItem | 重命名省份 | { | 调用 root.renameProvince |
| 391 | pro_max/qml/strategy/StrategyManager.qml:395 | onTriggered | MenuItem | 编辑时段策略 | { | 调用 root.editProvince |
| 392 | pro_max/qml/strategy/StrategyManager.qml:407 | onTriggered | MenuItem | 删除省份 | { | 调用 root.deleteProvince |
| 393 | pro_max/qml/strategy/StrategyManager.qml:423 | onTriggered | MenuItem | 编辑策略组 | { | 调用 root.editProvince |
| 394 | pro_max/qml/strategy/StrategyManager.qml:604 | onClicked | MouseArea |  | function(mouse) { | 调用 provinceMenu.popup → groupMenu.popup |
| 395 | pro_max/qml/strategy/StrategyManager.qml:630 | onDoubleClicked | MouseArea |  | function(mouse) { | 调用 root.editProvince |
| 396 | pro_max/qml/strategy/StrategyManager.qml:704 | onClicked | MouseArea |  | { | 调用 root.toggleProvince |
| 397 | pro_max/qml/strategy/StrategyManager.qml:767 | onClicked | StrategyButton | 新建省份 | root.newProvince() | 调用 root.newProvince |
| 398 | pro_max/qml/strategy/StrategyManager.qml:777 | onClicked | StrategyButton | 编辑省份 | root.editProvince( | 调用 root.editProvince |
| 399 | pro_max/qml/strategy/StrategyManager.qml:790 | onClicked | StrategyButton | 删除省份 | root.deleteProvince( | 调用 root.deleteProvince |
| 400 | pro_max/qml/strategy/StrategyManager.qml:806 | onClicked | StrategyButton | 导入内置策略 | root.importBuiltin() | 调用 root.importBuiltin |
| 401 | pro_max/qml/strategy/StrategyManager.qml:831 | onClicked | StrategyButton | 导出策略 | root.exportStrategy() | 调用 root.exportStrategy |
| 402 | pro_max/qml/strategy/StrategyManager.qml:853 | onClicked | StrategyButton | 取消 | root.close() | 调用 root.close |
| 403 | pro_max/qml/strategy/StrategyManager.qml:862 | onClicked | StrategyButton | 确定 | root.acceptSelection() | 调用 root.acceptSelection |
| 404 | pro_max/qml/strategy/StrategyWindow.qml:288 | onActivated | Shortcut |  | host.close() | 调用 host.close |
| 405 | pro_max/qml/strategy/StrategyWindow.qml:398 | onAccepted | TextField |  | messageDialog.submit() | 调用 messageDialog.submit |
| 406 | pro_max/qml/strategy/StrategyWindow.qml:426 | onClicked | StrategyButton | 取消 | messageDialog.close() | 调用 messageDialog.close |
| 407 | pro_max/qml/strategy/StrategyWindow.qml:440 | onClicked | StrategyButton | 确定 | messageDialog.submit() | 调用 messageDialog.submit |

