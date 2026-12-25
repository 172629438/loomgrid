# 走查 60 条 · 第 2 批 + 51 条总台账（2026-12-26）

第 1 批见 `walkthrough-copy-fixes-2026-12-26.md`；本文件 = 第 2 批 + 全量 54 条表的最终结论（每条：已改带证据 / 不改带原因）。
GPT 第 2 批确认：`gpt-a2-walkthrough-copy-2026-12-26.md`。

## 第 2 批 · 已改

| 条 | 问题 | 改动 | 改后 |
|---|---|---|---|
| #53 | Pro 数字输入被 refresh 覆盖 | `pro/qml/PreviewNumber.qml` | `onValueChanged` 只在 `!field.activeFocus` 时 `refresh()`；失焦走既有 `onActiveFocusChanged → commit()` |
| #19 | 转置宽表无示例 | `pro/model/mapping_io.py`（`SAMPLE_SPECS` 加 `wide_transposed` + `build_sample_frame` 分支：时刻列 96 行 + 日期列），`pro/qml/MappingDialog.qml` 转置宽表 RadioButton 旁加「查看示例」 | 生成「示例_转置宽表.xlsx」并可打开 |
| #21 | 可视化选列里没有「清空日期」 | `pro_max/qml/MappingSampleDialog.qml` | 新增按钮「清空日期」→ `root.dateColumn = ""` |
| #40 | 「拉取最新电价」名不符实（只按省名匹配、返回参考表） | `pro_max/qml/strategy/ProvinceStrategyEditDialog.qml` | 改「拉取电价参考」+ ToolTip「联网拉取各省电价参考表（按省名匹配，不区分月份和电压等级）；需手动填写时段配置，不会自动修改当前策略」（GPT A2-4 改文） |
| #39 | 模板按钮没说会整体替换 | `pro/qml/strategy/StrategyManager.qml` | 「经典模板/夏季模板」ToolTip「用「…」模板整体替换当前分组的全部时段（可撤销）」 |
| #25 | 勾选分组行同时 navigate | `pro/qml/PreviewDialog.qml` + `pro_max/qml/PreviewDataPanel.qml` | 去掉 checkbox onClicked 里的 navigate 调用（GPT A2-6） |

## 54 条全量结论（34 属实 + 17 部分属实）

