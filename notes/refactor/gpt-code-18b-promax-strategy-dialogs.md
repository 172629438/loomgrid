### 文件: pro_max/qml/strategy/StrategyButton.qml

```qml
import QtQuick
import QtQuick.Controls.Basic as Basic

Basic.Button {
    id: control

    required property var skin

    // secondary | primary | danger
    property string kind: "secondary"

    readonly property color accentColor:
        skin.accent

    readonly property color dangerColor:
        skin.danger

    readonly property color mainText:
        skin.textPrimary

    readonly property color lineColor:
        skin.border

    readonly property color surfaceColor:
        skin.surfaceRaised

    readonly property color actionColor:
        kind === "danger"
        ? dangerColor
        : accentColor

    readonly property bool primaryButton:
        kind === "primary"

    readonly property bool dangerButton:
        kind === "danger"

    function tint(c, alpha) {
        return Qt.rgba(c.r, c.g, c.b, alpha)
    }

    implicitHeight: primaryButton
                    ? skin.primaryHeight
                    : skin.controlHeight

    implicitWidth: Math.max(
        68,
        label.implicitWidth + leftPadding + rightPadding
    )

    leftPadding: skin.sp3
    rightPadding: skin.sp3
    topPadding: 0
    bottomPadding: 0

    hoverEnabled: true

    focusPolicy: Qt.StrongFocus

    font: {
        let token = control.skin.fControl

        if (typeof token === "number") {
            return Qt.font({
                pixelSize: token,
                weight: control.primaryButton
                        ? Font.DemiBold
                        : Font.Normal
            })
        }

        return token
    }

    contentItem: Text {
        id: label

        text: control.text

        textFormat: Text.PlainText

        font: control.font

        color: {
            if (!control.enabled) {
                return control.skin.textDisabled
            }

            if (control.primaryButton) {
                return control.skin.onAccent
            }

            if (control.dangerButton) {
                return control.down
                        ? control.skin.onDanger
                        : control.dangerColor
            }

            return control.mainText
        }

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        elide: Text.ElideRight
    }

    background: Rectangle {
        radius: control.skin.radiusCtl

        color: {
            if (!control.enabled) {
                return control.skin.disabledBg
            }

            if (control.primaryButton) {
                if (control.down) {
                    return control.skin.accentPressed
                }

                if (control.hovered) {
                    return control.skin.accentHover
                }

                return control.accentColor
            }

            if (control.dangerButton) {
                if (control.down) {
                    return control.skin.dangerFill
                }

                if (control.hovered) {
                    return control.skin.dangerBg
                }

                return control.surfaceColor
            }

            if (control.down) {
                return control.skin.surfacePressed
            }

            if (control.hovered) {
                return control.skin.surfaceHover
            }

            return control.surfaceColor
        }

        border.width: control.enabled && control.visualFocus
                      ? 2
                      : 1

        border.color: {
            if (!control.enabled) {
                return control.skin.borderSubtle
            }

            if (control.visualFocus) {
                return control.skin.focus
            }

            if (control.primaryButton) {
                return color
            }

            if (control.dangerButton) {
                if (control.down) {
                    return control.skin.dangerFill
                }

                if (control.hovered) {
                    return control.dangerColor
                }

                return control.skin.border
            }

            if (control.hovered || control.down) {
                return control.skin.borderStrong
            }

            return control.lineColor
        }

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            anchors.leftMargin: parent.radius
            anchors.rightMargin: parent.radius

            height: 1

            visible: control.enabled
                     && !control.primaryButton
                     && !control.down
                     && !control.visualFocus
                     && !control.hovered

            color: control.skin.borderStrong

            opacity: 0.35
        }
    }
}
```

### 文件: pro_max/qml/strategy/ProvinceStrategyEditDialog.qml

```qml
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

    title: "编辑省份策略 - " + provinceName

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
                  ? "策略组名称"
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
                  ? "适用月份"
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
                  ? "时段数"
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

                    text: "省份: " + root.provinceName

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
                              + " 个策略组"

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
                                      ? "正在拉取…"
                                      : "拉取电价参考"

                                enabled: !root.priceBusy

                                ToolTip.visible: hovered
                                ToolTip.delay: 500
                                ToolTip.text: "联网拉取各省电价参考表（按省名匹配，不区分月份和电压等级）；需手动填写时段配置，不会自动修改当前策略"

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

                            text: "暂未配置策略组"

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
                            text: "月份覆盖:"

                            typeToken: root.skin.fSectionTitle
                            emphasized: true
                        }

                        UiText {
                            text: "已覆盖 "
                                  + root.provinceData.covered.length
                                  + " / 12"

                            typeToken: root.skin.fCaption

                            color: root.skin.textSecondary
                        }

                        Item {
                            Layout.fillWidth: true
                        }

                        UiText {
                            text: "● 已覆盖"

                            typeToken: root.skin.fCaption

                            color: root.skin.ok
                        }

                        UiText {
                            text: "● 未覆盖"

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
                                        text: monthCell.month + "月"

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

                    text: "关闭"

                    onClicked: root.close()
                }
            }
        }
    }
}
```

