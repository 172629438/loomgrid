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

    // host 由实例化方传入（创建期可能仍是 null）——全部加空值守卫，免得刷 TypeError 日志。
    width: host ? Math.min(430, host.width - 64) : 430

    modal: true
    focus: true

    closePolicy: Popup.CloseOnEscape

    padding: 20
    topPadding: 12

    background: Rectangle {
        color: host ? host.t.surfaceRaised : "transparent"

        radius: host ? host.t.radiusPanel : 0

        border.width: 1
        border.color: host ? host.t.border : "transparent"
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

            color: host ? host.t.textPrimary : "#e8e8e8"

            font.pixelSize: host ? host.t.fDialogTitle : 16
            font.weight: Font.DemiBold

            textFormat: Text.PlainText
            elide: Text.ElideRight
        }
    }
}
