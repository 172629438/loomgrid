pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../../../qml_kit"

StrategyWindow {
    id: root

    geometryKey: "PeriodEditDialog"

    title: qsTr("编辑时段")

    minimumWidth: 400
    minimumHeight: 260

    initialWidth: 440
    initialHeight: 280

    property int editingIndex: -1

    signal periodSaved(var draftState)

    function openPeriod(index) {
        let result = run(
            "periodForm",
            { index: index }
        )

        if (!result) {
            return
        }

        let data = result.data

        editingIndex = data.index

        startField.text = data.start
        endField.text = data.end

        typeCombo.model = data.labels
        typeCombo.currentIndex = data.typeIndex

        present()

        startField.forceActiveFocus()
        startField.selectAll()
    }

    function submit() {
        let result = run(
            "putPeriod",
            {
                index: editingIndex,
                start: startField.text,
                end: endField.text,
                typeIndex: typeCombo.currentIndex
            }
        )

        if (!result) {
            return
        }

        periodSaved(result.data)
        close()
    }

    component UiText: Text {
        property var typeToken: root.skin.fBody
        property bool emphasized: false

        textFormat: Text.PlainText

        color: root.skin.textPrimary

        font: {
            if (typeof typeToken === "number") {
                return Qt.font({
                    pixelSize: typeToken,
                    weight: emphasized
                            ? Font.DemiBold
                            : Font.Normal
                })
            }

            return typeToken
        }

        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    component FormLabel: UiText {
        Layout.minimumWidth: 72
        Layout.preferredWidth: 72

        typeToken: root.skin.fBodyStrong

        emphasized: true

        color: root.skin.textPrimary
    }

    component TimeField: LgTextField {
        id: fieldControl

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        Layout.preferredHeight: root.skin.inputHeight

        implicitHeight: root.skin.inputHeight

        selectByMouse: true
        hoverEnabled: true

        leftPadding: root.skin.sp3
        rightPadding: root.skin.sp3
        topPadding: 0
        bottomPadding: 0

        verticalAlignment: TextInput.AlignVCenter

        color: enabled
               ? root.skin.textPrimary
               : root.skin.textDisabled

        placeholderTextColor: root.skin.textTertiary

        selectionColor: root.skin.accent
        selectedTextColor: root.skin.onAccent

        font: {
            let token = root.skin.fControl

            return typeof token === "number"
                    ? Qt.font({ pixelSize: token })
                    : token
        }

        background: Rectangle {
            radius: root.skin.radiusCtl

            color: fieldControl.enabled
                   ? root.skin.surfaceInput
                   : root.skin.disabledBg

            border.width: 1

            border.color: {
                if (!fieldControl.enabled) {
                    return root.skin.borderSubtle
                }

                if (fieldControl.activeFocus) {
                    return root.skin.focus
                }

                if (fieldControl.hovered) {
                    return root.skin.borderStrong
                }

                return root.skin.border
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                anchors.leftMargin: 2
                anchors.rightMargin: 2

                height: fieldControl.activeFocus ? 2 : 1

                radius: 1

                color: fieldControl.activeFocus
                       ? root.skin.accent
                       : root.skin.borderStrong

                visible: fieldControl.enabled
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent

        spacing: 0

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.margins: root.skin.sp4

            spacing: root.skin.sp3

            GridLayout {
                Layout.fillWidth: true

                columns: 2

                columnSpacing: root.skin.sp3
                rowSpacing: root.skin.sp3

                FormLabel {
                    text: qsTr("开始时间")
                }

                TimeField {
                    id: startField

                    placeholderText: qsTr("例: 08:30 / 8.5 / 8 30")

                    Accessible.name: qsTr("开始时间")

                    onAccepted: {
                        endField.forceActiveFocus()
                        endField.selectAll()
                    }
                }

                FormLabel {
                    text: qsTr("结束时间")
                }

                TimeField {
                    id: endField

                    placeholderText: qsTr("例: 11:00 / 11.5")

                    Accessible.name: qsTr("结束时间")

                    onAccepted: root.submit()
                }

                FormLabel {
                    text: qsTr("类型")
                }

                LgCombo {
                    id: typeCombo

                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    Layout.preferredHeight: root.skin.inputHeight

                    implicitHeight: root.skin.inputHeight

                    hoverEnabled: true

                    leftPadding: root.skin.sp3
                    rightPadding: root.skin.sp3 + 20
                    topPadding: 0
                    bottomPadding: 0

                    Accessible.name: qsTr("类型")

                    font: {
                        let token = root.skin.fControl

                        return typeof token === "number"
                                ? Qt.font({ pixelSize: token })
                                : token
                    }

                    contentItem: UiText {
                        text: typeCombo.displayText

                        typeToken: root.skin.fControl

                        color: typeCombo.enabled
                               ? root.skin.textPrimary
                               : root.skin.textDisabled
                    }

                    // 使用两条几何线绘制展开指示器。
                    indicator: Item {
                        id: comboIndicator

                        width: 16
                        height: 16

                        x: typeCombo.width
                           - width
                           - root.skin.sp3

                        y: Math.round(
                            (typeCombo.height - height) / 2
                        )

                        readonly property color strokeColor:
                            typeCombo.enabled
                            ? root.skin.textSecondary
                            : root.skin.textDisabled

                        rotation: typeCombo.popup.visible ? 180 : 0

                        Rectangle {
                            x: 2.0
                            y: 7.0

                            width: 7.0
                            height: 1.6

                            radius: 0.8

                            rotation: 42

                            color: comboIndicator.strokeColor
                        }

                        Rectangle {
                            x: 7.0
                            y: 7.0

                            width: 7.0
                            height: 1.6

                            radius: 0.8

                            rotation: -42

                            color: comboIndicator.strokeColor
                        }
                    }

                    background: Rectangle {
                        radius: root.skin.radiusCtl

                        color: {
                            if (!typeCombo.enabled) {
                                return root.skin.disabledBg
                            }

                            if (typeCombo.down) {
                                return root.skin.surfacePressed
                            }

                            if (typeCombo.hovered) {
                                return root.skin.surfaceHover
                            }

                            return root.skin.surfaceInput
                        }

                        border.width: 1

                        border.color: {
                            if (!typeCombo.enabled) {
                                return root.skin.borderSubtle
                            }

                            if (
                                typeCombo.activeFocus
                                || typeCombo.popup.visible
                            ) {
                                return root.skin.focus
                            }

                            if (typeCombo.hovered) {
                                return root.skin.borderStrong
                            }

                            return root.skin.border
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            anchors.leftMargin: 2
                            anchors.rightMargin: 2

                            height: typeCombo.activeFocus
                                    || typeCombo.popup.visible
                                    ? 2
                                    : 1

                            radius: 1

                            color: typeCombo.activeFocus
                                   || typeCombo.popup.visible
                                   ? root.skin.accent
                                   : root.skin.borderStrong

                            visible: typeCombo.enabled
                        }
                    }

                    delegate: ItemDelegate {
                        id: typeOption

                        required property int index
                        required property var modelData

                        width: typeCombo.popup.availableWidth

                        implicitHeight: root.skin.rowHeight

                        leftPadding: root.skin.sp3
                        rightPadding: root.skin.sp3
                        topPadding: 0
                        bottomPadding: 0

                        hoverEnabled: true

                        highlighted:
                            typeCombo.highlightedIndex === index

                        readonly property bool selected:
                            typeCombo.currentIndex === index

                        contentItem: UiText {
                            text: String(typeOption.modelData)

                            typeToken: root.skin.fControl

                            color: root.skin.textPrimary
                        }

                        background: Rectangle {
                            radius: root.skin.radiusCtl

                            color: {
                                if (typeOption.down) {
                                    return root.skin.surfacePressed
                                }

                                if (typeOption.selected) {
                                    return typeOption.highlighted
                                           || typeOption.hovered
                                           ? root.skin.selectionHover
                                           : root.skin.selection
                                }

                                if (
                                    typeOption.highlighted
                                    || typeOption.hovered
                                ) {
                                    return root.skin.surfaceHover
                                }

                                return root.skin.transparent
                            }

                            Rectangle {
                                anchors.left: parent.left

                                anchors.leftMargin: 2

                                anchors.verticalCenter:
                                    parent.verticalCenter

                                width: 3
                                height: 16

                                radius: 1.5

                                visible: typeOption.selected

                                color: root.skin.accent
                            }
                        }
                    }

                    popup: Popup {
                        id: typePopup

                        y: typeCombo.height + root.skin.sp1

                        width: typeCombo.width

                        implicitHeight: Math.min(
                            typeList.implicitHeight
                            + topPadding
                            + bottomPadding,
                            Math.max(
                                root.skin.rowHeight + 8,
                                root.height - root.skin.sp4 * 2
                            )
                        )

                        padding: root.skin.sp1
                        margins: root.skin.sp2

                        closePolicy:
                            Popup.CloseOnEscape
                            | Popup.CloseOnPressOutsideParent

                        contentItem: ListView {
                            id: typeList

                            clip: true

                            implicitHeight: contentHeight

                            model: typePopup.visible
                                   ? typeCombo.delegateModel
                                   : null

                            currentIndex: typeCombo.highlightedIndex

                            boundsBehavior: Flickable.StopAtBounds

                            highlightMoveDuration: 0

                            ScrollBar.vertical: ScrollBar {
                                policy: ScrollBar.AsNeeded
                            }
                        }

                        background: Rectangle {
                            radius: root.skin.radiusMenu

                            color: root.skin.surfaceRaised

                            border.width: 1
                            border.color: root.skin.borderStrong
                        }
                    }
                }
            }

            // 格式说明只提供输入示例，不增加前端校验规则。
            Rectangle {
                Layout.fillWidth: true

                implicitHeight: formatHint.implicitHeight
                                + root.skin.sp2 * 2

                radius: root.skin.radiusCtl

                color: root.skin.surfaceSubtle

                border.width: 1
                border.color: root.skin.borderSubtle

                RowLayout {
                    anchors.fill: parent

                    anchors.leftMargin: root.skin.sp3
                    anchors.rightMargin: root.skin.sp3
                    anchors.topMargin: root.skin.sp2
                    anchors.bottomMargin: root.skin.sp2

                    spacing: root.skin.sp2

                    Rectangle {
                        Layout.preferredWidth: 3
                        Layout.preferredHeight: 14

                        radius: 1.5

                        color: root.skin.info
                    }

                    UiText {
                        id: formatHint

                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: qsTr("支持格式: 08:30 / 8.5 / 8 30 / 830")

                        typeToken: root.skin.fCaption

                        color: root.skin.textSecondary

                        wrapMode: Text.WordWrap
                        elide: Text.ElideNone
                    }
                }
            }

            Item {
                Layout.fillHeight: true
                Layout.minimumHeight: 0
            }
        }

        // 底部操作栏
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 56
            Layout.minimumHeight: 56

            color: root.skin.surfaceSubtle

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1

                color: root.skin.border
            }

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: root.skin.sp4
                anchors.rightMargin: root.skin.sp4

                spacing: root.skin.sp2

                Item {
                    Layout.fillWidth: true
                }

                StrategyButton {
                    skin: root.skin

                    Layout.minimumWidth: 88

                    text: qsTr("取消")

                    onClicked: root.close()
                }

                StrategyButton {
                    skin: root.skin

                    Layout.minimumWidth: 88

                    text: qsTr("确定")
                    kind: "primary"

                    onClicked: root.submit()
                }
            }
        }
    }
}
