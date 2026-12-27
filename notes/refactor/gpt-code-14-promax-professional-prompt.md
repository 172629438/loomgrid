# LoomGrid UI 重构 · 批 8：Pro Max「专业分析」窗口（完整代码）

你是 LoomGrid Pro Max（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
设计系统、Pro Max 主窗、映射窗、确认窗、欢迎层已按《LoomGrid Fluent Workspace 1.0》重构完。
现在由你**重写 `pro_max/qml/ProfessionalWindow.qml`**（完整文件，不是 diff），落实设计规范 C13（Pro Max 专业分析）。

## 设计规范（C13 全文）


## C13. 图 16：Pro Max 专业分析

这是整个产品业务最复杂的窗口，需要进行真正的信息架构重构，而不是简单修改参数排列。

### ① 当前问题

1. 顶部同时展示标题、引擎、场景、状态、额定功率、经济概览和多条红色错误，正常信息与异常信息混在一起。
2. 左侧五个小按钮代表完整业务阶段，但下方又有光伏、运行参数、月份等长表单，导航与内容没有分清。
3. 配置容量、目标天数、MILP、预测、MPC、单柜参数、导出等操作散落，缺乏稳定的工作中心。

### ② 新布局：业务导航 + 参数检查器 + 主结果画布

推荐客户区：**1500×920**

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ 专业分析  /  A厂电表                            引擎 [专业 ▾] 场景 [原始 ▾]│
├────────────────────────────────────────────────────────────────────────────┤
│ 导入数据      负荷分析      容量配置      经济测算      报告                │
│               ━━━━━━━                                      [一键全流程]  │
├────────────────────────────────────────────────────────────────────────────┤
│ ⚠ 当前数据只有 3 天，容量推荐的统计可靠性有限。    另有 2 项提示   查看详情│
├───────────────────────┬────────────────────────────────────────────────────┤
│ 分析参数              │                                                    │
│                       │ 月度汇总        每日详情        月度评估             │
│ 运行参数              │ ━━━━━━━                                            │
│ 额定功率   [100 kW]   │                                                    │
│                       │ 月度充放电空间                                      │
│ 充放时段              │                                                    │
│ 地区       [未选择 ▾] │ 月份      容量线(kW)     月最小值(kWh)     状态    │
│ 策略       [请选择 ▾] │ 2026-07         0.00              —        待配置    │
│                       │                                                    │
│ ▸ 光伏模拟            │                                                    │
│ ▸ 测算月份            │                                                    │
│ ▸ 数据处理            ├────────────────────────────────────────────────────┤
│ ▸ 高级参数            │ 容量规划                                           │
│                       │                                                    │
│                       │ 规划模式 [两充两放 ▾]        评估策略 [最小可行 ▾] │
│                       │ 目标天数 [330]              [计算配置容量]         │
│                       │                                                    │
│                       │ 实际数据 3 天   等效分析 2 天   满足天数 —          │
│                       ├────────────────────────────────────────────────────┤
│                       │ 推荐配置      — 台         — kW         — kWh       │
├───────────────────────┴────────────────────────────────────────────────────┤
│ 待配置充放时段                       更多工具 ▾   导出 CSV   导出报告   关闭│
└────────────────────────────────────────────────────────────────────────────┘
```

### 业务导航必须是真正的五个工作视图

| 业务页签 | 中间主内容 | 左侧参数 |
|---|---|---|
| 导入数据 | 数据来源、数据覆盖、结构检查 | 数据选择、导入参数 |
| 负荷分析 | 月度汇总、每日详情、月度评估 | 功率、时段、数据处理 |
| 容量配置 | 容量规划、满足天数、设备配置 | 规划模式、效率、设备参数 |
| 经济测算 | 经济结果、成本收益、原有相关表格 | 电价、项目参数 |
| 报告 | 结果汇总、报告内容与导出 | 报告范围、输出配置 |

不改变工程算法，只改变参数和结果所在的工作视图。

负荷分析页可保留紧凑的容量规划摘要，完整参数进入「容量配置」页，避免每个页面都铺满所有内容。

### ③ 关键尺寸

| 区域 | 尺寸 |
|---|---:|
| 对象上下文栏 | 52 |
| 业务导航 | 44 |
| 警告提示 | 40–64 |
| 左侧参数面板 | 300–340 |
| 右侧结果区域 | 自适应 |
| 次级页签 | 38 |
| 信息摘要 | 84–108 |
| 底部命令栏 | 48–56 |

左侧参数区采用折叠分组，而不是一系列有大背景的卡片。

```text
▾ 运行参数
▾ 充放时段
▸ 光伏模拟
▸ 测算月份
▸ 高级参数
```

激活的参数组保持展开，低频参数组默认折叠。

### 光伏模拟组

保留截图中的：

- 装机容量 kWp。
- 城市。
- 系统效率。
- KLEIN 晴空指数或原有其他方法。
- 应用光伏并重算。
- 导入光伏数据。
- 纯光伏模式说明。
- 光伏返送详情、返送对话框。

建议布局：

```text
▾ 光伏模拟

装机容量        [           0.00 kWp]
城市            [杭州            ▾]
系统效率        [            80.0 %]
模拟方式        [KLEIN 晴空指数   ▾]

导入光伏数据...
[应用光伏并重算]

返送详情...    返送设置...
```

### 容量配置页

```text
容量规划
  规划模式
  评估策略
  目标天数
  实际/等效分析天数

计算方法
  标准计算
  MILP 精准
  预测
  MPC

设备参数
  配置容量
  单柜功率
  单柜容量
  DOD
  系统效率

结果
  系统功率
  系统容量
  单柜数量
  满足天数
  其他原有经济和工程指标
```

MILP、预测、MPC 不是普普通通的三个小按钮，应归入「计算方法」区域，保留各自原入口、参数和工作流。

### ④ 状态设计：必须重新处理顶部红字

当前图 16 中的多条提示应分成三个级别。

| 当前内容 | 新级别 | 新表现 |
|---|---|---|
| 只有 3 天数据，推荐不可靠 | 警告 | 黄色提示条，强调可靠性限制 |
| 当前月份未配置策略 | 业务阻塞或局部提醒 | 对依赖该策略的计算显示配置入口 |
| SOC 容量评估服务未接入 | 功能状态 | 对应功能内说明，静态容量评估仍可用 |
| 经济概览等待计算 | 正常状态 | 经济测算页显示「待计算」 |
| 月最小值无法取得 | 未计算 | 显示 `—`，附原因 |

推荐顶部：

```text
⚠ 当前仅有 3 天负荷数据，容量推荐结果的统计可靠性有限。
  建议使用不少于 30 天的数据。               查看其他 2 项提示
