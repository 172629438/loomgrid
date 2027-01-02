
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"

ColumnLayout {
    id: root

    property string caption: ""
    property string fieldKey: ""
    property var choices: []
    property string selectedValue: ""
    property bool highlighted: false
    property string tip: ""

    signal chosen(string value)

    spacing: 4
    Layout.fillWidth: true

    Text {
        text: root.caption
        color: root.enabled
               ? theme.textSecondary
               : theme.textTertiary
        font.pixelSize: theme.fs2
    }

    LgCombo {
        Accessible.name: qsTr("字段选择")
        id: combo

        Layout.fillWidth: true
        Layout.minimumWidth: 100

        model: root.choices

        currentIndex: {
            var values = root.choices || []
            return values.indexOf(root.selectedValue)
        }

        font.pixelSize: theme.fs3

        onActivated: function(index) {
            if (index >= 0)
                root.chosen(textAt(index))
        }

        background: Rectangle {
            radius: theme.radiusCtl

            color: root.highlighted
                   ? "#FFF9C4"
                   : theme.bgRaised

            border.width: 1

            border.color: combo.activeFocus
                          ? theme.lineStrong
                          : theme.lineSubtle
        }

        contentItem: Text {
            leftPadding: 10

            rightPadding: combo.indicator
                          ? combo.indicator.width + 12
                          : 12

            text: combo.displayText
            font: combo.font

            color: root.highlighted
                   ? "#202020"
                   : root.enabled
                     ? theme.textPrimary
                     : theme.textTertiary

            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }

        ToolTip.visible: hovered && root.tip.length > 0
        ToolTip.delay: 500
        ToolTip.text: root.tip
    }
}
