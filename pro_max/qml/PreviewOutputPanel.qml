pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"

ScrollView {
    id: root

    required property var ui
    required property var dialogs

    readonly property var b: ui.b
    readonly property var v: ui.v
    readonly property var f: ui.f

    function face(token, strong) {
        if (typeof token !== "number")
            return token

        return Qt.font({
            pixelSize: token,
            weight: strong ? Font.DemiBold : Font.Normal
        })
    }

    clip: true

    leftPadding: theme.sp3

    rightPadding: Math.max(
        theme.sp3,
        effectiveScrollBarWidth + theme.sp1
    )

    topPadding: theme.sp2
    bottomPadding: theme.sp3

    contentWidth: availableWidth
    contentHeight: sections.implicitHeight

    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
    ScrollBar.vertical.policy: ScrollBar.AsNeeded

    font: root.face(theme.fControl, false)

    palette.window: theme.surface
    palette.windowText: theme.textPrimary
    palette.base: theme.surfaceInput
    palette.text: theme.textPrimary
    palette.button: theme.surfaceRaised
    palette.buttonText: theme.textPrimary
    palette.mid: theme.border
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.placeholderText: theme.textTertiary

    palette.disabled.text: theme.textDisabled
    palette.disabled.windowText: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.button: theme.disabledBg

    background: Rectangle {
        color: theme.surface
    }

    component FoldSection: ColumnLayout {
        id: section

        required property string title

        property alias expanded: header.checked
        property bool warning: false

        default property alias sectionContent: fields.data

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        spacing: 0

        ToolButton {
            id: header

            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.preferredHeight: theme.tabHeight

            checkable: true
            hoverEnabled: true

            text: section.title

            leftPadding: theme.sp1
            rightPadding: theme.sp1

            Accessible.name: section.title

            background: Rectangle {
                radius: theme.radiusCtl

                color: header.down
                       ? theme.surfacePressed
                       : header.hovered
                         ? theme.surfaceHover
                         : theme.transparent

                border.width: header.visualFocus ? 1 : 0
                border.color: theme.focus
            }

            contentItem: RowLayout {
                spacing: theme.sp2

                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: section.title

                    font: root.face(theme.fBodyStrong, true)
                    color: theme.textPrimary

                    elide: Text.ElideRight
                    verticalAlignment: Text.AlignVCenter
                }

                Label {
                    visible: section.warning
                             && !header.checked

                    text: qsTr("请检查")

                    font: root.face(theme.fCaption, false)
                    color: theme.danger
                }

                Item {
                    Layout.preferredWidth: 16
                    Layout.preferredHeight: 16

                    Rectangle {
                        anchors.centerIn: parent

                        width: 10
                        height: 1.5

                        radius: 0.75
                        color: theme.textSecondary
                    }

                    Rectangle {
                        anchors.centerIn: parent

                        visible: !header.checked

                        width: 1.5
                        height: 10

                        radius: 0.75
                        color: theme.textSecondary
                    }
                }
            }
        }

        ColumnLayout {
            id: fields

            visible: header.checked

            Layout.fillWidth: true
            Layout.minimumWidth: 0

            Layout.topMargin: theme.sp1
            Layout.bottomMargin: theme.sp3
            Layout.leftMargin: theme.sp1
            Layout.rightMargin: theme.sp1

            spacing: theme.sp2
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1

            color: theme.borderSubtle
        }
    }

    component PanelButton: Button {
        id: button

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: theme.controlHeight

        leftPadding: theme.sp2
        rightPadding: theme.sp2

        hoverEnabled: true

        font: root.face(theme.fControl, false)

        contentItem: Text {
            text: button.text
            font: button.font

            color: button.enabled
                   ? theme.textPrimary
                   : theme.textDisabled

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
        }

        background: Rectangle {
            implicitHeight: theme.controlHeight
            implicitWidth: 64

            radius: theme.radiusCtl

            color: !button.enabled
                   ? theme.disabledBg
                   : button.down
                     ? theme.surfacePressed
                     : button.hovered
                       ? theme.surfaceHover
                       : theme.surfaceRaised

            border.width: button.visualFocus ? 2 : 1

            border.color: button.visualFocus
                          ? theme.focus
                          : button.hovered && button.enabled
                            ? theme.borderStrong
                            : theme.border
        }

        ToolTip.visible: hovered && contentItem.truncated
        ToolTip.delay: 450
        ToolTip.text: text
    }

    component PanelInput: LgTextField {
        id: inputControl

        property bool invalid: false

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: theme.inputHeight

        leftPadding: theme.sp2
        rightPadding: theme.sp2

        selectByMouse: true
        hoverEnabled: true

        font: root.face(theme.fControl, false)

        color: enabled
               ? theme.textPrimary
               : theme.textDisabled

        placeholderTextColor: theme.textTertiary

        selectionColor: theme.selection
        selectedTextColor: theme.textPrimary

        background: Rectangle {
            implicitHeight: theme.inputHeight
            implicitWidth: 120

            radius: theme.radiusCtl

            color: !inputControl.enabled
                   ? theme.disabledBg
                   : inputControl.readOnly
                     ? theme.surfaceSubtle
                     : theme.surfaceInput

            border.width: inputControl.activeFocus ? 2 : 1

            border.color: inputControl.invalid
                          ? theme.danger
                          : inputControl.activeFocus
                            ? theme.focus
                            : inputControl.hovered
                              ? theme.borderStrong
                              : theme.border
        }
    }

    component Choice: LgCombo {
        id: choice

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: theme.controlHeight

        hoverEnabled: true

        font: root.face(theme.fControl, false)

        background: Rectangle {
            implicitHeight: theme.controlHeight
            implicitWidth: 100

            radius: theme.radiusCtl

            color: !choice.enabled
                   ? theme.disabledBg
                   : choice.down
                     ? theme.surfacePressed
                     : choice.hovered
                       ? theme.surfaceHover
                       : theme.surfaceInput

            border.width: choice.visualFocus ? 2 : 1

            border.color: choice.visualFocus
                          ? theme.focus
                          : choice.hovered && choice.enabled
                            ? theme.borderStrong
                            : theme.border
        }
    }

    component HintLabel: Label {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        font: root.face(theme.fCaption, false)
        color: theme.textSecondary

        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }

    component TemplateEditor: ColumnLayout {
        id: editor

        required property string field
        required property string caption

        property bool invalid: false

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        spacing: theme.sp2

        Label {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            text: editor.caption

            font: root.face(theme.fBody, false)
            color: theme.textSecondary

            wrapMode: Text.Wrap
        }

        PanelInput {
            id: input

            invalid: editor.invalid

            text: root.f[editor.field] || ""

            Accessible.name: editor.caption

            ToolTip.visible: hovered
                             && contentWidth > availableWidth

            ToolTip.delay: 450
            ToolTip.text: text

            onTextEdited: root.b.setField(
                editor.field,
                text
            )
        }

        GridLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            columns: 2
            uniformCellWidths: true

            columnSpacing: theme.sp2
            rowSpacing: theme.sp2

            PanelButton {
                text: qsTr("表号-年月")

                onClicked: root.b.setField(
                    editor.field,
                    qsTr("{table_no}_{year_month}_负荷曲线")
                )
            }

            PanelButton {
                text: qsTr("年月")

                onClicked: root.b.setField(
                    editor.field,
                    qsTr("{year_month}_负荷曲线")
                )
            }
        }
    }

    ColumnLayout {
        id: sections

        width: root.availableWidth

        spacing: theme.sp1

        // ---------------------------------------------------------
        // 输出目录
        // ---------------------------------------------------------

        FoldSection {
            title: qsTr("输出目录")

            expanded: true

            PanelInput {
                id: output

                readOnly: true

                text: root.f.output_dir || ""

                Accessible.name: qsTr("输出目录")

                ToolTip.visible: hovered && text.length > 0
                ToolTip.delay: 400
                ToolTip.text: text
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                spacing: theme.sp1

                PanelButton {
                    Layout.preferredWidth: 68

                    text: qsTr("浏览")

                    onClicked: root.dialogs.chooseFolder()
                }

                PanelButton {
                    Layout.preferredWidth: 106

                    text: qsTr("新建文件夹")

                    onClicked: root.dialogs.askText(
                        qsTr("新建文件夹"),
                        qsTr("输入文件夹名称"),
                        qsTr("新输出目录"),
                        function(name) {
                            root.b.createFolder(name)
                        }
                    )
                }

                PanelButton {
                    Layout.preferredWidth: 68

                    text: qsTr("打开")

                    onClicked: root.b.openOutputDir()
                }
            }

            Choice {
                id: recentDirs

                visible: root.b.recentDirs.length > 0

                model: root.b.recentDirs

                currentIndex: -1

                displayText: currentIndex < 0
                             ? qsTr("最近使用的输出目录…")
                             : currentText

                ToolTip.visible: hovered && currentIndex >= 0
                ToolTip.delay: 450

                ToolTip.text: currentText

                onActivated: root.b.setOutputDir(currentText)
            }

            LgCheck {
                id: classify

                Layout.fillWidth: true
                Layout.minimumWidth: 0

                implicitHeight: theme.controlHeight

                topPadding: 0
                bottomPadding: 0
                leftPadding: 0
                rightPadding: 0

                spacing: theme.sp2

                hoverEnabled: true

                text: qsTr("按表号创建子文件夹")

                font: root.face(theme.fControl, false)

                checked: Boolean(root.f.classify_by_asset)

                contentItem: Text {
                    leftPadding: classify.indicator
                                 ? classify.indicator.width
                                   + classify.spacing
                                 : 0

                    text: classify.text
                    font: classify.font

                    color: classify.enabled
                           ? theme.textPrimary
                           : theme.textDisabled

                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }

                onToggled: {
                    if (checked !== Boolean(root.f.classify_by_asset)) {
                        root.b.setField(
                            "classify_by_asset",
                            checked
                        )
                    }
                }
            }
        }

        // ---------------------------------------------------------
        // 文件命名
        // ---------------------------------------------------------

        FoldSection {
            title: qsTr("文件命名")

            expanded: true

            warning: Boolean(root.v.filenameWarning)

            TemplateEditor {
                field: "filename_template"
                caption: qsTr("输出文件名模板")

                invalid: Boolean(root.v.filenameWarning)
            }

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                visible: Boolean(root.v.filenameWarning)

                text: root.v.filenameWarning || ""

                padding: theme.sp2

                font: root.face(theme.fCaption, false)
                color: theme.danger

                wrapMode: Text.Wrap
                textFormat: Text.PlainText

                background: Rectangle {
                    color: theme.dangerBg
                    radius: theme.radiusCtl
                }
            }
        }

        // ---------------------------------------------------------
        // 图表标题
        // ---------------------------------------------------------

        FoldSection {
            title: qsTr("图表标题")

            expanded: true

            TemplateEditor {
                field: "title_template"
                caption: qsTr("图表标题模板")
            }

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                visible: Boolean(root.v.titlePreview)

                padding: theme.sp2

                text: root.v.titlePreview || ""

                font: root.face(theme.fCaption, false)
                color: theme.textSecondary

                wrapMode: Text.Wrap
                textFormat: Text.PlainText

                background: Rectangle {
                    color: theme.surfaceSubtle

                    radius: theme.radiusCtl
                    border.color: theme.borderSubtle
                }
            }
        }

        // ---------------------------------------------------------
        // 导出当前分组
        // ---------------------------------------------------------

        FoldSection {
            title: qsTr("导出当前分组")

            expanded: false

            GridLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                columns: 2
                uniformCellWidths: true

                columnSpacing: theme.sp2
                rowSpacing: theme.sp2

                PanelButton {
                    text: qsTr("PNG 图片")

                    enabled: Boolean(root.b.imageUrl)
                             && !root.b.busy

                    onClicked: root.dialogs.saveChart("png")
                }

                PanelButton {
                    text: qsTr("CSV 数据")

                    enabled: !root.b.busy

                    onClicked: root.dialogs.saveChart("csv")
                }

                PanelButton {
                    text: qsTr("SVG 矢量图")

                    enabled: root.b.capabilities.vector
                             && !root.b.busy

                    onClicked: root.dialogs.saveChart("svg")
                }

                PanelButton {
                    text: qsTr("PDF 矢量图")

                    enabled: root.b.capabilities.vector
                             && !root.b.busy

                    onClicked: root.dialogs.saveChart("pdf")
                }
            }

            HintLabel {
                visible: !root.b.capabilities.vector

                text: qsTr("当前环境不支持 SVG 和 PDF 矢量图导出。")
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                Layout.topMargin: theme.sp1

                color: theme.borderSubtle
            }

            PanelButton {
                text: qsTr("导出中间宽表（检查数据透视）")

                enabled: !root.b.busy

                onClicked: root.b.exportMidwide()
            }
        }

        // ---------------------------------------------------------
        // 参数模板
        // ---------------------------------------------------------

        FoldSection {
            title: qsTr("参数模板")

            expanded: false

            Choice {
                id: templates

                model: root.b.templates

                displayText: currentText || qsTr("选择参数模板…")

                ToolTip.visible: hovered
                                 && currentText.length > 0

                ToolTip.delay: 450
                ToolTip.text: currentText

                onActivated: {
                    if (currentText)
                        root.b.loadTemplate(currentText)
                }
            }

            GridLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                columns: 2
                uniformCellWidths: true

                columnSpacing: theme.sp2
                rowSpacing: theme.sp2

                PanelButton {
                    text: qsTr("保存为模板")

                    onClicked: root.dialogs.askText(
                        qsTr("保存参数模板"),
                        qsTr("输入模板名称"),
                        "",
                        function(name) {
                            root.b.saveTemplate(name)
                        }
                    )
                }

                PanelButton {
                    text: qsTr("预览模板")

                    enabled: Boolean(templates.currentText)

                    onClicked: root.b.previewTemplate(
                        templates.currentText
                    )
                }

                PanelButton {
                    text: qsTr("导入模板…")

                    onClicked: root.dialogs.importTemplate()
                }

                PanelButton {
                    text: qsTr("导出模板…")

                    enabled: Boolean(templates.currentText)

                    onClicked: root.dialogs.saveTemplateFile(
                        templates.currentText
                    )
                }
            }
        }

        Item {
            Layout.preferredHeight: theme.sp2
        }
    }
}
