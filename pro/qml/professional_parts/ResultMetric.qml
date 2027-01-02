import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../../../qml_kit"


ColumnLayout {
id: metric

required property string valueText
required property string unitText
required property string labelText

Layout.fillWidth: true
Layout.preferredWidth: 1
Layout.minimumWidth: 0

spacing: 2

RowLayout {
    Layout.fillWidth: true
    Layout.minimumWidth: 0

    spacing: 5

    Readout {
        Layout.preferredWidth: implicitWidth
        Layout.minimumWidth: 0
        Layout.maximumWidth: Math.max(
            0,
            metric.width - metricUnit.implicitWidth - 8
        )

        text: metric.valueText

        font.pixelSize: 22
        font.weight: Font.DemiBold

        Accessible.name:
            metric.labelText + " " + text + " " + metric.unitText
    }

    Text {
        id: metricUnit

        Layout.alignment: Qt.AlignBottom
        Layout.bottomMargin: 2

        text: metric.unitText

        color: theme.textSecondary
        font.pixelSize: 13
    }

    Item {
        Layout.fillWidth: true
        Layout.minimumWidth: 0
    }
}

SmallText {
    Layout.fillWidth: true
    text: metric.labelText
}
    }
