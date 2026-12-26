import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native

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
            inform("提示", "没有识别到任何表号")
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
            "png": ["保存图片", "PNG 图片 (*.png)", "图表.png"],
            "svg": ["保存矢量图", "SVG 文件 (*.svg)", "图表.svg"],
            "pdf": ["保存矢量图", "PDF 文件 (*.pdf)", "图表.pdf"],
            "csv": ["导出图表数据", "CSV 文件 (*.csv)", "负荷数据.csv"],
            "xlsx": ["导出中间宽表", "Excel 文件 (*.xlsx)", "中间宽表.xlsx"]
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

        saveFile.title = "导出参数模板"
        saveFile.nameFilters = ["JSON 文件 (*.json)"]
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

    Connections {
        target: root.b

        function onMessage(title, message) {
            root.inform(title, message)
        }

        function onNotify(text, level) {
            toastLabel.text = text

            toastLabel.color = (
                level === "warning" || level === "error"
            ) ? root.ui.danger : root.ui.fg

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

    Dialog {
        id: info

        parent: Overlay.overlay

        anchors.centerIn: parent

        modal: true

        width: Math.min(720, root.ui.width - 80)
        height: Math.min(520, root.ui.height - 100)

        standardButtons: Dialog.Ok

        contentItem: ScrollView {
            clip: true

            TextArea {
                id: infoText

                readOnly: true
                selectByMouse: true

                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.Wrap

                color: root.ui.fg
            }
        }
    }

    Dialog {
        id: question

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true

        width: Math.min(460, root.ui.width - 80)

        standardButtons: Dialog.Yes | Dialog.No

        contentItem: Label {
            id: questionText

            wrapMode: Text.Wrap
            textFormat: Text.PlainText
            color: root.ui.fg
        }

        onAccepted: {
            const callback = root.questionCallback
            root.questionCallback = null

            if (callback && root.b.active)
                callback()
        }

        onRejected: root.questionCallback = null
    }

    Dialog {
        id: textInput

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true

        width: Math.min(440, root.ui.width - 80)

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: ColumnLayout {
            Label {
                id: promptLabel

                Layout.fillWidth: true

                color: root.ui.fg
                wrapMode: Text.Wrap
            }

            TextField {
                id: editor

                Layout.fillWidth: true

                selectByMouse: true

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

    Dialog {
        id: assets

        parent: Overlay.overlay
        anchors.centerIn: parent

        title: "按表号多选"

        modal: true

        width: Math.min(430, root.ui.width - 80)
        height: Math.min(550, root.ui.height - 100)

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: ColumnLayout {
            Label {
                text: "勾选表号，将其追加到当前已勾选分组。"

                Layout.fillWidth: true

                color: root.ui.muted
                wrapMode: Text.Wrap
            }

            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true

                clip: true

                model: root.ui.v.assets || []

                ScrollBar.vertical: ScrollBar {}

                delegate: CheckBox {
                    implicitHeight: theme.ctlSm
                    required property string modelData

                    width: ListView.view.width

                    text: modelData

                    checked: Boolean(
                        root.assetSelection[
                            "asset:" + modelData
                        ]
                    )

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

        parent: Overlay.overlay

        x: (parent.width - width) / 2
        y: parent.height - height - 72

        padding: 14

        closePolicy: Popup.NoAutoClose

        background: Rectangle {
            radius: root.ui.radius

            color: root.ui.raised
            border.color: root.ui.borderColor
        }

        contentItem: Label {
            id: toastLabel

            width: Math.min(
                implicitWidth,
                root.ui.width - 150
            )

            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }

        Timer {
            id: toastTimer

            interval: 2400
            repeat: false

            onTriggered: toast.close()
        }
    }
}