```

具体建议天数沿用当前业务规则，不由 UI 另定计算标准。

右侧出错区域：

```text
当前月份尚未配置充放时段。

[选择策略]    管理时段策略...
```

不能因为一个可选引擎不可用，就让整个专业分析窗口看起来像系统崩溃。

### ⑤ 功能归位

| 现有功能 | 新位置 |
|---|---|
| 分析引擎 | 顶部上下文栏 |
| 场景选择、恢复原始 | 顶部上下文栏 |
| 导入、分析、配置、经济、报告 | 业务导航 |
| 一键全流程 | 业务导航右侧 |
| 运行参数 | 左侧运行参数组 |
| 光伏模拟 | 左侧光伏模拟组 |
| 测算月份、全选 | 左侧测算月份组 |
| 月度汇总、每日详情、月度评估 | 负荷分析页 |
| 储能容量规划 | 容量配置页及分析摘要 |
| MILP 精准、预测、MPC | 计算方法组 |
| 光伏返送详情 | 光伏模拟组、更多工具 |
| 光伏返送对话框 | 光伏模拟组 |
| 专业模式选择 | 容量配置 → 模式设置 |
| 导入电价 | 经济测算 |
| 导出 CSV | 底部及报告页 |
| 导出报告 | 底部及报告页 |
| 关闭 | 底部右侧 |

窗口缩小时，参数检查器允许折叠为「参数」按钮，主结果表优先获得可用空间。

---


---

## 已落地的 theme token（`theme.*` 可用；`skin.*` 别名也还在）

- 颜色：`bg surface surfaceRaised surfaceSubtle surfaceInput surfaceHover surfacePressed border borderSubtle borderStrong
  textPrimary textSecondary textTertiary textDisabled accent accentHover accentPressed onAccent selection selectionHover
  selectionInactive focus disabledBg danger dangerBg dangerFill onDanger warn warnBg ok okBg info infoBg transparent`
- 字阶：`fDisplay fPageTitle fDialogTitle fSectionTitle fBody fBodyStrong fControl fTable fTableHeader fCaption fMetric fMono fStatus`
- 间距 `sp1..sp7`；圆角 `radiusWork radiusCtl radiusMenu radiusPanel`；度量 `controlHeight 32 primaryHeight 36 rowHeight 32 toolbarHeight 44 menuBarHeight 30 statusBarHeight 26 tabHeight 38 inputHeight 32 compact`
- 旧名仍有。`skin.*`（AppBridge.skin）有 `bg0 bg1 bg2 text0 text1 accent line0 danger fsBody fsSmall radMd accentWarm` 等。

## 现有源码：pro_max/qml/ProfessionalWindow.qml（2037 行）

```qml

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "auxiliary" as Aux

