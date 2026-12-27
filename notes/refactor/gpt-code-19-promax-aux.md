### 文件: pro_max/qml/auxiliary/AuxiliaryWindow.qml

```qml
import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts

Window {
    id: root

    required property var api
    required property var skin
    required property string dialogKind

    property int contentPadding: theme.sp5

    signal starting(var snapshot)

    visible: false

    modality: Qt.WindowModal

    flags: Qt.Dialog
           | Qt.WindowTitleHint
           | Qt.WindowCloseButtonHint

    color: theme.bg

    palette.window: theme.bg
    palette.windowText: theme.textPrimary
    palette.base: theme.surfaceInput
    palette.alternateBase: theme.surfaceSubtle
    palette.text: theme.textPrimary
    palette.button: theme.surface
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.accent: theme.accent
    palette.mid: theme.border
    palette.midlight: theme.borderSubtle
    palette.light: theme.surfaceRaised
    palette.dark: theme.borderStrong
    palette.placeholderText: theme.textTertiary

    palette.disabled.windowText: theme.textDisabled
    palette.disabled.text: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.base: theme.disabledBg
    palette.disabled.button: theme.disabledBg

    // 辅助窗共用的 Fluent 面板。
    component Panel: Rectangle {
        color: theme.surface
        radius: theme.radiusPanel

        border.width: 1
        border.color: theme.border
    }

    // 面板内部及底部操作区分隔线。
    component Divider: Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 1

        implicitHeight: 1

        color: theme.borderSubtle
    }

    // 保留标准 Button 的交互、键盘及无障碍语义。
    component ActionButton: Button {
        id: actionControl

        property bool destructive: false

        implicitWidth: Math.max(
            88,
            implicitContentWidth + leftPadding + rightPadding
        )

        implicitHeight: highlighted
                        ? theme.primaryHeight
                        : theme.controlHeight

        Layout.minimumHeight: implicitHeight

        leftPadding: theme.sp4
        rightPadding: theme.sp4
        topPadding: 0
        bottomPadding: 0

        hoverEnabled: true

        font.pixelSize: theme.fControl
        font.weight: highlighted ? Font.DemiBold : Font.Normal

        contentItem: Text {
            text: actionControl.text
            font: actionControl.font

            color: {
                if (!actionControl.enabled)
                    return theme.textDisabled

                if (actionControl.highlighted)
                    return theme.onAccent

                if (actionControl.destructive)
                    return theme.danger

                return theme.textPrimary
            }

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
        }

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!actionControl.enabled)
                    return theme.disabledBg

                if (actionControl.highlighted) {
                    if (actionControl.down)
                        return theme.accentPressed

                    if (actionControl.hovered)
                        return theme.accentHover

                    return theme.accent
                }

                if (actionControl.down)
                    return theme.surfacePressed

                if (actionControl.hovered) {
                    return actionControl.destructive
                           ? theme.dangerBg
                           : theme.surfaceHover
                }

                return theme.surfaceRaised
            }

            border.width: actionControl.visualFocus ? 2 : 1

            border.color: {
                if (!actionControl.enabled)
                    return theme.borderSubtle

                if (actionControl.visualFocus)
                    return theme.focus

                if (actionControl.highlighted)
                    return theme.transparent

                if (actionControl.destructive && actionControl.hovered)
                    return theme.danger

                return actionControl.hovered
                       ? theme.borderStrong
                       : theme.border
            }

            Rectangle {
                anchors.fill: parent
                anchors.margins: 2

                visible: actionControl.visualFocus
                         && actionControl.highlighted

                radius: Math.max(0, theme.radiusCtl - 2)
                color: theme.transparent

                border.width: 1
                border.color: theme.onAccent
            }
        }
    }

    // 使用 Basic 原生下拉指示器和弹出列表，仅重绘输入框外观。
    component FieldCombo: ComboBox {
        id: fieldControl

        implicitHeight: theme.inputHeight

        Layout.minimumHeight: theme.inputHeight

        hoverEnabled: true

        padding: theme.sp2
        leftPadding: theme.sp3
        rightPadding: indicator.width + theme.sp3 * 2

        font.pixelSize: theme.fControl

        palette.button: theme.surfaceInput
        palette.buttonText: theme.textPrimary
        palette.base: theme.surfaceInput
        palette.text: theme.textPrimary
        palette.window: theme.surfaceRaised
        palette.windowText: theme.textPrimary
        palette.highlight: theme.accent
        palette.highlightedText: theme.onAccent

        palette.disabled.button: theme.disabledBg
        palette.disabled.buttonText: theme.textDisabled
        palette.disabled.text: theme.textDisabled

        contentItem: Text {
            text: fieldControl.displayText
            font: fieldControl.font

            color: fieldControl.enabled
                   ? theme.textPrimary
                   : theme.textDisabled

            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignLeft

            elide: Text.ElideRight
        }

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!fieldControl.enabled)
                    return theme.disabledBg

                if (fieldControl.down)
                    return theme.surfacePressed

                if (fieldControl.hovered)
                    return theme.surfaceHover

                return theme.surfaceInput
            }

            border.width: fieldControl.visualFocus ? 2 : 1

            border.color: {
                if (!fieldControl.enabled)
                    return theme.borderSubtle

                if (fieldControl.visualFocus || fieldControl.down)
                    return theme.focus

                return fieldControl.hovered
                       ? theme.borderStrong
                       : theme.border
            }
        }
    }

    function centerOnOwner() {
        const owner = root.transientParent

        if (!owner)
            return

        root.x = Math.round(owner.x + (owner.width - root.width) / 2)
        root.y = Math.round(owner.y + (owner.height - root.height) / 2)
    }

    function notify(titleText, messageText) {
        noticePopup.heading = titleText
        noticePopup.message = messageText
        noticePopup.confirmAction = null
        noticePopup.open()
    }

    function ask(titleText, messageText, callback) {
        noticePopup.heading = titleText
        noticePopup.message = messageText
        noticePopup.confirmAction = callback
        noticePopup.open()
    }

    function cancelDialog() {
        if (root.api)
            root.api.cancel(root.dialogKind)
    }

    onClosing: function(close) {
        root.cancelDialog()
    }

    Shortcut {
        sequence: "Escape"

        enabled: root.visible && !noticePopup.visible

        onActivated: root.cancelDialog()
    }

    Connections {
        target: root.api

        function onOpened(kind, snapshot) {
            if (kind !== root.dialogKind)
                return

            root.starting(snapshot)
            root.centerOnOwner()
            root.show()
            root.raise()
            root.requestActivate()

            if (snapshot.grid && snapshot.grid.warning) {
                root.notify("警告", snapshot.grid.warning)
            }
        }

        function onDismissed(kind) {
            if (kind !== root.dialogKind)
                return

            noticePopup.close()
            root.hide()
        }
    }

    Popup {
        id: noticePopup

        property string heading: ""
        property string message: ""
        property var confirmAction: null

        parent: root.contentItem

        modal: true
        focus: true

        width: Math.min(
            root.width - root.contentPadding * 2,
            430
        )

        x: Math.round((root.width - width) / 2)
        y: Math.round((root.height - height) / 2)

        padding: theme.sp5

        closePolicy: Popup.CloseOnEscape

        background: Rectangle {
            radius: theme.radiusPanel

            color: theme.surfaceRaised

            border.width: 1
            border.color: theme.borderStrong
        }

        contentItem: ColumnLayout {
            spacing: theme.sp4

            Label {
                Layout.fillWidth: true

                text: noticePopup.heading
                color: theme.textPrimary

                font.pixelSize: theme.fDialogTitle
                font.weight: Font.DemiBold

                wrapMode: Text.WordWrap
            }

            ScrollView {
                id: messageScroll

                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.preferredHeight: Math.min(
                    messageLabel.implicitHeight,
                    Math.floor(root.height * 0.48)
                )

                clip: true

                rightPadding: effectiveScrollBarWidth

                contentWidth: availableWidth
                contentHeight: messageLabel.implicitHeight

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                Label {
                    id: messageLabel

                    width: messageScroll.availableWidth

                    text: noticePopup.message
                    color: theme.textSecondary

                    font.pixelSize: theme.fBody

                    wrapMode: Text.Wrap
                }
            }

            Divider {}

            RowLayout {
                Layout.fillWidth: true

                spacing: theme.sp2

                Item {
                    Layout.fillWidth: true
                }

                ActionButton {
                    Layout.minimumWidth: 88

                    visible: noticePopup.confirmAction !== null

                    text: "取消"

                    onClicked: noticePopup.close()
                }

                ActionButton {
                    Layout.minimumWidth: 88

                    text: "确定"

                    highlighted: true

                    onClicked: {
                        const action = noticePopup.confirmAction

                        noticePopup.close()

                        if (action)
                            action()
                    }
                }
            }
        }
    }
}
```

