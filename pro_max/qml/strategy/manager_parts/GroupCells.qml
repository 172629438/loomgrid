import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../../../../qml_kit"


RowLayout {
id: cells

required property var ui

property var entry: null
property bool heading: false
property bool selected: false

spacing: 12

Label {
    Layout.preferredWidth: Math.max(
        120,
        cells.width * 0.32
    )

    Layout.minimumWidth: 80
    Layout.alignment: Qt.AlignVCenter

    text: cells.heading
          ? qsTr("策略组")
          : cells.entry
            ? String(cells.entry.name)
            : ""

    textFormat: Text.PlainText

    color: cells.heading
           ? cells.ui.mutedColor
           : cells.ui.textColor

    font.pixelSize: cells.heading
                    ? cells.ui.fontTableHeader
                    : cells.ui.fontTable

    font.weight: cells.heading || cells.selected
                 ? Font.DemiBold
                 : Font.Normal

    elide: Text.ElideRight
}

Label {
    Layout.fillWidth: true
    Layout.minimumWidth: 60
    Layout.alignment: Qt.AlignVCenter

    text: cells.heading
          ? qsTr("适用月份")
          : cells.ui.monthsText(cells.entry)

    textFormat: Text.PlainText

    color: cells.heading
           ? cells.ui.mutedColor
           : cells.ui.textColor

    font.pixelSize: cells.heading
                    ? cells.ui.fontTableHeader
                    : cells.ui.fontTable

    font.weight: cells.heading
                 ? Font.DemiBold
                 : Font.Normal

    elide: Text.ElideRight
}

Label {
    Layout.preferredWidth: 72
    Layout.alignment: Qt.AlignVCenter

    text: cells.heading
          ? qsTr("时段数")
          : cells.ui.periodCountText(cells.entry)

    textFormat: Text.PlainText

    color: cells.heading
           ? cells.ui.mutedColor
           : cells.ui.textColor

    font.pixelSize: cells.heading
                    ? cells.ui.fontTableHeader
                    : cells.ui.fontTable

    font.weight: cells.heading
                 ? Font.DemiBold
                 : Font.Normal

    horizontalAlignment: Text.AlignRight

    elide: Text.ElideRight
}
    }
