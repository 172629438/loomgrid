import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "../../../qml_kit"

SurfacePanel {
    property var host
    id: method

    required property string methodTitle
    required property string description
    required property string buttonText

    property string actionName: ""
    property bool standard: false

    Layout.fillWidth: true
    Layout.preferredWidth: 1
    Layout.minimumWidth: 0

    implicitHeight: methodBody.implicitHeight + 28

    border.color: standard ? theme.accent : theme.borderSubtle

    ColumnLayout {
        id: methodBody

        anchors.fill: parent
        anchors.margins: 14

        spacing: 8

        RowLayout {
            Layout.fillWidth: true

            BodyLabel {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: method.methodTitle

                font.weight: Font.DemiBold
                elide: Text.ElideRight
            }

            StatusPill {
                visible: method.standard

                text: qsTr("标准")
                tone: "info"
            }
        }

        Description {
            Layout.minimumHeight: 38

            text: method.description

            maximumLineCount: 3
            elide: Text.ElideRight
        }

        Caption {
            Layout.fillWidth: true

            text: method.standard
                  ? qsTr("使用当前规划参数")
                  : host.serviceAvailable(method.actionName)
                    ? qsTr("服务可用")
                    : qsTr("当前服务未接入")

            color: !method.standard
                   && !host.serviceAvailable(method.actionName)
                   ? theme.textTertiary
                   : theme.textSecondary

            elide: Text.ElideRight
        }

        ActionButton {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            text: method.buttonText
            primary: method.standard

            implicitHeight: theme.primaryHeight

            enabled: method.standard
                     ? host.editable
                     : host.actionAvailable(method.actionName, false)

            onClicked: {
                if (method.standard)
                    host.bridge.calculateCapacity()
                else
                    host.run(method.actionName)
            }
        }
    }
}
