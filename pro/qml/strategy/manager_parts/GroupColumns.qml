pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"
import ".."

RowLayout {
    property var host: null
    id: groupColumns

    property bool header: false
    property bool editor: false
    property var record: null

    spacing: 16

    Cell {
        host: host
        Layout.preferredWidth: 155

        text: groupColumns.header
              ? (groupColumns.editor ? qsTr("策略组名称") : qsTr("策略组"))
              : groupColumns.record
                ? String(groupColumns.record.name) : ""

        textStyle: groupColumns.header
                   ? theme.fTableHeader : theme.fTable

        strong: groupColumns.header

        color: groupColumns.header
               ? theme.textSecondary : theme.textPrimary
    }

    Cell {
        host: host
        Layout.preferredWidth: 270

        text: groupColumns.header
              ? qsTr("适用月份")
              : groupColumns.record
                ? String(groupColumns.record.monthText || "") : ""

        textStyle: groupColumns.header
                   ? theme.fTableHeader : theme.fTable

        strong: groupColumns.header
        color: theme.textSecondary
    }

    Cell {
        host: host
        Layout.fillWidth: false
        Layout.minimumWidth: 64
        Layout.preferredWidth: 76

        horizontalAlignment: Text.AlignHCenter

        text: groupColumns.header
              ? qsTr("时段数")
              : groupColumns.record
                ? String(groupColumns.record.count) : ""

        textStyle: groupColumns.header
                   ? theme.fTableHeader : theme.fTable

        strong: groupColumns.header

        color: groupColumns.header
               ? theme.textSecondary : theme.textPrimary
    }
}
