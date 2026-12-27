
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native

ApplicationWindow {
    id: dlg

    required property var uiTheme
    required property var api
    required property var controller

    readonly property var t: uiTheme

    property int token: -1
    property bool initialized: false
    property bool geometryRestored: false
    property string originalDirectory: ""
    // 快速模式（跳过预览）下不存在可返回的预览窗口：隐藏「返回预览窗口」
    property bool quickMode: false

    property string messageTitle: ""
    property string messageText: ""

    // 由 Main.qml 在真正终止确认流程时清理缓存的 PreviewSession。
    signal completed(bool returnedToPreview)

    title: "生成确认清单"

    flags: Qt.Dialog
    modality: Qt.WindowModal

    visible: false

    width: 1100
    height: 700

    minimumWidth: 900
    minimumHeight: 560

    color: t.bgPanel

    palette.window: t.bgPanel
    palette.base: t.bgRaised
    palette.text: t.textPrimary
    palette.windowText: t.textPrimary
    palette.button: t.bgRaised
    palette.buttonText: t.textPrimary
    palette.highlight: t.accent
    palette.highlightedText: t.accentInk

    // 八列共享宽度定义，表头与内容始终对齐。
    readonly property int checkWidth: 54
    readonly property int assetWidth: 128
    readonly property int monthWidth: 84
    readonly property int multiplierWidth: 100
    readonly property int billingWidth: 94
    readonly property int highlightWidth: 58
    readonly property int statusWidth: 148

    readonly property int lineWidth: Math.max(1, table.width - 12)

    readonly property int pathWidth: Math.max(
        60,
        lineWidth
        - checkWidth
        - assetWidth
        - monthWidth
        - multiplierWidth
        - billingWidth
        - highlightWidth
        - statusWidth
    )

    // ------------------------------------------------------------
    // 会话生命周期
    // ------------------------------------------------------------

    function openFor(tok, payload) {
        if (token >= 0) {
            // 正常情况下 Runner 一次只会发出一个未答复对话框。
            controller.cancelDialog(tok)
            return
        }

        editor.discard()

        token = tok
        initialized = false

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

        if (!api.start(payload)) {
            // start 失败的具体错误由 warning 信号显示。
            // 取消当前 token，避免 Runner 一直等到超时。
            var failedToken = token
            token = -1

            controller.cancelDialog(failedToken)
            completed(false)
            return
        }

        dirEdit.text = api.outputDir

        initialized = true

        table.positionViewAtBeginning()
        table.forceActiveFocus()
    }

    function say(title, message) {
        messageTitle = title
        messageText = message

        if (!messageDialog.opened)
            messageDialog.open()
    }

    function flushEditor() {
        editor.commit()
    }

    function finishWith(answer, back) {
        if (token < 0)
            return

        var currentToken = token

        // 先消耗 token，再隐藏窗口和答复。
        // 避免同步关闭事件导致重复 reply。
        token = -1
        initialized = false

        api.stop()
        api.saveWindow(dlg)

        hide()

        completed(back)
        controller.answer(currentToken, answer)
    }

    function acceptGeneration() {
        if (token < 0 || !initialized)
            return

        flushEditor()

        // 显式同步，避免用户编辑目录后立即点确定，
        // 此时 300ms 定时器还未到期。
        api.setOutputDir(dirEdit.text)

        var answer = api.acceptResult()

        if (!answer || !answer.indices)
            return

        finishWith(answer, false)
    }

    function backToPreview() {
        if (token < 0 || !initialized)
            return

        // 旧版返回预览只发送高亮标记。
        editor.discard()

        var answer = api.returnResult()

        finishWith(answer, true)
    }

    function cancelGeneration() {
        editor.discard()

        var currentToken = token

        token = -1
        initialized = false

        api.stop()
        api.saveWindow(dlg)

        hide()

        if (currentToken >= 0) {
            completed(false)
            controller.cancelDialog(currentToken)
        }
    }

    function beginBatch(field) {
        flushEditor()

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
        flushEditor()

        if (api.markedCount === 0) {
            say("提示", "请先选中要重置的行")
            return
        }

        resetDialog.open()
    }

    onClosing: function(close) {
        // 隐藏状态下被程序化 close()（Qt 的 Quit 广播会 close() 每个还持平台句柄的
        // 顶层窗口）：放行。这里拒绝的话整个 QEvent::Quit 会被 ignore →
        // 主窗口关了进程也不退（2026-12-27 实证的驻留根因）。
        if (!visible) {
            close.accepted = true
            return
        }

        // ApplicationWindow 被复用，只隐藏，不销毁。
        close.accepted = false
        cancelGeneration()
    }

    Connections {
        target: dlg.api

        function onWarning(title, message) {
            dlg.say(title, message)
        }

        function onDirectoryChanged() {
            if (dirEdit.text !== dlg.api.outputDir) {
                dirEdit.text = dlg.api.outputDir
            }
        }
    }

    Shortcut {
        sequence: "Escape"
        context: Qt.WindowShortcut

        enabled: dlg.visible
                 && !messageDialog.visible
                 && !multDialog.visible
                 && !billDialog.visible
                 && !resetDialog.visible
                 && !folderNameDialog.visible
                 && !editor.editing

        onActivated: dlg.cancelGeneration()
    }

    // ------------------------------------------------------------
    // 公共单元格
    // ------------------------------------------------------------

    component HeaderCell: Text {
        height: 36

        color: dlg.t.textSecondary

        font.pixelSize: dlg.t.fs2
        font.bold: true

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        textFormat: Text.PlainText
        elide: Text.ElideRight
    }

    component ValueCell: Text {
        height: 40

        color: dlg.t.textPrimary

        font.pixelSize: dlg.t.fs2

        leftPadding: 6
        rightPadding: 6

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        textFormat: Text.PlainText
        elide: Text.ElideRight
    }

    component NumericCell: Rectangle {
        id: numeric

        required property string valueText
        required property bool custom
        required property string tip

        height: 40

        color: "transparent"

        Rectangle {
            anchors.fill: parent
            anchors.margins: 2

            radius: dlg.t.rad2

            color: dlg.t.accent
            opacity: numeric.custom ? 0.16 : 0
        }

        ValueCell {
            anchors.fill: parent

            text: numeric.valueText

            color: numeric.custom
                   ? dlg.t.accent
                   : dlg.t.textPrimary

            font.bold: numeric.custom

            horizontalAlignment: Text.AlignRight
            rightPadding: 10
        }

        HoverHandler {
            id: numberHover
        }

        ToolTip.visible: numberHover.hovered && numeric.custom
        ToolTip.text: numeric.tip
        ToolTip.delay: 450
    }

    // ------------------------------------------------------------
    // 主布局
    // ------------------------------------------------------------

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18

        spacing: 12

        // 顶部标题
        RowLayout {
            Layout.fillWidth: true

            spacing: 12

            Text {
                text: "生成确认清单"

                color: dlg.t.textPrimary

                font.pixelSize: dlg.t.fs5
                font.bold: true
            }

            Item {
                Layout.fillWidth: true
            }

            Rectangle {
                implicitWidth: checkedSummary.implicitWidth + 24
                implicitHeight: 30

                radius: dlg.t.rad2

                color: dlg.t.bgRaised

                Text {
                    id: checkedSummary

                    anchors.centerIn: parent

                    text: "已勾选 "
                          + dlg.api.checkedCount
                          + " / "
                          + dlg.api.totalCount
                          + " 张"

                    color: dlg.t.accent

                    font.pixelSize: dlg.t.fs2
                    font.bold: true
                }
            }
        }

        // 输出信息
        Rectangle {
            Layout.fillWidth: true

            implicitHeight: dlg.api.classify ? 74 : 54

            radius: dlg.t.rad2
            color: dlg.t.bgRaised

            border.width: 1
            border.color: dlg.t.lineSubtle

            ColumnLayout {
                anchors.fill: parent

                anchors.leftMargin: 14
                anchors.rightMargin: 14
                anchors.topMargin: 7
                anchors.bottomMargin: 7

                spacing: 3

                RowLayout {
                    Layout.fillWidth: true

                    spacing: 8

                    Text {
                        text: "输出目录："

                        color: dlg.t.textSecondary

                        font.pixelSize: dlg.t.fs2
                        font.bold: true
                    }

                    Text {
                        Layout.fillWidth: true

                        text: dlg.originalDirectory

                        color: dlg.t.textPrimary

                        font.pixelSize: dlg.t.fs2

                        textFormat: Text.PlainText
                        elide: Text.ElideMiddle

                        HoverHandler {
                            id: originalDirectoryHover
                        }

                        ToolTip.visible: originalDirectoryHover.hovered
                                         && truncated

                        ToolTip.text: dlg.originalDirectory
                        ToolTip.delay: 450
                    }
                }

                Text {
                    visible: dlg.api.classify

                    text: "将按表号创建子文件夹"

                    color: dlg.t.textTertiary

                    font.pixelSize: dlg.t.fs1
                    font.italic: true
                }

                RowLayout {
                    Layout.fillWidth: true

                    Text {
                        text: dlg.api.statsText

                        color: dlg.t.textSecondary
                        font.pixelSize: dlg.t.fs2
                    }

                    Item {
                        Layout.fillWidth: true
                    }

                    Text {
                        text: "已选中 "
                              + dlg.api.markedCount
                              + " 行"

                        color: dlg.t.textTertiary
                        font.pixelSize: dlg.t.fs2
                    }
                }
            }
        }

        // --------------------------------------------------------
        // 八列表格
        // --------------------------------------------------------

        Rectangle {
            id: tableFrame

            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumHeight: 150

            color: dlg.t.bgRaised
            radius: dlg.t.rad2

            border.width: 1
            border.color: dlg.t.lineSubtle

            clip: true

            Rectangle {
                id: tableHeader

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                anchors.margins: 1

                height: 36

                color: dlg.t.bgPanel

                Row {
                    width: dlg.lineWidth
                    height: parent.height

                    HeaderCell {
                        width: dlg.checkWidth
                        text: "选择"
                    }

                    HeaderCell {
                        width: dlg.assetWidth
                        text: "表号"
                    }

                    HeaderCell {
                        width: dlg.monthWidth
                        text: "月份"
                    }

                    HeaderCell {
                        width: dlg.multiplierWidth
                        text: "倍率"
                    }

                    HeaderCell {
                        width: dlg.billingWidth
                        text: "容量线"
                    }

                    HeaderCell {
                        width: dlg.pathWidth
                        text: "文件名预览"

                        horizontalAlignment: Text.AlignLeft
                        leftPadding: 8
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

                    color: dlg.t.lineSubtle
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
                spacing: 0

                model: dlg.api

                boundsBehavior: Flickable.StopAtBounds

                ScrollBar.vertical: ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                onMovementStarted: dlg.flushEditor()

                onContentYChanged: {
                    if (editor.editing)
                        editor.commit()
                }

                onWidthChanged: {
                    if (editor.editing)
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

                    width: dlg.lineWidth
                    height: 40

                    color: "transparent"

                    // 可视行选择，独立于生成勾选。
                    Rectangle {
                        anchors.fill: parent

                        color: dlg.t.accent

                        opacity: rowItem.marked
                                 ? 0.14
                                 : (rowMouse.containsMouse ? 0.045 : 0)
                    }

                    Rectangle {
                        anchors.left: parent.left
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom

                        width: 3

                        color: dlg.t.accent

                        visible: rowItem.marked
                    }

                    MouseArea {
                        id: rowMouse

                        anchors.fill: parent

                        hoverEnabled: true

                        acceptedButtons: Qt.LeftButton

                        onClicked: function(mouse) {
                            dlg.flushEditor()

                            dlg.api.pick(
                                rowItem.rid,
                                Boolean(mouse.modifiers & Qt.ControlModifier),
                                Boolean(mouse.modifiers & Qt.ShiftModifier)
                            )
                        }

                        onDoubleClicked: function(mouse) {
                            var multStart =
                                dlg.checkWidth
                                + dlg.assetWidth
                                + dlg.monthWidth

                            var billStart =
                                multStart + dlg.multiplierWidth

                            var billEnd =
                                billStart + dlg.billingWidth

                            if (mouse.x >= multStart
                                    && mouse.x < billStart) {
                                editor.begin(
                                    rowItem,
                                    multiplierCell,
                                    "multiplier",
                                    rowItem.multText
                                )
                            } else if (mouse.x >= billStart
                                       && mouse.x < billEnd) {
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

                        // 0. 生成选择
                        Item {
                            width: dlg.checkWidth
                            height: 40

                            CheckBox {
                                anchors.centerIn: parent

                                checked: rowItem.included

                                onToggled: {
                                    dlg.flushEditor()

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
                        }

                        // 3. 倍率
                        NumericCell {
                            id: multiplierCell

                            width: dlg.multiplierWidth

                            valueText: rowItem.multText
                            custom: rowItem.customMult

                            tip: "自定义倍率"
                        }

                        // 4. 容量线
                        NumericCell {
                            id: billingCell

                            width: dlg.billingWidth

                            valueText: rowItem.billText
                            custom: rowItem.customBill

                            tip: "自定义容量"
                        }

                        // 5. 文件名预览
                        ValueCell {
                            width: dlg.pathWidth

                            text: rowItem.previewPath

                            horizontalAlignment: Text.AlignLeft

                            leftPadding: 8
                            rightPadding: 8

                            elide: Text.ElideMiddle

                            HoverHandler {
                                id: pathHover
                            }

                            ToolTip.visible: pathHover.hovered
                            ToolTip.text: rowItem.previewPath
                            ToolTip.delay: 450
                        }

                        // 6. 高亮
                        Item {
                            width: dlg.highlightWidth
                            height: 40

                            CheckBox {
                                anchors.centerIn: parent

                                checked: rowItem.lit

                                onToggled: {
                                    dlg.flushEditor()

                                    dlg.api.setHighlight(
                                        rowItem.rid,
                                        checked
                                    )
                                }
                            }
                        }

                        // 7. 状态
                        ValueCell {
                            width: dlg.statusWidth

                            text: rowItem.statusText

                            color: rowItem.statusText.length > 0
                                   ? dlg.t.danger
                                   : dlg.t.textTertiary

                            font.pixelSize: dlg.t.fs1

                            HoverHandler {
                                id: statusHover
                            }

                            ToolTip.visible: statusHover.hovered
                                             && rowItem.statusText.length > 0

                            ToolTip.text: rowItem.statusText
                            ToolTip.delay: 450
                        }
                    }

                    Rectangle {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom

                        height: 1

                        color: dlg.t.lineSubtle
                    }
                }
            }

            Text {
                anchors.centerIn: table

                visible: table.count === 0

                text: dlg.api.onlyCustom
                      ? "没有自定义倍率或容量的图表"
                      : "没有可生成的图表"

                color: dlg.t.textTertiary

                font.pixelSize: dlg.t.fs3
            }

            // ----------------------------------------------------
            // 单一原位编辑器。
            //
            // 不放在 delegate 内，避免 ListView 回收 delegate
            // 时丢失未提交的内容。
            // ----------------------------------------------------

            TextField {
                id: editor

                property bool editing: false
                property bool dirty: false

                property int editingIdx: -1
                property string editingField: ""

                visible: editing

                z: 20

                height: 36

                color: dlg.t.textPrimary

                font.pixelSize: dlg.t.fs2

                horizontalAlignment: Text.AlignRight

                selectByMouse: true

                background: Rectangle {
                    color: dlg.t.bgPanel

                    radius: dlg.t.rad2

                    border.width: 1
                    border.color: dlg.t.accent
                }

                function begin(rowObject, cellObject, field, value) {
                    commit()

                    var pos = cellObject.mapToItem(
                        tableFrame,
                        0,
                        0
                    )

                    editingIdx = rowObject.rid
                    editingField = field

                    x = pos.x + 2
                    y = pos.y + 2

                    width = cellObject.width - 4

                    text = value
                    dirty = false

                    editing = true

                    forceActiveFocus()
                    selectAll()
                }

                function commit() {
                    if (!editing)
                        return

                    var targetIdx = editingIdx
                    var targetField = editingField
                    var targetText = text
                    var changed = dirty

                    editing = false
                    dirty = false

                    editingIdx = -1
                    editingField = ""

                    if (changed && dlg.token >= 0) {
                        dlg.api.edit(
                            targetIdx,
                            targetField,
                            targetText
                        )
                    }
                }

                function discard() {
                    editing = false
                    dirty = false

                    editingIdx = -1
                    editingField = ""
                }

                onTextEdited: dirty = true

                onAccepted: {
                    commit()
                    table.forceActiveFocus()
                }

                onActiveFocusChanged: {
                    if (!activeFocus && editing)
                        commit()
                }

                Keys.onEscapePressed: function(event) {
                    event.accepted = true
                    discard()
                    table.forceActiveFocus()
                }
            }
        }

        // 修改选中行
        RowLayout {
            Layout.fillWidth: true

            spacing: 8

            Text {
                text: "修改选中："

                color: dlg.t.textSecondary
                font.pixelSize: dlg.t.fs2
            }

            LgBtn {
                text: "倍率…"

                onClicked: dlg.beginBatch("multiplier")
            }

            LgBtn {
                text: "容量…"

                onClicked: dlg.beginBatch("billing")
            }

            LgBtn {
                text: "重置自定义"

                onClicked: dlg.askReset()
            }

            LgBtn {
                text: dlg.api.onlyCustom
                      ? "显示全部"
                      : "仅显示自定义项"

                onClicked: {
                    dlg.flushEditor()

                    dlg.api.setOnlyCustom(!dlg.api.onlyCustom)
                }
            }

            Item {
                Layout.fillWidth: true
            }

            Text {
                visible: dlg.width >= 1010

                text: "双击编辑倍率或容量 · Ctrl / Shift 多选"

                color: dlg.t.textTertiary
                font.pixelSize: dlg.t.fs1
            }
        }

        // 生成勾选操作，作用于全部行，包括过滤隐藏行。
        RowLayout {
            Layout.fillWidth: true

            spacing: 8

            LgBtn {
                text: "全选"

                onClicked: {
                    dlg.flushEditor()
                    dlg.api.selectAll()
                }
            }

            LgBtn {
                text: "全不选"

                onClicked: {
                    dlg.flushEditor()
                    dlg.api.deselectAll()
                }
            }

            LgBtn {
                text: "反选"

                onClicked: {
                    dlg.flushEditor()
                    dlg.api.invert()
                }
            }

            Item {
                Layout.fillWidth: true
            }

            Text {
                visible: dlg.api.onlyCustom

                text: "正在仅显示自定义项 · 共 "
                      + table.count
                      + " 行"

                color: dlg.t.accent
                font.pixelSize: dlg.t.fs2
            }
        }

        Rectangle {
            Layout.fillWidth: true

            implicitHeight: 1

            color: dlg.t.lineSubtle
        }

        // 输出目录编辑
        RowLayout {
            Layout.fillWidth: true

            spacing: 8

            Text {
                text: "更改输出目录："

                color: dlg.t.textSecondary
                font.pixelSize: dlg.t.fs2
            }

            TextField {
                id: dirEdit

                Layout.fillWidth: true
                Layout.minimumWidth: 100

                selectByMouse: true

                color: dlg.t.textPrimary

                font.pixelSize: dlg.t.fs2

                placeholderText: "请输入输出目录"

                background: Rectangle {
                    radius: dlg.t.rad2

                    color: dlg.t.bgRaised

                    border.width: 1

                    border.color: dirEdit.activeFocus
                                  ? dlg.t.accent
                                  : dlg.t.lineSubtle
                }

                onTextEdited: {
                    if (dlg.initialized)
                        dlg.api.setOutputDir(text)
                }
            }

            LgBtn {
                text: "浏览"

                onClicked: {
                    dlg.flushEditor()

                    folderPicker.currentFolder =
                        dlg.api.folderUrl(dirEdit.text)

                    folderPicker.open()
                }
            }

            LgBtn {
                text: "新建文件夹"

                onClicked: {
                    dlg.flushEditor()

                    dlg.api.setOutputDir(dirEdit.text)

                    folderNameEdit.text = "子目录"

                    folderNameDialog.open()
                }
            }

            LgBtn {
                text: "打开文件夹"

                onClicked: {
                    dlg.flushEditor()

                    dlg.api.setOutputDir(dirEdit.text)

                    dlg.api.openCurrentDir()
                }
            }
        }

        // 最终操作
        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 2

            spacing: 10

            Item {
                Layout.fillWidth: true
            }

            LgBtn {
                text: "确定生成"

                variant: "primary"

                enabled: dlg.initialized

                onClicked: dlg.acceptGeneration()
            }

            LgBtn {
                text: "返回预览窗口"

                visible: !dlg.quickMode
                enabled: dlg.initialized

                onClicked: dlg.backToPreview()
            }

            LgBtn {
                text: "取消"

                onClicked: dlg.cancelGeneration()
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
            var path = dlg.api.localPath(selectedFolder)

            if (path.length > 0) {
                dirEdit.text = path

                dlg.api.setOutputDir(path)

                // 旧版浏览成功后立即刷新。
                dlg.api.refreshPaths()
            }
        }
    }

    // ------------------------------------------------------------
    // 通用信息提示
    // ------------------------------------------------------------

    Dialog {
        id: messageDialog

        anchors.centerIn: Overlay.overlay

        width: Math.min(440, dlg.width - 80)

        modal: true
        focus: true

        title: dlg.messageTitle

        closePolicy: Popup.CloseOnEscape

        padding: 20

        background: Rectangle {
            color: dlg.t.bgPanel
            radius: dlg.t.rad3

            border.width: 1
            border.color: dlg.t.lineSubtle
        }

        contentItem: ColumnLayout {
            spacing: 18

            Text {
                Layout.fillWidth: true

                text: dlg.messageText

                color: dlg.t.textPrimary
                font.pixelSize: dlg.t.fs3

                textFormat: Text.PlainText
                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "确定"

                    variant: "primary"

                    onClicked: messageDialog.close()
                }
            }
        }

        onClosed: {
            // start() 失败时，告知用户后关闭空窗口。
            if (dlg.token < 0 && !dlg.initialized && dlg.visible)
                dlg.hide()
        }
    }

    // ------------------------------------------------------------
    // 批量设置倍率
    // ------------------------------------------------------------

    Dialog {
        id: multDialog

        anchors.centerIn: Overlay.overlay

        width: 390

        modal: true
        focus: true

        title: "批量设置倍率"

        closePolicy: Popup.CloseOnEscape

        padding: 20

        background: Rectangle {
            color: dlg.t.bgPanel
            radius: dlg.t.rad3

            border.width: 1
            border.color: dlg.t.lineSubtle
        }

        contentItem: ColumnLayout {
            spacing: 14

            Text {
                text: "输入新的倍率值："

                color: dlg.t.textPrimary
                font.pixelSize: dlg.t.fs3
            }

            // QML SpinBox 使用整数存储。
            // 乘以 100，等价于旧 QDoubleSpinBox 的两位小数。
            SpinBox {
                id: multSpin

                Layout.fillWidth: true

                from: 1
                to: 1000000000

                stepSize: 100

                editable: true

                value: 100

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

            Text {
                text: "范围：0.01 ～ 10000000.00"

                color: dlg.t.textTertiary
                font.pixelSize: dlg.t.fs1
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "取消"

                    onClicked: multDialog.close()
                }

                LgBtn {
                    text: "确定"

                    variant: "primary"

                    onClicked: {
                        // 移出焦点，提交 SpinBox 的手工输入。
                        multSpin.focus = false

                        var value = multSpin.value / 100

                        if (dlg.api.batch(
                                "multiplier",
                                value.toFixed(2))) {
                            multDialog.close()
                        }
                    }
                }
            }
        }

        onOpened: multSpin.forceActiveFocus()
    }

    // ------------------------------------------------------------
    // 批量设置容量
    // ------------------------------------------------------------

    Dialog {
        id: billDialog

        anchors.centerIn: Overlay.overlay

        width: 410

        modal: true
        focus: true

        title: "批量设置容量"

        closePolicy: Popup.CloseOnEscape

        padding: 20

        background: Rectangle {
            color: dlg.t.bgPanel
            radius: dlg.t.rad3

            border.width: 1
            border.color: dlg.t.lineSubtle
        }

        function submit() {
            // 旧版非法批量容量不会写入数据。
            dlg.api.batch(
                "billing",
                batchBillEdit.text
            )

            close()
        }

        contentItem: ColumnLayout {
            spacing: 14

            Text {
                text: "输入容量值（留空表示删除容量）："

                color: dlg.t.textPrimary
                font.pixelSize: dlg.t.fs3
            }

            TextField {
                id: batchBillEdit

                Layout.fillWidth: true

                color: dlg.t.textPrimary

                selectByMouse: true

                placeholderText: "留空清除容量"

                onAccepted: billDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "取消"

                    onClicked: billDialog.close()
                }

                LgBtn {
                    text: "确定"

                    variant: "primary"

                    onClicked: billDialog.submit()
                }
            }
        }

        onOpened: {
            batchBillEdit.forceActiveFocus()
            batchBillEdit.selectAll()
        }
    }

    // ------------------------------------------------------------
    // 重置自定义确认
    // ------------------------------------------------------------

    Dialog {
        id: resetDialog

        anchors.centerIn: Overlay.overlay

        width: 430

        modal: true
        focus: true

        title: "确认"

        closePolicy: Popup.CloseOnEscape

        padding: 20

        background: Rectangle {
            color: dlg.t.bgPanel
            radius: dlg.t.rad3

            border.width: 1
            border.color: dlg.t.lineSubtle
        }

        contentItem: ColumnLayout {
            spacing: 18

            Text {
                Layout.fillWidth: true

                text: "清除选中行的所有自定义倍率和容量？"

                color: dlg.t.textPrimary

                font.pixelSize: dlg.t.fs3

                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "否"

                    onClicked: resetDialog.close()
                }

                LgBtn {
                    text: "是"

                    variant: "primary"

                    onClicked: {
                        resetDialog.close()
                        dlg.api.resetCustom()
                    }
                }
            }
        }
    }

    // ------------------------------------------------------------
    // 新建文件夹
    // ------------------------------------------------------------

    Dialog {
        id: folderNameDialog

        anchors.centerIn: Overlay.overlay

        width: 410

        modal: true
        focus: true

        title: "新建文件夹"

        closePolicy: Popup.CloseOnEscape

        padding: 20

        background: Rectangle {
            color: dlg.t.bgPanel
            radius: dlg.t.rad3

            border.width: 1
            border.color: dlg.t.lineSubtle
        }

        function submit() {
            if (folderNameEdit.text.length === 0) {
                close()
                return
            }

            if (dlg.api.createFolder(folderNameEdit.text)) {
                dirEdit.text = dlg.api.outputDir
                close()
            }
        }

        contentItem: ColumnLayout {
            spacing: 14

            Text {
                text: "输入文件夹名称："

                color: dlg.t.textPrimary
                font.pixelSize: dlg.t.fs3
            }

            TextField {
                id: folderNameEdit

                Layout.fillWidth: true

                text: "子目录"

                color: dlg.t.textPrimary

                selectByMouse: true

                onAccepted: folderNameDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "取消"

                    onClicked: folderNameDialog.close()
                }

                LgBtn {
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
