pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"
import ".."

Item {
    property var host: null
    id: emptyState

    property string message: ""
    property string explanation: ""

    implicitHeight: 76
    implicitWidth: 160

    ColumnLayout {
        anchors.centerIn: parent
        width: Math.max(0, parent.width - 32)
        spacing: 6

        Basic.Label {
            Layout.fillWidth: true

            text: emptyState.message
            textFormat: Text.PlainText

            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap

            color: theme.textSecondary

            font: typeof theme.fBody === "number"
                  ? Qt.font({ pixelSize: theme.fBody })
                  : theme.fBody
        }

        Basic.Label {
            Layout.fillWidth: true

            visible: emptyState.explanation.length > 0

            text: emptyState.explanation
            textFormat: Text.PlainText

            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap

            color: theme.textTertiary

            font: typeof theme.fCaption === "number"
                  ? Qt.font({ pixelSize: theme.fCaption })
                  : theme.fCaption
        }
    }
}
