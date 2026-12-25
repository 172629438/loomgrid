# 走查 60 条 · 剩余 54 条逻辑级复核（2026-12-25）

> 方法：4 个只读 explorer 子代理（walk-a/b/c/d）+ 主代理抽查（`scanningChanged` 无 connect、`__return_to_preview__` 消费者）。
> 范围：60 条里去掉先前已抽核的 04/13/14/16/24/54 → 54 条。
> 判定口径：属实 / 部分属实 / 不属实 / 待补证（「属实」= 走查现象与当前代码一致）。

## 统计

| verdict | 条数 | 编号 |
|---|---:|---|
| 属实 | 34 | 01 05 08 09 11 · 15 17 18 19 21 22 25 26 27 29 · 33 34 35 36 37 38 39 40 41 43 · 46 47 50 51 52 53 57 59 60 |
| 部分属实 | 17 | 02 03 07 12 · 20 23 28 · 30 31 32 42 · 44 45 49 55 56 58 |
| 不属实 | 3 | 06、10、48 |
| 待补证 | 0 | — |

> 不属实三条：**06**（同名文件后端有 `_reserve_output_path` `O_CREAT|O_EXCL` → `_1/_2` 顺延，不会覆盖）、**10**（Pro Max 切场景/引擎/月份/需量都会 recalculate 且清空旧结果；未见错配路径）、**48**（四个 `switch (win.documentAction)` 分支齐全）。

## 01–12（walk-a）

| # | verdict | 证据 | 说明 |
|---|---|---|---|
| 01 | 属实 | `pro/model/mapping.py:18-22, 212-213`；`core/ingest.py:1296, 1445` | 两条示数路径并存（长表纵向差分 vs 宽表横向差分，两个不同函数）、无说明，误选按宽表处理 |
| 02 | 部分属实 | `pro_max/pipeline/runner.py:140-141, 133-134`；`pro_max/plot/ultra_ingest.py:364-365` | 复用按列名；列名缺 → 日期 error / 负荷列静默 return、报「日期无法识别」，但不会错列出图 |
| 03 | 部分属实 | `pro/model/export_confirm.py:451, 184-188`；`pro_max/dialog_sessions.py:303` | 确认窗口倍率=直接覆盖并回写，非叠乘；「仅覆盖导出显示」不成立；文案没提覆盖预览专属 |
| 05 | 属实 | `pro/model/export_confirm.py:46-47, 425-426, 437`；`pro_max/dialog_sessions.py:284-305, 331-339` | `checked` 与 `marked` 两套状态独立，批量只作用 marked |
| 06 | **不属实** | `plotting/curves.py:436-456`（`_reserve_output_path` O_CREAT\|O_EXCL → _1/_2） | 后端有拦截，不会覆盖；确认表有「同名，将自动加序号」 |
| 07 | 部分属实 | `pro/qml/ExportConfirmDialog.qml:156-166`；`pro_max/qml/ExportConfirmDialog.qml:531-534` | 多提交路径属实；但确定前 Pro flushEditor、Max forceActiveFocus→onEditingFinished，未找到漏提交 |
| 08 | 属实 | `core/spaces.py:118-119`（np.maximum 置零）；`pro_max/qml/ProfessionalWindow.qml:685-696` | 口径=置零；Pro 有帮助、Max 界面无解释且 modeA 默认勾选 |
| 09 | 属实 | `pro/model/professional_simulation.py:264-266, 285`；`pro_max/qml` 无 simulated | 逐月 simulated 标记只在数据层；Pro 仅窗口级徽标、Max 界面无任何标识 |
| 10 | **不属实** | `pro_max/bridge/professional.py:344-348, 762-764, 773-776, 715-718`；`professional/model.py:1094-1113` | 切场景/引擎/月份/需量都 recalculate 且清空旧结果，无错配路径 |
| 11 | 属实 | `pro_max/analysis/pv_month_match.py:91-102`（auto_match clear）、`6-16`（年份忽略） | 自动匹配覆盖手工；跨年同月按数字；一光伏月可被多月重复匹配 |
| 12 | 部分属实 | `pro_max/bridge/preview.py:1259, 1261-1268`；`preview_model.py:1175-1179` | 范围=同资产全部分组；可逆；专业分析拿 same cleaned；只是界面无说明 |

