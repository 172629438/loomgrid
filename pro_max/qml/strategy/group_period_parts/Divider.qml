import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"

Rectangle {
    property var host
Layout.fillWidth: true
Layout.preferredHeight: 1

color: host.skin.borderSubtle
    }
