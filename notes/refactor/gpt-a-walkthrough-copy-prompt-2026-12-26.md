# LoomGrid Pro / Pro Max · 走查 UX 文案统一 · 第 1 批决策

你是 LoomGrid（负荷曲线批量生成工具，PySide6/QML，Pro 与 Pro Max 两条产品线）的设计复审。
我们刚做完 60 条走查的逻辑复核，现在要统一两套产品的 UX 文案与几处交互。**请对下面每条给出最终决定：同意 / 改成（给出确切文本）**。
约束：不要造新功能，只改文案、提示与可见性；每处改动都要能落到 QML 文本或一组小 payload 字段。

## 已核实事实（代码行号 2026-12-26 版）

1. **主按钮**
   - `pro/qml/Main.qml:357` 主按钮 `text: "开始生成"`（onClicked: app.start()）
   - `pro/qml/MainMenuBar.qml:42` 菜单 `text: "开始处理"`（同一动作 startRequested）
   - `pro_max/qml/FilePanel.qml:473` `text: "▶ 开始处理  Ctrl+Enter"`；`pro_max/qml/Main.qml:248` 菜单 `text: "开始处理"`
   - `pro_max/qml/FilePanel.qml:229` 空态引导 `text: "① 导入文件  →  ② 识别列  →  ③ 开始生成"`

2. **预览确认按钮**
   - `pro/qml/PreviewDialog.qml:2295` footer 主按钮 `text: "确定"`（primary: true，onClicked: root.finish(true)）
   - `pro_max/qml/PreviewDialog.qml:503` footer 主按钮 `text: "生成图表"`（onClicked: root.b.finish()）
   - 测试依赖：`tools/e2e_pro.py` 用 QTest 按文本找 `PreviewDialog` 的「确定」「取消」、`ExportConfirmDialog` 的「确定生成」「返回预览窗口」；`tools/e2e_promax.py` 找 `配置字段映射` 的「✔ 确认」、`生成确认清单` 的「✅ 确定生成」、「负荷曲线预览与设置」的「生成图表」「取消」。

3. **文件面板用词**（走查 #60：核心操作文案不一致）
   - Pro（`pro/qml/FileListPanel.qml:179-225`）：标题「输入文件」；按钮「添加文件」「移除选中」「清空」；右键菜单「从列表中移除」/「移除选中的 N 个文件」「清空列表」；空态「拖放 Excel / CSV 文件或文件夹到此处 / 或点击「添加文件」按钮」
   - Pro Max（`pro_max/qml/FilePanel.qml:114-145, 129-139`）：标题「数据文件」；按钮「添加」「删除」「清空」；`pro_max/qml/Main.qml:200` Action `text: "删除选中"`；空态按钮「选择文件」；拖放提示「拖放 Excel / CSV 文件到此处」
   - Pro 删除是"从列表移除"语义（不删磁盘文件），Pro Max 也一样（先看它确认框文案是否写「不会删除磁盘上的源文件」）。

4. **主题命名**（走查 #59）
   - `pro/qml/MainMenuBar.qml:85` 菜单 Action `text: "暗色主题"`（Ctrl+T，checkable）
   - `pro_max/qml/Main.qml:238` Action `text: "深色界面"`（Ctrl+T，checkable）

5. **一键最大需量**（走查 #28：只 Max 侧无说明）
   - Pro: `pro/qml/PreviewDialog.qml:1452-1454` `B { text: "一键最大需量"; hint: "将分组的当月最大需量（负荷峰值）设为计费容量线" }`
   - Pro Max: `pro_max/qml/PreviewStrategyPanel.qml:554-595` `Button { text: "⚡ 一键最大需量" }`（无任何 hint；点击弹 Menu：应用至当前分组 / 选分组 / 全部分组）

6. **忽略负荷负值**（走查 #29：三类开关未区分）
   - Pro: `pro/qml/ProfessionalWindow.qml:178-193` CheckBox「忽略负荷负值」+ 旁边 `ProfessionalHelp { helpText: "负值代表光伏返送。启用后，按空间计算服务的忽略负值规则处理。" }`；下方 Caption「负值通常表示光伏返送。」
   - Pro Max: `pro_max/qml/ProfessionalWindow.qml:685-696` CheckBox `text: "忽略负荷负值"`（无任何说明）；同文件还有 `need_capacity`「需量限制」、`net_demand`「净需量法」、`demand_reduce`「降需测算」等开关都没有说明。