## 15–29（walk-b）

| # | verdict | 证据 | 说明 |
|---|---|---|---|
| 15 | 属实 | `pro_max/qml/FilePanel.qml:136-138`；`pro_max/bridge/app.py:850-854` | 按钮叫「删除」；但确认框写明「不会删除磁盘上的源文件」 |
| 17 | 属实 | `pro/qml/Main.qml:233-238`；`pro_max/qml/FilePanel.qml:473-476`；`pro_max/qml/PreviewDialog.qml:502-512` | 开始生成/开始处理/生成图表 三套文案 |
| 18 | 属实 | `pro/qml/MappingDialog.qml:495-500`；`pro_max/qml/MappingDialog.qml:647-650`；runner `skip → continue` | 「跳过此文件」=整文件 continue（同文件其他表一起丢） |
| 19 | 属实 | `pro/qml/MappingDialog.qml:606-623, 673-691, 727-744`；`mapping_io.py:17-39` | 只有 long/wide/accumulated 三种示例，转置宽表没有 |
| 20 | 部分属实 | `pro_max/qml/MappingSampleDialog.qml:157-187` + `241-254` 有提示「选择字段角色后，点击下方表头」 | 两阶段属实，但有一行提示（不显眼） |
| 21 | 属实 | `MappingSampleDialog.qml:230-238, 204-210`（无「清空日期」） | 时间/资产/负荷能清，日期不能 |
| 22 | 属实 | `pro/qml/MappingDialog.qml:1296-1323`；`pro/model/mapping.py:190-203`；`pro_max/dialog_sessions.py:911-923` | 「撤销识别」实为 pre_auto 快照，也可撤「上次配置」/可视化选列 |
| 23 | 部分属实 | `pro/bridge/app.py:502-514`；`pro_max/bridge/app.py:42-51`；`pro/qml/Main.qml:181-186` | 主界面状态已有「阶段 2/4 扫描」「阶段 3/4 预加载」文字；摘要仍在预览里 |
| 25 | 属实 | `pro/qml/PreviewDialog.qml:918-928`；`pro_max/qml/PreviewDataPanel.qml:148-164` | 勾选分组行同时 navigate |
| 26 | 属实 | `pro/model/preview_settings.py:265-275`；`pro_max/preview_model.py:299-304` | 全选=全体（与 filter 无关） |
| 27 | 属实 | `pro_max/qml/PreviewDataPanel.qml:265-270`；`PreviewPopups.qml:322, 372-376`；`preview_model.py:359-370` | 行为追加、弹窗文案写了「追加」，入口按钮只有「按表号」 |
| 28 | 部分属实 | Pro `PreviewDialog.qml:1443-1450` 有 hint；Max `PreviewStrategyPanel.qml:432-472` 无任何说明 | 只在 Max 侧成立 |
| 29 | 属实 | `plotting/curves.py:242-251`（只 scatter）；`ProfessionalWindow.qml:178-193 / 685-696` | 三类开关（仅显示标记/计算忽略）文案没区分 |

## 30–43（walk-c）

