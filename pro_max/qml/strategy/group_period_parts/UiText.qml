import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"

Text {
    property var host
property var typeToken: host.skin.fBody
property bool emphasized: false

textFormat: Text.PlainText

color: host.skin.textPrimary

font: {
    if (typeof typeToken === "number") {
        return Qt.font({
            pixelSize: typeToken,
            weight: emphasized
                    ? Font.DemiBold
                    : Font.Normal
        })
    }

    return typeToken
}

verticalAlignment: Text.AlignVCenter
elide: Text.ElideRight
    }
