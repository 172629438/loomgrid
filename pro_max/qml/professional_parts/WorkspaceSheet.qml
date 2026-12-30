import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

Flickable {
    id: sheet

    property int inset: 20
    property int sectionSpacing: 18

    default property alias entries: sheetBody.data

    clip: true

    contentWidth: width
    contentHeight: sheetBody.implicitHeight + 2 * inset

    boundsBehavior: Flickable.StopAtBounds

    flickableDirection: Flickable.VerticalFlick

    ScrollBar.vertical: ScrollBar {
        policy: ScrollBar.AsNeeded
    }

    ColumnLayout {
        id: sheetBody

        x: sheet.inset
        y: sheet.inset

        width: Math.max(
            0,
            sheet.width - 2 * sheet.inset - 5
        )

        spacing: sheet.sectionSpacing
    }
}
