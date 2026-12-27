import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native

ApplicationWindow {
    id: root

    readonly property var bridge: app.preview
    readonly property var v: bridge.view
    readonly property var opts: v.options || ({})

    readonly property var highlightModes: [
        "none", "weekend", "holiday", "grouped"
    ]

    readonly property string defaultTemplate:
        "{table_no}_{year_month}_负荷曲线"

    readonly property string monthTemplate:
        "{year_month}_负荷曲线"

    property bool closingInternally: false
    property real zoomLevel: 1.0
    property string colorKey: ""
    property int lastNormalWidth: 1200
    property int lastNormalHeight: 800
    property int lastNormalX: 0
    property int lastNormalY: 0

    width: 1200
    height: 800
    minimumWidth: 1000
    minimumHeight: 560

    visible: false

    title: "负荷曲线预览与设置"

    modality: Qt.WindowModal

    flags: Qt.Window
         | Qt.WindowTitleHint
         | Qt.WindowSystemMenuHint
         | Qt.WindowMinMaxButtonsHint
         | Qt.WindowCloseButtonHint

    color: theme.bgBase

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

    function run(operation, args) {
        bridge.command(operation, args || {})
    }

    function setOption(key, value) {
        run("option", {key: key, value: value})
    }

    function openFor(token, payload) {
        if (!bridge.begin(token, payload))
            return

        closingInternally = false

        const state = bridge.geometryState

        width = Math.max(minimumWidth, state.width)
        height = Math.max(minimumHeight, state.height)

        if (state.x !== -1 && state.y !== -1) {
            x = state.x
            y = state.y
        }

        leftPane.SplitView.preferredWidth = Math.max(
            400,
            Math.min(width - 380, state.left)
        )

        searchField.text = ""
        paramScroll.ScrollBar.vertical.position = 0

        fitImage()

        if (state.maximized)
            showMaximized()
        else
            showNormal()

        raise()
        requestActivate()
        keySurface.forceActiveFocus()

        Qt.callLater(function() {
            treeList.positionViewAtBeginning()
            root.revealCurrent()
        })
    }

    function rememberGeometry() {
        const maximized = visibility === Window.Maximized

        bridge.saveGeometryState({
            width: maximized ? lastNormalWidth : width,
            height: maximized ? lastNormalHeight : height,
            x: maximized ? lastNormalX : x,
            y: maximized ? lastNormalY : y,
            maximized: maximized,
            left: Math.round(leftPane.width)
        })
    }

    function finish(accept) {
        keySurface.forceActiveFocus()
        rememberGeometry()
        bridge.finish(accept)
    }

    function revealCurrent() {
        const p = bridge.tree.positionOf(v.index)

        if (p >= 0)
            treeList.positionViewAtIndex(p, ListView.Contain)
    }

    function navigate(index) {
        if (index < 0 || index >= v.count)
            return

        run("navigate", {index: index})
        Qt.callLater(revealCurrent)
    }

    function help(topic) {
        run("help", {topic: topic})
    }

    function info(title, text) {
        detailDialog.title = title
        detailText.text = text
        detailDialog.open()
    }

    function ask(title, message, operation, args) {
        confirmDialog.title = title
        confirmText.text = message
        confirmDialog.operation = operation
        confirmDialog.argumentsMap = args || {}
        confirmDialog.open()
    }

    function input(operation, title, initial) {
        inputDialog.operation = operation
        inputDialog.title = title
        inputField.text = initial || ""
        inputDialog.open()

        Qt.callLater(function() {
            inputField.forceActiveFocus()
            inputField.selectAll()
        })
    }

    function scopeApply(kind, scope) {
        keySurface.forceActiveFocus()

        const op = kind === "mult" ? "applyMult" : "applyBill"
        const count = v.checkedCount || 0

        if (scope === "current") {
            run(op, {scope: scope})
            return
        }

        if (scope === "selected" && count === 0) {
            info("提示", "没有选中任何分组")
            return
        }

        if (kind === "mult") {
            if (scope === "selected") {
                ask(
                    "批量设置倍率",
                    "将倍率 " + v.mult
                    + " 应用到选中的 " + count + " 个分组？",
                    op, {scope: scope}
                )
            } else {
                ask(
                    "全局应用",
                    "将倍率 " + v.mult
                    + " 应用到所有分组（将清除所有自定义倍率）？",
                    op, {scope: scope}
                )
            }
        } else {
            const action = v.billEnabled ? "设置容量" : "清除容量"

            if (scope === "selected") {
                ask(
                    "批量" + action,
                    "将" + action + "应用到选中的 "
                    + count + " 个分组？",
                    op, {scope: scope}
                )
            } else {
                ask(
                    "全局" + action,
                    "将" + action
                    + "应用到所有分组（将清除所有自定义容量）？",
                    op, {scope: scope}
                )
            }
        }
    }

    function selectHighlight(i) {
        if (i < 0 || i > 3)
            return

        if (i >= 2 && !bridge.holidayAvailable)
            return

        setOption("highlight_mode", highlightModes[i])
    }

    function chooseColor(key, title) {
        colorKey = key
        colorDialog.title = title
        colorDialog.selectedColor = opts[key]
        colorDialog.open()
    }

    function fitImage() {
        zoomLevel = 1.0

        Qt.callLater(function() {
            imageFlick.contentX = 0
            imageFlick.contentY = 0
            imageFlick.returnToBounds()
        })
    }

    function zoomBy(factor) {
        if (!bridge.imageUrl)
            return

        // 缩放上下限（6 与 Pro Max 的 0.1..10 同口径）——以前无界，反复点会越缩越小/越放大
        const next = zoomLevel * factor

        if (next < 0.1 || next > 10)
            return

        const oldW = imageFlick.contentWidth
        const oldH = imageFlick.contentHeight

        const cx = (imageFlick.contentX + imageFlick.width / 2)
                   / Math.max(1, oldW)

        const cy = (imageFlick.contentY + imageFlick.height / 2)
                   / Math.max(1, oldH)

        zoomLevel = next

        Qt.callLater(function() {
            imageFlick.contentX = Math.max(
                0,
                cx * imageFlick.contentWidth - imageFlick.width / 2
            )

            imageFlick.contentY = Math.max(
                0,
                cy * imageFlick.contentHeight - imageFlick.height / 2
            )

            imageFlick.returnToBounds()
        })
    }

    function updateNormalGeometry() {
        if (visibility === Window.Windowed) {
            lastNormalWidth = width
            lastNormalHeight = height
            lastNormalX = x
            lastNormalY = y
        }
    }

    onWidthChanged: updateNormalGeometry()
    onHeightChanged: updateNormalGeometry()
    onXChanged: updateNormalGeometry()
    onYChanged: updateNormalGeometry()

    onClosing: function(close) {
        // 隐藏状态被程序化 close()（Qt 的 Quit 广播逐个 close() 顶层窗口）：放行，
        // 不能因为「还 active」就把整个 QEvent::Quit ignore 掉。
        if (!visible) {
            close.accepted = true
            return
        }

        if (!closingInternally && bridge.active) {
            close.accepted = false
            finish(false)
        }
    }

    Connections {
        target: root.bridge

        function onNotice(title, message) {
            root.info(title, message)
        }

        function onPrompt(operation, title, initialText) {
            root.input(operation, title, initialText)
        }

        function onDismiss() {
            root.closingInternally = true

            detailDialog.close()
            inputDialog.close()
            confirmDialog.close()
            assetDialog.close()
            peakMenu.close()

            root.hide()
        }

        function onImageChanged() {
            root.fitImage()
        }
    }

    component B: Button {
        id: button

        property bool primary: false
        property string hint: ""

        implicitHeight: 32

        leftPadding: 10
        rightPadding: 10

        font.pixelSize: theme.fs2
        font.weight: Font.DemiBold

        focusPolicy: Qt.StrongFocus

        ToolTip.visible: hovered && hint.length > 0
        ToolTip.text: hint

        background: Rectangle {
            radius: theme.rad2

            color: button.primary
                ? theme.accent
                : button.down
                  ? theme.bgBase
                  : theme.bgRaised

            opacity: button.enabled ? 1.0 : 0.45

            border.width: 1
            border.color: button.hovered || button.primary
                ? theme.accent
                : theme.lineSubtle
        }

        contentItem: Text {
            text: button.text
            font: button.font

            color: button.primary
                ? theme.accentInk
                : theme.textPrimary

            opacity: button.enabled ? 1.0 : 0.5

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
    }

    component HelpButton: B {
        implicitWidth: 27
        text: "?"
        leftPadding: 4
        rightPadding: 4
        hint: "查看说明"
    }

    component Muted: Label {
        color: theme.textSecondary
        font.pixelSize: theme.fs2
        wrapMode: Text.Wrap
    }

    component Warning: Label {
        color: "#E89A27"
        font.pixelSize: theme.fs2
        wrapMode: Text.Wrap
    }

    component ColorChip: Button {
        id: chip

        property color chipColor: "white"

        implicitWidth: 26
        implicitHeight: 26
        padding: 0

        background: Rectangle {
            radius: 4
            color: chip.chipColor
            border.width: chip.hovered ? 2 : 1
            border.color: chip.hovered
                ? theme.accent
                : "#888888"
        }
    }

    Shortcut {
        sequence: "Ctrl+1"
        enabled: root.visible && !root.v.auxBusy
        onActivated: root.selectHighlight(0)
    }

    Shortcut {
        sequence: "Ctrl+2"
        enabled: root.visible && !root.v.auxBusy
        onActivated: root.selectHighlight(1)
    }

    Shortcut {
        sequence: "Ctrl+3"
        enabled: root.visible && !root.v.auxBusy
        onActivated: root.selectHighlight(2)
    }

    Shortcut {
        sequence: "Ctrl+4"
        enabled: root.visible && !root.v.auxBusy
        onActivated: root.selectHighlight(3)
    }

    Shortcut {
        sequence: "Ctrl+P"
        enabled: root.visible && !root.v.auxBusy
        onActivated: root.run("professional")
    }

    Shortcut {
        sequence: "Escape"

        enabled: root.visible
                 && !detailDialog.visible
                 && !inputDialog.visible
                 && !confirmDialog.visible
                 && !assetDialog.visible
                 && !peakMenu.visible
                 && !colorDialog.visible
                 && !folderDialog.visible
                 && !importDialog.visible
                 && !exportDialog.visible

        onActivated: root.finish(false)
    }

    Native.ColorDialog {
        id: colorDialog

        onAccepted: {
            root.setOption(
                root.colorKey,
                selectedColor.toString()
            )
        }
    }

    Native.FolderDialog {
        id: folderDialog

        title: "选择输出目录"

        onAccepted: {
            root.run("output", {
                value: selectedFolder.toString()
            })
        }
    }

    Native.FileDialog {
        id: importDialog

        title: "导入模板"
        fileMode: Native.FileDialog.OpenFile
        nameFilters: ["JSON 文件 (*.json)"]

        onAccepted: {
            root.run("readTemplate", {
                value: selectedFile.toString()
            })
        }
    }

    Native.FileDialog {
        id: exportDialog

        title: "导出模板"
        fileMode: Native.FileDialog.SaveFile
        defaultSuffix: "json"
        nameFilters: ["JSON 文件 (*.json)"]

        onAccepted: {
            root.run("exportTemplate", {
                value: selectedFile.toString()
            })
        }
    }

    Dialog {
        id: detailDialog

        anchors.centerIn: parent

        modal: true
        width: Math.min(root.width - 80, 720)
        height: Math.min(root.height - 100, 450)

        standardButtons: Dialog.Ok

        contentItem: ScrollView {
            clip: true

            TextArea {
                id: detailText

                textFormat: TextEdit.PlainText
                readOnly: true
                selectByMouse: true
                wrapMode: TextEdit.Wrap

                color: theme.textPrimary
            }
        }
    }

    Dialog {
        id: confirmDialog

        property string operation: ""
        property var argumentsMap: ({})

        anchors.centerIn: parent

        modal: true
        width: Math.min(450, root.width - 80)

        standardButtons: Dialog.Yes | Dialog.No

        contentItem: Label {
            id: confirmText

            wrapMode: Text.Wrap
            color: theme.textPrimary
        }

        onAccepted: root.run(operation, argumentsMap)
    }

    Dialog {
        id: inputDialog

        property string operation: ""

        anchors.centerIn: parent

        modal: true
        width: Math.min(450, root.width - 80)

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: ColumnLayout {
            spacing: 10

            Label {
                text: inputDialog.operation === "newFolder"
                    ? "输入文件夹名称:"
                    : "输入模板名称:"
            }

            TextField {
                id: inputField

                Layout.fillWidth: true
                selectByMouse: true

                onAccepted: inputDialog.accept()
            }
        }

        onAccepted: {
            root.run(operation, {value: inputField.text})
        }
    }

    Dialog {
        id: assetDialog

        property var chosen: ({})

        anchors.centerIn: parent

        title: "按表号多选"
        modal: true

        width: 420
        height: Math.min(540, root.height - 80)

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: ColumnLayout {
            Label {
                text: "勾选表号:"
            }

            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true

                clip: true

                model: root.v.assets || []

                ScrollBar.vertical: ScrollBar {}

                delegate: CheckBox {
                    required property int index
                    required property string modelData

                    width: ListView.view.width
                    text: modelData

                    checked: !!assetDialog.chosen[index]

                    onClicked: {
                        const next = Object.assign(
                            {}, assetDialog.chosen
                        )

                        next[index] = checked
                        assetDialog.chosen = next
                    }
                }
            }
        }

        onAccepted: {
            const selected = []
            const assets = root.v.assets || []

            for (let i = 0; i < assets.length; ++i) {
                if (chosen[i])
                    selected.push(assets[i])
            }

            root.run("assets", {assets: selected})
        }
    }

    FocusScope {
        id: keySurface

        anchors.fill: parent
        anchors.margins: 12

        focus: true

        Keys.priority: Keys.AfterItem

        Keys.onPressed: function(event) {
            if (root.v.auxBusy)
                return

            if (event.key === Qt.Key_Left) {
                root.navigate(root.v.index - 1)
                event.accepted = true
            } else if (event.key === Qt.Key_Right) {
                root.navigate(root.v.index + 1)
                event.accepted = true
            }
        }

        WheelHandler {
            target: null
            acceptedModifiers: Qt.ControlModifier

            onWheel: function(event) {
                root.zoomBy(event.angleDelta.y > 0 ? 1.1 : 0.9)
                event.accepted = true
            }
        }

        ColumnLayout {
            anchors.fill: parent
            spacing: 10

            SplitView {
                id: splitter

                Layout.fillWidth: true
                Layout.fillHeight: true

                orientation: Qt.Horizontal

                enabled: !root.v.auxBusy

                handle: Rectangle {
                    implicitWidth: 7

                    color: SplitHandle.hovered || SplitHandle.pressed
                        ? theme.accent
                        : theme.lineSubtle
                }

                Rectangle {
                    id: leftPane

                    SplitView.preferredWidth: 460
                    SplitView.minimumWidth: 400

                    color: theme.bgPanel
                    radius: theme.rad2

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 10

                        spacing: 8

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            Label {
                                text: "搜索:"
                            }

                            TextField {
                                id: searchField

                                Layout.fillWidth: true
                                Layout.minimumWidth: 60

                                placeholderText: "输入表号或月份关键字..."
                                selectByMouse: true

                                onTextEdited: {
                                    root.run("filter", {value: text})
                                }
                            }

                            Label {
                                text: "排序:"
                            }

                            ComboBox {
                                Layout.preferredWidth: 100

                                model: ["按表号", "按月份"]

                                currentIndex: root.v.sortIndex || 0

                                onActivated: function(index) {
                                    root.run("sort", {value: index})
                                    Qt.callLater(root.revealCurrent)
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.preferredHeight: 280
                            Layout.minimumHeight: 115

                            radius: theme.rad2
                            color: theme.bgBase
                            border.color: theme.lineSubtle

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 1
                                spacing: 0

                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 30

                                    color: theme.bgRaised

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 10
                                        anchors.rightMargin: 8

                                        Label {
                                            Layout.fillWidth: true
                                            text: "分组"
                                            font.bold: true
                                        }

                                        Label {
                                            Layout.preferredWidth: 120
                                            text: "状态"
                                            font.bold: true
                                        }
                                    }
                                }

                                ListView {
                                    id: treeList

                                    Layout.fillWidth: true
                                    Layout.fillHeight: true

                                    clip: true
                                    model: root.bridge.tree

                                    boundsBehavior: Flickable.StopAtBounds

                                    ScrollBar.vertical: ScrollBar {}

                                    delegate: Rectangle {
                                        id: row

                                        required property int index
                                        required property bool parentRow
                                        required property int groupIndex
                                        required property string assetName
                                        required property string labelText
                                        required property int checkValue
                                        required property bool canCheck
                                        required property bool expandedRow
                                        required property string statusText
                                        required property bool currentRow
                                        required property bool markedRow

                                        width: treeList.width
                                        height: 31

                                        color: currentRow
                                            ? Qt.alpha(theme.accent, 0.23)
                                            : markedRow
                                              ? Qt.alpha(theme.accent, 0.13)
                                              : parentRow
                                                ? theme.bgPanel
                                                : "transparent"

                                        Rectangle {
                                            anchors.left: parent.left
                                            width: 3
                                            height: parent.height
                                            visible: row.currentRow
                                            color: theme.accent
                                        }

                                        RowLayout {
                                            anchors.fill: parent
                                            anchors.leftMargin: 4
                                            anchors.rightMargin: 8

                                            spacing: 2

                                            Item {
                                                Layout.preferredWidth:
                                                    row.parentRow ? 20 : 35

                                                Layout.fillHeight: true

                                                ToolButton {
                                                    anchors.centerIn: parent

                                                    visible: row.parentRow

                                                    width: 20
                                                    height: 24
                                                    padding: 0

                                                    text: row.expandedRow
                                                        ? "▾" : "▸"

                                                    onClicked: {
                                                        root.run("expand", {
                                                            asset: row.assetName
                                                        })
                                                    }
                                                }
                                            }

                                            CheckBox {
                                                implicitHeight: theme.ctlSm
                                                Layout.preferredWidth: 28
                                                Layout.fillHeight: true

                                                enabled: row.canCheck
                                                tristate: row.parentRow

                                                checkState: row.checkValue

                                                nextCheckState: function() {
                                                    return checkState === Qt.Checked
                                                        ? Qt.Unchecked
                                                        : Qt.Checked
                                                }

                                                onClicked: {
                                                    root.run("check", {
                                                        index: row.groupIndex,
                                                        asset: row.assetName,
                                                        checked:
                                                            checkState === Qt.Checked
                                                    })
                                                    // 勾选只改变选中状态，不跳转（walkthrough #25，GPT A2-6）：
                                                    // 点击分组行/看图表再导航。
                                                }
                                            }

                                            Item {
                                                Layout.fillWidth: true
                                                Layout.fillHeight: true

                                                RowLayout {
                                                    anchors.fill: parent

                                                    Label {
                                                        Layout.fillWidth: true
                                                        Layout.minimumWidth: 20

                                                        text: row.labelText

                                                        font.bold: row.parentRow

                                                        color: row.canCheck
                                                            ? theme.textPrimary
                                                            : theme.textTertiary

                                                        elide: Text.ElideRight
                                                    }

                                                    Label {
                                                        Layout.preferredWidth: 120

                                                        text: row.statusText

                                                        color: text.indexOf("错误") === 0
                                                            ? theme.danger
                                                            : text === "已就绪"
                                                              ? "#4CAF50"
                                                              : theme.textSecondary

                                                        font.pixelSize: theme.fs2

                                                        elide: Text.ElideRight
                                                    }
                                                }

                                                MouseArea {
                                                    id: treeMouse

                                                    anchors.fill: parent
                                                    hoverEnabled: true

                                                    onClicked: function(mouse) {
                                                        root.run("rowSelect", {
                                                            row: row.index,
                                                            ctrl: !!(
                                                                mouse.modifiers
                                                                & Qt.ControlModifier
                                                            ),
                                                            shift: !!(
                                                                mouse.modifiers
                                                                & Qt.ShiftModifier
                                                            )
                                                        })

                                                        if (!row.parentRow) {
                                                            root.navigate(
                                                                row.groupIndex
                                                            )
                                                        }

                                                        keySurface.forceActiveFocus()
                                                    }

                                                    onDoubleClicked: {
                                                        if (row.parentRow) {
                                                            root.run("expand", {
                                                                asset: row.assetName
                                                            })
                                                        }
                                                    }

                                                    ToolTip.visible: containsMouse
                                                        && (!row.canCheck
                                                            || row.statusText.length > 10)

                                                    ToolTip.text: !row.canCheck
                                                        ? "该分组无有效数据，无法勾选"
                                                        : row.statusText
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 5

                            B {
                                text: "全选"

                                onClicked: root.run(
                                    "allCheck", {value: true}
                                )
                            }

                            Muted {
                                visible: (root.v.search || "").length > 0
                                text: "含筛选隐藏的分组"
                            }

                            B {
                                text: "全不选"

                                onClicked: root.run(
                                    "allCheck", {value: false}
                                )
                            }

                            B {
                                text: "↩ 恢复勾选"
                                hint: "恢复到最近一次全选/全不选前的状态"

                                onClicked: root.run("undoCheck")
                            }

                            Item {
                                Layout.fillWidth: true
                            }

                            Muted {
                                text: "已选 " + (root.v.checkedCount || 0)
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            B {
                                Layout.fillWidth: true
                                text: "按表号多选..."

                                onClicked: {
                                    if (!root.v.assets.length) {
                                        root.info(
                                            "提示", "没有识别到任何表号"
                                        )
                                        return
                                    }

                                    assetDialog.chosen = ({})
                                    assetDialog.open()
                                }
                            }

                            B {
                                Layout.fillWidth: true
                                text: "扫描摘要"

                                onClicked: root.run("summary")
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 1
                            color: theme.lineSubtle
                        }

                        ScrollView {
                            id: paramScroll

                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            Layout.preferredHeight: 270
                            Layout.minimumHeight: 150

                            clip: true

                            contentWidth: availableWidth

                            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                            ColumnLayout {
                                width: paramScroll.availableWidth - 12
                                spacing: 10

                                RowLayout {
                                    Layout.fillWidth: true

                                    Item {
                                        Layout.fillWidth: true
                                    }

                                    B {
                                        text: "◀"
                                        enabled: root.v.index > 0

                                        onClicked: {
                                            root.navigate(root.v.index - 1)
                                        }
                                    }

                                    Label {
                                        Layout.preferredWidth: 80

                                        text: root.v.indexText || "0 / 0"
                                        horizontalAlignment: Text.AlignHCenter
                                    }

                                    B {
                                        text: "▶"

                                        enabled: root.v.index
                                                 < root.v.count - 1

                                        onClicked: {
                                            root.navigate(root.v.index + 1)
                                        }
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                    }
                                }

                                Label {
                                    Layout.fillWidth: true

                                    text: root.v.infoHtml || ""
                                    textFormat: Text.RichText
                                    wrapMode: Text.Wrap
                                    color: theme.textPrimary
                                }

                                Label {
                                    Layout.fillWidth: true

                                    text: root.bridge.cacheText

                                    font.bold: true
                                    color: "#4CAF50"
                                }

                                B {
                                    Layout.fillWidth: true

                                    text: "导出中间宽表 (检查数据透视)"

                                    enabled: root.v.index >= 0

                                    onClicked: root.run("midwide")
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    Label {
                                        text: "参数模板:"
                                    }

                                    ComboBox {
                                        id: templateCombo

                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 80

                                        model: root.v.templates || [""]

                                        currentIndex: root.v.templateIndex || 0

                                        onActivated: function(index) {
                                            root.run("loadTemplate", {
                                                value: textAt(index)
                                            })
                                        }
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 5

                                    B {
                                        Layout.fillWidth: true

                                        text: "保存为模板"

                                        onClicked: {
                                            root.input(
                                                "saveTemplate",
                                                "保存参数模板",
                                                ""
                                            )
                                        }
                                    }

                                    B {
                                        Layout.fillWidth: true

                                        text: "导出模板..."

                                        onClicked: {
                                            if (!root.v.templateName) {
                                                root.info(
                                                    "提示",
                                                    "请先从模板列表中选择一个模板再导出。"
                                                )
                                                return
                                            }

                                            if (root.v.outputUrl) {
                                                exportDialog.currentFolder =
                                                    root.v.outputUrl
                                            }

                                            exportDialog.open()
                                        }
                                    }

                                    B {
                                        Layout.fillWidth: true

                                        text: "导入模板..."

                                        onClicked: importDialog.open()
                                    }
                                }

                                GroupBox {
                                    Layout.fillWidth: true

                                    title: "倍率设置"

                                    ColumnLayout {
                                        width: parent.width
                                        spacing: 8

                                        RowLayout {
                                            Layout.fillWidth: true

                                            Label {
                                                text: "倍率:"
                                            }

                                            PreviewNumber {
                                                Layout.fillWidth: true

                                                minimum: 0.01
                                                maximum: 10000000
                                                decimals: 4
                                                step: 1

                                                value: root.v.mult === undefined
                                                    ? 1.0 : root.v.mult

                                                customValue: !!root.v.customMult

                                                hint: "全局倍率，或当前分组的专属倍率"

                                                onCommitted: function(newValue) {
                                                    root.run("mult", {
                                                        value: newValue
                                                    })
                                                }
                                            }

                                            HelpButton {
                                                onClicked: root.help("multiplier")
                                            }
                                        }

                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 4

                                            B {
                                                Layout.fillWidth: true

                                                text: "应用至当前"

                                                onClicked: root.scopeApply(
                                                    "mult", "current"
                                                )
                                            }

                                            B {
                                                Layout.fillWidth: true

                                                text: "应用至勾选"

                                                onClicked: root.scopeApply(
                                                    "mult", "selected"
                                                )
                                            }

                                            B {
                                                Layout.fillWidth: true

                                                text: "应用至全部"

                                                onClicked: root.scopeApply(
                                                    "mult", "all"
                                                )
                                            }

                                            B {
                                                text: "撤销"
                                                onClicked: root.run("undoMult")
                                            }
                                        }

                                        Warning {
                                            Layout.fillWidth: true

                                            visible: !!root.v.customMult
                                            text: "当前分组使用专属倍率"
                                        }
                                    }
                                }

                                GroupBox {
                                    Layout.fillWidth: true

                                    title: "计费容量线"

                                    ColumnLayout {
                                        width: parent.width
                                        spacing: 8

                                        CheckBox {
                                            implicitHeight: theme.ctlSm
                                            text: "允许编辑容量线"

                                            checked: !!root.v.billEnabled

                                            onClicked: {
                                                root.run("billEnabled", {
                                                    value: checked
                                                })
                                            }
                                        }

                                        RowLayout {
                                            Layout.fillWidth: true

                                            Label {
                                                text: "容量值:"
                                            }

                                            PreviewNumber {
                                                Layout.fillWidth: true

                                                minimum: 0
                                                maximum: 10000000
                                                decimals: 2
                                                step: 1

                                                value: root.v.capacity || 0

                                                readOnly: !root.v.billEnabled
                                                customValue: !!root.v.customBill

                                                hint: "勾选后可编辑，取消勾选依然可以应用（清除容量线）"

                                                onCommitted: function(newValue) {
                                                    root.run("capacity", {
                                                        value: newValue
                                                    })
                                                }
                                            }

                                            HelpButton {
                                                onClicked: root.help(
                                                    "bill_capacity"
                                                )
                                            }
                                        }

                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 4

                                            B {
                                                Layout.fillWidth: true

                                                text: "应用至当前"

                                                onClicked: root.scopeApply(
                                                    "bill", "current"
                                                )
                                            }

                                            B {
                                                Layout.fillWidth: true

                                                text: "应用至勾选"

                                                onClicked: root.scopeApply(
                                                    "bill", "selected"
                                                )
                                            }

                                            B {
                                                Layout.fillWidth: true

                                                text: "应用至全部"

                                                onClicked: root.scopeApply(
                                                    "bill", "all"
                                                )
                                            }

                                            B {
                                                text: "撤销"
                                                onClicked: root.run("undoBill")
                                            }
                                        }

                                        RowLayout {
                                            B {
                                                id: peakButton

                                                text: "一键最大需量"

                                                hint: "将分组的当月最大需量（负荷峰值）设为计费容量线"

                                                onClicked: peakMenu.open()

                                                Menu {
                                                    id: peakMenu

                                                    y: peakButton.height

                                                    MenuItem {
                                                        text: "应用至当前分组"

                                                        onTriggered: {
                                                            root.run("peak", {
                                                                scope: "current"
                                                            })
                                                        }
                                                    }

                                                    MenuItem {
                                                        text: "应用至勾选分组"

                                                        onTriggered: {
                                                            root.run("peak", {
                                                                scope: "selected"
                                                            })
                                                        }
                                                    }

                                                    MenuItem {
                                                        text: "应用至全部分组"

                                                        onTriggered: {
                                                            root.run("peak", {
                                                                scope: "all"
                                                            })
                                                        }
                                                    }
                                                }
                                            }

                                            HelpButton {
                                                onClicked: root.help(
                                                    "show_max_demand"
                                                )
                                            }

                                            Item {
                                                Layout.fillWidth: true
                                            }
                                        }

                                        Warning {
                                            Layout.fillWidth: true

                                            visible: !!root.v.customBill
                                            text: "当前分组使用专属容量"
                                        }
                                    }
                                }

                                GroupBox {
                                    Layout.fillWidth: true
                                    title: "曲线显示"

                                    ColumnLayout {
                                        width: parent.width
                                        spacing: 6

                                        CheckBox {
                                            implicitHeight: theme.ctlSm
                                            text: "每日曲线"

                                            checked: root.opts.show_daily !== false

                                            onClicked: {
                                                root.setOption(
                                                    "show_daily", checked
                                                )
                                            }
                                        }

                                        CheckBox {
                                            implicitHeight: theme.ctlSm
                                            text: "平均曲线"

                                            checked: root.opts.show_avg !== false

                                            onClicked: {
                                                root.setOption(
                                                    "show_avg", checked
                                                )
                                            }
                                        }

                                        CheckBox {
                                            implicitHeight: theme.ctlSm
                                            text: "显示最大需量"

                                            checked: !!root.opts.show_max_demand

                                            onClicked: {
                                                root.setOption(
                                                    "show_max_demand", checked
                                                )
                                            }

                                            ToolTip.visible: hovered

                                            ToolTip.text:
                                                "在图上标出这一天/月实际出现的最高负荷\n"
                                                + "注意：这是数据里实际出现的峰值，不是你要设定的目标\n"
                                                + "目标值在左侧「计费容量线」里填。点问号看详释。"
                                        }

                                        CheckBox {
                                            implicitHeight: theme.ctlSm
                                            text: "标记异常值（零/负）"

                                            checked: !!root.opts.mark_anomalies

                                            onClicked: {
                                                root.setOption(
                                                    "mark_anomalies", checked
                                                )
                                            }
                                        }

                                        RowLayout {
                                            Layout.fillWidth: true

                                            Label {
                                                text: "日期突出:"
                                            }

                                            ComboBox {
                                                id: highlightCombo

                                                Layout.fillWidth: true
                                                Layout.minimumWidth: 100

                                                model: [
                                                    "不突出",
                                                    "突出周末",
                                                    "突出周末+节假日",
                                                    "统一分组(三色)"
                                                ]

                                                currentIndex:
                                                    root.v.highlightIndex || 0

                                                delegate: ItemDelegate {
                                                    required property int index
                                                    required property string modelData

                                                    width: highlightCombo.width
                                                    text: modelData

                                                    enabled: index < 2
                                                        || root.bridge.holidayAvailable

                                                    highlighted:
                                                        highlightCombo.highlightedIndex
                                                        === index
                                                }

                                                onActivated: function(index) {
                                                    root.selectHighlight(index)

                                                    if (index >= 2
                                                            && !root.bridge.holidayAvailable) {
                                                        currentIndex = Qt.binding(
                                                            function() {
                                                                return root.v.highlightIndex || 0
                                                            }
                                                        )
                                                    }
                                                }
                                            }

                                            HelpButton {
                                                onClicked: root.help(
                                                    "highlight_mode"
                                                )
                                            }
                                        }

                                        RowLayout {
                                            Layout.fillWidth: true

                                            visible: !root.bridge.holidayAvailable

                                            Warning {
                                                Layout.fillWidth: true
                                                text: root.bridge.installText
                                            }

                                            B {
                                                text: root.bridge.installing
                                                    ? "安装中…" : "点击安装"

                                                enabled: !root.bridge.installing

                                                onClicked: {
                                                    root.ask(
                                                        "安装依赖",
                                                        "是否现在安装 chinesecalendar？"
                                                        + "程序需要网络连接，安装过程约需几秒。",
                                                        "installHoliday",
                                                        {}
                                                    )
                                                }
                                            }
                                        }

                                        RowLayout {
                                            Layout.fillWidth: true

                                            Label {
                                                text: "工作日:"
                                            }

                                            ColorChip {
                                                chipColor:
                                                    root.opts.weekday_color
                                                    || "#FFFFFF"

                                                onClicked: root.chooseColor(
                                                    "weekday_color",
                                                    "选择工作日颜色"
                                                )
                                            }

                                            Item {
                                                Layout.fillWidth: true
                                            }

                                            Label {
                                                text: "周末:"
                                            }

                                            ColorChip {
                                                chipColor:
                                                    root.opts.weekend_color
                                                    || "#E8F4FF"

                                                onClicked: root.chooseColor(
                                                    "weekend_color",
                                                    "选择周末颜色"
                                                )
                                            }

                                            Item {
                                                Layout.fillWidth: true
                                            }

                                            Label {
                                                text: "节假日:"
                                            }

                                            ColorChip {
                                                chipColor:
                                                    root.opts.holiday_color
                                                    || "#FFE8E8"

                                                onClicked: root.chooseColor(
                                                    "holiday_color",
                                                    "选择节假日颜色"
                                                )
                                            }
                                        }

                                        RowLayout {
                                            Layout.fillWidth: true

                                            Label {
                                                text: "周末线宽:"
                                            }

                                            PreviewNumber {
                                                Layout.fillWidth: true
                                                Layout.minimumWidth: 75

                                                minimum: 0.5
                                                maximum: 5
                                                step: 0.1
                                                decimals: 2

                                                value:
                                                    root.opts.weekend_line_width
                                                    || 1

                                                onCommitted: function(newValue) {
                                                    root.setOption(
                                                        "weekend_line_width",
                                                        newValue
                                                    )
                                                }
                                            }

                                            Label {
                                                text: "节假日线宽:"
                                            }

                                            PreviewNumber {
                                                Layout.fillWidth: true
                                                Layout.minimumWidth: 75

                                                minimum: 0.5
                                                maximum: 5
                                                step: 0.1
                                                decimals: 2

                                                value:
                                                    root.opts.holiday_line_width
                                                    || 1

                                                onCommitted: function(newValue) {
                                                    root.setOption(
                                                        "holiday_line_width",
                                                        newValue
                                                    )
                                                }
                                            }
                                        }

                                        RowLayout {
                                            Layout.fillWidth: true

                                            CheckBox {
                                                implicitHeight: theme.ctlSm
                                                text: "周末浅灰背景"

                                                checked:
                                                    !!root.opts.show_weekend_bg

                                                onClicked: root.setOption(
                                                    "show_weekend_bg",
                                                    checked
                                                )
                                            }

                                            Item {
                                                Layout.fillWidth: true
                                            }

                                            Label {
                                                text: "图例位置:"
                                            }

                                            ComboBox {
                                                Layout.preferredWidth: 80

                                                model: ["右", "底"]

                                                currentIndex:
                                                    root.opts.legend_position
                                                    === "bottom" ? 1 : 0

                                                onActivated: function(index) {
                                                    root.setOption(
                                                        "legend_position",
                                                        index === 0
                                                        ? "right" : "bottom"
                                                    )
                                                }
                                            }
                                        }

                                        CheckBox {
                                            implicitHeight: theme.ctlSm
                                            text: "暗色图表背景"

                                            checked: !!root.opts.dark_theme

                                            onClicked: {
                                                root.setOption(
                                                    "dark_theme", checked
                                                )
                                            }
                                        }
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 5

                                    Label {
                                        text: "省份:"
                                    }

                                    ComboBox {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 70

                                        model: root.v.provinces || ["无"]
                                        currentIndex: root.v.provinceIndex || 0

                                        onActivated: function(index) {
                                            root.run("province", {
                                                value: index
                                            })
                                        }
                                    }

                                    HelpButton {
                                        onClicked: root.help("province")
                                    }

                                    B {
                                        text: "管理策略"

                                        onClicked: root.run("manage")
                                    }

                                    B {
                                        text: "专业模式"

                                        hint: "进入专业分析模式（需量管理/峰谷套利/光伏消纳）　Ctrl+P"

                                        onClicked: root.run("professional")
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    Label {
                                        text: "输出目录:"
                                    }

                                    TextField {
                                        Layout.fillWidth: true

                                        readOnly: true
                                        selectByMouse: true

                                        text: root.v.outputDir || ""

                                        ToolTip.visible: hovered
                                        ToolTip.text: text
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    B {
                                        Layout.fillWidth: true

                                        text: "浏览..."

                                        onClicked: {
                                            if (root.v.outputUrl) {
                                                folderDialog.currentFolder =
                                                    root.v.outputUrl
                                            }

                                            folderDialog.open()
                                        }
                                    }

                                    B {
                                        Layout.fillWidth: true

                                        text: "新建文件夹"

                                        onClicked: {
                                            root.input(
                                                "newFolder",
                                                "新建文件夹",
                                                "新输出目录"
                                            )
                                        }
                                    }

                                    B {
                                        Layout.fillWidth: true

                                        text: "打开"

                                        onClicked: root.run("openOutput")
                                    }
                                }

                                CheckBox {
                                    implicitHeight: theme.ctlSm
                                    text: "按表号创建子文件夹"

                                    checked: !!root.v.classify

                                    onClicked: {
                                        root.run("classify", {
                                            value: checked
                                        })
                                    }
                                }

                                Label {
                                    text: "图表标题模板"
                                    font.bold: true
                                }

                                Muted {
                                    Layout.fillWidth: true

                                    text: "变量：{表号} {年月} {资产} {工作表}"
                                }

                                TextField {
                                    id: titleEdit

                                    Layout.fillWidth: true

                                    selectByMouse: true

                                    text: root.v.title || ""

                                    onTextEdited: {
                                        root.run("title", {value: text})
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    B {
                                        Layout.fillWidth: true

                                        text: "表号-年月"

                                        onClicked: root.run("title", {
                                            value: root.defaultTemplate
                                        })
                                    }

                                    B {
                                        Layout.fillWidth: true

                                        text: "年月"

                                        onClicked: root.run("title", {
                                            value: root.monthTemplate
                                        })
                                    }
                                }

                                Muted {
                                    Layout.fillWidth: true
                                    text: root.v.titlePreview || ""
                                }

                                Label {
                                    text: "输出文件名模板"
                                    font.bold: true
                                }

                                Muted {
                                    Layout.fillWidth: true

                                    text: "变量：{表号} {年月} {资产} {工作表}"
                                }

                                TextField {
                                    id: filenameEdit

                                    Layout.fillWidth: true

                                    selectByMouse: true

                                    text: root.v.filename || ""

                                    onTextEdited: {
                                        root.run("filename", {value: text})
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    B {
                                        Layout.fillWidth: true

                                        text: "表号-年月"

                                        onClicked: root.run("filename", {
                                            value: root.defaultTemplate
                                        })
                                    }

                                    B {
                                        Layout.fillWidth: true

                                        text: "年月"

                                        onClicked: root.run("filename", {
                                            value: root.monthTemplate
                                        })
                                    }
                                }

                                Warning {
                                    Layout.fillWidth: true

                                    text: root.v.filenameWarning || ""
                                    visible: text.length > 0
                                    font.bold: true
                                }

                                Item {
                                    Layout.preferredHeight: 10
                                }
                            }
                        }
                    }
                }

                Rectangle {
                    id: rightPane

                    SplitView.fillWidth: true
                    SplitView.minimumWidth: 365

                    color: theme.bgPanel
                    radius: theme.rad2

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 10

                        RowLayout {
                            Layout.fillWidth: true

                            Label {
                                text: "曲线预览"

                                font.pixelSize: theme.fs4
                                font.bold: true
                            }

                            Item {
                                Layout.fillWidth: true
                            }

                            Muted {
                                text: Math.round(
                                    root.zoomLevel * 100
                                ) + "%"
                            }

                            B {
                                text: "适应窗口"
                                onClicked: root.fitImage()
                            }

                            B {
                                text: "+"
                                onClicked: root.zoomBy(1.2)
                            }

                            B {
                                text: "−"
                                onClicked: root.zoomBy(1 / 1.2)
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumHeight: 160

                            color: theme.bgBase
                            radius: theme.rad2
                            border.color: theme.lineSubtle

                            Flickable {
                                id: imageFlick

                                anchors.fill: parent
                                anchors.margins: 3

                                clip: true
                                interactive: true

                                boundsBehavior: Flickable.StopAtBounds

                                readonly property real fitScale:
                                    Math.min(
                                        width / Math.max(1, chart.sourceSize.width),
                                        height / Math.max(1, chart.sourceSize.height)
                                    )

                                contentWidth: Math.max(
                                    width, chart.width
                                )

                                contentHeight: Math.max(
                                    height, chart.height
                                )

                                ScrollBar.horizontal: ScrollBar {}
                                ScrollBar.vertical: ScrollBar {}

                                Image {
                                    id: chart

                                    source: root.bridge.imageUrl

                                    cache: false
                                    asynchronous: false
                                    smooth: true
                                    mipmap: true

                                    width: sourceSize.width
                                        * imageFlick.fitScale
                                        * root.zoomLevel

                                    height: sourceSize.height
                                        * imageFlick.fitScale
                                        * root.zoomLevel

                                    x: Math.max(
                                        0,
                                        (imageFlick.width - width) / 2
                                    )

                                    y: Math.max(
                                        0,
                                        (imageFlick.height - height) / 2
                                    )

                                    fillMode: Image.PreserveAspectFit

                                    visible: status === Image.Ready
                                }
                            }

                            BusyIndicator {
                                anchors.centerIn: parent

                                running: root.bridge.active
                                    && root.v.index >= 0
                                    && !root.bridge.imageUrl
                                    && !root.bridge.imageError

                                visible: running
                            }

                            Label {
                                anchors.centerIn: parent

                                width: parent.width - 48

                                visible: root.bridge.imageError.length > 0
                                    || root.v.count === 0

                                text: root.v.count === 0
                                    ? "没有可预览的分组"
                                    : root.bridge.imageError

                                color: text === "该分组无有效数据"
                                    ? theme.textSecondary
                                    : theme.danger

                                wrapMode: Text.Wrap

                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                            }
                        }

                        GroupBox {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 180
                            Layout.maximumHeight: 190
                            Layout.minimumHeight: 100

                            title: "日期状态（当前分组）"

                            ScrollView {
                                anchors.fill: parent
                                clip: true

                                TextArea {
                                    id: datePanel

                                    readOnly: true
                                    selectByMouse: true

                                    text: root.bridge.dateHtml
                                    textFormat: TextEdit.RichText

                                    wrapMode: TextEdit.Wrap

                                    font.family: "Consolas"
                                    font.pixelSize: 11

                                    color: theme.textPrimary

                                    background: Rectangle {
                                        color: theme.bgRaised
                                        radius: theme.rad2
                                    }
                                }
                            }
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                Muted {
                    text: "← / → 切换分组　Ctrl+滚轮缩放　Ctrl+1～4 日期突出"
                }

                Item {
                    Layout.fillWidth: true
                }

                BusyIndicator {
                    implicitWidth: 24
                    implicitHeight: 24

                    running: !!root.v.auxBusy
                    visible: running
                }

                Muted {
                    visible: !!root.v.auxBusy
                    text: "正在处理数据…"
                }

                B {
                    Layout.preferredWidth: 94

                    text: "取消"

                    onClicked: root.finish(false)
                }

                B {
                    Layout.preferredWidth: 106

                    text: "生成图表"
                    primary: true

                    enabled: !root.v.auxBusy

                    onClicked: root.finish(true)
                }
            }
        }
    }
}
