pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

StrategyWindow {
    id: root

    geometryKey: "ProvinceStrategyEditDialog"

    minimumWidth: 750
    minimumHeight: 500

    initialWidth: 840
    initialHeight: 580

    title: qsTr("编辑省份策略 - ") + provinceName

    property string provinceName: ""

    property var provinceData: ({
        groups: [],
        covered: []
    })

    property int priceRequestId: -1

    property string pendingPriceMessage: ""
    property bool pendingPriceSuccess: false

    readonly property bool priceBusy:
        priceRequestId >= 0

    readonly property string selectedGroup:
        groupList.currentIndex >= 0
        && groupList.currentIndex < provinceData.groups.length
        ? provinceData.groups[groupList.currentIndex].name
        : ""

    signal strategySaved(string province)

    function openProvince(name) {
        provinceName = name

        priceRequestId = -1
        pendingPriceMessage = ""

        if (!refresh()) {
            return
        }

        present()
    }

    function refresh() {
        let result = run(
            "province",
            { province: provinceName }
        )

        if (!result) {
            return false
        }

        provinceData = result.data

        groupList.currentIndex = -1

        return true
    }

    function addGroup() {
        groupEditor.openGroup(
            provinceName,
            ""
        )
    }

    function editGroup() {
        if (!selectedGroup) {
            return
        }

        groupEditor.openGroup(
            provinceName,
            selectedGroup
        )
    }

    function deleteGroup() {
        if (!selectedGroup) {
            return
        }

        let name = selectedGroup

        confirm(
            qsTr("确认"),
            qsTr("删除策略组\"") + name + "\"?",
            function() {
                let result = root.run(
                    "deleteGroup",
                    {
                        province: root.provinceName,
                        group: name
                    }
                )

                if (!result) {
                    return
                }

                root.refresh()

                root.strategySaved(
                    root.provinceName
                )
            }
        )
    }

    function fetchPrice() {
        if (priceBusy) {
            return
        }

        priceRequestId = api.fetchPrice(provinceName)
    }

    function showPendingPrice() {
        if (
            !visible
            || groupEditor.visible
            || messageVisible
            || !pendingPriceMessage
        ) {
            return
        }

        let message = pendingPriceMessage
        let success = pendingPriceSuccess

        pendingPriceMessage = ""

        warn(
            success
            ? qsTr("电价数据已拉取")
            : qsTr("电价数据拉取失败"),
            message
        )
    }

    onClosing: function(event) {
        priceRequestId = -1
        pendingPriceMessage = ""
    }

    onMessageVisibleChanged: {
        if (!messageVisible) {
            Qt.callLater(showPendingPrice)
        }
    }

    Connections {
        target: root.api

        function onPriceReady(requestId, success, message) {
            if (
                requestId !== root.priceRequestId
                || !root.visible
            ) {
                return
            }

            root.priceRequestId = -1

            root.pendingPriceSuccess = success
            root.pendingPriceMessage = message

            root.showPendingPrice()
        }
    }

    GroupPeriodEditDialog {
        id: groupEditor

        api: root.api
        skin: root.skin

        transientParent: root

        onGroupSaved: function(province, groupName) {
            root.refresh()

            root.strategySaved(province)
        }

        onVisibleChanged: {
            if (!visible) {
                Qt.callLater(root.showPendingPrice)
            }
        }
    }

    // 兼容数值字号及 QFont 类型的字阶 token。
    component UiText: Text {
        id: textControl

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

    component Divider: Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 1

        color: root.skin.borderSubtle
    }

    // 表头与数据行共用列宽，避免滚动时列错位。
    component GroupColumns: RowLayout {
        id: columns

        property bool header: false
        property var entry: null

        anchors.fill: parent

        anchors.leftMargin: root.skin.sp4
        anchors.rightMargin: root.skin.sp5

        spacing: root.skin.sp3

        UiText {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.preferredWidth: 240

            text: columns.header
                  ? qsTr("策略组名称")
                  : columns.entry
                    ? columns.entry.name
                    : ""

            typeToken: columns.header
                       ? root.skin.fTableHeader
                       : root.skin.fTable

            emphasized: columns.header

            color: columns.header
                   ? root.skin.textSecondary
                   : root.skin.textPrimary
        }

        UiText {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.preferredWidth: 300

            text: columns.header
                  ? qsTr("适用月份")
                  : columns.entry
                    ? columns.entry.months
                    : ""

            typeToken: columns.header
                       ? root.skin.fTableHeader
                       : root.skin.fTable

            emphasized: columns.header

            color: root.skin.textSecondary
        }

        UiText {
            Layout.minimumWidth: 80
            Layout.preferredWidth: 80
            Layout.maximumWidth: 80

            text: columns.header
                  ? qsTr("时段数")
                  : columns.entry
                    ? String(columns.entry.periodCount)
                    : ""

            typeToken: columns.header
                       ? root.skin.fTableHeader
                       : root.skin.fTable

            emphasized: columns.header

            color: columns.header
                   ? root.skin.textSecondary
                   : root.skin.textPrimary

            horizontalAlignment: Text.AlignHCenter
        }
    }

    ColumnLayout {
        anchors.fill: parent

        spacing: 0

        // 主工作区
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.margins: root.skin.sp4

            spacing: root.skin.sp3

            // 省份摘要
            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: root.skin.controlHeight

                spacing: root.skin.sp3

                Rectangle {
                    Layout.preferredWidth: 3
                    Layout.preferredHeight: 20

                    radius: 1.5

                    color: root.skin.accent
                }

                UiText {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: qsTr("省份: ") + root.provinceName

                    typeToken: root.skin.fDialogTitle
                    emphasized: true
                }

                Rectangle {
                    implicitWidth: groupCountLabel.implicitWidth
                                   + root.skin.sp3 * 2

                    implicitHeight: 24

                    radius: root.skin.radiusCtl
                    color: root.skin.surfaceSubtle

                    border.width: 1
                    border.color: root.skin.borderSubtle

                    UiText {
                        id: groupCountLabel

                        anchors.centerIn: parent

                        text: root.provinceData.groups.length
                              + qsTr(" 个策略组")

                        typeToken: root.skin.fCaption

                        color: root.skin.textSecondary
                    }
                }
            }

            // 策略组工作面
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 150

                radius: root.skin.radiusPanel

                color: root.skin.surface

                border.width: 1
                border.color: root.skin.border

                clip: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 1

                    spacing: 0

                    // 44 px 命令栏
                    Item {
                        Layout.fillWidth: true

                        Layout.preferredHeight:
                            root.skin.toolbarHeight

                        RowLayout {
                            anchors.fill: parent

                            anchors.leftMargin: root.skin.sp2
                            anchors.rightMargin: root.skin.sp3

                            spacing: root.skin.sp2

                            StrategyButton {
                                skin: root.skin

                                text: qsTr("添加策略组")
                                kind: "primary"

                                onClicked: root.addGroup()
                            }

                            StrategyButton {
                                skin: root.skin

                                text: qsTr("编辑选中组")

                                enabled: !!root.selectedGroup

                                onClicked: root.editGroup()
                            }

                            StrategyButton {
                                skin: root.skin

                                text: qsTr("删除选中组")
                                kind: "danger"

                                enabled: !!root.selectedGroup

                                onClicked: root.deleteGroup()
                            }

                            Item {
                                Layout.fillWidth: true
                            }

                            Rectangle {
                                Layout.preferredWidth: 1
                                Layout.preferredHeight: 20

                                color: root.skin.border
                            }

                            BusyIndicator {
                                Layout.preferredWidth: 22
                                Layout.preferredHeight: 22

                                running: root.priceBusy
                                visible: running

                                palette.dark: root.skin.accent
                            }

                            StrategyButton {
                                skin: root.skin

                                text: root.priceBusy
                                      ? qsTr("正在拉取…")
                                      : qsTr("拉取电价参考")

                                enabled: !root.priceBusy

                                ToolTip.visible: hovered
                                ToolTip.delay: 500
                                ToolTip.text: qsTr("联网拉取各省电价参考表（按省名匹配，不区分月份和电压等级）；需手动填写时段配置，不会自动修改当前策略")

                                onClicked: root.fetchPrice()
                            }
                        }
                    }

                    Divider {}

                    // 表头
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: root.skin.rowHeight

                        color: root.skin.surfaceSubtle

                        GroupColumns {
                            header: true
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 1

                            color: root.skin.borderSubtle
                        }
                    }

                    // 策略组列表
                    ListView {
                        id: groupList

                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        model: root.provinceData.groups

                        currentIndex: -1

                        clip: true

                        boundsBehavior: Flickable.StopAtBounds

                        ScrollBar.vertical: ScrollBar {
                            policy: ScrollBar.AsNeeded
                        }

                        delegate: Rectangle {
                            id: groupRow

                            required property int index
                            required property var modelData

                            readonly property bool selected:
                                ListView.isCurrentItem

                            width: groupList.width
                            height: root.skin.rowHeight

                            color: {
                                if (selected) {
                                    if (!root.active) {
                                        return root.skin.selectionInactive
                                    }

                                    return rowMouse.containsMouse
                                            ? root.skin.selectionHover
                                            : root.skin.selection
                                }

                                if (rowMouse.pressed) {
                                    return root.skin.surfacePressed
                                }

                                if (rowMouse.containsMouse) {
                                    return root.skin.surfaceHover
                                }

                                return root.skin.surface
                            }

                            Rectangle {
                                anchors.left: parent.left
                                anchors.verticalCenter:
                                    parent.verticalCenter

                                anchors.leftMargin: 2

                                width: 3
                                height: Math.min(18, parent.height - 8)

                                radius: 1.5

                                visible: groupRow.selected

                                color: root.skin.accent
                            }

                            GroupColumns {
                                entry: groupRow.modelData
                            }

                            Rectangle {
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.bottom: parent.bottom

                                height: 1

                                color: root.skin.borderSubtle

                                visible: !groupRow.selected
                            }

                            MouseArea {
                                id: rowMouse

                                anchors.fill: parent

                                hoverEnabled: true

                                onClicked: {
                                    groupList.currentIndex =
                                        groupRow.index
                                }

                                onDoubleClicked: {
                                    groupList.currentIndex =
                                        groupRow.index

                                    root.editGroup()
                                }
                            }
                        }

                        UiText {
                            anchors.centerIn: parent

                            width: Math.max(
                                0,
                                parent.width - root.skin.sp4 * 2
                            )

                            visible: groupList.count === 0

                            text: qsTr("暂未配置策略组")

                            typeToken: root.skin.fBody

                            color: root.skin.textTertiary

                            horizontalAlignment: Text.AlignHCenter
                        }
                    }
                }
            }

            // 月份覆盖
            Rectangle {
                Layout.fillWidth: true

                implicitHeight: coverageLayout.implicitHeight
                                + root.skin.sp3 * 2

                radius: root.skin.radiusPanel

                color: root.skin.surface

                border.width: 1
                border.color: root.skin.border

                ColumnLayout {
                    id: coverageLayout

                    anchors.fill: parent
                    anchors.margins: root.skin.sp3

                    spacing: root.skin.sp2

                    RowLayout {
                        Layout.fillWidth: true

                        spacing: root.skin.sp3

                        UiText {
                            text: qsTr("月份覆盖:")

                            typeToken: root.skin.fSectionTitle
                            emphasized: true
                        }

                        UiText {
                            text: qsTr("已覆盖 ")
                                  + root.provinceData.covered.length
                                  + " / 12"

                            typeToken: root.skin.fCaption

                            color: root.skin.textSecondary
                        }

                        Item {
                            Layout.fillWidth: true
                        }

                        UiText {
                            text: qsTr("● 已覆盖")

                            typeToken: root.skin.fCaption

                            color: root.skin.ok
                        }

                        UiText {
                            text: qsTr("● 未覆盖")

                            typeToken: root.skin.fCaption

                            color: root.skin.danger
                        }
                    }

                    GridLayout {
                        Layout.fillWidth: true

                        columns: 6

                        rowSpacing: root.skin.sp2
                        columnSpacing: root.skin.sp2

                        Repeater {
                            model: 12

                            delegate: Rectangle {
                                id: monthCell

                                required property int index

                                readonly property int month:
                                    index + 1

                                readonly property bool covered:
                                    root.provinceData.covered
                                        .indexOf(month) >= 0

                                readonly property color stateColor:
                                    covered
                                    ? root.skin.ok
                                    : root.skin.danger

                                Layout.fillWidth: true
                                Layout.preferredWidth: 100

                                Layout.preferredHeight:
                                    root.skin.rowHeight - 4

                                radius: root.skin.radiusCtl

                                color: covered
                                       ? root.skin.okBg
                                       : root.skin.dangerBg

                                border.width: 1

                                border.color: Qt.rgba(
                                    stateColor.r,
                                    stateColor.g,
                                    stateColor.b,
                                    0.22
                                )

                                RowLayout {
                                    anchors.centerIn: parent

                                    spacing: root.skin.sp2

                                    Rectangle {
                                        Layout.preferredWidth: 6
                                        Layout.preferredHeight: 6

                                        radius: 3

                                        color: monthCell.stateColor
                                    }

                                    UiText {
                                        text: monthCell.month + qsTr("月")

                                        typeToken: root.skin.fCaption
                                        emphasized: true

                                        color: monthCell.stateColor
                                    }
                                }
                            }
                        }
                    }
                }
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

                    text: qsTr("关闭")

                    onClicked: root.close()
                }
            }
        }
    }
}