ApplicationWindow {
    id: win

    required property var bridge
    required property var skin

    readonly property var s: bridge ? bridge.state : ({})
    readonly property var p: s.options || ({})
    readonly property var svc: s.services || ({})
    readonly property var steps: s.steps || ({})
    readonly property var summary: s.summary || ({})
    readonly property var scale: s.scale || ({})

    readonly property bool ready: !!s.options
    readonly property bool professional: p.engine !== "basic"

    property var lastResult: ({})
    property string exportKind: "space"

    property string transientMessage: ""
    property bool transientError: false

    title: "专业分析 · 模式" + (p.mode || "")
           + " · " + (s.asset || "LoomGrid Pro Max")

    width: 1260
    height: 850

    minimumWidth: 950
    minimumHeight: 560

    visible: false

    color: skin.bg0

    palette.window: skin.bg0
    palette.windowText: skin.text0
    palette.text: skin.text0
    palette.buttonText: skin.text0
    palette.button: skin.bg2
    palette.base: skin.bg1
    palette.highlight: skin.accent

    font.pixelSize: skin.fsBody

    function number(value, digits) {
        if (value === undefined || value === null)
            return "--"

        let numeric = Number(value)

        return isFinite(numeric)
                ? numeric.toFixed(digits)
                : "--"
    }

    function setParam(name, value) {
        bridge.setParameter(name, value)
    }

    function serviceAvailable(name) {
        let actions = svc.actions || []

        return actions.indexOf(name) >= 0
               || ["stress", "settlement", "heatmap"].indexOf(name) >= 0
    }

    function run(name) {
        bridge.runAction(name, {})
    }

    function toggleMonth(month, checked) {
        let values = (s.selectedMonths || []).slice()
        let index = values.indexOf(month)

        if (checked && index < 0)
            values.push(month)

        if (!checked && index >= 0)
            values.splice(index, 1)

        bridge.setMonths(values)
    }

    function doStep(key) {
        if (key === "import")
            bridge.reload()
        else if (key === "analyze")
            bridge.recalculate()
        else if (key === "config")
            bridge.calculateCapacity()
        else if (key === "econ")
            bridge.updateEconomics()
        else if (key === "report")
            chapterDialog.open()
    }

    function showExport(kind) {
        exportKind = kind

        if (kind === "space") {
            saveDialog.title = "导出月度充放电空间"
            saveDialog.nameFilters = ["CSV 文件 (*.csv)"]
            saveDialog.defaultSuffix = "csv"
        } else if (kind === "proposal") {
            saveDialog.title = "导出方案建议书"
            saveDialog.nameFilters = ["HTML 文件 (*.html)"]
            saveDialog.defaultSuffix = "html"
        } else {
            saveDialog.title = "导出专业分析报告"
            saveDialog.nameFilters = [
                "CSV 文件 (*.csv)",
                "Excel 文件 (*.xlsx)"
            ]
            saveDialog.defaultSuffix = "csv"
        }

        saveDialog.open()
    }

    onClosing: function(close) {
        bridge.closeWorkspace()
    }

    Connections {
        target: win.bridge

        function onOpenRequested() {
            win.show()
            win.raise()
            win.requestActivate()
        }

        function onResultReady(result) {
            win.lastResult = result
            resultDialog.open()
        }

        function onMessage(kind, text) {
            win.transientMessage = text
            win.transientError = kind === "error" || kind === "warning"
            messageTimer.restart()
        }
    }

    Timer {
        id: messageTimer

        interval: 6000

        onTriggered: {
            win.transientMessage = ""
            win.transientError = false
        }
    }

    Shortcut {
        sequence: "Ctrl+2"
        enabled: win.ready && !bridge.busy
        onActivated: bridge.recalculate()
    }

    Shortcut {
        sequence: "Ctrl+3"
        enabled: win.ready && !bridge.busy
        onActivated: bridge.calculateCapacity()
    }

    Shortcut {
        sequence: "Ctrl+4"
        enabled: win.ready && !bridge.busy && !!win.svc.economics
        onActivated: bridge.updateEconomics()
    }

    Shortcut {
        sequence: "Ctrl+Return"
        enabled: win.ready && !bridge.busy && !!win.svc.economics
        onActivated: bridge.runFullFlow()
    }

    component Caption: Label {
        color: win.skin.text1
        font.pixelSize: win.skin.fsSmall
        verticalAlignment: Text.AlignVCenter
    }

    component Heading: Label {
        color: win.skin.text0
        font.pixelSize: win.skin.fsBody
        font.bold: true
    }

    component Card: Rectangle {
        color: win.skin.bg1
        border.color: win.skin.line0
        border.width: 1
        radius: win.skin.radMd
    }

    component ActionButton: Button {
        property bool primary: false

        implicitHeight: 34

        contentItem: Text {
            text: parent.text

            color: parent.enabled
                   ? (parent.primary ? win.skin.bg0 : win.skin.text0)
                   : win.skin.text1

            opacity: parent.enabled ? 1 : 0.6

            font.pixelSize: win.skin.fsBody
            font.bold: parent.primary

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
        }

        background: Rectangle {
            radius: win.skin.radMd

            color: parent.primary
                   ? (parent.down
                      ? Qt.darker(win.skin.accent, 1.15)
                      : win.skin.accent)
                   : (parent.hovered
                      ? Qt.alpha(win.skin.accent, 0.12)
                      : win.skin.bg2)

            border.color: parent.hovered
                          ? win.skin.accent
                          : win.skin.line0

            opacity: parent.enabled ? 1 : 0.65
        }
    }

    component NumericField: TextField {
        id: numeric

        required property string param

        property real currentValue: 0
        property real lower: 0
        property real upper: 1000000000
        property int decimals: 2

        implicitWidth: 112
        implicitHeight: 34

        color: win.skin.text0
        horizontalAlignment: TextInput.AlignRight
        selectByMouse: true

        validator: DoubleValidator {
            bottom: numeric.lower
            top: numeric.upper
            decimals: numeric.decimals
            notation: DoubleValidator.StandardNotation
            locale: "C"
        }

        background: Rectangle {
            radius: win.skin.radMd
            color: win.skin.bg2

            border.color: numeric.activeFocus
                          ? win.skin.accent
                          : win.skin.line0
        }

        Binding {
            target: numeric
            property: "text"
            when: !numeric.activeFocus

            value: Number(
                numeric.currentValue || 0
            ).toFixed(numeric.decimals)

            restoreMode: Binding.RestoreNone
        }

        onEditingFinished: {
            if (!acceptableInput || text.trim() === "") {
                text = currentValue.toFixed(decimals)
                return
            }

            let value = Number(text)

            if (isFinite(value))
                win.setParam(param, value)
        }
    }

    component PanelHeader: Button {
        id: panelHeader

        required property string panelName
        property bool expanded: true

        Layout.fillWidth: true

        implicitHeight: 35

        contentItem: Text {
            leftPadding: 8

            text: (panelHeader.expanded ? "▾  " : "▸  ")
                  + panelHeader.text

            color: win.skin.accent

            font.bold: true
            font.pixelSize: win.skin.fsBody

            verticalAlignment: Text.AlignVCenter
        }

        background: Rectangle {
            radius: win.skin.radMd
            color: win.skin.bg2
            border.color: win.skin.line0
        }

        onClicked: {
            expanded = !expanded
            win.bridge.savePanel(panelName, expanded)
        }
    }

    component ToolAction: ActionButton {
        required property string actionName

        property bool needsProfessional: false

        Layout.fillWidth: true

        enabled: win.ready
                 && !win.bridge.busy
                 && (!needsProfessional || win.professional)
                 && win.serviceAvailable(actionName)

        onClicked: win.run(actionName)

        ToolTip.visible: hovered && !enabled

        ToolTip.text: needsProfessional && !win.professional
                      ? "此功能需要专业引擎"
                      : "当前分析服务尚未接入或不可用"
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16

        spacing: 10

        // ───────────────────────── Dashboard ─────────────────────────

        Card {
            Layout.fillWidth: true

            implicitHeight: dashboard.implicitHeight + 24

            ColumnLayout {
                id: dashboard

                anchors.fill: parent
                anchors.margins: 12

                spacing: 7

                RowLayout {
                    Layout.fillWidth: true

                    Heading {
                        Layout.fillWidth: true

                        text: "专业分析  /  "
                              + (win.s.asset || "正在加载")
                              + "  ·  模式"
                              + (win.p.mode || "--")
                              + "  ·  "
                              + (win.s.province || "未选择省份")

                        color: win.skin.accent
                        font.pixelSize: win.skin.fsBody + 3

                        elide: Text.ElideRight
                    }

                    Caption {
                        text: "分析引擎"
                    }

                    ComboBox {
                        id: engineCombo

                        model: ["基础", "专业"]

                        currentIndex: win.p.engine === "basic" ? 0 : 1

                        enabled: win.ready && !bridge.busy

                        onActivated: {
                            bridge.switchEngine(
                                currentIndex === 0
                                ? "basic"
                                : "professional"
                            )
                        }
                    }

                    Caption {
                        text: "场景"
                    }

                    ComboBox {
                        Layout.preferredWidth: 150

                        model: win.s.scenarios || ["原始数据"]

                        currentIndex: Math.max(
                            0,
                            (win.s.scenarios || []).indexOf(
                                win.s.scenario
                            )
                        )

                        enabled: win.ready && !bridge.busy

                        onActivated: bridge.switchScenario(currentText)
                    }

                    ActionButton {
                        text: "恢复原始"

                        enabled: win.ready
                                 && !bridge.busy
                                 && win.s.scenario !== "原始数据"

                        onClicked: bridge.switchScenario("原始数据")
                    }
                }

                RowLayout {
                    Layout.fillWidth: true

                    Caption {
                        Layout.fillWidth: true

                        text: "实际数据 "
                              + (win.s.availableDays || 0)
                              + " 天  |  日均充电 "
                              + win.number(win.summary.average_charge, 0)
                              + " kWh  |  日均放电 "
                              + win.number(win.summary.average_discharge, 0)
                              + " kWh"
                    }

                    Heading {
                        text: "额定功率 "
                              + win.number(win.s.effectiveRatedPower, 1)
                              + " kW  |  容量线 "
                              + win.number(win.s.capacityLine, 2)
                              + " kW"
                    }
                }

                Label {
                    Layout.fillWidth: true

                    text: win.s.economicText || "经济概览：等待计算"
                    color: win.skin.accent

                    font.pixelSize: win.skin.fsSmall
                    wrapMode: Text.Wrap
                }

                Label {
                    Layout.fillWidth: true

                    visible: (win.s.warnings || []).length > 0

                    text: (win.s.warnings || []).join("  |  ")

                    color: win.skin.danger

                    font.pixelSize: win.skin.fsSmall

                    maximumLineCount: 3
                    wrapMode: Text.Wrap
                    elide: Text.ElideRight
                }
            }
        }

        // ──────────────────────── 主工作区 ───────────────────────────

        SplitView {
            id: splitter

            Layout.fillWidth: true
            Layout.fillHeight: true

            orientation: Qt.Horizontal

            handle: Rectangle {
                implicitWidth: 9
                color: "transparent"

                Rectangle {
                    anchors.centerIn: parent

                    width: 1
                    height: parent.height
                    color: win.skin.line0
                }
            }

            // ───────────────── 左栏 ─────────────────

            Card {
                SplitView.preferredWidth: 292
                SplitView.minimumWidth: 252
                SplitView.maximumWidth: 420

                ScrollView {
                    id: leftScroll

                    anchors.fill: parent
                    anchors.margins: 10

                    clip: true

                    contentWidth: availableWidth

                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                    ColumnLayout {
                        width: leftScroll.availableWidth

                        spacing: 9

                        RowLayout {
                            Layout.fillWidth: true

                            spacing: 3

                            Repeater {
                                model: [
                                    { key: "import", label: "导入" },
                                    { key: "analyze", label: "分析" },
                                    { key: "config", label: "配置" },
                                    { key: "econ", label: "经济" },
                                    { key: "report", label: "报告" }
                                ]

                                delegate: Button {
                                    required property var modelData

                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1

                                    implicitHeight: 34

                                    enabled: !bridge.busy
                                             && (modelData.key !== "econ"
                                                 || !!win.svc.economics)

                                    contentItem: Text {
                                        text: modelData.label

                                        font.pixelSize: win.skin.fsSmall
                                        font.bold: true

                                        color: win.steps[modelData.key]
                                               ? win.skin.accent
                                               : win.skin.text1

                                        horizontalAlignment: Text.AlignHCenter
                                        verticalAlignment: Text.AlignVCenter
                                    }

                                    background: Rectangle {
                                        radius: win.skin.radMd

                                        color: win.steps[modelData.key]
                                               ? Qt.alpha(win.skin.accent, 0.13)
                                               : win.skin.bg2

                                        border.color: win.skin.line0
                                    }

                                    onClicked: win.doStep(modelData.key)
                                }
                            }
                        }

                        ActionButton {
                            Layout.fillWidth: true

                            text: "一键全流程"
                            primary: true

                            enabled: win.ready
                                     && !bridge.busy
                                     && !!win.svc.economics

                            onClicked: bridge.runFullFlow()
                        }

                        Label {
                            Layout.fillWidth: true

                            text: {
                                if (win.p.mode === "A")
                                    return "需量管理：利用容量线下空间充电，峰时放电。"

                                if (win.p.mode === "B")
                                    return "纯光伏：储存光伏返送电量，提高自发自用率。"

                                return "光伏+峰谷：光伏充电与谷电充电结合，峰时放电。"
                            }

                            color: win.skin.text1
                            wrapMode: Text.Wrap

                            font.pixelSize: win.skin.fsSmall
                        }

                        ColumnLayout {
                            Layout.fillWidth: true

                            enabled: win.ready && !bridge.busy

                            spacing: 8

                            Heading {
                                text: "运行参数"
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                visible: win.p.mode !== "A"

                                Caption {
                                    Layout.fillWidth: true
                                    text: "额定功率 kW"
                                }

                                NumericField {
                                    param: "rated_power"

                                    currentValue: win.p.rated_power || 100

                                    lower: 0.1
                                    upper: 1000000
                                    decimals: 2
                                }
                            }

                            Caption {
                                visible: win.p.mode === "A"

                                text: "当前容量线："
                                      + win.number(win.s.capacityLine, 2)
                                      + " kW"
                            }

                            CheckBox {
                                implicitHeight: theme.ctlSm
                                visible: win.p.mode !== "B"

                                text: "忽略负荷负值"

                                checked: !!win.p.ignore_negative

                                ToolTip.visible: hovered
                                ToolTip.delay: 500
                                ToolTip.text: "负值通常表示光伏返送。启用后，空间计算将忽略负荷负值。"

                                onClicked: win.setParam(
                                    "ignore_negative",
                                    checked
                                )
                            }

                            CheckBox {
                                implicitHeight: theme.ctlSm
                                visible: win.p.mode === "C"

                                checked: !!win.p.need_capacity
                                text: "需量限制"

                                onClicked: win.setParam(
                                    "need_capacity",
                                    checked
                                )
                            }

                            CheckBox {
                                implicitHeight: theme.ctlSm
                                visible: win.p.mode === "C"

                                text: "净需量法"
                                checked: !!win.p.net_demand

                                onClicked: win.setParam(
                                    "net_demand",
                                    checked
                                )
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                visible: win.p.mode === "C"

                                Caption {
                                    Layout.fillWidth: true
                                    text: "放电深度 DOD (%)"
                                }

                                SpinBox {
                                    from: 50
                                    to: 100

                                    editable: true

                                    value: win.p.dod || 95

                                    onValueModified: win.setParam(
                                        "dod",
                                        value
                                    )
                                }
                            }

                            CheckBox {
                                implicitHeight: theme.ctlSm
                                visible: win.p.mode === "A"

                                text: "降需测算"
                                checked: !!win.p.demand_reduce

                                onClicked: win.setParam(
                                    "demand_reduce",
                                    checked
                                )
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                visible: win.p.mode === "A"
                                         && !!win.p.demand_reduce

                                Slider {
                                    id: reductionSlider

                                    Layout.fillWidth: true

                                    from: 5
                                    to: 50
                                    stepSize: 1

                                    value: win.p.demand_reduce_pct || 20

                                    onMoved: win.setParam(
                                        "demand_reduce_pct",
                                        Math.round(value)
                                    )
                                }

                                Caption {
                                    text: Math.round(reductionSlider.value)
                                          + "%"
                                }
                            }

                            ToolAction {
                                visible: !!win.p.demand_reduce

                                actionName: "demandReduction"
                                text: "计算降需收益"
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 1

                                color: win.skin.line0
                            }

                            // ───────── 光伏 ─────────

                            Heading {
                                text: "光伏模拟"
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                Caption {
                                    Layout.fillWidth: true
                                    text: "装机 kWp"
                                }

                                NumericField {
                                    param: "pv_capacity"

                                    currentValue: win.p.pv_capacity || 0

                                    lower: 0
                                    upper: 50000
                                    decimals: 2
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                Caption {
                                    text: "城市"
                                }

                                ComboBox {
                                    Layout.fillWidth: true

                                    model: win.s.pvCities || []

                                    currentIndex: Math.max(
                                        0,
                                        (win.s.pvCities || []).indexOf(
                                            win.p.pv_city
                                        )
                                    )

                                    onActivated: win.setParam(
                                        "pv_city",
                                        currentText
                                    )
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                Caption {
                                    Layout.fillWidth: true
                                    text: "系统效率 (%)"
                                }

                                NumericField {
                                    param: "pv_efficiency"

                                    currentValue: win.p.pv_efficiency || 80

                                    lower: 50
                                    upper: 95
                                    decimals: 1
                                }
                            }

                            ComboBox {
                                id: pvAlgorithm

                                Layout.fillWidth: true

                                model: [
                                    "KLEIN晴空指数",
                                    "Haurwitz晴空",
                                    "Erbs散射 + HDKR",
                                    "月均日照简化",
                                    "pvlib工程级"
                                ]

                                currentIndex: win.p.pv_algorithm || 0

                                onActivated: win.setParam(
                                    "pv_algorithm",
                                    currentIndex
                                )
                            }

                            Caption {
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap

                                text: [
                                    "按城市月均晴空指数生成典型日曲线。",
                                    "使用太阳高度和晴空辐照物理模型。",
                                    "直射、散射分离及倾斜面辐照估算。",
                                    "基于峰值日照小时快速估算。",
                                    "使用已有 pvlib 工程级服务。"
                                ][pvAlgorithm.currentIndex] || ""
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "应用光伏并重算"

                                enabled: !!win.svc.pv
                                         || !!(win.s.pv || {}).months

                                onClicked: bridge.applyPv()
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "导入光伏数据"

                                enabled: win.ready
                                         && !win.bridge.busy
                                         && win.serviceAvailable("importPv")

                                onClicked: pvDialog.open()
                            }

                            Label {
                                Layout.fillWidth: true

                                visible: !!(win.s.pv || {}).months

                                text: "光伏已应用："
                                      + ((win.s.pv || {}).months || 0)
                                      + "个月\n年估发电量："
                                      + win.number(
                                          (win.s.pv || {}).annual_kwh,
                                          0
                                      )
                                      + " kWh\n自发自用率："
                                      + win.number(
                                          (win.s.pv || {}).self_use_rate,
                                          1
                                      )
                                      + "%"

                                color: win.skin.accent
                                wrapMode: Text.Wrap
                                font.pixelSize: win.skin.fsSmall
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 1
                                color: win.skin.line0
                            }

                            // ───────── 月份筛选 ─────────

                            RowLayout {
                                Layout.fillWidth: true

                                Heading {
                                    Layout.fillWidth: true
                                    text: "测算月份"
                                }

                                ActionButton {
                                    text: "全选"

                                    onClicked: bridge.setMonths(
                                        win.s.availableMonths || []
                                    )
                                }
                            }

                            GridLayout {
                                Layout.fillWidth: true

                                columns: 4
                                rowSpacing: 0
                                columnSpacing: 0

                                Repeater {
                                    model: 12

                                    delegate: CheckBox {
                                        implicitHeight: theme.ctlSm
                                        required property int index

                                        Layout.fillWidth: true

                                        readonly property int month: index + 1

                                        text: month + "月"

                                        font.pixelSize: win.skin.fsSmall

                                        enabled: (win.s.availableMonths || [])
                                                 .indexOf(month) >= 0

                                        checked: (win.s.selectedMonths || [])
                                                 .indexOf(month) >= 0

                                        onClicked: win.toggleMonth(
                                            month,
                                            checked
                                        )
                                    }
                                }
                            }
                        }

                        // ───────── 核心分析 ─────────

                        PanelHeader {
                            id: corePanel

                            text: "核心分析"
                            panelName: "core"
                        }

                        ColumnLayout {
                            Layout.fillWidth: true

                            visible: corePanel.expanded

                            ToolAction {
                                text: "负荷模拟"
                                actionName: "simulation"
                            }

                            // G-13：auxiliary SimulationConfigDialog 的入口（选中月份→策略→确认，
                            // bridge.auxiliary.simulationAccepted → ProfessionalBridge._on_simulation_accepted）
                            ActionButton {
                                Layout.fillWidth: true

                                text: "负荷模拟配置…"

                                enabled: win.ready && !win.bridge.busy

                                onClicked: win.bridge.auxiliary.openSimulation()
                            }

                            ToolAction {
                                text: "调度仿真"
                                actionName: "dispatch"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "场景对比"
                                actionName: "scenarioCompare"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "综合诊断"
                                actionName: "diagnose"
                            }

                            ToolAction {
                                text: "储能优化"
                                actionName: "optimization"
                            }
                        }

                        PanelHeader {
                            id: reportPanel

                            panelName: "report"
                            text: "报告诊断"

                            expanded: false
                        }

                        ColumnLayout {
                            Layout.fillWidth: true

                            visible: reportPanel.expanded

                            ActionButton {
                                Layout.fillWidth: true

                                text: "方案建议书"

                                enabled: win.ready && !bridge.busy

                                onClicked: chapterDialog.open()
                            }

                            ToolAction {
                                text: "HTML专业报告"
                                actionName: "htmlReport"
                            }

                            ToolAction {
                                text: "结算明细"
                                actionName: "settlement"
                            }

                            ToolAction {
                                text: "算法对比"
                                actionName: "algorithmCompare"
                            }

                            ToolAction {
                                text: "循环分析"
                                actionName: "cycle"
                            }

                            ToolAction {
                                text: "四目标对比"
                                actionName: "pareto"
                            }
                        }

                        PanelHeader {
                            id: aiPanel

                            panelName: "ai"
                            text: "AI增强"

                            expanded: false
                        }

                        ColumnLayout {
                            Layout.fillWidth: true

                            visible: aiPanel.expanded

                            ToolAction {
                                text: "MILP精准"
                                actionName: "milp"
                            }

                            ToolAction {
                                text: "智能负荷预测"
                                actionName: "forecast"
                            }

                            ToolAction {
                                text: "MPC控制"
                                actionName: "mpc"
                            }

                            ToolAction {
                                text: "Monte Carlo"
                                actionName: "monteCarlo"
                                needsProfessional: true
                            }
                        }

                        PanelHeader {
                            id: toolsPanel

                            panelName: "tools"
                            text: "工具"
                        }

                        ColumnLayout {
                            Layout.fillWidth: true

                            visible: toolsPanel.expanded

                            ToolAction {
                                text: "敏感性分析"
                                actionName: "sensitivity"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "边际收益"
                                actionName: "margin"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "压力测试"
                                actionName: "stress"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "电池选型"
                                actionName: "battery"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "设备比选"
                                actionName: "deviceCompare"
                            }

                            ToolAction {
                                text: "削峰对比"
                                actionName: "peakCompare"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "空间热力图"
                                actionName: "heatmap"
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "导出报告"

                                enabled: win.ready && !bridge.busy

                                onClicked: win.showExport("report")
                            }
                        }

                        Caption {
                            Layout.fillWidth: true

                            visible: !win.professional

                            text: "部分高级工具需要切换到专业引擎。"

                            color: win.skin.danger
                            wrapMode: Text.Wrap
                        }

                        Item {
                            implicitHeight: 10
                        }
                    }
                }
            }

            // ───────────────── 右栏 ─────────────────

            ColumnLayout {
                SplitView.fillWidth: true
                SplitView.minimumWidth: 580

                spacing: 9

                Card {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 205

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 10

                        spacing: 8

                        TabBar {
                            id: mainTabs

                            Layout.fillWidth: true

                            background: Rectangle {
                                color: win.skin.bg2
                                radius: win.skin.radMd
                            }

                            TabButton {
                                text: "月度汇总"
                            }

                            TabButton {
                                text: "每日详情"
                            }

                            TabButton {
                                text: "月度评估"
                            }
                        }

                        StackLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            currentIndex: mainTabs.currentIndex

                            // 月度汇总
                            ColumnLayout {
                                Heading {
                                    text: "月度充放电空间（kWh）"
                                }

                                ProfessionalTable {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true

                                    skin: win.skin
                                    table: win.s.monthly || ({})
                                }

                                Caption {
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap

                                    text: "充电空间：各充电时段可存入的电量。"
                                          + "放电空间：各放电时段负荷可消纳的电量。"
                                          + "恒零占位段不显示，月最小值按可见段汇总计算。"
                                }
                            }

                            // 每日详情
                            ColumnLayout {
                                RowLayout {
                                    Layout.fillWidth: true

                                    Caption {
                                        text: "选择月份"
                                    }

                                    ComboBox {
                                        Layout.preferredWidth: 260

                                        model: win.s.monthKeys || []

                                        currentIndex: Math.max(
                                            0,
                                            (win.s.monthKeys || [])
                                                .indexOf(win.s.selectedKey)
                                        )

                                        enabled: win.ready && !bridge.busy

                                        onActivated: bridge.selectMonth(
                                            currentText
                                        )
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                    }

                                    Caption {
                                        text: "容量线 "
                                              + win.number(
                                                  win.s.capacityLine,
                                                  2
                                              )
                                              + " kW"
                                    }
                                }

                                ProfessionalTable {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true

                                    skin: win.skin
                                    table: win.s.daily || ({})
                                }
                            }

                            // 月度评估
                            ColumnLayout {
                                Heading {
                                    text: "按电价政策分组评估"
                                }

                                ScrollView {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 130

                                    clip: true

                                    TextArea {
                                        readOnly: true
                                        selectByMouse: true

                                        wrapMode: TextEdit.Wrap

                                        text: (win.s.assessment || {}).text
                                              || "暂无评估结果"

                                        color: win.skin.text0
                                        font.pixelSize: win.skin.fsSmall

                                        background: Rectangle {
                                            color: win.skin.bg2
                                            radius: win.skin.radMd
                                        }
                                    }
                                }

                                ProfessionalTable {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true

                                    skin: win.skin
                                    table: (win.s.assessment || {}).table
                                           || ({})
                                }
                            }
                        }
                    }
                }

                // ─────────────── 容量规划 ───────────────

                Card {
                    Layout.fillWidth: true

                    implicitHeight: planner.implicitHeight + 22

                    ColumnLayout {
                        id: planner

                        anchors.fill: parent
                        anchors.margins: 11

                        enabled: win.ready && !bridge.busy

                        spacing: 7

                        RowLayout {
                            Layout.fillWidth: true

                            Heading {
                                Layout.fillWidth: true
                                text: "储能容量规划"
                            }

                            Caption {
                                text: "实际 "
                                      + (win.s.availableDays || 0)
                                      + " 天  /  等效 "
                                      + (win.s.effectiveDays || 0)
                                      + " 天"
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            Caption {
                                text: "规划模式"
                            }

                            ComboBox {
                                Layout.fillWidth: true

                                model: [
                                    "两充两放（独立评估）",
                                    "一充一放"
                                ]

                                currentIndex:
                                    win.p.capacity_mode === "one_one"
                                    ? 1 : 0

                                onActivated: win.setParam(
                                    "capacity_mode",
                                    currentIndex === 0
                                    ? "two_two"
                                    : "one_one"
                                )
                            }

                            Caption {
                                text: "评估策略"
                            }

                            ComboBox {
                                Layout.fillWidth: true

                                model: win.professional && !!win.svc.soc
                                       ? [
                                             "最小可行容量",
                                             "满载利用率",
                                             "SOC仿真"
                                         ]
                                       : [
                                             "最小可行容量",
                                             "满载利用率"
                                         ]

                                currentIndex: Math.max(
                                    0,
                                    ["minimum", "full", "soc"].indexOf(
                                        win.p.estimate
                                    )
                                )

                                onActivated: win.setParam(
                                    "estimate",
                                    ["minimum", "full", "soc"][currentIndex]
                                )
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            visible: win.p.capacity_mode === "one_one"
                                     && win.p.estimate !== "minimum"

                            Caption {
                                text: "充电段"
                            }

                            ComboBox {
                                Layout.fillWidth: true

                                model: win.s.chargeOptions || []

                                enabled: !!win.svc.segmentSelection

                                currentIndex: Math.max(
                                    0,
                                    (win.s.chargeOptions || []).indexOf(
                                        win.p.charge_option
                                    )
                                )

                                onActivated: win.setParam(
                                    "charge_option",
                                    currentText
                                )
                            }

                            Caption {
                                text: "放电段"
                            }

                            ComboBox {
                                Layout.fillWidth: true

                                model: win.s.dischargeOptions || []

                                enabled: !!win.svc.segmentSelection

                                currentIndex: Math.max(
                                    0,
                                    (win.s.dischargeOptions || []).indexOf(
                                        win.p.discharge_option
                                    )
                                )

                                onActivated: win.setParam(
                                    "discharge_option",
                                    currentText
                                )
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            Caption {
                                text: "目标天数"
                            }

                            SpinBox {
                                from: 1
                                to: 365

                                editable: true

                                value: win.p.target_days || 330

                                onValueModified: win.setParam(
                                    "target_days",
                                    value
                                )
                            }

                            ActionButton {
                                primary: true

                                text: "计算配置容量"

                                onClicked: bridge.calculateCapacity()
                            }

                            Item {
                                Layout.fillWidth: true
                            }

                            ActionButton {
                                text: "MILP精准"

                                enabled: win.serviceAvailable("milp")

                                onClicked: win.run("milp")
                            }

                            ActionButton {
                                text: "预测"

                                enabled: win.serviceAvailable("forecast")

                                onClicked: win.run("forecast")
                            }

                            ActionButton {
                                text: "MPC"

                                enabled: win.serviceAvailable("mpc")

                                onClicked: win.run("mpc")
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            Caption {
                                text: "配置容量 kWh"
                            }

                            NumericField {
                                param: "config_capacity"

                                Layout.preferredWidth: 125

                                currentValue: win.p.config_capacity || 0

                                lower: 0
                                upper: 1000000000
                                decimals: 3
                            }

                            ActionButton {
                                text: "计算满足天数"

                                onClicked: bridge.calculateDays()
                            }

                            Caption {
                                Layout.fillWidth: true

                                text: "实际 "
                                      + (win.s.satisfiedDays || 0)
                                      + " 天  /  等效 "
                                      + (win.s.effectiveSatisfiedDays || 0)
                                      + " 天"

                                horizontalAlignment: Text.AlignRight
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            Caption {
                                text: "单柜功率 kW"
                            }

                            NumericField {
                                param: "unit_power"

                                Layout.fillWidth: true

                                currentValue: win.p.unit_power || 125

                                lower: 0.1
                                upper: 10000
                                decimals: 3
                            }

                            Caption {
                                text: "单柜容量 kWh"
                            }

                            NumericField {
                                param: "unit_capacity"

                                Layout.fillWidth: true

                                currentValue: win.p.unit_capacity || 261.248

                                lower: 0.1
                                upper: 10000
                                decimals: 3
                            }
                        }

                        Label {
                            Layout.fillWidth: true

                            text: "单柜数量 "
                                  + (win.scale.units || 0)
                                  + " 台  |  系统功率 "
                                  + win.number(win.scale.total_power, 1)
                                  + " kW  |  系统容量 "
                                  + win.number(win.scale.total_capacity, 3)
                                  + " kWh  |  DOD "
                                  + (win.scale.dod || 95)
                                  + "%  |  配置可用 "
                                  + win.number(win.scale.usable_capacity, 1)
                                  + " kWh"

                            color: win.skin.accent

                            font.pixelSize: win.skin.fsSmall
                            font.bold: true

                            wrapMode: Text.Wrap
                        }
                    }
                }
            }
        }

        // ───────────────────────── 状态栏 ─────────────────────────

        RowLayout {
            Layout.fillWidth: true

            BusyIndicator {
                running: bridge.busy
                visible: running

                implicitWidth: 26
                implicitHeight: 26
            }

            Label {
                Layout.fillWidth: true

                text: win.transientMessage || bridge.status

                color: win.transientError
                       ? win.skin.danger
                       : win.skin.text1

                font.pixelSize: win.skin.fsSmall

                elide: Text.ElideMiddle
            }

            ProgressBar {
                visible: bridge.busy && bridge.progress >= 0

                Layout.preferredWidth: 110

                from: 0
                to: 100

                value: bridge.progress
            }

            ActionButton {
                visible: bridge.canCancel

                text: "取消计算"

                onClicked: bridge.cancel()
            }

            ActionButton {
                text: "光伏返送详情"

                enabled: win.ready
                         && !bridge.busy
                         && win.serviceAvailable("pvFeedback")

                onClicked: win.run("pvFeedback")
            }

            // G-13：auxiliary 对话框入口（PVFeedbackDialog / ProfessionalModeDialog）
            ActionButton {
                text: "光伏返送（对话框）"

                enabled: win.ready && !win.bridge.busy

                onClicked: win.bridge.auxiliary.openFeedback()
            }

            ActionButton {
                text: "专业模式选择…"

                enabled: win.ready && !win.bridge.busy

                onClicked: win.bridge.auxiliary.openMode()
            }

            ActionButton {
                text: "导入电价"

                enabled: win.ready
                         && !bridge.busy
                         && win.serviceAvailable("importPrice")

                onClicked: priceDialog.open()
            }

            ActionButton {
                text: "导出CSV"

                enabled: win.ready && !bridge.busy

                onClicked: win.showExport("space")
            }

            ActionButton {
                text: "导出报告"

                enabled: win.ready && !bridge.busy

                onClicked: win.showExport("report")
            }

            ActionButton {
                text: "关闭"

                onClicked: win.close()
            }
        }
    }

    // ───────────────────────── 文件对话框 ─────────────────────────

    FileDialog {
        id: saveDialog

        fileMode: FileDialog.SaveFile

        onAccepted: bridge.exportFile(
            win.exportKind,
            selectedFile
        )
    }

    FileDialog {
        id: priceDialog

        title: "导入市场化电价"

        fileMode: FileDialog.OpenFile

        nameFilters: [
            "电价文件 (*.csv *.json)",
            "CSV 文件 (*.csv)",
            "JSON 文件 (*.json)"
        ]

        onAccepted: bridge.runAction(
            "importPrice",
            { url: selectedFile.toString() }
        )
    }

    FileDialog {
        id: pvDialog

        title: "导入光伏数据"

        fileMode: FileDialog.OpenFile

        nameFilters: [
            "光伏数据 (*.xlsx *.xls *.csv)",
            "所有文件 (*)"
        ]

        onAccepted: bridge.importPvMatch(selectedFile)
    }

    // ───────────────────────── 建议书章节 ─────────────────────────

    Dialog {
        id: chapterDialog

        title: "选择报告章节"

        anchors.centerIn: parent

        width: 380
        modal: true

        standardButtons: Dialog.Ok | Dialog.Cancel

        background: Rectangle {
            color: win.skin.bg1
            border.color: win.skin.line0
            radius: win.skin.radMd
        }

        ColumnLayout {
            width: parent.width

            Repeater {
                id: chapters

                model: [
                    { key: "overview", title: "项目概况" },
                    { key: "load", title: "负荷特征" },
                    { key: "space", title: "充放电空间" },
                    { key: "config", title: "推荐配置" },
                    { key: "econ", title: "经济指标" },
                    { key: "advice", title: "建议" }
                ]

                delegate: CheckBox {
                    implicitHeight: theme.ctlSm
                    required property var modelData

                    property string chapterKey: modelData.key

                    text: modelData.title
                    checked: true
                }
            }
        }

        onAccepted: {
            let selected = []

            for (let i = 0; i < chapters.count; ++i) {
                let item = chapters.itemAt(i)

                if (item.checked)
                    selected.push(item.chapterKey)
            }

            bridge.generateProposal(selected)
        }
    }

    // ───────────────────────── 通用结果对话框 ───────────────────────

    Dialog {
        id: resultDialog

        title: win.lastResult.title || "分析结果"

        anchors.centerIn: parent

        width: Math.min(820, win.width - 80)
        height: Math.min(600, win.height - 90)

        modal: true

        background: Rectangle {
            color: win.skin.bg1
            border.color: win.skin.line0
            radius: win.skin.radMd
        }

        contentItem: ColumnLayout {
            spacing: 10

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true

                Layout.preferredHeight:
                    win.lastResult.table ? 145 : 420

                TextArea {
                    id: resultText

                    text: win.lastResult.text || ""

                    readOnly: true

                    selectByMouse: true
                    wrapMode: TextEdit.Wrap

                    textFormat: TextEdit.PlainText

                    font.pixelSize: win.skin.fsBody

                    color: win.skin.text0

                    background: Rectangle {
                        color: win.skin.bg2
                        radius: win.skin.radMd
                    }
                }
            }

            ProfessionalTable {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredHeight: 260

                visible: !!win.lastResult.table

                skin: win.skin

                table: win.lastResult.table || ({})
            }

            RowLayout {
                Layout.fillWidth: true

                ActionButton {
                    text: "复制"

                    onClicked: {
                        resultText.selectAll()
                        resultText.copy()
                        resultText.deselect()
                    }
                }

                Item {
                    Layout.fillWidth: true
                }

                ActionButton {
                    visible: win.lastResult.kind === "proposal"

                    text: "导出HTML"

                    onClicked: win.showExport("proposal")
                }

                ActionButton {
                    text: "关闭"
                    primary: true

                    onClicked: resultDialog.close()
                }
            }
        }
    }

    Aux.AuxiliaryHost {
        api: bridge.auxiliary
        skin: win.skin
        ownerWindow: win
    }
}

```

---

## 硬约束（测试 / 既有行为锚着，违反就红）

1. 根是 `ApplicationWindow`，`required property var bridge`、`required property var skin` 保留；
   现有通过 `bridge.state` 取数（`s.options` / `s.services` / `s.steps` / `s.summary` / `s.scale` 等），
   现有 `Aux.*` 辅助窗实例也要保留（`import "auxiliary" as Aux`）。
2. **bridge 的接口不能编造**——现有调用就是：
   `applyPv auxiliary busy calculateCapacity calculateDays canCancel cancel closeWorkspace exportFile generateProposal
    importPvMatch progress recalculate reload runAction runFullFlow savePanel selectMonth setMonths setParameter state
    status switchEngine switchScenario updateEconomics`
3. **按钮/文案保持**（e2e / button-sweep / 截图脚本按文字找）：现有按钮文字（如「负荷模拟」「光伏返送详情」「关闭」以及各操作按钮）都要保留。
4. 功能全保留；三件「顶部红字」的提示按 C13 ④ 处理（不要混淆错误与提醒）。
5. **不许 emoji**；`theme.<ident>` 必须在 theme_map 里。
6. C13 说的「业务导航 + 参数检查器 + 主结果画布」布局照做。

## 输出格式

一行 `### 文件: pro_max/qml/ProfessionalWindow.qml` + 一个 ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤15 行「改了什么 / 接口保持」。
