import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Shapes
import "../../../qml_kit"


Text {
property bool headerCell: false

height: parent.height

leftPadding: theme.sp2
rightPadding: theme.sp2

font.pixelSize: headerCell
                ? theme.fTableHeader
                : theme.fTable

font.weight: headerCell
             ? Font.DemiBold
             : Font.Normal

color: headerCell
       ? theme.textSecondary
       : theme.textPrimary

textFormat: Text.PlainText

verticalAlignment: Text.AlignVCenter

elide: Text.ElideMiddle

maximumLineCount: 1
wrapMode: Text.NoWrap

clip: true
    }