### 文件: pro_max/qml/auxiliary/AuxiliaryHost.qml

```qml
import QtQuick
import QtQuick.Window

Item {
    id: host

    required property var api
    required property var skin

    property var ownerWindow: host.Window.window

    width: 0
    height: 0

    // 光伏返送详情
    PVFeedbackDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

    // 专业分析模式
    ProfessionalModeDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

    // 负荷模拟配置
    SimulationConfigDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

    // 光伏数据月份匹配
    PVMonthMatchDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

    Component.onDestruction: {
        if (host.api)
            host.api.closeActive()
    }
}
```

### 文件: pro_max/qml/auxiliary/ProfessionalModeDialog.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AuxiliaryWindow {
    id: root

    dialogKind: "mode"

    title: "选择专业分析模式"

    minimumWidth: 500
    minimumHeight: 400

    width: 640
    height: 580

    property var statusInfo: ({
        province: "",
        groupCount: "无",
        hasBilling: false
    })

    property string warning: ""

    onStarting: function(snapshot) {
        root.statusInfo = snapshot
        root.warning = ""

        radioA.checked = true
    }

    ButtonGroup {
        id: modeGroup

        exclusive: true
    }

    function selectedMode() {
        if (radioA.checked)
            return "A"

        if (radioB.checked)
            return "B"

        return "C"
    }

    // 每个分析场景将选项与对应说明组合为一个选择区域。
    component ModeOption: RadioButton {
        id: option

        required property string description

        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.preferredWidth: 1

        implicitHeight: Math.max(
            theme.controlHeight,
            implicitContentHeight + topPadding + bottomPadding
        )

        hoverEnabled: true

        leftPadding: indicator.width + theme.sp3 * 2
        rightPadding: theme.sp3
        topPadding: theme.sp3
        bottomPadding: theme.sp3

        font.pixelSize: theme.fBody
        font.weight: checked ? Font.DemiBold : Font.Normal

        Accessible.description: description

        indicator: Rectangle {
            implicitWidth: 18
            implicitHeight: 18

            x: theme.sp3
            y: Math.round((option.height - height) / 2)

            radius: width / 2

            color: {
                if (!option.enabled)
                    return theme.disabledBg

                if (option.checked)
                    return theme.accent

                return theme.surfaceInput
            }

            border.width: option.checked ? 0 : 1

            border.color: option.hovered
                          ? theme.accent
                          : theme.borderStrong

            Rectangle {
                anchors.centerIn: parent

                width: 8
                height: 8

                visible: option.checked

                radius: width / 2

                color: option.enabled
                       ? theme.onAccent
                       : theme.textDisabled
            }
        }

        contentItem: Column {
            spacing: theme.sp1

            Label {
                width: parent.width

                text: option.text

                color: {
                    if (!option.enabled)
                        return theme.textDisabled

                    return option.checked
                           ? theme.accent
                           : theme.textPrimary
                }

                font: option.font

                wrapMode: Text.WordWrap
            }

            Label {
                width: parent.width

                text: option.description

                color: option.enabled
                       ? theme.textSecondary
                       : theme.textDisabled

                font.pixelSize: theme.fCaption

                wrapMode: Text.WordWrap
            }
        }

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (option.down)
                    return theme.surfacePressed

                if (option.checked) {
                    return option.hovered
                           ? theme.selectionHover
                           : theme.selection
                }

                return option.hovered
                       ? theme.surfaceHover
                       : theme.transparent
            }

            border.width: option.visualFocus ? 2 : 1

            border.color: {
                if (option.visualFocus)
                    return theme.focus

                return option.checked
                       ? theme.accent
                       : theme.transparent
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: root.contentPadding

        spacing: theme.sp3

        ScrollView {
            id: scroll

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            clip: true

            rightPadding: effectiveScrollBarWidth

            contentWidth: availableWidth
            contentHeight: sections.implicitHeight

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            ColumnLayout {
                id: sections

                width: scroll.availableWidth

                spacing: theme.sp3

                Label {
                    Layout.fillWidth: true

                    text: "请选择分析场景:"
                    color: theme.textPrimary

                    font.pixelSize: theme.fSectionTitle
                    font.weight: Font.DemiBold
                }

                AuxiliaryWindow.Panel {
                    Layout.fillWidth: true

                    implicitHeight: modeContent.implicitHeight
                                    + theme.sp2 * 2

                    ColumnLayout {
                        id: modeContent

                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top

                        anchors.margins: theme.sp2

                        spacing: theme.sp1

                        ModeOption {
                            id: radioA

                            text: "A:需量管理 / 峰谷套利"

                            description:
                                "A:充放电时段+容量线,适用于需量管理/峰谷套利"

                            checked: true

                            ButtonGroup.group: modeGroup
                        }

                        ModeOption {
                            id: radioB

                            text: "B:纯光伏消纳"

                            description:
                                "B:仅光伏返送存电,无需充放策略和容量线,需输入储能额定功率"

                            ButtonGroup.group: modeGroup
                        }

                        ModeOption {
                            id: radioC

                            text: "C:光伏消纳 + 峰谷套利(混合)"

                            description:
                                "C:光伏充电+峰谷放电,需策略放电时段,可选容量限制"

                            ButtonGroup.group: modeGroup
                        }
                    }
                }

                AuxiliaryWindow.Panel {
                    Layout.fillWidth: true

                    implicitHeight: statusContent.implicitHeight
                                    + theme.sp4 * 2

                    ColumnLayout {
                        id: statusContent

                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top

                        anchors.margins: theme.sp4

                        spacing: theme.sp2

                        Label {
                            Layout.fillWidth: true

                            text: "当前参数状态"
                            color: theme.textPrimary

                            font.pixelSize: theme.fBodyStrong
                            font.weight: Font.DemiBold
                        }

                        AuxiliaryWindow.Divider {}

                        Label {
                            Layout.fillWidth: true

                            text: "当前省份:" + root.statusInfo.province

                            color: theme.textSecondary

                            font.pixelSize: theme.fBody

                            wrapMode: Text.WordWrap
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            spacing: theme.sp4

                            Label {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 1

                                text: "策略组数量:"
                                      + root.statusInfo.groupCount

                                color: theme.textSecondary

                                font.pixelSize: theme.fBody

                                wrapMode: Text.WordWrap
                            }

                            Label {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 1

                                text: "容量线:"
                                      + (root.statusInfo.hasBilling
                                         ? "已设置"
                                         : "未设置")

                                color: root.statusInfo.hasBilling
                                       ? theme.ok
                                       : theme.textSecondary

                                font.pixelSize: theme.fBody

                                wrapMode: Text.WordWrap
                            }
                        }
                    }
                }
            }
        }

        Label {
            Layout.fillWidth: true

            visible: root.warning.length > 0

            text: root.warning
            color: theme.danger

            leftPadding: theme.sp3
            rightPadding: theme.sp3
            topPadding: theme.sp2
            bottomPadding: theme.sp2

            font.pixelSize: theme.fBody
            font.weight: Font.DemiBold

            wrapMode: Text.Wrap

            background: Rectangle {
                radius: theme.radiusCtl

                color: theme.dangerBg
            }
        }

        AuxiliaryWindow.Divider {}

        RowLayout {
            Layout.fillWidth: true

            spacing: theme.sp2

            Item {
                Layout.fillWidth: true
            }

            AuxiliaryWindow.ActionButton {
                Layout.minimumWidth: 100

                text: "取消"

                onClicked: root.cancelDialog()
            }

            AuxiliaryWindow.ActionButton {
                Layout.minimumWidth: 140

                text: "进入分析"

                highlighted: true

                onClicked: {
                    root.warning = root.api.enterMode(
                        root.selectedMode()
                    )
                }
            }
        }
    }
}
```

### 文件: pro_max/qml/auxiliary/PVFeedbackDialog.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AuxiliaryWindow {
    id: root

    dialogKind: "feedback"

    title: "光伏返送详情"

    minimumWidth: 700
    minimumHeight: 440

    width: 800
    height: 560

    property var sheet: ({
        summary: "",
        rows: []
    })

    property var monthOptions: []

    onStarting: function(snapshot) {
        root.monthOptions = snapshot.months
        root.sheet = snapshot.sheet

        monthCombo.currentIndex =
            snapshot.months.length > 0 ? 0 : -1

        table.positionViewAtBeginning()
    }

    // 表头和数据行共用列宽、对齐方式和内边距。
    component FeedbackLine: Row {
        id: line

        required property string dateText
        required property string energyText
        required property string powerText

        property bool isHeader: false

        property int endPadding: theme.sp5

        spacing: 0

        Label {
            width: line.width * 0.32
            height: line.height

            leftPadding: theme.sp4
            rightPadding: theme.sp2

            text: line.dateText

            color: line.isHeader
                   ? theme.textSecondary
                   : theme.textPrimary

            font.pixelSize: line.isHeader
                            ? theme.fTableHeader
                            : theme.fTable

            font.weight: line.isHeader
                         ? Font.DemiBold
                         : Font.Normal

            horizontalAlignment: Text.AlignLeft
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
        }

        Label {
            width: line.width * 0.32
            height: line.height

            leftPadding: theme.sp2
            rightPadding: theme.sp4

            text: line.energyText

            color: line.isHeader
                   ? theme.textSecondary
                   : theme.textPrimary

            font.pixelSize: line.isHeader
                            ? theme.fTableHeader
                            : theme.fTable

            font.weight: line.isHeader
                         ? Font.DemiBold
                         : Font.Normal

            horizontalAlignment: Text.AlignRight
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
        }

        Label {
            width: line.width * 0.36
            height: line.height

            leftPadding: theme.sp2
            rightPadding: line.endPadding

            text: line.powerText

            color: line.isHeader
                   ? theme.textSecondary
                   : theme.textPrimary

            font.pixelSize: line.isHeader
                            ? theme.fTableHeader
                            : theme.fTable

            font.weight: line.isHeader
                         ? Font.DemiBold
                         : Font.Normal

            horizontalAlignment: Text.AlignRight
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: root.contentPadding

        spacing: theme.sp3

        RowLayout {
            Layout.fillWidth: true

            spacing: theme.sp3

            Label {
                text: "选择月份:"
                color: theme.textPrimary

                font.pixelSize: theme.fBody
                font.weight: Font.DemiBold
            }

            AuxiliaryWindow.FieldCombo {
                id: monthCombo

                Layout.preferredWidth: 170

                model: root.monthOptions

                onActivated: {
                    root.sheet = root.api.feedbackSheet(currentText)
                    table.positionViewAtBeginning()
                }
            }

            Item {
                Layout.fillWidth: true
            }
        }

        AuxiliaryWindow.Panel {
            Layout.fillWidth: true

            implicitHeight: summaryText.implicitHeight
                            + theme.sp3 * 2

            color: theme.infoBg

            Rectangle {
                anchors.left: parent.left
                anchors.top: parent.top
                anchors.bottom: parent.bottom

                anchors.leftMargin: theme.sp3
                anchors.topMargin: theme.sp3
                anchors.bottomMargin: theme.sp3

                width: 3

                radius: width / 2

                color: theme.accent
            }

            Label {
                id: summaryText

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter

                anchors.leftMargin: theme.sp3 * 2 + 3
                anchors.rightMargin: theme.sp4

                text: root.sheet.summary || ""

                color: theme.accent

                font.pixelSize: theme.fBodyStrong
                font.weight: Font.DemiBold

                wrapMode: Text.WordWrap
            }
        }

        AuxiliaryWindow.Panel {
            id: tablePanel

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            readonly property int lastColumnPadding:
                theme.sp4 + tableBar.width

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1

                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: theme.rowHeight
                                            + theme.sp1

                    topLeftRadius: Math.max(0, theme.radiusPanel - 1)
                    topRightRadius: Math.max(0, theme.radiusPanel - 1)

                    color: theme.surfaceSubtle

                    FeedbackLine {
                        anchors.fill: parent

                        isHeader: true

                        dateText: "日期"
                        energyText: "返送电量 (kWh)"
                        powerText: "最大返送功率 (kW)"

                        endPadding: tablePanel.lastColumnPadding
                    }
                }

                AuxiliaryWindow.Divider {
                    color: theme.border
                }

                ListView {
                    id: table

                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 0

                    clip: true

                    model: root.sheet.rows || []

                    boundsBehavior: Flickable.StopAtBounds

                    ScrollBar.vertical: ScrollBar {
                        id: tableBar
                    }

                    delegate: Rectangle {
                        id: feedbackRow

                        required property int index
                        required property var modelData

                        width: table.width
                        height: theme.rowHeight

                        color: {
                            if (rowHover.hovered)
                                return theme.surfaceHover

                            return index % 2 === 0
                                   ? theme.surface
                                   : theme.surfaceSubtle
                        }

                        HoverHandler {
                            id: rowHover
                        }

                        FeedbackLine {
                            anchors.fill: parent

                            dateText: feedbackRow.modelData.date
                            energyText: feedbackRow.modelData.energy
                            powerText: feedbackRow.modelData.power

                            endPadding: tablePanel.lastColumnPadding
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 1

                            color: theme.borderSubtle
                        }
                    }
                }

                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: theme.sp1
                }
            }
        }

        AuxiliaryWindow.Divider {}

        RowLayout {
            Layout.fillWidth: true

            spacing: theme.sp2

            Item {
                Layout.fillWidth: true
            }

            AuxiliaryWindow.ActionButton {
                Layout.minimumWidth: 112

                text: "确定"

                highlighted: true

                onClicked: root.api.acceptFeedback()
            }
        }
    }
}
```

