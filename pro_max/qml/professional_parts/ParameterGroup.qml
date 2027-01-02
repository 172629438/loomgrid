import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "../../../qml_kit"

ColumnLayout {
    property var host
    id: group

    required property string title

    property string panelName: ""
    property bool expanded: true
    property string summaryText: ""

    default property alias entries: groupBody.data

    Layout.fillWidth: true
    Layout.minimumWidth: 0

    spacing: 0

    Button {
        Accessible.name: String(text || "").replace(/&/g, "")
        id: groupHeader

        Layout.fillWidth: true

        implicitHeight: 38

        leftPadding: 5
        rightPadding: 5

        hoverEnabled: true

        text: group.title

        contentItem: RowLayout {
            spacing: 7

            Label {
                Layout.preferredWidth: 12

                text: group.expanded ? "－" : "＋"

                font.pixelSize: theme.fControl
                color: theme.textSecondary

                horizontalAlignment: Text.AlignHCenter
            }

            BodyLabel {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: group.title

                font.weight: Font.DemiBold
                elide: Text.ElideRight
            }

            Caption {
                visible: !group.expanded
                         && group.summaryText.length > 0

                Layout.maximumWidth: 112

                text: group.summaryText

                color: theme.textTertiary
                elide: Text.ElideRight
            }
        }

        background: Rectangle {
            radius: theme.radiusCtl

            color: groupHeader.down
                   ? theme.surfacePressed
                   : groupHeader.hovered
                     ? theme.surfaceHover
                     : theme.transparent

            border.width: groupHeader.visualFocus ? 1 : 0
            border.color: theme.focus
        }

        onClicked: {
            group.expanded = !group.expanded

            if (group.panelName.length > 0)
                host.bridge.savePanel(
                    group.panelName,
                    group.expanded
                )
        }
    }

    ColumnLayout {
        id: groupBody

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        Layout.leftMargin: 5
        Layout.rightMargin: 5
        Layout.bottomMargin: 12

        visible: group.expanded

        spacing: 8
    }

    Rule {}
}
