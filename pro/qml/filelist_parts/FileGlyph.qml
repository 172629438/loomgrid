import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Shapes
import "../../../qml_kit"


Item {
id: glyph

property color ink: theme.textTertiary
property bool detailed: false

implicitWidth: 18
implicitHeight: 18

Shape {
    width: 24
    height: 24

    transformOrigin: Item.TopLeft

    scale: Math.min(glyph.width, glyph.height) / 24

    ShapePath {
        strokeColor: glyph.ink
        fillColor: theme.transparent

        strokeWidth: 1.45

        capStyle: ShapePath.RoundCap
        joinStyle: ShapePath.RoundJoin

        PathSvg {
            path: "M 5 2.5 L 14 2.5 L 20 8.5 "
                  + "L 20 21.5 L 5 21.5 Z "
                  + "M 14 2.5 L 14 8.5 L 20 8.5"
        }
    }

    ShapePath {
        strokeColor: glyph.ink
        fillColor: theme.transparent

        strokeWidth: 1.25

        capStyle: ShapePath.RoundCap
        joinStyle: ShapePath.RoundJoin

        PathSvg {
            path: "M 8 12 L 17 12 "
                  + "M 8 15.5 L 17 15.5 "
                  + "M 8 19 L 14 19"
        }
    }
}
    }
