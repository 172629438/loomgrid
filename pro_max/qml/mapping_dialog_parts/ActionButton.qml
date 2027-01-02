import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

Button {
    Accessible.name: String(text || "").replace(/&/g, "")
    property var host
id: actionButton

property bool destructive: false
property bool quiet: false

implicitHeight: host.controlHeight
implicitWidth: Math.max(76, implicitContentWidth + 28)

leftPadding: 14
rightPadding: 14
topPadding: 0
bottomPadding: 0

hoverEnabled: true

contentItem: Label {
    text: actionButton.text
    font: actionButton.font

    color: !actionButton.enabled
           ? host.muted
           : actionButton.highlighted
             ? host.palette.highlightedText
             : actionButton.destructive
               ? host.danger
               : host.ink

    horizontalAlignment: Text.AlignHCenter
    verticalAlignment: Text.AlignVCenter
    elide: Text.ElideRight
    textFormat: Text.PlainText
}

background: Rectangle {
    radius: Math.max(4, host.radius - 2)

    color: {
        if (!actionButton.enabled)
            return host.raised

        if (actionButton.highlighted)
            return host.accent

        if (actionButton.down)
            return host.accentWash

        if (actionButton.hovered) {
            return actionButton.destructive
                    ? host.dangerWash
                    : host.raised
        }

        return actionButton.quiet ? "transparent" : host.card
    }

    border.width: actionButton.visualFocus ? 2 : 1

    border.color: {
        if (!actionButton.enabled)
            return host.line

        if (actionButton.highlighted || actionButton.visualFocus)
            return host.accent

        if (actionButton.destructive && actionButton.hovered)
            return host.danger

        if (actionButton.quiet && !actionButton.hovered)
            return "transparent"

        return host.line
    }

    opacity: !actionButton.enabled
             ? 0.60
             : actionButton.down ? 0.80 : 1.0
}
    }
