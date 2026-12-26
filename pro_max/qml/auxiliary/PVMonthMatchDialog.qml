import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AuxiliaryWindow {
    id: root

    dialogKind: "match"

    title: "📅 光伏数据月份匹配"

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

                text: "🔄 自动匹配"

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

                text: "✔ 确认"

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

                text: "❌ 取消"

                font.pixelSize: root.skin.fsBody

                onClicked: root.cancelDialog()
            }
        }
    }
}
