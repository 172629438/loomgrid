import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

ConfirmPopup {
    property var host
    id: issueDialog

    width: Math.min(760, host.width - 80)

    title: qsTr("查看文件")

    property int locateRid: -1

    contentItem: ColumnLayout {
        spacing: 12

        Text {
            Layout.fillWidth: true

            text: host.issueSummary

            color: host.conflictRowCount > 0
                   ? host.t.danger
                   : host.t.warn

            font.pixelSize: host.t.fBody

            textFormat: Text.PlainText
            wrapMode: Text.Wrap
        }

        CaptionText {
            host: issueDialog.host
            Layout.fillWidth: true

            text: host.api.onlyCustom
                  ? qsTr("当前仅列出可见的已勾选行。取消过滤可查看全部文件状态。")
                  : qsTr("点击文件可定位到确认清单中的对应行。")

            color: host.t.textSecondary
        }

        Rectangle {
            Layout.fillWidth: true

            Layout.preferredHeight: Math.min(
                330,
                Math.max(96, host.height * 0.42)
            )

            color: host.t.surface

            radius: host.t.radiusCtl

            border.width: 1
            border.color: host.t.border

            clip: true

            ListView {
                id: issueList

                anchors.fill: parent
                anchors.margins: 1

                model: host.fileIssues

                clip: true

                boundsBehavior: Flickable.StopAtBounds

                ScrollBar.vertical: ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                delegate: Rectangle {
                    id: issueRow

                    required property var modelData

                    width: Math.max(1, issueList.width - 12)
                    height: 50

                    activeFocusOnTab: true

                    Accessible.role: Accessible.ListItem
                    Accessible.name: issueRow.modelData.path + " · "
                                  + issueRow.modelData.status

                    color: (issueMouse.containsMouse || issueRow.activeFocus)
                           ? host.t.surfaceHover
                           : host.t.surface

                    function activate() {
                        issueDialog.locateRid = issueRow.modelData.rid
                        issueDialog.close()
                    }

                    Keys.onReturnPressed: activate()
                    Keys.onEnterPressed: activate()
                    Keys.onSpacePressed: activate()

                    MouseArea {
                        id: issueMouse

                        anchors.fill: parent

                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor

                        onClicked: activate()
                    }

                    RowLayout {
                        anchors.fill: parent

                        anchors.leftMargin: 12
                        anchors.rightMargin: 10

                        spacing: 12

                        ColumnLayout {
                            Layout.fillWidth: true

                            spacing: 3

                            BodyText {
                                host: issueDialog.host
                                Layout.fillWidth: true

                                text: issueRow.modelData.path

                                elide: Text.ElideMiddle

                                HoverHandler {
                                    id: issuePathHover
                                }

                                ToolTip.visible: issuePathHover.hovered
                                                 && truncated

                                ToolTip.text: text
                                ToolTip.delay: 400
                            }

                            CaptionText {
                                host: issueDialog.host
                                Layout.fillWidth: true

                                text: issueRow.modelData.asset
                                      + " · "
                                      + issueRow.modelData.month

                                color: host.t.textTertiary
                            }
                        }

                        Text {
                            Layout.maximumWidth: 150

                            text: issueRow.modelData.status

                            color: issueRow.modelData.conflict
                                   ? host.t.danger
                                   : host.t.warn

                            font.pixelSize: host.t.fCaption
                            font.weight: Font.DemiBold

                            textFormat: Text.PlainText
                            elide: Text.ElideRight
                        }

                        CaptionText {
                            host: issueDialog.host
                            text: qsTr("定位")

                            color: host.t.accent
                        }
                    }

                    Rectangle {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom

                        height: 1
                        color: host.t.borderSubtle
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 8

            LgButton {
                text: qsTr("显示全部")
                variant: "ghost"

                visible: host.api.onlyCustom

                onClicked: {
                    issueDialog.locateRid = -1
                    issueDialog.close()

                    host.setCustomFilter(false)
                }
            }

            Item {
                Layout.fillWidth: true
            }

            LgButton {
                text: qsTr("关闭")
                variant: "primary"

                onClicked: issueDialog.close()
            }
        }
    }

    onOpened: {
        locateRid = -1
        issueList.positionViewAtBeginning()
    }

    onClosed: {
        if (locateRid >= 0 && host.initialized) {
            var targetRid = locateRid

            locateRid = -1

            Qt.callLater(function() {
                if (host.initialized)
                    host.locateIssue(targetRid)
            })
        }
    }
}
