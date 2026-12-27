# LoomGrid UI 重构 · 批 13：Pro Max 辅助窗（auxiliary/*）

你是 LoomGrid Pro Max（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
Pro Max 的主窗/映射/确认/欢迎层/专业分析/预览家族/策略管理都已按《LoomGrid Fluent Workspace 1.0》重构完。
最后一批：**Pro Max 的辅助窗 6 个文件**（完整文件）——
`AuxiliaryWindow.qml`（辅助窗基类）、`AuxiliaryHost.qml`（宿主，实例化 4 个对话框）、
`ProfessionalModeDialog.qml`、`PVFeedbackDialog.qml`、`PVMonthMatchDialog.qml`、`SimulationConfigDialog.qml`。

设计规范把它们归在「所有次级编辑器及未出现在截图中的辅助弹窗」：**沿用同一套 Fluent 语言**
（中性灰阶 + 系统蓝；细边框；字阶 fCaption/fBody/fSectionTitle…；圆角 radiusCtl/radiusPanel；两档间距 sp1..sp7）。

## 已落地的 theme token（`theme.*`）

- 颜色：`bg surface surfaceRaised surfaceSubtle surfaceInput surfaceHover surfacePressed border borderSubtle borderStrong
  textPrimary textSecondary textTertiary textDisabled accent accentHover accentPressed onAccent selection selectionHover
  selectionInactive focus disabledBg danger dangerBg dangerFill onDanger warn warnBg ok okBg info infoBg transparent`
- 字阶：`fDisplay fPageTitle fDialogTitle fSectionTitle fBody fBodyStrong fControl fTable fTableHeader fCaption fMetric fMono fStatus`
- 间距 `sp1..sp7`；圆角 `radiusWork radiusCtl radiusMenu radiusPanel`；度量 `controlHeight 32 primaryHeight 36 rowHeight 32 toolbarHeight 44 menuBarHeight 30 statusBarHeight 26 tabHeight 38 inputHeight 32 compact`
- `skin.*` 别名（app.skin）：`bg0 bg1 bg2 text0 text1 accent line0 danger fsBody fsSmall radMd accentWarm` 等。

## 现有源码（要被你重写的 6 个文件全文）



