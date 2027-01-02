import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "../../../qml_kit"

ActionButton {
    property var host
    required property string actionName

    property bool needsProfessional: false

    Layout.fillWidth: true
    Layout.minimumWidth: 0

    enabled: host.actionAvailable(actionName, needsProfessional)

    hint: host.actionReason(actionName, needsProfessional)

    onClicked: host.run(actionName)
}
