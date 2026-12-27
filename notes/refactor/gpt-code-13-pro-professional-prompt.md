# LoomGrid UI 重构 · 批 7：Pro「专业分析」一组（完整代码）

你是 LoomGrid Pro（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
设计系统、Pro 主窗、映射窗、确认窗已按《LoomGrid Fluent Workspace 1.0》重构完。
现在由你**重写 Pro 专业分析相关的 4 个 QML 文件**（完整文件，不是 diff），落实设计规范 C5（Pro 专业分析窗口）。

## 设计规范（C5 全文）


## C5. 图 8：Pro 专业分析窗口

### ① 当前问题

1. 上方数据表与下方容量规划几乎各占半窗，很多参数横向散布，输入和结果不容易逐项核对。
2. 同一行出现大量问号、单位、计算按钮、下拉框和结果，缺少明确阅读顺序。
3. 关键工程结果被压缩为一整行金色文字，难以快速比较和复制。

### ② 新布局：左侧参数，右侧分析结果与容量规划

推荐客户区：**1360×880**

```text
┌────────────────────────────────────────────────────────────────────────┐
│ 专业分析    A厂电表 · 2026-07                  模式 B    地区：未选择   │
├────────────────────────────────────────────────────────────────────────┤
│ ⓘ 当前仅有 3 天负荷数据，容量分析结果仅供参考。           查看说明    │
├───────────────────────┬────────────────────────────────────────────────┤
│ 分析参数              │ 月度汇总      每日详情      空间预览            │
│                       │ ━━━━━━━                                       │
│ 额定充放电功率        │                                                │
│ [          100.00 kW] │ 月度充放电空间                                 │
│                       │ 月份      负荷放电(kWh)     月最小段总和(kWh)  │
│ □ 忽略负荷负值        │ 2026-07       5951.88              5951.88      │
│                       │                                                │
│ 充放时段              │                                                │
│ 地区      [请选择 ▾]  ├────────────────────────────────────────────────┤
│ 策略      [请选择 ▾]  │ 储能容量规划                                   │
│ 管理时段策略...       │                                                │
│                       │ 规划模式 [两充两放 ▾]   评估策略 [保守 ▾]       │
│ ───────────────────   │ 目标天数 [330]         实际 3 天 · 等效 2 天   │
│                       │                                                │
│ 系统参数              │ 配置容量 [2716.469 kWh]   [计算配置容量]       │
│ DOD           [95 %]  │ 满足天数  0 天             计算满足天数        │
│ 系统效率      [93 %]  │                                                │
│ 综合效率       88.35% ├────────────────────────────────────────────────┤
│                       │ 推荐配置                                       │
│ 单柜功率    [125 kW]  │                                                │
│ 单柜容量 [261.25 kWh] │      11 台            1375.0 kW    2873.7 kWh │
│                       │      单柜数量          系统功率     系统容量    │
├───────────────────────┴────────────────────────────────────────────────┤
│ 负荷模拟...    光伏返送详情...                                  [关闭]│
└────────────────────────────────────────────────────────────────────────┘
```

### ③ 关键尺寸

- 上下文标题栏：52。
- 左侧参数区：288–320。
- 结果区最小宽度：600。
- tab 高度：38。
- 容量规划区：200–244，可纵向滚动。
- 结果摘要：96–112。
- 关键数值：22 px，600，`textPrimary`。
- 单位：13 px，`textSecondary`。
- 说明帮助：16 px 图标或文字链接。

左侧参数按以下顺序组织：

```text
分析参数
充放时段
系统参数
设备参数
```

都使用连续分区和细分隔线，不做四张独立小卡片。

右侧结果按以下顺序阅读：

```text
源数据 → 计算方式 → 计算结果
```

### ④ 状态设计

| 状态 | 设计 |
|---|---|
| 无数据 | 「未选择可分析的负荷数据」 |
| 缺策略 | 对依赖策略的计算显示配置提示 |
| 计算中 | 参数区域保留，结果显示局部进度 |
| 参数已变化 | 显示「参数已修改，结果需重新计算」 |
| 计算完成 | 显示静态结果摘要，可选择复制 |
| 数据不足 | 明确结果可靠性限制，不使用整屏红字 |
| 计算失败 | 在对应计算区显示原因和重试 |

### ⑤ 文案

将现有的一整行：

```text
单柜数量: 11 台，系统总功率: 1375.0 kW，系统总容量: 2873.7 kWh...
```

改为：

```text
推荐配置

11 台              1,375.0 kW           2,873.7 kWh
单柜数量           系统总功率           系统总容量

DOD 95% · 系统效率 93% · 综合效率 88.35%
```