### pro_max/qml/auxiliary/AuxiliaryWindow.qml（191 行）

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

    property int contentPadding: 24

    signal starting(var snapshot)

    visible: false

    modality: Qt.WindowModal

    flags: Qt.Dialog
           | Qt.WindowTitleHint
           | Qt.WindowCloseButtonHint

    color: skin.bg0

    palette.window: skin.bg0
    palette.windowText: skin.text0
    palette.base: skin.bg1
    palette.alternateBase: skin.bg2
    palette.text: skin.text0
    palette.button: skin.bg2
    palette.buttonText: skin.text0
    palette.highlight: skin.accent
    palette.highlightedText: skin.bg0
    palette.mid: skin.line0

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

        width: Math.min(root.width - 48, 430)

        x: Math.round((root.width - width) / 2)
        y: Math.round((root.height - height) / 2)

        padding: 20

        closePolicy: Popup.CloseOnEscape

        background: Rectangle {
            radius: root.skin.radMd
            color: root.skin.bg1
            border.color: root.skin.line0
            border.width: 1
        }

        contentItem: ColumnLayout {
            spacing: 16

            Label {
                Layout.fillWidth: true

                text: noticePopup.heading
                color: root.skin.text0

                font.pixelSize: root.skin.fsBody
                font.bold: true
            }

            Label {
                Layout.fillWidth: true

                text: noticePopup.message
                color: root.skin.text1

                wrapMode: Text.WordWrap
                font.pixelSize: root.skin.fsBody
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                Button {
                    implicitHeight: theme.ctlMd
                    visible: noticePopup.confirmAction !== null

                    text: "取消"

                    onClicked: noticePopup.close()
                }

                Button {
                    implicitHeight: theme.ctlMd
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


### pro_max/qml/auxiliary/AuxiliaryHost.qml（48 行）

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

    PVFeedbackDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

    ProfessionalModeDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

    SimulationConfigDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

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


### pro_max/qml/auxiliary/ProfessionalModeDialog.qml（301 行）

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

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: root.contentPadding

        spacing: 12

        ScrollView {
            id: scroll

            Layout.fillWidth: true
            Layout.fillHeight: true

            clip: true

            contentWidth: availableWidth

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            ColumnLayout {
                width: scroll.availableWidth
                spacing: 12

                Label {
                    Layout.fillWidth: true

                    text: "请选择分析场景:"
                    color: root.skin.text0

                    font.pixelSize: root.skin.fsBody
                    font.bold: true
                }

                Rectangle {
                    Layout.fillWidth: true

                    implicitHeight: modeContent.implicitHeight + 24

                    color: root.skin.bg1
                    border.color: root.skin.line0

                    radius: root.skin.radMd

                    ColumnLayout {
                        id: modeContent

                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top

                        anchors.margins: 12

                        spacing: 3

                        RadioButton {
                            implicitHeight: theme.ctlSm
                            id: radioA

                            Layout.fillWidth: true

                            text: "A:需量管理 / 峰谷套利"

                            checked: true

                            ButtonGroup.group: modeGroup

                            font.pixelSize: root.skin.fsBody
                            font.bold: checked
                        }

                        RadioButton {
                            implicitHeight: theme.ctlSm
                            id: radioB

                            Layout.fillWidth: true

                            text: "B:纯光伏消纳"

                            ButtonGroup.group: modeGroup

                            font.pixelSize: root.skin.fsBody
                            font.bold: checked
                        }

                        RadioButton {
                            implicitHeight: theme.ctlSm
                            id: radioC

                            Layout.fillWidth: true

                            text: "C:光伏消纳 + 峰谷套利(混合)"

                            ButtonGroup.group: modeGroup

                            font.pixelSize: root.skin.fsBody
                            font.bold: checked
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 1

                            Layout.topMargin: 6
                            Layout.bottomMargin: 6

                            color: root.skin.line0
                        }

                        Repeater {
                            model: [
                                "A:充放电时段+容量线,适用于需量管理/峰谷套利",
                                "B:仅光伏返送存电,无需充放策略和容量线,需输入储能额定功率",
                                "C:光伏充电+峰谷放电,需策略放电时段,可选容量限制"
                            ]

                            delegate: Label {
                                required property string modelData

                                Layout.fillWidth: true

                                text: modelData
                                color: root.skin.text1

                                wrapMode: Text.WordWrap

                                font.pixelSize: root.skin.fsSmall
                            }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true

                    implicitHeight: statusContent.implicitHeight + 28

                    color: root.skin.bg1

                    border.color: root.skin.line0

                    radius: root.skin.radMd

                    ColumnLayout {
                        id: statusContent

                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top

                        anchors.margins: 14

                        spacing: 8

                        Label {
                            text: "当前参数状态"

                            color: root.skin.text0

                            font.pixelSize: root.skin.fsBody
                            font.bold: true
                        }

                        Label {
                            Layout.fillWidth: true

                            text: "当前省份:" + root.statusInfo.province

                            color: root.skin.text1

                            wrapMode: Text.WordWrap

                            font.pixelSize: root.skin.fsBody
                        }

                        Label {
                            text: "策略组数量:" + root.statusInfo.groupCount

                            color: root.skin.text1

                            font.pixelSize: root.skin.fsBody
                        }

                        Label {
                            text: "容量线:"
                                  + (root.statusInfo.hasBilling
                                     ? "已设置"
                                     : "未设置")

                            color: root.skin.text1

                            font.pixelSize: root.skin.fsBody
                        }
                    }
                }

                Label {
                    Layout.fillWidth: true

                    visible: root.warning.length > 0

                    text: root.warning

                    color: root.skin.danger

                    wrapMode: Text.WordWrap

                    font.pixelSize: root.skin.fsBody
                    font.bold: true
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 10

            Item {
                Layout.fillWidth: true
            }

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumHeight: theme.ctlMd
                Layout.minimumWidth: 100

                text: "取消"

                font.pixelSize: root.skin.fsBody

                onClicked: root.cancelDialog()
            }

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumHeight: theme.ctlMd
                Layout.minimumWidth: 140

                text: "进入分析"

                highlighted: true

                font.pixelSize: root.skin.fsBody
                font.bold: true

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


### pro_max/qml/auxiliary/PVFeedbackDialog.qml（280 行）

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

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: root.contentPadding

        spacing: 12

        RowLayout {
            Layout.fillWidth: true

            spacing: 12

            Label {
                text: "选择月份:"
                color: root.skin.text0

                font.pixelSize: root.skin.fsBody
            }

            ComboBox {
                id: monthCombo

                Layout.preferredWidth: 170
                Layout.minimumHeight: 36

                model: root.monthOptions

                font.pixelSize: root.skin.fsBody

                onActivated: {
                    root.sheet = root.api.feedbackSheet(currentText)
                    table.positionViewAtBeginning()
                }
            }

            Item {
                Layout.fillWidth: true
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: summaryText.implicitHeight + 28

            radius: root.skin.radMd

            color: root.skin.bg1
            border.color: root.skin.line0

            Label {
                id: summaryText

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter

                anchors.leftMargin: 14
                anchors.rightMargin: 14

                text: root.sheet.summary || ""

                color: root.skin.accent

                wrapMode: Text.WordWrap

                font.pixelSize: root.skin.fsBody
                font.bold: true
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true

            radius: root.skin.radMd

            color: root.skin.bg1
            border.color: root.skin.line0

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1

                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 42

                    color: root.skin.bg2

                    Row {
                        anchors.fill: parent

                        Label {
                            width: parent.width * 0.32
                            height: parent.height

                            leftPadding: 16

                            text: "日期"
                            color: root.skin.text0

                            verticalAlignment: Text.AlignVCenter

                            font.pixelSize: root.skin.fsBody
                            font.bold: true
                        }

                        Label {
                            width: parent.width * 0.32
                            height: parent.height

                            rightPadding: 16

                            text: "返送电量 (kWh)"
                            color: root.skin.text0

                            horizontalAlignment: Text.AlignRight
                            verticalAlignment: Text.AlignVCenter

                            font.pixelSize: root.skin.fsBody
                            font.bold: true
                        }

                        Label {
                            width: parent.width * 0.36
                            height: parent.height

                            rightPadding: 24

                            text: "最大返送功率 (kW)"
                            color: root.skin.text0

                            horizontalAlignment: Text.AlignRight
                            verticalAlignment: Text.AlignVCenter

                            font.pixelSize: root.skin.fsBody
                            font.bold: true
                        }
                    }
                }

                ListView {
                    id: table

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    clip: true

                    model: root.sheet.rows || []

                    boundsBehavior: Flickable.StopAtBounds

                    ScrollBar.vertical: ScrollBar {}

                    delegate: Rectangle {
                        required property int index
                        required property var modelData

                        width: table.width
                        height: 38

                        color: index % 2 === 0
                               ? root.skin.bg1
                               : root.skin.bg2

                        Row {
                            anchors.fill: parent

                            Label {
                                width: parent.width * 0.32
                                height: parent.height

                                leftPadding: 16

                                text: modelData.date

                                color: root.skin.text0
                                elide: Text.ElideRight

                                verticalAlignment: Text.AlignVCenter

                                font.pixelSize: root.skin.fsBody
                            }

                            Label {
                                width: parent.width * 0.32
                                height: parent.height

                                rightPadding: 16

                                text: modelData.energy
                                color: root.skin.text0

                                horizontalAlignment: Text.AlignRight
                                verticalAlignment: Text.AlignVCenter

                                font.pixelSize: root.skin.fsBody
                            }

                            Label {
                                width: parent.width * 0.36
                                height: parent.height

                                rightPadding: 24

                                text: modelData.power
                                color: root.skin.text0

                                horizontalAlignment: Text.AlignRight
                                verticalAlignment: Text.AlignVCenter

                                font.pixelSize: root.skin.fsBody
                            }
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Item {
                Layout.fillWidth: true
            }

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumWidth: 112
                Layout.minimumHeight: theme.ctlMd

                text: "确定"

                highlighted: true

                font.pixelSize: root.skin.fsBody
                font.bold: true

                onClicked: root.api.acceptFeedback()
            }
        }
    }
}

```


### pro_max/qml/auxiliary/PVMonthMatchDialog.qml（440 行）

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

        spacing: 12

        Label {
            Layout.fillWidth: true

            text: "请匹配客供负荷月份与光伏发电量月份："

            color: root.skin.text0

            font.pixelSize: root.skin.fsBody
            font.bold: true
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true

            spacing: 12

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 340

                color: root.skin.bg1

                border.color: root.skin.line0
                radius: root.skin.radMd

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12

                    spacing: 10

                    Label {
                        Layout.fillWidth: true

                        text: "客供负荷月份"

                        color: root.skin.text0

                        font.pixelSize: root.skin.fsBody
                        font.bold: true
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 1

                        color: root.skin.line0
                    }

                    ListView {
                        id: loadList

                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        clip: true

                        model: root.loadRows

                        boundsBehavior: Flickable.StopAtBounds

                        ScrollBar.vertical: ScrollBar {}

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

                            width: loadList.width
                            height: 42

                            radius: root.skin.radMd

                            color: root.isSelected(index)
                                   ? root.skin.bg2
                                   : root.skin.bg1

                            border.width: root.isSelected(index) ? 1 : 0

                            border.color: root.skin.accent

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 4
                                anchors.rightMargin: 10

                                spacing: 4

                                CheckBox {
                                    implicitHeight: theme.ctlSm
                                    id: includeCheck

                                    checked:
                                        root.checkedRows[
                                            loadDelegate.index
                                        ] === true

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

                                    Label {
                                        anchors.fill: parent

                                        text: loadDelegate.modelData.loadMonth
                                              + "  →  "
                                              + loadDelegate.modelData.matched

                                        color: root.isSelected(
                                                   loadDelegate.index
                                               )
                                               ? root.skin.accent
                                               : root.skin.text0

                                        verticalAlignment: Text.AlignVCenter

                                        elide: Text.ElideRight

                                        font.pixelSize: root.skin.fsBody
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

            Label {
                Layout.preferredWidth: 32

                text: "→\n匹\n配"

                horizontalAlignment: Text.AlignHCenter

                color: root.skin.accent

                font.pixelSize: root.skin.fsBody
                font.bold: true
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.preferredWidth: 300

                color: root.skin.bg1

                border.color: root.skin.line0
                radius: root.skin.radMd

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12

                    spacing: 10

                    Label {
                        Layout.fillWidth: true

                        text: "光伏发电量月份"

                        color: root.skin.text0

                        font.pixelSize: root.skin.fsBody
                        font.bold: true
                    }

                    Label {
                        Layout.fillWidth: true

                        text: "为每个负荷月份选择对应的光伏月份:"

                        color: root.skin.text1

                        wrapMode: Text.WordWrap

                        font.pixelSize: root.skin.fsSmall
                    }

                    ComboBox {
                        id: pvCombo

                        Layout.fillWidth: true
                        Layout.minimumHeight: 36

                        model: root.pvOptions

                        font.pixelSize: root.skin.fsBody
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true
                        Layout.minimumHeight: theme.ctlMd

                        text: "应用匹配"

                        font.pixelSize: root.skin.fsBody

                        onClicked: {
                            root.loadRows = root.api.applyMatch(
                                root.selectedIndexes,
                                pvCombo.currentIndex
                            )
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 1

                        color: root.skin.line0
                    }

                    ListView {
                        id: pvList

                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        clip: true

                        model: root.pvOptions

                        boundsBehavior: Flickable.StopAtBounds

                        ScrollBar.vertical: ScrollBar {}

                        delegate: ItemDelegate {
                            required property int index
                            required property string modelData

                            width: pvList.width
                            height: 38

                            text: modelData

                            highlighted: pvList.currentIndex === index

                            font.pixelSize: root.skin.fsBody

                            onClicked: pvList.currentIndex = index
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 10

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumHeight: theme.ctlMd

                text: "自动匹配"

                font.pixelSize: root.skin.fsBody

                onClicked: {
                    root.loadRows = root.api.autoMatch()
                }
            }

            Item {
                Layout.fillWidth: true
            }

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumWidth: 104
                Layout.minimumHeight: theme.ctlMd

                text: "确认"

                highlighted: true

                font.pixelSize: root.skin.fsBody
                font.bold: true

                onClicked: {
                    root.api.acceptMatch(root.checkedRows)
                }
            }

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumWidth: 104
                Layout.minimumHeight: theme.ctlMd

                text: "取消"

                font.pixelSize: root.skin.fsBody

                onClicked: root.cancelDialog()
            }
        }
    }
}

```


### pro_max/qml/auxiliary/SimulationConfigDialog.qml（412 行）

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

        spacing: 12

        RowLayout {
            Layout.fillWidth: true

            spacing: 12

            Label {
                text: "目标年份:"

                color: root.skin.text0

                font.pixelSize: root.skin.fsBody
            }

            ComboBox {
                id: yearCombo

                Layout.minimumHeight: 36
                Layout.preferredWidth: 210

                model: root.yearOptions

                font.pixelSize: root.skin.fsBody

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

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true

            color: root.skin.bg1

            radius: root.skin.radMd
            border.color: root.skin.line0

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 6

                spacing: 4

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 38

                    color: root.skin.bg2

                    radius: root.skin.radMd

                    RowLayout {
                        anchors.fill: parent

                        anchors.leftMargin: 10
                        anchors.rightMargin: 22

                        spacing: 12

                        Label {
                            Layout.preferredWidth: 64

                            text: "月份"
                            color: root.skin.text0

                            font.bold: true
                            font.pixelSize: root.skin.fsBody
                        }

                        Label {
                            Layout.preferredWidth: 92

                            text: "状态"
                            color: root.skin.text0

                            font.bold: true
                            font.pixelSize: root.skin.fsBody
                        }

                        Label {
                            Layout.fillWidth: true

                            text: "模拟策略"
                            color: root.skin.text0

                            font.bold: true
                            font.pixelSize: root.skin.fsBody
                        }

                        Label {
                            Layout.preferredWidth: 130

                            text: "源月份"
                            color: root.skin.text0

                            font.bold: true
                            font.pixelSize: root.skin.fsBody
                        }
                    }
                }

                ScrollView {
                    id: gridScroll

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    clip: true

                    contentWidth: availableWidth

                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                    Column {
                        width: gridScroll.availableWidth

                        spacing: 2

                        Label {
                            width: parent.width

                            visible: !!root.gridData.hint

                            text: root.gridData.hint || ""

                            color: root.skin.text1

                            padding: 18

                            wrapMode: Text.WordWrap

                            font.pixelSize: root.skin.fsBody
                        }

                        Repeater {
                            model: root.gridData.rows || []

                            delegate: Rectangle {
                                id: monthRow

                                required property int index
                                required property var modelData

                                width: gridScroll.availableWidth
                                height: 48

                                color: index % 2 === 0
                                       ? root.skin.bg1
                                       : root.skin.bg2

                                RowLayout {
                                    anchors.fill: parent

                                    anchors.leftMargin: 10
                                    anchors.rightMargin: 10

                                    spacing: 12

                                    Label {
                                        Layout.preferredWidth: 64

                                        text: monthRow.modelData.month + "月"

                                        color: root.skin.text0

                                        font.pixelSize: root.skin.fsBody
                                    }

                                    Label {
                                        Layout.preferredWidth: 92

                                        text: monthRow.modelData.existing
                                              ? "已有数据"
                                              : "缺失"

                                        color: monthRow.modelData.existing
                                               ? root.skin.text1
                                               : root.skin.danger

                                        font.bold: !monthRow.modelData.existing

                                        font.pixelSize: root.skin.fsBody
                                    }

                                    ComboBox {
                                        Layout.fillWidth: true
                                        Layout.minimumHeight: 34

                                        enabled: !monthRow.modelData.existing

                                        model: root.strategyOptions

                                        currentIndex:
                                            monthRow.modelData.strategyIndex

                                        font.pixelSize: root.skin.fsBody

                                        onActivated: {
                                            root.api.simulationStrategy(
                                                monthRow.modelData.month,
                                                currentIndex
                                            )
                                        }
                                    }

                                    ComboBox {
                                        Layout.preferredWidth: 130
                                        Layout.minimumHeight: 34

                                        model: root.gridData.sources || []

                                        currentIndex:
                                            monthRow.modelData.sourceIndex

                                        font.pixelSize: root.skin.fsBody

                                        onActivated: {
                                            root.api.simulationSource(
                                                monthRow.modelData.month,
                                                currentIndex
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 14

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumHeight: theme.ctlMd

                text: "自动推荐"

                font.pixelSize: root.skin.fsBody

                onClicked: {
                    const response = root.api.simulationRecommend()

                    if (!response || !response.grid)
                        return

                    root.updateGrid(response.grid, false)

                    root.notify(response.title, response.message)
                }
            }

            CheckBox {
                implicitHeight: theme.ctlSm
                id: averageAll

                text: "全部缺失月份使用平均曲线"

                font.pixelSize: root.skin.fsBody
                font.bold: true

                onToggled: {
                    const grid = root.api.simulationAverageAll(checked)

                    root.updateGrid(grid, true)
                }
            }

            Item {
                Layout.fillWidth: true
            }
        }

        Button {
            implicitHeight: theme.ctlMd
            Layout.fillWidth: true
            Layout.minimumHeight: theme.ctlMd

            text: "恢复原始数据"

            enabled: root.canRestore

            font.pixelSize: root.skin.fsBody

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

        RowLayout {
            Layout.fillWidth: true

            spacing: 10

            Item {
                Layout.fillWidth: true
            }

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumWidth: 104
                Layout.minimumHeight: theme.ctlMd

                text: "取消"

                font.pixelSize: root.skin.fsBody

                onClicked: root.cancelDialog()
            }

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumWidth: 104
                Layout.minimumHeight: theme.ctlMd

                text: "确定"

                highlighted: true

                font.pixelSize: root.skin.fsBody
                font.bold: true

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



---

## 硬约束

1. `AuxiliaryWindow.qml` 是辅助窗基类（`Window`，`required property var api/skin`、`required property string dialogKind`、`signal started/...` 等）——
   它的对外契约（属性、信号、函数）都要保持（4 个子对话框与 AuxiliaryHost 都继承/实例化它）。
2. `AuxiliaryHost.qml` 里 4 个对话框的实例化与 `ownerWindow` / `transientParent` 关系保持。
3. 4 个对话窗（mode / feedback / match / simulation）的 `dialogKind`、`title`、`minimumWidth/Height`、`width/height`、
   现有属性/函数/信号保持；**不许编造 api / bridge 接口**（按现有源码的调用照用）。
4. **按钮/文案保持**（sweep / 截图脚本按文字找）：「关闭」「取消」「确定」「应用」等现有文字都保留。
5. **不许 emoji**；`theme.<ident>` 必须在 theme_map 里；**不用 ▾ ◂ ▸ ◀ ▶ ▴**。
6. 只改视觉与布局（Fluent）。

## 输出格式

每个文件：一行 `### 文件: <path>` + 一个 ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤12 行「改了什么 / 接口保持」。
