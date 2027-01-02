pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"

RowLayout {
    property var host: null
    id: scopeButtons

    required property string kind

    Layout.fillWidth: true

    spacing: 3

    B {
        host: host
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        compactButton: true
        leftPadding: 3
        rightPadding: 3

        text: qsTr("应用至当前")

        enabled: host ? host.hasCurrent : false

        onClicked: host.scopeApply(
            scopeButtons.kind, "current"
        )
    }

    B {
        host: host
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        compactButton: true
        leftPadding: 3
        rightPadding: 3

        text: qsTr("应用至勾选")

        onClicked: host.scopeApply(
            scopeButtons.kind, "selected"
        )
    }

    B {
        host: host
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        compactButton: true
        leftPadding: 3
        rightPadding: 3

        text: qsTr("应用至全部")

        onClicked: host.scopeApply(
            scopeButtons.kind, "all"
        )
    }

    B {
        host: host
        Layout.preferredWidth: 36

        compactButton: true
        quiet: true

        leftPadding: 2
        rightPadding: 2

        text: qsTr("撤销")

        onClicked: host.run(
            scopeButtons.kind === "mult"
            ? "undoMult" : "undoBill"
        )
    }
}
