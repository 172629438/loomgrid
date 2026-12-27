### 文件: pro/qml/strategy/StrategyManager.qml

```qml
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

StrategyWindow {
    id: mgr

    readonly property var bridge: app.strategy

    property string selectedProvince: ""
    property int selectedGroup: -1

    property var expandedProvinces: []

    property var previewRows: []
    property string previewConflict: ""
    property string previewError: ""
    property bool readingPreview: false

    readonly property var provinceData: findProvince(selectedProvince)

    readonly property var groups:
        provinceData ? (provinceData.groups || []) : []

    readonly property var coveredMonths:
        provinceData ? (provinceData.covered || []) : []

    readonly property int previewGroupIndex: {
        if (!groups.length)
            return -1

        return selectedGroup >= 0 && selectedGroup < groups.length
                ? selectedGroup : 0
    }

    readonly property var previewGroup:
        previewGroupIndex >= 0 ? groups[previewGroupIndex] : null

    readonly property var missingMonths: {
        const result = []

        if (!provinceData)
            return result

        for (let m = 1; m <= 12; ++m) {
            if (coveredMonths.indexOf(m) < 0)
                result.push(m)
        }

        return result
    }

    readonly property int coveredMonthCount:
        provinceData ? 12 - missingMonths.length : 0

    readonly property string searchKeyword:
        provinceSearch.text.trim().toLowerCase()

    readonly property int matchedProvinceCount: {
        const tree = bridge.tree || []
        let count = 0

        for (let i = 0; i < tree.length; ++i) {
            if (matchesProvince(tree[i].name))
                ++count
        }

        return count
    }

    title: "充放时段策略管理"
    geometryKey: "ChargeDischargeManagerDialog"

    width: 920
    height: 600
    minimumWidth: 780
    minimumHeight: 520

    flags: Qt.Dialog
           | Qt.WindowTitleHint
           | Qt.WindowSystemMenuHint
           | Qt.WindowMinMaxButtonsHint
           | Qt.WindowCloseButtonHint

    blockEscape: moreMenu.visible

    // ============================================================
    // 通用视觉组件
    // ============================================================

    component Act: StrategyWindow.ActionButton {
    }

    component Cell: Basic.Label {
        id: cell

        property var textStyle: theme.fTable
        property bool strong: false

        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.preferredWidth: 100

        color: theme.textPrimary

        font: typeof textStyle === "number"
              ? Qt.font({
                  pixelSize: textStyle,
                  weight: strong ? Font.DemiBold : Font.Normal
              })
              : textStyle

        textFormat: Text.PlainText
        elide: Text.ElideRight
        maximumLineCount: 1

        verticalAlignment: Text.AlignVCenter

        ToolTip.visible: cellHover.hovered && cell.truncated
        ToolTip.delay: 450
        ToolTip.text: cell.text

        HoverHandler {
            id: cellHover
        }
    }

    component Head: Cell {
        textStyle: theme.fTableHeader
        strong: true
        color: theme.textSecondary
    }

    component SectionTitle: Cell {
        textStyle: theme.fSectionTitle
        strong: true
        color: theme.textPrimary
    }

    component Hint: Cell {
        textStyle: theme.fCaption
        color: theme.textSecondary
    }

    component Divider: Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 1

        implicitHeight: 1
        color: theme.borderSubtle
    }

    component VDivider: Rectangle {
        Layout.preferredWidth: 1
        Layout.preferredHeight: 20

        implicitWidth: 1
        implicitHeight: 20

        color: theme.border
    }

    component Panel: Rectangle {
        color: theme.surface
        border.width: 1
        border.color: theme.borderSubtle
        radius: theme.radiusPanel
    }

    component EmptyState: Item {
        id: emptyState

        property string message: ""
        property string explanation: ""

        implicitHeight: 76
        implicitWidth: 160

        ColumnLayout {
            anchors.centerIn: parent
            width: Math.max(0, parent.width - 32)
            spacing: 6

            Basic.Label {
                Layout.fillWidth: true

                text: emptyState.message
                textFormat: Text.PlainText

                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap

                color: theme.textSecondary

                font: typeof theme.fBody === "number"
                      ? Qt.font({ pixelSize: theme.fBody })
                      : theme.fBody
            }

            Basic.Label {
                Layout.fillWidth: true

                visible: emptyState.explanation.length > 0

                text: emptyState.explanation
                textFormat: Text.PlainText

                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap

                color: theme.textTertiary

                font: typeof theme.fCaption === "number"
                      ? Qt.font({ pixelSize: theme.fCaption })
                      : theme.fCaption
            }
        }
    }

    // 使用几何线段绘制展开指示器，不依赖字体箭头字形。
    component Chevron: Item {
        id: chevron

        property bool expanded: false
        property color strokeColor: theme.textSecondary

        implicitWidth: 16
        implicitHeight: 16

        rotation: expanded ? 90 : 0

        Rectangle {
            x: Math.round((chevron.width - 6) / 2)
            y: Math.round(chevron.height / 2) - 3

            width: 7
            height: 1.5
            radius: 0.75

            rotation: 45
            color: chevron.strokeColor
            antialiasing: true
        }

        Rectangle {
            x: Math.round((chevron.width - 6) / 2)
            y: Math.round(chevron.height / 2) + 1

            width: 7
            height: 1.5
            radius: 0.75

            rotation: -45
            color: chevron.strokeColor
            antialiasing: true
        }
    }

    component NavRow: Basic.ItemDelegate {
        id: navRow

        property bool chosen: false
        property bool province: false
        property bool expandable: false
        property bool expanded: false

        signal toggleRequested()

        height: theme.rowHeight
        implicitHeight: theme.rowHeight

        leftPadding: province ? 32 : 44
        rightPadding: 10

        hoverEnabled: true
        focusPolicy: Qt.StrongFocus

        background: Rectangle {
            radius: theme.radiusCtl

            color: navRow.chosen
                   ? (navRow.hovered
                      ? theme.selectionHover : theme.selection)
                   : navRow.down
                     ? theme.surfacePressed
                     : navRow.hovered
                       ? theme.surfaceHover : theme.transparent

            border.width: navRow.visualFocus ? 1 : 0
            border.color: theme.focus

            Rectangle {
                visible: navRow.chosen

                width: 3
                height: 16
                radius: 1.5

                anchors.left: parent.left
                anchors.leftMargin: 2
                anchors.verticalCenter: parent.verticalCenter

                color: theme.accent
            }
        }

        contentItem: Cell {
            text: navRow.text

            strong: navRow.province || navRow.chosen
            textStyle: navRow.province
                       ? theme.fBodyStrong : theme.fBody

            color: navRow.chosen || navRow.province
                   ? theme.textPrimary : theme.textSecondary
        }

        Basic.ToolButton {
            id: expander

            visible: navRow.province && navRow.expandable

            width: 26
            height: 26

            anchors.left: parent.left
            anchors.leftMargin: 5
            anchors.verticalCenter: parent.verticalCenter

            hoverEnabled: true
            focusPolicy: Qt.NoFocus

            Accessible.name: navRow.expanded ? "折叠" : "展开"

            background: Rectangle {
                radius: theme.radiusCtl

                color: expander.down
                       ? theme.surfacePressed
                       : expander.hovered
                         ? theme.surfaceHover : theme.transparent
            }

            contentItem: Chevron {
                expanded: navRow.expanded

                strokeColor: expander.hovered
                             ? theme.textPrimary
                             : theme.textSecondary
            }

            onClicked: navRow.toggleRequested()
        }
    }

    // ============================================================
    // 策略组表格：管理器和省份编辑器共用
    // ============================================================

    component GroupColumns: RowLayout {
        id: groupColumns

        property bool header: false
        property bool editor: false
        property var record: null

        spacing: 16

        Cell {
            Layout.preferredWidth: 155

            text: groupColumns.header
                  ? (groupColumns.editor ? "策略组名称" : "策略组")
                  : groupColumns.record
                    ? String(groupColumns.record.name) : ""

            textStyle: groupColumns.header
                       ? theme.fTableHeader : theme.fTable

            strong: groupColumns.header

            color: groupColumns.header
                   ? theme.textSecondary : theme.textPrimary
        }

        Cell {
            Layout.preferredWidth: 270

            text: groupColumns.header
                  ? "适用月份"
                  : groupColumns.record
                    ? String(groupColumns.record.monthText || "") : ""

            textStyle: groupColumns.header
                       ? theme.fTableHeader : theme.fTable

            strong: groupColumns.header
            color: theme.textSecondary
        }

        Cell {
            Layout.fillWidth: false
            Layout.minimumWidth: 64
            Layout.preferredWidth: 76

            horizontalAlignment: Text.AlignHCenter

            text: groupColumns.header
                  ? "时段数"
                  : groupColumns.record
                    ? String(groupColumns.record.count) : ""

            textStyle: groupColumns.header
                       ? theme.fTableHeader : theme.fTable

            strong: groupColumns.header

            color: groupColumns.header
                   ? theme.textSecondary : theme.textPrimary
        }
    }

    component GroupTable: Panel {
        id: groupTable

        property var records: []
        property int currentIndex: -1
        property bool editor: false

        signal picked(int index)
        signal activated(int index)

        implicitHeight: 160

        function revealCurrent() {
            if (currentIndex >= 0 && currentIndex < groupView.count)
                groupView.positionViewAtIndex(
                    currentIndex, ListView.Contain
                )
        }

        onCurrentIndexChanged: Qt.callLater(revealCurrent)

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 1
            spacing: 0

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: theme.rowHeight

                color: theme.surfaceSubtle

                GroupColumns {
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 22

                    header: true
                    editor: groupTable.editor
                }
            }

            Divider {}

            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 0

                ListView {
                    id: groupView

                    anchors.fill: parent

                    clip: true
                    activeFocusOnTab: true
                    keyNavigationEnabled: false

                    boundsBehavior: Flickable.StopAtBounds

                    model: groupTable.records
                    currentIndex: -1

                    onCountChanged: Qt.callLater(groupTable.revealCurrent)

                    ScrollBar.vertical: Basic.ScrollBar {
                        policy: ScrollBar.AsNeeded
                    }

                    Keys.onPressed: function(event) {
                        if (!count)
                            return

                        const current = groupTable.currentIndex

                        if (event.key === Qt.Key_Up
                                || event.key === Qt.Key_Down) {
                            const delta = event.key === Qt.Key_Up ? -1 : 1

                            const next = current < 0
                                         ? 0
                                         : Math.max(
                                               0,
                                               Math.min(
                                                   count - 1,
                                                   current + delta
                                               )
                                           )

                            groupTable.picked(next)
                            positionViewAtIndex(next, ListView.Contain)

                            event.accepted = true

                        } else if ((event.key === Qt.Key_Return
                                    || event.key === Qt.Key_Enter)
                                   && current >= 0) {
                            groupTable.activated(current)
                            event.accepted = true
                        }
                    }

                    delegate: Rectangle {
                        id: groupRow

                        required property int index
                        required property var modelData

                        readonly property bool chosen:
                            groupTable.currentIndex === index

                        width: groupView.width
                        height: theme.rowHeight

                        color: chosen
                               ? (rowMouse.containsMouse
                                  ? theme.selectionHover : theme.selection)
                               : rowMouse.containsMouse
                                 ? theme.surfaceHover : theme.transparent

                        Rectangle {
                            visible: groupRow.chosen

                            width: 3
                            height: 16
                            radius: 1.5

                            anchors.left: parent.left
                            anchors.leftMargin: 2
                            anchors.verticalCenter: parent.verticalCenter

                            color: theme.accent
                        }

                        GroupColumns {
                            anchors.fill: parent
                            anchors.leftMargin: 14
                            anchors.rightMargin: 22

                            record: groupRow.modelData
                        }

                        MouseArea {
                            id: rowMouse

                            anchors.fill: parent
                            anchors.rightMargin: 10

                            hoverEnabled: true

                            onClicked: {
                                groupView.forceActiveFocus()
                                groupTable.picked(groupRow.index)
                            }

                            onDoubleClicked: {
                                groupView.forceActiveFocus()
                                groupTable.activated(groupRow.index)
                            }
                        }
                    }
                }

                EmptyState {
                    anchors.fill: parent
                    visible: groupView.count === 0

                    message: "此省份尚未配置策略组"
                }
            }
        }
    }

    // ============================================================
    // 时段表格：保留原编辑器列顺序，预览使用 C7 列顺序
    // ============================================================

    component TypeCell: Item {
        id: typeCell

        property bool header: false
        property var record: null

        Layout.fillWidth: true
        Layout.preferredWidth: 100
        Layout.minimumWidth: 0
        Layout.fillHeight: true

        Head {
            visible: typeCell.header
            anchors.fill: parent

            text: "类型"
        }

        Rectangle {
            visible: !typeCell.header && typeCell.record !== null

            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter

            width: Math.min(
                parent.width,
                Math.max(52, typeText.implicitWidth + 18)
            )

            height: 22
            radius: theme.radiusCtl

            color: typeCell.record && typeCell.record.charge
                   ? theme.okBg : theme.warnBg

            Cell {
                id: typeText

                anchors.fill: parent
                anchors.leftMargin: 6
                anchors.rightMargin: 6

                horizontalAlignment: Text.AlignHCenter

                text: typeCell.record
                      ? String(typeCell.record.label || "") : ""

                textStyle: theme.fCaption
                strong: true

                color: typeCell.record && typeCell.record.charge
                       ? theme.ok : theme.warn
            }
        }
    }

    component PeriodColumns: RowLayout {
        id: periodColumns

        property bool header: false
        property bool editor: false
        property var record: null

        spacing: 16

        TypeCell {
            visible: !periodColumns.editor
            header: periodColumns.header
            record: periodColumns.record
        }

        Cell {
            text: periodColumns.header
                  ? (periodColumns.editor ? "开始" : "开始时间")
                  : periodColumns.record
                    ? String(periodColumns.record.start) : ""

            textStyle: periodColumns.header
                       ? theme.fTableHeader : theme.fMono

            strong: periodColumns.header

            color: periodColumns.header
                   ? theme.textSecondary : theme.textPrimary
        }

        Cell {
            text: periodColumns.header
                  ? (periodColumns.editor ? "结束" : "结束时间")
                  : periodColumns.record
                    ? String(periodColumns.record.end) : ""

            textStyle: periodColumns.header
                       ? theme.fTableHeader : theme.fMono

            strong: periodColumns.header

            color: periodColumns.header
                   ? theme.textSecondary : theme.textPrimary
        }

        TypeCell {
            visible: periodColumns.editor
            header: periodColumns.header
            record: periodColumns.record
        }
    }

    // ============================================================
    // 只读时间轴
    //
    // 仅对模型已经格式化的时间做位置映射。
    // 不在这里执行时段合法性、重叠或月份冲突校验。
    // ============================================================

    component Timeline: Item {
        id: timeline

        property var rows: []

        readonly property var projection: buildProjection(rows)
        readonly property var segments: projection.segments
        readonly property bool incomplete: projection.incomplete

        implicitHeight: 40

        function minuteOfDay(value) {
            const match = /^(\d{1,2}):([0-5]\d)(?::([0-5]\d))?$/
                          .exec(String(value).trim())

            if (!match)
                return -1

            const hour = Number(match[1])
            const minute = Number(match[2])
            const second = Number(match[3] || 0)

            if (hour > 24 || (hour === 24 && (minute || second)))
                return -1

            return hour * 60 + minute + second / 60
        }

        function buildProjection(source) {
            const result = []
            let incomplete = false

            function addSegment(start, end, row) {
                if (end <= start)
                    return

                result.push({
                    start: start,
                    end: end,
                    charge: row.charge,
                    description: String(row.label)
                                 + "  "
                                 + String(row.start)
                                 + " - "
                                 + String(row.end)
                })
            }

            for (let i = 0; i < source.length; ++i) {
                const row = source[i]

                const start = minuteOfDay(row.start)
                const end = minuteOfDay(row.end)

                if (start < 0 || end < 0 || start === end) {
                    // 相同起止时间的业务含义由后端决定，不自行推断。
                    incomplete = true
                    continue
                }

                if (end > start) {
                    addSegment(start, end, row)
                } else {
                    // 跨日时段拆成两个可视区间，不标记为冲突。
                    addSegment(start, 1440, row)
                    addSegment(0, end, row)
                }
            }

            return {
                segments: result,
                incomplete: incomplete
            }
        }

        Repeater {
            model: 5

            delegate: Basic.Label {
                id: axisLabel

                required property int index

                text: ["00", "06", "12", "18", "24"][index]

                x: index === 0
                   ? 0
                   : index === 4
                     ? timeline.width - width
                     : Math.round(
                           timeline.width * index / 4 - width / 2
                       )

                y: 0
                height: 18

                color: theme.textTertiary

                font: typeof theme.fCaption === "number"
                      ? Qt.font({ pixelSize: theme.fCaption })
                      : theme.fCaption

                verticalAlignment: Text.AlignVCenter
            }
        }

        Rectangle {
            id: track

            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            height: 16

            radius: theme.radiusCtl
            color: theme.surfaceSubtle

            border.width: 1
            border.color: theme.borderSubtle

            clip: true

            Repeater {
                model: timeline.segments

                delegate: Rectangle {
                    id: timeSegment

                    required property var modelData

                    x: track.width * modelData.start / 1440

                    width: Math.max(
                        1,
                        track.width
                        * (modelData.end - modelData.start)
                        / 1440
                    )

                    height: track.height - 2
                    y: 1

                    color: modelData.charge
                           ? theme.ok : theme.warn

                    opacity: segmentHover.hovered ? 1 : 0.82

                    ToolTip.visible: segmentHover.hovered
                    ToolTip.delay: 200
                    ToolTip.text: modelData.description

                    HoverHandler {
                        id: segmentHover
                    }
                }
            }

            Repeater {
                model: 3

                delegate: Rectangle {
                    required property int index

                    x: Math.round(track.width * (index + 1) / 4)

                    width: 1
                    height: track.height

                    color: theme.borderStrong
                    opacity: 0.6
                }
            }
        }
    }

    component PeriodPreviewTable: Panel {
        id: previewTable

        property var rows: []

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 1
            spacing: 0

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: theme.rowHeight

                color: theme.surfaceSubtle

                PeriodColumns {
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 22

                    header: true
                }
            }

            Divider {}

            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 0

                ListView {
                    id: previewList

                    anchors.fill: parent

                    clip: true
                    boundsBehavior: Flickable.StopAtBounds

                    model: previewTable.rows

                    ScrollBar.vertical: Basic.ScrollBar {
                        policy: ScrollBar.AsNeeded
                    }

                    onModelChanged: positionViewAtBeginning()

                    delegate: Rectangle {
                        id: previewRow

                        required property int index
                        required property var modelData

                        width: previewList.width
                        height: theme.rowHeight

                        color: previewHover.hovered
                               ? theme.surfaceHover : theme.transparent

                        PeriodColumns {
                            anchors.fill: parent
                            anchors.leftMargin: 14
                            anchors.rightMargin: 22

                            record: previewRow.modelData
                        }

                        HoverHandler {
                            id: previewHover
                        }
                    }
                }

                EmptyState {
                    anchors.fill: parent
                    visible: previewList.count === 0

                    message: "此策略组尚未配置时段"
                }
            }
        }
    }

    // ============================================================
    // 一级：管理器状态和原有业务入口
    // ============================================================

    function findProvince(name) {
        if (!name)
            return null

        const tree = bridge.tree || []

        for (let i = 0; i < tree.length; ++i) {
            if (tree[i].name === name)
                return tree[i]
        }

        return null
    }

    function matchesProvince(name) {
        return !searchKeyword
                || String(name).toLowerCase().indexOf(searchKeyword) >= 0
    }

    function isExpanded(name) {
        return expandedProvinces.indexOf(name) >= 0
    }

    function setExpanded(name, expanded) {
        const values = expandedProvinces.slice()
        const index = values.indexOf(name)

        if (expanded && index < 0)
            values.push(name)
        else if (!expanded && index >= 0)
            values.splice(index, 1)
        else
            return

        expandedProvinces = values
    }

    function expandAll() {
        const tree = bridge.tree || []
        const names = []

        for (let i = 0; i < tree.length; ++i)
            names.push(tree[i].name)

        expandedProvinces = names
    }

    function collapseAll() {
        expandedProvinces = []
    }

    function clearPreview() {
        previewRows = []
        previewConflict = ""
        previewError = ""
    }

    function openManager() {
        resetSelection()

        expandedProvinces = []
        provinceSearch.clear()

        const result = bridge.reload()

        present()

        if (!result.ok)
            report(result)
    }

    function resetSelection() {
        selectedProvince = ""
        selectedGroup = -1

        clearPreview()
    }

    function selectNode(province, groupIndex) {
        const data = findProvince(province)

        if (!data) {
            resetSelection()
            return
        }

        const index = groupIndex >= 0
                      && groupIndex < data.groups.length
                      ? groupIndex : -1

        const unchanged = selectedProvince === province
                          && selectedGroup === index

        selectedProvince = province
        selectedGroup = index

        setExpanded(province, true)

        if (!unchanged || previewError.length > 0)
            refreshPreview()
    }

    // tree 的已知组字段只有 name / monthText / count。
    // 使用既有 beginGroup -> draft -> discardGroup 读取独立快照。
    // 不调用 edit、saveGroup，也不让临时草稿覆盖真实编辑会话。
    function refreshPreview() {
        if (readingPreview)
            return

        clearPreview()

        if (!selectedProvince || !previewGroup)
            return

        if (provWin.visible || grpWin.visible || timeWin.visible) {
            previewError = "请关闭编辑窗口后查看时段"
            return
        }

        const existing = bridge.draft

        if (existing && existing.pending) {
            previewError = "当前有未完成的时段编辑"
            return
        }

        const province = selectedProvince
        const groupName = previewGroup.name

        let opened = false
        let snapshot = []
        let conflict = ""
        let failure = ""

        readingPreview = true

        try {
            const result = bridge.beginGroup(province, groupName)

            if (!result.ok) {
                failure = result.error || "无法读取策略组时段"
            } else {
                opened = true

                const draft = bridge.draft
                const rows = draft.rows || []

                conflict = draft.conflict
                           ? String(draft.conflict) : ""

                // 逐字段复制，避免 discardGroup 后继续引用后端草稿。
                for (let i = 0; i < rows.length; ++i) {
                    const row = rows[i]

                    snapshot.push({
                        start: String(row.start),
                        end: String(row.end),
                        label: String(row.label),
                        charge: Boolean(row.charge)
                    })
                }
            }
        } catch (error) {
            failure = "无法读取策略组时段：" + String(error)
        } finally {
            try {
                if (opened)
                    bridge.discardGroup()
            } finally {
                readingPreview = false
            }
        }

        if (selectedProvince !== province
                || !previewGroup
                || previewGroup.name !== groupName) {
            return
        }

        previewError = failure
        previewConflict = conflict
        previewRows = failure ? [] : snapshot
    }

    function mutateProvince(op, oldName, value) {
        const result = bridge.province(op, oldName, value)

        if (report(result)) {
            if (op === "delete" || op === "rename")
                setExpanded(oldName, false)

            resetSelection()
        }
    }

    function newProvince() {
        prompt("新建省份", "输入省份名称:", "", function(value) {
            if (value.trim())
                mgr.mutateProvince("add", "", value)
        })
    }

    function renameProvince() {
        if (!selectedProvince) {
            alert("提示", "请先在左侧树中选中要重命名的省份")
            return
        }

        if (selectedGroup >= 0) {
            alert("提示", "请选中省份节点（而非策略组）进行重命名")
            return
        }

        const oldName = selectedProvince

        prompt("重命名省份", "输入新名称:", oldName, function(value) {
            if (value.trim() && value.trim() !== oldName)
                mgr.mutateProvince("rename", oldName, value)
        })
    }

    function editProvince() {
        if (selectedProvince && !readingPreview)
            provWin.openProvince(selectedProvince)
    }

    function deleteProvince() {
        if (!selectedProvince)
            return

        const name = selectedProvince
        const count = groups.length

        ask(
            "删除「" + name + "」及其 " + count + " 个策略组？"
            + "\n\n"
            + "删除后，引用这些策略的项目可能需要重新配置。",
            function() {
                mgr.mutateProvince("delete", name, "")
            },
            null,
            true
        )
    }

    function acceptManager() {
        if (!selectedProvince || report(bridge.choose(selectedProvince)))
            close()
    }

    // ============================================================
    // 一级：C7 管理器布局
    // ============================================================

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // --------------------------------------------------------
        // 顶部工具条
        // --------------------------------------------------------

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: theme.toolbarHeight
            Layout.minimumHeight: theme.toolbarHeight

            color: theme.surface

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 12
                anchors.rightMargin: 16

                spacing: 6

                Act {
                    text: "新建省份"
                    variant: "quiet"
                    leadingPlus: true

                    onClicked: mgr.newProvince()
                }

                Act {
                    text: "重命名"
                    variant: "quiet"

                    onClicked: mgr.renameProvince()
                }

                Act {
                    text: "编辑省份"
                    variant: "quiet"

                    enabled: !!mgr.provinceData && !mgr.readingPreview

                    onClicked: mgr.editProvince()
                }

                VDivider {
                    Layout.leftMargin: 4
                    Layout.rightMargin: 4
                }

                Act {
                    id: moreButton

                    text: "更多"
                    variant: "quiet"

                    rightPadding: 32

                    enabled: (mgr.bridge.tree || []).length > 0

                    onClicked: moreMenu.open()

                    Chevron {
                        anchors.right: parent.right
                        anchors.rightMargin: 9
                        anchors.verticalCenter: parent.verticalCenter

                        width: 14
                        height: 14

                        expanded: true

                        strokeColor: moreButton.enabled
                                     ? theme.textSecondary
                                     : theme.textDisabled
                    }

                    Basic.Menu {
                        id: moreMenu

                        x: 0
                        y: moreButton.height + 4

                        implicitWidth: 148
                        padding: 4

                        background: Rectangle {
                            color: theme.surfaceRaised
                            radius: theme.radiusMenu
                            border.color: theme.border
                        }

                        Basic.MenuItem {
                            text: "全部展开"
                            implicitHeight: theme.rowHeight

                            onTriggered: mgr.expandAll()
                        }

                        Basic.MenuItem {
                            text: "全部折叠"
                            implicitHeight: theme.rowHeight

                            onTriggered: mgr.collapseAll()
                        }
                    }
                }

                Item {
                    Layout.fillWidth: true
                }
            }
        }

        Divider {}

        // --------------------------------------------------------
        // 主工作区：左侧导航 / 右侧只读详情
        // --------------------------------------------------------

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            spacing: 0

            Rectangle {
                id: navigationPane

                Layout.fillHeight: true
                Layout.minimumWidth: 216
                Layout.maximumWidth: 248

                Layout.preferredWidth: Math.max(
                    216,
                    Math.min(248, Math.round(mgr.width * 0.25))
                )

                color: theme.surfaceSubtle

                ColumnLayout {
                    anchors.fill: parent
                    anchors.topMargin: 12
                    anchors.bottomMargin: 8

                    spacing: 8

                    StrategyWindow.Field {
                        id: provinceSearch

                        Layout.fillWidth: true
                        Layout.leftMargin: 12
                        Layout.rightMargin: 12
                        Layout.preferredHeight: 32

                        placeholderText: "搜索省份..."
                        Accessible.name: "搜索省份"

                        rightPadding: clearSearch.visible ? 34 : 10

                        onTextEdited: {
                            if (mgr.selectedProvince
                                    && !mgr.matchesProvince(
                                        mgr.selectedProvince
                                    )) {
                                mgr.resetSelection()
                            }
                        }

                        Basic.ToolButton {
                            id: clearSearch

                            visible: provinceSearch.text.length > 0

                            anchors.right: parent.right
                            anchors.rightMargin: 3
                            anchors.verticalCenter: parent.verticalCenter

                            width: 26
                            height: 26

                            focusPolicy: Qt.NoFocus
                            hoverEnabled: true

                            Accessible.name: "清除搜索"

                            background: Rectangle {
                                radius: theme.radiusCtl

                                color: clearSearch.hovered
                                       ? theme.surfaceHover
                                       : theme.transparent
                            }

                            contentItem: Item {
                                Rectangle {
                                    width: 11
                                    height: 1.5
                                    radius: 0.75

                                    anchors.centerIn: parent
                                    rotation: 45

                                    color: theme.textSecondary
                                    antialiasing: true
                                }

                                Rectangle {
                                    width: 11
                                    height: 1.5
                                    radius: 0.75

                                    anchors.centerIn: parent
                                    rotation: -45

                                    color: theme.textSecondary
                                    antialiasing: true
                                }
                            }

                            onClicked: {
                                provinceSearch.clear()
                                provinceSearch.forceActiveFocus()
                            }
                        }
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: 0

                        Basic.ScrollView {
                            id: provinceScroll

                            anchors.fill: parent
                            anchors.leftMargin: 6
                            anchors.rightMargin: 3

                            clip: true

                            contentWidth: availableWidth
                            contentHeight: treeColumn.implicitHeight

                            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                            ScrollBar.vertical.policy: ScrollBar.AsNeeded

                            Column {
                                id: treeColumn

                                width: Math.max(
                                    0,
                                    provinceScroll.availableWidth - 8
                                )

                                spacing: 2

                                Repeater {
                                    model: mgr.bridge.tree || []

                                    delegate: Column {
                                        id: provinceNode

                                        required property var modelData

                                        readonly property string name:
                                            String(modelData.name)

                                        readonly property bool expanded:
                                            mgr.isExpanded(name)

                                        readonly property bool selected:
                                            mgr.selectedProvince === name

                                        readonly property var nodeGroups:
                                            modelData.groups || []

                                        width: treeColumn.width
                                        spacing: 0

                                        visible: mgr.matchesProvince(name)

                                        NavRow {
                                            width: provinceNode.width

                                            text: provinceNode.name

                                            province: true

                                            expandable:
                                                provinceNode.nodeGroups.length > 0

                                            expanded: provinceNode.expanded

                                            chosen: provinceNode.selected
                                                    && (mgr.selectedGroup < 0
                                                        || !expanded)

                                            onToggleRequested: {
                                                mgr.setExpanded(
                                                    provinceNode.name,
                                                    !provinceNode.expanded
                                                )
                                            }

                                            onClicked: {
                                                mgr.selectNode(
                                                    provinceNode.name, -1
                                                )
                                            }

                                            onDoubleClicked: {
                                                mgr.selectNode(
                                                    provinceNode.name, -1
                                                )

                                                mgr.editProvince()
                                            }
                                        }

                                        Repeater {
                                            model: provinceNode.expanded
                                                   ? provinceNode.nodeGroups
                                                   : []

                                            delegate: NavRow {
                                                id: groupNode

                                                required property int index
                                                required property var modelData

                                                width: provinceNode.width

                                                text: String(modelData.name)

                                                chosen:
                                                    provinceNode.selected
                                                    && mgr.selectedGroup === index

                                                onClicked: {
                                                    mgr.selectNode(
                                                        provinceNode.name,
                                                        groupNode.index
                                                    )
                                                }

                                                onDoubleClicked: {
                                                    mgr.selectNode(
                                                        provinceNode.name,
                                                        groupNode.index
                                                    )

                                                    mgr.editProvince()
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        EmptyState {
                            anchors.fill: parent

                            visible: mgr.matchedProvinceCount === 0

                            message: mgr.searchKeyword
                                     ? "未找到匹配的省份"
                                     : "尚未配置省份"

                            explanation: mgr.searchKeyword
                                         ? ""
                                         : "点击「新建省份」开始配置"
                        }
                    }
                }
            }

            Rectangle {
                Layout.fillHeight: true
                Layout.preferredWidth: 1

                color: theme.border
            }

            Rectangle {
                id: detailPane

                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0

                color: theme.surface

                EmptyState {
                    anchors.fill: parent

                    visible: !mgr.provinceData

                    message: "选择左侧省份，查看充放时段"
                }

                ColumnLayout {
                    id: detailLayout

                    anchors.fill: parent
                    spacing: 0

                    visible: !!mgr.provinceData

                    // ------------------------------------------------
                    // 上半区：省份概览、月份覆盖、策略组列表
                    // ------------------------------------------------

                    Item {
                        Layout.fillWidth: true

                        Layout.minimumHeight: 160

                        Layout.preferredHeight: Math.max(
                            160,
                            Math.round(detailPane.height * 0.46)
                        )

                        ColumnLayout {
                            anchors.fill: parent

                            anchors.leftMargin: 20
                            anchors.rightMargin: 20
                            anchors.topMargin: 12
                            anchors.bottomMargin: 12

                            spacing: 5

                            Cell {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 25

                                text: mgr.selectedProvince

                                textStyle: theme.fDialogTitle
                                strong: true
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 20

                                spacing: 12

                                Cell {
                                    Layout.fillWidth: false
                                    Layout.preferredWidth: implicitWidth

                                    text: mgr.groups.length
                                          + " 个策略组 · 覆盖 "
                                          + mgr.coveredMonthCount
                                          + " 个月"

                                    textStyle: theme.fBody
                                    color: theme.textSecondary
                                }

                                Hint {
                                    visible: mgr.groups.length > 0
                                             && mgr.missingMonths.length > 0

                                    text: "未覆盖："
                                          + mgr.missingMonths.join("、")
                                          + " 月"

                                    color: theme.warn
                                }

                                Item {
                                    Layout.fillWidth: true
                                    visible: mgr.groups.length === 0
                                             || !mgr.missingMonths.length
                                }
                            }

                            GroupTable {
                                id: managerGroupTable

                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumHeight: 0
                                Layout.topMargin: 3

                                records: mgr.groups
                                currentIndex: mgr.previewGroupIndex

                                onPicked: function(index) {
                                    mgr.selectNode(
                                        mgr.selectedProvince, index
                                    )
                                }

                                onActivated: function(index) {
                                    mgr.selectNode(
                                        mgr.selectedProvince, index
                                    )

                                    mgr.editProvince()
                                }
                            }
                        }
                    }

                    Divider {}

                    // ------------------------------------------------
                    // 下半区：时段时间轴和只读明细
                    // ------------------------------------------------

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: 180

                        EmptyState {
                            anchors.fill: parent

                            visible: !mgr.previewGroup

                            message: "此省份尚未配置策略组"
                            explanation: "点击「编辑省份」添加策略组"
                        }

                        ColumnLayout {
                            anchors.fill: parent

                            anchors.leftMargin: 20
                            anchors.rightMargin: 20
                            anchors.topMargin: 12
                            anchors.bottomMargin: 12

                            spacing: 7

                            visible: !!mgr.previewGroup

                            RowLayout {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 24

                                spacing: 12

                                SectionTitle {
                                    text: mgr.previewGroup
                                          ? mgr.previewGroup.name
                                            + " · 充放时段"
                                          : ""
                                }

                                Hint {
                                    Layout.fillWidth: false
                                    Layout.preferredWidth: implicitWidth

                                    visible: mgr.previewRows.length > 0

                                    text: mgr.previewRows.length + " 个时段"
                                }
                            }

                            Cell {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 20

                                visible: mgr.previewConflict.length > 0

                                text: mgr.previewConflict
                                textStyle: theme.fBodyStrong

                                color: theme.danger
                                strong: true
                            }

                            EmptyState {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumHeight: 0

                                visible: mgr.previewError.length > 0

                                message: "暂时无法显示时段"
                                explanation: mgr.previewError
                            }

                            Timeline {
                                id: managerTimeline

                                Layout.fillWidth: true
                                Layout.preferredHeight: 40
                                Layout.minimumHeight: 32

                                visible: !mgr.previewError
                                         && mgr.previewRows.length > 0

                                rows: mgr.previewRows
                            }

                            Hint {
                                Layout.preferredHeight: 18

                                visible: !mgr.previewError
                                         && managerTimeline.incomplete

                                text: "部分时段请以明细中的起止时间为准"
                            }

                            PeriodPreviewTable {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumHeight: 0

                                visible: !mgr.previewError

                                rows: mgr.previewRows
                            }
                        }
                    }
                }
            }
        }

        Divider {}

        // --------------------------------------------------------
        // 底部操作栏
        // --------------------------------------------------------

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 56
            Layout.minimumHeight: 56

            color: theme.surfaceSubtle

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 16
                anchors.rightMargin: 20

                spacing: 8

                Act {
                    text: "删除省份"
                    variant: "quiet"

                    enabled: !!mgr.provinceData && !mgr.readingPreview

                    onClicked: mgr.deleteProvince()
                }

                Item {
                    Layout.fillWidth: true
                }

                Act {
                    Layout.preferredWidth: 88
                    Layout.preferredHeight: theme.primaryHeight

                    text: "取消"
                    onClicked: mgr.close()
                }

                Act {
                    Layout.preferredWidth: 88
                    Layout.preferredHeight: theme.primaryHeight

                    text: "确定"
                    variant: "primary"

                    enabled: !mgr.readingPreview

                    onClicked: mgr.acceptManager()
                }
            }
        }
    }

    // ============================================================
    // 二级：省份策略编辑
    // ============================================================

    StrategyWindow {
        id: provWin

        transientParent: mgr

        property string provinceName: ""

        readonly property var provinceData: {
            const data = mgr.findProvince(provinceName)

            return data || {
                groups: [],
                covered: []
            }
        }

        readonly property bool groupSelected:
            groupList.currentIndex >= 0
            && groupList.currentIndex < provinceData.groups.length

        title: "编辑省份策略 — " + provinceName
        geometryKey: "ProvinceStrategyEditDialog"

        width: 800
        height: 550
        minimumWidth: 750
        minimumHeight: 500

        function openProvince(name) {
            provinceName = name
            groupList.currentIndex = -1

            present()
        }

        function openGroup(name) {
            const result = mgr.bridge.beginGroup(provinceName, name)

            if (report(result))
                grpWin.openEditor(name !== "")
        }

        function editGroup() {
            const index = groupList.currentIndex

            if (index < 0 || index >= provinceData.groups.length)
                return

            openGroup(provinceData.groups[index].name)
        }

        function deleteGroup() {
            const index = groupList.currentIndex

            if (index < 0 || index >= provinceData.groups.length)
                return

            const name = provinceData.groups[index].name

            ask("删除策略组“" + name + "”？", function() {
                const result = mgr.bridge.deleteGroup(
                    provWin.provinceName, name
                )

                if (provWin.report(result))
                    groupList.currentIndex = -1
            })
        }

        onClosing: {
            mgr.resetSelection()

            const result = mgr.bridge.reload()

            if (!result.ok) {
                Qt.callLater(function() {
                    mgr.report(result)
                })
            }
        }

        Connections {
            target: mgr.bridge

            function onStrategySaved(province) {
                if (province === provWin.provinceName) {
                    groupList.currentIndex = -1
                    mgr.resetSelection()
                }
            }
        }

        ColumnLayout {
            anchors.fill: parent
            spacing: 0

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 0

                Layout.leftMargin: 20
                Layout.rightMargin: 20
                Layout.topMargin: 16
                Layout.bottomMargin: 16

                spacing: 12

                SectionTitle {
                    Layout.preferredHeight: 26

                    text: "省份: " + provWin.provinceName
                    textStyle: theme.fDialogTitle
                }

                GroupTable {
                    id: groupList

                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 120

                    records: provWin.provinceData.groups

                    editor: true

                    onPicked: function(index) {
                        currentIndex = index
                    }

                    onActivated: function(index) {
                        currentIndex = index
                        provWin.editGroup()
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Act {
                        text: "添加策略组"
                        leadingPlus: true

                        onClicked: provWin.openGroup("")
                    }

                    Act {
                        text: "编辑选中组"
                        enabled: provWin.groupSelected

                        onClicked: provWin.editGroup()
                    }

                    Act {
                        text: "删除选中组"
                        variant: "quiet"
                        enabled: provWin.groupSelected

                        onClicked: provWin.deleteGroup()
                    }

                    Item {
                        Layout.fillWidth: true
                    }
                }

                Divider {}

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Cell {
                        text: "月份覆盖:"
                        textStyle: theme.fBodyStrong
                        strong: true
                    }

                    RowLayout {
                        spacing: 5

                        Rectangle {
                            width: 9
                            height: 9
                            radius: 2
                            color: theme.ok
                        }

                        Hint {
                            Layout.fillWidth: false
                            Layout.preferredWidth: implicitWidth

                            text: "已覆盖"
                        }
                    }

                    RowLayout {
                        spacing: 5

                        Rectangle {
                            width: 9
                            height: 9
                            radius: 2
                            color: theme.warn
                        }

                        Hint {
                            Layout.fillWidth: false
                            Layout.preferredWidth: implicitWidth

                            text: "未覆盖"
                        }
                    }
                }

                GridLayout {
                    Layout.fillWidth: true

                    columns: 6
                    rowSpacing: 6
                    columnSpacing: 8

                    Repeater {
                        model: 12

                        delegate: Rectangle {
                            id: coverage

                            required property int index

                            readonly property int month: index + 1

                            readonly property bool covered:
                                (provWin.provinceData.covered || [])
                                .indexOf(month) >= 0

                            Layout.fillWidth: true
                            Layout.preferredWidth: 100
                            Layout.preferredHeight: 30

                            radius: theme.radiusCtl

                            color: covered ? theme.okBg : theme.warnBg

                            Basic.Label {
                                anchors.centerIn: parent

                                text: coverage.month + "月"

                                color: coverage.covered
                                       ? theme.ok : theme.warn

                                font: provWin.face(
                                    theme.fBodyStrong, Font.DemiBold
                                )
                            }

                            ToolTip.visible: coverageHover.hovered
                            ToolTip.delay: 350

                            ToolTip.text: month + "月 · "
                                          + (covered ? "已覆盖" : "未覆盖")

                            HoverHandler {
                                id: coverageHover
                            }
                        }
                    }
                }
            }

            Divider {}

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 56

                color: theme.surfaceSubtle

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 20
                    anchors.rightMargin: 20

                    Item {
                        Layout.fillWidth: true
                    }

                    Act {
                        Layout.preferredWidth: 88
                        Layout.preferredHeight: theme.primaryHeight

                        text: "关闭"
                        variant: "primary"

                        onClicked: provWin.close()
                    }
                }
            }
        }
    }

    // ============================================================
    // 三级：策略组编辑
    // ============================================================

    StrategyWindow {
        id: grpWin

        transientParent: provWin

        geometryKey: "GroupPeriodEditDialog"

        width: 850
        height: 620
        minimumWidth: 820
        minimumHeight: 620

        property bool editing: false

        property var pickedMonths: []
        property var selection: []

        property int selectionAnchor: -1
        property int cursorRow: -1

        readonly property var draft: mgr.bridge.draft || ({})
        readonly property var rows: draft.rows || []

        readonly property bool hasSelection: selection.length > 0

        readonly property bool allowHistory:
            visible && active
            && !messageVisible
            && !batchDialog.visible
            && !draft.pending

        title: editing ? "编辑策略组" : "新建策略组"

        blockEscape: batchDialog.visible

        function openEditor(isEditing) {
            editing = isEditing

            groupName.text = draft.name
            pickedMonths = Array.from(draft.months)

            clearSelection()

            present()
            groupName.forceActiveFocus()
        }

        function clearSelection() {
            selection = []
            selectionAnchor = -1
            cursorRow = -1
        }

        function setMonths(mode) {
            const result = []

            for (let m = 1; m <= 12; ++m) {
                if (mode === 1
                        || (mode === -1 && pickedMonths.indexOf(m) < 0)) {
                    result.push(m)
                }
            }

            pickedMonths = result
        }

        function quarter(q) {
            const start = (q - 1) * 3 + 1

            pickedMonths = [start, start + 1, start + 2]
        }

        function setMonth(month, checked) {
            let values = pickedMonths.slice()

            values = values.filter(function(m) {
                return m !== month
            })

            if (checked)
                values.push(month)

            values.sort(function(a, b) {
                return a - b
            })

            pickedMonths = values
        }

        function selectRow(index, modifiers) {
            if (index < 0 || index >= rows.length)
                return

            const ctrl = (modifiers & Qt.ControlModifier) !== 0
            const shift = (modifiers & Qt.ShiftModifier) !== 0

            let values = selection.slice()

            if (shift && selectionAnchor >= 0) {
                if (!ctrl)
                    values = []

                const first = Math.min(selectionAnchor, index)
                const last = Math.max(selectionAnchor, index)

                for (let i = first; i <= last; ++i) {
                    if (values.indexOf(i) < 0)
                        values.push(i)
                }

            } else if (ctrl) {
                const current = values.indexOf(index)

                if (current >= 0)
                    values.splice(current, 1)
                else
                    values.push(index)

                selectionAnchor = index

            } else {
                values = [index]
                selectionAnchor = index
            }

            values.sort(function(a, b) {
                return a - b
            })

            selection = values
            cursorRow = index
        }

        function step(op, args, clearAfter) {
            const result = mgr.bridge.edit(op, args || {})

            if (!report(result))
                return false

            if (clearAfter)
                clearSelection()

            return true
        }

        function beginStep() {
            return step("begin", {}, false)
        }

        function cancelStep() {
            step("cancel", {}, false)
        }

        function openPeriod(index) {
            if (!beginStep())
                return

            timeWin.openPeriod(index)
        }

        function editSelected() {
            if (selection.length)
                openPeriod(selection[0])
        }

        function deleteSelected() {
            if (!selection.length)
                return

            const values = selection.slice()

            if (!beginStep())
                return

            ask(
                "删除选中的 " + values.length + " 个时段？",
                function() {
                    grpWin.step("remove", { indices: values }, true)
                },
                function() {
                    grpWin.cancelStep()
                }
            )
        }

        function clearPeriods() {
            if (!rows.length || !beginStep())
                return

            ask(
                "清空所有时段？",
                function() {
                    grpWin.step("clear", {}, true)
                },
                function() {
                    grpWin.cancelStep()
                }
            )
        }

        function changeType() {
            if (!selection.length || !beginStep())
                return

            batchType.currentIndex = 0
            batchDialog.indices = selection.slice()

            batchDialog.open()
        }

        function saveEditor() {
            const result = mgr.bridge.saveGroup(
                groupName.text,
                pickedMonths
            )

            if (result.ok) {
                close()
                return
            }

            if (result.close) {
                close()

                Qt.callLater(function() {
                    provWin.report(result)
                })

            } else {
                report(result)
            }
        }

        onClosing: {
            mgr.bridge.discardGroup()
        }

        Shortcut {
            sequence: "Ctrl+Z"
            context: Qt.WindowShortcut

            enabled: grpWin.allowHistory && !!grpWin.draft.canUndo

            onActivated: grpWin.step("undo", {}, true)
        }

        Shortcut {
            sequence: "Ctrl+Y"
            context: Qt.WindowShortcut

            enabled: grpWin.allowHistory && !!grpWin.draft.canRedo

            onActivated: grpWin.step("redo", {}, true)
        }

        ColumnLayout {
            anchors.fill: parent
            spacing: 0

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 0

                Layout.leftMargin: 16
                Layout.rightMargin: 16
                Layout.topMargin: 16
                Layout.bottomMargin: 12

                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    Cell {
                        Layout.fillWidth: false
                        Layout.preferredWidth: implicitWidth

                        text: "策略组名称:"
                        textStyle: theme.fBodyStrong
                        strong: true
                    }

                    StrategyWindow.Field {
                        id: groupName

                        Layout.fillWidth: true
                        Layout.preferredHeight: theme.inputHeight

                        Accessible.name: "策略组名称"
                    }
                }

                // ------------------------------------------------
                // 月份选择
                // ------------------------------------------------

                Panel {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 156

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 14
                        anchors.rightMargin: 14
                        anchors.topMargin: 10
                        anchors.bottomMargin: 10

                        spacing: 6

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            Cell {
                                Layout.fillWidth: false
                                Layout.preferredWidth: implicitWidth

                                text: "适用月份"
                                textStyle: theme.fBodyStrong
                                strong: true
                            }

                            Item {
                                Layout.preferredWidth: 8
                            }

                            Act {
                                text: "全选"
                                compact: true

                                onClicked: grpWin.setMonths(1)
                            }

                            Act {
                                text: "全不选"
                                compact: true

                                onClicked: grpWin.setMonths(0)
                            }

                            Act {
                                text: "反选"
                                compact: true

                                onClicked: grpWin.setMonths(-1)
                            }

                            VDivider {
                                Layout.leftMargin: 6
                                Layout.rightMargin: 6
                            }

                            Repeater {
                                model: 4

                                delegate: Act {
                                    required property int index

                                    readonly property int q: index + 1

                                    text: "Q" + q
                                    compact: true

                                    ToolTip.visible: hovered
                                    ToolTip.delay: 400

                                    ToolTip.text: "只选第 " + q
                                                  + " 季度："
                                                  + ((q - 1) * 3 + 1)
                                                  + "-" + (q * 3) + " 月"

                                    onClicked: grpWin.quarter(q)
                                }
                            }

                            Item {
                                Layout.fillWidth: true
                            }

                            Hint {
                                Layout.fillWidth: false
                                Layout.preferredWidth: implicitWidth

                                text: "已选 "
                                      + grpWin.pickedMonths.length
                                      + " 个月"
                            }
                        }

                        Divider {}

                        GridLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            columns: 4
                            rowSpacing: 0
                            columnSpacing: 12

                            Repeater {
                                model: 12

                                delegate: Basic.CheckBox {
                                    id: monthCheck

                                    required property int index

                                    readonly property int month: index + 1

                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 28

                                    text: month + "月"

                                    hoverEnabled: true

                                    font: grpWin.face(theme.fControl)

                                    checked: grpWin.pickedMonths
                                             .indexOf(month) >= 0

                                    onToggled: {
                                        grpWin.setMonth(month, checked)
                                    }
                                }
                            }
                        }
                    }
                }

                // ------------------------------------------------
                // 时段操作工具条
                // ------------------------------------------------

                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 32

                    spacing: 5

                    Cell {
                        Layout.fillWidth: false
                        Layout.preferredWidth: implicitWidth

                        text: "编辑:"
                        textStyle: theme.fCaption
                        color: theme.textSecondary
                    }

                    Act {
                        text: "添加"
                        compact: true

                        onClicked: grpWin.openPeriod(-1)
                    }

                    Act {
                        text: "编辑"
                        compact: true
                        enabled: grpWin.hasSelection

                        onClicked: grpWin.editSelected()
                    }

                    Act {
                        text: "删除"
                        compact: true
                        enabled: grpWin.hasSelection

                        onClicked: grpWin.deleteSelected()
                    }

                    Act {
                        text: "清空"
                        compact: true
                        enabled: grpWin.rows.length > 0

                        onClicked: grpWin.clearPeriods()
                    }

                    VDivider {
                        Layout.leftMargin: 4
                        Layout.rightMargin: 4
                    }

                    Cell {
                        Layout.fillWidth: false
                        Layout.preferredWidth: implicitWidth

                        text: "批量:"
                        textStyle: theme.fCaption
                        color: theme.textSecondary
                    }

                    Act {
                        text: "改类型"
                        compact: true
                        enabled: grpWin.hasSelection

                        onClicked: grpWin.changeType()
                    }

                    Act {
                        text: "经典模板"
                        compact: true

                        ToolTip.visible: hovered
                        ToolTip.delay: 500

                        ToolTip.text:
                            "用「经典」模板整体替换当前分组的全部时段（可撤销）"

                        onClicked: grpWin.step("classic", {}, true)
                    }

                    Act {
                        text: "夏季模板"
                        compact: true

                        ToolTip.visible: hovered
                        ToolTip.delay: 500

                        ToolTip.text:
                            "用「夏季」模板整体替换当前分组的全部时段（可撤销）"

                        onClicked: grpWin.step("summer", {}, true)
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                    }

                    VDivider {
                        Layout.leftMargin: 4
                        Layout.rightMargin: 4
                    }

                    Act {
                        text: "撤销"
                        compact: true

                        enabled: !!grpWin.draft.canUndo
                                 && !grpWin.draft.pending

                        ToolTip.visible: hovered
                        ToolTip.text: "撤销 (Ctrl+Z)"

                        onClicked: grpWin.step("undo", {}, true)
                    }

                    Act {
                        text: "重做"
                        compact: true

                        enabled: !!grpWin.draft.canRedo
                                 && !grpWin.draft.pending

                        ToolTip.visible: hovered
                        ToolTip.text: "重做 (Ctrl+Y)"

                        onClicked: grpWin.step("redo", {}, true)
                    }
                }

                // ------------------------------------------------
                // 时段表格、扩展多选、拖动排序
                // ------------------------------------------------

                Panel {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 120

                    border.color: periodTable.activeFocus
                                  ? theme.focus : theme.borderSubtle

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 1

                        spacing: 0

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: theme.rowHeight

                            color: theme.surfaceSubtle

                            PeriodColumns {
                                anchors.fill: parent
                                anchors.leftMargin: 14
                                anchors.rightMargin: 22

                                header: true
                                editor: true
                            }
                        }

                        Divider {}

                        Item {
                            id: periodTable

                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumHeight: 0

                            property int rowHeight: theme.rowHeight

                            clip: true
                            activeFocusOnTab: true

                            function rowAt(y) {
                                return Math.floor(
                                    (periodList.contentY
                                     - periodList.originY + y)
                                    / rowHeight
                                )
                            }

                            function gapAt(y) {
                                return Math.max(
                                    0,
                                    Math.min(
                                        grpWin.rows.length,
                                        Math.round(
                                            (periodList.contentY
                                             - periodList.originY + y)
                                            / rowHeight
                                        )
                                    )
                                )
                            }

                            function scrollBy(delta) {
                                const top = periodList.originY

                                const bottom = top + Math.max(
                                    0,
                                    periodList.contentHeight
                                    - periodList.height
                                )

                                periodList.contentY = Math.max(
                                    top,
                                    Math.min(
                                        bottom,
                                        periodList.contentY + delta
                                    )
                                )
                            }

                            Keys.onPressed: function(event) {
                                if (event.key === Qt.Key_A
                                        && (event.modifiers
                                            & Qt.ControlModifier)) {
                                    const values = []

                                    for (let i = 0;
                                         i < grpWin.rows.length;
                                         ++i) {
                                        values.push(i)
                                    }

                                    grpWin.selection = values

                                    grpWin.selectionAnchor =
                                        values.length ? 0 : -1

                                    event.accepted = true

                                } else if ((event.key === Qt.Key_Up
                                            || event.key === Qt.Key_Down)
                                           && grpWin.rows.length) {
                                    const delta = event.key === Qt.Key_Up
                                                  ? -1 : 1

                                    const next = Math.max(
                                        0,
                                        Math.min(
                                            grpWin.rows.length - 1,
                                            grpWin.cursorRow + delta
                                        )
                                    )

                                    grpWin.selectRow(
                                        next, event.modifiers
                                    )

                                    periodList.positionViewAtIndex(
                                        next, ListView.Contain
                                    )

                                    event.accepted = true

                                } else if (event.key === Qt.Key_Return
                                           || event.key === Qt.Key_Enter) {
                                    grpWin.editSelected()
                                    event.accepted = true
                                }
                            }

                            ListView {
                                id: periodList

                                anchors.fill: parent

                                model: grpWin.rows

                                clip: true
                                interactive: false
                                keyNavigationEnabled: false

                                boundsBehavior: Flickable.StopAtBounds

                                ScrollBar.vertical: Basic.ScrollBar {
                                    id: periodBar

                                    policy: ScrollBar.AsNeeded
                                }

                                delegate: Rectangle {
                                    id: periodRow

                                    required property int index
                                    required property var modelData

                                    readonly property bool selected:
                                        grpWin.selection.indexOf(index) >= 0

                                    width: periodList.width
                                    height: periodTable.rowHeight

                                    color: selected
                                           ? theme.selection
                                           : dragArea.containsMouse
                                             && dragArea.hoveredRow === index
                                             ? theme.surfaceHover
                                             : theme.transparent

                                    Rectangle {
                                        visible: periodRow.selected

                                        width: 3
                                        height: 16
                                        radius: 1.5

                                        anchors.left: parent.left
                                        anchors.leftMargin: 2
                                        anchors.verticalCenter:
                                            parent.verticalCenter

                                        color: theme.accent
                                    }

                                    PeriodColumns {
                                        anchors.fill: parent
                                        anchors.leftMargin: 14
                                        anchors.rightMargin: 22

                                        editor: true
                                        record: periodRow.modelData
                                    }
                                }
                            }

                            EmptyState {
                                anchors.fill: parent

                                visible: grpWin.rows.length === 0

                                message: "此策略组尚未配置时段"
                                explanation: "点击「添加」或使用模板"
                            }

                            MouseArea {
                                id: dragArea

                                anchors.fill: parent

                                anchors.rightMargin:
                                    periodBar.visible ? periodBar.width : 0

                                preventStealing: true
                                hoverEnabled: true

                                acceptedButtons: Qt.LeftButton

                                property int pressedRow: -1
                                property int destination: -1

                                property real pressY: 0
                                property real pointerY: 0

                                property bool draggingRows: false
                                property bool collapseOnRelease: false

                                readonly property int hoveredRow:
                                    containsMouse
                                    ? periodTable.rowAt(mouseY) : -1

                                cursorShape: draggingRows
                                             ? Qt.ClosedHandCursor
                                             : Qt.ArrowCursor

                                function resetDrag() {
                                    draggingRows = false
                                    collapseOnRelease = false
                                    pressedRow = -1
                                    destination = -1
                                }

                                onPressed: function(mouse) {
                                    periodTable.forceActiveFocus()

                                    pressY = mouse.y
                                    pointerY = mouse.y

                                    draggingRows = false
                                    collapseOnRelease = false

                                    pressedRow = periodTable.rowAt(mouse.y)

                                    if (pressedRow < 0
                                            || pressedRow
                                               >= grpWin.rows.length) {
                                        grpWin.clearSelection()
                                        pressedRow = -1
                                        return
                                    }

                                    const modified =
                                        (mouse.modifiers
                                         & (Qt.ControlModifier
                                            | Qt.ShiftModifier)) !== 0

                                    if (!modified
                                            && grpWin.selection.indexOf(
                                                pressedRow
                                            ) >= 0
                                            && grpWin.selection.length > 1) {
                                        collapseOnRelease = true

                                    } else {
                                        grpWin.selectRow(
                                            pressedRow, mouse.modifiers
                                        )
                                    }
                                }

                                onPositionChanged: function(mouse) {
                                    if (!pressed || pressedRow < 0)
                                        return

                                    pointerY = mouse.y

                                    if (!draggingRows
                                            && Math.abs(mouse.y - pressY)
                                               >= Qt.styleHints.startDragDistance
                                            && grpWin.selection.indexOf(
                                                pressedRow
                                            ) >= 0) {
                                        draggingRows = true
                                    }

                                    if (draggingRows) {
                                        destination =
                                            periodTable.gapAt(mouse.y)
                                    }
                                }

                                onReleased: function(mouse) {
                                    if (draggingRows && destination >= 0) {
                                        grpWin.step("move", {
                                            indices:
                                                grpWin.selection.slice(),
                                            destination: destination
                                        }, true)

                                    } else if (collapseOnRelease
                                               && pressedRow >= 0) {
                                        grpWin.selectRow(pressedRow, 0)
                                    }

                                    resetDrag()
                                }

                                onCanceled: resetDrag()

                                onDoubleClicked: function(mouse) {
                                    const row = periodTable.rowAt(mouse.y)

                                    if (row >= 0
                                            && row < grpWin.rows.length) {
                                        grpWin.selectRow(row, 0)
                                        grpWin.editSelected()
                                    }
                                }

                                onWheel: function(wheel) {
                                    const delta = wheel.pixelDelta.y !== 0
                                                  ? wheel.pixelDelta.y
                                                  : wheel.angleDelta.y / 120
                                                    * periodTable.rowHeight
                                                    * 3

                                    periodTable.scrollBy(-delta)

                                    wheel.accepted = true
                                }
                            }

                            Timer {
                                interval: 35
                                repeat: true

                                running: dragArea.draggingRows

                                onTriggered: {
                                    let delta = 0

                                    if (dragArea.pointerY < 24)
                                        delta = -12
                                    else if (dragArea.pointerY
                                             > periodTable.height - 24)
                                        delta = 12

                                    if (!delta)
                                        return

                                    periodTable.scrollBy(delta)

                                    dragArea.destination =
                                        periodTable.gapAt(
                                            dragArea.pointerY
                                        )
                                }
                            }

                            Rectangle {
                                visible: dragArea.draggingRows
                                         && dragArea.destination >= 0

                                width: parent.width
                                height: 2

                                y: Math.max(
                                    0,
                                    Math.min(
                                        periodTable.height - height,
                                        dragArea.destination
                                        * periodTable.rowHeight
                                        - periodList.contentY
                                        + periodList.originY
                                    )
                                )

                                color: theme.accent
                                z: 3
                            }
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Layout.minimumHeight: 20

                    spacing: 12

                    Cell {
                        text: grpWin.draft.conflict || ""

                        textStyle: theme.fBodyStrong
                        strong: true

                        color: theme.danger
                    }

                    Hint {
                        Layout.fillWidth: false
                        Layout.preferredWidth: implicitWidth

                        text: grpWin.selection.length
                              ? "已选 " + grpWin.selection.length
                                + " / " + grpWin.rows.length + " 个时段"
                              : "共 " + grpWin.rows.length + " 个时段"
                    }
                }
            }

            Divider {}

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 56

                color: theme.surfaceSubtle

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 16
                    anchors.rightMargin: 16

                    spacing: 8

                    Hint {
                        text: "支持 Ctrl / Shift 多选，拖动可调整顺序"
                    }

                    Act {
                        Layout.preferredWidth: 88
                        Layout.preferredHeight: theme.primaryHeight

                        text: "取消"

                        onClicked: grpWin.close()
                    }

                    Act {
                        Layout.preferredWidth: 88
                        Layout.preferredHeight: theme.primaryHeight

                        text: "保存"
                        variant: "primary"

                        onClicked: grpWin.saveEditor()
                    }
                }
            }
        }

        // --------------------------------------------------------
        // 批量修改类型
        // --------------------------------------------------------

        Basic.Dialog {
            id: batchDialog

            property var indices: []

            parent: grpWin.contentItem

            title: "修改类型"

            modal: true
            focus: true

            width: 360
            padding: 20

            x: Math.round((grpWin.width - width) / 2)
            y: Math.round((grpWin.height - height) / 2)

            closePolicy: Popup.CloseOnEscape

            header: null
            footer: null

            background: Rectangle {
                color: theme.surfaceRaised
                border.color: theme.border
                radius: theme.radiusPanel
            }

            contentItem: ColumnLayout {
                spacing: 14

                SectionTitle {
                    text: batchDialog.title
                    textStyle: theme.fDialogTitle
                }

                Cell {
                    text: "将选中的时段改为:"
                    textStyle: theme.fBody
                }

                Basic.ComboBox {
                    id: batchType

                    Layout.fillWidth: true
                    Layout.preferredHeight: theme.controlHeight

                    model: mgr.bridge.typeLabels

                    font: grpWin.face(theme.fControl)
                }

                RowLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: 6

                    spacing: 8

                    Item {
                        Layout.fillWidth: true
                    }

                    Act {
                        Layout.preferredWidth: 80

                        text: "取消"
                        onClicked: batchDialog.reject()
                    }

                    Act {
                        Layout.preferredWidth: 80

                        text: "确定"
                        variant: "primary"

                        onClicked: batchDialog.accept()
                    }
                }
            }

            onAccepted: {
                grpWin.step("batch", {
                    indices: indices,
                    typeIndex: batchType.currentIndex
                }, true)
            }

            onRejected: grpWin.cancelStep()
        }
    }

    // ============================================================
    // 四级：单个时段编辑
    // ============================================================

    StrategyWindow {
        id: timeWin

        transientParent: grpWin

        title: "编辑时段"
        geometryKey: "PeriodEditDialog"

        width: 440
        height: 310
        minimumWidth: 400
        minimumHeight: 290

        property int editIndex: -1
        property bool completed: false

        blockEscape: typeInput.popup.visible

        function openPeriod(index) {
            editIndex = index
            completed = false

            const row = index >= 0 ? grpWin.rows[index] : null

            startInput.text = row ? row.start : "08:00"
            endInput.text = row ? row.end : "11:00"

            // 保留旧 PeriodEditDialog 的实际类型初始化行为。
            // 本次重构仅调整界面，不改变其业务语义。
            typeInput.currentIndex = 0

            present()

            startInput.forceActiveFocus()
            startInput.selectAll()
        }

        function submit() {
            const result = mgr.bridge.edit("put", {
                index: editIndex,
                start: startInput.text,
                end: endInput.text,
                typeIndex: typeInput.currentIndex
            })

            if (!result.ok && !result.close) {
                report(result)
                return
            }

            completed = true

            if (result.ok)
                grpWin.clearSelection()

            close()

            if (!result.ok) {
                Qt.callLater(function() {
                    grpWin.report(result)
                })
            }
        }

        onClosing: {
            if (!completed && grpWin.draft.pending)
                grpWin.cancelStep()
        }

        ColumnLayout {
            anchors.fill: parent
            spacing: 0

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true

                Layout.leftMargin: 20
                Layout.rightMargin: 20
                Layout.topMargin: 16
                Layout.bottomMargin: 12

                spacing: 7

                Cell {
                    text: "开始时间 (例: 08:30 / 8.5 / 8 30 / 830):"

                    textStyle: theme.fBodyStrong
                    strong: true
                }

                StrategyWindow.Field {
                    id: startInput

                    Layout.fillWidth: true
                    Layout.preferredHeight: theme.inputHeight

                    Accessible.name: "开始时间"

                    font: timeWin.face(theme.fMono)

                    onAccepted: {
                        endInput.forceActiveFocus()
                        endInput.selectAll()
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: 3

                    spacing: 12

                    Cell {
                        text: "结束时间:"
                        textStyle: theme.fBodyStrong
                        strong: true
                    }

                    Cell {
                        text: "类型:"
                        textStyle: theme.fBodyStrong
                        strong: true
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    StrategyWindow.Field {
                        id: endInput

                        Layout.fillWidth: true
                        Layout.preferredWidth: 100
                        Layout.preferredHeight: theme.inputHeight

                        Accessible.name: "结束时间"

                        font: timeWin.face(theme.fMono)

                        onAccepted: timeWin.submit()
                    }

                    Basic.ComboBox {
                        id: typeInput

                        Layout.fillWidth: true
                        Layout.preferredWidth: 100
                        Layout.preferredHeight: theme.controlHeight

                        model: mgr.bridge.typeLabels

                        Accessible.name: "类型"

                        font: timeWin.face(theme.fControl)
                    }
                }

                Hint {
                    Layout.topMargin: 5

                    text: "支持格式: 08:30 / 8.5 / 8 30 / 830"
                    color: theme.textTertiary
                }

                Item {
                    Layout.fillHeight: true
                    Layout.minimumHeight: 0
                }
            }

            Divider {}

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 56

                color: theme.surfaceSubtle

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 20
                    anchors.rightMargin: 20

                    spacing: 8

                    Item {
                        Layout.fillWidth: true
                    }

                    Act {
                        Layout.preferredWidth: 88
                        Layout.preferredHeight: theme.primaryHeight

                        text: "取消"

                        onClicked: timeWin.close()
                    }

                    Act {
                        Layout.preferredWidth: 88
                        Layout.preferredHeight: theme.primaryHeight

                        text: "确定"
                        variant: "primary"

                        onClicked: timeWin.submit()
                    }
                }
            }
        }
    }
}
```

