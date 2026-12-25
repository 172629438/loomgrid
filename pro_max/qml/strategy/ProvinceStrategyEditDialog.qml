
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

StrategyWindow {
    id: root

    geometryKey: "ProvinceStrategyEditDialog"

    minimumWidth: 750
    minimumHeight: 500

    initialWidth: 800
    initialHeight: 550

    title: "🗺 编辑省份策略 - " + provinceName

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
            "确认",
            "删除策略组\"" + name + "\"?",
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
            ? "电价数据已拉取"
            : "电价数据拉取失败",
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

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22

        spacing: 12

        RowLayout {
            Layout.fillWidth: true

            Label {
                text: "省份: " + root.provinceName

                color: root.textColor

                font.pixelSize: root.fontLarge
                font.bold: true
            }

            Item {
                Layout.fillWidth: true
            }

            Label {
                text: root.provinceData.groups.length
                      + " 个策略组"

                color: root.mutedColor
                font.pixelSize: root.fontSmall
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 130

            color: root.panelColor

            radius: root.radiusNormal

            border.width: 1
            border.color: root.lineColor

            clip: true

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1

                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 38

                    color: root.raisedColor

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 14
                        anchors.rightMargin: 18

                        spacing: 12

                        Label {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 240

                            text: "策略组名称"

                            color: root.textColor
                            font.bold: true
                        }

                        Label {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 260

                            text: "适用月份"

                            color: root.textColor
                            font.bold: true
                        }

                        Label {
                            Layout.preferredWidth: 90

                            text: "时段数"

                            color: root.textColor
                            font.bold: true

                            horizontalAlignment:
                                Text.AlignHCenter
                        }
                    }
                }

                ListView {
                    id: groupList

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    model: root.provinceData.groups

                    currentIndex: -1

                    clip: true

                    boundsBehavior: Flickable.StopAtBounds

                    ScrollBar.vertical: ScrollBar {}

                    delegate: Rectangle {
                        id: groupRow

                        required property int index
                        required property var modelData

                        width: groupList.width
                        height: 42

                        color: ListView.isCurrentItem
                               ? root.tint(
                                     root.accentColor,
                                     0.17
                                 )
                               : rowMouse.containsMouse
                                 ? root.tint(
                                       root.accentColor,
                                       0.06
                                   )
                                 : root.panelColor

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 1

                            color: root.lineColor
                        }

                        RowLayout {
                            anchors.fill: parent

                            anchors.leftMargin: 14
                            anchors.rightMargin: 18

                            spacing: 12

                            Label {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 240

                                text: groupRow.modelData.name

                                color: root.textColor

                                elide: Text.ElideRight
                            }

                            Label {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 260

                                text: groupRow.modelData.months

                                color: root.mutedColor

                                elide: Text.ElideRight
                            }

                            Label {
                                Layout.preferredWidth: 90

                                text:
                                    groupRow.modelData.periodCount

                                color: root.accentColor

                                font.bold: true

                                horizontalAlignment:
                                    Text.AlignHCenter
                            }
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

                    Label {
                        anchors.centerIn: parent

                        visible: groupList.count === 0

                        text: "暂未配置策略组"

                        color: root.mutedColor
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Label {
                text: "月份覆盖:"

                color: root.textColor

                font.bold: true
            }

            Item {
                Layout.fillWidth: true
            }

            Label {
                text: "已覆盖 "
                      + root.provinceData.covered.length
                      + " / 12"

                color: root.mutedColor

                font.pixelSize: root.fontSmall
            }

            Label {
                text: "● 已覆盖"

                color: root.successColor

                font.pixelSize: root.fontSmall
            }

            Label {
                text: "● 未覆盖"

                color: root.dangerColor

                font.pixelSize: root.fontSmall
            }
        }

        GridLayout {
            Layout.fillWidth: true

            columns: 4

            rowSpacing: 6
            columnSpacing: 10

            Repeater {
                model: 12

                delegate: Rectangle {
                    required property int index

                    readonly property int month: index + 1

                    readonly property bool covered:
                        root.provinceData.covered
                            .indexOf(month) >= 0

                    readonly property color stateColor:
                        covered
                        ? root.successColor
                        : root.dangerColor

                    Layout.fillWidth: true
                    Layout.preferredHeight: 29

                    radius: root.radiusSmall

                    color: root.tint(stateColor, 0.11)

                    border.width: 1
                    border.color: root.tint(stateColor, 0.36)

                    Label {
                        anchors.centerIn: parent

                        text: parent.month + "月"

                        color: parent.stateColor

                        font.bold: true
                        font.pixelSize: root.fontSmall
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 9

            StrategyButton {
                skin: root.skin

                text: "添加策略组"
                kind: "primary"

                onClicked: root.addGroup()
            }

            StrategyButton {
                skin: root.skin

                text: "编辑选中组"

                enabled: !!root.selectedGroup

                onClicked: root.editGroup()
            }

            StrategyButton {
                skin: root.skin

                text: "删除选中组"
                kind: "danger"

                enabled: !!root.selectedGroup

                onClicked: root.deleteGroup()
            }

            StrategyButton {
                skin: root.skin

                text: root.priceBusy
                      ? "正在拉取…"
                      : "拉取电价参考"

                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: "联网拉取各省电价参考表（按省名匹配，不区分月份和电压等级）；需手动填写时段配置，不会自动修改当前策略"

                enabled: !root.priceBusy

                onClicked: root.fetchPrice()
            }

            BusyIndicator {
                Layout.preferredWidth: 26
                Layout.preferredHeight: 26

                running: root.priceBusy
                visible: running
            }

            Item {
                Layout.fillWidth: true
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Item {
                Layout.fillWidth: true
            }

            StrategyButton {
                skin: root.skin

                text: "关闭"

                onClicked: root.close()
            }
        }
    }
}
