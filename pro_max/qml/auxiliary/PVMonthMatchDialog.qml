import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../../../qml_kit"

AuxiliaryWindow {
    id: root

    dialogKind: "match"

    title: qsTr("光伏数据月份匹配")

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

            text: qsTr("请匹配客供负荷月份与光伏发电量月份：")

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

                        text: qsTr("客供负荷月份")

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

                                LgCheck {
                                    Accessible.name: qsTr("选择该月份")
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

                text: qsTr("→\n匹\n配")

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

                        text: qsTr("光伏发电量月份")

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

                        text: qsTr("为每个负荷月份选择对应的光伏月份:")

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

                        text: qsTr("应用匹配")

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
                text: qsTr("自动匹配")

                onClicked: {
                    root.loadRows = root.api.autoMatch()
                }
            }

            Item {
                Layout.fillWidth: true
            }

            AuxiliaryWindow.ActionButton {
                Layout.minimumWidth: 104

                text: qsTr("确认")

                highlighted: true

                onClicked: {
                    root.api.acceptMatch(root.checkedRows)
                }
            }

            AuxiliaryWindow.ActionButton {
                Layout.minimumWidth: 104

                text: qsTr("取消")

                onClicked: root.cancelDialog()
            }
        }
    }
}
