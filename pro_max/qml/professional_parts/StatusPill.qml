import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

Rectangle {
    id: badge

    required property string text
    property string tone: "normal"

    implicitWidth: badgeText.implicitWidth + 18
    implicitHeight: 24

    radius: theme.radiusCtl

    color: tone === "ok"
           ? theme.okBg
           : tone === "warn"
             ? theme.warnBg
             : tone === "info"
               ? theme.infoBg
               : theme.surfaceSubtle

    Caption {
        id: badgeText

        anchors.centerIn: parent

        text: badge.text

        color: badge.tone === "ok"
               ? theme.ok
               : badge.tone === "warn"
                 ? theme.warn
                 : badge.tone === "info"
                   ? theme.info
                   : theme.textSecondary
    }
}
