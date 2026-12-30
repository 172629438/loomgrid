pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../qml_kit"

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
        "{table_no}_{year_month}_负荷曲线"

    readonly property string monthTemplate:
        "{year_month}_负荷曲线"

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
        : hasImage && chart.status === Image.Error
          ? "预览图像加载失败"
          : ""

    readonly property bool chartReady:
        hasCurrent
        && hasImage
        && chart.status === Image.Ready
        && imageProblem.length === 0

    readonly property bool previewLoading:
        bridge.active
        && hasCurrent
        && imageProblem.length === 0
        && (!hasImage || chart.status === Image.Loading
            || chart.status === Image.Null)

    readonly property string currentCaption: {
        if (!hasCurrent)
            return "曲线预览"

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

        return "分组 " + (v.index + 1)
    }

    readonly property bool popupActive:
        detailDialog.visible
        || confirmDialog.visible
        || inputDialog.visible
        || assetDialog.visible
        || remapDialog.visible
        || selectionMenu.visible
        || templatePopup.visible
        || dataMenu.visible
        || peakMenu.visible
        || chartMenu.visible
        || sortCombo.popup.visible
        || templateCombo.popup.visible
        || highlightCombo.popup.visible
        || legendCombo.popup.visible
        || provinceCombo.popup.visible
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

    title: "负荷曲线预览与设置"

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

        inspectionTabs.currentIndex = 0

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
        leftPane.SplitView.preferredWidth =
            savedLeft >= 256 && savedLeft <= 300
            ? savedLeft
            : navigationDefaultWidth

        searchField.text = ""

        paramScroll.ScrollBar.vertical.position = 0

        fitImage()

        if (state.maximized)
            showMaximized()
        else
            showNormal()

        raise()
        requestActivate()

        keySurface.forceActiveFocus()

        Qt.callLater(function() {
            treeList.positionViewAtBeginning()
            root.revealCurrent()
            root.updateImageFailure()
        })
    }

    function rememberGeometry() {
        const maximized = visibility === Window.Maximized

        const navigationWidth = leftPane.width >= 256
            && leftPane.width <= 300
            ? leftPane.width
            : leftPane.SplitView.preferredWidth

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
            treeList.positionViewAtIndex(p, ListView.Contain)

        const item = treeList.itemAtIndex(p)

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
            info("提示", "没有选中任何分组")
            return
        }

        if (kind === "mult") {
            if (scope === "selected") {
                ask(
                    "批量设置倍率",
                    "将倍率 " + v.mult
                    + " 应用到选中的 " + count + " 个分组？",
                    op, {scope: scope}
                )
            } else {
                ask(
                    "全局应用",
                    "将倍率 " + v.mult
                    + " 应用到所有分组（将清除所有自定义倍率）？",
                    op, {scope: scope}
                )
            }
        } else {
            const action = v.billEnabled ? "设置容量" : "清除容量"

            if (scope === "selected") {
                ask(
                    "批量" + action,
                    "将" + action + "应用到选中的 "
                    + count + " 个分组？",
                    op, {scope: scope}
                )
            } else {
                ask(
                    "全局" + action,
                    "将" + action
                    + "应用到所有分组（将清除所有自定义容量）？",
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
            imageFlick.cancelFlick()
            imageFlick.contentX = 0
            imageFlick.contentY = 0
            imageFlick.returnToBounds()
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

        imageFlick.cancelFlick()

        const oldW = Math.max(1, imageFlick.contentWidth)
        const oldH = Math.max(1, imageFlick.contentHeight)

        const cx = (imageFlick.contentX + imageFlick.width / 2) / oldW
        const cy = (imageFlick.contentY + imageFlick.height / 2) / oldH

        zoomLevel = next

        Qt.callLater(function() {
            const maxX = Math.max(
                0, imageFlick.contentWidth - imageFlick.width
            )

            const maxY = Math.max(
                0, imageFlick.contentHeight - imageFlick.height
            )

            imageFlick.contentX = Math.max(
                0,
                Math.min(
                    maxX,
                    cx * imageFlick.contentWidth - imageFlick.width / 2
                )
            )

            imageFlick.contentY = Math.max(
                0,
                Math.min(
                    maxY,
                    cy * imageFlick.contentHeight - imageFlick.height / 2
                )
            )

            imageFlick.returnToBounds()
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
            info("提示", "没有识别到任何表号")
            return
        }

        assetDialog.chosen = ({})
        assetDialog.open()
    }

    function exportCurrentTemplate() {
        if (!v.templateName) {
            info(
                "提示",
                "请先从模板列表中选择一个模板再导出。"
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

            selectionMenu.close()
            templatePopup.close()
            dataMenu.close()
            peakMenu.close()
            chartMenu.close()

            sortCombo.popup.close()
            templateCombo.popup.close()
            highlightCombo.popup.close()
            legendCombo.popup.close()
            provinceCombo.popup.close()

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

    component B: Button {
        id: button

        property bool primary: false
        property bool quiet: false
        property bool selected: false
        property bool compactButton: false

        property string hint: ""
        property string displayText: text

        implicitWidth: Math.max(
            compactButton ? 28 : 32,
            contentItem.implicitWidth + leftPadding + rightPadding
        )

        implicitHeight: primary
            ? theme.primaryHeight
            : theme.controlHeight

        leftPadding: compactButton ? 5 : 12
        rightPadding: compactButton ? 5 : 12
        topPadding: 0
        bottomPadding: 0

        hoverEnabled: true
        focusPolicy: Qt.StrongFocus

        font.pixelSize: compactButton
            ? root.px(theme.fCaption, 12)
            : root.px(theme.fControl, 13)

        font.weight: primary ? Font.DemiBold : Font.Medium

        readonly property int motionDur: theme.motionOn
            ? (theme.motionHover || theme.dur1) : 0

        // 预览窗 30+ 个动作按钮共用：只改表面明度 + 文字下沉 1px，不缩放。

        ToolTip.visible: hovered && hint.length > 0
        ToolTip.text: hint
        ToolTip.delay: 450

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!button.enabled)
                    return button.quiet
                        ? theme.transparent
                        : theme.disabledBg

                // 主按钮由下方渐变层绘制（上亮下暗）；这里只负责其余变体。
                if (button.primary)
                    return theme.transparent

                if (button.down)
                    return theme.surfacePressed

                if (button.selected)
                    return button.hovered
                        ? theme.selectionHover
                        : theme.selection

                if (button.hovered)
                    return theme.surfaceHover

                return button.quiet
                    ? theme.transparent
                    : theme.surfaceRaised
            }

            border.width: button.primary || button.quiet ? 0 : 1

            border.color: {
                if (button.primary || button.quiet)
                    return theme.transparent

                if (button.selected)
                    return theme.accent

                return button.hovered
                    ? theme.borderStrong
                    : theme.border
            }

            Behavior on color {
                ColorAnimation { duration: button.motionDur }
            }

            Behavior on border.color {
                ColorAnimation { duration: button.motionDur }
            }

            // 主按钮材质：竖向强调色渐变 + 悬停提亮/按下压暗覆层。
            Rectangle {
                anchors.fill: parent
                radius: theme.radiusCtl
                visible: button.enabled && button.primary
                gradient: Gradient {
                    GradientStop { position: 0.0; color: theme.accentTop }
                    GradientStop { position: 1.0; color: theme.accentBottom }
                }

                Rectangle {
                    anchors.fill: parent
                    radius: theme.radiusCtl
                    color: button.down ? theme.accentPressed : theme.accentHover
                    opacity: button.down ? theme.accentPressAlpha
                           : button.hovered ? theme.accentHoverAlpha : 0

                    Behavior on opacity {
                        NumberAnimation {
                            duration: button.motionDur
                            easing.type: Easing.OutCubic
                        }
                    }
                }
            }

            // 顶部 1px 高光：主按钮用强调色亮光，次按钮用极淡的刻线。
            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.leftMargin: theme.radiusCtl
                anchors.rightMargin: theme.radiusCtl
                height: 1
                color: button.primary ? theme.accentEdge : theme.edgeLight
                visible: button.enabled && !button.quiet
                opacity: button.primary ? (button.down ? 0.35 : 0.9)
                        : (button.down ? 0.25 : 0.85)

                Behavior on opacity {
                    NumberAnimation { duration: button.motionDur }
                }
            }

            // 独立焦点环：2px 间隙 + 2px 描边，不挤压文字。
            Rectangle {
                anchors.fill: parent
                anchors.margins: -4
                visible: opacity > 0.01
                opacity: button.enabled && button.visualFocus ? 1 : 0
                radius: theme.radiusCtl + 4
                color: theme.transparent
                border.width: theme.focusRingWidth
                border.color: theme.focus

                Behavior on opacity {
                    NumberAnimation {
                        duration: button.motionDur
                        easing.type: Easing.OutCubic
                    }
                }
            }
        }

        contentItem: Text {
            text: button.displayText
            font: button.font

            color: !button.enabled
                ? theme.textDisabled
                : button.primary
                  ? theme.onAccent
                  : button.selected
                    ? theme.accent
                    : theme.textPrimary

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
            textFormat: Text.PlainText

            Behavior on color {
                ColorAnimation { duration: button.motionDur }
            }

            // 按下时文字随按钮下沉 1px。
            transform: Translate {
                y: button.enabled && button.down ? theme.pressShift : 0

                Behavior on y {
                    NumberAnimation {
                        duration: button.motionDur
                        easing.type: Easing.OutCubic
                    }
                }
            }
        }
    }

    component HelpButton: B {
        implicitWidth: 28

        text: "?"
        quiet: true

        leftPadding: 4
        rightPadding: 4

        hint: "查看说明"

        Accessible.name: "查看说明"
    }

    component BodyLabel: Label {
        color: theme.textPrimary
        font.pixelSize: root.px(theme.fBody, 13)
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    component Muted: Label {
        color: theme.textSecondary
        font.pixelSize: root.px(theme.fCaption, 12)
        verticalAlignment: Text.AlignVCenter
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }

    component Warning: Label {
        color: theme.warn
        font.pixelSize: root.px(theme.fCaption, 12)
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }

    component SectionTitle: Label {
        color: theme.textPrimary
        font.pixelSize: root.px(theme.fSectionTitle, 14)
        font.weight: Font.DemiBold
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    component Rule: Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 1
        Layout.minimumHeight: 1
        Layout.maximumHeight: 1

        color: theme.borderSubtle
    }

    component VerticalRule: Rectangle {
        Layout.preferredWidth: 1
        Layout.minimumWidth: 1
        Layout.maximumWidth: 1

        Layout.preferredHeight: 20
        Layout.alignment: Qt.AlignVCenter

        color: theme.borderSubtle
    }

    component Field: LgTextField {
        id: field

        implicitHeight: theme.inputHeight

        leftPadding: 10
        rightPadding: 10

        selectByMouse: true
        hoverEnabled: true

        color: enabled ? theme.textPrimary : theme.textDisabled
        placeholderTextColor: theme.textTertiary

        font.pixelSize: root.px(theme.fControl, 13)

        background: Rectangle {
            radius: theme.radiusCtl

            color: field.enabled
                ? theme.surfaceInput
                : theme.disabledBg

            border.width: 1

            border.color: field.activeFocus
                ? theme.focus
                : field.hovered
                  ? theme.borderStrong
                  : theme.border

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                anchors.leftMargin: 2
                anchors.rightMargin: 2

                height: 2
                radius: 1

                visible: field.activeFocus
                color: theme.accent
            }
        }
    }

    component Choice: LgCombo {
        implicitHeight: theme.controlHeight

        font.pixelSize: root.px(theme.fControl, 13)

        hoverEnabled: true

        wheelEnabled: false
    }

    component Check: LgCheck {
        implicitHeight: theme.controlHeight

        font.pixelSize: root.px(theme.fControl, 13)

        hoverEnabled: true

        leftPadding: 0
        rightPadding: 2
    }

    component ColorChip: Button {
        id: chip

        property color chipColor: "white"
        property string hint: ""

        implicitWidth: 28
        implicitHeight: 26

        padding: 0

        hoverEnabled: true
        focusPolicy: Qt.StrongFocus

        ToolTip.visible: hovered && hint.length > 0
        ToolTip.text: hint + " · " + String(chipColor)
        ToolTip.delay: 350

        Accessible.name: hint

        background: Rectangle {
            radius: theme.radiusCtl

            color: chip.chipColor

            border.width: chip.hovered || chip.visualFocus ? 2 : 1

            border.color: chip.hovered || chip.visualFocus
                ? theme.accent
                : theme.borderStrong
        }
    }

    component ScopeButtons: RowLayout {
        id: scopeButtons

        required property string kind

        Layout.fillWidth: true

        spacing: 3

        B {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            compactButton: true
            leftPadding: 3
            rightPadding: 3

            text: "应用至当前"

            enabled: root.hasCurrent

            onClicked: root.scopeApply(
                scopeButtons.kind, "current"
            )
        }

        B {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            compactButton: true
            leftPadding: 3
            rightPadding: 3

            text: "应用至勾选"

            onClicked: root.scopeApply(
                scopeButtons.kind, "selected"
            )
        }

        B {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            compactButton: true
            leftPadding: 3
            rightPadding: 3

            text: "应用至全部"

            onClicked: root.scopeApply(
                scopeButtons.kind, "all"
            )
        }

        B {
            Layout.preferredWidth: 36

            compactButton: true
            quiet: true

            leftPadding: 2
            rightPadding: 2

            text: "撤销"

            onClicked: root.run(
                scopeButtons.kind === "mult"
                ? "undoMult" : "undoBill"
            )
        }
    }

    component TemplateEditor: ColumnLayout {
        id: editor

        required property string operation
        required property string heading
        required property string currentValue

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        spacing: 7

        BodyLabel {
            Layout.fillWidth: true

            text: editor.heading
            font.weight: Font.DemiBold
        }

        Muted {
            Layout.fillWidth: true

            text: "变量：{表号} {年月} {资产} {工作表}"
        }

        Field {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            text: editor.currentValue

            onTextEdited: {
                root.run(editor.operation, {value: text})
            }
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 6

            B {
                Layout.fillWidth: true

                text: "表号-年月"

                onClicked: root.run(editor.operation, {
                    value: root.defaultTemplate
                })
            }

            B {
                Layout.fillWidth: true

                text: "年月"

                onClicked: root.run(editor.operation, {
                    value: root.monthTemplate
                })
            }
        }
    }

    component InspectionTab: TabButton {
        id: inspectionTab

        implicitHeight: 35

        leftPadding: 12
        rightPadding: 12

        hoverEnabled: true

        font.pixelSize: root.px(theme.fControl, 13)
        font.weight: checked ? Font.DemiBold : Font.Normal

        background: Rectangle {
            color: inspectionTab.hovered
                ? theme.surfaceHover
                : theme.transparent

            Behavior on color {
                ColorAnimation { duration: theme.motionOn ? theme.dur1 : 0 }
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                anchors.leftMargin: 10
                anchors.rightMargin: 10

                height: theme.indicatorHeight
                radius: theme.indicatorRadius

                // 选中下划线：从中间向两侧展开 + 淡入，不再硬切。
                visible: opacity > 0.01
                opacity: inspectionTab.checked ? 1 : 0
                scale: inspectionTab.checked ? 1 : 0.6
                transformOrigin: Item.Bottom

                color: theme.accentTop

                Behavior on opacity {
                    NumberAnimation { duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0; easing.type: Easing.OutCubic }
                }

                Behavior on scale {
                    NumberAnimation { duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0; easing.type: Easing.OutCubic }
                }
            }

            Rectangle {
                anchors.fill: parent
                anchors.margins: 2

                visible: inspectionTab.visualFocus

                color: theme.transparent
                radius: theme.radiusCtl

                border.width: 1
                border.color: theme.focus
            }
        }

        contentItem: Text {
            text: inspectionTab.text
            font: inspectionTab.font

            color: inspectionTab.checked
                ? theme.accent
                : theme.textSecondary

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
    }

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

        title: "选择输出目录"

        onAccepted: {
            root.run("output", {
                value: selectedFolder.toString()
            })
        }
    }

    Native.FileDialog {
        id: importDialog

        title: "导入模板"

        fileMode: Native.FileDialog.OpenFile

        nameFilters: ["JSON 文件 (*.json)"]

        onAccepted: {
            root.run("readTemplate", {
                value: selectedFile.toString()
            })
        }
    }

    Native.FileDialog {
        id: exportDialog

        title: "导出模板"

        fileMode: Native.FileDialog.SaveFile

        defaultSuffix: "json"
        nameFilters: ["JSON 文件 (*.json)"]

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
                text: inputDialog.operation === "newFolder"
                    ? "输入文件夹名称:"
                    : "输入模板名称:"
            }

            Field {
                id: inputField

                Layout.fillWidth: true

                onAccepted: inputDialog.accept()
            }
        }

        onAccepted: {
            root.run(operation, {value: inputField.text})
        }
    }

    Dialog {
        id: assetDialog
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        property var chosen: ({})

        anchors.centerIn: parent

        title: "按表号多选"

        modal: true

        width: 420
        height: Math.min(540, root.height - 80)

        padding: 16

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: ColumnLayout {
            spacing: 8

            BodyLabel {
                text: "勾选表号:"
            }

            Rule {}

            ListView {
                id: assetList

                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 0

                clip: true

                model: root.v.assets || []

                boundsBehavior: Flickable.StopAtBounds

                ScrollBar.vertical: ScrollBar {}

                delegate: Check {
                    required property int index
                    required property string modelData

                    width: assetList.width - 12

                    text: modelData

                    checked: !!assetDialog.chosen[index]

                    onClicked: {
                        const next = Object.assign(
                            {}, assetDialog.chosen
                        )

                        next[index] = checked
                        assetDialog.chosen = next
                    }
                }
            }
        }

        onAccepted: {
            const selected = []
            const assets = root.v.assets || []

            for (let i = 0; i < assets.length; ++i) {
                if (chosen[i])
                    selected.push(assets[i])
            }

            root.run("assets", {assets: selected})
        }
    }

    Dialog {
        id: remapDialog
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        anchors.centerIn: parent

        title: "重新映射"

        modal: true

        width: Math.min(460, root.width - 80)

        padding: 20

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: Label {
            text: "将退出当前预览，不生成图表。"
                + "\n\n请在主窗口重新进入字段映射，"
                + "检查表号、日期、时间点及负荷字段后再进行预览。"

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

    Item {
        id: keySurface

        anchors.fill: parent

        focus: true

        Keys.priority: Keys.AfterItem

        Keys.onPressed: function(event) {
            if (!root.workspaceShortcuts)
                return

            if (event.modifiers !== Qt.NoModifier)
                return

            if (event.key === Qt.Key_Left) {
                root.navigate(root.v.index - 1)
                event.accepted = true
            } else if (event.key === Qt.Key_Right) {
                root.navigate(root.v.index + 1)
                event.accepted = true
            }
        }

        ColumnLayout {
            anchors.fill: parent

            spacing: 0

            // =============================================================
            // 1. Workflow steps — 44
            // =============================================================

            Rectangle {
                id: workflowBar

                Layout.fillWidth: true
                Layout.preferredHeight: 44
                Layout.minimumHeight: 44
                Layout.maximumHeight: 44

                color: theme.surface

                RowLayout {
                    anchors.centerIn: parent

                    spacing: 14

                    Repeater {
                        model: [
                            "字段映射",
                            "曲线预览",
                            "生成确认",
                            "生成"
                        ]

                        delegate: RowLayout {
                            id: step

                            required property int index
                            required property string modelData

                            spacing: 8

                            Rectangle {
                                Layout.preferredWidth: 22
                                Layout.preferredHeight: 22

                                radius: 11

                                color: step.index === 1
                                    ? theme.accent
                                    : step.index === 0
                                      ? theme.selection
                                      : theme.surfaceSubtle

                                border.width: step.index > 1 ? 1 : 0
                                border.color: theme.border

                                Text {
                                    anchors.centerIn: parent

                                    text: String(step.index + 1)

                                    color: step.index === 1
                                        ? theme.onAccent
                                        : step.index === 0
                                          ? theme.accent
                                          : theme.textSecondary

                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                }
                            }

                            BodyLabel {
                                text: step.modelData

                                color: step.index === 1
                                    ? theme.accent
                                    : step.index === 0
                                      ? theme.textPrimary
                                      : theme.textSecondary

                                font.weight: step.index === 1
                                    ? Font.DemiBold
                                    : Font.Normal
                            }

                            Rectangle {
                                visible: step.index < 3

                                Layout.leftMargin: 6

                                Layout.preferredWidth:
                                    root.width >= 1200 ? 68 : 40

                                Layout.preferredHeight: 1

                                color: step.index === 0
                                    ? theme.accent
                                    : theme.border
                            }
                        }
                    }
                }

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom

                    height: 1
                    color: theme.borderSubtle
                }
            }

            // =============================================================
            // 2. Group context and global commands — 44
            // =============================================================

            Rectangle {
                id: contextBar

                Layout.fillWidth: true
                Layout.preferredHeight: 44
                Layout.minimumHeight: 44
                Layout.maximumHeight: 44

                color: theme.surface

                RowLayout {
                    anchors.fill: parent

                    anchors.leftMargin: 16
                    anchors.rightMargin: 12

                    spacing: 8

                    enabled: !root.busy

                    Label {
                        id: groupCaption

                        Layout.fillWidth: true
                        Layout.minimumWidth: 100

                        text: root.currentCaption
                        textFormat: Text.PlainText

                        color: theme.textPrimary

                        font.pixelSize: 16
                        font.weight: Font.DemiBold

                        elide: Text.ElideRight

                        verticalAlignment: Text.AlignVCenter

                        ToolTip.visible: captionHover.hovered && truncated
                        ToolTip.text: text
                        ToolTip.delay: 400

                        HoverHandler {
                            id: captionHover
                        }
                    }

                    B {
                        text: "←"
                        displayText: "←  上一组"

                        quiet: true

                        hint: "上一组（←）"

                        enabled: root.v.index > 0

                        onClicked: root.navigate(root.v.index - 1)
                    }

                    BodyLabel {
                        Layout.preferredWidth: 78

                        text: root.v.indexText || "0 / 0"

                        horizontalAlignment: Text.AlignHCenter

                        color: theme.textSecondary

                        font.weight: Font.Medium
                    }

                    B {
                        text: "→"
                        displayText: "下一组  →"

                        quiet: true

                        hint: "下一组（→）"

                        enabled: root.v.index < root.v.count - 1

                        onClicked: root.navigate(root.v.index + 1)
                    }

                    VerticalRule {
                        Layout.leftMargin: 4
                        Layout.rightMargin: 4
                    }

                    B {
                        text: "专业分析"

                        hint: "进入专业分析模式（需量管理/峰谷套利/光伏消纳）　Ctrl+P"

                        onClicked: root.run("professional")
                    }

                    B {
                        text: "设置"

                        displayText: root.settingsExpanded && !root.exportView
                            ? "设置"
                            : "设置"

                        selected: root.settingsExpanded && !root.exportView

                        hint: root.settingsExpanded && !root.exportView
                            ? "收起图表与输出设置"
                            : "展开图表与输出设置"

                        onClicked: root.toggleSettings()
                    }
                }

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom

                    height: 1
                    color: theme.borderSubtle
                }
            }

            // =============================================================
            // 3. Data navigation / chart / settings
            // =============================================================

            RowLayout {
                id: workingArea

                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 0

                spacing: 0

                enabled: !root.busy

                SplitView {
                    id: splitter

                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumWidth: 0
                    Layout.minimumHeight: 0

                    orientation: Qt.Horizontal

                    handle: Rectangle {
                        implicitWidth: 5

                        color: SplitHandle.pressed
                            ? theme.selection
                            : theme.transparent

                        Rectangle {
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.top: parent.top
                            anchors.bottom: parent.bottom

                            width: parent.SplitHandle.hovered
                                   || parent.SplitHandle.pressed
                                   ? 2 : 1

                            color: parent.SplitHandle.hovered
                                   || parent.SplitHandle.pressed
                                   ? theme.accent
                                   : theme.borderSubtle
                        }
                    }

                    // -----------------------------------------------------
                    // 3A. Navigation — 256–300
                    // -----------------------------------------------------

                    Rectangle {
                        id: leftPane

                        visible: !root.exportView

                        SplitView.preferredWidth: root.navigationDefaultWidth

                        SplitView.minimumWidth: 256
                        SplitView.maximumWidth: 300

                        color: theme.surface

                        ColumnLayout {
                            anchors.fill: parent

                            spacing: 0

                            ColumnLayout {
                                Layout.fillWidth: true

                                Layout.leftMargin: 12
                                Layout.rightMargin: 12
                                Layout.topMargin: 12
                                Layout.bottomMargin: 10

                                spacing: 8

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 8

                                    SectionTitle {
                                        text: "分组"
                                    }

                                    Rectangle {
                                        Layout.preferredWidth:
                                            Math.max(28, groupCount.implicitWidth + 14)

                                        Layout.preferredHeight: 22

                                        radius: 11
                                        color: theme.surfaceSubtle

                                        Label {
                                            id: groupCount

                                            anchors.centerIn: parent

                                            text: String(root.v.count || 0)

                                            color: theme.textSecondary

                                            font.pixelSize:
                                                root.px(theme.fCaption, 12)

                                            font.weight: Font.Medium
                                        }
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                    }

                                    Muted {
                                        text: "状态"
                                    }
                                }

                                Field {
                                    id: searchField

                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    placeholderText: "输入表号或月份关键字..."

                                    rightPadding: clearSearch.visible ? 34 : 10

                                    Accessible.name: "搜索:"

                                    onTextEdited: {
                                        root.run("filter", {value: text})
                                    }

                                    Keys.onEscapePressed: function(event) {
                                        if (text.length > 0) {
                                            text = ""
                                            root.run("filter", {value: ""})
                                            Qt.callLater(root.revealCurrent)
                                        } else {
                                            keySurface.forceActiveFocus()
                                        }

                                        event.accepted = true
                                    }

                                    B {
                                        id: clearSearch

                                        anchors.right: parent.right
                                        anchors.rightMargin: 3
                                        anchors.verticalCenter: parent.verticalCenter

                                        visible: searchField.text.length > 0

                                        width: 26
                                        height: 26

                                        compactButton: true
                                        quiet: true

                                        text: "×"

                                        hint: "清除搜索"

                                        onClicked: {
                                            searchField.text = ""

                                            root.run("filter", {value: ""})

                                            searchField.forceActiveFocus()

                                            Qt.callLater(root.revealCurrent)
                                        }
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 8

                                    BodyLabel {
                                        text: "排序:"
                                        color: theme.textSecondary
                                    }

                                    Choice {
                                        id: sortCombo

                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        model: ["按表号", "按月份"]

                                        currentIndex: root.v.sortIndex || 0

                                        onActivated: function(index) {
                                            root.run("sort", {value: index})

                                            Qt.callLater(root.revealCurrent)
                                        }
                                    }
                                }
                            }

                            Rule {}

                            ListView {
                                id: treeList

                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumHeight: 0

                                Layout.topMargin: 4
                                Layout.bottomMargin: 4

                                clip: true

                                model: root.bridge.tree

                                boundsBehavior: Flickable.StopAtBounds

                                keyNavigationEnabled: false

                                ScrollBar.vertical: ScrollBar {
                                    policy: ScrollBar.AsNeeded
                                }

                                delegate: Rectangle {
                                    id: row

                                    required property int index
                                    required property bool parentRow
                                    required property int groupIndex
                                    required property string assetName
                                    required property string labelText
                                    required property int checkValue
                                    required property bool canCheck
                                    required property bool expandedRow
                                    required property string statusText
                                    required property bool currentRow
                                    required property bool markedRow

                                    readonly property string previewFailure:
                                        !parentRow
                                        && root.imageFailures[String(groupIndex)]
                                        ? String(
                                            root.imageFailures[String(groupIndex)]
                                        )
                                        : ""

                                    readonly property bool failed:
                                        previewFailure.length > 0
                                        || statusText.indexOf("错误") === 0
                                        || statusText.indexOf("失败") >= 0

                                    readonly property string shownStatus:
                                        previewFailure.length > 0
                                        ? "错误"
                                        : statusText

                                    width: treeList.width

                                    height: parentRow
                                        ? Math.max(34, theme.rowHeight)
                                        : theme.rowHeight

                                    color: currentRow
                                        ? theme.selection
                                        : markedRow
                                          ? theme.selectionInactive
                                          : treeMouse.containsMouse
                                            ? theme.surfaceHover
                                            : theme.transparent

                                    Component.onCompleted: {
                                        if (currentRow)
                                            root.rememberRow(row)
                                    }

                                    onCurrentRowChanged: {
                                        if (currentRow)
                                            root.rememberRow(row)
                                    }

                                    onLabelTextChanged: {
                                        if (currentRow)
                                            root.rememberRow(row)
                                    }

                                    onAssetNameChanged: {
                                        if (currentRow)
                                            root.rememberRow(row)
                                    }

                                    Rectangle {
                                        anchors.left: parent.left
                                        anchors.verticalCenter: parent.verticalCenter

                                        width: 3
                                        height: parent.height - 10

                                        radius: 1.5

                                        visible: row.currentRow
                                        color: theme.accent
                                    }

                                    RowLayout {
                                        anchors.fill: parent

                                        anchors.leftMargin: 5
                                        anchors.rightMargin: 12

                                        spacing: 2

                                        Item {
                                            Layout.preferredWidth:
                                                row.parentRow ? 20 : 32

                                            Layout.fillHeight: true

                                            B {
                                                anchors.centerIn: parent

                                                visible: row.parentRow

                                                width: 20
                                                height: 24

                                                leftPadding: 0
                                                rightPadding: 0

                                                compactButton: true
                                                quiet: true

                                                text: row.expandedRow
                                                    ? "－" : "＋"

                                                hint: row.expandedRow
                                                    ? "折叠分组" : "展开分组"

                                                onClicked: {
                                                    root.run("expand", {
                                                        asset: row.assetName
                                                    })

                                                    keySurface.forceActiveFocus()
                                                }
                                            }
                                        }

                                        LgCheck {
                                            id: rowCheck

                                            Layout.preferredWidth: 25
                                            Layout.fillHeight: true

                                            leftPadding: 0
                                            rightPadding: 0

                                            topPadding: 0
                                            bottomPadding: 0

                                            enabled: row.canCheck

                                            tristate: row.parentRow

                                            checkState: row.checkValue

                                            Accessible.name: row.labelText

                                            nextCheckState: function() {
                                                return checkState === Qt.Checked
                                                    ? Qt.Unchecked
                                                    : Qt.Checked
                                            }

                                            onClicked: {
                                                root.run("check", {
                                                    index: row.groupIndex,
                                                    asset: row.assetName,
                                                    checked:
                                                        checkState === Qt.Checked
                                                })

                                                // 勾选与当前预览分离：
                                                // 仅改变勾选状态，不执行 navigate。
                                                keySurface.forceActiveFocus()
                                            }
                                        }

                                        Item {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0
                                            Layout.fillHeight: true

                                            RowLayout {
                                                anchors.fill: parent

                                                spacing: 4

                                                Label {
                                                    id: rowLabel

                                                    Layout.fillWidth: true
                                                    Layout.minimumWidth: 18

                                                    text: row.labelText
                                                    textFormat: Text.PlainText

                                                    font.pixelSize:
                                                        root.px(theme.fTable, 13)

                                                    font.weight: row.parentRow
                                                        ? Font.DemiBold
                                                        : Font.Normal

                                                    color: row.canCheck
                                                        ? theme.textPrimary
                                                        : theme.textTertiary

                                                    verticalAlignment:
                                                        Text.AlignVCenter

                                                    elide: Text.ElideRight
                                                }

                                                Rectangle {
                                                    visible: row.failed

                                                    Layout.preferredWidth: 6
                                                    Layout.preferredHeight: 6

                                                    radius: 3

                                                    color: theme.danger
                                                }

                                                Label {
                                                    id: rowStatus

                                                    visible: text.length > 0

                                                    Layout.preferredWidth:
                                                        Math.min(
                                                            implicitWidth,
                                                            row.parentRow
                                                            ? 70 : 76
                                                        )

                                                    Layout.minimumWidth: 0

                                                    text: row.shownStatus
                                                    textFormat: Text.PlainText

                                                    color: row.failed
                                                        ? theme.danger
                                                        : text === "已就绪"
                                                          ? theme.ok
                                                          : theme.textSecondary

                                                    font.pixelSize:
                                                        root.px(
                                                            theme.fCaption, 12
                                                        )

                                                    horizontalAlignment:
                                                        Text.AlignRight

                                                    verticalAlignment:
                                                        Text.AlignVCenter

                                                    elide: Text.ElideRight
                                                }
                                            }

                                            MouseArea {
                                                id: treeMouse

                                                anchors.fill: parent

                                                hoverEnabled: true

                                                onClicked: function(mouse) {
                                                    root.run("rowSelect", {
                                                        row: row.index,
                                                        ctrl: !!(
                                                            mouse.modifiers
                                                            & Qt.ControlModifier
                                                        ),
                                                        shift: !!(
                                                            mouse.modifiers
                                                            & Qt.ShiftModifier
                                                        )
                                                    })

                                                    if (!row.parentRow) {
                                                        root.navigate(
                                                            row.groupIndex
                                                        )

                                                        root.rememberRow(row)
                                                    }

                                                    keySurface.forceActiveFocus()
                                                }

                                                onDoubleClicked: {
                                                    if (row.parentRow) {
                                                        root.run("expand", {
                                                            asset: row.assetName
                                                        })
                                                    }
                                                }

                                                ToolTip.visible:
                                                    containsMouse
                                                    && (!row.canCheck
                                                        || row.failed
                                                        || rowStatus.truncated
                                                        || rowLabel.truncated)

                                                ToolTip.delay: 400

                                                ToolTip.text: {
                                                    if (row.previewFailure)
                                                        return row.labelText
                                                            + "\n"
                                                            + row.previewFailure

                                                    if (!row.canCheck)
                                                        return row.labelText
                                                            + "\n"
                                                            + "该分组无有效数据，无法勾选"

                                                    if (row.statusText)
                                                        return row.labelText
                                                            + "\n"
                                                            + row.statusText

                                                    return row.labelText
                                                }
                                            }
                                        }
                                    }
                                }

                                Column {
                                    anchors.centerIn: parent

                                    width: parent.width - 32

                                    visible: treeList.count === 0

                                    spacing: 6

                                    BodyLabel {
                                        width: parent.width

                                        text: searchField.text.length > 0
                                            ? "没有匹配的分组"
                                            : "没有可预览的分组"

                                        horizontalAlignment: Text.AlignHCenter
                                    }

                                    Muted {
                                        width: parent.width

                                        text: searchField.text.length > 0
                                            ? "请尝试其他表号或月份"
                                            : "请检查数据及字段映射"

                                        horizontalAlignment: Text.AlignHCenter
                                    }
                                }
                            }

                            Rule {}

                            ColumnLayout {
                                Layout.fillWidth: true

                                Layout.leftMargin: 12
                                Layout.rightMargin: 12
                                Layout.topMargin: 8
                                Layout.bottomMargin: 8

                                spacing: 5

                                Muted {
                                    Layout.fillWidth: true

                                    visible: (root.v.search || "").length > 0
                                             || searchField.text.length > 0

                                    text: "含筛选隐藏的分组"

                                    color: theme.warn
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 6

                                    B {
                                        text: "全选"

                                        hint: "勾选全部可用分组"

                                        onClicked: {
                                            root.run("allCheck", {
                                                value: true
                                            })

                                            keySurface.forceActiveFocus()
                                        }
                                    }

                                    B {
                                        id: selectionButton

                                        text: "选择"
                                        displayText: "选择"

                                        onClicked: selectionMenu.open()

                                        LgMenu {
                                            id: selectionMenu

                                            y: -height - 5
                                            width: 196

                                            LgMenuItem {
                                                text: "全选"

                                                onTriggered: root.run(
                                                    "allCheck", {value: true}
                                                )
                                            }

                                            LgMenuItem {
                                                text: "全不选"

                                                onTriggered: root.run(
                                                    "allCheck", {value: false}
                                                )
                                            }

                                            LgMenuItem {
                                                text: "↩ 恢复勾选"

                                                onTriggered: root.run(
                                                    "undoCheck"
                                                )

                                                ToolTip.visible: hovered

                                                ToolTip.text:
                                                    "恢复到最近一次全选/全不选前的状态"
                                            }

                                            MenuSeparator {}

                                            LgMenuItem {
                                                text: "按表号多选..."

                                                onTriggered: root.openAssets()
                                            }
                                        }
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                    }

                                    Muted {
                                        text: "已选 "
                                            + (root.v.checkedCount || 0)

                                        wrapMode: Text.NoWrap
                                    }
                                }
                            }
                        }
                    }

                    // -----------------------------------------------------
                    // 3B. Chart workspace
                    // -----------------------------------------------------

                    Rectangle {
                        id: rightPane

                        SplitView.fillWidth: true
                        SplitView.minimumWidth: 365

                        color: theme.surface

                        ColumnLayout {
                            anchors.fill: parent

                            spacing: 0

                            // ---------------------------------------------
                            // Chart commands — 40
                            // ---------------------------------------------

                            Rectangle {
                                Layout.fillWidth: true

                                Layout.preferredHeight: 40
                                Layout.minimumHeight: 40
                                Layout.maximumHeight: 40

                                color: theme.surface

                                RowLayout {
                                    anchors.fill: parent

                                    anchors.leftMargin: 10
                                    anchors.rightMargin: 10

                                    spacing: 4

                                    B {
                                        text: "适应窗口"

                                        quiet: true

                                        leftPadding: 8
                                        rightPadding: 8

                                        selected: Math.abs(
                                            root.zoomLevel - 1.0
                                        ) < 0.000001

                                        enabled: root.chartReady

                                        hint: "按画布大小等比例显示完整图表"

                                        onClicked: {
                                            keySurface.forceActiveFocus()
                                            root.fitImage()
                                        }
                                    }

                                    VerticalRule {
                                        Layout.leftMargin: 2
                                        Layout.rightMargin: 2
                                    }

                                    B {
                                        Layout.preferredWidth: 30

                                        text: "−"

                                        quiet: true

                                        leftPadding: 2
                                        rightPadding: 2

                                        font.pixelSize: 18

                                        enabled: root.chartReady
                                                 && root.zoomLevel > 0.1

                                        hint: "缩小（Ctrl+滚轮）"

                                        onClicked: {
                                            keySurface.forceActiveFocus()
                                            root.zoomBy(1 / 1.2)
                                        }
                                    }

                                    BodyLabel {
                                        Layout.preferredWidth: 54

                                        text: Math.round(
                                            root.zoomLevel * 100
                                        ) + "%"

                                        horizontalAlignment: Text.AlignHCenter

                                        font.pixelSize:
                                            root.px(theme.fControl, 13)

                                        color: root.chartReady
                                            ? theme.textPrimary
                                            : theme.textTertiary
                                    }

                                    B {
                                        Layout.preferredWidth: 30

                                        text: "+"

                                        quiet: true

                                        leftPadding: 2
                                        rightPadding: 2

                                        font.pixelSize: 18

                                        enabled: root.chartReady
                                                 && root.zoomLevel < 10

                                        hint: "放大（Ctrl+滚轮）"

                                        onClicked: {
                                            keySurface.forceActiveFocus()
                                            root.zoomBy(1.2)
                                        }
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                    }

                                    B {
                                        text: root.exportView
                                            ? "退出查看" : "查看导出效果"

                                        quiet: true
                                        selected: root.exportView

                                        leftPadding: 7
                                        rightPadding: 7

                                        enabled: root.exportView
                                                 || root.chartReady

                                        hint: root.exportView
                                            ? "返回完整工作区（Esc）"
                                            : "隐藏导航和数据检查区，集中查看当前预览"

                                        onClicked: root.toggleExportView()
                                    }

                                    B {
                                        id: chartMenuButton

                                        Layout.preferredWidth: 30

                                        quiet: true

                                        text: "…"

                                        leftPadding: 2
                                        rightPadding: 2

                                        font.pixelSize: 18

                                        hint: "更多图表操作"

                                        onClicked: chartMenu.open()

                                        LgMenu {
                                            id: chartMenu

                                            x: chartMenuButton.width - width
                                            y: chartMenuButton.height + 4

                                            width: 224

                                            LgMenuItem {
                                                text: "适应窗口"

                                                enabled: root.chartReady

                                                onTriggered: {
                                                    keySurface.forceActiveFocus()
                                                    root.fitImage()
                                                }
                                            }

                                            LgMenuItem {
                                                text: root.settingsExpanded
                                                      && !root.exportView
                                                    ? "收起设置"
                                                    : "展开设置"

                                                onTriggered: root.toggleSettings()
                                            }

                                            LgMenuItem {
                                                text: root.inspectionExpanded
                                                    ? "折叠数据检查区"
                                                    : "展开数据检查区"

                                                enabled: !root.exportView

                                                onTriggered: {
                                                    root.inspectionExpanded =
                                                        !root.inspectionExpanded
                                                }
                                            }

                                            MenuSeparator {}

                                            LgMenuItem {
                                                text: "快捷键说明"

                                                onTriggered: root.info(
                                                    "快捷键说明",
                                                    "← / → 切换分组　Ctrl+滚轮缩放　Ctrl+1～4 日期突出"
                                                    + "\n\n"
                                                    + "Ctrl+1　不突出"
                                                    + "\nCtrl+2　突出周末"
                                                    + "\nCtrl+3　突出周末+节假日"
                                                    + "\nCtrl+4　统一分组(三色)"
                                                    + "\nCtrl+P　专业分析"
                                                    + "\n\n"
                                                    + "日期突出与分组切换在预览工作区生效。"
                                                    + "\n输入文字或操作设置控件时，不接管方向键。"
                                                )
                                            }
                                        }
                                    }
                                }

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.bottom: parent.bottom

                                    height: 1
                                    color: theme.borderSubtle
                                }
                            }

                            // ---------------------------------------------
                            // Chart canvas
                            // No nested card / no artificial black frame.
                            // ---------------------------------------------

                            Item {
                                id: chartCanvas

                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumHeight: 120

                                clip: true

                                readonly property int canvasMargin:
                                    width < 600 ? 12 : 16

                                Flickable {
                                    id: imageFlick

                                    anchors.fill: parent
                                    anchors.margins: chartCanvas.canvasMargin

                                    clip: true

                                    interactive: root.chartReady
                                                 && (contentWidth > width + 1
                                                     || contentHeight > height + 1)

                                    boundsBehavior: Flickable.StopAtBounds
                                    boundsMovement: Flickable.StopAtBounds

                                    flickableDirection:
                                        Flickable.HorizontalAndVerticalFlick

                                    readonly property real naturalWidth:
                                        Math.max(1, chart.implicitWidth)

                                    readonly property real naturalHeight:
                                        Math.max(1, chart.implicitHeight)

                                    readonly property real fitScale: Math.min(
                                        Math.max(1, width) / naturalWidth,
                                        Math.max(1, height) / naturalHeight
                                    )

                                    // 仅对 image:// provider 提交目标像素尺寸。
                                    // 普通文件、data URL 等沿用原始位图，
                                    // 不通过重采样或改写 URL 冒充后端重绘。
                                    readonly property bool providerSource:
                                        root.hasImage
                                        && String(
                                            root.bridge.imageUrl
                                        ).indexOf("image://") === 0

                                    readonly property real displayDpr:
                                        root.screen
                                        ? Math.max(
                                            1,
                                            root.screen.devicePixelRatio
                                        )
                                        : 1

                                    property size requestedPixels:
                                        Qt.size(-1, -1)

                                    contentWidth: Math.max(width, chart.width)
                                    contentHeight: Math.max(height, chart.height)

                                    onWidthChanged: {
                                        providerResizeTimer.restart()
                                    }

                                    onHeightChanged: {
                                        providerResizeTimer.restart()
                                    }

                                    onDisplayDprChanged: {
                                        providerResizeTimer.restart()
                                    }

                                    onProviderSourceChanged: {
                                        if (providerSource)
                                            providerResizeTimer.restart()
                                        else
                                            requestedPixels = Qt.size(-1, -1)
                                    }

                                    ScrollBar.horizontal: ScrollBar {
                                        policy: ScrollBar.AsNeeded
                                    }

                                    ScrollBar.vertical: ScrollBar {
                                        policy: ScrollBar.AsNeeded
                                    }

                                    Image {
                                        id: chart

                                        source: root.bridge.imageUrl || ""

                                        sourceSize: imageFlick.providerSource
                                            ? imageFlick.requestedPixels
                                            : Qt.size(-1, -1)

                                        cache: false
                                        asynchronous: false

                                        smooth: true
                                        mipmap: true

                                        width: imageFlick.naturalWidth
                                               * imageFlick.fitScale
                                               * root.zoomLevel

                                        height: imageFlick.naturalHeight
                                                * imageFlick.fitScale
                                                * root.zoomLevel

                                        x: Math.max(
                                            0,
                                            (imageFlick.width - width) / 2
                                        )

                                        y: Math.max(
                                            0,
                                            (imageFlick.height - height) / 2
                                        )

                                        fillMode: Image.PreserveAspectFit

                                        visible: root.chartReady

                                        onStatusChanged: {
                                            Qt.callLater(
                                                root.updateImageFailure
                                            )
                                        }
                                    }
                                }

                                Timer {
                                    id: providerResizeTimer

                                    interval: 180
                                    repeat: false

                                    onTriggered: {
                                        if (!root.visible
                                                || !imageFlick.providerSource
                                                || imageFlick.width < 1
                                                || imageFlick.height < 1)
                                            return

                                        const pixelWidth = Math.ceil(
                                            imageFlick.width
                                            * imageFlick.displayDpr
                                        )

                                        const pixelHeight = Math.ceil(
                                            imageFlick.height
                                            * imageFlick.displayDpr
                                        )

                                        if (imageFlick.requestedPixels.width
                                                !== pixelWidth
                                                || imageFlick.requestedPixels.height
                                                !== pixelHeight) {
                                            imageFlick.requestedPixels =
                                                Qt.size(
                                                    pixelWidth,
                                                    pixelHeight
                                                )
                                        }
                                    }
                                }

                                // Pointer handlers 只覆盖图表，不接管整个窗口。
                                Item {
                                    anchors.fill: imageFlick

                                    TapHandler {
                                        enabled: !root.busy
                                                 && !root.popupActive

                                        gesturePolicy:
                                            TapHandler.DragThreshold

                                        onTapped: {
                                            keySurface.forceActiveFocus()
                                        }
                                    }

                                    WheelHandler {
                                        target: null

                                        acceptedDevices:
                                            PointerDevice.Mouse
                                            | PointerDevice.TouchPad

                                        acceptedModifiers: Qt.ControlModifier

                                        enabled: root.chartReady
                                                 && !root.busy
                                                 && !root.popupActive
                                                 && !root.editorFocused

                                        onWheel: function(event) {
                                            const delta =
                                                event.angleDelta.y !== 0
                                                ? event.angleDelta.y
                                                : event.pixelDelta.y

                                            if (delta === 0)
                                                return

                                            keySurface.forceActiveFocus()

                                            root.zoomBy(
                                                delta > 0 ? 1.1 : 1 / 1.1
                                            )

                                            event.accepted = true
                                        }
                                    }
                                }

                                // Loading state
                                ColumnLayout {
                                    anchors.centerIn: parent

                                    visible: root.previewLoading

                                    spacing: 10

                                    BusyIndicator {
                                        Layout.alignment: Qt.AlignHCenter

                                        implicitWidth: 36
                                        implicitHeight: 36

                                        running: root.previewLoading
                                    }

                                    BodyLabel {
                                        Layout.alignment: Qt.AlignHCenter

                                        text: "正在生成预览…"

                                        color: theme.textSecondary
                                    }
                                }

                                // Empty / failed state
                                ColumnLayout {
                                    anchors.centerIn: parent

                                    width: Math.max(
                                        0,
                                        Math.min(parent.width - 48, 480)
                                    )

                                    visible: !root.previewLoading
                                             && !root.chartReady

                                    spacing: 10

                                    Label {
                                        Layout.fillWidth: true

                                        text: {
                                            if ((root.v.count || 0) === 0)
                                                return "没有可预览的分组"

                                            if (!root.hasCurrent)
                                                return "请从左侧选择一个分组"

                                            if (root.imageProblem.length > 0)
                                                return "当前分组无法预览"

                                            return "请从左侧选择一个分组"
                                        }

                                        textFormat: Text.PlainText

                                        color: theme.textPrimary

                                        font.pixelSize:
                                            root.px(theme.fSectionTitle, 14)

                                        font.weight: Font.DemiBold

                                        horizontalAlignment: Text.AlignHCenter

                                        wrapMode: Text.Wrap
                                    }

                                    Label {
                                        Layout.fillWidth: true

                                        visible: text.length > 0

                                        text: {
                                            if (root.imageProblem.length > 0)
                                                return root.imageProblem

                                            if ((root.v.count || 0) === 0)
                                                return "未找到有效的负荷数据，请检查字段映射。"

                                            return ""
                                        }

                                        textFormat: Text.PlainText

                                        color: root.imageProblem.length > 0
                                            && root.imageProblem.indexOf(
                                                "无有效数据"
                                            ) < 0
                                            ? theme.danger
                                            : theme.textSecondary

                                        font.pixelSize:
                                            root.px(theme.fBody, 13)

                                        horizontalAlignment: Text.AlignHCenter

                                        wrapMode: Text.Wrap

                                        maximumLineCount: 4
                                        elide: Text.ElideRight

                                        ToolTip.visible:
                                            problemHover.hovered && truncated

                                        ToolTip.text: text

                                        HoverHandler {
                                            id: problemHover
                                        }
                                    }

                                    RowLayout {
                                        Layout.alignment: Qt.AlignHCenter

                                        visible: (root.v.count || 0) === 0
                                                 || root.imageProblem.length > 0

                                        spacing: 8

                                        B {
                                            text: "重新映射"

                                            onClicked: root.showRemap()
                                        }

                                        B {
                                            visible: root.imageProblem.length > 0
                                                     && root.v.count > 1

                                            text: "下一组"

                                            enabled: root.v.index
                                                     < root.v.count - 1

                                            onClicked: root.navigate(
                                                root.v.index + 1
                                            )
                                        }
                                    }
                                }
                            }

                            // ---------------------------------------------
                            // Data inspection — 112 / collapsed 36
                            // ---------------------------------------------

                            Rectangle {
                                id: inspectionPanel

                                visible: !root.exportView

                                Layout.fillWidth: true

                                Layout.preferredHeight:
                                    root.inspectionExpanded ? 112 : 36

                                Layout.minimumHeight:
                                    root.inspectionExpanded ? 112 : 36

                                Layout.maximumHeight:
                                    root.inspectionExpanded ? 112 : 36

                                color: theme.surface

                                ColumnLayout {
                                    anchors.fill: parent

                                    spacing: 0

                                    Rule {}

                                    RowLayout {
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 35
                                        Layout.minimumHeight: 35
                                        Layout.maximumHeight: 35

                                        Layout.leftMargin: 6
                                        Layout.rightMargin: 8

                                        spacing: 4

                                        TabBar {
                                            id: inspectionTabs

                                            Layout.preferredWidth: 190
                                            Layout.preferredHeight: 35

                                            padding: 0
                                            spacing: 0

                                            currentIndex: 0

                                            background: Rectangle {
                                                color: theme.transparent
                                            }

                                            InspectionTab {
                                                width: 95

                                                text: "数据摘要"

                                                onClicked: {
                                                    root.inspectionExpanded =
                                                        true
                                                }
                                            }

                                            InspectionTab {
                                                width: 95

                                                text: "日期状态"

                                                onClicked: {
                                                    root.inspectionExpanded =
                                                        true
                                                }
                                            }
                                        }

                                        Item {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0
                                        }

                                        B {
                                            Layout.preferredWidth: 30

                                            compactButton: true
                                            quiet: true

                                            text: root.inspectionExpanded
                                                ? "－" : "＋"

                                            hint: root.inspectionExpanded
                                                ? "折叠数据检查区"
                                                : "展开数据检查区"

                                            onClicked: {
                                                root.inspectionExpanded =
                                                    !root.inspectionExpanded
                                            }
                                        }
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        Layout.minimumHeight: 0

                                        visible: root.inspectionExpanded

                                        clip: true

                                        ScrollView {
                                            id: summaryScroll

                                            anchors.fill: parent

                                            anchors.leftMargin: 12
                                            anchors.rightMargin: 12
                                            anchors.bottomMargin: 6

                                            visible: opacity > 0.01
                                            opacity:
                                                inspectionTabs.currentIndex
                                                === 0 ? 1 : 0

                                            Behavior on opacity {
                                                NumberAnimation {
                                                    duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                                                    easing.type: Easing.OutCubic
                                                }
                                            }

                                            clip: true

                                            ScrollBar.horizontal.policy:
                                                ScrollBar.AlwaysOff

                                            TextArea {
                                                id: summaryPanel

                                                readOnly: true
                                                selectByMouse: true

                                                text: root.hasCurrent
                                                    ? (root.v.infoHtml || "")
                                                    : "请从左侧选择一个分组"

                                                textFormat: TextEdit.RichText
                                                wrapMode: TextEdit.Wrap

                                                color: theme.textPrimary

                                                font.pixelSize:
                                                    root.px(theme.fBody, 13)

                                                leftPadding: 4
                                                rightPadding: 12
                                                topPadding: 5
                                                bottomPadding: 5

                                                background: null

                                                onTextChanged: {
                                                    cursorPosition = 0
                                                }
                                            }
                                        }

                                        ScrollView {
                                            id: dateScroll

                                            anchors.fill: parent

                                            anchors.leftMargin: 12
                                            anchors.rightMargin: 12
                                            anchors.bottomMargin: 6

                                            visible: opacity > 0.01
                                            opacity:
                                                inspectionTabs.currentIndex
                                                === 1 ? 1 : 0

                                            Behavior on opacity {
                                                NumberAnimation {
                                                    duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                                                    easing.type: Easing.OutCubic
                                                }
                                            }

                                            clip: true

                                            ScrollBar.horizontal.policy:
                                                ScrollBar.AlwaysOff

                                            TextArea {
                                                id: datePanel

                                                readOnly: true
                                                selectByMouse: true

                                                text: root.hasCurrent
                                                    ? (root.bridge.dateHtml || "")
                                                    : "请从左侧选择一个分组"

                                                textFormat: TextEdit.RichText
                                                wrapMode: TextEdit.Wrap

                                                font.family: "Consolas"
                                                font.pixelSize:
                                                    root.px(theme.fMono, 12)

                                                color: theme.textPrimary

                                                leftPadding: 4
                                                rightPadding: 12
                                                topPadding: 5
                                                bottomPadding: 5

                                                background: null

                                                Accessible.name:
                                                    "日期状态（当前分组）"

                                                onTextChanged: {
                                                    cursorPosition = 0
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // ---------------------------------------------------------
                // 3C. Expandable settings — 288–304
                // ---------------------------------------------------------

                Rectangle {
                    id: settingsPane

                    visible: opacity > 0.01
                    opacity: root.settingsExpanded && !root.exportView ? 1 : 0

                    Behavior on opacity {
                        NumberAnimation {
                            duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                            easing.type: Easing.OutCubic
                        }
                    }

                    Layout.preferredWidth: root.settingsWidth
                    Layout.minimumWidth: root.settingsWidth
                    Layout.maximumWidth: root.settingsWidth

                    Layout.fillHeight: true
                    Layout.minimumHeight: 0

                    color: theme.surface

                    Rectangle {
                        anchors.left: parent.left
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom

                        width: 1

                        color: theme.borderSubtle
                    }

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 1

                        spacing: 0

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 40
                            Layout.minimumHeight: 40
                            Layout.maximumHeight: 40

                            Layout.leftMargin: 14
                            Layout.rightMargin: 8

                            spacing: 6

                            SectionTitle {
                                Layout.fillWidth: true

                                text: "图表与输出设置"
                            }

                            B {
                                Layout.preferredWidth: 30

                                quiet: true

                                text: "×"

                                font.pixelSize: 18

                                leftPadding: 2
                                rightPadding: 2

                                hint: "收起设置"

                                onClicked: root.toggleSettings()
                            }
                        }

                        Rule {}

                        ScrollView {
                            id: paramScroll

                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            Layout.minimumWidth: 0
                            Layout.minimumHeight: 0

                            clip: true

                            contentWidth: availableWidth

                            contentHeight:
                                settingsColumn.implicitHeight + 28

                            ScrollBar.horizontal.policy:
                                ScrollBar.AlwaysOff

                            ScrollBar.vertical.policy:
                                ScrollBar.AsNeeded

                            ColumnLayout {
                                id: settingsColumn

                                x: 12
                                y: 12

                                width: Math.max(
                                    0,
                                    paramScroll.availableWidth - 30
                                )

                                spacing: 10

                                // -----------------------------------------
                                // Multiplier
                                // -----------------------------------------

                                SectionTitle {
                                    Layout.fillWidth: true

                                    text: "倍率设置"
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 6

                                    BodyLabel {
                                        text: "倍率:"
                                    }

                                    PreviewNumber {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        minimum: 0.01
                                        maximum: 10000000

                                        decimals: 4
                                        step: 1

                                        value: root.v.mult === undefined
                                            ? 1.0 : root.v.mult

                                        customValue: !!root.v.customMult

                                        hint: "全局倍率，或当前分组的专属倍率"

                                        onCommitted: function(newValue) {
                                            root.run("mult", {
                                                value: newValue
                                            })
                                        }
                                    }

                                    HelpButton {
                                        onClicked: root.help("multiplier")
                                    }
                                }

                                ScopeButtons {
                                    kind: "mult"
                                }

                                Warning {
                                    Layout.fillWidth: true

                                    visible: !!root.v.customMult

                                    text: "当前分组使用专属倍率"
                                }

                                Rule {
                                    Layout.topMargin: 3
                                    Layout.bottomMargin: 3
                                }

                                // -----------------------------------------
                                // Billing capacity
                                // -----------------------------------------

                                SectionTitle {
                                    Layout.fillWidth: true

                                    text: "计费容量线"
                                }

                                Check {
                                    Layout.fillWidth: true

                                    text: "允许编辑容量线"

                                    checked: !!root.v.billEnabled

                                    onClicked: {
                                        root.run("billEnabled", {
                                            value: checked
                                        })
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 6

                                    BodyLabel {
                                        text: "容量值:"
                                    }

                                    PreviewNumber {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        minimum: 0
                                        maximum: 10000000

                                        decimals: 2
                                        step: 1

                                        value: root.v.capacity || 0

                                        readOnly: !root.v.billEnabled

                                        customValue: !!root.v.customBill

                                        hint: "勾选后可编辑，取消勾选依然可以应用（清除容量线）"

                                        onCommitted: function(newValue) {
                                            root.run("capacity", {
                                                value: newValue
                                            })
                                        }
                                    }

                                    HelpButton {
                                        onClicked: root.help("bill_capacity")
                                    }
                                }

                                ScopeButtons {
                                    kind: "bill"
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 6

                                    B {
                                        id: peakButton

                                        Layout.fillWidth: true

                                        text: "一键最大需量"
                                        displayText: "一键最大需量"

                                        hint: "将分组的当月最大需量（负荷峰值）设为计费容量线"

                                        onClicked: peakMenu.open()

                                        LgMenu {
                                            id: peakMenu

                                            y: peakButton.height + 4

                                            width: Math.max(
                                                184, peakButton.width
                                            )

                                            LgMenuItem {
                                                text: "应用至当前分组"

                                                enabled: root.hasCurrent

                                                onTriggered: {
                                                    root.run("peak", {
                                                        scope: "current"
                                                    })
                                                }
                                            }

                                            LgMenuItem {
                                                text: "应用至勾选分组"

                                                onTriggered: {
                                                    root.run("peak", {
                                                        scope: "selected"
                                                    })
                                                }
                                            }

                                            LgMenuItem {
                                                text: "应用至全部分组"

                                                onTriggered: {
                                                    root.run("peak", {
                                                        scope: "all"
                                                    })
                                                }
                                            }
                                        }
                                    }

                                    HelpButton {
                                        onClicked: root.help("show_max_demand")
                                    }
                                }

                                Warning {
                                    Layout.fillWidth: true

                                    visible: !!root.v.customBill

                                    text: "当前分组使用专属容量"
                                }

                                Rule {
                                    Layout.topMargin: 3
                                    Layout.bottomMargin: 3
                                }

                                // -----------------------------------------
                                // Curve display
                                // -----------------------------------------

                                SectionTitle {
                                    Layout.fillWidth: true

                                    text: "曲线显示"
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 8

                                    Check {
                                        Layout.fillWidth: true

                                        text: "每日曲线"

                                        checked:
                                            root.opts.show_daily !== false

                                        onClicked: {
                                            root.setOption(
                                                "show_daily", checked
                                            )
                                        }
                                    }

                                    Check {
                                        Layout.fillWidth: true

                                        text: "平均曲线"

                                        checked:
                                            root.opts.show_avg !== false

                                        onClicked: {
                                            root.setOption(
                                                "show_avg", checked
                                            )
                                        }
                                    }
                                }

                                Check {
                                    Layout.fillWidth: true

                                    text: "显示最大需量"

                                    checked: !!root.opts.show_max_demand

                                    onClicked: {
                                        root.setOption(
                                            "show_max_demand", checked
                                        )
                                    }

                                    ToolTip.visible: hovered

                                    ToolTip.text:
                                        "在图上标出这一天/月实际出现的最高负荷\n"
                                        + "注意：这是数据里实际出现的峰值，不是你要设定的目标\n"
                                        + "目标值在「计费容量线」里填。点问号看详释。"
                                }

                                Check {
                                    Layout.fillWidth: true

                                    text: "标记异常值（零/负）"

                                    checked: !!root.opts.mark_anomalies

                                    onClicked: {
                                        root.setOption(
                                            "mark_anomalies", checked
                                        )
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 6

                                    BodyLabel {
                                        text: "日期突出:"
                                    }

                                    Choice {
                                        id: highlightCombo

                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        model: [
                                            "不突出",
                                            "突出周末",
                                            "突出周末+节假日",
                                            "统一分组(三色)"
                                        ]

                                        currentIndex: root.v.highlightIndex || 0

                                        delegate: ItemDelegate {
                                            required property int index
                                            required property string modelData

                                            width: highlightCombo.width

                                            text: modelData

                                            font.pixelSize:
                                                root.px(theme.fControl, 13)

                                            enabled: index < 2
                                                || root.bridge.holidayAvailable

                                            highlighted:
                                                highlightCombo.highlightedIndex
                                                === index
                                        }

                                        onActivated: function(index) {
                                            root.selectHighlight(index)

                                            if (index >= 2
                                                    && !root.bridge.holidayAvailable) {
                                                currentIndex = Qt.binding(
                                                    function() {
                                                        return root.v.highlightIndex
                                                            || 0
                                                    }
                                                )
                                            }
                                        }
                                    }

                                    HelpButton {
                                        onClicked: root.help("highlight_mode")
                                    }
                                }

                                Muted {
                                    Layout.fillWidth: true

                                    text: "Ctrl+1～4 日期突出"
                                }

                                Rectangle {
                                    Layout.fillWidth: true

                                    Layout.preferredHeight:
                                        dependencyColumn.implicitHeight + 20

                                    visible: !root.bridge.holidayAvailable

                                    radius: theme.radiusCtl

                                    color: theme.warnBg

                                    ColumnLayout {
                                        id: dependencyColumn

                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        anchors.top: parent.top

                                        anchors.margins: 10

                                        spacing: 8

                                        Warning {
                                            Layout.fillWidth: true

                                            text: root.bridge.installText || ""
                                        }

                                        B {
                                            Layout.alignment: Qt.AlignLeft

                                            text: root.bridge.installing
                                                ? "安装中…" : "点击安装"

                                            enabled: !root.bridge.installing

                                            onClicked: {
                                                root.ask(
                                                    "安装依赖",
                                                    "是否现在安装 chinesecalendar？"
                                                    + "程序需要网络连接，安装过程约需几秒。",
                                                    "installHoliday",
                                                    {}
                                                )
                                            }
                                        }
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 4

                                    Muted {
                                        text: "工作日:"
                                    }

                                    ColorChip {
                                        chipColor:
                                            root.opts.weekday_color
                                            || "#FFFFFF"

                                        hint: "选择工作日颜色"

                                        onClicked: root.chooseColor(
                                            "weekday_color",
                                            "选择工作日颜色"
                                        )
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                    }

                                    Muted {
                                        text: "周末:"
                                    }

                                    ColorChip {
                                        chipColor:
                                            root.opts.weekend_color
                                            || "#E8F4FF"

                                        hint: "选择周末颜色"

                                        onClicked: root.chooseColor(
                                            "weekend_color",
                                            "选择周末颜色"
                                        )
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                    }

                                    Muted {
                                        text: "节假日:"
                                    }

                                    ColorChip {
                                        chipColor:
                                            root.opts.holiday_color
                                            || "#FFE8E8"

                                        hint: "选择节假日颜色"

                                        onClicked: root.chooseColor(
                                            "holiday_color",
                                            "选择节假日颜色"
                                        )
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 8

                                    BodyLabel {
                                        Layout.preferredWidth: 90

                                        text: "周末线宽:"
                                    }

                                    PreviewNumber {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        minimum: 0.5
                                        maximum: 5

                                        step: 0.1
                                        decimals: 2

                                        value:
                                            root.opts.weekend_line_width || 1

                                        onCommitted: function(newValue) {
                                            root.setOption(
                                                "weekend_line_width",
                                                newValue
                                            )
                                        }
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 8

                                    BodyLabel {
                                        Layout.preferredWidth: 90

                                        text: "节假日线宽:"
                                    }

                                    PreviewNumber {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        minimum: 0.5
                                        maximum: 5

                                        step: 0.1
                                        decimals: 2

                                        value:
                                            root.opts.holiday_line_width || 1

                                        onCommitted: function(newValue) {
                                            root.setOption(
                                                "holiday_line_width",
                                                newValue
                                            )
                                        }
                                    }
                                }

                                Check {
                                    Layout.fillWidth: true

                                    text: "周末浅灰背景"

                                    checked: !!root.opts.show_weekend_bg

                                    onClicked: {
                                        root.setOption(
                                            "show_weekend_bg", checked
                                        )
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 8

                                    BodyLabel {
                                        text: "图例位置:"
                                    }

                                    Choice {
                                        id: legendCombo

                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        model: ["右", "底"]

                                        currentIndex:
                                            root.opts.legend_position
                                            === "bottom" ? 1 : 0

                                        onActivated: function(index) {
                                            root.setOption(
                                                "legend_position",
                                                index === 0
                                                ? "right" : "bottom"
                                            )
                                        }
                                    }
                                }

                                Check {
                                    Layout.fillWidth: true

                                    text: "暗色图表背景"

                                    checked: !!root.opts.dark_theme

                                    onClicked: {
                                        root.setOption(
                                            "dark_theme", checked
                                        )
                                    }
                                }

                                Rule {
                                    Layout.topMargin: 3
                                    Layout.bottomMargin: 3
                                }

                                // -----------------------------------------
                                // Province and professional tools
                                // -----------------------------------------

                                SectionTitle {
                                    Layout.fillWidth: true

                                    text: "省份与策略"
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 6

                                    BodyLabel {
                                        text: "省份:"
                                    }

                                    Choice {
                                        id: provinceCombo

                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        model: root.v.provinces || ["无"]

                                        currentIndex: root.v.provinceIndex || 0

                                        onActivated: function(index) {
                                            root.run("province", {
                                                value: index
                                            })
                                        }
                                    }

                                    HelpButton {
                                        onClicked: root.help("province")
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 6

                                    B {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: "管理策略"

                                        onClicked: root.run("manage")
                                    }

                                    B {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: "专业模式"

                                        hint: "进入专业分析模式（需量管理/峰谷套利/光伏消纳）　Ctrl+P"

                                        onClicked: root.run("professional")
                                    }
                                }

                                Rule {
                                    Layout.topMargin: 3
                                    Layout.bottomMargin: 3
                                }

                                // -----------------------------------------
                                // Output directory
                                // -----------------------------------------

                                SectionTitle {
                                    Layout.fillWidth: true

                                    text: "输出设置"
                                }

                                BodyLabel {
                                    text: "输出目录:"
                                }

                                Field {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    readOnly: true

                                    text: root.v.outputDir || ""

                                    ToolTip.visible:
                                        hovered && text.length > 0

                                    ToolTip.text: text
                                    ToolTip.delay: 400
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 5

                                    B {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        compactButton: true

                                        text: "浏览..."

                                        onClicked: root.browseOutput()
                                    }

                                    B {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        compactButton: true

                                        text: "新建文件夹"

                                        onClicked: {
                                            root.input(
                                                "newFolder",
                                                "新建文件夹",
                                                "新输出目录"
                                            )
                                        }
                                    }

                                    B {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        compactButton: true

                                        text: "打开"

                                        onClicked: root.run("openOutput")
                                    }
                                }

                                Check {
                                    Layout.fillWidth: true

                                    text: "按表号创建子文件夹"

                                    checked: !!root.v.classify

                                    onClicked: {
                                        root.run("classify", {
                                            value: checked
                                        })
                                    }
                                }

                                Rule {
                                    Layout.topMargin: 3
                                    Layout.bottomMargin: 3
                                }

                                // -----------------------------------------
                                // Title and filename templates
                                // -----------------------------------------

                                TemplateEditor {
                                    id: titleEdit

                                    operation: "title"

                                    heading: "图表标题模板"

                                    currentValue: root.v.title || ""
                                }

                                Muted {
                                    Layout.fillWidth: true

                                    visible: text.length > 0

                                    text: root.v.titlePreview || ""
                                }

                                Rule {
                                    Layout.topMargin: 3
                                    Layout.bottomMargin: 3
                                }

                                TemplateEditor {
                                    id: filenameEdit

                                    operation: "filename"

                                    heading: "输出文件名模板"

                                    currentValue: root.v.filename || ""
                                }

                                Warning {
                                    Layout.fillWidth: true

                                    text: root.v.filenameWarning || ""

                                    visible: text.length > 0

                                    font.weight: Font.DemiBold
                                }
                            }
                        }
                    }
                }
            }

            // =============================================================
            // 4. Persistent bottom actions — 56
            // =============================================================

            Rectangle {
                id: actionBar

                Layout.fillWidth: true

                Layout.preferredHeight: 56
                Layout.minimumHeight: 56
                Layout.maximumHeight: 56

                color: theme.surface

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top

                    height: 1
                    color: theme.border
                }

                RowLayout {
                    anchors.fill: parent

                    anchors.leftMargin: 16
                    anchors.rightMargin: 16

                    spacing: 10

                    BodyLabel {
                        text: "已选择 "
                            + (root.v.checkedCount || 0)
                            + " 组"

                        font.weight: Font.DemiBold
                    }

                    VerticalRule {
                        Layout.leftMargin: 2
                        Layout.rightMargin: 2
                    }

                    // -----------------------------------------------------
                    // Template menu
                    // -----------------------------------------------------

                    B {
                        id: templateButton

                        text: "模板"
                        displayText: "模板"

                        enabled: !root.busy

                        hint: root.v.templateName
                            ? "当前模板：" + root.v.templateName
                            : "参数模板"

                        onClicked: templatePopup.open()

                        Popup {
                            id: templatePopup

                            x: 0
                            y: -height - 7

                            width: 308

                            implicitHeight:
                                templateContent.implicitHeight
                                + topPadding
                                + bottomPadding

                            padding: 14

                            modal: false
                            focus: true

                            closePolicy: Popup.CloseOnEscape
                                         | Popup.CloseOnPressOutside

                            background: Rectangle {
                                color: theme.surfaceRaised

                                radius: theme.radiusMenu

                                border.width: 1
                                border.color: theme.border
                            }

                            contentItem: ColumnLayout {
                                id: templateContent

                                spacing: 9

                                SectionTitle {
                                    Layout.fillWidth: true

                                    text: "参数模板:"
                                }

                                Choice {
                                    id: templateCombo

                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    model: root.v.templates || [""]

                                    currentIndex: root.v.templateIndex || 0

                                    onActivated: function(index) {
                                        const name = textAt(index)

                                        templatePopup.close()

                                        root.run("loadTemplate", {
                                            value: name
                                        })
                                    }
                                }

                                Rule {}

                                B {
                                    Layout.fillWidth: true

                                    text: "保存为模板"

                                    onClicked: {
                                        templatePopup.close()

                                        root.input(
                                            "saveTemplate",
                                            "保存参数模板",
                                            ""
                                        )
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 6

                                    B {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: "导入模板..."

                                        onClicked: {
                                            templatePopup.close()
                                            importDialog.open()
                                        }
                                    }

                                    B {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: "导出模板..."

                                        onClicked: {
                                            templatePopup.close()
                                            root.exportCurrentTemplate()
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // -----------------------------------------------------
                    // Data tools menu
                    // -----------------------------------------------------

                    B {
                        id: dataButton

                        text: "数据工具"
                        displayText: "数据工具"

                        enabled: !root.busy

                        onClicked: dataMenu.open()

                        LgMenu {
                            id: dataMenu

                            y: -height - 7

                            width: 270

                            LgMenuItem {
                                text: "扫描摘要"

                                onTriggered: root.run("summary")
                            }

                            MenuSeparator {}

                            LgMenuItem {
                                text: "导出中间宽表 (检查数据透视)"

                                enabled: root.v.index >= 0

                                onTriggered: root.run("midwide")
                            }
                        }
                    }

                    // -----------------------------------------------------
                    // Lightweight status
                    // -----------------------------------------------------

                    Label {
                        id: cacheStatus

                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        visible: !root.busy

                        text: root.bridge.cacheText || ""

                        textFormat: Text.PlainText

                        color: theme.ok

                        font.pixelSize: root.px(theme.fStatus, 12)

                        elide: Text.ElideRight

                        verticalAlignment: Text.AlignVCenter

                        ToolTip.visible:
                            cacheHover.hovered && truncated

                        ToolTip.text: text

                        HoverHandler {
                            id: cacheHover
                        }
                    }

                    BusyIndicator {
                        Layout.preferredWidth: 24
                        Layout.preferredHeight: 24

                        running: root.busy
                        visible: running
                    }

                    Muted {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        visible: root.busy

                        text: "正在处理数据…"

                        wrapMode: Text.NoWrap

                        elide: Text.ElideRight
                    }

                    Muted {
                        visible: root.width >= 1180 && !root.busy

                        text: "下一步：生成确认"

                        wrapMode: Text.NoWrap
                    }

                    // -----------------------------------------------------
                    // Navigation actions
                    // -----------------------------------------------------

                    B {
                        Layout.preferredWidth: 82

                        text: "上一步"

                        quiet: true

                        enabled: !root.busy

                        hint: "退出当前预览，返回主窗口重新进行字段映射"

                        onClicked: root.showRemap()
                    }

                    B {
                        Layout.preferredWidth: 82

                        text: "取消"

                        onClicked: root.finish(false)
                    }

                    B {
                        id: generateButton

                        Layout.preferredWidth: 112

                        text: "生成图表"

                        primary: true

                        enabled: !root.busy

                        hint: "下一步：生成确认"

                        onClicked: root.finish(true)
                    }
                }
            }
        }
    }
}