7. **快速模式 + 返回预览窗口**（走查 #33）
   - Pro `pro/pipeline/runner.py:309-317`：`if spec.quick_mode: build_quick_settings(...)`（跳过预览，不进 ask）；确认页若回 `__return_to_preview__`（runner.py:371）→ `continue` → 回到 quick 分支 → 又跳过预览回到确认。即快速模式下「返回预览窗口」点了等于原地绕一圈。
   - Pro Max `pro_max/bridge/app.py:1396-1400`：`if self.quickMode ...: reply(defaults_map); return`（跳过预览），confirm 页也照样显示「🔙 返回预览窗口」（qml/ExportConfirmDialog.qml:538），runner.py:262 `__return_to_preview__` → continue → 再问 preview → 又被 quick 挡回来。
   - 结论：快速模式下确认页的「返回预览窗口」是死按钮。建议隐藏。

8. **滚轮提示**（走查 #52）
   - Pro `pro/qml/PreviewDialog.qml:2263-2265` footer 有 `Muted { text: "← / → 切换分组　Ctrl+滚轮缩放　Ctrl+1～4 日期突出" }`
   - Pro Max `pro_max/qml/PreviewChart.qml:325-353` 有 `WheelHandler acceptedModifiers: Qt.NoModifier → root.b.move(±1)` 与 `Qt.ControlModifier → root.zoom(1.1/0.9)`；Pro Max 预览窗口**没有任何**「滚轮」字样提示（grep 无命中）。

9. **撤销识别**（走查 #22）
   - Pro `pro/qml/MappingDialog.qml:1316` `text: "撤销识别"`（api.undo()）
   - Pro Max `pro_max/qml/MappingDialog.qml:626` `text: "↩ 撤销识别"`（api.undoAuto()）
   - 实际行为：undo 是回到「上一次自动识别/上次配置/可视化选列 之前」的快照（不只是撤销自动识别），文案夸大了「识别」范围。

10. **跳过此文件**（走查 #18）
   - Pro `pro/qml/MappingDialog.qml:1330`、`:496`（另一处是顶部的）`text: "跳过此文件"`；Pro Max `pro_max/qml/MappingDialog.qml:648, 712` 同。
   - 行为：skip → 整个文件 continue（该文件的全部工作表都不处理），不是跳过当前表。

11. **全选 vs 筛选**（走查 #26 #34）
   - Pro `pro/qml/PreviewDialog.qml:1031` B { text: "全选" } → root.run("allCheck", {value:true})；`pro/model/preview_settings.py` 里 allCheck 作用于全部分组（不受筛选影响）
   - Pro Max `pro_max/qml/PreviewDataPanel.qml:242` Button { text: "全选" } → root.b.selectAll(true)（同：全体）
   - 走查结论：有筛选框时，用户在筛选结果里点「全选」= 全部（含隐藏行）→ 意外。

## 请给的决策（逐条回：同意 / 改文）

- D1 主按钮 Pro「开始生成」→「开始处理」。Pro Max 空态「③ 开始生成」→「③ 开始处理」。
- D2 Pro 预览主按钮「确定」→「生成图表」（同步改 e2e_pro 的查找文本）。
- D3 Pro Max 文件面板：标题「数据文件」→「输入文件」；「添加」→「添加文件」；「删除」→「移除选中」；Main.qml Action「删除选中」→「移除选中」；空态「选择文件」要不要改「添加文件」。
- D4 主题命名统一为哪个：暗色主题 / 深色界面 / 深色模式？
- D5 Max 一键最大需量加 ToolTip（文本同 Pro 的 hint）：「将分组的当月最大需量（负荷峰值）设为计费容量线」。按钮名本身要不要去 emoji「⚡」？Pro 没有 emoji。
- D6 Max 专业窗口的「忽略负荷负值」等开关怎么补说明（给 exact 文本），是否与 Pro 同文。
- D7 快速模式：确认页「返回预览窗口」隐藏（visible: !quick_mode）还是禁用+tooltip 说明？payload 传 quick_mode 字段做法可否。
- D8 Max 滚轮提示：加在哪个位置（PreviewDialog 底部/图表下），给 exact 文本。
- D9 撤销识别改名：给 exact 文本（Pro/Max 同一套？保留 ↩ 符号吗）与如需的 ToolTip。
- D10 「跳过此文件」文案/提示 exact 文本。
- D11 筛选态下「全选」语义：改行为（只选可见）还是改文案（「全选（全部 N 个）」）还是加提示？给出你推荐的一种并写清理由（要最小改动、不破坏 e2e）。

回得短一点：每条 1-3 句，直接给结论和 exact 文本。