### 文件: pro/qml/strategy/StrategyWindow.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

ApplicationWindow {
    id: shell

    property string geometryKey: ""
    property bool blockEscape: false
    property bool wasPresented: false

    readonly property bool messageVisible: messageBox.visible

    visible: false
    modality: Qt.WindowModal

    flags: Qt.Dialog
           | Qt.WindowTitleHint
           | Qt.WindowSystemMenuHint
           | Qt.WindowCloseButtonHint

    color: theme.bg

    // ------------------------------------------------------------
    // Qt Quick Controls Basic 调色板
    // ------------------------------------------------------------

    palette.window: theme.surface
    palette.windowText: theme.textPrimary

    palette.base: theme.surfaceInput
    palette.alternateBase: theme.surfaceSubtle

    palette.text: theme.textPrimary

    palette.button: theme.surfaceRaised
    palette.buttonText: theme.textPrimary

    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent

    palette.placeholderText: theme.textTertiary
    palette.mid: theme.border

    palette.light: theme.borderSubtle
    palette.dark: theme.borderStrong

    palette.toolTipBase: theme.surfaceRaised
    palette.toolTipText: theme.textPrimary

    palette.link: theme.accent
    palette.accent: theme.accent

    palette.disabled.windowText: theme.textDisabled
    palette.disabled.text: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.button: theme.disabledBg
    palette.disabled.base: theme.disabledBg

    font: face(theme.fBody)

    // 同时兼容数值型字阶和 QFont 型字阶。
    function face(token, weight) {
        if (typeof token === "number") {
            return Qt.font({
                pixelSize: token,
                weight: weight === undefined ? Font.Normal : weight
            })
        }

        return token
    }

    // ============================================================
    // 共享按钮
    //
    // secondary：常规按钮
    // quiet：工具条、低权重管理操作
    // primary：主要确认操作
    // danger：仅用于最终删除确认
    // ============================================================

    component ActionButton: Basic.Button {
        id: control

        property string variant: "secondary"
        property bool compact: false
        property bool leadingPlus: false

        readonly property bool primary: variant === "primary"
        readonly property bool destructive: variant === "danger"
        readonly property bool quiet: variant === "quiet"

        implicitHeight: compact ? 28 : theme.controlHeight

        implicitWidth: Math.max(
            compact ? 38 : 60,
            implicitContentWidth + leftPadding + rightPadding
        )

        leftPadding: (compact ? 9 : 13) + (leadingPlus ? 18 : 0)
        rightPadding: compact ? 9 : 13

        topPadding: 0
        bottomPadding: 0

        font: typeof theme.fControl === "number"
              ? Qt.font({
                  pixelSize: theme.fControl,
                  weight: control.primary || control.destructive
                          ? Font.DemiBold : Font.Normal
              })
              : theme.fControl

        hoverEnabled: true
        focusPolicy: Qt.StrongFocus

        background: Rectangle {
            id: buttonBackground

            radius: theme.radiusCtl

            color: {
                if (!control.enabled) {
                    return control.quiet
                            ? theme.transparent : theme.disabledBg
                }

                if (control.destructive)
                    return theme.dangerFill

                if (control.primary) {
                    if (control.down)
                        return theme.accentPressed

                    if (control.hovered)
                        return theme.accentHover

                    return theme.accent
                }

                if (control.down)
                    return theme.surfacePressed

                if (control.hovered)
                    return theme.surfaceHover

                return control.quiet
                        ? theme.transparent : theme.surfaceRaised
            }

            border.width: control.visualFocus
                          ? 2
                          : control.primary
                            || control.destructive
                            || control.quiet
                            ? 0 : 1

            border.color: {
                if (control.visualFocus)
                    return theme.focus

                if (!control.enabled)
                    return theme.borderSubtle

                return control.hovered
                        ? theme.borderStrong : theme.border
            }

            opacity: control.destructive && control.enabled
                     ? (control.down
                        ? 0.78
                        : control.hovered ? 0.9 : 1)
                     : 1
        }

        contentItem: Text {
            text: control.text
            font: control.font

            textFormat: Text.PlainText
            elide: Text.ElideRight
            maximumLineCount: 1

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            color: {
                if (!control.enabled)
                    return theme.textDisabled

                if (control.destructive)
                    return theme.onDanger

                if (control.primary)
                    return theme.onAccent

                return theme.textPrimary
            }
        }

        Item {
            id: plusIcon

            visible: control.leadingPlus

            anchors.left: parent.left
            anchors.leftMargin: control.compact ? 8 : 12
            anchors.verticalCenter: parent.verticalCenter

            width: 14
            height: 14

            readonly property color strokeColor:
                !control.enabled
                ? theme.textDisabled
                : control.primary
                  ? theme.onAccent : theme.accent

            Rectangle {
                anchors.centerIn: parent

                width: 12
                height: 1.5
                radius: 0.75

                color: plusIcon.strokeColor
            }

            Rectangle {
                anchors.centerIn: parent

                width: 1.5
                height: 12
                radius: 0.75

                color: plusIcon.strokeColor
            }
        }

        HoverHandler {
            cursorShape: control.enabled
                         ? Qt.PointingHandCursor : Qt.ArrowCursor
        }
    }

    // ============================================================
    // 共享输入框
    // ============================================================

    component Field: Basic.TextField {
        id: field

        implicitHeight: theme.inputHeight

        leftPadding: 10
        rightPadding: 10

        topPadding: 0
        bottomPadding: 0

        selectByMouse: true
        hoverEnabled: true

        verticalAlignment: TextInput.AlignVCenter

        font: typeof theme.fControl === "number"
              ? Qt.font({ pixelSize: theme.fControl })
              : theme.fControl

        color: enabled ? theme.textPrimary : theme.textDisabled

        placeholderTextColor: enabled
                              ? theme.textTertiary : theme.textDisabled

        selectionColor: theme.accent
        selectedTextColor: theme.onAccent

        background: Rectangle {
            radius: theme.radiusCtl

            color: field.enabled
                   ? theme.surfaceInput : theme.disabledBg

            border.width: field.activeFocus ? 2 : 1

            border.color: {
                if (field.activeFocus)
                    return theme.focus

                if (!field.enabled)
                    return theme.borderSubtle

                return field.hovered
                        ? theme.borderStrong : theme.border
            }
        }
    }

    // ============================================================
    // 窗口几何、恢复与激活
    // ============================================================

    function present() {
        const g = app.strategy.geometryFor(geometryKey)

        let restored = false

        // 旧管理器的 550 × 400 几何不应覆盖新 C7 的推荐尺寸。
        // 合法的新尺寸及其他编辑窗口的已有尺寸仍按原机制恢复。
        const legacyManagerGeometry =
            geometryKey === "ChargeDischargeManagerDialog"
            && g
            && g.width !== undefined
            && g.height !== undefined
            && (g.width < minimumWidth || g.height < minimumHeight)

        if (g
                && g.width !== undefined
                && g.height !== undefined
                && !legacyManagerGeometry) {
            width = Math.max(minimumWidth, g.width)
            height = Math.max(minimumHeight, g.height)

            const screens = Qt.application.screens

            for (let i = 0; i < screens.length; ++i) {
                const s = screens[i]

                if (g.x + width > s.virtualX + 40
                        && g.x < s.virtualX + s.width - 40
                        && g.y >= s.virtualY
                        && g.y < s.virtualY + s.height - 40) {
                    x = g.x
                    y = g.y

                    restored = true
                    break
                }
            }
        }

        if (!restored && transientParent) {
            x = Math.round(
                transientParent.x
                + (transientParent.width - width) / 2
            )

            y = Math.round(
                transientParent.y
                + (transientParent.height - height) / 2
            )

            // 新窗口居中后，避免标题栏被放到父窗口所在屏幕之外。
            const targetScreen = transientParent.screen

            if (targetScreen) {
                const left = targetScreen.virtualX
                const top = targetScreen.virtualY

                const right = left + targetScreen.width
                const bottom = top + targetScreen.height

                x = Math.max(
                    left,
                    Math.min(x, Math.max(left, right - width))
                )

                y = Math.max(
                    top,
                    Math.min(y, Math.max(top, bottom - height))
                )
            }
        }

        wasPresented = true

        show()
        raise()
        requestActivate()
    }

    onVisibleChanged: {
        if (!visible && wasPresented) {
            app.strategy.saveGeometry(
                geometryKey, x, y, width, height
            )
        }
    }

    // ============================================================
    // 既有通用消息接口
    // ============================================================

    function alert(titleText, message) {
        messageBox.kind = "alert"
        messageBox.title = titleText
        messageBox.message = message

        messageBox.yesCallback = null
        messageBox.noCallback = null

        messageBox.open()
    }

    function report(result) {
        if (result.ok)
            return true

        alert(result.title || "错误", result.error || "操作失败")

        return false
    }

    // destructive 为可选参数。
    // 原三参数调用保持“是 / 否”的确认行为。
    function ask(message, yesCallback, noCallback, destructive) {
        messageBox.kind = destructive ? "delete" : "confirm"
        messageBox.title = destructive ? "删除省份" : "确认"

        messageBox.message = message
        messageBox.yesCallback = yesCallback
        messageBox.noCallback = noCallback || null

        messageBox.open()
    }

    function prompt(titleText, message, initial, callback) {
        messageBox.kind = "prompt"
        messageBox.title = titleText
        messageBox.message = message

        messageBox.yesCallback = callback
        messageBox.noCallback = null

        promptInput.text = initial

        messageBox.open()
    }

    Shortcut {
        sequence: "Escape"
        context: Qt.WindowShortcut

        enabled: shell.visible
                 && shell.active
                 && !shell.messageVisible
                 && !shell.blockEscape

        onActivated: shell.close()
    }

    // ============================================================
    // 通用模态对话框
    // ============================================================

    Basic.Dialog {
        id: messageBox

        property string kind: "alert"
        property string message: ""

        property var yesCallback: null
        property var noCallback: null

        readonly property bool isAlert: kind === "alert"
        readonly property bool isPrompt: kind === "prompt"
        readonly property bool isDelete: kind === "delete"
        readonly property bool isConfirm: kind === "confirm"

        parent: shell.contentItem

        modal: true
        focus: true

        width: Math.min(
            isDelete ? 452 : 420,
            shell.width - 32
        )

        padding: 20

        x: Math.round((shell.width - width) / 2)
        y: Math.round((shell.height - height) / 2)

        closePolicy: Popup.CloseOnEscape

        header: null
        footer: null

        background: Rectangle {
            color: theme.surfaceRaised
            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.border
        }

        contentItem: ColumnLayout {
            spacing: 14

            Basic.Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: messageBox.title
                textFormat: Text.PlainText

                color: theme.textPrimary

                font: shell.face(
                    theme.fDialogTitle, Font.DemiBold
                )

                wrapMode: Text.Wrap
            }

            Flickable {
                id: messageViewport

                Layout.fillWidth: true
                Layout.minimumWidth: 0

                Layout.preferredHeight: Math.min(
                    messageText.implicitHeight,
                    Math.max(
                        48,
                        shell.height
                        - (messageBox.isPrompt ? 218 : 168)
                    )
                )

                clip: true

                contentWidth: width
                contentHeight: messageText.implicitHeight

                boundsBehavior: Flickable.StopAtBounds
                flickableDirection: Flickable.VerticalFlick

                interactive: contentHeight > height

                ScrollBar.vertical: Basic.ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                Basic.Label {
                    id: messageText

                    width: Math.max(
                        0,
                        messageViewport.width - 10
                    )

                    text: messageBox.message
                    textFormat: Text.PlainText

                    wrapMode: Text.Wrap

                    color: theme.textPrimary
                    font: shell.face(theme.fBody)
                }
            }

            Field {
                id: promptInput

                Layout.fillWidth: true
                Layout.preferredHeight: theme.inputHeight

                visible: messageBox.isPrompt

                Accessible.name: messageBox.message

                onAccepted: messageBox.accept()
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 6

                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                ActionButton {
                    id: rejectButton

                    Layout.preferredWidth: 84
                    Layout.preferredHeight: theme.primaryHeight

                    visible: !messageBox.isAlert

                    text: messageBox.isConfirm ? "否" : "取消"

                    onClicked: messageBox.reject()
                }

                ActionButton {
                    id: acceptButton

                    Layout.preferredWidth: 84
                    Layout.preferredHeight: theme.primaryHeight

                    text: messageBox.isDelete
                          ? "删除"
                          : messageBox.isConfirm ? "是" : "确定"

                    variant: messageBox.isDelete
                             ? "danger" : "primary"

                    onClicked: messageBox.accept()
                }
            }
        }

        onOpened: {
            messageViewport.contentY = 0

            if (isPrompt) {
                promptInput.forceActiveFocus()
                promptInput.selectAll()

            } else if (isDelete || isConfirm) {
                // 破坏性操作不将初始焦点放在确认按钮上。
                rejectButton.forceActiveFocus()

            } else {
                acceptButton.forceActiveFocus()
            }
        }

        onAccepted: {
            const fn = yesCallback
            const value = promptInput.text
            const passValue = isPrompt

            yesCallback = null
            noCallback = null

            if (fn) {
                Qt.callLater(function() {
                    if (passValue)
                        fn(value)
                    else
                        fn()
                })
            }
        }

        onRejected: {
            const fn = noCallback

            yesCallback = null
            noCallback = null

            if (fn)
                Qt.callLater(fn)
        }
    }
}
```

### 改了什么 / 接口保持

- 管理器调整为 **920×600**，采用左侧可搜索省份树、右侧策略组表格与时段核对视图。
- 落实 44 高工具条、32 高搜索框和树行、40 高时间轴、56 高底部操作栏。
- 增加月份覆盖统计、缺失月份提示、空状态、真实时段明细及跨日时间轴展示。
- 删除省份降为普通管理操作，仅独立确认弹窗中的最终「删除」按钮使用 `dangerFill`。
- 保留四级窗口、原有业务入口、月份选择、多选拖排、模板、批量修改、撤销重做及几何持久化机制。
- 统一使用新主题 token 和 Basic 控件，展开指示器通过几何线段绘制。
- **预览数据说明：**原 `tree` 未展示时段字段，因此使用既有 `beginGroup → draft → discardGroup` 获取快照，未新增后端接口。
- **校验边界：**冲突信息取自现有 `draft.conflict` 和业务返回结果，不自行判定特殊月份或跨日配置冲突。
- 未实际运行 PySide6 6.11 或项目 e2e；预览草稿生命周期及截图效果仍需在项目环境中验证。