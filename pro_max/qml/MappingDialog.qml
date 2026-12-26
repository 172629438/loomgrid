import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RunPanelWindow {
    id: root

    readonly property var v: api.state

    title: "🔧 配置字段映射 - "
           + (v.filename || "") + " [" + (v.sheet || "") + "]"

    minimumWidth: 950
    minimumHeight: 560
    defaultWidth: 950
    defaultHeight: 680

    readonly property var encodings: [
        "auto", "utf-8", "utf-8-sig",
        "gb18030", "gbk", "gb2312", "latin1"
    ]

    readonly property var delimiterValues: [",", ";", "\t", "|", " "]
    readonly property var delimiterNames: [",", ";", "制表符", "|", "空格"]

    function indexOfValue(values, value) {
        return values ? values.indexOf(value) : -1
    }

    function openSample(visual) {
        if (!v.hasSample) {
            inform("提示", "请先加载数据后再使用数据预览或可视化选列。")
            return
        }

        sampleDialog.begin(visual)
    }

    onStarting: {
        scroller.contentItem.contentY = 0
    }

    onStopping: {
        readError.close()
        sampleDialog.close()
    }

    onNoticeAcknowledged: api.acknowledge()

    Connections {
        target: root.api

        function onReadFailed(message) {
            readErrorLabel.text = message
            readError.open()
        }

        function onMappingWarning(message) {
            root.inform("列名不匹配", message)
        }
    }

    component Section: Rectangle {
        id: section

        required property string heading
        default property alias childrenArea: body.data

        Layout.fillWidth: true

        implicitHeight: box.implicitHeight + 24

        radius: root.radius
        color: root.card
        border.color: root.line

        ColumnLayout {
            id: box

            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 12

            spacing: 8

            Label {
                text: section.heading
                color: root.ink
                font.bold: true
                font.pixelSize: root.bodySize + 1
            }

            ColumnLayout {
                id: body
                Layout.fillWidth: true
                spacing: 7
            }
        }
    }

    component FieldRow: RowLayout {
        id: fieldRow

        required property string labelText
        required property string field
        required property string selectedValue
        required property string sampleText

        property bool optional: false
        property bool available: true
        property string helpText: ""

        readonly property var options:
            optional ? root.v.optionalColumns : root.v.columns

        readonly property bool invalid:
            !!root.v.errors[field]

        Layout.fillWidth: true

        Label {
            text: fieldRow.labelText
            Layout.preferredWidth: 125
            color: fieldRow.invalid ? root.danger : root.ink
        }

        ComboBox {
            id: combo

            Layout.preferredWidth: 310
            Layout.minimumWidth: 200

            enabled: fieldRow.available && !root.v.busy

            model: fieldRow.options

            currentIndex: root.indexOfValue(
                fieldRow.options, fieldRow.selectedValue
            )

            onActivated: function(index) {
                root.api.setField(
                    fieldRow.field, fieldRow.options[index]
                )
            }

            ToolTip.visible: hovered && fieldRow.helpText.length > 0
            ToolTip.text: fieldRow.helpText

            Rectangle {
                anchors.fill: parent
                color: "transparent"
                radius: root.radius
                border.width: fieldRow.invalid ? 2 : 0
                border.color: root.danger
                z: 10
            }
        }

        Label {
            Layout.fillWidth: true
            Layout.minimumWidth: 200

            text: fieldRow.sampleText
            color: root.muted

            font.pixelSize: root.smallSize
            elide: Text.ElideRight
            textFormat: Text.PlainText

            HoverHandler { id: previewHover }

            ToolTip.visible: previewHover.hovered
                             && fieldRow.sampleText.length > 0
            ToolTip.text: fieldRow.sampleText
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 10

        RowLayout {
            Layout.fillWidth: true

            Label {
                Layout.fillWidth: true
                color: root.ink
                font.bold: true

                elide: Text.ElideMiddle
                textFormat: Text.PlainText

                text: "📄 文件: " + (root.v.filename || "")
                      + "    📑 工作表: " + (root.v.sheet || "")
                      + "    📂 结构: "
                      + (root.v.multiSheet ? "多工作表" : "单工作表")
            }

            BusyIndicator {
                implicitWidth: 26
                implicitHeight: 26
                running: !!root.v.busy
                visible: running
            }
        }

        ScrollView {
            id: scroller

            Layout.fillWidth: true
            Layout.fillHeight: true

            clip: true
            contentWidth: availableWidth

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            ColumnLayout {
                width: scroller.availableWidth - 8
                spacing: 10

                Section {
                    heading: "📊 数据格式"
                    enabled: !root.v.busy

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 16

                        RadioButton {
                            implicitHeight: theme.ctlSm
                            text: "长表（单列负荷）"

                            checked: root.v.format === "long"

                            onClicked: root.api.setFormat("long")
                        }

                        RadioButton {
                            implicitHeight: theme.ctlSm
                            text: "宽表（多列时间点负荷）"

                            checked: root.v.format === "wide"
                                     || root.v.format === "wide_transposed"

                            onClicked: {
                                if (root.v.format !== "wide_transposed")
                                    root.api.setFormat("wide")
                            }
                        }

                        RadioButton {
                            implicitHeight: theme.ctlSm
                            text: "正向有功示数表（自动差分计算功率）"

                            checked: root.v.format === "accumulated"

                            onClicked: root.api.setFormat("accumulated")
                        }

                        Item { Layout.fillWidth: true }
                    }

                    CheckBox {
                        implicitHeight: theme.ctlSm
                        visible: root.v.format === "wide"
                                 || root.v.format === "wide_transposed"

                        text: "🔄 转置（日期列为列头、时间列为行头）"
                        checked: !!root.v.transposed

                        onClicked: root.api.setTranspose(checked)

                        ToolTip.visible: hovered
                        ToolTip.text: "适用于电表导出文件：第一列为时间点，第一行为日期列"
                    }

                    Label {
                        visible: !!root.v.transposed
                                 && !!root.v.transposePreview

                        Layout.fillWidth: true
                        Layout.leftMargin: 20

                        color: root.muted
                        font.pixelSize: root.smallSize
                        wrapMode: Text.Wrap
                        text: root.v.transposePreview || ""
                    }

                    Label {
                        visible: root.v.format === "accumulated"

                        Layout.fillWidth: true
                        color: root.accent
                        wrapMode: Text.Wrap

                        text: "程序将对每个选中的列按日期分组、按时间顺序差分，"
                              + "自动计算平均功率。请勾选所有累积电度列。"
                    }
                }

                Section {
                    heading: "⚙️ 高级设置"

                    RowLayout {
                        Layout.fillWidth: true
                        enabled: !root.v.busy

                        Label {
                            text: "标题行:"
                            color: root.ink
                        }

                        SpinBox {
                            from: 1
                            to: 20
                            editable: true
                            value: (root.v.header || 0) + 1

                            onValueModified: {
                                root.api.setOption("header", value - 1)
                            }
                        }

                        Label {
                            visible: !!root.v.isCsv
                            text: "编码:"
                            color: root.ink
                        }

                        ComboBox {
                            visible: !!root.v.isCsv

                            Layout.preferredWidth: 145
                            model: root.encodings

                            currentIndex: root.encodings.indexOf(
                                root.v.encoding
                            )

                            onActivated: function(index) {
                                root.api.setOption(
                                    "encoding", root.encodings[index]
                                )
                            }
                        }

                        Label {
                            visible: !!root.v.isCsv
                            text: "分隔符:"
                            color: root.ink
                        }

                        ComboBox {
                            visible: !!root.v.isCsv

                            Layout.preferredWidth: 120
                            model: root.delimiterNames

                            currentIndex: root.delimiterValues.indexOf(
                                root.v.delimiter
                            )

                            onActivated: function(index) {
                                root.api.setOption(
                                    "delimiter", root.delimiterValues[index]
                                )
                            }
                        }

                        Button {
                            implicitHeight: theme.ctlMd
                            text: "🔄 刷新列名"
                            onClicked: root.api.refresh()
                        }

                        Label {
                            text: root.v.status || ""
                            color: root.accent
                        }

                        Item { Layout.fillWidth: true }
                    }
                }

                Section {
                    heading: "🔗 字段映射"

                    Label {
                        text: "🗂 工作表列名预览（"
                              + root.v.columns.length + " 列）"
                        color: root.muted
                        font.bold: true
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 68

                        color: root.raised
                        radius: root.radius
                        border.color: root.line

                        ScrollView {
                            id: columnsScroll

                            anchors.fill: parent
                            anchors.margins: 7
                            clip: true

                            contentWidth: availableWidth
                            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                            Label {
                                width: columnsScroll.availableWidth - 8
                                text: root.v.columns.join(", ")
                                color: root.muted
                                wrapMode: Text.WrapAnywhere
                                textFormat: Text.PlainText
                                font.pixelSize: root.smallSize
                            }
                        }
                    }

                    FieldRow {
                        labelText: "日期列:"
                        field: "date"
                        selectedValue: root.v.date || ""
                        sampleText: root.v.datePreview || ""
                    }

                    FieldRow {
                        labelText: root.v.transposed
                                   ? "时间列（必填）:"
                                   : "时间列（可选）:"

                        field: "time"
                        optional: true
                        available: !!root.v.timeEnabled

                        selectedValue: root.v.time || ""
                        sampleText: root.v.timePreview || ""

                        helpText: root.v.transposed
                                  ? "转置宽表：请选择包含时间点的列"
                                  : "宽表/示数表时无需选择时间列，时间点将从列名自动识别"
                    }

                    FieldRow {
                        labelText: "资产列（可选）:"
                        field: "asset"
                        optional: true
                        selectedValue: root.v.asset || ""
                        sampleText: root.v.assetPreview || ""
                    }

                    FieldRow {
                        visible: !root.v.multi
                        labelText: "负荷列:"
                        field: "load"
                        selectedValue: root.v.load || ""
                        sampleText: root.v.loadPreview || ""
                    }

                    RowLayout {
                        visible: !!root.v.multi
                        Layout.fillWidth: true

                        Label {
                            Layout.preferredWidth: 125
                            color: root.v.errors.load
                                   ? root.danger : root.ink

                            text: root.v.format === "accumulated"
                                  ? "累积电度列:"
                                  : "负荷列:"
                        }

                        Rectangle {
                            Layout.preferredWidth: 310
                            Layout.preferredHeight: 120

                            color: root.raised
                            radius: root.radius

                            border.color: root.v.errors.load
                                          ? root.danger : root.line
                            border.width: root.v.errors.load ? 2 : 1

                            ListView {
                                id: loadList

                                anchors.fill: parent
                                anchors.margins: 4

                                clip: true
                                enabled: !root.v.busy

                                model: root.v.columns
                                boundsBehavior: Flickable.StopAtBounds

                                ScrollBar.vertical: ScrollBar {}

                                delegate: CheckDelegate {
                                    required property string modelData

                                    width: ListView.view.width - 12
                                    height: 34

                                    text: modelData

                                    checked: root.v.loads.indexOf(
                                        modelData
                                    ) >= 0

                                    onClicked: root.api.toggleLoad(
                                        modelData, checked
                                    )
                                }
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true

                            Label {
                                color: root.accent
                                font.bold: true

                                text: "已选择 "
                                      + root.v.loads.length + " 列"
                            }

                            Label {
                                Layout.fillWidth: true

                                color: root.muted
                                font.pixelSize: root.smallSize

                                wrapMode: Text.WrapAnywhere
                                maximumLineCount: 4
                                elide: Text.ElideRight

                                text: root.v.loads.join(" · ")
                                textFormat: Text.PlainText
                            }
                        }
                    }

                    Label {
                        visible: !!root.v.sampleError

                        Layout.fillWidth: true
                        color: root.warning

                        wrapMode: Text.Wrap

                        text: "样本读取失败，智能识别已降级。"
                    }
                }

                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    font.bold: true
                    textFormat: Text.PlainText

                    color: root.v.warnings.length > 0
                           ? root.warning : root.accent

                    text: root.v.confidence || ""
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            enabled: !root.v.busy

            CheckBox {
                implicitHeight: theme.ctlSm
                text: "💾 保存此配置以便下次自动推荐"
                checked: !!root.v.save

                onClicked: root.api.setOption("save", checked)
            }

            CheckBox {
                implicitHeight: theme.ctlSm
                visible: !!root.v.multiSheet
                text: "应用到所有工作表"
                checked: !!root.v.allSheets

                onClicked: root.api.setOption("allSheets", checked)
            }

            CheckBox {
                implicitHeight: theme.ctlSm
                visible: !!root.v.batchMultiFile
                text: "应用到本次所有文件"
                checked: !!root.v.allFiles

                ToolTip.visible: hovered
                ToolTip.text: "应用于之后所有相同结构的文件，跳过手动确认"

                onClicked: root.api.setOption("allFiles", checked)
            }

            Item { Layout.fillWidth: true }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Button {
                implicitHeight: theme.ctlMd
                text: "🤖 智能识别"
                enabled: !!root.v.ready
                highlighted: true
                onClicked: root.api.autoRecognize()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "上次配置"
                enabled: !!root.v.ready
                onClicked: root.api.lastMapping()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "撤销上次映射"
                enabled: !!root.v.ready && !!root.v.canUndo

                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: "恢复到上次自动识别、应用上次配置或可视化选列之前的状态。"

                onClicked: root.api.undoAuto()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: root.v.wideDetected
                      ? "划定负荷范围" : "可视化选列"

                enabled: !!root.v.ready
                onClicked: root.openSample(true)
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "数据预览"
                enabled: !!root.v.ready
                onClicked: root.openSample(false)
            }

            Item { Layout.fillWidth: true }

            Button {
                implicitHeight: theme.ctlMd
                text: "跳过此文件"

                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: "跳过此文件中的所有工作表，继续处理下一个文件。"

                onClicked: root.api.skip()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "取消全部"
                palette.buttonText: root.danger
                onClicked: root.api.cancel()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "✔ 确认"
                highlighted: true
                enabled: !!root.v.ready
                onClicked: root.api.confirm()
            }
        }
    }

    MappingSampleDialog {
        id: sampleDialog

        panel: root
        api: root.api
    }

    Dialog {
        id: readError

        parent: Overlay.overlay
        anchors.centerIn: parent

        title: "列名读取失败"
        width: Math.min(600, root.width - 80)
        modal: true
        closePolicy: Popup.NoAutoClose

        contentItem: ColumnLayout {
            spacing: 18

            Label {
                id: readErrorLabel

                Layout.fillWidth: true
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "重试"
                    highlighted: true

                    onClicked: {
                        readError.close()
                        root.api.retry()
                    }
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "跳过此文件"

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "跳过此文件中的所有工作表，继续处理下一个文件。"

                    onClicked: {
                        readError.close()
                        root.api.skip()
                    }
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "取消全部"
                    palette.buttonText: root.danger

                    onClicked: {
                        readError.close()
                        root.api.cancel()
                    }
                }
            }
        }
    }
}
