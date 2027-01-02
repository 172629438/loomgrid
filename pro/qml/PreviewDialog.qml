pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../qml_kit"
import "preview_parts"

ApplicationWindow {
    id: root

    // ---------------------------------------------------------------------
    // Existing bridge contract
    // ---------------------------------------------------------------------

    readonly property var bridge: app.preview
    readonly property var v: bridge.view
    readonly property var opts: v.options || ({})

    readonly property var highlightModes: [
        "none", "weekend", "holiday", "grouped"
    ]

    readonly property string defaultTemplate:
        qsTr("{table_no}_{year_month}_负荷曲线")

    readonly property string monthTemplate:
        qsTr("{year_month}_负荷曲线")

    property bool closingInternally: false
    // 关窗动画结束后的放行标志（避免 onClosing 递归拦截）。
    property bool closeAnimatedDone: false
    property real zoomLevel: 1.0
    property string colorKey: ""

    property int lastNormalWidth: 1360
    property int lastNormalHeight: 850
    property int lastNormalX: 0
    property int lastNormalY: 0

    // ---------------------------------------------------------------------
    // Local workspace state
    // ---------------------------------------------------------------------

    property bool settingsExpanded: false
    property bool inspectionExpanded: true
    property bool exportView: false

    property int captionIndex: -1
    property string captionAsset: ""
    property string captionLabel: ""

    property var imageFailures: ({})

    readonly property int navigationDefaultWidth:
        width <= 1200 ? 264 : 272

    readonly property int settingsWidth:
        width < 1200 ? 288 : 304

    readonly property bool busy: !!v.auxBusy

    readonly property bool hasCurrent:
        v.index !== undefined
        && v.index >= 0
        && v.index < (v.count || 0)

    readonly property bool hasImage:
        bridge.imageUrl !== undefined
        && bridge.imageUrl !== null
        && String(bridge.imageUrl).length > 0

    readonly property string imageProblem:
        bridge.imageError
        ? String(bridge.imageError)
        : hasImage && keySurface.chartRef.status === Image.Error
          ? qsTr("预览图像加载失败")
          : ""

    readonly property bool chartReady:
        hasCurrent
        && hasImage
        && keySurface.chartRef.status === Image.Ready
        && imageProblem.length === 0

    readonly property bool previewLoading:
        bridge.active
        && hasCurrent
        && imageProblem.length === 0
        && (!hasImage || keySurface.chartRef.status === Image.Loading
            || keySurface.chartRef.status === Image.Null)

    readonly property string currentCaption: {
        if (!hasCurrent)
            return qsTr("曲线预览")

        if (captionIndex === v.index) {
            if (captionAsset.length > 0 && captionLabel.length > 0) {
                if (captionLabel.indexOf(captionAsset) >= 0)
                    return captionLabel

                return captionAsset + " · " + captionLabel
            }

            if (captionLabel.length > 0)
                return captionLabel

            if (captionAsset.length > 0)
                return captionAsset
        }

        if (v.titlePreview)
            return String(v.titlePreview)

        return qsTr("分组 ") + (v.index + 1)
    }

    readonly property bool popupActive:
        detailDialog.visible
        || confirmDialog.visible
        || inputDialog.visible
        || assetDialog.visible
        || remapDialog.visible
        || keySurface.selectionMenuRef.visible
        || keySurface.templatePopupRef.visible
        || keySurface.dataMenuRef.visible
        || keySurface.peakMenuRef.visible
        || keySurface.chartMenuRef.visible
        || keySurface.sortComboRef.popup.visible
        || keySurface.templateComboRef.popup.visible
        || keySurface.highlightComboRef.popup.visible
        || keySurface.legendComboRef.popup.visible
        || keySurface.provinceComboRef.popup.visible
        || colorDialog.visible
        || folderDialog.visible
        || importDialog.visible
        || exportDialog.visible

    readonly property bool editorFocused:
        activeFocusItem instanceof TextInput
        || activeFocusItem instanceof TextEdit

    readonly property bool workspaceShortcuts:
        visible
        && active
        && !busy
        && !popupActive
        && !editorFocused
        && keySurface.activeFocus

    width: 1360
    height: 850

    minimumWidth: 1000
    minimumHeight: 560

    visible: false

    title: qsTr("负荷曲线预览与设置")

    modality: Qt.WindowModal

    flags: Qt.Window
         | Qt.WindowTitleHint
         | Qt.WindowSystemMenuHint
         | Qt.WindowMinMaxButtonsHint
         | Qt.WindowCloseButtonHint

    color: theme.bg

    palette.window: theme.surface
    palette.windowText: theme.textPrimary
    palette.base: theme.surfaceInput
    palette.text: theme.textPrimary
    palette.button: theme.surfaceRaised
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.placeholderText: theme.textTertiary
    palette.mid: theme.border
    palette.light: theme.borderSubtle
    palette.dark: theme.borderStrong

    // ---------------------------------------------------------------------
    // Helpers
    // ---------------------------------------------------------------------

    function px(token, fallback) {
        if (typeof token === "number" && token > 0)
            return token

        if (token && token.pixelSize !== undefined
                && token.pixelSize > 0)
            return token.pixelSize

        return fallback
    }

    function run(operation, args) {
        bridge.command(operation, args || {})
    }

    function setOption(key, value) {
        run("option", {key: key, value: value})
    }

    function openFor(token, payload) {
        if (!bridge.begin(token, payload))
            return

        closingInternally = false

        settingsExpanded = false
        inspectionExpanded = true
        exportView = false

        keySurface.inspectionTabsRef.currentIndex = 0

        captionIndex = -1
        captionAsset = ""
        captionLabel = ""
        imageFailures = ({})

        const state = bridge.geometryState || ({})

        const savedWidth = Number(state.width)
        const savedHeight = Number(state.height)
        const savedLeft = Number(state.left)

        width = Math.max(
            minimumWidth,
            savedWidth > 0 ? savedWidth : 1360
        )

        height = Math.max(
            minimumHeight,
            savedHeight > 0 ? savedHeight : 850
        )

        if (state.x !== undefined && state.y !== undefined
                && state.x !== -1 && state.y !== -1) {
            x = state.x
            y = state.y
        }

        lastNormalWidth = width
        lastNormalHeight = height
        lastNormalX = x
        lastNormalY = y

        // 旧版本保存的导航宽度通常为 400–460。
        // 不直接沿用旧布局尺寸，避免挤占新版画布。
        keySurface.leftPaneRef.SplitView.preferredWidth =
            savedLeft >= 256 && savedLeft <= 300
            ? savedLeft
            : navigationDefaultWidth

        keySurface.searchFieldRef.text = ""

        keySurface.paramScrollRef.ScrollBar.vertical.position = 0

        fitImage()

        if (state.maximized)
            showMaximized()
        else
            showNormal()

        raise()
        requestActivate()

        keySurface.forceActiveFocus()

        Qt.callLater(function() {
            keySurface.treeListRef.positionViewAtBeginning()
            root.revealCurrent()
            root.updateImageFailure()
        })
    }

    function rememberGeometry() {
        const maximized = visibility === Window.Maximized

        const navigationWidth = keySurface.leftPaneRef.width >= 256
            && keySurface.leftPaneRef.width <= 300
            ? keySurface.leftPaneRef.width
            : keySurface.leftPaneRef.SplitView.preferredWidth

        bridge.saveGeometryState({
            width: maximized ? lastNormalWidth : width,
            height: maximized ? lastNormalHeight : height,
            x: maximized ? lastNormalX : x,
            y: maximized ? lastNormalY : y,
            maximized: maximized,
            left: Math.round(
                Math.max(
                    256,
                    Math.min(300, navigationWidth)
                )
            )
        })
    }

    function finish(accept) {
        keySurface.forceActiveFocus()
        rememberGeometry()
        bridge.finish(accept)
    }

    function rememberRow(row) {
        if (!row || row.parentRow)
            return

        if (row.groupIndex !== v.index)
            return

        captionIndex = row.groupIndex
        captionAsset = row.assetName || ""
        captionLabel = row.labelText || ""
    }

    function revealCurrent() {
        if (!hasCurrent)
            return

        const p = bridge.tree.positionOf(v.index)

        if (p < 0)
            return

        if (!exportView)
            keySurface.treeListRef.positionViewAtIndex(p, ListView.Contain)

        const item = keySurface.treeListRef.itemAtIndex(p)

        if (item)
            rememberRow(item)
    }

    function navigate(index) {
        if (busy || index < 0 || index >= v.count)
            return

        keySurface.forceActiveFocus()

        run("navigate", {index: index})

        Qt.callLater(revealCurrent)
    }

    function help(topic) {
        run("help", {topic: topic})
    }

    function info(title, text) {
        detailDialog.title = title
        detailText.text = text
        detailDialog.open()
    }

    function ask(title, message, operation, args) {
        confirmDialog.title = title
        confirmText.text = message
        confirmDialog.operation = operation
        confirmDialog.argumentsMap = args || {}
        confirmDialog.open()
    }

    function input(operation, title, initial) {
        inputDialog.operation = operation
        inputDialog.title = title
        inputField.text = initial || ""
        inputDialog.open()

        Qt.callLater(function() {
            inputField.forceActiveFocus()
            inputField.selectAll()
        })
    }

    function scopeApply(kind, scope) {
        keySurface.forceActiveFocus()

        const op = kind === "mult" ? "applyMult" : "applyBill"
        const count = v.checkedCount || 0

        if (scope === "current") {
            run(op, {scope: scope})
            return
        }

        if (scope === "selected" && count === 0) {
            info(qsTr("提示"), qsTr("没有选中任何分组"))
            return
        }

        if (kind === "mult") {
            if (scope === "selected") {
                ask(
                    qsTr("批量设置倍率"),
                    qsTr("将倍率 ") + v.mult
                    + qsTr(" 应用到选中的 ") + count + qsTr(" 个分组？"),
                    op, {scope: scope}
                )
            } else {
                ask(
                    qsTr("全局应用"),
                    qsTr("将倍率 ") + v.mult
                    + qsTr(" 应用到所有分组（将清除所有自定义倍率）？"),
                    op, {scope: scope}
                )
            }
        } else {
            const action = v.billEnabled ? qsTr("设置容量") : qsTr("清除容量")

            if (scope === "selected") {
                ask(
                    qsTr("批量") + action,
                    qsTr("将") + action + qsTr("应用到选中的 ")
                    + count + qsTr(" 个分组？"),
                    op, {scope: scope}
                )
            } else {
                ask(
                    qsTr("全局") + action,
                    qsTr("将") + action
                    + qsTr("应用到所有分组（将清除所有自定义容量）？"),
                    op, {scope: scope}
                )
            }
        }
    }

    function selectHighlight(i) {
        if (i < 0 || i > 3)
            return

        if (i >= 2 && !bridge.holidayAvailable)
            return

        setOption("highlight_mode", highlightModes[i])
    }

    function chooseColor(key, title) {
        colorKey = key
        colorDialog.title = title

        const defaults = {
            weekday_color: "#FFFFFF",
            weekend_color: "#E8F4FF",
            holiday_color: "#FFE8E8"
        }

        colorDialog.selectedColor =
            opts[key] || defaults[key] || "#FFFFFF"

        colorDialog.open()
    }

    function fitImage() {
        zoomLevel = 1.0

        Qt.callLater(function() {
            keySurface.imageFlickRef.cancelFlick()
            keySurface.imageFlickRef.contentX = 0
            keySurface.imageFlickRef.contentY = 0
            keySurface.imageFlickRef.returnToBounds()
        })
    }

    function zoomBy(factor) {
        if (!hasImage || factor <= 0 || !isFinite(factor))
            return

        const next = Math.max(
            0.1,
            Math.min(10, zoomLevel * factor)
        )

        if (Math.abs(next - zoomLevel) < 0.000001)
            return

        keySurface.imageFlickRef.cancelFlick()

        const oldW = Math.max(1, keySurface.imageFlickRef.contentWidth)
        const oldH = Math.max(1, keySurface.imageFlickRef.contentHeight)

        const cx = (keySurface.imageFlickRef.contentX + keySurface.imageFlickRef.width / 2) / oldW
        const cy = (keySurface.imageFlickRef.contentY + keySurface.imageFlickRef.height / 2) / oldH

        zoomLevel = next

        Qt.callLater(function() {
            const maxX = Math.max(
                0, keySurface.imageFlickRef.contentWidth - keySurface.imageFlickRef.width
            )

            const maxY = Math.max(
                0, keySurface.imageFlickRef.contentHeight - keySurface.imageFlickRef.height
            )

            keySurface.imageFlickRef.contentX = Math.max(
                0,
                Math.min(
                    maxX,
                    cx * keySurface.imageFlickRef.contentWidth - keySurface.imageFlickRef.width / 2
                )
            )

            keySurface.imageFlickRef.contentY = Math.max(
                0,
                Math.min(
                    maxY,
                    cy * keySurface.imageFlickRef.contentHeight - keySurface.imageFlickRef.height / 2
                )
            )

            keySurface.imageFlickRef.returnToBounds()
        })
    }

    function updateNormalGeometry() {
        if (visibility === Window.Windowed) {
            lastNormalWidth = width
            lastNormalHeight = height
            lastNormalX = x
            lastNormalY = y
        }
    }

    function updateImageFailure() {
        if (!bridge.active || !hasCurrent)
            return

        const index = String(v.index)
        const message = imageProblem

        if (message.length > 0) {
            if (imageFailures[index] === message)
                return

            const next = Object.assign({}, imageFailures)
            next[index] = message
            imageFailures = next
        } else if (chartReady && imageFailures[index] !== undefined) {
            const next = Object.assign({}, imageFailures)
            delete next[index]
            imageFailures = next
        }
    }

    function toggleSettings() {
        keySurface.forceActiveFocus()

        if (exportView) {
            exportView = false
            settingsExpanded = true
        } else {
            settingsExpanded = !settingsExpanded
        }

        Qt.callLater(revealCurrent)
    }

    function toggleExportView() {
        keySurface.forceActiveFocus()
        exportView = !exportView
        fitImage()

        if (!exportView)
            Qt.callLater(revealCurrent)
    }

    function openAssets() {
        if (!v.assets || !v.assets.length) {
            info(qsTr("提示"), qsTr("没有识别到任何表号"))
            return
        }

        assetDialog.chosen = ({})
        assetDialog.open()
    }

    function exportCurrentTemplate() {
        if (!v.templateName) {
            info(
                qsTr("提示"),
                qsTr("请先从模板列表中选择一个模板再导出。")
            )
            return
        }

        if (v.outputUrl)
            exportDialog.currentFolder = v.outputUrl

        exportDialog.open()
    }

    function browseOutput() {
        if (v.outputUrl)
            folderDialog.currentFolder = v.outputUrl

        folderDialog.open()
    }

    function showRemap() {
        remapDialog.open()
    }

    // ---------------------------------------------------------------------
    // Window lifecycle
    // ---------------------------------------------------------------------

    onWidthChanged: updateNormalGeometry()
    onHeightChanged: updateNormalGeometry()
    onXChanged: updateNormalGeometry()
    onYChanged: updateNormalGeometry()

    onClosing: function(close) {
        // 隐藏状态下允许 Qt 的退出广播正常关闭顶层窗口。
        if (!visible) {
            close.accepted = true
            return
        }

        if (!closingInternally && bridge.active) {
            close.accepted = false
            finish(false)
            return
        }

        // 普通关闭：先播 150ms 退场，再真正 close。
        if (!closeAnimatedDone && theme.motionOn) {
            close.accepted = false
            windowFade.leave()
            return
        }

        close.accepted = true
    }

    onVisibleChanged: {
        if (visible) {
            closeAnimatedDone = false
            windowFade.enter()
        }
    }

    LgWindowFade {
        id: windowFade

        target: root.contentItem
        inDuration: 240
        outDuration: 150
    }

    Connections {
        target: windowFade

        function onFinished() {
            if (root.visible)
                root.hide()

            if (!root.visible)
                root.closeAnimatedDone = true
        }
    }

    Connections {
        target: root.bridge

        function onNotice(title, message) {
            root.info(title, message)
        }

        function onPrompt(operation, title, initialText) {
            root.input(operation, title, initialText)
        }

        function onDismiss() {
            root.closingInternally = true

            detailDialog.close()
            inputDialog.close()
            confirmDialog.close()
            assetDialog.close()
            remapDialog.close()

            keySurface.selectionMenuRef.close()
            keySurface.templatePopupRef.close()
            keySurface.dataMenuRef.close()
            keySurface.peakMenuRef.close()
            keySurface.chartMenuRef.close()

            keySurface.sortComboRef.popup.close()
            keySurface.templateComboRef.popup.close()
            keySurface.highlightComboRef.popup.close()
            keySurface.legendComboRef.popup.close()
            keySurface.provinceComboRef.popup.close()

            colorDialog.close()
            folderDialog.close()
            importDialog.close()
            exportDialog.close()

            // 退场动画结束后再 hide；reduced-motion 时直接 hide。
            if (theme.motionOn && root.visible)
                windowFade.leave()
            else
                root.hide()
        }

        function onImageChanged() {
            root.fitImage()

            Qt.callLater(function() {
                root.updateImageFailure()
                root.revealCurrent()
            })
        }
    }

    // ---------------------------------------------------------------------
    // Fluent workspace controls
    // ---------------------------------------------------------------------
















    // ---------------------------------------------------------------------
    // Context-sensitive shortcuts
    // ---------------------------------------------------------------------

    Shortcut {
        sequence: "Ctrl+1"

        context: Qt.WindowShortcut

        enabled: root.workspaceShortcuts && root.hasCurrent

        onActivated: root.selectHighlight(0)
    }

    Shortcut {
        sequence: "Ctrl+2"

        context: Qt.WindowShortcut

        enabled: root.workspaceShortcuts && root.hasCurrent

        onActivated: root.selectHighlight(1)
    }

    Shortcut {
        sequence: "Ctrl+3"

        context: Qt.WindowShortcut

        enabled: root.workspaceShortcuts
                 && root.hasCurrent
                 && root.bridge.holidayAvailable

        onActivated: root.selectHighlight(2)
    }

    Shortcut {
        sequence: "Ctrl+4"

        context: Qt.WindowShortcut

        enabled: root.workspaceShortcuts
                 && root.hasCurrent
                 && root.bridge.holidayAvailable

        onActivated: root.selectHighlight(3)
    }

    Shortcut {
        sequence: "Ctrl+P"

        context: Qt.WindowShortcut

        enabled: root.visible
                 && root.active
                 && !root.busy
                 && !root.popupActive
                 && !root.editorFocused

        onActivated: root.run("professional")
    }

    Shortcut {
        sequence: "Escape"

        context: Qt.WindowShortcut

        enabled: root.visible
                 && root.active
                 && !root.popupActive

        onActivated: {
            if (root.exportView) {
                root.toggleExportView()
                return
            }

            if (root.editorFocused) {
                keySurface.forceActiveFocus()
                return
            }

            root.finish(false)
        }
    }

    // ---------------------------------------------------------------------
    // Native dialogs
    // ---------------------------------------------------------------------

    Native.ColorDialog {
        id: colorDialog

        onAccepted: {
            root.setOption(
                root.colorKey,
                selectedColor.toString()
            )
        }
    }

    Native.FolderDialog {
        id: folderDialog

        title: qsTr("选择输出目录")

        onAccepted: {
            root.run("output", {
                value: selectedFolder.toString()
            })
        }
    }

    Native.FileDialog {
        id: importDialog

        title: qsTr("导入模板")

        fileMode: Native.FileDialog.OpenFile

        nameFilters: [qsTr("JSON 文件 (*.json)")]

        onAccepted: {
            root.run("readTemplate", {
                value: selectedFile.toString()
            })
        }
    }

    Native.FileDialog {
        id: exportDialog

        title: qsTr("导出模板")

        fileMode: Native.FileDialog.SaveFile

        defaultSuffix: "json"
        nameFilters: [qsTr("JSON 文件 (*.json)")]

        onAccepted: {
            root.run("exportTemplate", {
                value: selectedFile.toString()
            })
        }
    }

    // ---------------------------------------------------------------------
    // Workspace dialogs
    // ---------------------------------------------------------------------

    Dialog {
        id: detailDialog
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        anchors.centerIn: parent

        modal: true

        width: Math.min(root.width - 80, 720)
        height: Math.min(root.height - 100, 450)

        padding: 16

        standardButtons: Dialog.Ok

        contentItem: ScrollView {
            clip: true

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            TextArea {
                Accessible.name: qsTr("详情")
                id: detailText

                textFormat: TextEdit.PlainText

                readOnly: true
                selectByMouse: true
                wrapMode: TextEdit.Wrap

                color: theme.textPrimary

                font.pixelSize: root.px(theme.fBody, 13)

                background: Rectangle {
                    color: theme.surfaceSubtle
                    radius: theme.radiusCtl
                }
            }
        }
    }

    Dialog {
        id: confirmDialog
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        property string operation: ""
        property var argumentsMap: ({})

        anchors.centerIn: parent

        modal: true
        width: Math.min(450, root.width - 80)

        padding: 20

        standardButtons: Dialog.Yes | Dialog.No

        contentItem: Label {
            id: confirmText

            wrapMode: Text.Wrap
            textFormat: Text.PlainText

            color: theme.textPrimary
            font.pixelSize: root.px(theme.fBody, 13)
        }

        onAccepted: root.run(operation, argumentsMap)
    }

    Dialog {
        id: inputDialog
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        property string operation: ""

        anchors.centerIn: parent

        modal: true
        width: Math.min(450, root.width - 80)

        padding: 20

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: ColumnLayout {
            spacing: 10

            BodyLabel {
                host: root
                text: inputDialog.operation === "newFolder"
                    ? qsTr("输入文件夹名称:")
                    : qsTr("输入模板名称:")
            }

            Field {
                host: root
                id: inputField

                Layout.fillWidth: true

                onAccepted: inputDialog.accept()
            }
        }

        onAccepted: {
            root.run(operation, {value: inputField.text})
        }
    }

    AssetDialog {
        id: assetDialog
        host: root
    }

    Dialog {
        id: remapDialog
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        anchors.centerIn: parent

        title: qsTr("重新映射")

        modal: true

        width: Math.min(460, root.width - 80)

        padding: 20

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: Label {
            text: qsTr("将退出当前预览，不生成图表。")
                + qsTr("\n\n请在主窗口重新进入字段映射，")
                + qsTr("检查表号、日期、时间点及负荷字段后再进行预览。")

            color: theme.textPrimary

            font.pixelSize: root.px(theme.fBody, 13)

            textFormat: Text.PlainText
            wrapMode: Text.Wrap
        }

        onAccepted: root.finish(false)
    }

    // ---------------------------------------------------------------------
    // Main workspace
    // ---------------------------------------------------------------------

    KeySurface {
        id: keySurface
        host: root
        importDialog: importDialog
    }
}
