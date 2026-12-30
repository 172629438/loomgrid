import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../qml_kit"

ApplicationWindow {
    id: dlg

    required property var uiTheme
    required property var api
    required property var controller

    readonly property var t: uiTheme

    property int token: -1
    property bool initialized: false
    property bool geometryRestored: false
    property bool quickMode: false
    property string originalDirectory: ""

    property string messageTitle: ""
    property string messageText: ""

    // 输出目录检查状态。
    property bool pathPending: false
    property bool refreshingPaths: false
    property string pathError: ""

    // 只根据桥实际提供的模型角色计算，不引入新的后端接口。
    property int customCheckedCount: 0
    property int existingFileCount: 0
    property int conflictRowCount: 0
    property var fileIssues: []
    property string modelPathError: ""

    // 由 Main.qml 在真正终止确认流程时清理 PreviewSession。
    signal completed(bool returnedToPreview)

    title: "生成确认清单"

    flags: Qt.Dialog
    modality: Qt.WindowModal

    visible: false

    // 窗口进退场（contentItem 淡入 + 0.985→1 / 淡出）；hideAnimated() 退场后 hide。
    LgWindowFade {
        id: windowFade

        target: dlg.contentItem
        inDuration: 240
        outDuration: 150
    }

    Connections {
        target: windowFade

        function onFinished() {
            if (dlg.visible)
                dlg.hide()
        }
    }

    width: 1160
    height: 760

    minimumWidth: 900
    minimumHeight: 560

    color: t.bg

    palette.window: t.surface
    palette.base: t.surfaceInput
    palette.text: t.textPrimary
    palette.windowText: t.textPrimary
    palette.button: t.surfaceRaised
    palette.buttonText: t.textPrimary
    palette.highlight: t.accent
    palette.highlightedText: t.onAccent
    palette.placeholderText: t.textTertiary

    // ------------------------------------------------------------
    // C6 布局度量
    // ------------------------------------------------------------

    readonly property int pageMargin: width < 980 ? 8 : 16
    readonly property int stepHeight: 38
    readonly property int summaryHeight: 68
    readonly property int directoryHeight: 68
    readonly property int editToolbarHeight: 40
    readonly property int headerHeight: 36
    readonly property int tableRowHeight: 32
    readonly property int selectionBarHeight: 32
    readonly property int actionBarHeight: t.bottomBarHeight   // A5.1：底部操作栏 56 标准 / 48 紧凑

    // 表头与数据行共享同一套列宽。
    // 最小列宽合计：
    // 60 + 120 + 96 + 96 + 112 + 220 + 64 + 100 = 868。
    readonly property int checkWidth: 60
    readonly property int monthWidth: 96
    readonly property int multiplierWidth: 96
    readonly property int billingWidth: 112
    readonly property int highlightWidth: 64
    readonly property int statusWidth: 100

    readonly property int scrollBarReserve: 12

    readonly property int lineWidth: Math.max(
        868,
        Math.floor(table.width) - scrollBarReserve
    )

    readonly property int assetWidth: Math.max(
        120,
        Math.min(
            180,
            120 + Math.floor((lineWidth - 868) * 0.28)
        )
    )

    readonly property int pathWidth: Math.max(
        220,
        lineWidth
        - checkWidth
        - assetWidth
        - monthWidth
        - multiplierWidth
        - billingWidth
        - highlightWidth
        - statusWidth
    )

    readonly property int multiplierStart:
        checkWidth + assetWidth + monthWidth

    readonly property int billingStart:
        multiplierStart + multiplierWidth

    readonly property bool popupOpen:
        messageDialog.visible
        || multDialog.visible
        || billDialog.visible
        || resetDialog.visible
        || folderNameDialog.visible
        || issueDialog.visible
        || folderPicker.visible

    readonly property bool directoryEmpty:
        dirEdit.text.trim().length === 0

    readonly property bool checkingDirectory:
        pathPending || refreshingPaths

    readonly property string directoryProblem: {
        if (!initialized)
            return ""

        if (directoryEmpty)
            return "请输入输出目录"

        if (pathError.length > 0)
            return pathError

        if (!checkingDirectory && modelPathError.length > 0)
            return modelPathError

        return ""
    }

    readonly property bool canGenerate:
        initialized
        && token >= 0
        && api.checkedCount > 0
        && directoryProblem.length === 0
        && !editor.invalid
        && !refreshingPaths

    readonly property bool hasFileIssues:
        fileIssues.length > 0

    readonly property string summaryText: {
        if (!initialized)
            return "正在准备生成清单…"

        if (api.checkedCount === 0)
            return "至少勾选一张图表"

        return "将生成 "
               + api.checkedCount
               + " 张图表，其中 "
               + customCheckedCount
               + " 张使用自定义参数。"
    }

    readonly property string issueSummary: {
        var parts = []

        if (existingFileCount > 0) {
            parts.push(
                "输出目录中已有 "
                + existingFileCount
                + " 个同名文件，继续生成将覆盖这些文件。"
            )
        }

        if (conflictRowCount > 0) {
            parts.push(
                conflictRowCount
                + " 行存在文件名冲突，请检查输出文件名。"
            )
        }

        var result = parts.join("  ")

        if (api.onlyCustom && result.length > 0)
            result = "当前可见行：" + result

        return result
    }

    // ------------------------------------------------------------
    // 会话生命周期
    // ------------------------------------------------------------

    function openFor(tok, payload) {
        if (token >= 0) {
            // 同一时刻只允许一个未答复的确认会话。
            controller.cancelDialog(tok)
            return
        }

        pathRefreshTimer.stop()
        editor.discard()

        token = tok
        initialized = false

        pathPending = false
        refreshingPaths = false
        pathError = ""
        modelPathError = ""

        customCheckedCount = 0
        existingFileCount = 0
        conflictRowCount = 0
        fileIssues = []

        messageTitle = ""
        messageText = ""

        originalDirectory = String(
            payload && payload.output_dir
            ? payload.output_dir
            : ""
        )

        quickMode = !!(payload && payload.quick_mode)

        if (!geometryRestored) {
            api.restoreWindow(dlg)
            geometryRestored = true
        }

        show()
        raise()
        requestActivate()
        windowFade.enter()

        if (!api.start(payload)) {
            // start() 失败的具体错误由 warning 信号显示。
            // 先消耗 token，避免 Runner 一直等待。
            var failedToken = token

            token = -1
            initialized = false

            controller.cancelDialog(failedToken)
            completed(false)

            if (!messageDialog.visible)
                hideAnimated()

            return
        }

        dirEdit.text = api.outputDir

        initialized = true

        scanRows()

        table.currentIndex = table.count > 0 ? 0 : -1
        table.positionViewAtBeginning()
        table.forceActiveFocus()
    }

    function say(title, message) {
        messageTitle = String(title)
        messageText = String(message)

        if (!messageDialog.opened)
            messageDialog.open()
    }

    function flushEditor() {
        return editor.commit()
    }

    function closeChildDialogs() {
        if (folderPicker.visible)
            folderPicker.close()

        if (issueDialog.visible)
            issueDialog.close()

        if (folderNameDialog.visible)
            folderNameDialog.close()

        if (resetDialog.visible)
            resetDialog.close()

        if (billDialog.visible)
            billDialog.close()

        if (multDialog.visible)
            multDialog.close()

        if (messageDialog.visible)
            messageDialog.close()
    }

    // 退场动画结束后再 hide；reduced-motion / 不可见时直接 hide。
    function hideAnimated() {
        if (theme.motionOn && visible)
            windowFade.leave()
        else
            hide()
    }

    function finishWith(answer, back) {
        if (token < 0)
            return

        var currentToken = token

        // 必须先消耗 token，再隐藏窗口和答复。
        // 防止同步关闭事件造成重复 reply。
        token = -1
        initialized = false

        pathRefreshTimer.stop()
        pathPending = false
        refreshingPaths = false

        editor.discard()
        closeChildDialogs()

        api.stop()
        api.saveWindow(dlg)

        hideAnimated()

        completed(back)
        controller.answer(currentToken, answer)
    }

    function acceptGeneration() {
        if (token < 0 || !initialized)
            return

        if (!flushEditor())
            return

        if (api.checkedCount <= 0)
            return

        if (directoryEmpty) {
            dirEdit.forceActiveFocus()
            return
        }

        // 用户可能刚刚修改了目录，300ms 防抖尚未到期。
        // 提交之前必须同步真实输入值。
        api.setOutputDir(dirEdit.text)

        if (pathPending || pathRefreshTimer.running)
            refreshDirectoryNow()

        scanRows()

        if (directoryProblem.length > 0) {
            dirEdit.forceActiveFocus()
            return
        }

        if (!canGenerate || messageDialog.visible)
            return

        // 文件名规则、路径可写性以及最终结果仍由既有桥裁决。
        // 不在 QML 中另造一套输出规则。
        var answer = api.acceptResult()

        if (!answer || !answer.indices) {
            scheduleScan()
            return
        }

        finishWith(answer, false)
    }

    function backToPreview() {
        if (token < 0 || !initialized)
            return

        // 保持原有返回语义：仅由 returnResult() 返回高亮标记。
        editor.discard()

        var answer = api.returnResult()

        finishWith(answer, true)
    }

    function cancelGeneration() {
        editor.discard()

        var currentToken = token

        token = -1
        initialized = false

        pathRefreshTimer.stop()
        pathPending = false
        refreshingPaths = false

        closeChildDialogs()

        api.stop()
        api.saveWindow(dlg)

        hideAnimated()

        if (currentToken >= 0) {
            completed(false)
            controller.cancelDialog(currentToken)
        }
    }

    function beginBatch(field) {
        if (!initialized || !flushEditor())
            return

        if (api.markedCount === 0) {
            say("提示", "请先选中要修改的行")
            return
        }

        if (field === "multiplier") {
            multSpin.value = Math.max(
                multSpin.from,
                Math.min(
                    multSpin.to,
                    Math.round(api.globalMultiplier * 100)
                )
            )

            multDialog.open()
        } else {
            batchBillEdit.text = ""
            billDialog.open()
        }
    }

    function askReset() {
        if (!initialized || !flushEditor())
            return

        if (api.markedCount === 0) {
            say("提示", "请先选中要重置的行")
            return
        }

        resetDialog.open()
    }

    onClosing: function(close) {
        // 隐藏窗口必须放行 Qt 的 Quit 广播。
        // 否则主窗口关闭后，进程可能仍然驻留。
        if (!visible) {
            close.accepted = true
            return
        }

        // ApplicationWindow 复用，不在这里销毁。
        close.accepted = false
        cancelGeneration()
    }

    // ------------------------------------------------------------
    // 输出目录与防抖刷新
    // ------------------------------------------------------------

    function isDirectoryError(text) {
        var value = String(text || "")

        return /目录不可写|输出路径不可写|文件夹不可写|无写入权限|没有写入权限|无法写入目录|无法写入输出目录|输出目录无效|输出路径无效|无法创建输出目录|输出目录不是文件夹|输出目录不是目录/.test(
            value
        )
    }

    function scheduleDirectoryRefresh() {
        if (!initialized)
            return

        pathError = ""
        modelPathError = ""

        // 旧路径的冲突信息不能继续展示为新路径的检查结果。
        existingFileCount = 0
        conflictRowCount = 0
        fileIssues = []

        api.setOutputDir(dirEdit.text)

        if (directoryEmpty) {
            pathRefreshTimer.stop()
            pathPending = false
            return
        }

        pathPending = true
        pathRefreshTimer.restart()
    }

    function refreshDirectoryNow() {
        pathRefreshTimer.stop()
        pathPending = false

        if (!initialized || directoryEmpty)
            return

        refreshingPaths = true
        pathError = ""
        modelPathError = ""

        try {
            api.setOutputDir(dirEdit.text)
            api.refreshPaths()
        } finally {
            refreshingPaths = false
        }

        scanRows()
    }

    function setDirectoryFromPicker(path) {
        if (!initialized || !path || path.length === 0)
            return

        pathRefreshTimer.stop()

        pathError = ""
        modelPathError = ""

        dirEdit.text = path
        api.setOutputDir(path)

        // 浏览成功后沿用原先的立即刷新行为。
        refreshDirectoryNow()
    }

    Timer {
        id: pathRefreshTimer

        interval: 300
        repeat: false

        onTriggered: dlg.refreshDirectoryNow()
    }

    Connections {
        target: dlg.api

        function onWarning(title, message) {
            var detail = String(message || "")
            var combined = String(title || "") + " " + detail

            // 编辑器提交期间收到的同步警告，应保留原始输入。
            if (editor.submitting)
                editor.rejected = true

            if (dlg.isDirectoryError(combined))
                dlg.pathError = detail.length > 0
                                ? detail
                                : String(title)

            dlg.say(title, message)
        }

        function onDirectoryChanged() {
            var value = String(dlg.api.outputDir || "")

            if (dirEdit.text !== value) {
                dirEdit.text = value
                dlg.pathError = ""
                dlg.modelPathError = ""
            }
        }
    }

    Shortcut {
        sequence: "Escape"
        context: Qt.WindowShortcut

        enabled: dlg.visible
                 && !dlg.popupOpen
                 && !editor.editing

        onActivated: dlg.cancelGeneration()
    }

    // ------------------------------------------------------------
    // 模型观察
    //
    // ListView 只创建可视区域的 delegate，不能通过 itemAtIndex()
    // 遍历全表来统计自定义项，也不能用可见 delegate 推断 rid。
    //
    // 这里使用轻量 QtObject 观察现有模型角色，不创建额外可视行。
    // 统计按事件循环合并，避免批量修改时重复全表扫描。
    // ------------------------------------------------------------

    function scheduleScan() {
        if (initialized)
            Qt.callLater(dlg.scanRows)
    }

    function statusIsExisting(status) {
        var value = String(status || "").trim()

        if (value.length === 0)
            return false

        if (/不存在|未存在|不会覆盖|无需覆盖/.test(value))
            return false

        return /已存在|将覆盖|已有同名文件/.test(value)
    }

    function statusIsConflict(status) {
        var value = String(status || "").trim()

        if (value.length === 0 || statusIsExisting(value))
            return false

        if (/无冲突|不存在冲突|未冲突/.test(value))
            return false

        return /文件名冲突|路径冲突|输出冲突|文件名重复|输出文件重复|重名|同名冲突|^冲突$/.test(
            value
        )
    }

    function scanRows() {
        if (!initialized || token < 0)
            return

        var customCount = 0
        var existingCount = 0
        var conflictCount = 0
        var issues = []
        var seenFiles = Object.create(null)
        var discoveredPathError = ""

        for (var i = 0; i < rowObservers.count; ++i) {
            var row = rowObservers.objectAt(i)

            if (!row || !row.included)
                continue

            if (row.customMult || row.customBill)
                ++customCount

            if (checkingDirectory || directoryEmpty)
                continue

            var status = String(row.statusText || "").trim()

            if (status.length === 0)
                continue

            if (discoveredPathError.length === 0
                    && isDirectoryError(status)) {
                discoveredPathError = status
            }

            var existing = statusIsExisting(status)
            var conflict = statusIsConflict(status)

            if (!existing && !conflict)
                continue

            var preview = String(row.previewPath || "")

            if (existing) {
                // 同一个预览路径只计一次文件数。
                var key = preview.length > 0
                          ? "path:" + preview
                          : "row:" + row.rid

                if (!seenFiles[key]) {
                    seenFiles[key] = true
                    ++existingCount
                }
            }

            if (conflict)
                ++conflictCount

            issues.push({
                "rowIndex": i,
                "rid": row.rid,
                "path": preview,
                "asset": row.assetText,
                "month": row.monthText,
                "status": status,
                "existing": existing,
                "conflict": conflict
            })
        }

        customCheckedCount = customCount
        existingFileCount = existingCount
        conflictRowCount = conflictCount
        fileIssues = issues

        if (!checkingDirectory)
            modelPathError = discoveredPathError
    }

    Instantiator {
        id: rowObservers

        model: dlg.api

        delegate: QtObject {
            required property int rid

            required property string assetText
            required property string monthText

            required property bool included
            required property bool customMult
            required property bool customBill

            required property string previewPath
            required property string statusText

            onIncludedChanged: dlg.scheduleScan()
            onCustomMultChanged: dlg.scheduleScan()
            onCustomBillChanged: dlg.scheduleScan()
            onPreviewPathChanged: dlg.scheduleScan()
            onStatusTextChanged: dlg.scheduleScan()
            onAssetTextChanged: dlg.scheduleScan()
            onMonthTextChanged: dlg.scheduleScan()
        }

        onObjectAdded: dlg.scheduleScan()
        onObjectRemoved: dlg.scheduleScan()
        onCountChanged: dlg.scheduleScan()
    }

    // ------------------------------------------------------------
    // 行选择与生成勾选
    // ------------------------------------------------------------

    function focusTableRow(index) {
        if (index < 0 || index >= table.count)
            return

        table.currentIndex = index
        table.forceActiveFocus()
    }

    function pickRow(index, rid, modifiers) {
        if (!initialized || !flushEditor())
            return

        focusTableRow(index)

        api.pick(
            rid,
            Boolean(modifiers & Qt.ControlModifier),
            Boolean(modifiers & Qt.ShiftModifier)
        )
    }

    function toggleCurrentCheck() {
        if (!initialized || !flushEditor())
            return

        var index = table.currentIndex

        if (index < 0 || index >= rowObservers.count)
            return

        var row = rowObservers.objectAt(index)

        if (!row)
            return

        api.setChecked(row.rid, !row.included)
    }

    function markAllVisibleRows() {
        if (!initialized || !flushEditor())
            return

        if (rowObservers.count === 0)
            return

        // 先快照 rid，避免选择信号导致模型变化时继续访问旧对象。
        var ids = []

        for (var i = 0; i < rowObservers.count; ++i) {
            var row = rowObservers.objectAt(i)

            if (row)
                ids.push(row.rid)
        }

        if (ids.length === 0)
            return

        api.pick(ids[0], false, false)

        if (ids.length > 1) {
            if (api.onlyCustom) {
                // 过滤时逐个追加可见 rid，避免选中隐藏行。
                for (var j = 1; j < ids.length; ++j)
                    api.pick(ids[j], true, false)
            } else {
                // 未过滤时复用后端已有的 Shift 范围选择。
                api.pick(ids[ids.length - 1], false, true)
            }
        }

        focusTableRow(0)
    }

    function changeCheckRange(action) {
        if (!initialized || !flushEditor())
            return

        // 保持既有行为：这些操作作用于全部行，包括过滤隐藏行。
        if (action === "all")
            api.selectAll()
        else if (action === "none")
            api.deselectAll()
        else if (action === "invert")
            api.invert()

        table.forceActiveFocus()
    }

    function setCustomFilter(value) {
        if (!initialized || !flushEditor())
            return

        api.setOnlyCustom(value)

        table.currentIndex = table.count > 0 ? 0 : -1
        table.positionViewAtBeginning()
        table.forceActiveFocus()

        scheduleScan()
    }

    function locateIssue(rid) {
        if (!flushEditor())
            return

        for (var i = 0; i < rowObservers.count; ++i) {
            var row = rowObservers.objectAt(i)

            if (row && row.rid === rid) {
                table.currentIndex = i

                table.positionViewAtIndex(
                    i,
                    ListView.Center
                )

                table.forceActiveFocus()
                return
            }
        }
    }

    // ------------------------------------------------------------
    // 公共视觉组件
    // ------------------------------------------------------------

    component CaptionText: Text {
        color: dlg.t.textSecondary

        font.pixelSize: dlg.t.fCaption

        textFormat: Text.PlainText
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    component BodyText: Text {
        color: dlg.t.textPrimary

        font.pixelSize: dlg.t.fBody

        textFormat: Text.PlainText
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    component VerticalRule: Rectangle {
        implicitWidth: 1
        implicitHeight: 20

        color: dlg.t.borderSubtle
    }

    component HeaderCell: Text {
        height: dlg.headerHeight

        color: dlg.t.textSecondary

        font.pixelSize: dlg.t.fTableHeader
        font.weight: Font.DemiBold

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        leftPadding: 6
        rightPadding: 6

        textFormat: Text.PlainText
        elide: Text.ElideRight
    }

    component ValueCell: Text {
        height: dlg.tableRowHeight

        color: dlg.t.textPrimary

        font.pixelSize: dlg.t.fTable

        leftPadding: 6
        rightPadding: 6

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        textFormat: Text.PlainText
        elide: Text.ElideRight
    }

    component NumericCell: Item {
        id: numeric

        required property string valueText
        required property bool custom
        required property string tip

        property bool invalid: false

        height: dlg.tableRowHeight

        Rectangle {
            anchors.fill: parent
            anchors.margins: 2

            radius: dlg.t.radiusCtl

            color: numeric.invalid
                   ? dlg.t.dangerBg
                   : numeric.custom
                     ? dlg.t.selection
                     : numberHover.hovered
                       ? dlg.t.surfaceHover
                       : dlg.t.transparent

            border.width: numeric.invalid ? 1 : 0
            border.color: dlg.t.danger
        }

        ValueCell {
            anchors.fill: parent

            text: numeric.valueText.length > 0
                  ? numeric.valueText
                  : "—"

            color: numeric.invalid
                   ? dlg.t.danger
                   : numeric.custom
                     ? dlg.t.accent
                     : dlg.t.textPrimary

            font.weight: numeric.custom
                         ? Font.DemiBold
                         : Font.Normal

            horizontalAlignment: Text.AlignRight
            rightPadding: 10
        }

        HoverHandler {
            id: numberHover
        }

        ToolTip.visible: numberHover.hovered && !editor.editing

        ToolTip.text: numeric.custom
                      ? numeric.tip + " · 双击编辑"
                      : "双击编辑"

        ToolTip.delay: 450
    }

    component FormField: LgTextField {
        id: field

        implicitHeight: dlg.t.inputHeight

        color: dlg.t.textPrimary
        placeholderTextColor: dlg.t.textTertiary

        font.pixelSize: dlg.t.fControl

        selectByMouse: true

        leftPadding: 10
        rightPadding: 10

        selectionColor: dlg.t.accent
        selectedTextColor: dlg.t.onAccent

        background: Rectangle {
            color: dlg.t.surfaceInput

            radius: dlg.t.radiusCtl

            border.width: field.activeFocus ? 2 : 1

            border.color: field.activeFocus
                          ? dlg.t.focus
                          : dlg.t.border
        }
    }

    component ConfirmPopup: Dialog {
        id: popup
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        parent: Overlay.overlay
        anchors.centerIn: parent

        width: Math.min(430, dlg.width - 64)

        modal: true
        focus: true

        closePolicy: Popup.CloseOnEscape

        padding: 20
        topPadding: 12

        background: Rectangle {
            color: dlg.t.surfaceRaised

            radius: dlg.t.radiusPanel

            border.width: 1
            border.color: dlg.t.border
        }

        header: Item {
            implicitHeight: 52

            Text {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                anchors.leftMargin: 20
                anchors.rightMargin: 20
                anchors.bottomMargin: 6

                text: popup.title

                color: dlg.t.textPrimary

                font.pixelSize: dlg.t.fDialogTitle
                font.weight: Font.DemiBold

                textFormat: Text.PlainText
                elide: Text.ElideRight
            }
        }
    }

    // ------------------------------------------------------------
    // 主布局
    // ------------------------------------------------------------

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // --------------------------------------------------------
        // 1. 工作流步骤
        // --------------------------------------------------------

        Rectangle {
            Layout.fillWidth: true

            Layout.preferredHeight: dlg.stepHeight
            Layout.minimumHeight: dlg.stepHeight
            Layout.maximumHeight: dlg.stepHeight

            color: dlg.t.surface

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: dlg.pageMargin
                anchors.rightMargin: dlg.pageMargin

                spacing: 0

                Repeater {
                    model: [
                        "字段映射",
                        "曲线预览",
                        "生成确认",
                        "生成"
                    ]

                    delegate: Item {
                        id: stepItem

                        required property int index
                        required property string modelData

                        readonly property bool current: index === 2
                        readonly property bool passed: index < 2

                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.preferredWidth: 1

                        RowLayout {
                            anchors.centerIn: parent
                            spacing: 8

                            Rectangle {
                                Layout.preferredWidth: 21
                                Layout.preferredHeight: 21

                                radius: 11

                                color: stepItem.current
                                       ? dlg.t.accent
                                       : stepItem.passed
                                         ? dlg.t.selection
                                         : dlg.t.surfaceSubtle

                                border.width: stepItem.current ? 0 : 1

                                border.color: stepItem.passed
                                              ? dlg.t.borderStrong
                                              : dlg.t.border

                                Text {
                                    anchors.centerIn: parent

                                    text: stepItem.index + 1

                                    color: stepItem.current
                                           ? dlg.t.onAccent
                                           : stepItem.passed
                                             ? dlg.t.accent
                                             : dlg.t.textTertiary

                                    font.pixelSize: dlg.t.fCaption
                                    font.weight: Font.DemiBold
                                }
                            }

                            Text {
                                text: stepItem.modelData

                                color: stepItem.current
                                       ? dlg.t.accent
                                       : stepItem.passed
                                         ? dlg.t.textSecondary
                                         : dlg.t.textTertiary

                                font.pixelSize: dlg.t.fBody
                                font.weight: stepItem.current
                                             ? Font.DemiBold
                                             : Font.Normal
                            }
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            anchors.leftMargin: 12
                            anchors.rightMargin: 12

                            height: 2

                            visible: stepItem.current

                            color: dlg.t.accent
                        }
                    }
                }
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                height: 1
                color: dlg.t.borderSubtle
            }
        }

        // --------------------------------------------------------
        // 2. 确认摘要
        // --------------------------------------------------------

        Item {
            Layout.fillWidth: true

            Layout.preferredHeight: dlg.summaryHeight
            Layout.minimumHeight: dlg.summaryHeight
            Layout.maximumHeight: dlg.summaryHeight

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: dlg.pageMargin
                anchors.rightMargin: dlg.pageMargin

                spacing: 16

                ColumnLayout {
                    Layout.fillWidth: true

                    spacing: 4

                    Text {
                        text: "确认生成"

                        color: dlg.t.textPrimary

                        font.pixelSize: dlg.t.fDialogTitle
                        font.weight: Font.DemiBold
                    }

                    Text {
                        Layout.fillWidth: true

                        text: dlg.summaryText

                        color: dlg.initialized
                               && dlg.api.checkedCount === 0
                               ? dlg.t.warn
                               : dlg.t.textSecondary

                        font.pixelSize: dlg.t.fBody

                        textFormat: Text.PlainText
                        elide: Text.ElideRight
                    }
                }

                Rectangle {
                    Layout.preferredWidth: checkedSummary.implicitWidth + 24
                    Layout.preferredHeight: 32

                    radius: dlg.t.radiusCtl

                    color: dlg.api.checkedCount > 0
                           ? dlg.t.selection
                           : dlg.t.surfaceSubtle

                    Text {
                        id: checkedSummary

                        anchors.centerIn: parent

                        text: "已勾选 "
                              + dlg.api.checkedCount
                              + " / "
                              + dlg.api.totalCount
                              + " 张"

                        color: dlg.api.checkedCount > 0
                               ? dlg.t.accent
                               : dlg.t.textSecondary

                        font.pixelSize: dlg.t.fBodyStrong
                        font.weight: Font.DemiBold
                    }
                }
            }
        }

        // --------------------------------------------------------
        // 3. 输出目录
        //
        // 唯一的目录展示与编辑入口，底部不再重复显示路径。
        // --------------------------------------------------------

        Rectangle {
            Layout.fillWidth: true

            Layout.leftMargin: dlg.pageMargin
            Layout.rightMargin: dlg.pageMargin

            Layout.preferredHeight: dlg.directoryHeight
            Layout.minimumHeight: dlg.directoryHeight
            Layout.maximumHeight: dlg.directoryHeight

            color: dlg.t.surface

            radius: dlg.t.radiusWork

            border.width: 1
            border.color: dlg.t.borderSubtle

            ColumnLayout {
                anchors.fill: parent

                anchors.leftMargin: 12
                anchors.rightMargin: 12
                anchors.topMargin: 7
                anchors.bottomMargin: 6

                spacing: 3

                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 32

                    spacing: 8

                    Text {
                        id: directoryLabel

                        text: "输出目录："

                        color: dlg.directoryProblem.length > 0
                               ? dlg.t.danger
                               : dlg.t.textSecondary

                        font.pixelSize: dlg.t.fBodyStrong
                        font.weight: Font.DemiBold
                    }

                    FormField {
                        id: dirEdit

                        Layout.fillWidth: true
                        Layout.minimumWidth: 100
                        Layout.preferredHeight: 32

                        enabled: dlg.initialized

                        placeholderText: "请输入输出目录"

                        Accessible.name: "输出目录"

                        background: Rectangle {
                            color: dlg.directoryProblem.length > 0
                                   ? dlg.t.dangerBg
                                   : dlg.t.surfaceInput

                            radius: dlg.t.radiusCtl

                            border.width: dirEdit.activeFocus
                                          || dlg.directoryProblem.length > 0
                                          ? 2
                                          : 1

                            border.color: dlg.directoryProblem.length > 0
                                          ? dlg.t.danger
                                          : dirEdit.activeFocus
                                            ? dlg.t.focus
                                            : dlg.t.border
                        }

                        onTextEdited: dlg.scheduleDirectoryRefresh()

                        onAccepted: {
                            if (dlg.initialized)
                                dlg.refreshDirectoryNow()
                        }

                        HoverHandler {
                            id: directoryHover
                        }

                        ToolTip.visible: directoryHover.hovered
                                         && !dirEdit.activeFocus
                                         && dirEdit.text.length > 0

                        ToolTip.text: dirEdit.text
                        ToolTip.delay: 500
                    }

                    LgButton {
                        text: "浏览"

                        enabled: dlg.initialized

                        onClicked: {
                            if (!dlg.flushEditor())
                                return

                            folderPicker.currentFolder =
                                dlg.api.folderUrl(dirEdit.text)

                            folderPicker.open()
                        }
                    }

                    LgButton {
                        text: "新建文件夹"
                        variant: "ghost"

                        enabled: dlg.initialized
                                 && !dlg.directoryEmpty

                        onClicked: {
                            if (!dlg.flushEditor())
                                return

                            dlg.api.setOutputDir(dirEdit.text)

                            folderNameEdit.text = "子目录"
                            folderNameDialog.open()
                        }
                    }

                    LgButton {
                        text: "打开文件夹"
                        variant: "ghost"

                        enabled: dlg.initialized
                                 && !dlg.directoryEmpty

                        onClicked: {
                            if (!dlg.flushEditor())
                                return

                            dlg.api.setOutputDir(dirEdit.text)
                            dlg.api.openCurrentDir()
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    Layout.leftMargin: directoryLabel.implicitWidth + 8

                    spacing: 12

                    CaptionText {
                        id: directoryHint

                        Layout.fillWidth: true

                        text: {
                            if (dlg.directoryProblem.length > 0)
                                return dlg.directoryProblem

                            if (dlg.checkingDirectory)
                                return "正在检查输出目录…"

                            if (dlg.api.classify)
                                return "将按表号创建子文件夹"

                            return "生成文件将保存到所选输出目录"
                        }

                        color: dlg.directoryProblem.length > 0
                               ? dlg.t.danger
                               : dlg.checkingDirectory
                                 ? dlg.t.accent
                                 : dlg.t.textTertiary

                        HoverHandler {
                            id: directoryHintHover
                        }

                        ToolTip.visible: directoryHintHover.hovered
                                         && truncated

                        ToolTip.text: text
                        ToolTip.delay: 400
                    }

                    CaptionText {
                        id: backendStats

                        Layout.maximumWidth: Math.max(
                            180,
                            dlg.width * 0.42
                        )

                        visible: !dlg.checkingDirectory
                                 && dlg.api.statsText.length > 0

                        text: dlg.api.statsText

                        color: dlg.t.textSecondary

                        HoverHandler {
                            id: backendStatsHover
                        }

                        ToolTip.visible: backendStatsHover.hovered
                                         && truncated

                        ToolTip.text: text
                        ToolTip.delay: 400
                    }
                }
            }
        }

        // --------------------------------------------------------
        // 4. 覆盖及文件名冲突提示
        //
        // 当前桥没有独立的冲突查询接口，因此只呈现现有
        // statusText 明确报告的文件状态。
        // --------------------------------------------------------

        Rectangle {
            Layout.fillWidth: true

            Layout.leftMargin: dlg.pageMargin
            Layout.rightMargin: dlg.pageMargin
            Layout.topMargin: visible ? 8 : 0

            Layout.preferredHeight: 40
            Layout.minimumHeight: 40
            Layout.maximumHeight: 40

            visible: dlg.initialized
                     && !dlg.checkingDirectory
                     && dlg.hasFileIssues

            radius: dlg.t.radiusCtl

            color: dlg.conflictRowCount > 0
                   ? dlg.t.dangerBg
                   : dlg.t.warnBg

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 12
                anchors.rightMargin: 8

                spacing: 10

                Rectangle {
                    Layout.preferredWidth: 3
                    Layout.preferredHeight: 20

                    radius: 1

                    color: dlg.conflictRowCount > 0
                           ? dlg.t.danger
                           : dlg.t.warn
                }

                Text {
                    id: issueText

                    Layout.fillWidth: true

                    text: dlg.issueSummary

                    color: dlg.conflictRowCount > 0
                           ? dlg.t.danger
                           : dlg.t.warn

                    font.pixelSize: dlg.t.fBody

                    textFormat: Text.PlainText
                    elide: Text.ElideRight

                    HoverHandler {
                        id: issueTextHover
                    }

                    ToolTip.visible: issueTextHover.hovered
                                     && issueText.truncated

                    ToolTip.text: issueText.text
                    ToolTip.delay: 350
                }

                LgButton {
                    text: "查看文件"
                    variant: "ghost"

                    onClicked: {
                        if (!dlg.flushEditor())
                            return

                        dlg.scanRows()

                        if (dlg.fileIssues.length > 0)
                            issueDialog.open()
                    }
                }
            }
        }

        // --------------------------------------------------------
        // 5. 单排批量编辑工具条
        //
        // 左侧：改变实际生成范围。
        // 中间：修改 marked 行，不改变 included。
        // 右侧：视图过滤，不改变生成范围。
        // --------------------------------------------------------

        Rectangle {
            Layout.fillWidth: true

            Layout.leftMargin: dlg.pageMargin
            Layout.rightMargin: dlg.pageMargin
            Layout.topMargin: 8

            Layout.preferredHeight: dlg.editToolbarHeight
            Layout.minimumHeight: dlg.editToolbarHeight
            Layout.maximumHeight: dlg.editToolbarHeight

            color: dlg.t.surface

            border.width: 1
            border.color: dlg.t.borderSubtle

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 8
                anchors.rightMargin: 10

                spacing: dlg.width < 1000 ? 3 : 6

                CaptionText {
                    visible: dlg.width >= 1010

                    text: "生成勾选"

                    color: dlg.t.textSecondary
                    font.weight: Font.DemiBold
                }

                LgButton {
                    text: "全选"
                    variant: "ghost"

                    enabled: dlg.initialized
                             && dlg.api.totalCount > 0
                             && !editor.invalid

                    ToolTip.visible: hovered
                    ToolTip.text: "勾选全部图表，包括过滤隐藏的行"
                    ToolTip.delay: 500

                    onClicked: dlg.changeCheckRange("all")
                }

                LgButton {
                    text: "全不选"
                    variant: "ghost"

                    enabled: dlg.initialized
                             && dlg.api.totalCount > 0
                             && !editor.invalid

                    ToolTip.visible: hovered
                    ToolTip.text: "取消全部生成勾选，包括过滤隐藏的行"
                    ToolTip.delay: 500

                    onClicked: dlg.changeCheckRange("none")
                }

                LgButton {
                    text: "反选"
                    variant: "ghost"

                    enabled: dlg.initialized
                             && dlg.api.totalCount > 0
                             && !editor.invalid

                    ToolTip.visible: hovered
                    ToolTip.text: "反转全部图表的生成勾选"
                    ToolTip.delay: 500

                    onClicked: dlg.changeCheckRange("invert")
                }

                VerticalRule {
                    Layout.leftMargin: 4
                    Layout.rightMargin: 4
                }

                CaptionText {
                    visible: dlg.width >= 1040

                    text: "批量修改"

                    color: dlg.t.textSecondary
                    font.weight: Font.DemiBold
                }

                LgButton {
                    text: "倍率…"
                    variant: "ghost"

                    enabled: dlg.initialized && !editor.invalid

                    ToolTip.visible: hovered
                    ToolTip.text: "修改已选中行的倍率"
                    ToolTip.delay: 500

                    onClicked: dlg.beginBatch("multiplier")
                }

                LgButton {
                    text: "容量…"
                    variant: "ghost"

                    enabled: dlg.initialized && !editor.invalid

                    ToolTip.visible: hovered
                    ToolTip.text: "修改已选中行的容量线"
                    ToolTip.delay: 500

                    onClicked: dlg.beginBatch("billing")
                }

                LgButton {
                    text: "重置自定义"
                    variant: "ghost"

                    enabled: dlg.initialized && !editor.invalid

                    ToolTip.visible: hovered
                    ToolTip.text: "清除已选中行的自定义倍率和容量"
                    ToolTip.delay: 500

                    onClicked: dlg.askReset()
                }

                Item {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                }

                VerticalRule {
                    visible: dlg.width >= 1000

                    Layout.leftMargin: 4
                    Layout.rightMargin: 4
                }

                LgCheck {
                    id: customFilter

                    text: "仅显示自定义项"

                    checked: dlg.api.onlyCustom

                    enabled: dlg.initialized && !editor.invalid

                    font.pixelSize: dlg.t.fControl

                    spacing: 6
                    leftPadding: 0
                    rightPadding: 0

                    palette.windowText: dlg.t.textPrimary
                    palette.text: dlg.t.textPrimary

                    ToolTip.visible: hovered
                    ToolTip.text: "只改变表格显示，不改变生成勾选"
                    ToolTip.delay: 500

                    onToggled: dlg.setCustomFilter(checked)
                }
            }
        }

        // --------------------------------------------------------
        // 6. 八列输出表格
        // --------------------------------------------------------

        Rectangle {
            id: tableFrame

            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.leftMargin: dlg.pageMargin
            Layout.rightMargin: dlg.pageMargin

            Layout.minimumHeight: 150

            color: dlg.t.surface

            border.width: 1
            border.color: dlg.t.borderSubtle

            clip: true

            // 固定表头。
            Rectangle {
                id: tableHeader

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                anchors.leftMargin: 1
                anchors.rightMargin: 1
                anchors.topMargin: 1

                height: dlg.headerHeight

                color: dlg.t.surfaceSubtle

                Row {
                    width: dlg.lineWidth
                    height: parent.height

                    spacing: 0

                    HeaderCell {
                        width: dlg.checkWidth

                        text: "选择"

                        HoverHandler {
                            id: checkHeaderHover
                        }

                        ToolTip.visible: checkHeaderHover.hovered
                        ToolTip.text: "勾选需要生成的图表"
                        ToolTip.delay: 400
                    }

                    HeaderCell {
                        width: dlg.assetWidth

                        text: "表号"

                        horizontalAlignment: Text.AlignLeft
                        leftPadding: 10
                    }

                    HeaderCell {
                        width: dlg.monthWidth

                        text: "月份"
                    }

                    HeaderCell {
                        width: dlg.multiplierWidth

                        text: "倍率"

                        horizontalAlignment: Text.AlignRight
                        rightPadding: 10
                    }

                    HeaderCell {
                        width: dlg.billingWidth

                        text: "容量线"

                        horizontalAlignment: Text.AlignRight
                        rightPadding: 10
                    }

                    HeaderCell {
                        width: dlg.pathWidth

                        text: "文件名预览"

                        horizontalAlignment: Text.AlignLeft
                        leftPadding: 10
                    }

                    HeaderCell {
                        width: dlg.highlightWidth

                        text: "高亮"
                    }

                    HeaderCell {
                        width: dlg.statusWidth

                        text: "状态"
                    }
                }

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom

                    height: 1
                    color: dlg.t.borderSubtle
                }
            }

            ListView {
                id: table

                anchors.left: parent.left
                anchors.right: parent.right

                anchors.top: tableHeader.bottom
                anchors.bottom: parent.bottom

                anchors.leftMargin: 1
                anchors.rightMargin: 1
                anchors.bottomMargin: 1

                clip: true

                model: dlg.api

                spacing: 0

                focus: true
                activeFocusOnTab: true

                keyNavigationEnabled: true
                keyNavigationWraps: false

                highlightMoveDuration: 0
                highlightResizeDuration: 0

                boundsBehavior: Flickable.StopAtBounds

                interactive: !editor.invalid

                ScrollBar.vertical: ScrollBar {
                    width: dlg.scrollBarReserve

                    policy: ScrollBar.AsNeeded

                    enabled: !editor.invalid
                }

                Keys.onPressed: function(event) {
                    if (!dlg.initialized
                            || dlg.popupOpen
                            || editor.editing) {
                        return
                    }

                    if (event.key === Qt.Key_Space) {
                        event.accepted = true

                        if (!event.isAutoRepeat)
                            dlg.toggleCurrentCheck()

                        return
                    }

                    if (event.key === Qt.Key_A
                            && (event.modifiers & Qt.ControlModifier)) {
                        event.accepted = true

                        if (!event.isAutoRepeat)
                            dlg.markAllVisibleRows()

                        return
                    }
                }

                onCountChanged: {
                    if (count === 0) {
                        currentIndex = -1
                    } else if (currentIndex < 0) {
                        currentIndex = 0
                    } else if (currentIndex >= count) {
                        currentIndex = count - 1
                    }

                    dlg.scheduleScan()
                }

                onMovementStarted: {
                    if (editor.editing)
                        dlg.flushEditor()
                }

                onContentYChanged: {
                    if (!editor.editing || editor.submitting)
                        return

                    if (editor.invalid)
                        Qt.callLater(editor.refocus)
                    else
                        editor.commit()
                }

                onWidthChanged: {
                    if (editor.editing && !editor.invalid)
                        editor.commit()
                }

                delegate: Rectangle {
                    id: rowItem

                    required property int index
                    required property int rid

                    required property string assetText
                    required property string monthText

                    required property string multText
                    required property string billText

                    required property bool customMult
                    required property bool customBill

                    required property string previewPath
                    required property string statusText

                    required property bool included
                    required property bool lit
                    required property bool marked

                    readonly property bool custom:
                        customMult || customBill

                    readonly property bool current:
                        table.currentIndex === index

                    readonly property bool existing:
                        dlg.statusIsExisting(statusText)

                    readonly property bool conflict:
                        dlg.statusIsConflict(statusText)

                    readonly property bool hasBackendStatus:
                        statusText.trim().length > 0

                    readonly property bool cellError:
                        editor.editing
                        && editor.editingIdx === rid
                        && editor.invalid

                    readonly property bool ordinaryStatus:
                        statusText === "就绪"
                        || statusText === "正常"
                        || statusText === "自定义"
                        || statusText === "未勾选"

                    width: dlg.lineWidth
                    height: dlg.tableRowHeight

                    color: marked
                           ? rowMouse.containsMouse
                             ? dlg.t.selectionHover
                             : dlg.t.selection
                           : rowMouse.containsMouse
                             ? dlg.t.surfaceHover
                             : dlg.t.surface

                    // 当前键盘行与 marked 选择是两个独立概念。
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 1

                        visible: rowItem.current
                                 && table.activeFocus
                                 && !editor.editing

                        color: dlg.t.transparent

                        border.width: 1
                        border.color: dlg.t.focus

                        radius: dlg.t.radiusCtl
                    }

                    Rectangle {
                        anchors.left: parent.left
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom

                        anchors.topMargin: 4
                        anchors.bottomMargin: 4

                        width: 3

                        visible: rowItem.marked

                        color: dlg.t.accent
                        radius: 1
                    }

                    // 放在单元格控件下方。
                    // CheckBox 自行处理事件，不触发行的 pick()。
                    MouseArea {
                        id: rowMouse

                        anchors.fill: parent

                        hoverEnabled: true

                        acceptedButtons: Qt.LeftButton

                        onClicked: function(mouse) {
                            dlg.pickRow(
                                rowItem.index,
                                rowItem.rid,
                                mouse.modifiers
                            )
                        }

                        onDoubleClicked: function(mouse) {
                            if (!dlg.initialized)
                                return

                            if (mouse.x >= dlg.multiplierStart
                                    && mouse.x < dlg.billingStart) {
                                editor.begin(
                                    rowItem,
                                    multiplierCell,
                                    "multiplier",
                                    rowItem.multText
                                )
                            } else if (
                                mouse.x >= dlg.billingStart
                                && mouse.x < dlg.billingStart
                                             + dlg.billingWidth
                            ) {
                                editor.begin(
                                    rowItem,
                                    billingCell,
                                    "billing",
                                    rowItem.billText
                                )
                            }
                        }
                    }

                    Row {
                        anchors.fill: parent

                        spacing: 0

                        // 0. 生成勾选
                        Item {
                            width: dlg.checkWidth
                            height: dlg.tableRowHeight

                            LgCheck {
                                id: generationCheck

                                anchors.centerIn: parent

                                width: 28
                                height: 28

                                padding: 3

                                checked: rowItem.included

                                enabled: dlg.initialized
                                         && !editor.invalid

                                focusPolicy: Qt.NoFocus

                                Accessible.name:
                                    "生成 " + rowItem.assetText
                                    + " " + rowItem.monthText

                                ToolTip.visible: hovered
                                ToolTip.text: "是否生成该图表"
                                ToolTip.delay: 500

                                onToggled: {
                                    if (!dlg.flushEditor())
                                        return

                                    dlg.focusTableRow(rowItem.index)

                                    dlg.api.setChecked(
                                        rowItem.rid,
                                        checked
                                    )
                                }
                            }
                        }

                        // 1. 表号
                        ValueCell {
                            width: dlg.assetWidth

                            text: rowItem.assetText

                            horizontalAlignment: Text.AlignLeft
                            leftPadding: 10

                            font.weight: rowItem.marked
                                         ? Font.DemiBold
                                         : Font.Normal

                            color: rowItem.included
                                   ? dlg.t.textPrimary
                                   : dlg.t.textSecondary

                            HoverHandler {
                                id: assetHover
                            }

                            ToolTip.visible: assetHover.hovered
                                             && truncated

                            ToolTip.text: rowItem.assetText
                            ToolTip.delay: 450
                        }

                        // 2. 月份
                        ValueCell {
                            width: dlg.monthWidth

                            text: rowItem.monthText

                            color: dlg.t.textSecondary
                        }

                        // 3. 倍率
                        NumericCell {
                            id: multiplierCell

                            width: dlg.multiplierWidth

                            valueText: rowItem.multText
                            custom: rowItem.customMult

                            tip: "自定义倍率"

                            invalid: rowItem.cellError
                                     && editor.editingField === "multiplier"
                        }

                        // 4. 容量线
                        NumericCell {
                            id: billingCell

                            width: dlg.billingWidth

                            valueText: rowItem.billText
                            custom: rowItem.customBill

                            tip: "自定义容量"

                            invalid: rowItem.cellError
                                     && editor.editingField === "billing"
                        }

                        // 5. 文件名预览
                        ValueCell {
                            width: dlg.pathWidth

                            text: rowItem.previewPath

                            horizontalAlignment: Text.AlignLeft

                            leftPadding: 10
                            rightPadding: 8

                            elide: Text.ElideMiddle

                            color: rowItem.conflict
                                   ? dlg.t.danger
                                   : rowItem.included
                                     ? dlg.t.textPrimary
                                     : dlg.t.textSecondary

                            HoverHandler {
                                id: previewPathHover
                            }

                            ToolTip.visible: previewPathHover.hovered
                                             && rowItem.previewPath.length > 0

                            ToolTip.text: rowItem.previewPath
                            ToolTip.delay: 450
                        }

                        // 6. 高亮
                        Item {
                            width: dlg.highlightWidth
                            height: dlg.tableRowHeight

                            LgCheck {
                                anchors.centerIn: parent

                                width: 28
                                height: 28

                                padding: 3

                                checked: rowItem.lit

                                enabled: dlg.initialized
                                         && !editor.invalid

                                focusPolicy: Qt.NoFocus

                                Accessible.name:
                                    "高亮 " + rowItem.assetText
                                    + " " + rowItem.monthText

                                ToolTip.visible: hovered
                                ToolTip.text: "切换该图表的高亮标记"
                                ToolTip.delay: 500

                                onToggled: {
                                    if (!dlg.flushEditor())
                                        return

                                    dlg.focusTableRow(rowItem.index)

                                    dlg.api.setHighlight(
                                        rowItem.rid,
                                        checked
                                    )
                                }
                            }
                        }

                        // 7. 状态
                        Item {
                            width: dlg.statusWidth
                            height: dlg.tableRowHeight

                            Rectangle {
                                id: statusBadge

                                anchors.centerIn: parent

                                width: Math.min(
                                    parent.width - 10,
                                    statusLabel.implicitWidth + 16
                                )

                                height: 22
                                radius: dlg.t.radiusCtl

                                color: {
                                    if (rowItem.cellError
                                            || rowItem.conflict) {
                                        return dlg.t.dangerBg
                                    }

                                    if (rowItem.existing)
                                        return dlg.t.warnBg

                                    if (rowItem.hasBackendStatus
                                            && !rowItem.ordinaryStatus) {
                                        return dlg.t.dangerBg
                                    }

                                    if (!rowItem.included)
                                        return dlg.t.surfaceSubtle

                                    return rowItem.custom
                                           ? dlg.t.infoBg
                                           : dlg.t.okBg
                                }

                                Text {
                                    id: statusLabel

                                    anchors.centerIn: parent

                                    width: Math.min(
                                        implicitWidth,
                                        statusBadge.width - 8
                                    )

                                    text: {
                                        if (rowItem.cellError)
                                            return "输入无效"

                                        if (rowItem.hasBackendStatus)
                                            return rowItem.statusText

                                        if (!rowItem.included)
                                            return "未勾选"

                                        return rowItem.custom
                                               ? "自定义"
                                               : "就绪"
                                    }

                                    color: {
                                        if (rowItem.cellError
                                                || rowItem.conflict) {
                                            return dlg.t.danger
                                        }

                                        if (rowItem.existing)
                                            return dlg.t.warn

                                        if (rowItem.hasBackendStatus
                                                && !rowItem.ordinaryStatus) {
                                            return dlg.t.danger
                                        }

                                        if (!rowItem.included)
                                            return dlg.t.textTertiary

                                        return rowItem.custom
                                               ? dlg.t.info
                                               : dlg.t.ok
                                    }

                                    font.pixelSize: dlg.t.fCaption
                                    font.weight: Font.DemiBold

                                    textFormat: Text.PlainText

                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter

                                    elide: Text.ElideRight
                                }

                                HoverHandler {
                                    id: statusHover
                                }

                                ToolTip.visible: statusHover.hovered
                                                 && (rowItem.hasBackendStatus
                                                     || rowItem.cellError)

                                ToolTip.text: rowItem.cellError
                                              ? editor.errorText
                                              : rowItem.statusText

                                ToolTip.delay: 400
                            }
                        }
                    }

                    Rectangle {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom

                        height: 1
                        color: dlg.t.borderSubtle
                    }
                }
            }

            // 空状态
            ColumnLayout {
                anchors.centerIn: table

                visible: dlg.initialized && table.count === 0

                spacing: 8

                Text {
                    Layout.alignment: Qt.AlignHCenter

                    text: dlg.api.onlyCustom
                          ? "没有自定义倍率或容量的图表"
                          : "没有可生成的图表"

                    color: dlg.t.textSecondary

                    font.pixelSize: dlg.t.fBodyStrong
                    font.weight: Font.DemiBold
                }

                CaptionText {
                    Layout.alignment: Qt.AlignHCenter

                    visible: dlg.api.onlyCustom

                    text: "取消“仅显示自定义项”即可查看全部图表"

                    color: dlg.t.textTertiary
                }
            }

            // ----------------------------------------------------
            // 共享原位编辑器
            //
            // 编辑器不放进 delegate，避免 ListView 回收行时丢失输入。
            // 记录真实 rid，不能把视图 index 当作后端行标识。
            // ----------------------------------------------------

            Item {
                id: editorLayer

                anchors.fill: table

                z: 20
                clip: true

                LgTextField {
                    id: editor

                    property bool editing: false
                    property bool dirty: false
                    property bool submitting: false
                    property bool rejected: false

                    property int editingIdx: -1
                    property int editingRow: -1

                    property string editingField: ""

                    readonly property bool badMultiplier: {
                        if (!editing
                                || !dirty
                                || editingField !== "multiplier") {
                            return false
                        }

                        var raw = text.trim()

                        if (raw.length === 0)
                            return true

                        // 原位编辑保留四位及更多小数输入能力。
                        // 不套用批量 SpinBox 的两位小数限制。
                        var value = Number(raw)

                        return !Number.isFinite(value)
                               || value < 0.01
                               || value > 10000000
                    }

                    readonly property bool badBilling: {
                        if (!editing
                                || !dirty
                                || editingField !== "billing") {
                            return false
                        }

                        var raw = text.trim()

                        // 留空表示删除容量，是合法输入。
                        if (raw.length === 0)
                            return false

                        var value = Number(raw)

                        return !Number.isFinite(value)
                               || value < 0
                               || value > 10000000
                    }

                    readonly property bool invalid:
                        editing && (badMultiplier || badBilling || rejected)

                    readonly property string errorText: {
                        if (badMultiplier)
                            return "倍率必须在 0.01 到 10000000 之间"

                        if (badBilling)
                            return "容量必须在 0 到 10000000 之间"

                        if (rejected) {
                            return editingField === "multiplier"
                                   ? "倍率输入无效，请检查后重新输入"
                                   : "容量输入无效，请检查后重新输入"
                        }

                        return ""
                    }

                    visible: editing

                    x: editingField === "multiplier"
                       ? dlg.multiplierStart + 2
                       : dlg.billingStart + 2

                    y: table.originY
                       + editingRow * dlg.tableRowHeight
                       - table.contentY
                       + 1

                    width: editingField === "multiplier"
                           ? dlg.multiplierWidth - 4
                           : dlg.billingWidth - 4

                    height: dlg.tableRowHeight - 2

                    color: invalid
                           ? dlg.t.danger
                           : dlg.t.textPrimary

                    font.pixelSize: dlg.t.fTable

                    horizontalAlignment: Text.AlignRight
                    verticalAlignment: Text.AlignVCenter

                    leftPadding: 6
                    rightPadding: 7
                    topPadding: 2
                    bottomPadding: 2

                    selectByMouse: true

                    selectionColor: dlg.t.accent
                    selectedTextColor: dlg.t.onAccent

                    background: Rectangle {
                        color: editor.invalid
                               ? dlg.t.dangerBg
                               : dlg.t.surfaceInput

                        radius: dlg.t.radiusCtl

                        border.width: 2

                        border.color: editor.invalid
                                      ? dlg.t.danger
                                      : dlg.t.focus
                    }

                    function begin(rowObject, cellObject, field, value) {
                        if (!dlg.initialized || !commit())
                            return

                        var targetRid = rowObject.rid
                        var targetRow = rowObject.index

                        editingIdx = targetRid
                        editingRow = targetRow
                        editingField = field

                        dirty = false
                        rejected = false
                        submitting = false

                        text = String(value || "")

                        // 容量为空时，展示占位符不应成为实际编辑内容。
                        if (field === "billing"
                                && (text === "—" || text === "-")) {
                            text = ""
                        }

                        table.currentIndex = targetRow

                        table.positionViewAtIndex(
                            targetRow,
                            ListView.Contain
                        )

                        editing = true

                        forceActiveFocus()
                        selectAll()
                    }

                    function refocus() {
                        if (!editing
                                || !dlg.initialized
                                || dlg.popupOpen
                                || !dlg.visible) {
                            return
                        }

                        if (editingRow >= 0
                                && editingRow < table.count) {
                            table.positionViewAtIndex(
                                editingRow,
                                ListView.Contain
                            )
                        }

                        forceActiveFocus()
                    }

                    function commit() {
                        if (!editing)
                            return true

                        if (submitting)
                            return false

                        if (!dirty || dlg.token < 0) {
                            discard()
                            return true
                        }

                        if (invalid) {
                            Qt.callLater(editor.refocus)
                            return false
                        }

                        var targetIdx = editingIdx
                        var targetField = editingField
                        var targetText = text
                        var result

                        submitting = true

                        try {
                            result = dlg.api.edit(
                                targetIdx,
                                targetField,
                                targetText
                            )
                        } finally {
                            submitting = false
                        }

                        // 兼容既有 void 返回值。
                        // 仅明确返回 false 或同步 warning 时保留输入。
                        if (result === false || rejected) {
                            rejected = true
                            Qt.callLater(editor.refocus)
                            return false
                        }

                        discard()
                        dlg.scheduleScan()

                        return true
                    }

                    function discard() {
                        editing = false
                        dirty = false
                        rejected = false
                        submitting = false

                        editingIdx = -1
                        editingRow = -1
                        editingField = ""
                    }

                    onTextEdited: {
                        dirty = true
                        rejected = false
                    }

                    onAccepted: {
                        if (commit())
                            table.forceActiveFocus()
                    }

                    onActiveFocusChanged: {
                        if (!activeFocus
                                && editing
                                && !submitting) {
                            commit()
                        }
                    }

                    Keys.onEscapePressed: function(event) {
                        event.accepted = true

                        discard()
                        table.forceActiveFocus()
                    }

                    Keys.onTabPressed: function(event) {
                        event.accepted = true

                        if (commit())
                            table.forceActiveFocus()
                    }
                }
            }
        }

        // --------------------------------------------------------
        // 7. 表格状态栏
        //
        // 已勾选生成：included，影响实际生成范围。
        // 已选中行：marked，影响批量编辑对象。
        // --------------------------------------------------------

        Rectangle {
            Layout.fillWidth: true

            Layout.leftMargin: dlg.pageMargin
            Layout.rightMargin: dlg.pageMargin

            Layout.preferredHeight: dlg.selectionBarHeight
            Layout.minimumHeight: dlg.selectionBarHeight
            Layout.maximumHeight: dlg.selectionBarHeight

            color: dlg.t.surfaceSubtle

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 12
                anchors.rightMargin: 12

                spacing: 10

                Text {
                    text: "已勾选生成 "
                          + dlg.api.checkedCount
                          + " 张"

                    color: dlg.api.checkedCount > 0
                           ? dlg.t.accent
                           : dlg.t.warn

                    font.pixelSize: dlg.t.fStatus
                    font.weight: Font.DemiBold
                }

                CaptionText {
                    text: "·"

                    color: dlg.t.textTertiary
                }

                Text {
                    text: "已选中 "
                          + dlg.api.markedCount
                          + " 行"

                    color: dlg.api.markedCount > 0
                           ? dlg.t.textPrimary
                           : dlg.t.textSecondary

                    font.pixelSize: dlg.t.fStatus
                    font.weight: dlg.api.markedCount > 0
                                 ? Font.DemiBold
                                 : Font.Normal
                }

                CaptionText {
                    visible: dlg.api.onlyCustom

                    text: "· 仅显示自定义项，共 "
                          + table.count
                          + " 行"

                    color: dlg.t.accent
                }

                Item {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                }

                CaptionText {
                    Layout.maximumWidth: dlg.width * 0.48

                    visible: !editor.invalid && dlg.width >= 980

                    text: "双击编辑倍率或容量 · Ctrl / Shift 多选 · 空格切换勾选"

                    color: dlg.t.textTertiary
                }

                CaptionText {
                    Layout.maximumWidth: dlg.width * 0.52

                    visible: editor.invalid

                    text: editor.errorText + "，按 Esc 放弃修改"

                    color: dlg.t.danger
                }
            }
        }

        Item {
            Layout.fillWidth: true

            Layout.preferredHeight: 8
            Layout.minimumHeight: 8
            Layout.maximumHeight: 8
        }

        // --------------------------------------------------------
        // 8. 最终操作栏
        // --------------------------------------------------------

        Rectangle {
            Layout.fillWidth: true

            Layout.preferredHeight: dlg.actionBarHeight
            Layout.minimumHeight: dlg.actionBarHeight
            Layout.maximumHeight: dlg.actionBarHeight

            color: dlg.t.surface

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1
                color: dlg.t.borderSubtle
            }

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: dlg.pageMargin
                anchors.rightMargin: dlg.pageMargin

                spacing: 10

                Text {
                    id: actionHint

                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: {
                        if (!dlg.initialized)
                            return ""

                        if (editor.invalid)
                            return editor.errorText

                        if (dlg.api.checkedCount === 0)
                            return "至少勾选一张图表"

                        if (dlg.directoryProblem.length > 0)
                            return dlg.directoryProblem

                        if (dlg.checkingDirectory)
                            return "正在检查输出目录…"

                        if (dlg.api.onlyCustom)
                            return "生成范围包含已勾选的隐藏行"

                        return ""
                    }

                    color: editor.invalid
                           || dlg.directoryProblem.length > 0
                           ? dlg.t.danger
                           : dlg.api.checkedCount === 0
                             ? dlg.t.warn
                             : dlg.t.textSecondary

                    font.pixelSize: dlg.t.fBody

                    textFormat: Text.PlainText
                    elide: Text.ElideRight

                    HoverHandler {
                        id: actionHintHover
                    }

                    ToolTip.visible: actionHintHover.hovered
                                     && actionHint.truncated

                    ToolTip.text: actionHint.text
                    ToolTip.delay: 400
                }

                LgButton {
                    text: "返回预览窗口"
                    variant: "ghost"

                    visible: !dlg.quickMode
                    enabled: dlg.initialized

                    onClicked: dlg.backToPreview()
                }

                LgButton {
                    text: "取消"
                    variant: "secondary"

                    onClicked: dlg.cancelGeneration()
                }

                VerticalRule {
                    Layout.leftMargin: 2
                    Layout.rightMargin: 2
                }

                // 数量独立展示，保持主按钮 text 的自动化定位契约。
                Text {
                    visible: dlg.initialized

                    text: dlg.api.checkedCount + " 张"

                    color: dlg.canGenerate
                           ? dlg.t.accent
                           : dlg.t.textDisabled

                    font.pixelSize: dlg.t.fBodyStrong
                    font.weight: Font.DemiBold
                }

                LgButton {
                    id: generateButton

                    text: "确定生成"
                    variant: "primary"

                    Layout.preferredHeight: dlg.t.primaryHeight
                    Layout.minimumWidth: 112

                    enabled: dlg.canGenerate

                    Accessible.description:
                        "确定生成 " + dlg.api.checkedCount + " 张图表"

                    ToolTip.visible: hovered

                    ToolTip.text: "确定生成 "
                                  + dlg.api.checkedCount
                                  + " 张"

                    ToolTip.delay: 400

                    onClicked: dlg.acceptGeneration()
                }
            }
        }
    }

    // ------------------------------------------------------------
    // 原生文件夹选择
    // ------------------------------------------------------------

    Native.FolderDialog {
        id: folderPicker

        title: "选择目录"

        onAccepted: {
            if (!dlg.initialized)
                return

            var path = dlg.api.localPath(selectedFolder)

            if (path.length > 0)
                dlg.setDirectoryFromPicker(path)
        }
    }

    // ------------------------------------------------------------
    // 通用提示
    // ------------------------------------------------------------

    ConfirmPopup {
        id: messageDialog

        width: Math.min(460, dlg.width - 80)

        title: dlg.messageTitle

        contentItem: ColumnLayout {
            spacing: 18

            Flickable {
                Layout.fillWidth: true

                Layout.preferredHeight: Math.min(
                    messageBody.implicitHeight,
                    dlg.height * 0.45
                )

                contentWidth: width
                contentHeight: messageBody.implicitHeight

                clip: true

                boundsBehavior: Flickable.StopAtBounds

                ScrollBar.vertical: ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                Text {
                    id: messageBody

                    width: Math.max(1, parent.width - 12)

                    text: dlg.messageText

                    color: dlg.t.textPrimary

                    font.pixelSize: dlg.t.fBody

                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap
                }
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                LgButton {
                    text: "确定"
                    variant: "primary"

                    onClicked: messageDialog.close()
                }
            }
        }

        onClosed: {
            // start() 失败时，在告知用户之后关闭空窗口。
            if (dlg.token < 0
                    && !dlg.initialized
                    && dlg.visible) {
                dlg.hide()
                return
            }

            if (editor.editing && editor.invalid)
                Qt.callLater(editor.refocus)
        }
    }

    // ------------------------------------------------------------
    // 覆盖与文件名冲突明细
    // ------------------------------------------------------------

    ConfirmPopup {
        id: issueDialog

        width: Math.min(760, dlg.width - 80)

        title: "查看文件"

        property int locateRid: -1

        contentItem: ColumnLayout {
            spacing: 12

            Text {
                Layout.fillWidth: true

                text: dlg.issueSummary

                color: dlg.conflictRowCount > 0
                       ? dlg.t.danger
                       : dlg.t.warn

                font.pixelSize: dlg.t.fBody

                textFormat: Text.PlainText
                wrapMode: Text.Wrap
            }

            CaptionText {
                Layout.fillWidth: true

                text: dlg.api.onlyCustom
                      ? "当前仅列出可见的已勾选行。取消过滤可查看全部文件状态。"
                      : "点击文件可定位到确认清单中的对应行。"

                color: dlg.t.textSecondary
            }

            Rectangle {
                Layout.fillWidth: true

                Layout.preferredHeight: Math.min(
                    330,
                    Math.max(96, dlg.height * 0.42)
                )

                color: dlg.t.surface

                radius: dlg.t.radiusCtl

                border.width: 1
                border.color: dlg.t.border

                clip: true

                ListView {
                    id: issueList

                    anchors.fill: parent
                    anchors.margins: 1

                    model: dlg.fileIssues

                    clip: true

                    boundsBehavior: Flickable.StopAtBounds

                    ScrollBar.vertical: ScrollBar {
                        policy: ScrollBar.AsNeeded
                    }

                    delegate: Rectangle {
                        id: issueRow

                        required property var modelData

                        width: Math.max(1, issueList.width - 12)
                        height: 50

                        color: issueMouse.containsMouse
                               ? dlg.t.surfaceHover
                               : dlg.t.surface

                        MouseArea {
                            id: issueMouse

                            anchors.fill: parent

                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor

                            onClicked: {
                                issueDialog.locateRid =
                                    issueRow.modelData.rid

                                issueDialog.close()
                            }
                        }

                        RowLayout {
                            anchors.fill: parent

                            anchors.leftMargin: 12
                            anchors.rightMargin: 10

                            spacing: 12

                            ColumnLayout {
                                Layout.fillWidth: true

                                spacing: 3

                                BodyText {
                                    Layout.fillWidth: true

                                    text: issueRow.modelData.path

                                    elide: Text.ElideMiddle

                                    HoverHandler {
                                        id: issuePathHover
                                    }

                                    ToolTip.visible: issuePathHover.hovered
                                                     && truncated

                                    ToolTip.text: text
                                    ToolTip.delay: 400
                                }

                                CaptionText {
                                    Layout.fillWidth: true

                                    text: issueRow.modelData.asset
                                          + " · "
                                          + issueRow.modelData.month

                                    color: dlg.t.textTertiary
                                }
                            }

                            Text {
                                Layout.maximumWidth: 150

                                text: issueRow.modelData.status

                                color: issueRow.modelData.conflict
                                       ? dlg.t.danger
                                       : dlg.t.warn

                                font.pixelSize: dlg.t.fCaption
                                font.weight: Font.DemiBold

                                textFormat: Text.PlainText
                                elide: Text.ElideRight
                            }

                            CaptionText {
                                text: "定位"

                                color: dlg.t.accent
                            }
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 1
                            color: dlg.t.borderSubtle
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: 8

                LgButton {
                    text: "显示全部"
                    variant: "ghost"

                    visible: dlg.api.onlyCustom

                    onClicked: {
                        issueDialog.locateRid = -1
                        issueDialog.close()

                        dlg.setCustomFilter(false)
                    }
                }

                Item {
                    Layout.fillWidth: true
                }

                LgButton {
                    text: "关闭"
                    variant: "primary"

                    onClicked: issueDialog.close()
                }
            }
        }

        onOpened: {
            locateRid = -1
            issueList.positionViewAtBeginning()
        }

        onClosed: {
            if (locateRid >= 0 && dlg.initialized) {
                var targetRid = locateRid

                locateRid = -1

                Qt.callLater(function() {
                    if (dlg.initialized)
                        dlg.locateIssue(targetRid)
                })
            }
        }
    }

    // ------------------------------------------------------------
    // 批量设置倍率
    // ------------------------------------------------------------

    ConfirmPopup {
        id: multDialog

        width: Math.min(410, dlg.width - 80)

        title: "批量设置倍率"

        function submit() {
            // 离开 SpinBox，提交用户手工输入的数值。
            multSpin.focus = false

            var value = multSpin.value / 100

            if (dlg.api.batch(
                    "multiplier",
                    value.toFixed(2))) {
                close()
                dlg.scheduleScan()
            }
        }

        contentItem: ColumnLayout {
            spacing: 12

            BodyText {
                Layout.fillWidth: true

                text: "输入新的倍率值："
            }

            CaptionText {
                Layout.fillWidth: true

                text: "将修改已选中的 "
                      + dlg.api.markedCount
                      + " 行，不改变生成勾选。"

                color: dlg.t.textSecondary
            }

            // SpinBox 使用整数存储，乘以 100 保持批量倍率两位小数。
            LgSpin {
                id: multSpin

                Layout.fillWidth: true
                Layout.preferredHeight: dlg.t.inputHeight

                from: 1
                to: 1000000000

                stepSize: 100

                editable: true

                value: 100

                font.pixelSize: dlg.t.fControl

                validator: DoubleValidator {
                    bottom: 0.01
                    top: 10000000.0

                    decimals: 2

                    notation: DoubleValidator.StandardNotation

                    locale: multSpin.locale.name
                }

                textFromValue: function(value, locale) {
                    return Number(value / 100).toLocaleString(
                        locale,
                        "f",
                        2
                    )
                }

                valueFromText: function(text, locale) {
                    var value = Number.fromLocaleString(
                        locale,
                        text
                    )

                    if (!Number.isFinite(value))
                        return multSpin.value

                    return Math.round(value * 100)
                }
            }

            CaptionText {
                Layout.fillWidth: true

                text: "范围：0.01 ～ 10000000.00"

                color: dlg.t.textTertiary
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 6

                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                LgButton {
                    text: "取消"
                    variant: "secondary"

                    onClicked: multDialog.close()
                }

                LgButton {
                    text: "确定"
                    variant: "primary"

                    enabled: dlg.initialized
                             && dlg.api.markedCount > 0

                    onClicked: multDialog.submit()
                }
            }
        }

        onOpened: multSpin.forceActiveFocus()

        onClosed: {
            if (dlg.initialized && !messageDialog.visible)
                table.forceActiveFocus()
        }
    }

    // ------------------------------------------------------------
    // 批量设置容量
    // ------------------------------------------------------------

    ConfirmPopup {
        id: billDialog

        width: Math.min(430, dlg.width - 80)

        title: "批量设置容量"

        function submit() {
            // 保留后端已有的容量解析、清除与合法性判断。
            var result = dlg.api.batch(
                "billing",
                batchBillEdit.text
            )

            if (result === false)
                return

            close()
            dlg.scheduleScan()
        }

        contentItem: ColumnLayout {
            spacing: 12

            BodyText {
                Layout.fillWidth: true

                text: "输入容量值（留空表示删除容量）："
            }

            CaptionText {
                Layout.fillWidth: true

                text: "将修改已选中的 "
                      + dlg.api.markedCount
                      + " 行，不改变生成勾选。"

                color: dlg.t.textSecondary
            }

            FormField {
                id: batchBillEdit

                Layout.fillWidth: true

                placeholderText: "留空清除容量"

                onAccepted: billDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 6

                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                LgButton {
                    text: "取消"
                    variant: "secondary"

                    onClicked: billDialog.close()
                }

                LgButton {
                    text: "确定"
                    variant: "primary"

                    enabled: dlg.initialized
                             && dlg.api.markedCount > 0

                    onClicked: billDialog.submit()
                }
            }
        }

        onOpened: {
            batchBillEdit.forceActiveFocus()
            batchBillEdit.selectAll()
        }

        onClosed: {
            if (dlg.initialized && !messageDialog.visible)
                table.forceActiveFocus()
        }
    }

    // ------------------------------------------------------------
    // 重置自定义确认
    // ------------------------------------------------------------

    ConfirmPopup {
        id: resetDialog

        width: Math.min(440, dlg.width - 80)

        title: "确认"

        contentItem: ColumnLayout {
            spacing: 14

            Text {
                Layout.fillWidth: true

                text: "清除选中行的所有自定义倍率和容量？"

                color: dlg.t.textPrimary

                font.pixelSize: dlg.t.fBodyStrong
                font.weight: Font.DemiBold

                textFormat: Text.PlainText
                wrapMode: Text.Wrap
            }

            Text {
                Layout.fillWidth: true

                text: "本次将重置 "
                      + dlg.api.markedCount
                      + " 行。生成勾选和高亮标记不会因本操作改变。"

                color: dlg.t.textSecondary

                font.pixelSize: dlg.t.fBody

                textFormat: Text.PlainText
                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                LgButton {
                    text: "否"
                    variant: "secondary"

                    onClicked: resetDialog.close()
                }

                LgButton {
                    text: "是"
                    variant: "primary"

                    enabled: dlg.initialized
                             && dlg.api.markedCount > 0

                    onClicked: {
                        resetDialog.close()

                        dlg.api.resetCustom()
                        dlg.scheduleScan()
                    }
                }
            }
        }

        onClosed: {
            if (dlg.initialized && !messageDialog.visible)
                table.forceActiveFocus()
        }
    }

    // ------------------------------------------------------------
    // 新建文件夹
    // ------------------------------------------------------------

    ConfirmPopup {
        id: folderNameDialog

        width: Math.min(430, dlg.width - 80)

        title: "新建文件夹"

        function submit() {
            if (folderNameEdit.text.length === 0) {
                close()
                return
            }

            if (dlg.api.createFolder(folderNameEdit.text)) {
                dirEdit.text = dlg.api.outputDir

                dlg.pathError = ""
                dlg.modelPathError = ""

                close()

                dlg.refreshDirectoryNow()
            }
        }

        contentItem: ColumnLayout {
            spacing: 14

            BodyText {
                Layout.fillWidth: true

                text: "输入文件夹名称："
            }

            FormField {
                id: folderNameEdit

                Layout.fillWidth: true

                text: "子目录"

                placeholderText: "请输入文件夹名称"

                onAccepted: folderNameDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 4

                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                LgButton {
                    text: "取消"
                    variant: "secondary"

                    onClicked: folderNameDialog.close()
                }

                LgButton {
                    text: "确定"
                    variant: "primary"

                    onClicked: folderNameDialog.submit()
                }
            }
        }

        onOpened: {
            folderNameEdit.forceActiveFocus()
            folderNameEdit.selectAll()
        }
    }
}
