import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

Dialog {
    property var host: null
    id: popup
    enter: LgPopupIn {}
    exit: LgPopupOut {}

    parent: Overlay.overlay
    anchors.centerIn: parent

    width: Math.min(430, host.width - 64)

    modal: true
    focus: true

    closePolicy: Popup.CloseOnEscape

    padding: 20
    topPadding: 12

    background: Rectangle {
        color: host.t.surfaceRaised

        radius: host.t.radiusPanel

        border.width: 1
        border.color: host.t.border
    }

    header: Item {
        implicitHeight: 52

        Text {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            anchors.leftMargin: 20
            anchors.rightMargin: 20
            anchors.bottomMargin: 6

            text: popup.title

            color: host.t.textPrimary

            font.pixelSize: host.t.fDialogTitle
            font.weight: Font.DemiBold

            textFormat: Text.PlainText
            elide: Text.ElideRight
        }
    }
}