保留原有 DOD、系统效率、RTE、配置容量、满足天数、等效满足天数、单柜容量、可搬电量等所有字段及原计算逻辑。

问号帮助图标不再重复铺满所有输入框，集中放在术语和复杂参数组旁。

---


---

## 已落地的 theme token

- 颜色：`bg surface surfaceRaised surfaceSubtle surfaceInput surfaceHover surfacePressed border borderSubtle borderStrong
  textPrimary textSecondary textTertiary textDisabled accent accentHover accentPressed onAccent selection selectionHover
  selectionInactive focus disabledBg danger dangerBg dangerFill onDanger warn warnBg ok okBg info infoBg transparent`
- 字阶：`fDisplay fPageTitle fDialogTitle fSectionTitle fBody fBodyStrong fControl fTable fTableHeader fCaption fMetric fMono fStatus`
- 间距 `sp1..sp7`；圆角 `radiusWork radiusCtl radiusMenu radiusPanel`；
  度量 `controlHeight 32 primaryHeight 36 rowHeight 32 toolbarHeight 44 menuBarHeight 30 statusBarHeight 26 tabHeight 38 inputHeight 32 compact`
- 旧名仍在（`bgBase bgPanel bgRaised lineSubtle textPrimary textSecondary textTertiary accent accentInk danger fs1..fs5 rad2 rad3`）。
- `pro/qml/LgBtn.qml` 已是 Fluent 按钮（primary/secondary/ghost/danger）。

## 现有源码（要被你重写的 4 个文件全文）



