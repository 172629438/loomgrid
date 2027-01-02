import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"
import ".."

Rectangle {
    property var host: null
    id: fieldLine

    property bool heading: false
    property int sourceIndex: -1
    property int viewIndex: -1

    readonly property bool valid:
        !heading
        && sourceIndex >= 0
        && sourceIndex < host.cols.length

    readonly property string columnName:
        valid ? String(host.cols[sourceIndex]) : ""

    readonly property var sourceRow:
        valid ? host.rowForColumn(sourceIndex) : ({})

    readonly property bool assigned:
        valid && host.isMapped(columnName)

    readonly property bool autoAssigned:
        valid && host.automaticRole(columnName)

    readonly property bool selected:
        !heading
        && viewIndex >= 0
        && fieldList.currentIndex === viewIndex

    readonly property int nameWidth:
        Math.max(
            105,
            Math.min(235, Math.round(width * 0.18))
        )

    readonly property int usageWidth:
        host.accumulated ? 156 : 132

    readonly property int typeWidth:
        Math.max(
            68,
            Math.min(105, Math.round(width * 0.11))
        )

    height: heading
            ? host.fieldHeaderHeight
            : host.fieldRowHeight

    color: heading
           ? theme.surfaceSubtle
           : selected
             ? rowHover.hovered
               ? theme.selectionHover
               : theme.selection
             : rowHover.hovered
               ? theme.surfaceHover
               : theme.surface

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 12
        anchors.rightMargin: 16

        spacing: 8

        // 序号
        Text {
            Layout.preferredWidth: 36
            Layout.minimumWidth: 36
            Layout.maximumWidth: 36

            text: fieldLine.heading
                  ? qsTr("序号")
                  : host.plainValue(
                        fieldLine.sourceRow.number !== undefined
                        && fieldLine.sourceRow.number !== null
                        ? fieldLine.sourceRow.number
                        : fieldLine.sourceIndex + 1
                    )

            color: fieldLine.heading
                   ? theme.textSecondary
                   : theme.textTertiary

            font.pixelSize: fieldLine.heading
                            ? theme.fTableHeader
                            : theme.fTable

            font.weight: fieldLine.heading
                         ? Font.DemiBold
                         : Font.Normal

            textFormat: Text.PlainText
            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
        }

        // 负荷列选择模式：每个字段都可独立勾选。
        Item {
            Layout.preferredWidth: 38
            Layout.minimumWidth: 38
            Layout.maximumWidth: 38
            Layout.fillHeight: true

            visible: host.multi && host.pickingLoads

            Text {
                anchors.centerIn: parent

                visible: fieldLine.heading

                text: qsTr("选择")
                color: theme.textSecondary

                font.pixelSize: theme.fTableHeader
                font.weight: Font.DemiBold
            }

            LgCheck {
                id: rowLoadCheck

                anchors.centerIn: parent

                visible: !fieldLine.heading
                enabled: host.editable && fieldLine.valid

                padding: 2

                checked: fieldLine.valid
                         && host.isLoad(fieldLine.columnName)

                palette.highlight: theme.accent
                palette.highlightedText: theme.onAccent

                Accessible.name:
                    qsTr("选择负荷列 ") + fieldLine.columnName

                onToggled: {
                    if (!fieldLine.valid || !host.editable)
                        return

                    fieldList.currentIndex = fieldLine.viewIndex

                    host.api.toggleLoad(
                        fieldLine.columnName,
                        checked
                    )
                }
            }
        }

        // 字段名称
        Text {
            Layout.preferredWidth: fieldLine.nameWidth
            Layout.minimumWidth: fieldLine.nameWidth
            Layout.maximumWidth: fieldLine.nameWidth

            text: fieldLine.heading
                  ? qsTr("列名")
                  : fieldLine.columnName

            color: fieldLine.heading
                   ? theme.textSecondary
                   : theme.textPrimary

            font.pixelSize: fieldLine.heading
                            ? theme.fTableHeader
                            : theme.fTable

            font.weight: fieldLine.heading
                         ? Font.DemiBold
                         : Font.Normal

            textFormat: Text.PlainText
            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
        }

        // 实际映射用途及自动识别标记
        RowLayout {
            Layout.preferredWidth: fieldLine.usageWidth
            Layout.minimumWidth: fieldLine.usageWidth
            Layout.maximumWidth: fieldLine.usageWidth

            spacing: 6

            Text {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.preferredWidth: 70

                text: fieldLine.heading
                      ? qsTr("用途")
                      : host.roleText(fieldLine.columnName)

                color: fieldLine.heading
                       ? theme.textSecondary
                       : fieldLine.assigned
                         ? theme.textPrimary
                         : theme.textTertiary

                font.pixelSize: fieldLine.heading
                                ? theme.fTableHeader
                                : theme.fTable

                font.weight: fieldLine.heading
                             ? Font.DemiBold
                             : Font.Normal

                textFormat: Text.PlainText
                elide: Text.ElideRight
                verticalAlignment: Text.AlignVCenter
            }

            Text {
                Layout.preferredWidth: 52
                Layout.minimumWidth: 52
                Layout.maximumWidth: 52

                visible: !fieldLine.heading
                         && fieldLine.autoAssigned

                text: qsTr("自动识别")
                color: theme.textTertiary

                font.pixelSize: theme.fCaption

                textFormat: Text.PlainText
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
            }
        }

        // 后端推断类型
        Text {
            Layout.preferredWidth: fieldLine.typeWidth
            Layout.minimumWidth: fieldLine.typeWidth
            Layout.maximumWidth: fieldLine.typeWidth

            text: fieldLine.heading
                  ? qsTr("推断类型")
                  : host.plainValue(fieldLine.sourceRow.dtype)

            color: theme.textSecondary

            font.pixelSize: fieldLine.heading
                            ? theme.fTableHeader
                            : theme.fTable

            font.weight: fieldLine.heading
                         ? Font.DemiBold
                         : Font.Normal

            textFormat: Text.PlainText
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }

        // 三列数据样例
        Repeater {
            model: 3

            delegate: Text {
                required property int index

                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.preferredWidth: 90

                text: fieldLine.heading
                      ? qsTr("样例 ") + (index + 1)
                      : host.sampleValue(
                            fieldLine.sourceRow,
                            index
                        )

                color: fieldLine.heading
                       ? theme.textSecondary
                       : theme.textPrimary

                font.pixelSize: fieldLine.heading
                                ? theme.fTableHeader
                                : theme.fTable

                font.weight: fieldLine.heading
                             ? Font.DemiBold
                             : Font.Normal

                textFormat: Text.PlainText
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight

                HoverHandler {
                    id: sampleHover
                }

                ToolTip.visible: fieldLine.heading
                                 && sampleHover.hovered

                ToolTip.delay: 500

                ToolTip.text:
                    qsTr("工作表第 ")
                    + (host.headerRow + index + 1)
                    + qsTr(" 行")
            }
        }
    }

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom

        height: 1

        color: fieldLine.heading
               ? theme.border
               : theme.borderSubtle
    }

    Rectangle {
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter

        width: 3
        height: parent.height - 12

        radius: 1.5
        color: theme.accent

        visible: fieldLine.selected
    }

    HoverHandler {
        id: rowHover

        enabled: !fieldLine.heading
    }

    TapHandler {
        enabled: !fieldLine.heading
                 && fieldLine.valid
                 && host.editable

        onTapped: {
            fieldList.currentIndex = fieldLine.viewIndex
            fieldList.forceActiveFocus()
        }

        onDoubleTapped: {
            if (host.pickingLoads && host.multi)
                host.toggleFieldLoad(fieldLine.sourceIndex)
        }
    }

    ToolTip.visible: !heading
                     && rowHover.hovered
                     && !rowLoadCheck.hovered

    ToolTip.delay: 750

    ToolTip.text:
        host.sampleTip(columnName, sourceRow)
        + qsTr("\n用途：")
        + host.roleText(columnName)
        + (autoAssigned ? qsTr("（自动识别）") : "")
}