| # | verdict | 证据 | 说明 |
|---|---|---|---|
| 30 | 部分属实 | `pro_max/qml/PreviewChart.qml:229-235`；`preview.py:363-365`；`preview_services.py:33,62` | 无提示；但 `preview_desensitize` 未注册→capabilities.desensitize False→按钮禁用 |
| 31 | 部分属实 | `pro_max/qml/PreviewChart.qml:128-140`；`preview.py:1901-1905` | 确认框只说「重新开始文件映射」；`remapRequested` 无接收方→去留无法判 |
| 32 | 部分属实 | `pro/model/export_confirm.py:565-570`；`pro/pipeline/runner.py:339-349`；**`pro_max/bridge/app.py:1313` 加 `__return_to_preview__`，pro_max/pipeline/runner 不认** | Pro：返回预览=丢弃确认窗口改动（只回传高亮）；**Pro Max：确认页「返回预览窗口」实际不返回预览** |
| 33 | 属实 | `pro/qml/Main.qml:245-249`；`pro/pipeline/runner.py:278-286, 340-349`；`pro_max/bridge/app.py:1366-1370` | 快速模式确认页仍有「返回预览窗口」；Pro 回到循环顶又跳过预览，Max 不认该键 |
| 34 | 属实 | `pro/model/export_confirm.py:293-303, 494-513`；`pro_max/dialog_sessions.py:226-238` | 筛选下全选/反选作用全量（含隐藏）；重置后行从列表消失 |
| 35 | 属实 | `pro/bridge/preview.py:1501-1502`；`runner.py:419-420`；`pro_max/qml/FilePanel.qml:148-168` 等 | 多入口（Pro 2、Max 3）；最终以「确定生成」时写的 decision 为准；Pro「返回预览」会丢确认页目录改动 |
| 36 | 属实 | `pro_max/qml/WorkbenchDialogs.qml:570-578`；`app.py:940-941, 1697` | 复制取 result.output_dir、打开取 `_output_dir`；正常完成当下相等，停留期间被改则不一致 |
| 37 | 属实 | `WorkbenchDialogs.qml:592-604, 619-629`；`165-168` | 点重试即关 resultDlg；在重试弹窗取消→结果窗口不回来 |
| 38 | 属实 | `StrategyManager.qml:1644-1647, 729-731, 419-420`；`pro/bridge/strategy.py:275-310` | 保存立即写盘，关闭/取消不撤销 |
| 39 | 属实 | `StrategyManager.qml:1581-1597`；`pro/model/strategy.py:446-464, 105-153`；`pro_max/model/strategy.py:450-505, 585-619` | 模板=整体替换（可撤销）；校验有月份重叠/时段重叠，缺「缺失时段」检查 |
| 40 | 属实 | `ProvinceStrategyEditDialog.qml:555-565`；`strategy_bridge.py:50-90, 203-219` | fetchPrice 只接受省名、按省前两字匹配、无月份/电压/用户类别 |
| 41 | 属实 | `pro_max/qml/PreviewDialog.qml:269-294`；`PreviewStrategyPanel.qml:239-247`；`preview.py:518-523, 1773-1791` | 两套入口、路径不同；「专业模式」按钮当前 disabled（capabilities） |
| 42 | 部分属实 | `pro_max/qml/PreviewDialog.qml:296-300, 527-531`；`PreviewStrategyPanel.qml:229-237`；`preview.py:1771-1809` | 两入口属实；`preview_strategy_manager` 未注册→「管理策略」禁用；同步性无法证实 |
| 43 | 属实 | `pro_max/qml/ProfessionalWindow.qml:613-624, 1550-1584, 1606-1610, 1112-1125` | 六个按钮名对上、MILP 两处名称差字；无依赖/口径说明 |

## 44–60（walk-d）

