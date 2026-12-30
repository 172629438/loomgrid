import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../../../qml_kit"

StrategyWindow {
    id: root

    geometryKey: "ChargeDischargeManagerDialog"

    title: root.generatorMode ? "充放策略生成器" : "充放时段策略管理"

    minimumWidth: 800
    minimumHeight: 540

    initialWidth: 1000
    initialHeight: 660

    resetUndersizedGeometry: true

    property var provinces: []
    property var treeRows: []
    // 「策略管理」/「充放策略生成器」两个模式共用同一窗口与同一 strategyApi.studio。
    property bool generatorMode: false

    property var collapsedProvinces: []

    property string resultProvince: ""

    property string toastMessage: ""

    property bool acceptedByUser: false
    property bool policyExpanded: false
    property bool importing: false

    // 保留旧程序的完整业务说明，作为可覆盖的历史文案。
    // 当前 bridge 没有政策说明读取接口，不在这里新增接口或推断政策。
    // 后续由业务负责人核实后，可通过该属性统一替换。
    property string policyDetails: qsTr(
        "默认策略基于浙江2026年政策."
        + "已取消固定分时电价省份"
        + "(湖北/陕西/贵州/云南/重庆/辽宁/吉林)"
        + "结果仅供参考,请根据实际项目配置."
    )

    readonly property int treePaneWidth: 240
    readonly property int commandBarHeight: 44
    readonly property int policyBarHeight: 40
    readonly property int groupRowHeight: 32
    readonly property int timelineHeight: 40
    readonly property int actionBarHeight: 56

    readonly property string searchText:
        searchField.text.trim().toLowerCase()

    readonly property var currentRow:
        tree.currentIndex >= 0
        && tree.currentIndex < treeRows.length
        ? treeRows[tree.currentIndex]
        : null

    readonly property string selectedProvince:
        currentRow ? currentRow.province : ""

    readonly property var selectedProvinceData:
        currentRow
        && currentRow.provinceIndex >= 0
        && currentRow.provinceIndex < provinces.length
        ? provinces[currentRow.provinceIndex]
        : null

    readonly property var selectedGroups:
        selectedProvinceData
        ? selectedProvinceData.groups
        : []

    readonly property int selectedGroupIndex:
        currentRow && currentRow.kind === "group"
        ? currentRow.groupIndex
        : -1

    readonly property var selectedGroup:
        selectedGroupIndex >= 0
        && selectedGroupIndex < selectedGroups.length
        ? selectedGroups[selectedGroupIndex]
        : null

    readonly property string selectionText: {
        if (!selectedProvince) {
            return "未选择省份"
        }

        if (selectedGroup) {
            return "已选：" + selectedProvince
                + " · " + selectedGroup.name
        }

        return "已选：" + selectedProvince
    }

    blockWindowEscape:
        provinceMenu.visible
        || groupMenu.visible
        || importMenu.visible

    signal chosen(string province)
    signal finished(string province, bool accepted)

    function openManager() {
        generatorMode = false
        acceptedByUser = false
        resultProvince = ""

        toastTimer.stop()
        toastMessage = ""

        importTimer.stop()
        importing = false

        policyExpanded = false

        collapsedProvinces = []

        searchField.clear()

        refreshTree()

        present()
    }

    // 从生成器模式回到管理界面：重读策略树并自动选中生成器当前省份/策略组。
    function leaveGenerator() {
        generatorMode = false
        refreshTree()
        const studio = root.api && root.api.studio ? root.api.studio : null
        const studioState = studio ? studio.state : null
        if (!studioState || !studioState.province)
            return
        let provinceIndex = -1
        for (let i = 0; i < provinces.length; ++i) {
            if (provinces[i].province === studioState.province) {
                provinceIndex = i
                break
            }
        }
        if (provinceIndex < 0)
            return
        let collapsed = collapsedProvinces.slice()
        const collapsedIndex = collapsed.indexOf(studioState.province)
        if (collapsedIndex >= 0) {
            collapsed.splice(collapsedIndex, 1)
            collapsedProvinces = collapsed
            rebuildTree()
        }
        const groups = provinces[provinceIndex].groups || []
        const wanted = studioState.original || studioState.name || ""
        let groupIndex = -1
        for (let i = 0; i < groups.length; ++i) {
            if (groups[i].name === wanted) {
                groupIndex = i
                break
            }
        }
        if (groupIndex >= 0)
            selectGroupRow(studioState.province, groupIndex)
        else
            selectProvinceRow(studioState.province)
    }

    // 直接进入「充放策略生成器」模式（同一窗口内切换，不新开窗口）。
    function openGenerator(province) {
        openManager()
        generatorMode = true
        if (width < 1260)
            width = 1260
        if (height < 860)
            height = 860
        generatorPanel.openFor(province || "")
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
        let query = searchText

        for (let i = 0; i < provinces.length; ++i) {
            let province = provinces[i]
            let provinceName = province.province

            let provinceMatches =
                !query
                || String(provinceName)
                    .toLowerCase()
                    .indexOf(query) >= 0

            let matchingGroups = []

            for (let j = 0; j < province.groups.length; ++j) {
                let group = province.groups[j]

                let groupMatches =
                    !query
                    || String(group.name)
                        .toLowerCase()
                        .indexOf(query) >= 0

                if (provinceMatches || groupMatches) {
                    matchingGroups.push(j)
                }
            }

            if (!provinceMatches && matchingGroups.length === 0) {
                continue
            }

            let expanded =
                collapsedProvinces.indexOf(provinceName) < 0

            rows.push({
                kind: "province",
                province: provinceName,
                provinceIndex: i,
                groupIndex: -1,
                name: provinceName,
                months: "",
                periodCount: 0,
                source: province.source || "",
                expanded: expanded,
                hasChildren: matchingGroups.length > 0
            })

            if (!expanded) {
                continue
            }

            for (let k = 0; k < matchingGroups.length; ++k) {
                let groupIndex = matchingGroups[k]
                let group = province.groups[groupIndex]

                rows.push({
                    kind: "group",
                    province: provinceName,
                    provinceIndex: i,
                    groupIndex: groupIndex,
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

    function findTreeRow(provinceName, groupIndex) {
        for (let i = 0; i < treeRows.length; ++i) {
            let row = treeRows[i]

            if (row.province !== provinceName) {
                continue
            }

            if (groupIndex < 0 && row.kind === "province") {
                return i
            }

            if (row.kind === "group"
                    && row.groupIndex === groupIndex) {
                return i
            }
        }

        return -1
    }

    function selectTreeIndex(index) {
        if (index < 0 || index >= treeRows.length) {
            tree.currentIndex = -1
            return
        }

        tree.currentIndex = index

        tree.positionViewAtIndex(
            index,
            ListView.Contain
        )
    }

    function applySearch() {
        let previousProvince = selectedProvince
        let previousGroup = selectedGroupIndex

        // 搜索时展开匹配项，不能修改原始省份或策略数据。
        if (searchText.length > 0) {
            collapsedProvinces = []
        }

        rebuildTree()

        if (!previousProvince) {
            tree.currentIndex = -1
            return
        }

        let index = findTreeRow(
            previousProvince,
            previousGroup
        )

        if (index < 0 && previousGroup >= 0) {
            index = findTreeRow(previousProvince, -1)
        }

        selectTreeIndex(index)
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
        selectTreeIndex(
            findTreeRow(name, -1)
        )
    }

    function selectGroupRow(provinceName, groupIndex) {
        if (!provinceName || groupIndex < 0) {
            return
        }

        let collapsed = collapsedProvinces.slice()
        let collapsedIndex = collapsed.indexOf(provinceName)

        if (collapsedIndex >= 0) {
            collapsed.splice(collapsedIndex, 1)
            collapsedProvinces = collapsed
            rebuildTree()
        }

        let index = findTreeRow(
            provinceName,
            groupIndex
        )

        // 右侧展示该省份的完整策略组。
        // 用户选择当前搜索条件下不可见的组时，同步恢复树中的可见性。
        if (index < 0 && searchText.length > 0) {
            searchField.clear()

            index = findTreeRow(
                provinceName,
                groupIndex
            )
        }

        selectTreeIndex(index)
    }

    function sourceText(row) {
        // 来源由真实配置决定（StrategyService.tree 的 source 字段）：内置 / 已导入 / 自定义。
        // 不根据名称、行政区后缀或导入记录猜测；配置里确实没标就显示「来源未记录」。
        if (row && String(row.source || "").length > 0)
            return String(row.source)
        return "来源未记录"
    }

    function monthsText(group) {
        if (!group
                || group.months === undefined
                || group.months === null
                || String(group.months).trim().length === 0) {
            return "未记录"
        }

        return String(group.months)
    }

    function periodCountText(group) {
        if (!group
                || group.periodCount === undefined
                || group.periodCount === null) {
            return "未记录"
        }

        return String(group.periodCount)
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
        if (importing) {
            return
        }

        importing = true

        // 保持原有同步 bridge 调用。
        // 将实际操作推迟到下一帧，让菜单关闭并显示局部忙碌状态。
        importTimer.restart()
    }

    function executeBuiltinImport() {
        try {
            let response = run("importBuiltin", {})

            if (!response) {
                return
            }

            refreshTree()

            let result = response.data

            // 保留后端原始结果，不能把 imported 推断为新增或更新。
            warn(
                result.failures.length
                ? "部分策略导入失败"
                : result.imported > 0
                  ? "导入完成"
                  : "提示",
                result.message
            )
        } finally {
            importing = false
        }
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

    onSelectedGroupIndexChanged: {
        if (selectedGroupIndex >= 0
                && selectedGroupIndex < groupList.count) {
            groupList.positionViewAtIndex(
                selectedGroupIndex,
                ListView.Contain
            )
        }
    }

    onClosing: function(event) {
        importTimer.stop()
        importing = false

        provinceMenu.close()
        groupMenu.close()
        importMenu.close()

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

    Timer {
        id: importTimer

        interval: 40
        repeat: false

        onTriggered: {
            if (root.visible && root.importing) {
                root.executeBuiltinImport()
            } else {
                root.importing = false
            }
        }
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

    // 使用几何线段绘制展开指示器，避免依赖特殊字体字形。
    component Chevron: Item {
        id: chevron

        required property color stroke

        property bool expanded: true

        implicitWidth: 12
        implicitHeight: 12

        rotation: expanded ? 0 : -90

        Rectangle {
            width: 6.5
            height: 1.5

            radius: 0.75

            color: chevron.stroke

            anchors.centerIn: parent
            anchors.horizontalCenterOffset: -2
            anchors.verticalCenterOffset: 0.5

            rotation: 45
            antialiasing: true
        }

        Rectangle {
            width: 6.5
            height: 1.5

            radius: 0.75

            color: chevron.stroke

            anchors.centerIn: parent
            anchors.horizontalCenterOffset: 2
            anchors.verticalCenterOffset: 0.5

            rotation: -45
            antialiasing: true
        }
    }

    component CommandButton: Button {
        id: command

        required property var ui

        property bool plusIcon: false
        property bool menuIcon: false
        property bool linkStyle: false
        property bool menuOpened: false

        hoverEnabled: true

        implicitHeight: ui.skin.controlHeight ?? 32

        leftPadding: 10
        rightPadding: 10

        topPadding: 0
        bottomPadding: 0

        readonly property color foreground:
            !enabled
            ? ui.disabledTextColor
            : linkStyle
              ? ui.accentColor
              : ui.textColor

        contentItem: RowLayout {
            spacing: 7

            Item {
                visible: command.plusIcon

                Layout.preferredWidth: 14
                Layout.preferredHeight: 14

                Rectangle {
                    anchors.centerIn: parent

                    width: 13
                    height: 1.6

                    radius: 0.8

                    color: command.enabled
                           ? command.ui.accentColor
                           : command.ui.disabledTextColor
                }

                Rectangle {
                    anchors.centerIn: parent

                    width: 1.6
                    height: 13

                    radius: 0.8

                    color: command.enabled
                           ? command.ui.accentColor
                           : command.ui.disabledTextColor
                }
            }

            Label {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter

                text: command.text
                textFormat: Text.PlainText

                color: command.foreground

                font.pixelSize: command.ui.fontControl

                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter

                elide: Text.ElideRight
            }

            Chevron {
                visible: command.menuIcon

                Layout.preferredWidth: 12
                Layout.preferredHeight: 12

                stroke: command.foreground

                expanded: true
            }
        }

        background: Rectangle {
            radius: command.ui.radiusSmall

            color: {
                if (!command.enabled) {
                    return "transparent"
                }

                if (command.down || command.menuOpened) {
                    return command.ui.pressedColor
                }

                if (command.hovered) {
                    return command.ui.hoverColor
                }

                return "transparent"
            }

            border.width: command.visualFocus ? 2 : 0
            border.color: command.ui.focusColor
        }
    }

    component GroupCells: RowLayout {
        id: cells

        required property var ui

        property var entry: null
        property bool heading: false
        property bool selected: false

        spacing: 12

        Label {
            Layout.preferredWidth: Math.max(
                120,
                cells.width * 0.32
            )

            Layout.minimumWidth: 80
            Layout.alignment: Qt.AlignVCenter

            text: cells.heading
                  ? "策略组"
                  : cells.entry
                    ? String(cells.entry.name)
                    : ""

            textFormat: Text.PlainText

            color: cells.heading
                   ? cells.ui.mutedColor
                   : cells.ui.textColor

            font.pixelSize: cells.heading
                            ? cells.ui.fontTableHeader
                            : cells.ui.fontTable

            font.weight: cells.heading || cells.selected
                         ? Font.DemiBold
                         : Font.Normal

            elide: Text.ElideRight
        }

        Label {
            Layout.fillWidth: true
            Layout.minimumWidth: 60
            Layout.alignment: Qt.AlignVCenter

            text: cells.heading
                  ? "适用月份"
                  : cells.ui.monthsText(cells.entry)

            textFormat: Text.PlainText

            color: cells.heading
                   ? cells.ui.mutedColor
                   : cells.ui.textColor

            font.pixelSize: cells.heading
                            ? cells.ui.fontTableHeader
                            : cells.ui.fontTable

            font.weight: cells.heading
                         ? Font.DemiBold
                         : Font.Normal

            elide: Text.ElideRight
        }

        Label {
            Layout.preferredWidth: 72
            Layout.alignment: Qt.AlignVCenter

            text: cells.heading
                  ? "时段数"
                  : cells.ui.periodCountText(cells.entry)

            textFormat: Text.PlainText

            color: cells.heading
                   ? cells.ui.mutedColor
                   : cells.ui.textColor

            font.pixelSize: cells.heading
                            ? cells.ui.fontTableHeader
                            : cells.ui.fontTable

            font.weight: cells.heading
                         ? Font.DemiBold
                         : Font.Normal

            horizontalAlignment: Text.AlignRight

            elide: Text.ElideRight
        }
    }

    LgMenu {
        id: provinceMenu

        property string province: ""

        parent: root.contentItem

        implicitWidth: 188

        padding: 5

        palette.window: root.panelColor
        palette.windowText: root.textColor
        palette.text: root.textColor

        background: Rectangle {
            color: root.panelColor

            radius: root.radiusMenuValue

            border.width: 1
            border.color: root.lineColor
        }

        LgMenuItem {
            text: "重命名省份"

            enabled: !!provinceMenu.province
                     && !root.importing

            implicitHeight: 32

            onTriggered: {
                root.renameProvince(
                    provinceMenu.province
                )
            }
        }

        LgMenuItem {
            text: "编辑时段策略"

            enabled: !!provinceMenu.province
                     && !root.importing

            implicitHeight: 32

            onTriggered: {
                root.editProvince(
                    provinceMenu.province
                )
            }
        }

        MenuSeparator {
            contentItem: Rectangle {
                implicitHeight: 1

                color: root.subtleLineColor
            }
        }

        LgMenuItem {
            text: "删除省份"

            enabled: !!provinceMenu.province
                     && !root.importing

            implicitHeight: 32

            palette.text: root.dangerColor
            palette.windowText: root.dangerColor
            palette.buttonText: root.dangerColor

            onTriggered: {
                root.deleteProvince(
                    provinceMenu.province
                )
            }
        }
    }

    LgMenu {
        id: groupMenu

        property string province: ""

        parent: root.contentItem

        implicitWidth: 176

        padding: 5

        palette.window: root.panelColor
        palette.windowText: root.textColor
        palette.text: root.textColor

        background: Rectangle {
            color: root.panelColor

            radius: root.radiusMenuValue

            border.width: 1
            border.color: root.lineColor
        }

        LgMenuItem {
            text: "编辑策略组"

            enabled: !!groupMenu.province
                     && !root.importing

            implicitHeight: 32

            onTriggered: {
                // 原有组行编辑能力仍由所属省份编辑器提供。
                root.editProvince(
                    groupMenu.province
                )
            }
        }
    }

    LgMenu {
        id: importMenu

        parent: root.contentItem

        implicitWidth: 200

        padding: 5

        palette.window: root.panelColor
        palette.windowText: root.textColor
        palette.text: root.textColor

        background: Rectangle {
            color: root.panelColor

            radius: root.radiusMenuValue

            border.width: 1
            border.color: root.lineColor
        }

        LgMenuItem {
            text: "导入内置策略"

            implicitHeight: 32

            enabled: !root.importing

            hoverEnabled: true

            ToolTip.visible: hovered
            ToolTip.delay: 500

            ToolTip.text:
                "从内置数据库导入尚未配置的省份"
                + "(32省分时电价+充放电策略)"

            onTriggered: root.importBuiltin()
        }
    }

    ColumnLayout {
        anchors.fill: parent

        spacing: 0

        // 顶部命令栏
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: root.commandBarHeight

            color: root.panelColor

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 12
                anchors.rightMargin: 12

                spacing: 4

                CommandButton {
                    ui: root

                    text: "策略管理"

                    linkStyle: !root.generatorMode

                    onClicked: root.leaveGenerator()
                }

                CommandButton {
                    ui: root

                    text: "充放策略生成器"

                    linkStyle: root.generatorMode

                    onClicked: root.openGenerator("")
                }

                Rectangle {
                    Layout.preferredWidth: 1
                    Layout.preferredHeight: 20
                    Layout.leftMargin: 4
                    Layout.rightMargin: 4
                    color: root.lineColor
                }

                CommandButton {
                    ui: root

                    text: "新建省份"

                    plusIcon: true

                    enabled: !root.importing

                    onClicked: root.newProvince()
                }

                CommandButton {
                    ui: root

                    text: "编辑省份"

                    enabled: !!root.selectedProvince
                             && !root.importing

                    onClicked: root.editProvince(
                        root.selectedProvince
                    )
                }

                CommandButton {
                    id: moreButton

                    ui: root

                    text: "更多"

                    menuIcon: true
                    menuOpened: provinceMenu.visible

                    enabled: !!root.selectedProvince
                             && !root.importing

                    onClicked: {
                        provinceMenu.province =
                            root.selectedProvince

                        provinceMenu.popup(
                            moreButton,
                            0,
                            moreButton.height + 4
                        )
                    }
                }

                Rectangle {
                    Layout.preferredWidth: 1
                    Layout.preferredHeight: 20

                    Layout.leftMargin: 8
                    Layout.rightMargin: 8

                    color: root.lineColor
                }

                CommandButton {
                    id: importButton

                    ui: root

                    text: "导入"

                    menuIcon: true
                    menuOpened: importMenu.visible

                    enabled: !root.importing

                    onClicked: {
                        importMenu.popup(
                            importButton,
                            0,
                            importButton.height + 4
                        )
                    }
                }

                RowLayout {
                    visible: root.importing

                    Layout.leftMargin: 4
                    Layout.rightMargin: 8

                    spacing: 6

                    BusyIndicator {
                        Layout.preferredWidth: 20
                        Layout.preferredHeight: 20

                        running: root.importing
                    }

                    Label {
                        text: "正在导入..."

                        color: root.mutedColor

                        font.pixelSize: root.fontSmall
                    }
                }

                CommandButton {
                    ui: root

                    text: "导出策略"

                    enabled: !root.importing

                    onClicked: root.exportStrategy()
                }

                Item {
                    Layout.fillWidth: true
                }

                Label {
                    visible: !root.selectedProvince
                             && root.width >= 930
                             && !root.importing

                    text: "选择省份后可编辑、重命名或删除"

                    color: root.tertiaryColor

                    font.pixelSize: root.fontSmall

                    elide: Text.ElideRight

                    Layout.maximumWidth: 240
                    Layout.rightMargin: 6
                }
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                height: 1

                color: root.subtleLineColor
            }
        }

        // 政策说明与实际操作错误分离。
        Rectangle {
            id: policyBar

            Layout.fillWidth: true

            Layout.preferredHeight:
                root.policyBarHeight
                + (root.policyExpanded
                   ? policyDetailsView.implicitHeight + 12
                   : 0)

            color: root.infoBackgroundColor

            ColumnLayout {
                anchors.fill: parent

                spacing: 0

                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: root.policyBarHeight

                    Layout.leftMargin: 18
                    Layout.rightMargin: 12

                    spacing: 10

                    Rectangle {
                        Layout.preferredWidth: 17
                        Layout.preferredHeight: 17

                        radius: 9

                        color: "transparent"

                        border.width: 1.4
                        border.color: root.infoColor

                        Label {
                            anchors.centerIn: parent

                            text: "i"

                            color: root.infoColor

                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                        }
                    }

                    Label {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text:
                            "内置策略仅作配置参考，请根据项目所在地、"
                            + "适用政策和实际电价核对。"

                        color: root.textColor

                        font.pixelSize: root.fontControl

                        elide: Text.ElideRight

                        ToolTip.visible:
                            policyTextHover.hovered && truncated

                        ToolTip.text: text

                        HoverHandler {
                            id: policyTextHover
                        }
                    }

                    CommandButton {
                        ui: root

                        text: root.policyExpanded
                              ? "收起说明"
                              : "查看说明"

                        linkStyle: true

                        onClicked: {
                            root.policyExpanded =
                                !root.policyExpanded
                        }
                    }
                }

                Flickable {
                    id: policyDetailsView

                    visible: root.policyExpanded

                    Layout.fillWidth: true

                    Layout.leftMargin: 45
                    Layout.rightMargin: 20
                    Layout.bottomMargin: 12

                    Layout.preferredHeight: implicitHeight

                    implicitHeight: Math.min(
                        policyDetailsLabel.implicitHeight,
                        Math.max(64, root.height - 470)
                    )

                    contentWidth: width
                    contentHeight: policyDetailsLabel.implicitHeight

                    clip: true

                    boundsBehavior: Flickable.StopAtBounds

                    ScrollBar.vertical: ScrollBar {
                        policy: ScrollBar.AsNeeded
                    }

                    Label {
                        id: policyDetailsLabel

                        width: Math.max(
                            0,
                            policyDetailsView.width - 14
                        )

                        text: "原程序说明（待业务核实）："
                              + root.policyDetails

                        textFormat: Text.PlainText

                        color: root.mutedColor

                        font.pixelSize: root.fontSmall

                        wrapMode: Text.Wrap
                        lineHeight: 1.3
                    }
                }
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                height: 1

                color: root.subtleLineColor
            }
        }

        // 主工作区
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumHeight: 200
            visible: !root.generatorMode

            spacing: 0

            // 左侧地区树
            Rectangle {
                Layout.preferredWidth: root.treePaneWidth
                Layout.minimumWidth: root.treePaneWidth
                Layout.maximumWidth: root.treePaneWidth

                Layout.fillHeight: true

                color: root.subtleColor

                ColumnLayout {
                    anchors.fill: parent

                    spacing: 0

                    RowLayout {
                        Layout.fillWidth: true

                        Layout.leftMargin: 12
                        Layout.rightMargin: 12
                        Layout.topMargin: 12
                        Layout.bottomMargin: 10

                        spacing: 0

                        LgTextField {
                            id: searchField

                            Layout.fillWidth: true

                            Layout.preferredHeight:
                                root.skin.inputHeight ?? 32

                            placeholderText: "搜索地区或策略..."

                            selectByMouse: true

                            leftPadding: 32

                            rightPadding:
                                clearSearchButton.visible
                                ? 30
                                : 10

                            color: root.textColor

                            placeholderTextColor:
                                root.tertiaryColor

                            selectionColor: root.accentColor
                            selectedTextColor: root.onAccentColor

                            font.pixelSize: root.fontControl

                            background: Rectangle {
                                radius: root.radiusSmall

                                color: root.inputColor

                                border.width: searchField.activeFocus
                                              ? 2
                                              : 1

                                border.color: searchField.activeFocus
                                              ? root.focusColor
                                              : root.lineColor
                            }

                            Item {
                                width: 16
                                height: 16

                                anchors.left: parent.left
                                anchors.leftMargin: 10

                                anchors.verticalCenter:
                                    parent.verticalCenter

                                Rectangle {
                                    x: 1
                                    y: 1

                                    width: 10
                                    height: 10

                                    radius: 5

                                    color: "transparent"

                                    border.width: 1.4
                                    border.color: root.mutedColor

                                    antialiasing: true
                                }

                                Rectangle {
                                    x: 9
                                    y: 11

                                    width: 6
                                    height: 1.5

                                    radius: 0.75

                                    rotation: 45

                                    color: root.mutedColor

                                    antialiasing: true
                                }
                            }

                            ToolButton {
                                id: clearSearchButton

                                visible: searchField.text.length > 0

                                width: 24
                                height: 24

                                anchors.right: parent.right
                                anchors.rightMargin: 4

                                anchors.verticalCenter:
                                    parent.verticalCenter

                                hoverEnabled: true

                                Accessible.name: "清空搜索"

                                contentItem: Item {
                                    Rectangle {
                                        anchors.centerIn: parent

                                        width: 11
                                        height: 1.5

                                        radius: 0.75

                                        rotation: 45

                                        color: root.mutedColor

                                        antialiasing: true
                                    }

                                    Rectangle {
                                        anchors.centerIn: parent

                                        width: 11
                                        height: 1.5

                                        radius: 0.75

                                        rotation: -45

                                        color: root.mutedColor

                                        antialiasing: true
                                    }
                                }

                                background: Rectangle {
                                    radius: root.radiusSmall

                                    color: clearSearchButton.down
                                           ? root.pressedColor
                                           : clearSearchButton.hovered
                                             ? root.hoverColor
                                             : "transparent"
                                }

                                onClicked: {
                                    searchField.clear()
                                    searchField.forceActiveFocus()
                                }
                            }

                            onTextChanged: root.applySearch()

                            Keys.onDownPressed: function(event) {
                                if (tree.count > 0) {
                                    tree.forceActiveFocus()

                                    if (tree.currentIndex < 0) {
                                        root.selectTreeIndex(0)
                                    }
                                }

                                event.accepted = true
                            }
                        }
                    }

                    Label {
                        Layout.fillWidth: true

                        Layout.leftMargin: 16
                        Layout.rightMargin: 14
                        Layout.bottomMargin: 6

                        text: "省份/策略组"

                        color: root.tertiaryColor

                        font.pixelSize: root.fontSmall

                        font.weight: Font.DemiBold
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        Layout.bottomMargin: 6

                        ListView {
                            id: tree

                            anchors.fill: parent

                            model: root.treeRows

                            currentIndex: -1

                            clip: true

                            keyNavigationEnabled: true

                            boundsBehavior:
                                Flickable.StopAtBounds

                            highlightMoveDuration: 0

                            ScrollBar.vertical: ScrollBar {
                                policy: ScrollBar.AsNeeded
                            }

                            Keys.onLeftPressed: function(event) {
                                let row = root.currentRow

                                if (!row) {
                                    return
                                }

                                if (row.kind === "group") {
                                    root.selectProvinceRow(
                                        row.province
                                    )
                                } else if (row.expanded
                                           && row.hasChildren) {
                                    root.toggleProvince(
                                        row.province
                                    )
                                }

                                event.accepted = true
                            }

                            Keys.onRightPressed: function(event) {
                                let row = root.currentRow

                                if (!row
                                        || row.kind !== "province"
                                        || !row.hasChildren) {
                                    return
                                }

                                if (!row.expanded) {
                                    root.toggleProvince(
                                        row.province
                                    )
                                } else if (currentIndex + 1 < count) {
                                    root.selectTreeIndex(
                                        currentIndex + 1
                                    )
                                }

                                event.accepted = true
                            }

                            Keys.onReturnPressed: function(event) {
                                if (root.selectedProvince
                                        && !root.importing) {
                                    root.editProvince(
                                        root.selectedProvince
                                    )
                                }

                                event.accepted = true
                            }

                            delegate: Item {
                                id: treeRow

                                required property int index
                                required property var modelData

                                readonly property bool isProvince:
                                    modelData.kind === "province"

                                readonly property bool selected:
                                    tree.currentIndex === index

                                width: tree.width

                                height: isProvince
                                        ? 36
                                        : root.groupRowHeight

                                Rectangle {
                                    anchors.fill: parent

                                    anchors.leftMargin: 6
                                    anchors.rightMargin: 8

                                    anchors.topMargin: 1
                                    anchors.bottomMargin: 1

                                    radius: root.radiusSmall

                                    color: {
                                        if (treeRow.selected) {
                                            return rowMouse.containsMouse
                                                ? root.selectionHoverColor
                                                : root.selectionColor
                                        }

                                        return rowMouse.containsMouse
                                            ? root.hoverColor
                                            : "transparent"
                                    }

                                    border.width:
                                        treeRow.selected
                                        && tree.activeFocus
                                        ? 1
                                        : 0

                                    border.color: root.focusColor

                                    Rectangle {
                                        visible: treeRow.selected

                                        anchors.left: parent.left

                                        anchors.verticalCenter:
                                            parent.verticalCenter

                                        width: 3
                                        height: 18

                                        radius: 1.5

                                        color: root.accentColor
                                    }
                                }

                                MouseArea {
                                    id: rowMouse

                                    anchors.fill: parent

                                    hoverEnabled: true

                                    acceptedButtons:
                                        Qt.LeftButton
                                        | Qt.RightButton

                                    onClicked: function(mouse) {
                                        tree.forceActiveFocus()

                                        root.selectTreeIndex(
                                            treeRow.index
                                        )

                                        if (mouse.button
                                                !== Qt.RightButton) {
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
                                        if (mouse.button
                                                !== Qt.LeftButton
                                                || root.importing) {
                                            return
                                        }

                                        root.selectTreeIndex(
                                            treeRow.index
                                        )

                                        root.editProvince(
                                            treeRow.modelData.province
                                        )
                                    }
                                }

                                RowLayout {
                                    anchors.fill: parent

                                    anchors.leftMargin: 12
                                    anchors.rightMargin: 16

                                    spacing: 5

                                    Item {
                                        Layout.preferredWidth:
                                            treeRow.isProvince
                                            ? 18
                                            : 34

                                        Layout.fillHeight: true

                                        Chevron {
                                            anchors.centerIn: parent

                                            visible:
                                                treeRow.isProvince
                                                && treeRow.modelData
                                                    .hasChildren

                                            stroke: root.mutedColor

                                            expanded:
                                                treeRow.modelData
                                                    .expanded
                                        }

                                        Rectangle {
                                            visible: !treeRow.isProvince

                                            anchors.right: parent.right
                                            anchors.rightMargin: 5

                                            anchors.verticalCenter:
                                                parent.verticalCenter

                                            width: 4
                                            height: 4

                                            radius: 2

                                            color: treeRow.selected
                                                   ? root.accentColor
                                                   : root.tertiaryColor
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
                                                tree.forceActiveFocus()

                                                root.toggleProvince(
                                                    treeRow.modelData
                                                        .province
                                                )
                                            }
                                        }
                                    }

                                    Label {
                                        id: treeName

                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: treeRow.modelData.name
                                        textFormat: Text.PlainText

                                        color: root.textColor

                                        font.pixelSize:
                                            treeRow.isProvince
                                            ? root.fontControl
                                            : root.fontTable

                                        font.weight:
                                            treeRow.isProvince
                                            ? Font.DemiBold
                                            : Font.Normal

                                        elide: Text.ElideRight

                                        ToolTip.visible:
                                            rowMouse.containsMouse
                                            && (truncated
                                                || !treeRow.isProvince)

                                        ToolTip.delay: 500

                                        ToolTip.text:
                                            treeRow.isProvince
                                            ? text
                                            : text
                                              + "\n适用月份："
                                              + root.monthsText(
                                                  treeRow.modelData
                                              )
                                              + "\n时段数："
                                              + root.periodCountText(
                                                  treeRow.modelData
                                              )
                                    }

                                    Label {
                                        visible: treeRow.isProvince

                                        Layout.maximumWidth: 76

                                        text: root.sourceText(treeRow.modelData)

                                        color: root.tertiaryColor

                                        font.pixelSize: root.fontSmall

                                        elide: Text.ElideRight
                                    }
                                }
                            }
                        }

                        ColumnLayout {
                            visible: tree.count === 0

                            anchors.centerIn: parent

                            width: Math.max(0, parent.width - 32)

                            spacing: 8

                            Label {
                                Layout.fillWidth: true

                                text: root.searchText.length > 0
                                      ? "未找到匹配的地区或策略"
                                      : "暂无省份，请新建或导入内置策略"

                                color: root.mutedColor

                                font.pixelSize: root.fontControl

                                wrapMode: Text.Wrap

                                horizontalAlignment:
                                    Text.AlignHCenter
                            }

                            CommandButton {
                                visible: root.searchText.length > 0

                                Layout.alignment: Qt.AlignHCenter

                                ui: root

                                text: "清空搜索"

                                linkStyle: true

                                onClicked: searchField.clear()
                            }
                        }
                    }
                }
            }

            Rectangle {
                Layout.preferredWidth: 1
                Layout.fillHeight: true

                color: root.lineColor
            }

            // 右侧规则区
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true

                Layout.minimumWidth: 340

                color: root.panelColor

                clip: true

                ColumnLayout {
                    visible: !root.selectedProvince

                    anchors.centerIn: parent

                    width: Math.min(
                        360,
                        Math.max(0, parent.width - 48)
                    )

                    spacing: 10

                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter

                        Layout.preferredWidth: 52
                        Layout.preferredHeight: 52

                        Layout.bottomMargin: 6

                        radius: root.radiusNormal

                        color: root.subtleColor

                        Column {
                            anchors.centerIn: parent

                            spacing: 5

                            Repeater {
                                model: 3

                                delegate: Row {
                                    required property int index

                                    spacing: 4

                                    Rectangle {
                                        width: 5
                                        height: 5

                                        radius: 1

                                        color: index === 0
                                               ? root.accentColor
                                               : root.tertiaryColor
                                    }

                                    Rectangle {
                                        width: index === 1 ? 15 : 20
                                        height: 5

                                        radius: 1

                                        color: root.tertiaryColor

                                        opacity: 0.65
                                    }
                                }
                            }
                        }
                    }

                    Label {
                        Layout.fillWidth: true

                        text: "请选择省份"

                        color: root.textColor

                        font.pixelSize: root.fontSection
                        font.weight: Font.DemiBold

                        horizontalAlignment: Text.AlignHCenter
                    }

                    Label {
                        Layout.fillWidth: true

                        text:
                            "在左侧选择地区，查看策略组、适用月份及时段数。"

                        color: root.mutedColor

                        font.pixelSize: root.fontControl

                        wrapMode: Text.Wrap

                        horizontalAlignment: Text.AlignHCenter
                    }
                }

                ColumnLayout {
                    anchors.fill: parent

                    visible: !!root.selectedProvince

                    spacing: 0

                    // 省份概览
                    Item {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 76

                        ColumnLayout {
                            anchors.fill: parent

                            anchors.leftMargin: 22
                            anchors.rightMargin: 22

                            anchors.topMargin: 12
                            anchors.bottomMargin: 10

                            spacing: 5

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 12

                                Label {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: root.selectedProvince
                                    textFormat: Text.PlainText

                                    color: root.textColor

                                    font.pixelSize: root.fontPageTitle
                                    font.weight: Font.DemiBold

                                    elide: Text.ElideRight
                                }

                                Rectangle {
                                    Layout.preferredWidth:
                                        groupCountLabel.implicitWidth + 18

                                    Layout.preferredHeight: 24

                                    radius: root.radiusSmall

                                    color: root.subtleColor

                                    Label {
                                        id: groupCountLabel

                                        anchors.centerIn: parent

                                        text: root.selectedGroups.length
                                              + " 个策略组"

                                        color: root.mutedColor

                                        font.pixelSize: root.fontSmall
                                    }
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 12

                                Label {
                                    text: "来源：" + root.sourceText(currentRow)

                                    color: root.mutedColor

                                    font.pixelSize: root.fontControl
                                }

                                Rectangle {
                                    Layout.preferredWidth: 1
                                    Layout.preferredHeight: 13

                                    color: root.lineColor
                                }

                                Label {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: root.selectedGroups.length > 0
                                          ? "适用月份：见各策略组"
                                          : "适用月份：暂无策略组"

                                    color: root.mutedColor

                                    font.pixelSize: root.fontControl

                                    elide: Text.ElideRight
                                }
                            }
                        }
                    }

                    // 策略组表头
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: root.groupRowHeight

                        color: root.subtleColor

                        GroupCells {
                            anchors.fill: parent

                            anchors.leftMargin: 22
                            anchors.rightMargin: 26

                            ui: root

                            heading: true
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top

                            height: 1

                            color: root.subtleLineColor
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 1

                            color: root.subtleLineColor
                        }
                    }

                    // 策略组列表
                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        Layout.minimumHeight: root.groupRowHeight

                        ListView {
                            id: groupList

                            anchors.fill: parent

                            model: root.selectedGroups

                            currentIndex: root.selectedGroupIndex

                            clip: true

                            boundsBehavior:
                                Flickable.StopAtBounds

                            highlightMoveDuration: 0

                            ScrollBar.vertical: ScrollBar {
                                policy: ScrollBar.AsNeeded
                            }

                            delegate: Rectangle {
                                id: groupRow

                                required property int index
                                required property var modelData

                                readonly property bool selected:
                                    root.selectedGroupIndex === index

                                width: groupList.width
                                height: root.groupRowHeight

                                color: {
                                    if (selected) {
                                        return groupMouse.containsMouse
                                            ? root.selectionHoverColor
                                            : root.selectionColor
                                    }

                                    return groupMouse.containsMouse
                                        ? root.hoverColor
                                        : root.panelColor
                                }

                                Rectangle {
                                    visible: groupRow.selected

                                    anchors.left: parent.left

                                    anchors.verticalCenter:
                                        parent.verticalCenter

                                    width: 3
                                    height: 18

                                    radius: 1.5

                                    color: root.accentColor
                                }

                                GroupCells {
                                    anchors.fill: parent

                                    anchors.leftMargin: 22
                                    anchors.rightMargin: 26

                                    ui: root

                                    entry: groupRow.modelData
                                    selected: groupRow.selected
                                }

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.right: parent.right

                                    anchors.bottom: parent.bottom

                                    anchors.leftMargin: 22
                                    anchors.rightMargin: 20

                                    height: 1

                                    color: root.subtleLineColor
                                }

                                MouseArea {
                                    id: groupMouse

                                    anchors.fill: parent

                                    hoverEnabled: true

                                    acceptedButtons:
                                        Qt.LeftButton
                                        | Qt.RightButton

                                    onClicked: function(mouse) {
                                        let province =
                                            root.selectedProvince

                                        root.selectGroupRow(
                                            province,
                                            groupRow.index
                                        )

                                        if (mouse.button
                                                === Qt.RightButton) {
                                            groupMenu.province =
                                                province

                                            groupMenu.popup()
                                        }
                                    }

                                    onDoubleClicked: function(mouse) {
                                        if (mouse.button
                                                !== Qt.LeftButton
                                                || root.importing) {
                                            return
                                        }

                                        let province =
                                            root.selectedProvince

                                        root.selectGroupRow(
                                            province,
                                            groupRow.index
                                        )

                                        root.editProvince(province)
                                    }
                                }

                                ToolTip.visible:
                                    groupMouse.containsMouse

                                ToolTip.delay: 800

                                ToolTip.text:
                                    String(groupRow.modelData.name)
                                    + "\n适用月份："
                                    + root.monthsText(
                                        groupRow.modelData
                                    )
                                    + "\n时段数："
                                    + root.periodCountText(
                                        groupRow.modelData
                                    )
                            }
                        }

                        Label {
                            visible: groupList.count === 0

                            anchors.centerIn: parent

                            width: Math.max(
                                0,
                                parent.width - 40
                            )

                            text: "暂无策略组，请编辑省份添加策略组"

                            color: root.mutedColor

                            font.pixelSize: root.fontControl

                            wrapMode: Text.Wrap

                            horizontalAlignment: Text.AlignHCenter
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 1

                        color: root.lineColor
                    }

                    // 策略详情
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 166

                        color: root.panelColor

                        ColumnLayout {
                            anchors.fill: parent

                            anchors.leftMargin: 22
                            anchors.rightMargin: 22

                            anchors.topMargin: 9
                            anchors.bottomMargin: 12

                            spacing: 6

                            RowLayout {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 32

                                spacing: 10

                                Label {
                                    text: "策略详情"

                                    color: root.textColor

                                    font.pixelSize: root.fontSection
                                    font.weight: Font.DemiBold
                                }

                                Label {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: root.selectedGroup
                                          ? String(root.selectedGroup.name)
                                          : ""

                                    textFormat: Text.PlainText

                                    color: root.mutedColor

                                    font.pixelSize: root.fontControl

                                    elide: Text.ElideRight
                                }

                                CommandButton {
                                    ui: root

                                    text: "编辑时段策略"

                                    linkStyle: true

                                    enabled: !!root.selectedProvince
                                             && !root.importing

                                    onClicked: root.editProvince(
                                        root.selectedProvince
                                    )
                                }
                            }

                            Label {
                                Layout.fillWidth: true

                                text: "24 小时时段预览"

                                color: root.mutedColor

                                font.pixelSize: root.fontSmall

                                font.weight: Font.DemiBold
                            }

                            // tree 接口不包含具体时段起止时间。
                            // 使用明确的无数据状态，不生成虚构的充放电时间轴。
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: root.timelineHeight

                                radius: root.radiusSmall

                                color: root.subtleColor

                                border.width: 1
                                border.color: root.subtleLineColor

                                Label {
                                    anchors.fill: parent

                                    anchors.leftMargin: 12
                                    anchors.rightMargin: 12

                                    text: {
                                        if (root.selectedGroups.length
                                                === 0) {
                                            return "暂无可预览的策略组"
                                        }

                                        if (!root.selectedGroup) {
                                            return "请选择策略组查看详情"
                                        }

                                        return "当前列表未提供时段起止时间，"
                                            + "请通过编辑时段策略查看。"
                                    }

                                    color: root.mutedColor

                                    font.pixelSize: root.fontControl

                                    horizontalAlignment:
                                        Text.AlignHCenter

                                    verticalAlignment:
                                        Text.AlignVCenter

                                    elide: Text.ElideRight
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                Layout.fillHeight: true

                                spacing: 14

                                Label {
                                    text: "明细表"

                                    color: root.mutedColor

                                    font.pixelSize: root.fontSmall

                                    font.weight: Font.DemiBold
                                }

                                Rectangle {
                                    Layout.preferredWidth: 1
                                    Layout.preferredHeight: 14

                                    color: root.lineColor
                                }

                                Label {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: root.selectedGroup
                                          ? "适用月份："
                                            + root.monthsText(
                                                root.selectedGroup
                                            )
                                          : "未选择策略组"

                                    textFormat: Text.PlainText

                                    color: root.selectedGroup
                                           ? root.textColor
                                           : root.tertiaryColor

                                    font.pixelSize: root.fontTable

                                    elide: Text.ElideRight
                                }

                                Label {
                                    visible: !!root.selectedGroup

                                    text: "时段数："
                                          + root.periodCountText(
                                              root.selectedGroup
                                          )

                                    color: root.textColor

                                    font.pixelSize: root.fontTable
                                }
                            }
                        }
                    }
                }
            }
        }

        // 底部操作栏仅保留选择结果与确认操作。
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: root.actionBarHeight
            visible: !root.generatorMode

            color: root.panelColor

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1

                color: root.lineColor
            }

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 20
                anchors.rightMargin: 18

                spacing: 10

                Label {
                    id: selectionLabel

                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: root.selectionText
                    textFormat: Text.PlainText

                    color: root.selectedProvince
                           ? root.textColor
                           : root.mutedColor

                    font.pixelSize: root.fontControl

                    elide: Text.ElideRight

                    ToolTip.visible:
                        selectionHover.hovered && truncated

                    ToolTip.text: text

                    HoverHandler {
                        id: selectionHover
                    }
                }

                StrategyButton {
                    skin: root.skin

                    Layout.preferredWidth: 88

                    Layout.preferredHeight:
                        root.skin.primaryHeight ?? 36

                    text: "取消"

                    onClicked: root.close()
                }

                StrategyButton {
                    skin: root.skin

                    Layout.preferredWidth: 96

                    Layout.preferredHeight:
                        root.skin.primaryHeight ?? 36

                    text: "确定"

                    kind: "primary"

                    enabled: !root.importing

                    onClicked: root.acceptSelection()
                }
            }
        }

        // --------------------------------------------------------
        // 充放策略生成器：嵌在同一窗口里的第二模式（同一 strategyApi.studio）
        // --------------------------------------------------------

        StrategyStudio {
            id: generatorPanel

            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: root.generatorMode
            bridge: root.api && root.api.studio ? root.api.studio : null
        }
    }

    // 非阻塞操作反馈
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom

        anchors.bottomMargin: root.actionBarHeight + 14

        visible: root.toastMessage.length > 0

        width: Math.min(
            Math.max(0, parent.width - 40),
            toastLabel.implicitWidth + 36
        )

        height: 40

        z: 100

        radius: root.radiusNormal

        color: root.successBackgroundColor

        border.width: 1

        border.color: root.tint(
            root.successColor,
            0.35
        )

        Label {
            id: toastLabel

            anchors.fill: parent

            anchors.leftMargin: 16
            anchors.rightMargin: 16

            text: root.toastMessage
            textFormat: Text.PlainText

            color: root.successColor

            font.pixelSize: root.fontControl
            font.weight: Font.DemiBold

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
        }
    }
}
