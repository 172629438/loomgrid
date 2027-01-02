import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

Item {
    property var host: null
    id: numeric

    required property string valueText
    required property bool custom
    required property string tip

    property bool invalid: false

    height: host.tableRowHeight

    Rectangle {
        anchors.fill: parent
        anchors.margins: 2

        radius: host.t.radiusCtl

        color: numeric.invalid
               ? host.t.dangerBg
               : numeric.custom
                 ? host.t.selection
                 : numberHover.hovered
                   ? host.t.surfaceHover
                   : host.t.transparent

        border.width: numeric.invalid ? 1 : 0
        border.color: host.t.danger
    }

    ValueCell {
        host: host
        anchors.fill: parent

        text: numeric.valueText.length > 0
              ? numeric.valueText
              : "—"

        color: numeric.invalid
               ? host.t.danger
               : numeric.custom
                 ? host.t.accent
                 : host.t.textPrimary

        font.weight: numeric.custom
                     ? Font.DemiBold
                     : Font.Normal

        horizontalAlignment: Text.AlignRight
        rightPadding: 10
    }

    HoverHandler {
        id: numberHover
    }

    ToolTip.visible: numberHover.hovered && !editor.editing

    ToolTip.text: numeric.custom
                  ? numeric.tip + qsTr(" · 双击编辑")
                  : qsTr("双击编辑")

    ToolTip.delay: 450
}
