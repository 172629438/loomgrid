pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"
import ".."

Item {
    property var host: null
    id: timeline

    property var rows: []

    readonly property var projection: buildProjection(rows)
    readonly property var segments: projection.segments
    readonly property bool incomplete: projection.incomplete

    implicitHeight: 40

    function minuteOfDay(value) {
        const match = /^(\d{1,2}):([0-5]\d)(?::([0-5]\d))?$/
                      .exec(String(value).trim())

        if (!match)
            return -1

        const hour = Number(match[1])
        const minute = Number(match[2])
        const second = Number(match[3] || 0)

        if (hour > 24 || (hour === 24 && (minute || second)))
            return -1

        return hour * 60 + minute + second / 60
    }

    function buildProjection(source) {
        const result = []
        let incomplete = false

        function addSegment(start, end, row) {
            if (end <= start)
                return

            result.push({
                start: start,
                end: end,
                charge: row.charge,
                description: String(row.label)
                             + "  "
                             + String(row.start)
                             + " - "
                             + String(row.end)
            })
        }

        for (let i = 0; i < source.length; ++i) {
            const row = source[i]

            const start = minuteOfDay(row.start)
            const end = minuteOfDay(row.end)

            if (start < 0 || end < 0 || start === end) {
                // 相同起止时间的业务含义由后端决定，不自行推断。
                incomplete = true
                continue
            }

            if (end > start) {
                addSegment(start, end, row)
            } else {
                // 跨日时段拆成两个可视区间，不标记为冲突。
                addSegment(start, 1440, row)
                addSegment(0, end, row)
            }
        }

        return {
            segments: result,
            incomplete: incomplete
        }
    }

    Repeater {
        model: 5

        delegate: Basic.Label {
            id: axisLabel

            required property int index

            text: ["00", "06", "12", "18", "24"][index]

            x: index === 0
               ? 0
               : index === 4
                 ? timeline.width - width
                 : Math.round(
                       timeline.width * index / 4 - width / 2
                   )

            y: 0
            height: 18

            color: theme.textTertiary

            font: typeof theme.fCaption === "number"
                  ? Qt.font({ pixelSize: theme.fCaption })
                  : theme.fCaption

            verticalAlignment: Text.AlignVCenter
        }
    }

    Rectangle {
        id: track

        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom

        height: 16

        radius: theme.radiusCtl
        color: theme.surfaceSubtle

        border.width: 1
        border.color: theme.borderSubtle

        clip: true

        Repeater {
            model: timeline.segments

            delegate: Rectangle {
                id: timeSegment

                required property var modelData

                x: track.width * modelData.start / 1440

                width: Math.max(
                    1,
                    track.width
                    * (modelData.end - modelData.start)
                    / 1440
                )

                height: track.height - 2
                y: 1

                color: modelData.charge
                       ? theme.ok : theme.warn

                opacity: segmentHover.hovered ? 1 : 0.82

                ToolTip.visible: segmentHover.hovered
                ToolTip.delay: 200
                ToolTip.text: modelData.description

                HoverHandler {
                    id: segmentHover
                }
            }
        }

        Repeater {
            model: 3

            delegate: Rectangle {
                required property int index

                x: Math.round(track.width * (index + 1) / 4)

                width: 1
                height: track.height

                color: theme.borderStrong
                opacity: 0.6
            }
        }
    }
}
