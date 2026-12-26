import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as NativeDialogs

RunPanelWindow {
    id: root

    title: "📋 生成确认清单"

    minimumWidth: 900
    minimumHeight: 560
    defaultWidth: 1100
    defaultHeight: 700

    readonly property var stats: api.stats
    readonly property int rowHeight: 44

    readonly property int checkWidth: 60
    readonly property int assetWidth: 145
    readonly property int monthWidth: 104
    readonly property int multWidth: 120
    readonly property int billWidth: 120
    readonly property int highlightWidth: 62

    property string editMode: ""

    function requireMarked() {
        if (api.markedCount > 0)
            return true

        inform("提示", "请先选中要修改的行")
        return false
    }

    function beginBatch(mode) {
        if (!requireMarked())
            return

        editMode = mode
        batchInput.text = mode === "mult"
                        ? Number(api.globalMultiplier).toFixed(2)
                        : ""
        batchDialog.open()
    }

    onStarting: {
        editMode = ""
        list.positionViewAtBeginning()
        directory.text = api.outputDir
    }

    onStopping: {
        batchDialog.close()
        resetDialog.close()
        folderDialog.close()
        folderPicker.close()
    }

    Connections {
        target: root.api

        function onChanged() {
            if (!directory.activeFocus
                    && directory.text !== root.api.outputDir)
                directory.text = root.api.outputDir
        }
    }

    component HeaderCell: Label {
        color: root.muted
        font.bold: true
        font.pixelSize: root.smallSize
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        Layout.fillHeight: true
        elide: Text.ElideRight
    }

    component ValueCell: Item {
        id: cell

        required property string value
        required property int groupIndex
        property string hint: value

        Layout.fillHeight: true

        Label {
            anchors.fill: parent
            anchors.leftMargin: 7
            anchors.rightMargin: 7
            text: cell.value
            color: root.ink
            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
            textFormat: Text.PlainText
        }

        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true

            onClicked: function(event) {
                root.api.mark(cell.groupIndex, event.modifiers)
            }
        }

        ToolTip.visible: mouse.containsMouse && hint.length > 0
        ToolTip.text: hint
        ToolTip.delay: 500
    }

    component ParameterCell: TextField {
        id: editor

        required property int groupIndex
        required property string field
        required property string shown
        required property bool customValue
        required property bool overwrite

        property bool pending: false
        property string draft: ""

        Layout.fillHeight: true
        Layout.topMargin: 4
        Layout.bottomMargin: 4

        selectByMouse: true
        horizontalAlignment: Text.AlignRight
        color: root.ink

        Binding {
            target: editor
            property: "text"
            value: editor.shown
            when: !editor.pending
            restoreMode: Binding.RestoreNone
        }

        background: Rectangle {
            radius: root.radius
            color: editor.overwrite
                   ? root.warningWash
                   : editor.customValue
                     ? root.accentWash
                     : root.card
            border.width: editor.activeFocus ? 2 : 1
            border.color: editor.activeFocus ? root.accent : root.line
        }

        ToolTip.visible: hovered && (customValue || overwrite)
        ToolTip.text: overwrite
                      ? "将覆盖现有文件"
                      : field === "mult" ? "自定义倍率" : "自定义容量"

        onTextEdited: {
            draft = text
            pending = true
        }

        function commit() {
            if (!pending)
                return

            let value = draft
            pending = false
            root.api.edit(groupIndex, field, value)
        }

        onEditingFinished: commit()

        Keys.onEscapePressed: function(event) {
            pending = false
            focus = false
            event.accepted = true
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 22

            Label {
                text: "总计: " + root.stats.total + " 张图表"
                color: root.accent
                font.bold: true
                font.pixelSize: root.bodySize + 2
            }

            Label {
                text: "已勾选: " + root.stats.checked
                color: root.ink
            }

            Label {
                text: "⚠ 将覆盖: " + root.stats.overwrite + " 个文件"
                color: root.warning
                font.bold: true
            }

            Label {
                visible: root.stats.customMult > 0
                         || root.stats.customBill > 0
                text: "⚠ 有未保存的自定义更改"
                color: root.warning
                font.bold: true
            }

            Item { Layout.fillWidth: true }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true

            radius: root.radius
            color: root.card
            border.color: root.line
            clip: true

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1
                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 42
                    color: root.raised

                    RowLayout {
                        anchors.fill: parent
                        anchors.rightMargin: 14
                        spacing: 5

                        HeaderCell {
                            text: "选择"
                            Layout.preferredWidth: root.checkWidth
                        }

                        HeaderCell {
                            text: "表号"
                            Layout.preferredWidth: root.assetWidth
                        }

                        HeaderCell {
                            text: "月份"
                            Layout.preferredWidth: root.monthWidth
                        }

                        HeaderCell {
                            text: "倍率"
                            Layout.preferredWidth: root.multWidth
                        }

                        HeaderCell {
                            text: "容量线"
                            Layout.preferredWidth: root.billWidth
                        }

                        HeaderCell {
                            text: "文件名预览"
                            Layout.fillWidth: true
                        }

                        HeaderCell {
                            text: "高亮"
                            Layout.preferredWidth: root.highlightWidth
                        }
                    }
                }

                ListView {
                    id: list

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    clip: true
                    model: root.api.rows
                    boundsBehavior: Flickable.StopAtBounds
                    reuseItems: false
                    cacheBuffer: 400

                    ScrollBar.vertical: ScrollBar {}

                    onMovementStarted: forceActiveFocus()

                    delegate: Rectangle {
                        id: row

                        required property int index
                        required property var entry

                        width: ListView.view.width
                        height: root.rowHeight

                        color: entry.overwrite
                               ? root.warningWash
                               : entry.selected
                                 ? root.accentWash
                                 : index % 2 === 0
                                   ? root.card : root.raised

                        Rectangle {
                            anchors.left: parent.left
                            anchors.top: parent.top
                            anchors.bottom: parent.bottom
                            width: 3
                            visible: row.entry.selected
                            color: root.accent
                        }

                        Rectangle {
                            anchors.bottom: parent.bottom
                            width: parent.width
                            height: 1
                            color: root.line
                        }

                        RowLayout {
                            anchors.fill: parent
                            anchors.rightMargin: 14
                            spacing: 5

                            Item {
                                Layout.preferredWidth: root.checkWidth
                                Layout.fillHeight: true

                                CheckBox {
                                    implicitHeight: theme.ctlSm
                                    anchors.centerIn: parent
                                    checked: row.entry.checked
                                    onClicked: root.api.setChecked(
                                        row.entry.groupIndex, checked
                                    )
                                }
                            }

                            ValueCell {
                                Layout.preferredWidth: root.assetWidth
                                value: row.entry.asset
                                groupIndex: row.entry.groupIndex
                            }

                            ValueCell {
                                Layout.preferredWidth: root.monthWidth
                                value: row.entry.month
                                groupIndex: row.entry.groupIndex
                            }

                            ParameterCell {
                                Layout.preferredWidth: root.multWidth
                                groupIndex: row.entry.groupIndex
                                field: "mult"
                                shown: row.entry.multText
                                customValue: row.entry.customMult
                                overwrite: row.entry.overwrite
                            }

                            ParameterCell {
                                Layout.preferredWidth: root.billWidth
                                groupIndex: row.entry.groupIndex
                                field: "bill"
                                shown: row.entry.billText
                                customValue: row.entry.customBill
                                overwrite: row.entry.overwrite
                            }

                            ValueCell {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 40
                                value: row.entry.preview
                                groupIndex: row.entry.groupIndex

                                hint: row.entry.overwrite
                                      ? "将覆盖现有文件\n" + value
                                      : value
                            }

                            Item {
                                Layout.preferredWidth: root.highlightWidth
                                Layout.fillHeight: true

                                CheckBox {
                                    implicitHeight: theme.ctlSm
                                    anchors.centerIn: parent
                                    checked: row.entry.highlight
                                    ToolTip.visible: hovered
                                    ToolTip.text: "装号高亮"

                                    onClicked: root.api.setHighlight(
                                        row.entry.groupIndex, checked
                                    )
                                }
                            }
                        }
                    }

                    Label {
                        anchors.centerIn: parent
                        visible: list.count === 0
                        color: root.muted

                        text: root.api.customOnly
                              ? "没有自定义项"
                              : "没有待生成的图表"
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 9

            Label {
                text: "修改选中: " + root.api.markedCount + " 行"
                color: root.ink
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "🔢 倍率…"
                onClicked: root.beginBatch("mult")
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "📏 容量…"
                onClicked: root.beginBatch("bill")
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "🔄 重置自定义"
                onClicked: {
                    if (root.requireMarked())
                        resetDialog.open()
                }
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "🔍 仅显示自定义项"
                checkable: true
                checked: root.api.customOnly
                onClicked: root.api.setCustomOnly(checked)
            }

            Item { Layout.fillWidth: true }

            Label {
                color: root.muted
                font.pixelSize: root.smallSize
                text: "Ctrl 多选 · Shift 连选"
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Button {
                implicitHeight: theme.ctlMd
                text: "☑ 全选"
                onClicked: root.api.selectAll()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "☐ 全不选"
                onClicked: root.api.selectNone()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "🔄 反选"
                onClicked: root.api.invert()
            }

            Item { Layout.fillWidth: true }
        }

        RowLayout {
            Layout.fillWidth: true

            Label {
                text: "更改输出目录:"
                color: root.ink
            }

            TextField {
                id: directory

                Layout.fillWidth: true
                selectByMouse: true

                onTextEdited: root.api.setOutputDir(text)
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "📁 浏览"
                onClicked: {
                    folderPicker.currentFolder = root.api.folderUrl()
                    folderPicker.open()
                }
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "新建文件夹"
                onClicked: {
                    folderName.text = "子目录"
                    folderDialog.open()
                }
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "打开文件夹"
                onClicked: root.api.openFolder()
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Item { Layout.fillWidth: true }

            Button {
                implicitHeight: theme.ctlMd
                text: "✅ 确定生成"
                highlighted: true

                onClicked: {
                    forceActiveFocus()
                    root.api.confirm()
                }
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "🔙 返回预览窗口"
                visible: !root.api.quickMode
                onClicked: root.api.returnPreview()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "取消"
                onClicked: root.api.cancel()
            }
        }
    }

    NativeDialogs.FolderDialog {
        id: folderPicker

        title: "选择目录"

        onAccepted: {
            root.api.chooseFolder(selectedFolder)
            directory.text = root.api.outputDir
        }
    }

    Dialog {
        id: batchDialog

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true
        width: 390

        title: root.editMode === "mult"
               ? "批量设置倍率" : "批量设置容量"

        onOpened: {
            batchInput.forceActiveFocus()
            batchInput.selectAll()
        }

        function submit() {
            let ok = root.editMode === "mult"
                     ? root.api.batchMultiplier(batchInput.text)
                     : root.api.batchBilling(batchInput.text)

            if (ok)
                close()
        }

        contentItem: ColumnLayout {
            spacing: 12

            Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap

                text: root.editMode === "mult"
                      ? "输入新的倍率值（0.01 ～ 10000000）:"
                      : "输入容量值（留空表示删除容量）:"
            }

            TextField {
                id: batchInput

                Layout.fillWidth: true
                selectByMouse: true
                onAccepted: batchDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "确定"
                    highlighted: true
                    onClicked: batchDialog.submit()
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "取消"
                    onClicked: batchDialog.close()
                }
            }
        }
    }

    Dialog {
        id: resetDialog

        parent: Overlay.overlay
        anchors.centerIn: parent

        title: "确认"
        modal: true
        width: 400

        standardButtons: Dialog.Yes | Dialog.No

        contentItem: Label {
            text: "清除选中行的所有自定义倍率和容量？"
            padding: 10
        }

        onAccepted: root.api.resetCustom()
    }

    Dialog {
        id: folderDialog

        parent: Overlay.overlay
        anchors.centerIn: parent

        title: "新建文件夹"
        modal: true
        width: 390

        function submit() {
            if (root.api.makeFolder(folderName.text)) {
                directory.text = root.api.outputDir
                close()
            }
        }

        onOpened: {
            folderName.forceActiveFocus()
            folderName.selectAll()
        }

        contentItem: ColumnLayout {
            spacing: 12

            Label { text: "输入文件夹名称:" }

            TextField {
                id: folderName

                Layout.fillWidth: true
                selectByMouse: true
                onAccepted: folderDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "确定"
                    highlighted: true
                    onClicked: folderDialog.submit()
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "取消"
                    onClicked: folderDialog.close()
                }
            }
        }
    }
}