### pro/qml/ProfessionalWindow.qml（786 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: root

    required property var bridge

    readonly property var s: bridge.state
    readonly property var pvImage: bridge.preview

    width: 1220
    height: 860
    minimumWidth: 950
    minimumHeight: 560

    visible: false
    color: theme.bgBase

    // 2026-12-27：Basic 控件的 palette 接主题 —— 此前缺 → ComboBox/SpinBox/TabBar/CheckBox 在深色下发白。
    palette.window: theme.bgPanel
    palette.windowText: theme.textPrimary
    palette.base: theme.bgRaised
    palette.text: theme.textPrimary
    palette.button: theme.bgRaised
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.accentInk
    palette.placeholderText: theme.textTertiary
    palette.mid: theme.lineSubtle

    title: "专业分析 - 模式" + s.mode

    onClosing: function(close) {
        bridge.windowClosing()
    }

    function optionIndex(options, value) {
        let index = options.indexOf(value)
        return Math.max(0, index)
    }

    function redraw() {
        if (previewMonth.currentIndex >= 0) {
            bridge.drawPreview(
                previewMonth.currentText,
                previewDay.value
            )
        }
    }

    component Caption: Text {
        color: theme.textSecondary
        font.pixelSize: theme.fs2
        verticalAlignment: Text.AlignVCenter
    }

    component Heading: Text {
        color: theme.textPrimary
        font.pixelSize: theme.fs3
        font.bold: true
    }

    component Panel: Rectangle {
        color: theme.bgPanel
        radius: theme.rad3
        border.width: 1
        border.color: theme.lineSubtle
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        RowLayout {
            Layout.fillWidth: true

            Heading {
                font.pixelSize: theme.fs5
                text: "资产：" + root.s.asset
            }

            Caption {
                text: "模式：" + root.s.mode
            }

            Caption {
                text: "省份：" + root.s.province
            }

            Rectangle {
                visible: root.s.simulated
                implicitWidth: 90
                implicitHeight: 26
                color: theme.accent
                radius: theme.rad2

                Text {
                    anchors.centerIn: parent
                    text: "已启用模拟"
                    font.pixelSize: theme.fs1
                    color: theme.accentInk
                }
            }

            Item { Layout.fillWidth: true }

            Caption {
                text: root.s.capacityText
                visible: root.s.mode !== "B"
                color: theme.accent
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 205
            spacing: 10

            Panel {
                Layout.preferredWidth: 228
                Layout.fillHeight: true

                ScrollView {
                    anchors.fill: parent
                    anchors.margins: 12
                    clip: true
                    contentWidth: availableWidth

                    ColumnLayout {
                        width: parent.width
                        spacing: 12

                        Heading {
                            text: root.s.mode === "A"
                                ? "参数设置" : "储能参数"
                        }

                        Caption {
                            visible: root.s.mode === "A"
                            text: root.s.capacityText
                            font.bold: true
                        }

                        Caption {
                            visible: root.s.mode !== "A"
                            text: "额定充放电功率 (kW)"
                        }

                        RowLayout {
                            visible: root.s.mode !== "A"

                            ProfessionalNumber {
                                value: root.s.ratedPower
                                lower: 0.1
                                upper: 1000000
                                decimals: 2

                                onCommitted: function(v) {
                                    root.bridge.setParam("ratedPower", v)
                                }
                            }

                            ProfessionalHelp {
                                helpText: "储能系统额定充放电功率，"
                                          + "用于限制光伏消纳及负荷放电功率。"
                            }
                        }

                        CheckBox {
                            visible: root.s.mode === "C"

                            text: "启用需量限制"
                            checked: root.s.needCapacity

                            onClicked: {
                                root.bridge.setParam(
                                    "needCapacity", checked
                                )
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            CheckBox {
                                text: "忽略负荷负值"
                                enabled: root.s.mode !== "B"
                                checked: root.s.ignoreNegative

                                onClicked: {
                                    root.bridge.setParam(
                                        "ignoreNegative", checked
                                    )
                                }
                            }

                            ProfessionalHelp {
                                helpText: "负值通常表示光伏返送。"
                                          + "启用后，空间计算将忽略负荷负值。"
                            }
                        }

                        Caption {
                            Layout.fillWidth: true
                            visible: root.s.mode === "A"
                            text: "负值通常表示光伏返送。"
                            wrapMode: Text.Wrap
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: 1
                            color: theme.lineSubtle
                        }

                        LgBtn {
                            Layout.fillWidth: true
                            text: "负荷模拟"

                            onClicked: {
                                if (root.bridge.openSimulation())
                                    simulationDialog.open()
                            }
                        }

                        LgBtn {
                            Layout.fillWidth: true
                            text: "光伏返送详情"

                            onClicked: {
                                if (root.bridge.openPV())
                                    pvDialog.open()
                            }
                        }
                    }
                }
            }

            Panel {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 8

                    TabBar {
                        id: tabs

                        Layout.fillWidth: true

                        TabButton { text: "月度汇总" }
                        TabButton { text: "每日详情" }
                        TabButton { text: "空间预览" }

                        onCurrentIndexChanged: {
                            if (currentIndex === 2)
                                Qt.callLater(root.redraw)
                        }
                    }

                    StackLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        currentIndex: tabs.currentIndex

                        ColumnLayout {
                            spacing: 8

                            Heading {
                                text: "月度充放电空间 (kWh)"
                            }

                            ProfessionalTable {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                table: root.bridge.monthly
                            }
                        }

                        ColumnLayout {
                            spacing: 8

                            RowLayout {
                                Caption {
                                    text: "选择月份:"
                                }

                                ComboBox {
                                    model: root.s.months

                                    currentIndex: root.optionIndex(
                                        root.s.months,
                                        root.s.dailyMonth
                                    )

                                    onActivated: {
                                        root.bridge.selectMonth(
                                            currentText
                                        )
                                    }
                                }

                                Caption {
                                    text: "单位：kWh"
                                }

                                Item { Layout.fillWidth: true }
                            }

                            ProfessionalTable {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                table: root.bridge.daily
                            }
                        }

                        ColumnLayout {
                            spacing: 6

                            RowLayout {
                                Caption { text: "月份:" }

                                ComboBox {
                                    id: previewMonth
                                    model: root.s.months

                                    currentIndex: root.optionIndex(
                                        root.s.months,
                                        root.pvImage.month
                                        || root.s.dailyMonth
                                    )

                                    onActivated: root.redraw()
                                }

                                Caption { text: "第几天:" }

                                SpinBox {
                                    id: previewDay
                                    from: 1
                                    to: Math.max(
                                        1,
                                        root.pvImage.maxDay || 31
                                    )
                                    value: root.pvImage.day || 1
                                    editable: true
                                    onValueModified: root.redraw()
                                }

                                LgBtn {
                                    text: "重画"
                                    onClicked: root.redraw()
                                }

                                ProfessionalHelp {
                                    helpText: "绿=充电空间；红=放电空间；"
                                              + "金=光伏返送。\n"
                                              + "图示面积回积结果与日表逐项核验。"
                                }

                                Item { Layout.fillWidth: true }
                            }

                            Flow {
                                Layout.fillWidth: true
                                Layout.preferredHeight: childrenRect.height
                                spacing: 12

                                Caption {
                                    text: "充电空间："
                                          + (root.pvImage.charge.text || "—")

                                    color: root.pvImage.charge.ok === false
                                           ? theme.danger : theme.accent
                                }

                                Caption {
                                    text: "放电空间："
                                          + (root.pvImage.discharge.text || "—")

                                    color: root.pvImage.discharge.ok === false
                                           ? theme.danger : theme.accent
                                }

                                Caption {
                                    text: "光伏返送（全天）："
                                          + Number(
                                              root.pvImage.pvEnergy || 0
                                            ).toFixed(1)
                                          + " kWh"
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumHeight: 80

                                color: theme.bgRaised
                                radius: theme.rad2
                                clip: true

                                Image {
                                    anchors.fill: parent
                                    anchors.margins: 3

                                    source: root.pvImage.source || ""
                                    fillMode: Image.PreserveAspectFit
                                    cache: false
                                    smooth: true
                                }

                                Text {
                                    anchors.centerIn: parent
                                    width: parent.width - 20
                                    horizontalAlignment: Text.AlignHCenter
                                    wrapMode: Text.Wrap

                                    visible: root.pvImage.source === ""
                                    text: root.pvImage.error
                                          || "选好月份后自动绘制"

                                    color: root.pvImage.error
                                           ? theme.danger
                                           : theme.textTertiary
                                }
                            }
                        }
                    }
                }
            }
        }

        Panel {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(
                335,
                Math.max(285, root.height * 0.38)
            )

            ScrollView {
                anchors.fill: parent
                anchors.margins: 12
                clip: true
                contentWidth: availableWidth

                ColumnLayout {
                    width: parent.width
                    spacing: 7

                    Heading {
                        text: "储能容量规划"
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Caption { text: "规划模式:" }

                        ComboBox {
                            Layout.preferredWidth: 195
                            model: [
                                "两充两放（独立评估）",
                                "一充一放"
                            ]

                            currentIndex: root.s.capacityMode === "one_one"
                                          ? 1 : 0

                            onActivated: function(index) {
                                root.bridge.setParam(
                                    "capacityMode",
                                    index === 1 ? "one_one" : "two_two"
                                )
                            }
                        }

                        ProfessionalHelp {
                            helpText: "两充两放：所有实际段参与评估。\n"
                                      + "一充一放：按所选充电段、放电段评估，"
                                      + "也可合并全部同向段。"
                        }

                        Caption { text: "评估策略:" }

                        ComboBox {
                            Layout.preferredWidth: 205
                            model: [
                                "保守 · 每段都要够",
                                "宽松 · 任一次够即可"
                            ]

                            currentIndex: root.s.estimate === "full_load"
                                          ? 1 : 0

                            onActivated: function(index) {
                                root.bridge.setParam(
                                    "estimate",
                                    index === 1
                                    ? "full_load" : "min_feasible"
                                )
                            }
                        }

                        ProfessionalHelp {
                            helpText: "保守：每个参与段的空间均须满足可用容量。\n"
                                      + "宽松：至少一个完整充放循环满足即可。"
                        }

                        Item { Layout.fillWidth: true }
                    }

                    RowLayout {
                        visible: root.s.capacityMode === "one_one"

                        Caption { text: "充电段:" }

                        ComboBox {
                            Layout.preferredWidth: 195
                            model: root.s.chargeOptions

                            currentIndex: root.optionIndex(
                                root.s.chargeOptions,
                                root.s.chargeOption
                            )

                            onActivated: {
                                root.bridge.setParam(
                                    "chargeOption", currentText
                                )
                            }
                        }

                        Caption { text: "放电段:" }

                        ComboBox {
                            Layout.preferredWidth: 195
                            model: root.s.dischargeOptions

                            currentIndex: root.optionIndex(
                                root.s.dischargeOptions,
                                root.s.dischargeOption
                            )

                            onActivated: {
                                root.bridge.setParam(
                                    "dischargeOption", currentText
                                )
                            }
                        }

                        Item { Layout.fillWidth: true }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Caption { text: "目标天数（全年基准）:" }

                        SpinBox {
                            from: 1
                            to: 365
                            editable: true
                            value: root.s.targetDays

                            onValueModified: {
                                root.bridge.setParam("targetDays", value)
                            }
                        }

                        ProfessionalHelp {
                            helpText: "按全年 365 天基准折算："
                                      + "目标天数 × 实际数据天数 ÷ 365，向下取整。"
                        }

                        Caption {
                            text: (root.s.simulated
                                  ? "模拟后数据天数: " : "实际数据天数: ")
                                  + root.s.availableDays + " 天"
                        }

                        Caption {
                            text: "等效分析天数: "
                                  + root.s.effectiveDays + " 天"
                        }

                        Item { Layout.fillWidth: true }

                        LgBtn {
                            text: "计算配置容量"
                            onClicked: root.bridge.calculateCapacity()
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 7

                        Caption { text: "配置容量 (kWh):" }

                        ProfessionalNumber {
                            value: root.s.capacity
                            decimals: 3
                            lower: 0
                            upper: 1000000000

                            onCommitted: function(v) {
                                root.bridge.setParam("capacity", v)
                            }
                        }

                        ProfessionalHelp {
                            helpText: "安装容量。可用容量 = 安装容量"
                                      + " × DOD × 系统效率。"
                        }

                        Caption { text: "DOD:" }

                        ProfessionalNumber {
                            implicitWidth: 72
                            value: root.s.dod
                            lower: 50
                            upper: 100
                            decimals: 0
                            suffix: "%"

                            onCommitted: function(v) {
                                root.bridge.setParam("dod", v)
                            }
                        }

                        ProfessionalHelp {
                            helpText: "放电深度（SOC 窗口），不是系统效率。"
                        }

                        Caption { text: "系统效率:" }

                        ProfessionalNumber {
                            implicitWidth: 72
                            value: root.s.efficiency
                            lower: 80
                            upper: 100
                            decimals: 0
                            suffix: "%"

                            onCommitted: function(v) {
                                root.bridge.setParam("efficiency", v)
                            }
                        }

                        ProfessionalHelp {
                            helpText: "AC-AC 往返效率，含 PCS、线损和辅助能耗。"
                        }

                        Caption { text: "RTE:" }

                        Caption {
                            text: root.s.scale.rte
                            color: theme.accent
                            font.bold: true
                        }

                        ProfessionalHelp {
                            helpText: "RTE = DOD × 系统效率，自动计算，不可编辑。"
                        }

                        Item { Layout.fillWidth: true }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 15

                        LgBtn {
                            text: "计算满足天数"
                            onClicked: root.bridge.calculateDays()
                        }

                        Caption {
                            text: "满足天数: " + root.s.satisfiedDays
                            font.bold: true
                            color: theme.textPrimary
                        }

                        Caption {
                            text: "等效满足天数: " + root.s.annualizedDays
                            color: theme.accent
                        }

                        Item { Layout.fillWidth: true }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Caption { text: "单柜功率 (kW):" }

                        ProfessionalNumber {
                            value: root.s.unitPower
                            lower: 0.1
                            upper: 10000
                            decimals: 3

                            onCommitted: function(v) {
                                root.bridge.setParam("unitPower", v)
                            }
                        }

                        ProfessionalHelp {
                            helpText: "单台储能柜额定功率，用于系统总功率折算。"
                        }

                        Caption { text: "单柜容量 (kWh):" }

                        ProfessionalNumber {
                            value: root.s.unitCapacity
                            lower: 0.1
                            upper: 10000
                            decimals: 3

                            onCommitted: function(v) {
                                root.bridge.setParam("unitCapacity", v)
                            }
                        }

                        ProfessionalHelp {
                            helpText: "单柜数量 = 配置容量 ÷ 单柜容量，向上取整。"
                        }

                        Item { Layout.fillWidth: true }
                    }

                    Text {
                        Layout.fillWidth: true
                        text: root.s.scale.text
                        wrapMode: Text.Wrap
                        font.pixelSize: theme.fs2
                        font.bold: true
                        color: theme.accent
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Text {
                Layout.fillWidth: true
                text: root.bridge.message
                color: theme.textSecondary
                font.pixelSize: theme.fs2
                wrapMode: Text.Wrap
            }

            LgBtn {
                text: "关闭"
                onClicked: root.bridge.requestClose()
            }
        }
    }

    SimulationConfigDialog {
        id: simulationDialog
        bridge: root.bridge
        parent: root.contentItem
    }

    PVFeedbackDialog {
        id: pvDialog
        bridge: root.bridge
        parent: root.contentItem
    }
}

```


### pro/qml/ProfessionalModeDialog.qml（199 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: root

    required property var bridge

    property string selected: "A"

    width: 590
    height: 530
    minimumWidth: 500
    minimumHeight: 420

    title: "选择专业分析模式"
    modality: Qt.ApplicationModal
    color: theme.bgBase
    visible: false

    // 2026-12-27：palette 接主题（Basic RadioButton 以前在深色下发白）。
    palette.window: theme.bgPanel
    palette.windowText: theme.textPrimary
    palette.base: theme.bgRaised
    palette.text: theme.textPrimary
    palette.button: theme.bgRaised
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.accentInk
    palette.placeholderText: theme.textTertiary
    palette.mid: theme.lineSubtle

    onClosing: function(close) {
        bridge.cancel()
    }

    Shortcut {
        sequence: "Escape"
        onActivated: root.bridge.cancel()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22
        spacing: 12

        Text {
            text: "请选择分析场景："
            color: theme.textPrimary
            font.pixelSize: theme.fs5
            font.bold: true
        }

        Repeater {
            model: [
                {
                    code: "A",
                    title: "需量管理 / 峰谷套利",
                    desc: "A：充放电时段+容量线，适用于需量管理/峰谷套利"
                },
                {
                    code: "B",
                    title: "纯光伏消纳",
                    desc: "B：仅光伏返送存电，无需充放策略和容量线，需输入储能额定功率"
                },
                {
                    code: "C",
                    title: "光伏消纳 + 峰谷套利（混合）",
                    desc: "C：光伏充电+峰谷放电，需策略放电时段，可选容量限制"
                }
            ]

            delegate: Rectangle {
                id: option

                required property var modelData

                Layout.fillWidth: true
                implicitHeight: 68

                radius: theme.rad3
                color: theme.bgPanel

                border.width: root.selected === modelData.code ? 2 : 1
                border.color: root.selected === modelData.code
                              ? theme.accent : theme.lineSubtle

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 9
                    spacing: 8

                    RadioButton {
                        checked: root.selected === option.modelData.code

                        onClicked: {
                            root.selected = option.modelData.code
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4

                        Text {
                            Layout.fillWidth: true
                            text: option.modelData.title
                            font.pixelSize: theme.fs3
                            font.bold: true
                            color: theme.textPrimary
                        }

                        Text {
                            Layout.fillWidth: true
                            text: option.modelData.desc
                            font.pixelSize: theme.fs1
                            color: theme.textSecondary
                            wrapMode: Text.Wrap
                        }
                    }
                }

                TapHandler {
                    onTapped: root.selected = option.modelData.code
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 90
            color: theme.bgRaised
            radius: theme.rad2

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 5

                Text {
                    text: "当前参数状态"
                    font.bold: true
                    font.pixelSize: theme.fs2
                    color: theme.textPrimary
                }

                Text {
                    text: "当前省份：" + root.bridge.status.province
                          + "　 策略组数量："
                          + (root.bridge.status.hasStrategy
                             ? root.bridge.status.groupCount : "无")

                    font.pixelSize: theme.fs2
                    color: theme.textSecondary
                }

                Text {
                    text: "容量线："
                          + (root.bridge.status.hasBilling
                             ? "已设置" : "未设置")

                    font.pixelSize: theme.fs2
                    color: root.bridge.status.hasBilling
                           ? theme.accent : theme.textSecondary
                }
            }
        }

        Text {
            Layout.fillWidth: true
            Layout.fillHeight: true

            text: root.bridge.warning
            wrapMode: Text.Wrap
            font.bold: true
            font.pixelSize: theme.fs2
            color: theme.danger
        }

        RowLayout {
            Layout.fillWidth: true

            Item { Layout.fillWidth: true }

            LgBtn {
                text: "取消"
                onClicked: root.bridge.cancel()
            }

            LgBtn {
                text: "进入分析"
                onClicked: root.bridge.enter(root.selected)
            }
        }
    }
}

```


### pro/qml/SimulationConfigDialog.qml（307 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: root

    // 2026-12-27：palette 接主题（Basic ComboBox/CheckBox 以前在深色下发白）。
    palette.window: theme.bgPanel
    palette.windowText: theme.textPrimary
    palette.base: theme.bgRaised
    palette.text: theme.textPrimary
    palette.button: theme.bgRaised
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.accentInk
    palette.placeholderText: theme.textTertiary
    palette.mid: theme.lineSubtle

    required property var bridge

    readonly property var draft: bridge.simulation

    title: "负荷模拟配置"

    width: Math.min(760, parent.width - 36)
    height: Math.min(680, parent.height - 36)

    anchors.centerIn: parent

    modal: true
    focus: true
    padding: 16

    closePolicy: Popup.CloseOnEscape

    background: Rectangle {
        color: theme.bgPanel
        radius: theme.rad3
        border.color: theme.lineSubtle
    }

    component LabelText: Text {
        font.pixelSize: theme.fs2
        color: theme.textSecondary
        verticalAlignment: Text.AlignVCenter
    }

    contentItem: ColumnLayout {
        spacing: 10

        RowLayout {
            Layout.fillWidth: true

            LabelText {
                text: "目标年份:"
            }

            ComboBox {
                Layout.preferredWidth: 180

                model: root.draft.years || []

                currentIndex: Math.max(
                    0,
                    (root.draft.years || []).indexOf(root.draft.year)
                )

                onActivated: {
                    root.bridge.simulationYear(currentText)
                }
            }

            Item { Layout.fillWidth: true }

            LgBtn {
                text: "自动推荐"
                onClicked: root.bridge.recommendSimulation()
            }
        }

        CheckBox {
            text: "全部缺失月份使用平均曲线"
            checked: root.draft.averageAll || false

            onClicked: {
                root.bridge.simulationAverage(checked)
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true

            color: theme.bgBase
            radius: theme.rad2
            border.color: theme.lineSubtle

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 8
                spacing: 5

                RowLayout {
                    Layout.fillWidth: true
                    visible: !root.draft.allYears

                    LabelText {
                        Layout.preferredWidth: 72
                        text: "月份"
                        font.bold: true
                    }

                    LabelText {
                        Layout.preferredWidth: 100
                        text: "状态"
                        font.bold: true
                    }

                    LabelText {
                        Layout.fillWidth: true
                        text: "模拟策略"
                        font.bold: true
                    }

                    LabelText {
                        Layout.preferredWidth: 150
                        text: "源月份"
                        font.bold: true
                    }
                }

                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    visible: !root.draft.allYears
                    clip: true
                    spacing: 4

                    model: root.draft.rows || []

                    ScrollBar.vertical: ScrollBar {}

                    delegate: RowLayout {
                        id: monthRow

                        required property var modelData

                        width: ListView.view.width - 14
                        height: 36

                        LabelText {
                            Layout.preferredWidth: 72
                            text: monthRow.modelData.month + "月"
                        }

                        LabelText {
                            Layout.preferredWidth: 100
                            text: monthRow.modelData.existing
                                  ? "已有数据" : "缺失"

                            color: monthRow.modelData.existing
                                   ? theme.textSecondary
                                   : theme.danger

                            font.bold: !monthRow.modelData.existing
                        }

                        ComboBox {
                            id: strategy

                            Layout.fillWidth: true
                            enabled: !monthRow.modelData.existing

                            model: root.draft.strategies || []
                            currentIndex: monthRow.modelData.strategy

                            onActivated: function(index) {
                                root.bridge.simulationEdit(
                                    monthRow.modelData.month,
                                    index,
                                    monthRow.modelData.sourceIndex
                                )
                            }
                        }

                        ComboBox {
                            Layout.preferredWidth: 150

                            enabled: !monthRow.modelData.existing
                                     && monthRow.modelData.strategy !== 0

                            model: monthRow.modelData.sources
                            currentIndex: monthRow.modelData.sourceIndex

                            onActivated: function(index) {
                                root.bridge.simulationEdit(
                                    monthRow.modelData.month,
                                    monthRow.modelData.strategy,
                                    index
                                )
                            }
                        }
                    }
                }

                LabelText {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    visible: root.draft.allYears || false
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap

                    text: "请先选择一个具体年份查看或设置配置。\n"
                          + "确认时将按各年份的配置补全所有年份。"
                }
            }
        }

        LabelText {
            Layout.fillWidth: true
            text: root.bridge.message
            wrapMode: Text.Wrap
        }

        RowLayout {
            Layout.fillWidth: true

            LgBtn {
                text: "恢复原始数据"
                enabled: root.bridge.state.simulated

                onClicked: restoreConfirm.open()
            }

            Item { Layout.fillWidth: true }

            LgBtn {
                text: "取消"
                onClicked: root.reject()
            }

            LgBtn {
                text: "确定"

                onClicked: {
                    if (root.bridge.applySimulation())
                        root.accept()
                }
            }
        }
    }

    // 注：原来是 Dialog 嵌套在 Dialog 里 → Qt Basic 样式会报 implicitWidth binding loop；
    // 改用 Popup（同样带 modal），警告消失。
    Popup {
        id: restoreConfirm

        modal: true
        focus: true
        padding: 16

        background: Rectangle {
            color: theme.bgRaised
            radius: theme.rad3
            border.color: theme.lineSubtle
        }

        contentItem: ColumnLayout {
            spacing: 20

            LabelText {
                text: "确认"
                color: theme.textPrimary
                font.bold: true
            }

            LabelText {
                text: "确定要恢复为原始数据，清除所有模拟结果吗？"
                color: theme.textPrimary
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                LgBtn {
                    text: "取消"
                    onClicked: restoreConfirm.close()
                }

                LgBtn {
                    text: "确定"

                    onClicked: {
                        root.bridge.restoreOriginal()
                        restoreConfirm.close()
                    }
                }
            }
        }
    }
}

```


### pro/qml/PVFeedbackDialog.qml（107 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: root

    // 2026-12-27：palette 接主题（Basic ComboBox 以前在深色下发白）。
    palette.window: theme.bgPanel
    palette.windowText: theme.textPrimary
    palette.base: theme.bgRaised
    palette.text: theme.textPrimary
    palette.button: theme.bgRaised
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.accentInk
    palette.placeholderText: theme.textTertiary
    palette.mid: theme.lineSubtle

    required property var bridge

    readonly property var dataView: bridge.pv

    title: "光伏返送详情"

    width: Math.min(800, parent.width - 36)
    height: Math.min(620, parent.height - 36)

    anchors.centerIn: parent

    modal: true
    focus: true
    padding: 16

    closePolicy: Popup.CloseOnEscape

    background: Rectangle {
        color: theme.bgPanel
        radius: theme.rad3
        border.color: theme.lineSubtle
    }

    contentItem: ColumnLayout {
        spacing: 12

        RowLayout {
            Layout.fillWidth: true

            Text {
                text: "选择月份:"
                color: theme.textSecondary
                font.pixelSize: theme.fs2
            }

            ComboBox {
                Layout.preferredWidth: 160

                model: root.dataView.months || []

                currentIndex: Math.max(
                    0,
                    (root.dataView.months || []).indexOf(
                        root.dataView.month
                    )
                )

                onActivated: {
                    root.bridge.selectPVMonth(currentText)
                }
            }

            Item { Layout.fillWidth: true }
        }

        Text {
            Layout.fillWidth: true
            text: root.dataView.summary
            color: theme.accent
            font.pixelSize: theme.fs3
            font.bold: true
            wrapMode: Text.Wrap
        }

        ProfessionalTable {
            Layout.fillWidth: true
            Layout.fillHeight: true

            table: root.dataView

            dateWidth: 180
            normalWidth: 220
            lastWidth: 240
        }

        RowLayout {
            Layout.fillWidth: true

            Item { Layout.fillWidth: true }

            LgBtn {
                text: "确定"
                onClicked: root.accept()
            }
        }
    }
}

```



---

## 硬约束（测试 / 既有行为锚着，违反就红）

1. **类型与必需属性不能变**：
   - `ProfessionalWindow.qml` / `ProfessionalModeDialog.qml` 是 `Window`，`required property var bridge`（`ProfessionalFlow._create(path, bridge)` 用 initial properties 传它）；
   - `ProfessionalModeDialog` 的 `property string selected`（“A”/“B”）保留，`window.finished`/`bridge.enter`/`bridge.cancel` 的流程不变；
   - `SimulationConfigDialog.qml`、`PVFeedbackDialog.qml` 是 `Dialog`（Popups，父窗口内）。
2. **bridge 的接口不能编造**（现有调用就是这些）：
   - ProfessionalWindow：`bridge.calculateCapacity calculateDays daily drawPreview message monthly openPV openSimulation preview requestClose selectMonth setParam state windowClosing`
   - ProfessionalModeDialog：`bridge.cancel enter status warning`
   - SimulationConfigDialog：`bridge.applySimulation message recommendSimulation restoreOriginal simulation simulationAverage simulationEdit simulationYear state`
   - PVFeedbackDialog：`bridge.pv selectPVMonth`
   （`bridge.message` 是信号 `message(title, text)`：`Connections` 里 `function onMessage(...)`。按现有源码的用法照抄，不要发明新信号名。）
3. **按钮/文案保持**（e2e / button-sweep / 截图脚本按文字找）：
   - 「进入分析」（chooser 里）、「关闭」、「负荷模拟」、「光伏返送详情」、「专业分析」相关按钮的文字都要保持现有值。
   - 现有全体用到的按钮文案，一律沿用。
4. 功能全保留：模式选择（A/B 卡片）、月度汇总/每日详情/空间预览页签、容量规划计算、负荷模拟配置、
   光伏返送详情、月选择、`bridge.drawPreview` 的图片显示、`requestClose` / `windowClosing` 的关闭流程。
5. **不许 emoji**；所有 `theme.<ident>` 必须在 theme_map 里。
6. C5 说的「左侧参数，右侧分析结果与容量规划」布局照做（能改就改；如果现有信息架构不允许大幅挪动，
   至少把「大块 radiobutton / 满屏金色 / 太粗太多」这些廉价的点治了）。

## 输出格式

每个文件：一行 `### 文件: <relative path>` + 一个 ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤15 行「改了什么 / 接口保持」。