### 文件: pro_max/qml/strategy/GroupPeriodEditDialog.qml

```qml
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

StrategyWindow {
    id: root

    geometryKey: "GroupPeriodEditDialog"

    minimumWidth: 820
    minimumHeight: 640

    initialWidth: 920
    initialHeight: 700

    title: stateData.editing
           ? "编辑策略组"
           : "新建策略组"

    property var stateData: ({
        province: "",
        name: "",
        editing: false,
        months: [],
        periods: [],
        labels: [],
        conflict: "",
        canUndo: false,
        canRedo: false
    })

    property bool sessionOpen: false

    property var selectedRows: []
    property int selectionAnchor: -1

    property int rowHeight: skin.rowHeight

    property bool dragging: false
    property int dropSlot: -1
    property real dragY: 0

    signal groupSaved(string province, string groupName)

    function openGroup(provinceName, groupName) {
        let result = run(
            "beginGroup",
            {
                province: provinceName,
                group: groupName || ""
            }
        )

        if (!result) {
            return
        }

        stateData = result.data

        nameField.text = stateData.name

        selectedRows = []
        selectionAnchor = -1

        sessionOpen = true

        present()

        nameField.forceActiveFocus()

        if (stateData.editing) {
            nameField.selectAll()
        }
    }

    function applyState(data, keepSelection) {
        stateData = data

        if (!keepSelection) {
            selectedRows = []
            selectionAnchor = -1
        }
    }

    function perform(operation, args, keepSelection) {
        let result = run(operation, args || {})

        if (!result) {
            return false
        }

        applyState(result.data, !!keepSelection)

        return true
    }

    function setMonth(month, checked) {
        perform(
            "setMonth",
            {
                month: month,
                checked: checked
            },
            true
        )
    }

    function selectRow(index, modifiers) {
        if (
            (modifiers & Qt.ShiftModifier)
            && selectionAnchor >= 0
        ) {
            let first = Math.min(selectionAnchor, index)
            let last = Math.max(selectionAnchor, index)

            let rows = []

            for (let i = first; i <= last; ++i) {
                rows.push(i)
            }

            selectedRows = rows
            return
        }

        if (modifiers & Qt.ControlModifier) {
            let rows = selectedRows.slice()
            let pos = rows.indexOf(index)

            if (pos < 0) {
                rows.push(index)
            } else {
                rows.splice(pos, 1)
            }

            rows.sort(function(a, b) {
                return a - b
            })

            selectedRows = rows
            selectionAnchor = index

            return
        }

        selectedRows = [index]
        selectionAnchor = index
    }

    function editSelected() {
        if (!selectedRows.length) {
            return
        }

        periodEditor.openPeriod(selectedRows[0])
    }

    function deleteSelected() {
        if (!selectedRows.length) {
            return
        }

        let rows = selectedRows.slice()

        confirm(
            "确认",
            "删除选中的 " + rows.length + " 个时段?",
            function() {
                root.perform(
                    "deletePeriods",
                    { indices: rows },
                    false
                )
            }
        )
    }

    function clearAll() {
        if (!stateData.periods.length) {
            return
        }

        confirm(
            "确认",
            "清空所有时段?",
            function() {
                root.perform(
                    "clearPeriods",
                    {},
                    false
                )
            }
        )
    }

    function changeSelectedType() {
        if (!selectedRows.length) {
            return
        }

        let rows = selectedRows.slice()

        choose(
            "修改类型",
            "将选中的时段改为:",
            stateData.labels,
            function(typeIndex) {
                root.perform(
                    "changeType",
                    {
                        indices: rows,
                        typeIndex: typeIndex
                    },
                    false
                )
            }
        )
    }

    function undo() {
        if (stateData.canUndo) {
            perform("undo", {}, false)
        }
    }

    function redo() {
        if (stateData.canRedo) {
            perform("redo", {}, false)
        }
    }

    function startDrag(index, pointerY) {
        if (selectedRows.indexOf(index) < 0) {
            selectedRows = [index]
            selectionAnchor = index
        }

        dragging = true
        dragY = pointerY

        updateDropSlot()
    }

    function updateDropSlot() {
        let contentPosition =
            periodsView.contentY
            - periodsView.originY
            + dragY

        dropSlot = Math.max(
            0,
            Math.min(
                stateData.periods.length,
                Math.floor(
                    (contentPosition + rowHeight / 2)
                    / rowHeight
                )
            )
        )
    }

    function finishDrag() {
        if (!dragging) {
            return
        }

        dragging = false

        let destination = dropSlot

        dropSlot = -1

        if (destination < 0 || !selectedRows.length) {
            return
        }

        let result = run(
            "movePeriods",
            {
                indices: selectedRows.slice(),
                destination: destination
            }
        )

        if (!result) {
            return
        }

        stateData = result.data

        selectedRows =
            result.data.selectedIndices || []

        selectionAnchor =
            selectedRows.length > 0
            ? selectedRows[0]
            : -1
    }

    function cancelDrag() {
        dragging = false
        dropSlot = -1
    }

    function saveGroup() {
        let result = run(
            "saveGroup",
            { name: nameField.text }
        )

        if (!result) {
            // 保存前重新读取冲突状态，覆盖外部配置变化。
            let snapshot = api.call("draft", {})

            if (snapshot.ok) {
                applyState(snapshot.data, true)
            }

            return
        }

        sessionOpen = false

        groupSaved(
            result.data.province,
            result.data.name
        )

        close()
    }

    // 仅用于绘制预览，不参与提交、校验及草稿计算。
    // 无法明确识别的显示格式不绘制，避免推断业务含义。
    function previewMinute(value) {
        let text = String(value).trim()

        if (text === "24:00") {
            return 1440
        }

        let parts = /^([01]?\d|2[0-3]):([0-5]\d)$/.exec(text)

        if (!parts) {
            return -1
        }

        return Number(parts[1]) * 60 + Number(parts[2])
    }

    readonly property var previewSegments: {
        let periods = root.stateData.periods
        let segments = []

        for (let i = 0; i < periods.length; ++i) {
            let period = periods[i]

            let start = root.previewMinute(period.start)
            let end = root.previewMinute(period.end)

            if (start < 0 || end < 0 || end <= start) {
                return []
            }

            // 不用显示层的覆盖顺序掩盖重叠区间。
            for (let j = 0; j < segments.length; ++j) {
                if (
                    start < segments[j].end
                    && end > segments[j].start
                ) {
                    return []
                }
            }

            segments.push({
                start: start,
                end: end,
                charge: period.charge,
                rowIndex: i
            })
        }

        return segments
    }

    onClosing: function(closeEvent) {
        cancelDrag()

        if (sessionOpen) {
            api.call("cancelGroup", {})
            sessionOpen = false
        }
    }

    Shortcut {
        sequence: "Ctrl+Z"

        enabled: root.visible
                 && root.active
                 && !root.messageVisible
                 && !periodEditor.visible
                 && root.stateData.canUndo

        onActivated: root.undo()
    }

    Shortcut {
        sequence: "Ctrl+Y"

        enabled: root.visible
                 && root.active
                 && !root.messageVisible
                 && !periodEditor.visible
                 && root.stateData.canRedo

        onActivated: root.redo()
    }

    Timer {
        interval: 32
        repeat: true

        running: root.dragging

        onTriggered: {
            let delta = 0

            if (root.dragY < 28) {
                delta = -12
            } else if (
                root.dragY > periodsView.height - 28
            ) {
                delta = 12
            }

            if (delta === 0) {
                return
            }

            let firstY = periodsView.originY

            let lastY = firstY + Math.max(
                0,
                periodsView.contentHeight
                - periodsView.height
            )

            periodsView.contentY = Math.max(
                firstY,
                Math.min(
                    lastY,
                    periodsView.contentY + delta
                )
            )

            root.updateDropSlot()
        }
    }

    PeriodEditDialog {
        id: periodEditor

        api: root.api
        skin: root.skin

        transientParent: root

        onPeriodSaved: function(data) {
            root.applyState(data, false)
        }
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

    component Divider: Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 1

        color: root.skin.borderSubtle
    }

    component CommandDivider: Rectangle {
        Layout.preferredWidth: 1
        Layout.preferredHeight: 18

        color: root.skin.border
    }

    // Basic CheckBox 保留原生键盘、点击和三态逻辑。
    // 指示器使用几何图形，不依赖特殊字体。
    component MonthCheck: CheckBox {
        id: checkControl

        implicitHeight: root.skin.controlHeight

        padding: 0

        leftPadding: root.skin.sp2
        rightPadding: root.skin.sp2

        spacing: root.skin.sp2

        hoverEnabled: true

        readonly property bool hasMark:
            checkState !== Qt.Unchecked

        indicator: Rectangle {
            id: checkBoxShape

            implicitWidth: 16
            implicitHeight: 16

            x: checkControl.leftPadding

            y: Math.round(
                (checkControl.height - height) / 2
            )

            radius: Math.min(4, root.skin.radiusCtl)

            color: {
                if (!checkControl.enabled) {
                    return root.skin.disabledBg
                }

                if (checkControl.hasMark) {
                    if (checkControl.down) {
                        return root.skin.accentPressed
                    }

                    if (checkControl.hovered) {
                        return root.skin.accentHover
                    }

                    return root.skin.accent
                }

                if (checkControl.down) {
                    return root.skin.surfacePressed
                }

                return root.skin.surfaceInput
            }

            border.width: 1

            border.color: {
                if (!checkControl.enabled) {
                    return root.skin.border
                }

                if (checkControl.hasMark) {
                    return color
                }

                return checkControl.hovered
                        ? root.skin.accent
                        : root.skin.borderStrong
            }

            Item {
                anchors.centerIn: parent

                width: 12
                height: 12

                visible: checkControl.checkState === Qt.Checked

                Rectangle {
                    x: 0.8
                    y: 5.9

                    width: 5.5
                    height: 1.8

                    radius: 0.9

                    rotation: 45

                    color: root.skin.onAccent
                }

                Rectangle {
                    x: 3.4
                    y: 5.0

                    width: 8.5
                    height: 1.8

                    radius: 0.9

                    rotation: -48

                    color: root.skin.onAccent
                }
            }

            Rectangle {
                anchors.centerIn: parent

                width: 9
                height: 2

                radius: 1

                visible: checkControl.checkState
                         === Qt.PartiallyChecked

                color: root.skin.onAccent
            }
        }

        contentItem: UiText {
            leftPadding: checkControl.indicator.width
                         + checkControl.spacing

            text: checkControl.text

            typeToken: root.skin.fControl

            color: checkControl.enabled
                   ? root.skin.textPrimary
                   : root.skin.textDisabled
        }

        background: Rectangle {
            radius: root.skin.radiusCtl

            color: {
                if (!checkControl.enabled) {
                    return root.skin.transparent
                }

                if (checkControl.down) {
                    return root.skin.surfacePressed
                }

                if (checkControl.hovered) {
                    return root.skin.surfaceHover
                }

                return root.skin.transparent
            }

            border.width: checkControl.visualFocus ? 2 : 0
            border.color: root.skin.focus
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

            // 策略组基本信息
            RowLayout {
                Layout.fillWidth: true

                spacing: root.skin.sp3

                UiText {
                    text: "策略组名称:"

                    typeToken: root.skin.fBodyStrong
                    emphasized: true
                }

                TextField {
                    id: nameField

                    Layout.fillWidth: true
                    Layout.minimumWidth: 120
                    Layout.preferredHeight: root.skin.inputHeight

                    placeholderText: "如:夏季高峰"

                    selectByMouse: true
                    hoverEnabled: true

                    leftPadding: root.skin.sp3
                    rightPadding: root.skin.sp3
                    topPadding: 0
                    bottomPadding: 0

                    verticalAlignment: TextInput.AlignVCenter

                    color: root.skin.textPrimary

                    placeholderTextColor:
                        root.skin.textTertiary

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

                        color: nameField.enabled
                               ? root.skin.surfaceInput
                               : root.skin.disabledBg

                        border.width: 1

                        border.color: {
                            if (nameField.activeFocus) {
                                return root.skin.focus
                            }

                            if (nameField.hovered) {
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

                            height: nameField.activeFocus ? 2 : 1

                            radius: 1

                            color: nameField.activeFocus
                                   ? root.skin.accent
                                   : root.skin.borderStrong
                        }
                    }
                }

                Rectangle {
                    implicitWidth: Math.min(
                        180,
                        provinceLabel.implicitWidth
                        + root.skin.sp3 * 2
                    )

                    implicitHeight: 26

                    radius: root.skin.radiusCtl

                    color: root.skin.surfaceSubtle

                    border.width: 1
                    border.color: root.skin.borderSubtle

                    UiText {
                        id: provinceLabel

                        anchors.fill: parent

                        anchors.leftMargin: root.skin.sp3
                        anchors.rightMargin: root.skin.sp3

                        text: root.stateData.province

                        typeToken: root.skin.fCaption

                        color: root.skin.textSecondary

                        horizontalAlignment: Text.AlignHCenter
                    }
                }
            }

            // 月份选择工作面
            Rectangle {
                Layout.fillWidth: true

                implicitHeight: monthLayout.implicitHeight
                                + root.skin.sp2 * 2

                radius: root.skin.radiusPanel

                color: root.skin.surface

                border.width: 1
                border.color: root.skin.border

                ColumnLayout {
                    id: monthLayout

                    anchors.fill: parent

                    anchors.leftMargin: root.skin.sp3
                    anchors.rightMargin: root.skin.sp3
                    anchors.topMargin: root.skin.sp2
                    anchors.bottomMargin: root.skin.sp2

                    spacing: root.skin.sp1

                    RowLayout {
                        Layout.fillWidth: true

                        spacing: root.skin.sp3

                        UiText {
                            Layout.leftMargin: root.skin.sp2

                            text: "适用月份"

                            typeToken: root.skin.fSectionTitle

                            emphasized: true
                        }

                        Rectangle {
                            implicitWidth: monthCount.implicitWidth
                                           + root.skin.sp2 * 2

                            implicitHeight: 22

                            radius: root.skin.radiusCtl

                            color: root.skin.surfaceSubtle

                            UiText {
                                id: monthCount

                                anchors.centerIn: parent

                                text: "已选 "
                                      + root.stateData.months.length
                                      + " / 12"

                                typeToken: root.skin.fCaption

                                color: root.skin.textSecondary
                            }
                        }

                        Item {
                            Layout.fillWidth: true
                        }

                        MonthCheck {
                            id: allMonthsCheck

                            text: "全选所有月份"

                            tristate: true

                            checkState: {
                                let count =
                                    root.stateData.months.length

                                if (count === 12) {
                                    return Qt.Checked
                                }

                                if (count > 0) {
                                    return Qt.PartiallyChecked
                                }

                                return Qt.Unchecked
                            }

                            nextCheckState: function() {
                                return checkState === Qt.Checked
                                        ? Qt.Unchecked
                                        : Qt.Checked
                            }

                            onClicked: {
                                root.perform(
                                    "setAllMonths",
                                    {
                                        checked:
                                            checkState === Qt.Checked
                                    },
                                    true
                                )
                            }
                        }
                    }

                    Divider {}

                    GridLayout {
                        Layout.fillWidth: true

                        columns: 6

                        columnSpacing: root.skin.sp3
                        rowSpacing: 0

                        Repeater {
                            model: 12

                            delegate: MonthCheck {
                                id: monthCheck

                                required property int index

                                readonly property int month:
                                    index + 1

                                Layout.fillWidth: true
                                Layout.preferredWidth: 100

                                Layout.preferredHeight:
                                    root.skin.controlHeight - 2

                                text: month + "月"

                                checked:
                                    root.stateData.months
                                        .indexOf(month) >= 0

                                onClicked: {
                                    root.setMonth(month, checked)
                                }
                            }
                        }
                    }
                }
            }

            // 时段工作面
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

                    // 时段命令栏
                    Item {
                        Layout.fillWidth: true

                        Layout.preferredHeight:
                            root.skin.toolbarHeight

                        RowLayout {
                            anchors.fill: parent

                            anchors.leftMargin: root.skin.sp2
                            anchors.rightMargin: root.skin.sp2

                            spacing: root.skin.sp1

                            StrategyButton {
                                skin: root.skin

                                text: "添加"
                                kind: "primary"

                                onClicked: periodEditor.openPeriod(-1)
                            }

                            StrategyButton {
                                skin: root.skin

                                text: "编辑"

                                enabled: root.selectedRows.length > 0

                                onClicked: root.editSelected()
                            }

                            StrategyButton {
                                skin: root.skin

                                text: "删除"
                                kind: "danger"

                                enabled: root.selectedRows.length > 0

                                onClicked: root.deleteSelected()
                            }

                            StrategyButton {
                                skin: root.skin

                                text: "清空"

                                enabled:
                                    root.stateData.periods.length > 0

                                onClicked: root.clearAll()
                            }

                            StrategyButton {
                                skin: root.skin

                                text: "改类型"

                                enabled: root.selectedRows.length > 0

                                onClicked: root.changeSelectedType()
                            }

                            CommandDivider {
                                Layout.leftMargin: root.skin.sp1
                                Layout.rightMargin: root.skin.sp1
                            }

                            StrategyButton {
                                skin: root.skin

                                text: "经典模板"

                                onClicked: root.perform(
                                    "preset",
                                    { kind: "classic" },
                                    false
                                )
                            }

                            StrategyButton {
                                skin: root.skin

                                text: "夏季模板"

                                onClicked: root.perform(
                                    "preset",
                                    { kind: "summer" },
                                    false
                                )
                            }

                            Item {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                            }

                            CommandDivider {
                                Layout.leftMargin: root.skin.sp1
                                Layout.rightMargin: root.skin.sp1
                            }

                            StrategyButton {
                                skin: root.skin

                                text: "撤销"

                                enabled: root.stateData.canUndo

                                ToolTip.visible: hovered
                                ToolTip.delay: 500
                                ToolTip.text: "撤销 Ctrl+Z"

                                onClicked: root.undo()
                            }

                            StrategyButton {
                                skin: root.skin

                                text: "重做"

                                enabled: root.stateData.canRedo

                                ToolTip.visible: hovered
                                ToolTip.delay: 500
                                ToolTip.text: "重做 Ctrl+Y"

                                onClicked: root.redo()
                            }
                        }
                    }

                    Divider {}

                    // 时段表头
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: root.skin.rowHeight

                        color: root.skin.surfaceSubtle

                        RowLayout {
                            anchors.fill: parent

                            anchors.leftMargin: root.skin.sp3
                            anchors.rightMargin: root.skin.sp5

                            spacing: root.skin.sp3

                            UiText {
                                Layout.minimumWidth: 42
                                Layout.preferredWidth: 42
                                Layout.maximumWidth: 42

                                text: "排序"

                                typeToken: root.skin.fTableHeader
                                emphasized: true

                                color: root.skin.textSecondary

                                horizontalAlignment: Text.AlignHCenter
                            }

                            UiText {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.preferredWidth: 160

                                text: "开始"

                                typeToken: root.skin.fTableHeader
                                emphasized: true

                                color: root.skin.textSecondary
                            }

                            UiText {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.preferredWidth: 160

                                text: "结束"

                                typeToken: root.skin.fTableHeader
                                emphasized: true

                                color: root.skin.textSecondary
                            }

                            UiText {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.preferredWidth: 220

                                text: "类型"

                                typeToken: root.skin.fTableHeader
                                emphasized: true

                                color: root.skin.textSecondary
                            }
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 1

                            color: root.skin.borderSubtle
                        }
                    }

                    // 时段列表和拖放插入线
                    Item {
                        id: periodsViewport

                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: root.rowHeight * 2

                        clip: true

                        ListView {
                            id: periodsView

                            anchors.fill: parent

                            model: root.stateData.periods

                            clip: true

                            interactive: !root.dragging

                            boundsBehavior: Flickable.StopAtBounds

                            // 拖动自动滚动时保持源 delegate 不被回收。
                            cacheBuffer: Math.max(
                                height,
                                count * root.rowHeight
                            )

                            ScrollBar.vertical: ScrollBar {
                                policy: ScrollBar.AsNeeded
                            }

                            delegate: Rectangle {
                                id: periodRow

                                required property int index
                                required property var modelData

                                readonly property bool selected:
                                    root.selectedRows.indexOf(index)
                                    >= 0

                                readonly property bool rowHovered:
                                    rowMouse.containsMouse
                                    || dragHandle.containsMouse

                                width: periodsView.width
                                height: root.rowHeight

                                color: {
                                    if (selected) {
                                        if (!root.active) {
                                            return root.skin.selectionInactive
                                        }

                                        return rowHovered
                                                ? root.skin.selectionHover
                                                : root.skin.selection
                                    }

                                    if (rowMouse.pressed) {
                                        return root.skin.surfacePressed
                                    }

                                    if (rowHovered) {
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
                                    height: Math.min(
                                        18,
                                        parent.height - 8
                                    )

                                    radius: 1.5

                                    visible: periodRow.selected

                                    color: root.skin.accent
                                }

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.bottom: parent.bottom

                                    height: 1

                                    visible: !periodRow.selected

                                    color: root.skin.borderSubtle
                                }

                                MouseArea {
                                    id: rowMouse

                                    anchors.fill: parent

                                    hoverEnabled: true

                                    onClicked: function(mouse) {
                                        root.selectRow(
                                            periodRow.index,
                                            mouse.modifiers
                                        )
                                    }

                                    onDoubleClicked: function(mouse) {
                                        root.selectedRows = [
                                            periodRow.index
                                        ]

                                        root.selectionAnchor =
                                            periodRow.index

                                        root.editSelected()
                                    }
                                }

                                RowLayout {
                                    anchors.fill: parent

                                    anchors.leftMargin: root.skin.sp3
                                    anchors.rightMargin: root.skin.sp5

                                    spacing: root.skin.sp3

                                    // 六点拖动手柄，避免特殊字形依赖。
                                    Item {
                                        Layout.minimumWidth: 42
                                        Layout.preferredWidth: 42
                                        Layout.maximumWidth: 42
                                        Layout.fillHeight: true

                                        Rectangle {
                                            anchors.centerIn: parent

                                            width: 28
                                            height: 24

                                            radius: root.skin.radiusCtl

                                            color: {
                                                if (dragHandle.pressed) {
                                                    return root.skin.surfacePressed
                                                }

                                                if (dragHandle.containsMouse) {
                                                    return root.skin.surfaceRaised
                                                }

                                                return root.skin.transparent
                                            }
                                        }

                                        Grid {
                                            anchors.centerIn: parent

                                            columns: 2

                                            rowSpacing: 3
                                            columnSpacing: 3

                                            Repeater {
                                                model: 6

                                                delegate: Rectangle {
                                                    width: 3
                                                    height: 3

                                                    radius: 1.5

                                                    color: dragHandle.pressed
                                                           || dragHandle.containsMouse
                                                           ? root.skin.accent
                                                           : root.skin.textTertiary
                                                }
                                            }
                                        }

                                        MouseArea {
                                            id: dragHandle

                                            anchors.fill: parent

                                            hoverEnabled: true

                                            preventStealing: true

                                            cursorShape:
                                                pressed
                                                ? Qt.ClosedHandCursor
                                                : Qt.OpenHandCursor

                                            onPressed: function(mouse) {
                                                let point = mapToItem(
                                                    periodsView,
                                                    mouse.x,
                                                    mouse.y
                                                )

                                                root.startDrag(
                                                    periodRow.index,
                                                    point.y
                                                )
                                            }

                                            onPositionChanged:
                                                function(mouse) {
                                                    if (!pressed) {
                                                        return
                                                    }

                                                    let point = mapToItem(
                                                        periodsView,
                                                        mouse.x,
                                                        mouse.y
                                                    )

                                                    root.dragY = point.y

                                                    root.updateDropSlot()
                                                }

                                            onReleased: root.finishDrag()

                                            onCanceled: root.cancelDrag()
                                        }
                                    }

                                    UiText {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        Layout.preferredWidth: 160

                                        text: periodRow.modelData.start

                                        typeToken: root.skin.fTable

                                        color: root.skin.textPrimary
                                    }

                                    UiText {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        Layout.preferredWidth: 160

                                        text: periodRow.modelData.end

                                        typeToken: root.skin.fTable

                                        color: root.skin.textPrimary
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        Layout.preferredWidth: 220
                                        Layout.fillHeight: true

                                        Rectangle {
                                            id: typeBadge

                                            readonly property bool charge:
                                                periodRow.modelData.charge

                                            readonly property color stateColor:
                                                charge
                                                ? root.skin.ok
                                                : root.skin.danger

                                            anchors.verticalCenter:
                                                parent.verticalCenter

                                            width: Math.min(
                                                parent.width,
                                                typeLabel.implicitWidth
                                                + root.skin.sp3 * 2
                                                + 10
                                            )

                                            height: Math.min(
                                                23,
                                                parent.height - 4
                                            )

                                            radius: root.skin.radiusCtl

                                            color: charge
                                                   ? root.skin.okBg
                                                   : root.skin.dangerBg

                                            border.width: 1

                                            border.color: Qt.rgba(
                                                stateColor.r,
                                                stateColor.g,
                                                stateColor.b,
                                                0.18
                                            )

                                            Rectangle {
                                                anchors.left: parent.left

                                                anchors.leftMargin:
                                                    root.skin.sp2

                                                anchors.verticalCenter:
                                                    parent.verticalCenter

                                                width: 6
                                                height: 6

                                                radius: 3

                                                color: typeBadge.stateColor
                                            }

                                            UiText {
                                                id: typeLabel

                                                anchors.fill: parent

                                                anchors.leftMargin:
                                                    root.skin.sp2 + 12

                                                anchors.rightMargin:
                                                    root.skin.sp2

                                                text: periodRow.modelData
                                                      .typeLabel

                                                typeToken: root.skin.fCaption
                                                emphasized: true

                                                color: typeBadge.stateColor

                                                horizontalAlignment:
                                                    Text.AlignHCenter
                                            }
                                        }
                                    }
                                }
                            }

                            UiText {
                                anchors.centerIn: parent

                                width: Math.max(
                                    0,
                                    parent.width - root.skin.sp4 * 2
                                )

                                visible: periodsView.count === 0

                                text: "暂无时段，请添加或应用快速模板"

                                typeToken: root.skin.fBody

                                color: root.skin.textTertiary

                                horizontalAlignment: Text.AlignHCenter
                            }
                        }

                        Rectangle {
                            id: dropIndicator

                            visible: root.dragging
                                     && root.dropSlot >= 0

                            z: 10

                            x: 0

                            width: parent.width
                            height: 2

                            color: root.skin.accent

                            y: Math.max(
                                0,
                                Math.min(
                                    parent.height - height,
                                    root.dropSlot * root.rowHeight
                                    - periodsView.contentY
                                    + periodsView.originY
                                )
                            )

                            Rectangle {
                                anchors.left: parent.left
                                anchors.verticalCenter:
                                    parent.verticalCenter

                                width: 6
                                height: 6

                                radius: 3

                                color: root.skin.accent
                            }
                        }
                    }

                    // 只读 24 小时预览。
                    // 无有效显示数据时不额外占用列表高度。
                    Divider {
                        visible: root.previewSegments.length > 0
                    }

                    Item {
                        id: timeline

                        Layout.fillWidth: true
                        Layout.preferredHeight: 40

                        visible: root.previewSegments.length > 0

                        Item {
                            id: timelineContent

                            anchors.fill: parent

                            anchors.leftMargin: root.skin.sp4
                            anchors.rightMargin: root.skin.sp4

                            Rectangle {
                                id: timelineTrack

                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top

                                anchors.topMargin: 6

                                height: 10

                                radius: 3

                                color: root.skin.surfaceSubtle

                                border.width: 1
                                border.color: root.skin.borderSubtle

                                clip: true

                                Repeater {
                                    model: root.previewSegments

                                    delegate: Rectangle {
                                        id: timelineSegment

                                        required property var modelData

                                        readonly property bool selected:
                                            root.selectedRows.indexOf(
                                                modelData.rowIndex
                                            ) >= 0

                                        x: Math.round(
                                            timelineTrack.width
                                            * modelData.start / 1440
                                        )

                                        width: Math.max(
                                            0,
                                            Math.round(
                                                timelineTrack.width
                                                * modelData.end / 1440
                                            ) - x
                                        )

                                        height: timelineTrack.height

                                        color: modelData.charge
                                               ? root.skin.ok
                                               : root.skin.danger

                                        opacity: selected ? 1.0 : 0.68

                                        border.width: selected ? 1 : 0
                                        border.color: root.skin.focus

                                        Rectangle {
                                            anchors.right: parent.right
                                            anchors.top: parent.top
                                            anchors.bottom: parent.bottom

                                            width: 1

                                            visible: parent.width > 3

                                            color: root.skin.surface
                                        }
                                    }
                                }
                            }

                            Repeater {
                                model: 5

                                delegate: UiText {
                                    required property int index

                                    y: 18

                                    x: Math.max(
                                        0,
                                        Math.min(
                                            timelineContent.width - width,
                                            timelineContent.width
                                            * index / 4 - width / 2
                                        )
                                    )

                                    text: String(index * 6)
                                          .padStart(2, "0")
                                          + ":00"

                                    typeToken: root.skin.fCaption

                                    color: root.skin.textTertiary
                                }
                            }
                        }
                    }
                }
            }

            // 冲突信息保持后端原文；不在 QML 内重新判断保存权限。
            Rectangle {
                id: conflictPanel

                readonly property bool hasConflict:
                    !!root.stateData.conflict

                Layout.fillWidth: true

                implicitHeight: Math.max(
                    26,
                    conflictRow.implicitHeight
                    + (hasConflict ? root.skin.sp2 * 2 : 0)
                )

                radius: root.skin.radiusCtl

                color: hasConflict
                       ? root.skin.dangerBg
                       : root.skin.transparent

                border.width: hasConflict ? 1 : 0

                border.color: Qt.rgba(
                    root.skin.danger.r,
                    root.skin.danger.g,
                    root.skin.danger.b,
                    0.22
                )

                RowLayout {
                    id: conflictRow

                    anchors.fill: parent

                    anchors.leftMargin: conflictPanel.hasConflict
                                        ? root.skin.sp3
                                        : 0

                    anchors.rightMargin: conflictPanel.hasConflict
                                         ? root.skin.sp3
                                         : 0

                    anchors.topMargin: conflictPanel.hasConflict
                                       ? root.skin.sp2
                                       : 0

                    anchors.bottomMargin: conflictPanel.hasConflict
                                          ? root.skin.sp2
                                          : 0

                    spacing: root.skin.sp2

                    Rectangle {
                        Layout.preferredWidth: 3
                        Layout.preferredHeight: 16

                        visible: conflictPanel.hasConflict

                        radius: 1.5

                        color: root.skin.danger
                    }

                    UiText {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: root.stateData.conflict

                        typeToken: root.skin.fCaption

                        color: root.skin.danger

                        emphasized: true

                        wrapMode: Text.Wrap
                        elide: Text.ElideNone
                    }

                    UiText {
                        text: root.selectedRows.length
                              ? "已选 "
                                + root.selectedRows.length
                                + " 项"
                              : "共 "
                                + root.stateData.periods.length
                                + " 个时段"

                        typeToken: root.skin.fCaption

                        color: root.skin.textSecondary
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

                UiText {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: "支持 Ctrl / Shift 多选，拖动左侧手柄调整顺序"

                    typeToken: root.skin.fCaption

                    color: root.skin.textSecondary
                }

                StrategyButton {
                    skin: root.skin

                    Layout.minimumWidth: 88

                    text: "取消"

                    onClicked: root.close()
                }

                StrategyButton {
                    skin: root.skin

                    Layout.minimumWidth: 88

                    text: "保存"
                    kind: "primary"

                    onClicked: root.saveGroup()
                }
            }
        }
    }
}
```