| # | verdict | 结论 |
|---|---|---|
| 01 | 属实 | 不改：长表「列内纵向差分」与宽表「行内横向差分」是两种表型各自的算法，不是同一输入的两种选择；`long_acc` 复选框已有 ToolTip（MappingDialog.qml long_acc）。 |
| 02 | 部分属实 | 不改：列名缺已有「日期无法识别」错误提示，用户可改映射；不会错列出图。 |
| 03 | 部分属实 | 不改：确认窗倍率是「直接覆盖并回写」而非叠乘——既定口径；`ExportConfirmDialog` 的倍率列有当前值可看。 |
| 05 | 属实 | 不改：`marked`（批量标记）与 `checked`（是否生成）是两套状态，设计如此。 |
| 07 | 部分属实 | 不改：未找到漏提交路径（Pro flushEditor / Max forceActiveFocus→onEditingFinished）。 |
| 08 | 属实 | 已随 #29 处理：Max「忽略负荷负值」加 ToolTip（负值=光伏返送）；modeA 默认勾选是既有默认，不换默认。 |
| 09 | 属实 | 不改：`simulated` 是数据层逐月标记；Pro 有窗口级徽标、Max 无——属显示层，暂不加（数据层不动）。 |
| 11 | 属实 | 不改：光伏月自动匹配可手动改回（可逆）；不改匹配语义。 |
| 12 | 部分属实 | 不改：「范围=同资产全部分组」只是界面无说明；可逆。 |
| 15 | 属实 | 已改：Pro Max 按钮「删除」→「移除选中」（连同 #60 一起）；确认框早已写「不会删除磁盘上的源文件」。 |
| 17 | 属实 | 已改（第 1 批）：统一「开始处理」/「生成图表」；Max 空态「③ 开始处理」。 |
| 18 | 属实 | 已改（第 1 批）：「跳过此文件」保留 + ToolTip「跳过此文件中的所有工作表…」（四处）。 |
| 19 | 属实 | 已改（第 2 批）：转置宽表示例。 |
| 20 | 部分属实 | 不改：`MappingSampleDialog` 已有一行提示「选择字段角色后，点击下方表头」。 |
| 21 | 属实 | 已改（第 2 批）：新增「清空日期」。 |
| 22 | 属实 | 已改（第 1 批）：「撤销识别」→「撤销上次映射」+ ToolTip（两端）。 |
| 23 | 部分属实 | 不改：主界面状态已有「阶段 2/4 扫描」「阶段 3/4 预加载」文字。 |
| 25 | 属实 | 已改（第 2 批，GPT A2-6）：取消勾选时 `navigate`：Pro `PreviewDialog.qml` checkbox onClicked 去掉 `root.navigate(row.groupIndex)`；Pro Max `PreviewDataPanel.qml` checkbox onClicked 去掉 `root.b.navigate(...)`。勾选只改选中状态（点分组行/看图表再导航）。 |
| 26 | 属实 | 已改（第 1 批）：筛选生效时全选旁弱提示「含筛选隐藏的分组」；行为不变。 |
| 27 | 属实 | 不改：「按表号」入口+弹窗文案已写「追加」（行为与文案一致）。 |
| 28 | 部分属实 | 已改（第 1 批）：Max 一键最大需量去 ⚡ + ToolTip 同 Pro。 |
| 29 | 属实 | 已改（第 1 批）：Max「忽略负荷负值」加 ToolTip；Pro helpText 两端同文。其余 3 开关无计算消费点，不写说明（见第 1 批台账）。 |
| 30 | 部分属实 | 不走文案：`desensitize` 能力位 False→按钮禁（见 pro-max 收尾台账 C1 结论）。 |
| 31 | 部分属实 | 不改：确认框已写「重新开始文件映射」；`remapRequested` 无接收方是既有事实（不删）。 |
| 32 | 部分属实 | 已改（前轮）：Pro Max 确认页「返回预览窗口」有了 runner 分支（preview↔confirm 循环）。 |
| 33 | 属实 | 已改（第 1 批）：快速模式确认页隐藏「返回预览窗口」（Pro payload.quick_mode / Max ExportBridge.quickMode）。 |
| 34 | 属实 | 已改（第 1 批）：同 #26 提示（Max 端 `ui_state().filterText`）。 |
| 35 | 属实 | 不改：多入口输出目录以「确定生成」时写的 decision 为准（既定）；不改架构。 |
| 36 | 属实 | 不改：正常完成当下 copy 与 open 的目录相等；停留期间被改才不一致（边界场景）。 |
| 37 | 属实 | 不改：点重试即关结果窗；重试弹窗取消后结果窗不回来——记录在案，不改流程。 |
| 38 | 属实 | 不改：保存立即写盘是设计（无草稿态）。 |
| 39 | 属实 | 已改（第 2 批）：模板 ToolTip 写明整体替换。 |
| 40 | 属实 | 已改（第 2 批）：「拉取电价参考」+ ToolTip。 |
| 41 | 属实 | 不改：两套入口路径不同是结构现状（preview 入口/策略入口都通同一 session）。 |
| 42 | 部分属实 | 不走文案：`preview_strategy_manager` 能力位见 C1 结论。 |
| 43 | 属实 | 不改：专业窗口六按钮无依赖/口径说明——按钮本身文案已对应功能；不加长文案。 |
| 44 | 部分属实 | 不改：关闭= set cancel + 作废 token（旧结果被 token 丢弃），只缺 join。 |
| 45 | 部分属实 | 不改：多层级取消语义差异属各对话框自身语义；未见快捷键作用域冲突。 |
| 46 | 属实 | 不改：检查/安装同槽=检查+确认弹窗+安装（行为正确）。 |
| 47 | 属实 | 不改：四个持久化对象范围不同（各自键名不同）。 |
| 49 | 部分属实 | 不改：RunDialogs 被 kind==='preview' 挡为遗留代码（不影响功能）。 |
| 50 | 属实 | 已改（前轮）：Pro 完成页/失败明细/重试。 |
| 51 | 属实 | 已改（前轮）：缩放 1/1.2 + 上下限。 |
| 52 | 属实 | 已改（第 1 批）：Max 预览底部滚轮提示。 |
| 53 | 属实 | 已改（第 2 批）：PreviewNumber 聚焦时不 refresh。 |
| 55 | 部分属实 | 不改：季度按钮是 Q1–Q4 且有 ToolTip 说明月份。 |
| 56 | 部分属实 | 不改：两组动作同一 saveChart，但面板有「导出当前分组」GroupBox 标题。 |
| 57 | 属实 | 不改：两个「导出报告」调同一 showExport("report")，效果相同。 |
| 58 | 部分属实 | 不改：手册/快捷键同一 helpDlg 两套文本（已正确）；TourOverlay 未接产品。 |
| 59 | 属实 | 已改（第 1 批）：两端「深色模式」。 |
| 60 | 属实 | 已改（第 1 批）：两端文件面板统一「输入文件/添加文件/移除选中/清空」。 |

## 验证
（见本轮 commit 与 acceptance-bundle）
