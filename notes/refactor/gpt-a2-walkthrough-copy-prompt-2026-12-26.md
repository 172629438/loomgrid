# LoomGrid 走查文案统一 · 第 2 批确认（短）

第 1 批 D1–D11 已全部按你的同意落地（改动见 notes/refactor/walkthrough-copy-fixes-2026-12-26.md）。
下面是第 2 批我方的处理意向（我自己定的），请逐条 1 句：同意 / 改文。

1. `pro/qml/PreviewNumber.qml`（#53 数字输入被 refresh 打断）：`onValueChanged: refresh()` 改为 ——
   `onValueChanged: { if (!field.activeFocus) refresh() }`（正在输入时不被外部值变化覆盖；失焦时既有 onActiveFocusChanged→commit() 照常提交）。
2. `pro/model/mapping_io.py` 新增示例 kind `wide_transposed`：文件名「示例_转置宽表.xlsx」，
   desc「第一列是时刻 00:00 / 00:15 … 23:45；列名是日期，单元格是功率（kW）」；
   data = 第一列「时刻」96 行 + 两列日期(2026-07-01/02)功率；
   `pro/qml/MappingDialog.qml` 的「转置宽表（日期作为负荷数据列）」RadioButton 旁加「查看示例」按钮（同 wide 的样式），
   tooltip「生成并打开一份「转置宽表」示例：列名是日期，\n第一列是 00:00 / 00:15 … 23:45 这样的时刻」。
   （走查 #19：转置宽表缺示例）
3. `pro_max/qml/MappingSampleDialog.qml`（#21 日期不能清空）：加按钮「清空日期」→ `root.dateColumn = ""`（与现有「清空时间/清空资产」并排）。
4. `pro_max/qml/strategy/ProvinceStrategyEditDialog.qml`（#40 拉取最新电价）：
   按钮文字「拉取最新电价」→「拉取电价参考」；
   ToolTip「联网拉取各省电价参考表（按省名匹配，无月份/电压等级区分）；不自动改当前策略」。
   实际实现是 akshare.energy_province_electricity_price() 拉一张表返回「请根据数据手动填入时段配置」。
5. `pro/qml/strategy/StrategyManager.qml`（#39 模板替换语义）：「经典模板」「夏季模板」各加 ToolTip
   「用「经典」模板整体替换当前分组的全部时段（可撤销）」 / 「用「夏季」模板…」。
6. `#25` 勾选分组行同时 navigate：你建议改还是保留？（现状：Pro `PreviewDialog.qml` 的 checkbox onClicked 里 root.navigate(row.groupIndex)；
   Pro Max `PreviewDataPanel.qml` 的 CheckBox onClicked 里 root.b.navigate(...)。）

只需一行一条回复。
