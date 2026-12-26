import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root

    property bool logExpanded: false
    property string logLevel: "全部"

    readonly property real fraction:
        app.progressMax > 0
        ? Math.min(1, Math.max(0, app.progress / app.progressMax))
        : 0

    function appendLogs(rows) {
        var follow = logView.atYEnd || logView.count === 0

        for (var i = 0; i < rows.length; ++i) {
            var item = rows[i]

            if (logLevel === "全部" || logLevel === item.level) {
                logs.append({
                    "stamp": item.time,
                    "severity": item.level,
                    "line": item.message
                })
            }
        }

        if (logs.count > 2000)
            logs.remove(0, logs.count - 2000)

        if (follow)
            Qt.callLater(function() {
                logView.positionViewAtEnd()
            })
    }

    function rebuildLogs() {
        logs.clear()
        appendLogs(app.logHistory(logLevel))
    }

    function lineColor(level) {
        if (level === "error")
            return theme.danger
        if (level === "warning"
                || level === "success"
                || level === "title")
            return theme.accent

        return theme.textSecondary
    }

    ListModel {
        id: logs
    }

    Connections {
        target: app

        function onLogBatch(rows) {
            root.appendLogs(rows)
        }

        function onExpandLog() {
            root.logExpanded = true
        }

        function onProgressChanged() {
            ring.requestPaint()
        }

        function onThemeChanged() {
            ring.requestPaint()
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 120
            color: theme.bgPanel
            radius: theme.rad3
            border.color: theme.lineSubtle

            RowLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 16

                Item {
                    Layout.preferredWidth: 78
                    Layout.preferredHeight: 78

                    Canvas {
                        id: ring
                        anchors.fill: parent

                        onPaint: {
                            var ctx = getContext("2d")
                            ctx.reset()

                            var center = width / 2
                            var radius = Math.min(width, height) / 2 - 6
                            var start = -Math.PI / 2

                            ctx.lineWidth = 6
                            ctx.lineCap = "round"

                            ctx.strokeStyle = theme.lineSubtle
                            ctx.beginPath()
                            ctx.arc(center, center, radius,
                                    0, 2 * Math.PI)
                            ctx.stroke()

                            if (root.fraction > 0) {
                                ctx.strokeStyle = theme.accent
                                ctx.beginPath()
                                ctx.arc(center, center, radius,
                                        start,
                                        start + 2 * Math.PI * root.fraction)
                                ctx.stroke()
                            }
                        }
                    }

                    Text {
                        anchors.centerIn: parent

                        text: app.progressMax > 0
                              ? Math.round(root.fraction * 100) + "%"
                              : "—"

                        color: theme.textPrimary
                        font.pixelSize: theme.fs4
                        font.bold: true
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 7

                    Text {
                        Layout.fillWidth: true
                        text: app.status
                        textFormat: Text.PlainText
                        color: app.state === "failed"
                               ? theme.danger : theme.textPrimary
                        font.pixelSize: theme.fs4
                        font.bold: true
                        elide: Text.ElideRight
                    }

                    Text {
                        Layout.fillWidth: true
                        text: app.phase || "等待处理任务"
                        color: theme.accent
                        font.pixelSize: theme.fs2
                        elide: Text.ElideRight
                    }

                    Text {
                        Layout.fillWidth: true

                        text: (app.progressMax > 0
                               ? app.progress + " / " + app.progressMax
                               : "")
                              + (app.eta ? "  ·  " + app.eta : "")

                        color: theme.textTertiary
                        font.pixelSize: theme.fs2
                        elide: Text.ElideRight
                    }
                }
            }
        }

        ProgressBar {
            id: progress

            Layout.fillWidth: true
            Layout.preferredHeight: 13

            from: 0
            to: 1
            value: root.fraction
            indeterminate: app.busy && app.progressMax <= 0

            background: Rectangle {
                color: theme.bgRaised
                radius: 6
            }

            contentItem: Item {
                clip: true

                Rectangle {
                    height: parent.height
                    radius: 6
                    color: theme.accent

                    width: progress.indeterminate
                           ? parent.width * 0.28
                           : parent.width * progress.visualPosition

                    x: 0

                    SequentialAnimation on x {
                        running: progress.indeterminate
                        loops: Animation.Infinite

                        NumberAnimation {
                            from: 0
                            to: Math.max(0, progress.availableWidth * 0.72)
                            duration: 800
                        }

                        NumberAnimation {
                            to: 0
                            duration: 800
                        }

                        onStopped: {
                            if (!progress.indeterminate)
                                progress.contentItem.children[0].x = 0
                        }
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 150

            color: theme.bgPanel
            radius: theme.rad3
            border.color: theme.lineSubtle

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 13
                spacing: 9

                RowLayout {
                    Layout.fillWidth: true

                    ToolButton {
                        implicitHeight: theme.ctlMd
                        text: root.logExpanded ? "▾" : "▸"
                        onClicked: root.logExpanded = !root.logExpanded
                    }

                    Text {
                        text: "处理日志"
                        color: theme.textPrimary
                        font.pixelSize: theme.fs3
                        font.bold: true
                    }

                    Item { Layout.fillWidth: true }

                    ComboBox {
                        id: levelCombo
                        visible: root.logExpanded
                        Layout.preferredWidth: 104

                        model: [
                            "全部", "info", "warning",
                            "error", "title", "success"
                        ]

                        onActivated: {
                            root.logLevel = currentText
                            root.rebuildLogs()
                        }
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        id: pauseButton
                        visible: root.logExpanded
                        text: checked ? "恢复日志滚动" : "暂停日志滚动"
                        checkable: true

                        onToggled: app.pauseLogs(checked)
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    color: theme.bgRaised
                    radius: theme.rad2
                    border.color: theme.lineSubtle
                    visible: root.logExpanded

                    ListView {
                        id: logView
                        anchors.fill: parent
                        anchors.margins: 9
                        clip: true
                        spacing: 3
                        boundsBehavior: Flickable.StopAtBounds
                        model: logs

                        ScrollBar.vertical: ScrollBar {}

                        delegate: Text {
                            required property string stamp
                            required property string severity
                            required property string line

                            width: logView.width - 10

                            text: "[" + stamp + "] [" + severity + "] " + line
                            textFormat: Text.PlainText
                            color: root.lineColor(severity)
                            font.pixelSize: theme.fs2
                            font.family: "monospace"
                            font.bold: severity === "title"
                            wrapMode: Text.WrapAnywhere
                        }
                    }
                }

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: !root.logExpanded

                    Column {
                        anchors.centerIn: parent
                        width: parent.width - 24
                        spacing: 10

                        Text {
                            width: parent.width
                            text: "工作台已就绪"
                            horizontalAlignment: Text.AlignHCenter
                            color: theme.textPrimary
                            font.pixelSize: theme.fs4
                            font.bold: true
                        }

                        Text {
                            width: parent.width
                            text: "日志在后台持续记录\n出现警告或错误时自动展开"
                            horizontalAlignment: Text.AlignHCenter
                            color: theme.textTertiary
                            font.pixelSize: theme.fs2
                        }

                        Button {
                            implicitHeight: theme.ctlMd
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: "展开处理日志"
                            onClicked: root.logExpanded = true
                        }
                    }
                }
            }
        }
    }
}
