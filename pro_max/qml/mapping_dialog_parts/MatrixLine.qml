import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

RowLayout {
    property var host
    property var hostAlias: host
    property var fieldsTableRef: null
id: matrixLine

property bool headerLine: false
property int sourceIndex: -1

readonly property string columnName:
    sourceIndex >= 0 && sourceIndex < host.columnNames.length
    ? host.asText(host.columnNames[sourceIndex])
    : ""

readonly property bool conflict:
    !headerLine && host.isConflictColumn(columnName)

readonly property var roles:
    headerLine ? [] : host.columnRoles(columnName)

spacing: 0

Label {
    Layout.preferredWidth: 44
    Layout.minimumWidth: 44
    Layout.fillHeight: true

    text: matrixLine.headerLine
          ? qsTr("序号")
          : String(matrixLine.sourceIndex + 1)

    color: host.muted
    font.pixelSize: host.smallSize
    font.bold: matrixLine.headerLine

    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
    textFormat: Text.PlainText
}

Item {
    Layout.fillWidth: true
    Layout.minimumWidth: 0
    Layout.fillHeight: true

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 8
        anchors.rightMargin: 6

        spacing: 6

        Rectangle {
            visible: matrixLine.conflict

            Layout.preferredWidth: 3
            Layout.preferredHeight: 16

            radius: 1
            color: host.warning
        }

        ValueLabel {
            host: hostAlias
            id: columnNameLabel

            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.fillHeight: true

            text: matrixLine.headerLine
                  ? qsTr("原始列名")
                  : matrixLine.columnName

            color: matrixLine.conflict
                   ? host.warning
                   : host.ink

            font.bold: matrixLine.headerLine
                       || matrixLine.conflict

            font.pixelSize: matrixLine.headerLine
                            ? host.smallSize
                            : host.bodySize
        }

        Label {
            visible: matrixLine.conflict

            text: qsTr("冲突")

            color: host.warning
            font.pixelSize: host.smallSize
            textFormat: Text.PlainText

            HoverHandler {
                id: conflictHover
            }

            ToolTip.visible: conflictHover.hovered
            ToolTip.delay: 350

            ToolTip.text: qsTr("同时用于：")
                          + matrixLine.roles.join("、")
        }
    }
}

RoleCell {
    host: hostAlias
    fieldsTableRef: matrixLine.fieldsTableRef
    field: "date"
    labelText: qsTr("日期列")

    headerCell: matrixLine.headerLine
    columnName: matrixLine.columnName
}

RoleCell {
    host: hostAlias
    fieldsTableRef: matrixLine.fieldsTableRef
    field: "time"
    labelText: qsTr("时间列")

    headerCell: matrixLine.headerLine
    columnName: matrixLine.columnName
    available: !!host.v.timeEnabled
}

RoleCell {
    host: hostAlias
    fieldsTableRef: matrixLine.fieldsTableRef
    field: "asset"
    labelText: qsTr("资产列")

    headerCell: matrixLine.headerLine
    columnName: matrixLine.columnName
}

RoleCell {
    host: hostAlias
    fieldsTableRef: matrixLine.fieldsTableRef
    field: "load"
    labelText: host.loadFieldName

    headerCell: matrixLine.headerLine
    columnName: matrixLine.columnName
}
    }