| # | verdict | 证据 | 说明 |
|---|---|---|---|
| 44 | 部分属实 | `ProfessionalWindow.qml:1726-1731, 1770-1774, 128-130`；`pro_max/bridge/professional.py:608-614, 413-414` | 关闭会 set cancel + 作废 token + 释放 busy，旧结果被 token 丢弃；但只标记取消、无 join |
| 45 | 部分属实 | `pro/qml/Main.qml:239-243`；`MappingDialog.qml:1336-1361`；`pro_max/qml/Main.qml:309-314, 42-43` | 多层级取消语义差异属实；未发现快捷键作用域冲突（各 Escape 有 enabled/modalOpen 门控） |
| 46 | 属实 | `pro_max/qml/Main.qml:491-495`；`FilePanel.qml:456-461`；`app.py:2097-2127` | 检查/安装同槽；实为检查+确认弹窗+安装 |
| 47 | 属实 | `pro_max/qml/Main.qml:213-219, 431-435`；`PreviewOutputPanel.qml:108-121`；`strategy/StrategyManager.qml:271-294` | 四个持久化对象范围不同 |
| 48 | **不属实** | `pro_max/qml/Main.qml:342-358`（四分支 switch），`72-95` | 配置导入导出分支齐全 |
| 49 | 部分属实 | `pro_max/qml/Main.qml:896-916, 177-183`；`pro_max/bridge/app.py:1405-1413` | 两套对话框并存但只有一套可达（RunDialogs 被 kind==='preview' 挡）→ 遗留代码 |
| 50 | 属实 | `pro/qml/Main.qml` 全 285 行无结果页；`pro/bridge/main_window.py:729-796` | Pro 没有完成页/失败明细/重试；`MainNoticeQueue.qml` 无引用 |
| 51 | 属实 | `pro/qml/PreviewDialog.qml:2098-2106, 254-267`；`pro_max/qml/PreviewChart.qml:180-196, 27-39` | 乘性 1.2×0.8=0.96，越缩越小；Pro 无上下限 |
| 52 | 属实 | `pro_max/qml/PreviewChart.qml:325-338, 340-353` | 无修饰笔滚轮=切图；Query 无「滚轮」提示 |
| 53 | 属实 | `pro/qml/PreviewNumber.qml:74, 128-133, 166, 180` | 值变化 refresh 会覆盖输入、步长 1、失焦提交 |
| 55 | 部分属实 | `StrategyManager.qml:1026-1045, 1051-1073` | 季度按钮是 Q1–Q4 且有 ToolTip 说明月份，不是只有「Q」 |
| 56 | 部分属实 | `PreviewChart.qml:559-599`；`PreviewOutputPanel.qml:309-383` | 两组动作同一个 saveChart，但面板有 GroupBox 标题「导出当前分组」 |
| 57 | 属实 | `ProfessionalWindow.qml:1186-1194, 1762-1768, 105-120` | 两个「导出报告」调同一个 showExport("report") |
| 58 | 部分属实 | `WorkbenchDialogs.qml:63-82, 84-111, 134-137`；`TourOverlay.qml:112-132`（未接产品） | 手册/快捷键是同一 helpDlg 两套文本；TourOverlay 未接入；未见导览不一致 |
| 59 | 属实 | `MainMenuBar.qml:84-92`；`PreviewDialog.qml:1812-1822`；`pro_max/qml/Main.qml:236-244` | 暗色主题 vs 暗色图表背景；Max 有独立说明，Pro 没有 |
| 60 | 属实 | `pro/qml/FileListPanel.qml:198-209`；`pro_max/qml/FilePanel.qml:129-137, 236-238` | 核心操作文案不一致 |

## 值得优先修（本轮复核捞出来的真问题）

1. **Pro Max 确认页「返回预览窗口」不返回**（#32）：`pro_max/bridge/app.py:1313` 加了 `__return_to_preview__`，但 `pro_max/pipeline/runner.py` 没有分支认它 → 直接继续生成。Pro 有（`pro/pipeline/runner.py:340`）。
2. **Pro Max 能力按钮普遍 disabled**：`pro_max/app.py:48` `AppBridge()` 未传 services → `preview.py:331-366` capabilities 全 False（clean/demand/professional/strategyManager/desensitize…）。与「analysis 层未接线」同源。
3. **Pro 缺完成页/失败明细/重试**（#50）：`MainNoticeQueue.qml` 无引用、`generationDialogRequested` 无 QML 连接。
4. **缩放 1.2×0.8 越缩越小**（#51），Pro 无上下限。
5. **切年丢配置**（P1 #03）等 11–14 的 P1 详见 `verify-11-14-p1.md`。
