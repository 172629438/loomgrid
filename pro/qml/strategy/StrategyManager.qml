pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import ".."
import "../../../qml_kit"
import "manager_parts"

StrategyWindow {
    id: mgr

    readonly property var bridge: app.strategy

    property string selectedProvince: ""
    property int selectedGroup: -1
    // 「策略管理」/「充放策略生成器」两个模式共用同一窗口与同一策略桥。
    property bool generatorMode: false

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
        managerHome.provinceSearchRef.text.trim().toLowerCase()

    readonly property int matchedProvinceCount: {
        const tree = bridge.tree || []
        let count = 0

        for (let i = 0; i < tree.length; ++i) {
            if (matchesProvince(tree[i].name))
                ++count
        }

        return count
    }

    title: mgr.generatorMode ? qsTr("充放策略生成器") : qsTr("充放时段策略管理")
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

    blockEscape: managerHome.moreMenuRef.visible

    // ============================================================
    // 通用视觉组件
    // ============================================================










    // 使用几何线段绘制展开指示器，不依赖字体箭头字形。


    // ============================================================
    // 策略组表格：管理器和省份编辑器共用
    // ============================================================



    // ============================================================
    // 时段表格：保留原编辑器列顺序，预览使用 C7 列顺序
    // ============================================================



    // ============================================================
    // 只读时间轴
    //
    // 仅对模型已经格式化的时间做位置映射。
    // 不在这里执行时段合法性、重叠或月份冲突校验。
    // ============================================================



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
        generatorMode = false
        resetSelection()

        expandedProvinces = []
        managerHome.provinceSearchRef.clear()

        const result = bridge.reload()

        present()

        if (!result.ok)
            report(result)
    }

    // 从生成器模式回到管理界面：重载策略树并自动选中生成器当前省份/策略组。
    function leaveGenerator() {
        generatorMode = false
        const result = bridge.reload()
        if (!result.ok) {
            report(result)
            return
        }
        const studioState = app.strategy.studio.state
        const province = studioState.province || ""
        if (!province)
            return
        const data = findProvince(province)
        if (!data)
            return
        const wanted = studioState.original || studioState.name || ""
        let groupIndex = -1
        for (let i = 0; i < data.groups.length; ++i) {
            if (data.groups[i].name === wanted) {
                groupIndex = i
                break
            }
        }
        if (groupIndex < 0 && data.groups.length)
            groupIndex = 0
        selectNode(province, groupIndex)
    }

    // 从菜单/其他窗口直接进入生成器模式（同一窗口内切换，不新开窗口）。
    function openGenerator(province) {
        openManager()
        generatorMode = true
        // 生成器面板信息密度高：窗口过小时先放大到舒适尺寸（不缩小用户已有的大窗口）。
        if (width < 1240)
            width = 1240
        if (height < 820)
            height = 820
        managerHome.generatorPanelRef.openFor(province || "")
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
            previewError = qsTr("请关闭编辑窗口后查看时段")
            return
        }

        const existing = bridge.draft

        if (existing && existing.pending) {
            previewError = qsTr("当前有未完成的时段编辑")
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
                failure = result.error || qsTr("无法读取策略组时段")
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
            failure = qsTr("无法读取策略组时段：") + String(error)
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
        prompt(qsTr("新建省份"), qsTr("输入省份名称:"), "", function(value) {
            if (value.trim())
                mgr.mutateProvince("add", "", value)
        })
    }

    function renameProvince() {
        if (!selectedProvince) {
            alert(qsTr("提示"), qsTr("请先在左侧树中选中要重命名的省份"))
            return
        }

        if (selectedGroup >= 0) {
            alert(qsTr("提示"), qsTr("请选中省份节点（而非策略组）进行重命名"))
            return
        }

        const oldName = selectedProvince

        prompt(qsTr("重命名省份"), qsTr("输入新名称:"), oldName, function(value) {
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
            qsTr("删除「") + name + qsTr("」及其 ") + count + qsTr(" 个策略组？")
            + "\n\n"
            + qsTr("删除后，引用这些策略的项目可能需要重新配置。"),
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

    ManagerHome {


        id: managerHome
        host: mgr
    }

    // 生成器保存后同步策略管理器的树（同一份 Config）。
    Connections {
        target: app.strategy.studio

        function onSaved(province) {
            if (!mgr.generatorMode)
                app.strategy.reload()
        }
    }

    // ============================================================
    // 二级：省份策略编辑
    // ============================================================

    ProvWindow {
        id: provWin
        host: mgr
        ref_grpWin: grpWin
    }

    // ============================================================
    // 三级：策略组编辑
    // ============================================================

    GroupWindow {
        id: grpWin
        host: mgr
        ref_provWin: provWin
        ref_timeWin: timeWin
    }

    // ============================================================
    // 四级：单个时段编辑
    // ============================================================

    TimeWindow {
        id: timeWin
        host: mgr
        ref_grpWin: grpWin
    }
}
