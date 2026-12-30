import QtQuick

// 主窗只需要两件动效：窗口表面过渡 + 通知队列。
// 旧的全屏映射/蓝图/导览粒子转场已退役：它们从未真正服务主流程，
// 只留下昂贵的 Canvas 覆盖层。
Item {
    id: root

    required property Motion motion

    readonly property alias animator: windowAnimator
    readonly property alias toasts: toastManager

    anchors.fill: parent
    z: 10000

    function toast(text, kind, duration) {
        return toastManager.show(
            text,
            kind === undefined ? "info" : kind,
            duration === undefined ? 3500 : duration
        )
    }

    function reset() {
        windowAnimator.resetWindow()
        toastManager.clear()
    }

    WindowAnimator {
        id: windowAnimator
        motion: root.motion
    }

    ToastManager {
        id: toastManager
        motion: root.motion
        z: 20
    }
}
