import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs

ApplicationWindow {
    id: win
    width: 1120
    height: 760
    minimumWidth: 960
    minimumHeight: 620
    visible: true
    title: "LoomGrid Pro"
    color: theme.bgBase

    property string logBuffer: ""

    component LgBtn: Button {
        id: b
        property string variant: "secondary"
        height: 32
        leftPadding: 14
        rightPadding: 14
        font.pixelSize: theme.fs3
        font.weight: Font.DemiBold
        background: Rectangle {
            radius: theme.rad2
            color: b.variant === "primary" ? theme.accent
                 : b.variant === "danger" ? theme.danger
                 : theme.bgRaised
            border.width: 1
            border.color: b.variant === "primary" ? theme.accent
                        : b.variant === "danger" ? theme.danger
                        : (b.hovered ? theme.accent : theme.lineSubtle)
            opacity: b.enabled ? 1.0 : 0.45
        }
        contentItem: Text {
            text: b.text
            font: b.font
            color: b.variant === "primary" ? theme.accentInk
                 : b.variant === "danger" ? "#FFFFFF"
                 : theme.textPrimary
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
    }

    FileDialog {
        id: fileDialog
        title: "选择负荷数据文件"
        fileMode: FileDialog.OpenFiles
        nameFilters: ["Excel / CSV (*.xlsx *.xls *.csv)", "所有文件 (*)"]
        onAccepted: app.addFiles(selectedFiles)
    }

    Connections {
        target: app
        function onLogLine(line) { win.logBuffer += line + "\n" }
    }

    header: Rectangle {
        height: 56
        color: theme.bgPanel

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 1
            color: theme.lineSubtle
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 20
            anchors.rightMargin: 20
            spacing: 12

            Rectangle { width: 6; height: 22; radius: 3; color: theme.accent }
            Text { text: "LoomGrid"; color: theme.textPrimary; font.pixelSize: theme.fs5; font.bold: true }
            Text { text: "Pro"; color: theme.accent; font.pixelSize: theme.fs5; font.bold: true }
            Text { text: "负荷曲线批量生成 · refactor of Fusion v2.3.40"; color: theme.textTertiary; font.pixelSize: theme.fs2 }
            Item { Layout.fillWidth: true }
            LgBtn { text: "切换主题"; variant: "ghost"; onClicked: app.toggleTheme() }
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 16

        // 左：文件
        Rectangle {
            Layout.preferredWidth: 380
            Layout.fillHeight: true
            color: theme.bgPanel
            radius: theme.rad2
            border.width: 1
            border.color: theme.lineSubtle

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 12

                Text { text: "文件"; color: theme.textSecondary; font.pixelSize: theme.fs2 }

                RowLayout {
                    spacing: 8
                    LgBtn { text: "添加文件"; variant: "primary"; onClicked: fileDialog.open() }
                    LgBtn { text: "清空"; onClicked: app.clearFiles() }
                    Item { Layout.fillWidth: true }
                }

                ListView {
                    id: fileList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    model: app.files
                    spacing: 4
                    delegate: Rectangle {
                        width: fileList.width
                        height: 30
                        color: theme.bgRaised
                        radius: theme.rad1
                        Text {
                            anchors.fill: parent
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideMiddle
                            text: modelData
                            color: theme.textPrimary
                            font.pixelSize: theme.fs2
                        }
                    }
                }

                Text {
                    text: app.files.length + " 个文件"
                    color: theme.textTertiary
                    font.pixelSize: theme.fs2
                }
            }
        }

        // 右：状态 + 日志
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 16

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 96
                color: theme.bgPanel
                radius: theme.rad2
                border.width: 1
                border.color: theme.lineSubtle

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 8

                    RowLayout {
                        spacing: 10
                        Text { text: "状态"; color: theme.textTertiary; font.pixelSize: theme.fs2 }
                        Rectangle {
                            width: statusText.implicitWidth + 16
                            height: 22
                            radius: theme.rad1
                            color: theme.bgRaised
                            border.width: 1
                            border.color: app.busy ? theme.accent : theme.lineStrong
                            Text {
                                id: statusText
                                anchors.centerIn: parent
                                text: app.status
                                color: app.busy ? theme.accent : theme.textPrimary
                                font.pixelSize: theme.fs2
                            }
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: app.progressMax > 0 ? app.progress + " / " + app.progressMax : ""
                            color: theme.textTertiary
                            font.pixelSize: theme.fs2
                        }
                    }

                    ProgressBar {
                        Layout.fillWidth: true
                        from: 0
                        to: Math.max(1, app.progressMax)
                        value: app.progress
                        visible: app.progressMax > 0
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: theme.bgPanel
                radius: theme.rad2
                border.width: 1
                border.color: theme.lineSubtle

                ScrollView {
                    anchors.fill: parent
                    anchors.margins: 12
                    clip: true

                    TextArea {
                        id: logArea
                        readOnly: true
                        text: win.logBuffer
                        color: theme.textSecondary
                        font.pixelSize: theme.fs2
                        selectByMouse: true
                        wrapMode: TextArea.Wrap
                        background: null
                    }
                }
            }

            RowLayout {
                spacing: 10
                LgBtn {
                    text: "开始生成"
                    variant: "primary"
                    enabled: !app.busy && app.files.length > 0
                    onClicked: app.start()
                }
                LgBtn {
                    text: "取消"
                    variant: "danger"
                    enabled: app.busy
                    onClicked: app.cancel()
                }
                Item { Layout.fillWidth: true }
                Text { text: "v0.1 · ADR-0001"; color: theme.textTertiary; font.pixelSize: theme.fs2 }
            }
        }
    }
}
