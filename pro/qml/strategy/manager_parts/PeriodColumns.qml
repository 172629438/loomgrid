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
    id: periodColumns

    property bool header: false
    property bool editor: false
    property var record: null

    spacing: 16

    TypeCell {
        host: host
        visible: !periodColumns.editor
        header: periodColumns.header
        record: periodColumns.record
    }

    Cell {
        host: host
        text: periodColumns.header
              ? (periodColumns.editor ? qsTr("开始") : qsTr("开始时间"))
              : periodColumns.record
                ? String(periodColumns.record.start) : ""

        textStyle: periodColumns.header
                   ? theme.fTableHeader : theme.fMono

        strong: periodColumns.header

        color: periodColumns.header
               ? theme.textSecondary : theme.textPrimary
    }

    Cell {
        host: host
        text: periodColumns.header
              ? (periodColumns.editor ? qsTr("结束") : qsTr("结束时间"))
              : periodColumns.record
                ? String(periodColumns.record.end) : ""

        textStyle: periodColumns.header
                   ? theme.fTableHeader : theme.fMono

        strong: periodColumns.header

        color: periodColumns.header
               ? theme.textSecondary : theme.textPrimary
    }

    TypeCell {
        host: host
        visible: periodColumns.editor
        header: periodColumns.header
        record: periodColumns.record
    }
}
