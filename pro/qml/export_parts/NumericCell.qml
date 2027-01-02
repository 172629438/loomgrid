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

    readonly property var t: host ? host.t : theme

    required property string valueText
    required property bool custom
    required property string tip

    property bool invalid: false

    height: host ? host.tableRowHeight : 32

    Rectangle {
        anchors.fill: parent
        anchors.margins: 2

        radius: t.radiusCtl

        color: numeric.invalid
               ? t.dangerBg
               : numeric.custom
                 ? t.selection
                 : numberHover.hovered
                   ? t.surfaceHover
                   : t.transparent

        border.width: numeric.invalid ? 1 : 0
        border.color: t.danger
    }

    ValueCell {
        host: host
        anchors.fill: parent

        text: numeric.valueText.length > 0
              ? numeric.valueText
              : "—"

        color: numeric.invalid
               ? t.danger
               : numeric.custom
                 ? t.accent
                 : t.textPrimary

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
