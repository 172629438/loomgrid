import QtQuick

Item {
    id: root

    required property Motion motion

    readonly property int count: notificationModel.count

    property int serial: 0
    property real topMargin: 48

    anchors.fill: parent

    function show(text, kind, duration) {
        var message = String(text === undefined ? "" : text)

        if (!message.trim().length)
            return -1

        var category = kind || "info"

        if (["info", "success", "warning", "error"]
                .indexOf(category) < 0) {
            category = "info"
        }

        var lifetime = duration === undefined
                     ? 3500
                     : Number(duration)

        if (!isFinite(lifetime))
            lifetime = 3500

        lifetime = Math.max(
            1,
            Math.min(2147483647, Math.round(lifetime))
        )

        // 同文案重复触发时只保留最新一条，避免队列被同一提示灌满。
        for (var i = notificationModel.count - 1; i >= 0; --i) {
            var existing = notificationModel.get(i)
            if (existing.toastMessage === message
                    && existing.toastKind === category) {
                notificationModel.remove(i)
                break
            }
        }

        // 硬上限：不保留正在淡出的第四条。
        while (notificationModel.count >= motion.toastLimit)
            notificationModel.remove(0)

        var key = ++serial

        notificationModel.append({
            toastId: key,
            toastMessage: message,
            toastKind: category,
            toastDuration: lifetime
        })

        return key
    }

    function removeById(key) {
        for (var i = 0; i < notificationModel.count; ++i) {
            if (notificationModel.get(i).toastId === key) {
                notificationModel.remove(i)
                return true
            }
        }

        return false
    }

    function clear() {
        notificationModel.clear()
    }

    ListModel {
        id: notificationModel
    }

    Column {
        id: stack

        anchors.horizontalCenter: parent.horizontalCenter

        y: root.topMargin

        width: Math.max(
            0,
            Math.min(500, root.width - 32)
        )

        spacing: 8

        move: Transition {
            NumberAnimation {
                properties: "x,y"

                duration: root.motion.ms(root.motion.stateMs)
                easing.type: Easing.OutCubic
            }
        }

        Repeater {
            model: notificationModel

            delegate: Toast {
                required property int toastId
                required property string toastMessage
                required property string toastKind
                required property int toastDuration

                motion: root.motion

                width: stack.width

                message: toastMessage
                kind: toastKind
                lifetime: toastDuration

                onClosed: root.removeById(toastId)
            }
        }
    }
}