### 文件: pro_max/qml/strategy/PeriodEditDialog.qml

```qml
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

StrategyWindow {
    id: root

    geometryKey: "PeriodEditDialog"

    title: "编辑时段"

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

    component TimeField: TextField {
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
                    text: "开始时间"
                }

                TimeField {
                    id: startField

                    placeholderText: "例: 08:30 / 8.5 / 8 30"

                    Accessible.name: "开始时间"

                    onAccepted: {
                        endField.forceActiveFocus()
                        endField.selectAll()
                    }
                }

                FormLabel {
                    text: "结束时间"
                }

                TimeField {
                    id: endField

                    placeholderText: "例: 11:00 / 11.5"

                    Accessible.name: "结束时间"

                    onAccepted: root.submit()
                }

                FormLabel {
                    text: "类型"
                }

                ComboBox {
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

                    Accessible.name: "类型"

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

                        text: "支持格式: 08:30 / 8.5 / 8 30 / 830"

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

                    text: "取消"

                    onClicked: root.close()
                }

                StrategyButton {
                    skin: root.skin

                    Layout.minimumWidth: 88

                    text: "确定"
                    kind: "primary"

                    onClicked: root.submit()
                }
            }
        }
    }
}
```

### 改了什么 / 接口保持

- **StrategyButton**：统一 Fluent 主按钮、次按钮、危险按钮及悬停、按下、禁用、键盘焦点状态。
- **ProvinceStrategyEditDialog**：44px 命令栏、32px 策略组行、月份覆盖卡片、局部电价加载状态、56px 底栏。
- **GroupPeriodEditDialog**：六列月份选择、三态复选框、分组命令栏、32px 时段行、40px 只读时间轴及局部冲突提示。
- **PeriodEditDialog**：统一输入框、焦点底线、类型下拉菜单和格式提示；保留原输入格式及回车行为。
- **接口保持**：原有属性、函数、信号、`geometryKey`、`api` 操作名及参数全部保留。
- **功能保持**：多选、拖放排序、自动滚动、撤销重做、模板、草稿取消、异步电价及延迟消息机制保留。
- **文案保持**：原按钮及业务文案保留；移除原时间标签的装饰性 emoji，拖动手柄及下拉指示器改用几何绘制。
- 不新增后端接口，不推测策略来源，不合并省份，不新增业务校验或权限限制。
- **验证说明**：以上为完整替换源码，尚未在实际 `StrategyWindow.qml`、主题对象及 PySide6 6.11 环境中运行验证。