
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: dlg

    property var api: app.mapping

    readonly property var ui: api.ui
    readonly property var form: api.form
    readonly property var page: api.page

    readonly property var cols: page.columns || []

    readonly property var optionalCols: [""].concat(cols)

    readonly property var marks: form.marks || ({})

    readonly property string fmt: form.format_type || "long"

    readonly property bool multi: fmt !== "long"

    readonly property bool editable: !!ui.ready

    readonly property var encodings: [
        "auto",
        "utf-8",
        "utf-8-sig",
        "gb18030",
        "gbk",
        "gb2312",
        "latin1"
    ]

    readonly property var delimiters: [
        ",", ";", "\t", "|", " "
    ]

    property int preferredWidth: 980
    property int preferredHeight: 790

    parent: Overlay.overlay

    anchors.centerIn: parent

    width: Math.min(
        preferredWidth,
        Math.max(320, parent.width - 36)
    )

    height: Math.min(
        preferredHeight,
        Math.max(300, parent.height - 36)
    )

    modal: true
    padding: 0

    closePolicy: Popup.NoAutoClose

    palette.windowText: theme.textPrimary
    palette.text: theme.textPrimary
    palette.buttonText: theme.textPrimary
    palette.window: theme.bgPanel
    palette.base: theme.bgRaised
    palette.button: theme.bgRaised

    background: Rectangle {
        color: theme.bgPanel
        radius: theme.rad3

        border.width: 1
        border.color: theme.lineStrong
    }

    function openFor(token, payload) {
        var size = api.savedSize()

        preferredWidth = Math.max(820, size.width)
        preferredHeight = Math.max(600, size.height)

        saveConfig.checked = true
        applySheets.checked = false
        applyFiles.checked = false

        api.begin(token, payload)

        open()
    }

    function marked(key, name) {
        var values = marks[key] || []
        return values.indexOf(name) >= 0
    }

    function markedColumn(name) {
        return marked("date_col", name)
            || marked("time_col", name)
            || marked("asset_col", name)
            || marked("load_col", name)
            || marked("load_list", name)
    }

    function finish() {
        if (api.confirm(
                saveConfig.checked,
                applySheets.visible && applySheets.checked,
                applyFiles.visible && applyFiles.checked
            )) {
            close()
        }
    }

    function cancelAll() {
        api.cancel()
        close()
    }

    function skipFile() {
        api.skip()
        close()
    }

    onClosed: {
        api.saveSize(
            Math.round(width),
            Math.round(height)
        )
    }

    Connections {
        target: dlg.api

        function onNotice(title, message) {
            noticeDlg.noticeTitle = title
            noticeDlg.noticeText = message
            noticeDlg.open()
        }
    }

    Connections {
        target: app

        function onBusyChanged() {
            if (!app.busy && dlg.visible) {
                dlg.api.invalidate()
                dlg.close()
            }
        }
    }

    header: Rectangle {
        implicitHeight: 50
        color: theme.bgPanel

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 18
            anchors.rightMargin: 18

            spacing: 12

            Text {
                text: "配置字段映射 · 阶段 1/4"
                color: theme.textPrimary

                font.pixelSize: theme.fs4
                font.bold: true
            }

            Item {
                Layout.fillWidth: true
            }

            Text {
                text: dlg.ui.file_name || ""

                color: theme.textTertiary
                font.pixelSize: theme.fs2

                Layout.maximumWidth: dlg.width * 0.48

                elide: Text.ElideMiddle
            }
        }

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            height: 1
            color: theme.lineSubtle
        }
    }

    contentItem: ColumnLayout {
        spacing: 0

        ScrollView {
            id: body

            Layout.fillWidth: true
            Layout.fillHeight: true

            clip: true

            contentWidth: availableWidth

            contentHeight: bodyColumn.implicitHeight + 32

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            ColumnLayout {
                id: bodyColumn

                x: 16
                y: 14

                width: Math.max(0, body.availableWidth - 32)

                spacing: 12

                // ---------- 工作表 ----------

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Text {
                        text: "工作表"
                        color: theme.textSecondary
                        font.pixelSize: theme.fs3
                    }

                    ComboBox {
                        id: sheetCombo

                        Layout.preferredWidth: 220

                        model: dlg.ui.sheets || []

                        currentIndex: dlg.ui.sheet_index || 0

                        enabled: !!dlg.ui.multi_sheet
                                 && !dlg.ui.busy

                        onActivated: function(index) {
                            dlg.api.selectSheet(index)
                        }
                    }

                    Text {
                        text: dlg.ui.multi_sheet
                              ? "多工作表"
                              : "单工作表"

                        color: theme.textTertiary
                        font.pixelSize: theme.fs2
                    }

                    Item {
                        Layout.fillWidth: true
                    }

                    Text {
                        text: dlg.cols.length
                              + " 列 · 已采样 "
                              + (dlg.page.sample_count || 0)
                              + " 行"

                        color: theme.textSecondary
                        font.pixelSize: theme.fs2
                    }
                }

                // ---------- 标题行及 CSV 参数 ----------

                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: optionRow.implicitHeight + 22

                    color: theme.bgRaised
                    radius: theme.rad2

                    border.width: 1
                    border.color: theme.lineSubtle

                    RowLayout {
                        id: optionRow

                        anchors.fill: parent
                        anchors.margins: 11

                        spacing: 9

                        Text {
                            text: "标题行（从 1 开始）"

                            color: theme.textSecondary
                            font.pixelSize: theme.fs2
                        }

                        SpinBox {
                            id: headerSpin

                            from: 1
                            to: 20

                            editable: true

                            Layout.preferredWidth: 106

                            value: (
                                dlg.ui.options.header_row || 0
                            ) + 1

                            enabled: !dlg.ui.busy

                            onValueModified: {
                                dlg.api.setOption(
                                    "header_row",
                                    value - 1
                                )
                            }
                        }

                        HelpIcon {
                            helpKey: "header_row"
                        }

                        Text {
                            visible: !!dlg.ui.is_csv
                            text: "编码"

                            color: theme.textSecondary
                            font.pixelSize: theme.fs2
                        }

                        ComboBox {
                            visible: !!dlg.ui.is_csv

                            Layout.preferredWidth: 122

                            enabled: !dlg.ui.busy
                            model: dlg.encodings

                            currentIndex: Math.max(
                                0,
                                dlg.encodings.indexOf(
                                    dlg.ui.options.encoding
                                )
                            )

                            onActivated: function(index) {
                                dlg.api.setOption(
                                    "encoding",
                                    dlg.encodings[index]
                                )
                            }
                        }

                        Text {
                            visible: !!dlg.ui.is_csv

                            text: "分隔符"

                            color: theme.textSecondary
                            font.pixelSize: theme.fs2
                        }

                        ComboBox {
                            visible: !!dlg.ui.is_csv

                            Layout.preferredWidth: 116

                            enabled: !dlg.ui.busy

                            model: [
                                "逗号 ,",
                                "分号 ;",
                                "制表符 Tab",
                                "竖线 |",
                                "空格"
                            ]

                            currentIndex: Math.max(
                                0,
                                dlg.delimiters.indexOf(
                                    dlg.ui.options.delimiter
                                )
                            )

                            onActivated: function(index) {
                                dlg.api.setOption(
                                    "delimiter",
                                    dlg.delimiters[index]
                                )
                            }
                        }

                        Item {
                            Layout.fillWidth: true
                        }

                        BusyIndicator {
                            visible: !!dlg.ui.busy
                            running: visible

                            Layout.preferredWidth: 25
                            Layout.preferredHeight: 25
                        }

                        LgBtn {
                            text: dlg.ui.error
                                  ? "重试"
                                  : "刷新列名"

                            variant: "secondary"

                            enabled: !dlg.ui.busy

                            onClicked: dlg.api.refresh()
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true

                    visible: text.length > 0

                    text: dlg.ui.status || ""

                    color: theme.textSecondary
                    font.pixelSize: theme.fs2

                    wrapMode: Text.Wrap
                }

                // ---------- 列读取失败 ----------

                Rectangle {
                    Layout.fillWidth: true

                    visible: !!dlg.ui.error

                    implicitHeight: errorColumn.implicitHeight + 24

                    radius: theme.rad2
                    color: theme.bgRaised

                    border.width: 1
                    border.color: "#C75B61"

                    ColumnLayout {
                        id: errorColumn

                        anchors.fill: parent
                        anchors.margins: 12

                        spacing: 8

                        Text {
                            text: "列名读取失败"

                            color: "#D36363"

                            font.pixelSize: theme.fs3
                            font.bold: true
                        }

                        Text {
                            Layout.fillWidth: true

                            text: dlg.ui.error || ""

                            color: theme.textPrimary
                            font.pixelSize: theme.fs2

                            textFormat: Text.PlainText
                            wrapMode: Text.WrapAnywhere
                        }

                        RowLayout {
                            LgBtn {
                                text: "重试"
                                variant: "primary"

                                onClicked: dlg.api.refresh()
                            }

                            LgBtn {
                                text: "跳过此文件"
                                variant: "secondary"

                                ToolTip.visible: hovered
                                ToolTip.delay: 500
                                ToolTip.text: "跳过此文件中的所有工作表，继续处理下一个文件。"

                                onClicked: dlg.skipFile()
                            }

                            LgBtn {
                                text: "取消全部"
                                variant: "ghost"

                                onClicked: dlg.cancelAll()
                            }
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true

                    text: dlg.page.sample_warning || ""

                    visible: text.length > 0

                    color: theme.textSecondary

                    font.pixelSize: theme.fs2
                    wrapMode: Text.Wrap
                }

                // ---------- 格式和映射 ----------

                GridLayout {
                    Layout.fillWidth: true

                    columns: bodyColumn.width >= 760 ? 2 : 1

                    columnSpacing: 12
                    rowSpacing: 12

                    enabled: dlg.editable

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignTop

                        Layout.preferredWidth: 385

                        implicitHeight: formatColumn.implicitHeight + 24

                        color: theme.bgRaised
                        radius: theme.rad2

                        border.width: 1
                        border.color: theme.lineSubtle

                        ButtonGroup {
                            id: formatGroup
                        }

                        ColumnLayout {
                            id: formatColumn

                            anchors.fill: parent
                            anchors.margins: 12

                            spacing: 5

                            Text {
                                text: "数据格式"

                                color: theme.textPrimary

                                font.pixelSize: theme.fs3
                                font.bold: true
                            }

                            Text {
                                Layout.fillWidth: true

                                visible: !!dlg.ui.format_failed
                                         && !dlg.ui.busy

                                text: "自动检测失败，请手动确认数据格式"

                                color: "#D36363"

                                font.pixelSize: theme.fs2
                                wrapMode: Text.Wrap
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                RadioButton {
                                    text: "长表（单列负荷）"

                                    ButtonGroup.group: formatGroup

                                    checked: dlg.fmt === "long"

                                    onClicked: dlg.api.setField(
                                        "format_type",
                                        "long"
                                    )
                                }

                                Item {
                                    Layout.fillWidth: true
                                }

                                LgBtn {
                                    text: "查看示例"
                                    variant: "ghost"

                                    enabled: !dlg.ui.sample_busy

                                    ToolTip.visible: hovered
                                    ToolTip.delay: 500

                                    ToolTip.text:
                                        "生成并打开一份「长表」示例："
                                        + "一行一个时刻，\n"
                                        + "两列分别是「采集时间」"
                                        + "（日期+时间合在一列）与负荷列"

                                    onClicked: dlg.api.openSample(
                                        "long"
                                    )
                                }
                            }

                            CheckBox {
                                Layout.leftMargin: 20
                                Layout.fillWidth: true

                                visible: dlg.fmt === "long"

                                text: "该负荷列是累计示数（自动差分为功率）"

                                checked: !!dlg.form.long_acc

                                onToggled: dlg.api.setField(
                                    "long_acc",
                                    checked
                                )

                                ToolTip.visible: hovered
                                ToolTip.delay: 500

                                ToolTip.text:
                                    "长表形态：一行一个时刻，"
                                    + "负荷列是累计电度（正向有功电度）。\n"
                                    + "日重置表会自动差分成功率；"
                                    + "跳天不回落（月度累计）的会报错"
                                    + "而不是静默出图。"
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                RadioButton {
                                    text: "宽表（多列时间点负荷）"

                                    ButtonGroup.group: formatGroup

                                    checked: dlg.fmt === "wide"

                                    onClicked: dlg.api.setField(
                                        "format_type",
                                        "wide"
                                    )
                                }

                                Item {
                                    Layout.fillWidth: true
                                }

                                LgBtn {
                                    text: "查看示例"
                                    variant: "ghost"

                                    enabled: !dlg.ui.sample_busy

                                    ToolTip.visible: hovered
                                    ToolTip.delay: 500

                                    ToolTip.text:
                                        "生成并打开一份「宽表」示例："
                                        + "一行一天，\n"
                                        + "列名是 00:00 / 00:15 … "
                                        + "23:45 这样的时刻"

                                    onClicked: dlg.api.openSample(
                                        "wide"
                                    )
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                RadioButton {
                                    text: "转置宽表（日期作为负荷数据列）"

                                    ButtonGroup.group: formatGroup

                                    checked: dlg.fmt === "wide_transposed"

                                    onClicked: dlg.api.setField(
                                        "format_type",
                                        "wide_transposed"
                                    )
                                }

                                Item {
                                    Layout.fillWidth: true
                                }

                                LgBtn {
                                    text: "查看示例"
                                    variant: "ghost"

                                    enabled: !dlg.ui.sample_busy

                                    ToolTip.visible: hovered
                                    ToolTip.delay: 500

                                    ToolTip.text:
                                        "生成并打开一份「转置宽表」示例："
                                        + "列名是日期，\n"
                                        + "第一列是 00:00 / 00:15 … "
                                        + "23:45 这样的时刻"

                                    onClicked: dlg.api.openSample(
                                        "wide_transposed"
                                    )
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                RadioButton {
                                    text: "正向有功示数表"

                                    ButtonGroup.group: formatGroup

                                    checked: dlg.fmt === "accumulated"

                                    onClicked: dlg.api.setField(
                                        "format_type",
                                        "accumulated"
                                    )
                                }

                                Item {
                                    Layout.fillWidth: true
                                }

                                LgBtn {
                                    text: "查看示例"
                                    variant: "ghost"

                                    enabled: !dlg.ui.sample_busy

                                    ToolTip.visible: hovered
                                    ToolTip.delay: 500

                                    ToolTip.text:
                                        "生成并打开一份「正向有功示数表」示例：\n"
                                        + "日期与时间分两列，"
                                        + "负荷列是累计电度而非功率"

                                    onClicked: dlg.api.openSample(
                                        "accumulated"
                                    )
                                }
                            }

                            Text {
                                Layout.fillWidth: true
                                Layout.leftMargin: 22

                                visible: dlg.fmt === "accumulated"

                                text:
                                    "程序将对每个选中的列按日期分组、"
                                    + "按时间顺序差分，自动计算平均功率。"
                                    + "请勾选所有累积电度列。"

                                color: theme.textSecondary
                                font.pixelSize: theme.fs2

                                wrapMode: Text.Wrap
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignTop

                        Layout.preferredWidth: 470

                        implicitHeight: fieldColumn.implicitHeight + 24

                        color: theme.bgRaised
                        radius: theme.rad2

                        border.width: 1
                        border.color: theme.lineSubtle

                        ColumnLayout {
                            id: fieldColumn

                            anchors.fill: parent
                            anchors.margins: 12

                            spacing: 8

                            Text {
                                text: "映射设置"

                                color: theme.textPrimary

                                font.pixelSize: theme.fs3
                                font.bold: true
                            }

                            GridLayout {
                                Layout.fillWidth: true

                                columns: 2
                                columnSpacing: 12
                                rowSpacing: 8

                                MappingField {
                                    caption: "日期列"
                                    fieldKey: "date_col"

                                    choices: dlg.cols

                                    selectedValue:
                                        dlg.form.date_col || ""

                                    highlighted: dlg.marked(
                                        fieldKey,
                                        selectedValue
                                    )

                                    onChosen: function(value) {
                                        dlg.api.setField(
                                            fieldKey,
                                            value
                                        )
                                    }
                                }

                                MappingField {
                                    caption: "时间列（可选）"
                                    fieldKey: "time_col"

                                    enabled: !dlg.multi
                                    choices: dlg.optionalCols

                                    selectedValue:
                                        dlg.form.time_col || ""

                                    highlighted: dlg.marked(
                                        fieldKey,
                                        selectedValue
                                    )

                                    tip:
                                        "宽表/示数表时无需选择时间列，"
                                        + "时间点将从列名自动识别"

                                    onChosen: function(value) {
                                        dlg.api.setField(
                                            fieldKey,
                                            value
                                        )
                                    }
                                }

                                MappingField {
                                    caption: "资产列（可选）"
                                    fieldKey: "asset_col"

                                    choices: dlg.optionalCols

                                    selectedValue:
                                        dlg.form.asset_col || ""

                                    highlighted: dlg.marked(
                                        fieldKey,
                                        selectedValue
                                    )

                                    onChosen: function(value) {
                                        dlg.api.setField(
                                            fieldKey,
                                            value
                                        )
                                    }
                                }

                                MappingField {
                                    visible: !dlg.multi

                                    caption: "负荷列"
                                    fieldKey: "load_col"

                                    choices: dlg.cols

                                    selectedValue:
                                        dlg.form.load_col || ""

                                    highlighted: dlg.marked(
                                        fieldKey,
                                        selectedValue
                                    )

                                    onChosen: function(value) {
                                        dlg.api.setField(
                                            fieldKey,
                                            value
                                        )
                                    }
                                }
                            }

                            Text {
                                visible: dlg.multi

                                text:
                                    "负荷列（已勾选 "
                                    + (dlg.form.load_list || []).length
                                    + " 列）"

                                color: theme.textSecondary
                                font.pixelSize: theme.fs2
                            }

                            Rectangle {
                                visible: dlg.multi

                                Layout.fillWidth: true
                                Layout.preferredHeight: 132

                                color: theme.bgPanel
                                radius: theme.rad2

                                border.width: 1
                                border.color: theme.lineSubtle

                                ListView {
                                    id: loadList

                                    anchors.fill: parent
                                    anchors.margins: 5

                                    clip: true

                                    model: dlg.cols

                                    ScrollBar.vertical: ScrollBar {
                                    }

                                    delegate: CheckBox {
                                        id: loadCheck

                                        required property var modelData

                                        readonly property bool rec:
                                            dlg.marked(
                                                "load_list",
                                                String(modelData)
                                            )

                                        width: loadList.width

                                        text: String(modelData)

                                        checked: (
                                            dlg.form.load_list || []
                                        ).indexOf(text) >= 0

                                        palette.windowText:
                                            rec
                                            ? "#202020"
                                            : theme.textPrimary

                                        palette.text:
                                            rec
                                            ? "#202020"
                                            : theme.textPrimary

                                        background: Rectangle {
                                            radius: 3

                                            color: loadCheck.rec
                                                   ? "#FFF9C4"
                                                   : "transparent"
                                        }

                                        onToggled: {
                                            dlg.api.toggleLoad(
                                                text,
                                                checked
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // ---------- 列数据预览 ----------

                RowLayout {
                    Layout.fillWidth: true

                    Text {
                        text: "工作表列名与样例"

                        color: theme.textPrimary

                        font.pixelSize: theme.fs3
                        font.bold: true
                    }

                    Item {
                        Layout.fillWidth: true
                    }

                    Text {
                        text: "浅黄色表示推荐字段"

                        color: theme.textTertiary
                        font.pixelSize: theme.fs2
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 180

                    color: theme.bgRaised
                    radius: theme.rad2

                    border.width: 1
                    border.color: theme.lineSubtle

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 7

                        spacing: 4

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 26

                            spacing: 8

                            Text {
                                text: "序号"

                                Layout.preferredWidth: 46

                                color: theme.textSecondary
                                font.pixelSize: theme.fs2
                            }

                            Text {
                                text: "列名"

                                Layout.preferredWidth: 190

                                color: theme.textSecondary
                                font.pixelSize: theme.fs2
                            }

                            Text {
                                text: "推断类型"

                                Layout.preferredWidth: 88

                                color: theme.textSecondary
                                font.pixelSize: theme.fs2
                            }

                            Repeater {
                                model: 3

                                delegate: Text {
                                    required property int index

                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 115

                                    text:
                                        "样例 · 第 "
                                        + (
                                            (dlg.ui.options.header_row || 0)
                                            + index + 2
                                        )
                                        + " 行"

                                    color: theme.textSecondary
                                    font.pixelSize: theme.fs2

                                    elide: Text.ElideRight
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true

                            height: 1
                            color: theme.lineSubtle
                        }

                        ListView {
                            id: previewList

                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            clip: true

                            model: dlg.page.rows || []

                            ScrollBar.vertical: ScrollBar {
                            }

                            delegate: Rectangle {
                                id: previewRow

                                required property var modelData
                                required property int index

                                readonly property bool rec:
                                    dlg.markedColumn(
                                        modelData.name
                                    )

                                readonly property color ink:
                                    rec
                                    ? "#202020"
                                    : theme.textPrimary

                                width: previewList.width
                                height: 30

                                radius: 3

                                color: rec
                                       ? "#FFF9C4"
                                       : index % 2 === 0
                                         ? theme.bgPanel
                                         : "transparent"

                                RowLayout {
                                    anchors.fill: parent

                                    spacing: 8

                                    Text {
                                        Layout.preferredWidth: 46

                                        text: previewRow.modelData.number

                                        color: previewRow.ink
                                        font.pixelSize: theme.fs2
                                    }

                                    Text {
                                        Layout.preferredWidth: 190

                                        text: previewRow.modelData.name

                                        color: previewRow.ink
                                        font.pixelSize: theme.fs2

                                        elide: Text.ElideRight
                                        textFormat: Text.PlainText
                                    }

                                    Text {
                                        Layout.preferredWidth: 88

                                        text: previewRow.modelData.dtype

                                        color: previewRow.ink
                                        font.pixelSize: theme.fs2

                                        elide: Text.ElideRight
                                    }

                                    Repeater {
                                        model: [
                                            previewRow.modelData.sample1,
                                            previewRow.modelData.sample2,
                                            previewRow.modelData.sample3
                                        ]

                                        delegate: Text {
                                            required property var modelData

                                            Layout.fillWidth: true
                                            Layout.preferredWidth: 115

                                            text: String(
                                                modelData || ""
                                            )

                                            color: previewRow.ink

                                            font.pixelSize: theme.fs2

                                            textFormat: Text.PlainText
                                            elide: Text.ElideRight
                                        }
                                    }
                                }

                                HoverHandler {
                                    id: previewHover
                                }

                                ToolTip.visible: previewHover.hovered

                                ToolTip.delay: 650

                                ToolTip.text:
                                    previewRow.modelData.name
                                    + "\n"
                                    + previewRow.modelData.sample1
                                    + "\n"
                                    + previewRow.modelData.sample2
                                    + "\n"
                                    + previewRow.modelData.sample3
                            }
                        }
                    }
                }

                // ---------- 推荐说明 ----------

                Text {
                    Layout.fillWidth: true

                    text: dlg.ui.message || ""

                    visible: text.length > 0

                    color: theme.textPrimary

                    font.pixelSize: theme.fs3
                    font.bold: true

                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true

            height: 1
            color: theme.lineSubtle
        }

        // ---------- 底部固定操作区 ----------

        ColumnLayout {
            Layout.fillWidth: true
            Layout.margins: 14

            spacing: 8

            Flow {
                Layout.fillWidth: true

                Layout.preferredHeight: childrenRect.height

                spacing: 8

                CheckBox {
                    id: saveConfig

                    text: "保存此配置以便下次自动推荐"
                    checked: true
                }

                CheckBox {
                    id: applySheets

                    text: "应用到所有工作表"

                    visible: !!dlg.ui.multi_sheet
                }

                CheckBox {
                    id: applyFiles

                    text: "应用到本次所有文件"

                    visible: !!dlg.ui.multi_file

                    ToolTip.visible: hovered
                    ToolTip.delay: 500

                    ToolTip.text:
                        "将此映射应用于之后所有相同结构的文件，"
                        + "跳过手动确认"
                }
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: 8

                LgBtn {
                    text: "智能识别"
                    variant: "secondary"

                    enabled: dlg.editable

                    onClicked: dlg.api.recognize()
                }

                LgBtn {
                    text: "上次配置"
                    variant: "secondary"

                    enabled: dlg.editable

                    onClicked: dlg.api.useLast()
                }

                LgBtn {
                    text: "撤销上次映射"
                    variant: "ghost"

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "恢复到上次自动识别、应用上次配置或可视化选列之前的状态。"

                    enabled: dlg.editable
                             && !!dlg.ui.can_undo

                    onClicked: dlg.api.undo()
                }

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "跳过此文件"
                    variant: "ghost"

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "跳过此文件中的所有工作表，继续处理下一个文件。"

                    onClicked: dlg.skipFile()
                }

                LgBtn {
                    text: "取消全部"
                    variant: "secondary"

                    onClicked: dlg.cancelAll()
                }

                LgBtn {
                    text: "确认"
                    variant: "primary"

                    enabled: dlg.editable

                    onClicked: dlg.finish()
                }
            }
        }
    }

    Shortcut {
        sequence: "Escape"

        enabled: dlg.visible && !noticeDlg.visible

        onActivated: dlg.cancelAll()
    }

    Shortcut {
        sequence: "Ctrl+Return"

        enabled: dlg.visible
                 && dlg.editable
                 && !noticeDlg.visible

        onActivated: dlg.finish()
    }

    // ---------- 提示框 ----------

    Dialog {
        id: noticeDlg

        property string noticeTitle: ""
        property string noticeText: ""

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true

        width: Math.min(
            520,
            parent.width - 40
        )

        padding: 18

        closePolicy: Popup.CloseOnEscape

        background: Rectangle {
            color: theme.bgPanel
            radius: theme.rad3

            border.width: 1
            border.color: theme.lineStrong
        }

        contentItem: ColumnLayout {
            spacing: 14

            Text {
                Layout.fillWidth: true

                text: noticeDlg.noticeTitle

                color: theme.textPrimary

                font.pixelSize: theme.fs4
                font.bold: true
            }

            Text {
                Layout.fillWidth: true

                text: noticeDlg.noticeText

                color: theme.textSecondary
                font.pixelSize: theme.fs3

                textFormat: Text.PlainText
                wrapMode: Text.WrapAnywhere
            }

            LgBtn {
                Layout.alignment: Qt.AlignRight

                text: "知道了"
                variant: "primary"

                onClicked: noticeDlg.close()
            }
        }
    }
}
