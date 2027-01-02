import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../qml_kit"

Item {
    id: root

    required property var ui

    readonly property var b: ui.b

    readonly property bool modalOpen:
        info.visible
        || question.visible
        || textInput.visible
        || assets.visible
        || saveFile.visible
        || openTemplate.visible
        || folder.visible
        || colorDialog.visible

    property var questionCallback: null
    property var inputCallback: null

    property string saveKind: ""
    property string templateName: ""
    property string colorField: ""

    property var assetSelection: ({})

    function inform(title, message) {
        info.title = title
        infoText.text = message
        info.open()
    }

    function confirm(title, message, callback) {
        question.title = title
        questionText.text = message

        questionCallback = callback
        question.open()
    }

    function askText(title, prompt, initial, callback) {
        textInput.title = title
        promptLabel.text = prompt

        editor.text = initial || ""
        inputCallback = callback

        textInput.open()

        Qt.callLater(function() {
            editor.forceActiveFocus()
            editor.selectAll()
        })
    }

    function selectAssets() {
        const list = root.ui.v.assets || []

        if (!list.length) {
            inform(qsTr("提示"), qsTr("没有识别到任何表号"))
            return
        }

        assetSelection = ({})
        assets.open()
    }

    function chooseFolder() {
        const path = ui.f.output_dir || ""

        if (path)
            folder.currentFolder = ui.host.fileUrl(path)

        folder.open()
    }

    function pickColor(field, current) {
        colorField = field
        colorDialog.selectedColor = current
        colorDialog.open()
    }

    function saveChart(kind) {
        saveKind = kind

        const mapping = {
            "png": [qsTr("保存图片"), qsTr("PNG 图片 (*.png)"), qsTr("图表.png")],
            "svg": [qsTr("保存矢量图"), qsTr("SVG 文件 (*.svg)"), qsTr("图表.svg")],
            "pdf": [qsTr("保存矢量图"), qsTr("PDF 文件 (*.pdf)"), qsTr("图表.pdf")],
            "csv": [qsTr("导出图表数据"), qsTr("CSV 文件 (*.csv)"), qsTr("负荷数据.csv")],
            "xlsx": [qsTr("导出中间宽表"), qsTr("Excel 文件 (*.xlsx)"), qsTr("中间宽表.xlsx")]
        }

        const entry = mapping[kind]

        if (!entry)
            return

        saveFile.title = entry[0]
        saveFile.nameFilters = [entry[1]]
        saveFile.defaultSuffix = kind

        const dir = root.ui.f.output_dir || ""

        if (dir) {
            saveFile.currentFolder = ui.host.fileUrl(dir)

            saveFile.selectedFile = ui.host.fileUrl(
                dir + "/" + entry[2]
            )
        }

        saveFile.open()
    }

    function saveTemplateFile(name) {
        templateName = name
        saveKind = "template"

        saveFile.title = qsTr("导出参数模板")
        saveFile.nameFilters = [qsTr("JSON 文件 (*.json)")]
        saveFile.defaultSuffix = "json"

        const dir = root.ui.f.output_dir || ""

        if (dir) {
            saveFile.currentFolder = ui.host.fileUrl(dir)

            const safeName = name.replace(
                /[<>:"/\\|?*]/g, "_"
            )

            saveFile.selectedFile = ui.host.fileUrl(
                dir + "/" + safeName + ".json"
            )
        }

        saveFile.open()
    }

    function importTemplate() {
        openTemplate.open()
    }

    function dismissAll() {
        questionCallback = null
        inputCallback = null

        info.close()
        question.close()
        textInput.close()
        assets.close()

        saveFile.close()
        openTemplate.close()
        folder.close()
        colorDialog.close()

        toast.close()
    }

    component DialogActionButton: Button {
        id: control

        implicitWidth: Math.max(
            88,
            implicitContentWidth
            + leftPadding
            + rightPadding
        )

        implicitHeight: theme.controlHeight

        leftPadding: theme.sp4
        rightPadding: theme.sp4
        topPadding: 0
        bottomPadding: 0

        hoverEnabled: true

        font.pixelSize: theme.fControl

        highlighted:
            DialogButtonBox.buttonRole === DialogButtonBox.AcceptRole
            || DialogButtonBox.buttonRole === DialogButtonBox.YesRole

        contentItem: Text {
            text: control.text

            font: control.font

            color: {
                if (!control.enabled)
                    return theme.textDisabled

                return control.highlighted
                    ? theme.onAccent
                    : theme.textPrimary
            }

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            textFormat: Text.PlainText
            elide: Text.ElideRight
        }

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!control.enabled)
                    return theme.disabledBg

                if (control.highlighted) {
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

                return theme.surfaceRaised
            }

            border.width: control.visualFocus ? 2 : 1

            border.color: {
                if (control.visualFocus)
                    return theme.focus

                if (control.highlighted)
                    return theme.transparent

                if (!control.enabled)
                    return theme.borderSubtle

                return control.hovered
                    ? theme.borderStrong
                    : theme.border
            }
        }
    }

    component FluentDialog: Dialog {
        enter: LgPopupIn {}
        exit: LgPopupOut {}
        id: control

        property int targetWidth: 460
        property int targetHeightLimit: 520

        readonly property real horizontalMargin:
            root.ui.width < 600
            ? theme.sp3
            : theme.sp5

        readonly property real verticalMargin:
            root.ui.height < 500
            ? theme.sp3
            : theme.sp5

        readonly property real heightLimit: Math.max(
            0,
            Math.min(
                targetHeightLimit,
                root.ui.height - verticalMargin * 2
            )
        )

        parent: Overlay.overlay

        anchors.centerIn: parent

        modal: true
        focus: true

        width: Math.max(
            0,
            Math.min(
                targetWidth,
                root.ui.width - horizontalMargin * 2
            )
        )

        height: Math.min(
            heightLimit,
            implicitHeight
        )

        leftPadding: theme.sp5
        rightPadding: theme.sp5
        topPadding: theme.sp2
        bottomPadding: theme.sp5

        spacing: 0

        font.pixelSize: theme.fBody

        palette.window: theme.surfaceRaised
        palette.windowText: theme.textPrimary
        palette.base: theme.surfaceInput
        palette.text: theme.textPrimary
        palette.button: theme.surfaceRaised
        palette.buttonText: theme.textPrimary
        palette.highlight: theme.accent
        palette.highlightedText: theme.onAccent
        palette.mid: theme.border
        palette.placeholderText: theme.textTertiary

        background: Rectangle {
            radius: theme.radiusPanel

            color: theme.surfaceRaised

            border.width: 1
            border.color: theme.border
        }

        header: Label {
            leftPadding: theme.sp5
            rightPadding: theme.sp5
            topPadding: theme.sp5
            bottomPadding: theme.sp2

            text: control.title

            visible: text.length > 0

            font.pixelSize: theme.fDialogTitle
            font.weight: Font.DemiBold

            color: theme.textPrimary

            textFormat: Text.PlainText
            wrapMode: Text.Wrap

            maximumLineCount: 3
            elide: Text.ElideRight

            verticalAlignment: Text.AlignVCenter
        }

        footer: DialogButtonBox {
            id: buttonBox

            alignment: Qt.AlignRight | Qt.AlignVCenter

            leftPadding: theme.sp5
            rightPadding: theme.sp5
            topPadding: theme.sp3
            bottomPadding: theme.sp3

            spacing: theme.sp2

            delegate: DialogActionButton {}

            background: Rectangle {
                radius: theme.radiusPanel

                topLeftRadius: 0
                topRightRadius: 0

                color: theme.surfaceSubtle

                border.width: 1
                border.color: theme.borderSubtle

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top

                    height: 1

                    color: theme.borderSubtle
                }
            }
        }
    }

    component DialogTextField: LgTextField {
        id: control

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: theme.inputHeight

        leftPadding: theme.sp3
        rightPadding: theme.sp3
        topPadding: 0
        bottomPadding: 0

        hoverEnabled: true

        selectByMouse: true

        font.pixelSize: theme.fControl

        color: enabled
               ? theme.textPrimary
               : theme.textDisabled

        placeholderTextColor: theme.textTertiary

        selectionColor: theme.accent
        selectedTextColor: theme.onAccent

        verticalAlignment: TextInput.AlignVCenter

        background: Rectangle {
            radius: theme.radiusCtl

            color: control.enabled
                   ? theme.surfaceInput
                   : theme.disabledBg

            border.width: 1

            border.color: {
                if (!control.enabled)
                    return theme.borderSubtle

                if (control.activeFocus)
                    return theme.accent

                return control.hovered
                    ? theme.borderStrong
                    : theme.border
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                anchors.leftMargin: theme.radiusCtl
                anchors.rightMargin: theme.radiusCtl

                height: 2

                radius: 1

                visible: control.activeFocus && control.enabled

                color: theme.accent
            }
        }
    }

    Connections {
        target: root.b

        function onMessage(title, message) {
            root.inform(title, message)
        }

        function onNotify(text, level) {
            toastLabel.text = text
            toast.level = level

            toast.open()
            toastTimer.restart()
        }

        function onInstallHolidayRequested() {
            root.inform(
                "安装节假日依赖",
                "请在当前 Python 环境安装 chinesecalendar 后重新启动。\n\n"
                + "python -m pip install chinesecalendar"
            )
        }
    }

    FluentDialog {
        id: info

        targetWidth: 720
        targetHeightLimit: 520

        standardButtons: Dialog.Ok

        contentItem: ScrollView {
            id: infoScroll

            clip: true

            contentWidth: availableWidth

            implicitHeight: Math.max(
                theme.controlHeight,
                infoText.contentHeight
                + infoText.topPadding
                + infoText.bottomPadding
            )

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            TextArea {
                Accessible.name: qsTr("信息内容")
                id: infoText

                width: infoScroll.availableWidth

                leftPadding: 0
                rightPadding: theme.sp3
                topPadding: theme.sp1
                bottomPadding: theme.sp1

                readOnly: true
                selectByMouse: true

                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.Wrap

                font.pixelSize: theme.fBody

                color: theme.textPrimary

                selectionColor: theme.accent
                selectedTextColor: theme.onAccent

                background: null
            }
        }
    }

    FluentDialog {
        id: question

        targetWidth: 460
        targetHeightLimit: 520

        standardButtons: Dialog.Yes | Dialog.No

        contentItem: ScrollView {
            id: questionScroll

            clip: true

            contentWidth: availableWidth

            contentHeight: questionText.implicitHeight

            implicitHeight: Math.max(
                theme.controlHeight,
                questionText.implicitHeight
            )

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            Label {
                id: questionText

                width: questionScroll.availableWidth

                rightPadding: theme.sp3

                topPadding: theme.sp1
                bottomPadding: theme.sp1

                font.pixelSize: theme.fBody

                color: theme.textPrimary

                textFormat: Text.PlainText
                wrapMode: Text.Wrap

                lineHeight: 1.2
            }
        }

        onAccepted: {
            const callback = root.questionCallback
            root.questionCallback = null

            if (callback && root.b.active)
                callback()
        }

        onRejected: root.questionCallback = null
    }

    FluentDialog {
        id: textInput

        targetWidth: 440
        targetHeightLimit: 520

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: ColumnLayout {
            spacing: theme.sp3

            ScrollView {
                id: promptScroll

                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                Layout.minimumHeight: 0

                Layout.preferredHeight: promptLabel.implicitHeight

                clip: true

                contentWidth: availableWidth
                contentHeight: promptLabel.implicitHeight

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ScrollBar.vertical.policy: ScrollBar.AsNeeded

                Label {
                    id: promptLabel

                    width: promptScroll.availableWidth

                    rightPadding: theme.sp3

                    font.pixelSize: theme.fBody

                    color: theme.textPrimary

                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap

                    lineHeight: 1.2
                }
            }

            DialogTextField {
                id: editor

                onAccepted: {
                    if (text.trim())
                        textInput.accept()
                }
            }
        }

        onAccepted: {
            const callback = root.inputCallback
            root.inputCallback = null

            const value = editor.text.trim()

            if (callback && value && root.b.active)
                callback(value)
        }

        onRejected: root.inputCallback = null
    }

    FluentDialog {
        id: assets

        title: "按表号多选"

        targetWidth: 430
        targetHeightLimit: 550

        height: heightLimit

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: ColumnLayout {
            spacing: theme.sp3

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: "勾选表号，将其追加到当前已勾选分组。"

                font.pixelSize: theme.fBody

                color: theme.textSecondary

                textFormat: Text.PlainText
                wrapMode: Text.Wrap

                lineHeight: 1.15
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                Layout.minimumHeight: 0

                radius: theme.radiusCtl

                color: theme.surfaceInput

                border.width: 1
                border.color: theme.border

                ListView {
                    id: assetList

                    anchors.fill: parent
                    anchors.margins: theme.sp1

                    clip: true

                    spacing: theme.sp1

                    boundsBehavior: Flickable.StopAtBounds

                    model: root.ui.v.assets || []

                    ScrollBar.vertical: ScrollBar {
                        id: assetScrollBar

                        policy: ScrollBar.AsNeeded
                    }

                    delegate: LgCheck {
                        id: assetCheck

                        required property string modelData

                        width: Math.max(
                            0,
                            ListView.view.width
                            - (assetScrollBar.visible
                               ? assetScrollBar.width
                               : 0)
                        )

                        implicitHeight: Math.max(
                            theme.rowHeight,
                            implicitContentHeight
                            + topPadding
                            + bottomPadding
                        )

                        leftPadding: theme.sp2
                        rightPadding: theme.sp2
                        topPadding: theme.sp1
                        bottomPadding: theme.sp1

                        spacing: theme.sp2

                        hoverEnabled: true

                        font.pixelSize: theme.fControl

                        text: modelData

                        checked: Boolean(
                            root.assetSelection[
                                "asset:" + modelData
                            ]
                        )

                        palette.highlight: theme.accent
                        palette.highlightedText: theme.onAccent
                        palette.button: theme.surfaceInput
                        palette.buttonText: theme.textPrimary
                        palette.mid: theme.borderStrong

                        contentItem: Text {
                            text: assetCheck.text

                            font: assetCheck.font

                            color: assetCheck.enabled
                                   ? theme.textPrimary
                                   : theme.textDisabled

                            leftPadding: assetCheck.indicator.width
                                         + assetCheck.spacing

                            verticalAlignment: Text.AlignVCenter

                            textFormat: Text.PlainText
                            wrapMode: Text.Wrap
                        }

                        background: Rectangle {
                            radius: theme.radiusCtl

                            color: {
                                if (assetCheck.down)
                                    return theme.surfacePressed

                                if (assetCheck.checked) {
                                    return assetCheck.hovered
                                        ? theme.selectionHover
                                        : theme.selection
                                }

                                return assetCheck.hovered
                                    ? theme.surfaceHover
                                    : theme.transparent
                            }

                            border.width: assetCheck.visualFocus
                                          ? 2
                                          : 0

                            border.color: assetCheck.visualFocus
                                          ? theme.focus
                                          : theme.transparent
                        }

                        onClicked: {
                            const next = Object.assign(
                                {},
                                root.assetSelection
                            )

                            const key = "asset:" + modelData

                            if (checked)
                                next[key] = modelData
                            else
                                delete next[key]

                            root.assetSelection = next
                        }
                    }
                }
            }
        }

        onAccepted: {
            root.b.addAssets(
                Object.values(root.assetSelection)
            )
        }
    }

    Native.FileDialog {
        id: saveFile

        fileMode: Native.FileDialog.SaveFile

        onAccepted: {
            const path = root.ui.host.localPath(selectedFile)

            if (!path || !root.b.active)
                return

            if (root.saveKind === "template") {
                root.b.exportTemplate(
                    root.templateName,
                    path
                )
            } else {
                root.b.exportFile(root.saveKind, path)
            }
        }
    }

    Native.FileDialog {
        id: openTemplate

        title: "导入参数模板"

        fileMode: Native.FileDialog.OpenFile

        nameFilters: ["JSON 文件 (*.json)"]

        onAccepted: {
            const path = root.ui.host.localPath(selectedFile)

            if (!path)
                return

            const fileName = path.replace(
                /^.*[\\/]/, ""
            ).replace(/\.json$/i, "")

            root.askText(
                "导入模板",
                "请输入模板名称",
                fileName,
                function(name) {
                    root.b.importTemplate(path, name)
                }
            )
        }
    }

    Native.FolderDialog {
        id: folder

        title: "选择输出目录"

        onAccepted: {
            if (root.b.active) {
                root.b.setOutputDir(
                    root.ui.host.localPath(selectedFolder)
                )
            }
        }
    }

    Native.ColorDialog {
        id: colorDialog

        title: "选择曲线颜色"

        onAccepted: {
            if (!root.b.active)
                return

            root.b.setField(
                root.colorField,
                selectedColor.toString()
            )
        }
    }

    Popup {
        id: toast

        property var level: ""

        readonly property bool isError:
            level === "error"

        readonly property bool isWarning:
            level === "warning"

        readonly property color statusColor:
            isError
            ? theme.danger
            : isWarning
              ? theme.warn
              : theme.accent

        parent: Overlay.overlay

        modal: false
        focus: false

        width: Math.max(
            0,
            Math.min(
                toastLabel.implicitWidth
                + leftPadding
                + rightPadding,
                640,
                root.ui.width - theme.sp5 * 2
            )
        )

        x: parent
           ? Math.round((parent.width - width) / 2)
           : 0

        y: parent
           ? Math.max(
                 theme.sp3,
                 parent.height - height - 72
             )
           : 0

        leftPadding: theme.sp5
        rightPadding: theme.sp4
        topPadding: theme.sp3
        bottomPadding: theme.sp3

        closePolicy: Popup.NoAutoClose

        background: Rectangle {
            radius: theme.radiusPanel

            gradient: Gradient {
                GradientStop { position: 0.0; color: theme.glassPaneTop }
                GradientStop { position: 1.0; color: theme.glassPaneBottom }
            }

            border.width: 1
            border.color: theme.glassBorder

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.leftMargin: parent.radius
                anchors.rightMargin: parent.radius
                height: 1
                color: theme.glassHighlight
                opacity: 0.9
            }

            Rectangle {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter

                anchors.leftMargin: theme.sp2

                width: 3

                height: Math.max(
                    0,
                    parent.height - theme.sp3 * 2
                )

                radius: 1.5

                color: toast.statusColor
            }
        }

        contentItem: Label {
            id: toastLabel

            font.pixelSize: theme.fBody

            color: toast.isError
                   ? theme.danger
                   : toast.isWarning
                     ? theme.warn
                     : theme.textPrimary

            wrapMode: Text.Wrap
            textFormat: Text.PlainText

            verticalAlignment: Text.AlignVCenter

            lineHeight: 1.15
        }

        Timer {
            id: toastTimer

            interval: 2400
            repeat: false

            onTriggered: toast.close()
        }
    }
}