### 文件: pro_max/qml/auxiliary/PVMonthMatchDialog.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AuxiliaryWindow {
    id: root

    dialogKind: "match"

    title: "光伏数据月份匹配"

    minimumWidth: 650
    minimumHeight: 420

    width: 820
    height: 560

    property var loadRows: []
    property var pvOptions: []

    property var selectedIndexes: []
    property var checkedRows: []

    property int selectionAnchor: -1

    function isSelected(index) {
        return selectedIndexes.indexOf(index) >= 0
    }

    function setChecked(index, checked) {
        const next = checkedRows.slice()

        next[index] = checked

        checkedRows = next
    }

    function selectRow(index, modifiers) {
        const ctrl = (modifiers & Qt.ControlModifier) !== 0
        const shift = (modifiers & Qt.ShiftModifier) !== 0

        let next = ctrl ? selectedIndexes.slice() : []

        if (shift && selectionAnchor >= 0) {
            const first = Math.min(index, selectionAnchor)
            const last = Math.max(index, selectionAnchor)

            for (let i = first; i <= last; ++i) {
                if (next.indexOf(i) < 0)
                    next.push(i)
            }
        } else {
            const position = next.indexOf(index)

            if (ctrl && position >= 0)
                next.splice(position, 1)
            else
                next.push(index)

            selectionAnchor = index
        }

        selectedIndexes = next

        loadList.currentIndex = index
        loadList.forceActiveFocus()
    }

    function selectAllRows() {
        const next = []

        for (let i = 0; i < loadRows.length; ++i)
            next.push(i)

        selectedIndexes = next
    }

    onStarting: function(snapshot) {
        root.loadRows = snapshot.rows
        root.pvOptions = snapshot.pvMonths

        root.selectedIndexes = []
        root.selectionAnchor = -1

        const checked = []

        for (let i = 0; i < snapshot.rows.length; ++i)
            checked.push(true)

        root.checkedRows = checked

        pvCombo.currentIndex =
            snapshot.pvMonths.length > 0 ? 0 : -1

        loadList.currentIndex = -1
        pvList.currentIndex = -1

        loadList.positionViewAtBeginning()
        pvList.positionViewAtBeginning()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: root.contentPadding

        spacing: theme.sp3

        Label {
            Layout.fillWidth: true

            text: "请匹配客供负荷月份与光伏发电量月份："

            color: theme.textPrimary

            font.pixelSize: theme.fSectionTitle
            font.weight: Font.DemiBold

            wrapMode: Text.WordWrap
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            spacing: theme.sp3

            // 左侧：负荷月份、勾选状态与匹配结果。
            AuxiliaryWindow.Panel {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 340
                Layout.minimumWidth: 0

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: theme.sp3

                    spacing: theme.sp2

                    Label {
                        Layout.fillWidth: true
                        Layout.preferredHeight: theme.controlHeight

                        leftPadding: theme.sp1

                        text: "客供负荷月份"

                        color: theme.textPrimary

                        font.pixelSize: theme.fBodyStrong
                        font.weight: Font.DemiBold

                        verticalAlignment: Text.AlignVCenter
                    }

                    AuxiliaryWindow.Divider {}

                    ListView {
                        id: loadList

                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: 0

                        clip: true

                        model: root.loadRows

                        spacing: theme.sp1

                        boundsBehavior: Flickable.StopAtBounds

                        ScrollBar.vertical: ScrollBar {
                            id: loadBar
                        }

                        Keys.onPressed: function(event) {
                            if (event.key === Qt.Key_A
                                    && (event.modifiers
                                        & Qt.ControlModifier)) {
                                root.selectAllRows()
                                event.accepted = true
                            }
                        }

                        delegate: Rectangle {
                            id: loadDelegate

                            required property int index
                            required property var modelData

                            readonly property bool selected:
                                root.isSelected(index)

                            width: loadList.width
                            height: theme.rowHeight + theme.sp2

                            radius: theme.radiusCtl

                            color: {
                                if (selected) {
                                    return loadHover.hovered
                                           ? theme.selectionHover
                                           : theme.selection
                                }

                                return loadHover.hovered
                                       ? theme.surfaceHover
                                       : theme.transparent
                            }

                            border.width: selected
                                          && loadList.activeFocus
                                          && loadList.currentIndex === index
                                          ? 1
                                          : 0

                            border.color: theme.focus

                            HoverHandler {
                                id: loadHover
                            }

                            Rectangle {
                                anchors.left: parent.left
                                anchors.verticalCenter: parent.verticalCenter

                                anchors.leftMargin: theme.sp1

                                visible: loadDelegate.selected

                                width: 3
                                height: parent.height - theme.sp3 * 2

                                radius: width / 2

                                color: theme.accent
                            }

                            RowLayout {
                                anchors.fill: parent

                                anchors.leftMargin: theme.sp2
                                anchors.rightMargin: theme.sp2
                                                     + loadBar.width

                                spacing: theme.sp1

                                CheckBox {
                                    id: includeCheck

                                    implicitHeight: theme.controlHeight

                                    hoverEnabled: true

                                    checked:
                                        root.checkedRows[
                                            loadDelegate.index
                                        ] === true

                                    palette.highlight: theme.accent
                                    palette.button: theme.surfaceInput
                                    palette.buttonText: theme.textPrimary

                                    onToggled: {
                                        root.setChecked(
                                            loadDelegate.index,
                                            checked
                                        )
                                    }
                                }

                                Item {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Layout.minimumWidth: 0

                                    Label {
                                        anchors.fill: parent

                                        text: loadDelegate.modelData.loadMonth
                                              + "  →  "
                                              + loadDelegate.modelData.matched

                                        color: loadDelegate.selected
                                               ? theme.accent
                                               : theme.textPrimary

                                        font.pixelSize: theme.fBody

                                        font.weight: loadDelegate.selected
                                                     ? Font.DemiBold
                                                     : Font.Normal

                                        verticalAlignment: Text.AlignVCenter

                                        elide: Text.ElideRight
                                    }

                                    MouseArea {
                                        anchors.fill: parent

                                        onClicked: function(mouse) {
                                            root.selectRow(
                                                loadDelegate.index,
                                                mouse.modifiers
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // 保留原有匹配方向与文字。
            Label {
                Layout.preferredWidth: 32
                Layout.alignment: Qt.AlignVCenter

                text: "→\n匹\n配"

                color: theme.accent

                font.pixelSize: theme.fBodyStrong
                font.weight: Font.DemiBold

                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }

            // 右侧：光伏月份选择与应用操作。
            AuxiliaryWindow.Panel {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 300
                Layout.minimumWidth: 0

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: theme.sp3

                    spacing: theme.sp2

                    Label {
                        Layout.fillWidth: true
                        Layout.preferredHeight: theme.controlHeight

                        leftPadding: theme.sp1

                        text: "光伏发电量月份"

                        color: theme.textPrimary

                        font.pixelSize: theme.fBodyStrong
                        font.weight: Font.DemiBold

                        verticalAlignment: Text.AlignVCenter
                    }

                    AuxiliaryWindow.Divider {}

                    Label {
                        Layout.fillWidth: true

                        leftPadding: theme.sp1
                        rightPadding: theme.sp1

                        text: "为每个负荷月份选择对应的光伏月份:"

                        color: theme.textSecondary

                        font.pixelSize: theme.fCaption

                        wrapMode: Text.WordWrap
                    }

                    AuxiliaryWindow.FieldCombo {
                        id: pvCombo

                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        model: root.pvOptions
                    }

                    AuxiliaryWindow.ActionButton {
                        Layout.fillWidth: true

                        text: "应用匹配"

                        onClicked: {
                            root.loadRows = root.api.applyMatch(
                                root.selectedIndexes,
                                pvCombo.currentIndex
                            )
                        }
                    }

                    AuxiliaryWindow.Divider {
                        Layout.topMargin: theme.sp1
                    }

                    ListView {
                        id: pvList

                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: 0

                        clip: true

                        model: root.pvOptions

                        spacing: theme.sp1

                        boundsBehavior: Flickable.StopAtBounds

                        ScrollBar.vertical: ScrollBar {
                            id: pvBar
                        }

                        delegate: ItemDelegate {
                            id: pvDelegate

                            required property int index
                            required property string modelData

                            width: pvList.width
                            height: theme.rowHeight + theme.sp1

                            leftPadding: theme.sp3
                            rightPadding: theme.sp2 + pvBar.width
                            topPadding: 0
                            bottomPadding: 0

                            text: modelData

                            highlighted: pvList.currentIndex === index

                            hoverEnabled: true

                            font.pixelSize: theme.fBody

                            font.weight: highlighted
                                         ? Font.DemiBold
                                         : Font.Normal

                            contentItem: Text {
                                text: pvDelegate.text
                                font: pvDelegate.font

                                color: pvDelegate.highlighted
                                       ? theme.accent
                                       : theme.textPrimary

                                horizontalAlignment: Text.AlignLeft
                                verticalAlignment: Text.AlignVCenter

                                elide: Text.ElideRight
                            }

                            background: Rectangle {
                                radius: theme.radiusCtl

                                color: {
                                    if (pvDelegate.down)
                                        return theme.surfacePressed

                                    if (pvDelegate.highlighted) {
                                        return pvDelegate.hovered
                                               ? theme.selectionHover
                                               : theme.selection
                                    }

                                    return pvDelegate.hovered
                                           ? theme.surfaceHover
                                           : theme.transparent
                                }

                                border.width: pvDelegate.visualFocus ? 1 : 0
                                border.color: theme.focus

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.verticalCenter:
                                        parent.verticalCenter

                                    anchors.leftMargin: theme.sp1

                                    visible: pvDelegate.highlighted

                                    width: 3
                                    height: parent.height - theme.sp2 * 2

                                    radius: width / 2

                                    color: theme.accent
                                }
                            }

                            onClicked: pvList.currentIndex = index
                        }
                    }
                }
            }
        }

        AuxiliaryWindow.Divider {}

        RowLayout {
            Layout.fillWidth: true

            spacing: theme.sp2

            AuxiliaryWindow.ActionButton {
                text: "自动匹配"

                onClicked: {
                    root.loadRows = root.api.autoMatch()
                }
            }

            Item {
                Layout.fillWidth: true
            }

            AuxiliaryWindow.ActionButton {
                Layout.minimumWidth: 104

                text: "确认"

                highlighted: true

                onClicked: {
                    root.api.acceptMatch(root.checkedRows)
                }
            }

            AuxiliaryWindow.ActionButton {
                Layout.minimumWidth: 104

                text: "取消"

                onClicked: root.cancelDialog()
            }
        }
    }
}
```

### 文件: pro_max/qml/auxiliary/SimulationConfigDialog.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AuxiliaryWindow {
    id: root

    dialogKind: "simulation"

    title: "负荷模拟配置"

    minimumWidth: 650
    minimumHeight: 460

    width: 760
    height: 690

    property var yearOptions: []
    property var strategyOptions: []

    property var gridData: ({
        rows: [],
        sources: [],
        hint: "",
        warning: ""
    })

    property bool canRestore: false

    function updateGrid(grid, showWarning) {
        if (!grid || grid.rows === undefined)
            return

        root.gridData = grid

        if (showWarning && grid.warning)
            root.notify("警告", grid.warning)
    }

    onStarting: function(snapshot) {
        root.yearOptions = snapshot.years
        root.strategyOptions = snapshot.strategies

        root.canRestore = snapshot.canRestore

        yearCombo.currentIndex = 0
        averageAll.checked = false

        root.updateGrid(snapshot.grid, false)

        gridScroll.contentItem.contentY = 0
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: root.contentPadding

        spacing: theme.sp3

        RowLayout {
            Layout.fillWidth: true

            spacing: theme.sp3

            Label {
                text: "目标年份:"

                color: theme.textPrimary

                font.pixelSize: theme.fBody
                font.weight: Font.DemiBold
            }

            AuxiliaryWindow.FieldCombo {
                id: yearCombo

                Layout.preferredWidth: 210

                model: root.yearOptions

                onActivated: {
                    const grid = root.api.simulationYear(currentText)

                    root.updateGrid(grid, true)

                    gridScroll.contentItem.contentY = 0
                }
            }

            Item {
                Layout.fillWidth: true
            }
        }

        AuxiliaryWindow.Panel {
            id: gridPanel

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            // 表头和编辑行使用完全相同的列宽与列间距。
            readonly property int monthColumnWidth: 64
            readonly property int statusColumnWidth: 92
            readonly property int sourceColumnWidth: 130

            readonly property int columnSpacing: theme.sp3
            readonly property int horizontalInset: theme.sp3

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1

                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: theme.rowHeight
                                            + theme.sp1

                    topLeftRadius: Math.max(0, theme.radiusPanel - 1)
                    topRightRadius: Math.max(0, theme.radiusPanel - 1)

                    color: theme.surfaceSubtle

                    RowLayout {
                        anchors.fill: parent

                        anchors.leftMargin: gridPanel.horizontalInset

                        anchors.rightMargin:
                            gridPanel.horizontalInset
                            + gridScroll.rightPadding

                        spacing: gridPanel.columnSpacing

                        Label {
                            Layout.preferredWidth:
                                gridPanel.monthColumnWidth

                            text: "月份"

                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            verticalAlignment: Text.AlignVCenter
                        }

                        Label {
                            Layout.preferredWidth:
                                gridPanel.statusColumnWidth

                            text: "状态"

                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }

                        Label {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0

                            text: "模拟策略"

                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            verticalAlignment: Text.AlignVCenter

                            elide: Text.ElideRight
                        }

                        Label {
                            Layout.preferredWidth:
                                gridPanel.sourceColumnWidth

                            text: "源月份"

                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                }

                AuxiliaryWindow.Divider {
                    color: theme.border
                }

                ScrollView {
                    id: gridScroll

                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 0

                    clip: true

                    rightPadding: effectiveScrollBarWidth

                    contentWidth: availableWidth
                    contentHeight: gridContent.implicitHeight

                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                    Column {
                        id: gridContent

                        width: gridScroll.availableWidth

                        spacing: 0

                        Label {
                            width: parent.width

                            visible: !!root.gridData.hint

                            text: root.gridData.hint || ""

                            color: theme.info

                            leftPadding: theme.sp4
                            rightPadding: theme.sp4
                            topPadding: theme.sp3
                            bottomPadding: theme.sp3

                            font.pixelSize: theme.fBody

                            wrapMode: Text.WordWrap

                            background: Rectangle {
                                color: theme.infoBg
                            }
                        }

                        Repeater {
                            model: root.gridData.rows || []

                            delegate: Rectangle {
                                id: monthRow

                                required property int index
                                required property var modelData

                                width: gridScroll.availableWidth

                                height: theme.inputHeight
                                        + theme.sp1 * 2

                                color: {
                                    if (monthHover.hovered)
                                        return theme.surfaceHover

                                    return index % 2 === 0
                                           ? theme.surface
                                           : theme.surfaceSubtle
                                }

                                HoverHandler {
                                    id: monthHover
                                }

                                RowLayout {
                                    anchors.fill: parent

                                    anchors.leftMargin:
                                        gridPanel.horizontalInset

                                    anchors.rightMargin:
                                        gridPanel.horizontalInset

                                    spacing: gridPanel.columnSpacing

                                    Label {
                                        Layout.preferredWidth:
                                            gridPanel.monthColumnWidth

                                        text: monthRow.modelData.month
                                              + "月"

                                        color: theme.textPrimary

                                        font.pixelSize: theme.fTable
                                        font.weight: Font.DemiBold

                                        verticalAlignment: Text.AlignVCenter

                                        elide: Text.ElideRight
                                    }

                                    Item {
                                        Layout.preferredWidth:
                                            gridPanel.statusColumnWidth

                                        Layout.fillHeight: true

                                        Rectangle {
                                            anchors.centerIn: parent

                                            width: Math.min(
                                                parent.width,
                                                statusLabel.implicitWidth
                                                + theme.sp3 * 2
                                            )

                                            height: Math.min(
                                                parent.height,
                                                statusLabel.implicitHeight
                                                + theme.sp1 * 2
                                            )

                                            radius: theme.radiusCtl

                                            color:
                                                monthRow.modelData.existing
                                                ? theme.okBg
                                                : theme.dangerBg

                                            Label {
                                                id: statusLabel

                                                anchors.centerIn: parent

                                                text:
                                                    monthRow.modelData.existing
                                                    ? "已有数据"
                                                    : "缺失"

                                                color:
                                                    monthRow.modelData.existing
                                                    ? theme.ok
                                                    : theme.danger

                                                font.pixelSize: theme.fCaption
                                                font.weight: Font.DemiBold

                                                horizontalAlignment:
                                                    Text.AlignHCenter

                                                verticalAlignment:
                                                    Text.AlignVCenter
                                            }
                                        }
                                    }

                                    AuxiliaryWindow.FieldCombo {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        enabled:
                                            !monthRow.modelData.existing

                                        model: root.strategyOptions

                                        currentIndex:
                                            monthRow.modelData.strategyIndex

                                        font.pixelSize: theme.fTable

                                        onActivated: {
                                            root.api.simulationStrategy(
                                                monthRow.modelData.month,
                                                currentIndex
                                            )
                                        }
                                    }

                                    AuxiliaryWindow.FieldCombo {
                                        Layout.preferredWidth:
                                            gridPanel.sourceColumnWidth

                                        model: root.gridData.sources || []

                                        currentIndex:
                                            monthRow.modelData.sourceIndex

                                        font.pixelSize: theme.fTable

                                        onActivated: {
                                            root.api.simulationSource(
                                                monthRow.modelData.month,
                                                currentIndex
                                            )
                                        }
                                    }
                                }

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.bottom: parent.bottom

                                    height: 1

                                    color: theme.borderSubtle
                                }
                            }
                        }
                    }
                }

                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: theme.sp1
                }
            }
        }

        // 批量模拟操作与编辑表格相邻。
        RowLayout {
            Layout.fillWidth: true

            spacing: theme.sp4

            AuxiliaryWindow.ActionButton {
                text: "自动推荐"

                onClicked: {
                    const response = root.api.simulationRecommend()

                    if (!response || !response.grid)
                        return

                    root.updateGrid(response.grid, false)

                    root.notify(response.title, response.message)
                }
            }

            CheckBox {
                id: averageAll

                implicitHeight: theme.controlHeight

                text: "全部缺失月份使用平均曲线"

                hoverEnabled: true

                font.pixelSize: theme.fBody
                font.weight: Font.DemiBold

                palette.highlight: theme.accent
                palette.button: theme.surfaceInput
                palette.buttonText: theme.textPrimary
                palette.windowText: theme.textPrimary

                onToggled: {
                    const grid = root.api.simulationAverageAll(checked)

                    root.updateGrid(grid, true)
                }
            }

            Item {
                Layout.fillWidth: true
            }
        }

        AuxiliaryWindow.Divider {}

        // 恢复操作与提交操作分置，降低误操作概率。
        RowLayout {
            Layout.fillWidth: true

            spacing: theme.sp2

            AuxiliaryWindow.ActionButton {
                text: "恢复原始数据"

                enabled: root.canRestore

                destructive: true

                onClicked: {
                    root.ask(
                        "确认",
                        "确定要恢复为原始数据,清除所有模拟结果吗?",
                        function() {
                            if (root.api.restoreSimulation())
                                root.canRestore = false
                        }
                    )
                }
            }

            Item {
                Layout.fillWidth: true
            }

            AuxiliaryWindow.ActionButton {
                Layout.minimumWidth: 104

                text: "取消"

                onClicked: root.cancelDialog()
            }

            AuxiliaryWindow.ActionButton {
                Layout.minimumWidth: 104

                text: "确定"

                highlighted: true

                onClicked: {
                    const warning = root.api.acceptSimulation()

                    if (warning)
                        root.notify("警告", warning)
                }
            }
        }
    }
}
```

### 改了什么 / 接口保持

- **辅助窗基类**：统一 Fluent 调色板、面板、分隔线、主次按钮、下拉框及通知确认弹层，使用 QML 内联组件复用，无须新增文件。
- **辅助窗宿主**：保持四个实例、`ownerWindow`、`transientParent` 和销毁清理逻辑。
- **专业分析模式**：将模式与说明合并为可选卡片，强化选中态、参数状态及警告信息层级。
- **光伏返送详情**：统一摘要区、表头、数字列对齐、斑马行、悬停态与滚动条预留空间。
- **月份匹配**：双栏面板、系统蓝选择态，保留勾选、Ctrl/Shift 多选及 Ctrl+A 逻辑。
- **模拟配置**：统一编辑表格列宽、状态标签和批量操作区，恢复操作与提交操作分置。
- **接口保持**：原有属性、`starting(snapshot)` 信号、函数、API 调用、窗口尺寸及文案均保留。
- **主题约束**：仅引用所列 theme token，移除 `theme.ctlSm/ctlMd`，不使用 emoji 或禁用箭头字符。
- **验证说明**：以上为完整源码重构，尚未在实际 PySide6 6.11 工程中执行加载及截图 sweep 验证。