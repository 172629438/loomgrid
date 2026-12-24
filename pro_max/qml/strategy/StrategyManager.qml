
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

StrategyWindow {
    id: root

    geometryKey: "ChargeDischargeManagerDialog"

    title: "🔋 充放时段策略管理"

    minimumWidth: 550
    minimumHeight: 420

    initialWidth: 550
    initialHeight: 420

    property var provinces: []
    property var treeRows: []

    property var collapsedProvinces: []

    property string resultProvince: ""

    property string toastMessage: ""

    readonly property var currentRow:
        tree.currentIndex >= 0
        && tree.currentIndex < treeRows.length
        ? treeRows[tree.currentIndex]
        : null

    readonly property string selectedProvince:
        currentRow ? currentRow.province : ""

    signal chosen(string province)
    signal finished(string province, bool accepted)

    property bool acceptedByUser: false

    function openManager() {
        acceptedByUser = false
        resultProvince = ""

        collapsedProvinces = []

        refreshTree()

        present()
    }

    function refreshTree() {
        let response = run("tree", {})

        if (!response) {
            return false
        }

        provinces = response.data

        rebuildTree()

        tree.currentIndex = -1

        return true
    }

    function rebuildTree() {
        let rows = []

        for (let i = 0; i < provinces.length; ++i) {
            let province = provinces[i]

            let expanded =
                collapsedProvinces.indexOf(
                    province.province
                ) < 0

            rows.push({
                kind: "province",
                province: province.province,
                name: province.province,
                months: "",
                periodCount: 0,
                expanded: expanded,
                hasChildren: province.groups.length > 0
            })

            if (!expanded) {
                continue
            }

            for (
                let j = 0;
                j < province.groups.length;
                ++j
            ) {
                let group = province.groups[j]

                rows.push({
                    kind: "group",
                    province: province.province,
                    name: group.name,
                    months: group.months,
                    periodCount: group.periodCount,
                    expanded: false,
                    hasChildren: false
                })
            }
        }

        treeRows = rows
    }

    function toggleProvince(name) {
        let collapsed = collapsedProvinces.slice()

        let index = collapsed.indexOf(name)

        if (index >= 0) {
            collapsed.splice(index, 1)
        } else {
            collapsed.push(name)
        }

        collapsedProvinces = collapsed

        rebuildTree()

        selectProvinceRow(name)
    }

    function selectProvinceRow(name) {
        tree.currentIndex = -1

        for (let i = 0; i < treeRows.length; ++i) {
            let row = treeRows[i]

            if (
                row.kind === "province"
                && row.province === name
            ) {
                tree.currentIndex = i

                tree.positionViewAtIndex(
                    i,
                    ListView.Contain
                )

                return
            }
        }
    }

    function newProvince() {
        prompt(
            "新建省份",
            "输入省份名称:",
            "",
            function(value) {
                let name = String(value).trim()

                if (!name) {
                    return
                }

                let response = root.run(
                    "addProvince",
                    { name: name }
                )

                if (response) {
                    root.refreshTree()
                }
            }
        )
    }

    function renameProvince(name) {
        if (!name) {
            return
        }

        prompt(
            "重命名省份",
            "输入新名称:",
            name,
            function(value) {
                let newName = String(value).trim()

                if (!newName || newName === name) {
                    return
                }

                let response = root.run(
                    "renameProvince",
                    {
                        oldName: name,
                        name: newName
                    }
                )

                if (!response) {
                    return
                }

                root.refreshTree()

                root.toast(
                    "省份已重命名为「"
                    + response.data
                    + "」"
                )
            }
        )
    }

    function editProvince(name) {
        if (!name) {
            return
        }

        provinceEditor.openProvince(name)
    }

    function deleteProvince(name) {
        if (!name) {
            return
        }

        confirm(
            "确认",
            "删除省份\""
            + name
            + "\"及其所有策略组?",
            function() {
                let response = root.run(
                    "deleteProvince",
                    { province: name }
                )

                if (response) {
                    root.refreshTree()
                }
            }
        )
    }

    function importBuiltin() {
        let response = run("importBuiltin", {})

        if (!response) {
            return
        }

        refreshTree()

        let result = response.data

        warn(
            result.failures.length
            ? "部分策略导入失败"
            : result.imported > 0
              ? "导入完成"
              : "提示",
            result.message
        )
    }

    function exportStrategy() {
        let province = selectedProvince

        if (!province) {
            warn("提示", "请选择省份")
            return
        }

        prompt(
            "导出策略",
            "策略名称:",
            province + "_导出",
            function(value) {
                if (!value) {
                    return
                }

                let result = root.run(
                    "exportStrategy",
                    {
                        province: province,
                        name: String(value)
                    }
                )

                if (!result) {
                    return
                }

                root.refreshTree()

                root.warn(
                    "完成",
                    "策略'"
                    + result.data
                    + "'已导出"
                )
            }
        )
    }

    function acceptSelection() {
        let response = run(
            "selectProvince",
            { province: selectedProvince }
        )

        if (!response) {
            return
        }

        resultProvince = response.data || ""

        acceptedByUser = true

        if (resultProvince) {
            chosen(resultProvince)
        }

        close()
    }

    function toast(message) {
        toastMessage = message
        toastTimer.restart()
    }

    onClosing: function(event) {
        if (!acceptedByUser) {
            resultProvince = ""
        }

        finished(
            resultProvince,
            acceptedByUser
        )
    }

    Timer {
        id: toastTimer

        interval: 2000
        repeat: false

        onTriggered: root.toastMessage = ""
    }

    ProvinceStrategyEditDialog {
        id: provinceEditor

        api: root.api
        skin: root.skin

        transientParent: root

        onStrategySaved: function(province) {
            root.refreshTree()
        }

        onVisibleChanged: {
            if (!visible && root.visible) {
                root.refreshTree()
            }
        }
    }

    Menu {
        id: provinceMenu

        property string province: ""

        MenuItem {
            text: "重命名省份"

            onTriggered: {
                root.renameProvince(
                    provinceMenu.province
                )
            }
        }

        MenuItem {
            text: "编辑时段策略"

            onTriggered: {
                root.editProvince(
                    provinceMenu.province
                )
            }
        }

        MenuSeparator {}

        MenuItem {
            text: "删除省份"

            onTriggered: {
                root.deleteProvince(
                    provinceMenu.province
                )
            }
        }
    }

    Menu {
        id: groupMenu

        property string province: ""

        MenuItem {
            text: "编辑策略组"

            onTriggered: {
                // Ultra 右键组行仍打开所属省份编辑器。
                root.editProvince(
                    groupMenu.province
                )
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18

        spacing: 10

        Rectangle {
            Layout.fillWidth: true

            Layout.preferredHeight:
                hintLabel.implicitHeight + 18

            color: root.tint(
                root.warningColor,
                0.09
            )

            radius: root.radiusSmall

            border.width: 1

            border.color: root.tint(
                root.warningColor,
                0.25
            )

            Label {
                id: hintLabel

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter

                anchors.leftMargin: 10
                anchors.rightMargin: 10

                text:
                    "💡 默认策略基于浙江2026年政策."
                    + "已取消固定分时电价省份"
                    + "(湖北/陕西/贵州/云南/重庆/辽宁/吉林)"
                    + "结果仅供参考,请根据实际项目配置."

                color: root.warningColor

                font.pixelSize: root.fontSmall

                wrapMode: Text.WordWrap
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
                    Layout.preferredHeight: 37

                    color: root.raisedColor

                    RowLayout {
                        anchors.fill: parent

                        anchors.leftMargin: 12
                        anchors.rightMargin: 16

                        spacing: 12

                        Label {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 240

                            text: "省份/策略组"

                            color: root.textColor

                            font.bold: true
                        }

                        Label {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 220

                            text: "月份/时段数"

                            color: root.textColor

                            font.bold: true
                        }
                    }
                }

                ListView {
                    id: tree

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    model: root.treeRows

                    currentIndex: -1

                    clip: true

                    boundsBehavior:
                        Flickable.StopAtBounds

                    ScrollBar.vertical: ScrollBar {}

                    delegate: Rectangle {
                        id: treeRow

                        required property int index
                        required property var modelData

                        readonly property bool isProvince:
                            modelData.kind === "province"

                        width: tree.width

                        height: isProvince ? 38 : 34

                        color: ListView.isCurrentItem
                               ? root.tint(
                                     root.accentColor,
                                     0.17
                                 )
                               : rowMouse.containsMouse
                                 ? root.tint(
                                       root.accentColor,
                                       0.07
                                   )
                                 : root.panelColor

                        Rectangle {
                            visible: treeRow.isProvince

                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 1
                            color: root.lineColor
                        }

                        MouseArea {
                            id: rowMouse

                            anchors.fill: parent

                            hoverEnabled: true

                            acceptedButtons:
                                Qt.LeftButton
                                | Qt.RightButton

                            onClicked: function(mouse) {
                                tree.currentIndex =
                                    treeRow.index

                                if (
                                    mouse.button
                                    !== Qt.RightButton
                                ) {
                                    return
                                }

                                let row = treeRow.modelData

                                if (treeRow.isProvince) {
                                    provinceMenu.province =
                                        row.province

                                    provinceMenu.popup()
                                } else {
                                    groupMenu.province =
                                        row.province

                                    groupMenu.popup()
                                }
                            }

                            onDoubleClicked: function(mouse) {
                                if (
                                    mouse.button
                                    !== Qt.LeftButton
                                ) {
                                    return
                                }

                                tree.currentIndex =
                                    treeRow.index

                                root.editProvince(
                                    treeRow.modelData.province
                                )
                            }
                        }

                        RowLayout {
                            anchors.fill: parent

                            anchors.leftMargin: 12
                            anchors.rightMargin: 16

                            spacing: 12

                            RowLayout {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 240

                                spacing: 5

                                Item {
                                    Layout.preferredWidth:
                                        treeRow.isProvince
                                        ? 20
                                        : 38

                                    Layout.fillHeight: true

                                    Label {
                                        anchors.centerIn: parent

                                        text: {
                                            if (!treeRow.isProvince) {
                                                return "└"
                                            }

                                            if (
                                                !treeRow.modelData
                                                    .hasChildren
                                            ) {
                                                return ""
                                            }

                                            return treeRow.modelData
                                                .expanded
                                                ? "▾"
                                                : "▸"
                                        }

                                        color: root.mutedColor
                                    }

                                    MouseArea {
                                        anchors.fill: parent

                                        enabled:
                                            treeRow.isProvince
                                            && treeRow.modelData
                                                .hasChildren

                                        cursorShape:
                                            Qt.PointingHandCursor

                                        onClicked: {
                                            root.toggleProvince(
                                                treeRow.modelData
                                                    .province
                                            )
                                        }
                                    }
                                }

                                Label {
                                    Layout.fillWidth: true

                                    text: treeRow.modelData.name

                                    color: root.textColor

                                    font.bold:
                                        treeRow.isProvince

                                    elide: Text.ElideRight
                                }
                            }

                            Label {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 220

                                // 保持 Ultra 树的子行显示月份。
                                text: treeRow.modelData.months

                                color: root.mutedColor

                                font.pixelSize: root.fontSmall

                                elide: Text.ElideRight
                            }
                        }
                    }

                    Label {
                        anchors.centerIn: parent

                        visible: tree.count === 0

                        text: "暂无省份，请新建或导入内置策略"

                        color: root.mutedColor
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 8

            StrategyButton {
                skin: root.skin

                text: "新建省份"
                kind: "primary"

                onClicked: root.newProvince()
            }

            StrategyButton {
                skin: root.skin

                text: "编辑省份"

                enabled: !!root.selectedProvince

                onClicked: root.editProvince(
                    root.selectedProvince
                )
            }

            StrategyButton {
                skin: root.skin

                text: "删除省份"
                kind: "danger"

                enabled: !!root.selectedProvince

                onClicked: root.deleteProvince(
                    root.selectedProvince
                )
            }

            StrategyButton {
                skin: root.skin

                text: "导入内置策略"

                ToolTip.visible: hovered

                ToolTip.text:
                    "从内置数据库导入尚未配置的省份"
                    + "(32省分时电价+充放电策略)"

                onClicked: root.importBuiltin()
            }

            Item {
                Layout.fillWidth: true
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1

            color: root.lineColor
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 9

            StrategyButton {
                skin: root.skin

                text: "导出策略"

                onClicked: root.exportStrategy()
            }

            Label {
                Layout.fillWidth: true

                text: root.selectedProvince
                      ? "当前: " + root.selectedProvince
                      : "未选择省份"

                color: root.mutedColor

                font.pixelSize: root.fontSmall

                elide: Text.ElideRight
            }

            StrategyButton {
                skin: root.skin

                text: "取消"

                onClicked: root.close()
            }

            StrategyButton {
                skin: root.skin

                text: "确定"
                kind: "primary"

                onClicked: root.acceptSelection()
            }
        }
    }

    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom

        anchors.bottomMargin: 72

        visible: root.toastMessage.length > 0

        width: Math.min(
            parent.width - 40,
            toastLabel.implicitWidth + 32
        )

        height: 42

        z: 100

        radius: root.radiusNormal

        color: root.panelColor

        border.width: 1
        border.color: root.successColor

        Label {
            id: toastLabel

            anchors.centerIn: parent

            text: root.toastMessage

            color: root.successColor

            font.bold: true
        }
    }
}
