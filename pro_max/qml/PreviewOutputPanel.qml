import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: root

    required property var ui
    required property var dialogs

    readonly property var b: ui.b
    readonly property var v: ui.v
    readonly property var f: ui.f

    clip: true

    contentWidth: availableWidth

    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    component TemplateEditor: ColumnLayout {
        id: editor

        required property string field
        required property string caption

        Layout.fillWidth: true

        Label {
            text: editor.caption
            color: root.ui.fg
            font.bold: true
        }

        TextField {
            id: input

            Layout.fillWidth: true
            Layout.minimumWidth: 80

            selectByMouse: true

            text: root.f[editor.field] || ""

            onTextEdited: root.b.setField(
                editor.field,
                text
            )
        }

        RowLayout {
            Layout.fillWidth: true

            Button {
                implicitHeight: theme.ctlMd
                Layout.fillWidth: true
                text: "表号-年月"

                onClicked: root.b.setField(
                    editor.field,
                    "{table_no}_{year_month}_负荷曲线"
                )
            }

            Button {
                implicitHeight: theme.ctlMd
                Layout.fillWidth: true
                text: "年月"

                onClicked: root.b.setField(
                    editor.field,
                    "{year_month}_负荷曲线"
                )
            }
        }
    }

    ColumnLayout {
        width: root.availableWidth
        spacing: 10

        GroupBox {
            title: "参数模板"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent

                ComboBox {
                    id: templates

                    Layout.fillWidth: true

                    model: root.b.templates

                    displayText: currentText || "选择参数模板…"

                    onActivated: {
                        if (currentText)
                            root.b.loadTemplate(currentText)
                    }
                }

                GridLayout {
                    columns: 2

                    Layout.fillWidth: true

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "保存为模板"

                        onClicked: root.dialogs.askText(
                            "保存参数模板",
                            "输入模板名称",
                            "",
                            function(name) {
                                root.b.saveTemplate(name)
                            }
                        )
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "预览模板"

                        enabled: Boolean(templates.currentText)

                        onClicked: root.b.previewTemplate(
                            templates.currentText
                        )
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "导入模板…"

                        onClicked: root.dialogs.importTemplate()
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "导出模板…"

                        enabled: Boolean(templates.currentText)

                        onClicked: root.dialogs.saveTemplateFile(
                            templates.currentText
                        )
                    }
                }
            }
        }

        GroupBox {
            title: "输出目录"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent

                TextField {
                    id: output

                    Layout.fillWidth: true

                    text: root.f.output_dir || ""

                    readOnly: true
                    selectByMouse: true

                    ToolTip.visible: hovered
                    ToolTip.text: text
                }

                RowLayout {
                    Layout.fillWidth: true

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "浏览"

                        onClicked: root.dialogs.chooseFolder()
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "新建文件夹"

                        onClicked: root.dialogs.askText(
                            "新建文件夹",
                            "输入文件夹名称",
                            "新输出目录",
                            function(name) {
                                root.b.createFolder(name)
                            }
                        )
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "打开"

                        onClicked: root.b.openOutputDir()
                    }
                }

                ComboBox {
                    Layout.fillWidth: true

                    visible: root.b.recentDirs.length > 0

                    model: root.b.recentDirs

                    currentIndex: -1

                    displayText:
                        currentIndex < 0
                        ? "最近使用的输出目录…"
                        : currentText

                    onActivated: root.b.setOutputDir(
                        currentText
                    )
                }

                CheckBox {
                    implicitHeight: theme.ctlSm
                    Layout.fillWidth: true

                    text: "按表号创建子文件夹"

                    checked: Boolean(root.f.classify_by_asset)

                    onToggled: {
                        if (
                            checked
                            !== Boolean(root.f.classify_by_asset)
                        ) {
                            root.b.setField(
                                "classify_by_asset",
                                checked
                            )
                        }
                    }
                }
            }
        }

        GroupBox {
            title: "图表标题"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent

                TemplateEditor {
                    field: "title_template"
                    caption: "图表标题模板"
                }

                Label {
                    Layout.fillWidth: true

                    text: root.v.titlePreview || ""

                    color: root.ui.muted

                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                }
            }
        }

        GroupBox {
            title: "文件命名"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent

                TemplateEditor {
                    field: "filename_template"
                    caption: "输出文件名模板"
                }

                Label {
                    Layout.fillWidth: true

                    visible: Boolean(root.v.filenameWarning)

                    text: root.v.filenameWarning || ""

                    color: root.ui.danger
                    font.bold: true
                    wrapMode: Text.Wrap
                }
            }
        }

        GroupBox {
            title: "导出当前分组"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent

                Button {
                    implicitHeight: theme.ctlMd
                    Layout.fillWidth: true

                    text: "导出中间宽表（检查数据透视）"

                    enabled: !root.b.busy

                    onClicked: root.b.exportMidwide()
                }

                GridLayout {
                    Layout.fillWidth: true
                    columns: 2

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "PNG 图片"

                        enabled: Boolean(root.b.imageUrl)
                                 && !root.b.busy

                        onClicked: root.dialogs.saveChart(
                            "png"
                        )
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "CSV 数据"

                        enabled: !root.b.busy

                        onClicked: root.dialogs.saveChart(
                            "csv"
                        )
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "SVG 矢量图"

                        enabled: root.b.capabilities.vector
                                 && !root.b.busy

                        onClicked: root.dialogs.saveChart(
                            "svg"
                        )
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "PDF 矢量图"

                        enabled: root.b.capabilities.vector
                                 && !root.b.busy

                        onClicked: root.dialogs.saveChart(
                            "pdf"
                        )
                    }
                }
            }
        }

        Item {
            Layout.preferredHeight: 8
        }
    }
}
